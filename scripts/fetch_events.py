import os
import json
import time
import hashlib
import difflib
from datetime import datetime, timezone, timedelta
from urllib.parse import quote_plus

import requests
import feedparser
from bs4 import BeautifulSoup

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).strftime("%Y-%m-%d")

DATA_FILE = os.path.join("data", "events_archive.json")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_BASE = "https://api.groq.com/openai/v1"

BATCH_SIZE = 8
MAX_CANDIDATES = 48

TN_DISTRICTS = [
    "Ariyalur", "Chengalpattu", "Chennai", "Coimbatore", "Cuddalore",
    "Dharmapuri", "Dindigul", "Erode", "Kallakurichi", "Kanchipuram",
    "Kanniyakumari", "Karur", "Krishnagiri", "Madurai", "Mayiladuthurai",
    "Nagapattinam", "Namakkal", "Nilgiris", "Perambalur", "Pudukkottai",
    "Ramanathapuram", "Ranipet", "Salem", "Sivaganga", "Tenkasi",
    "Thanjavur", "Theni", "Thoothukudi", "Tiruchirappalli", "Tirunelveli",
    "Tirupattur", "Tiruppur", "Tiruvallur", "Tiruvannamalai", "Tiruvarur",
    "Vellore", "Viluppuram", "Virudhunagar"
]

RSS_FEEDS = [
    # Marketing / Expos / Trade Fairs
    ("Google News - TN Expos & Trade Fairs",
     f"https://news.google.com/rss/search?q={quote_plus('Tamil Nadu trade fair OR expo OR MSME exhibition 2026')}&hl=en-IN&gl=IN&ceid=IN:en"),
    ("Google News - Chennai & Coimbatore Expos",
     f"https://news.google.com/rss/search?q={quote_plus('(Chennai OR Coimbatore OR Madurai OR Salem) industrial expo OR business summit 2026')}&hl=en-IN&gl=IN&ceid=IN:en"),
    # Investment / Industrial Summits
    ("Google News - TN Investment & SIPCOT",
     f"https://news.google.com/rss/search?q={quote_plus('Tamil Nadu investment summit OR TIDCO OR Guidance Tamil Nadu OR SIPCOT 2026')}&hl=en-IN&gl=IN&ceid=IN:en"),
    # Startup / Innovation / MSME Workshops
    ("Google News - StartupTN & TN Startups",
     f"https://news.google.com/rss/search?q={quote_plus('StartupTN OR Tamil Nadu startup event OR MSME conclave OR hackathon 2026')}&hl=en-IN&gl=IN&ceid=IN:en"),
    # Tenders / Procurement
    ("Google News - TN Tenders & Procurement",
     f"https://news.google.com/rss/search?q={quote_plus('Tamil Nadu tender OR TNHB OR PWD OR SIPCOT tender 2026')}&hl=en-IN&gl=IN&ceid=IN:en"),
    # Official PIB Press Releases (Chennai)
    ("PIB Chennai",
     "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def fetch_page_text(url: str, fallback: str) -> str:
    """Try to read actual article paragraphs; fall back cleanly to RSS snippet."""
    if not url or "news.google.com" in url:
        return fallback[:550]
    try:
        r = requests.get(url, headers=HEADERS, timeout=5, allow_redirects=True)
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            return fallback[:550]
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        paras = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        body = " ".join(p for p in paras if len(p) > 35)
        body = " ".join(body.split())
        if len(body) > 120:
            return body[:650]
    except Exception:
        pass
    return fallback[:550]


def pick_active_groq_model() -> str:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing.")
    r = requests.get(
        f"{GROQ_BASE}/models",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        timeout=15,
    )
    r.raise_for_status()
    models = [m["id"] for m in r.json().get("data", []) if m.get("active", True)]
    # Prefer fast non-whisper/non-guard text models
    preferred = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "qwen/qwen3-32b",
        "qwen/qwen3.8-27b",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "openai/gpt-oss-20b",
    ]
    for p in preferred:
        if p in models:
            return p
    for m in models:
        low = m.lower()
        if not any(x in low for x in ["whisper", "guard", "tts", "playai", "safeguard"]):
            return m
    raise RuntimeError(f"No usable text model found in Groq account: {models}")


def call_groq_batch(model: str, items: list[dict]) -> list[dict]:
    compact_items = [
        {
            "idx": i,
            "source": it["source_name"],
            "published": it["published"],
            "title": it["raw_title"],
            "details": it["body_text"],
        }
        for i, it in enumerate(items)
    ]

    system_prompt = (
        f"You extract Tamil Nadu business, MSME, startup, investment, expo, and tender events. Today is {TODAY}. "
        "Keep ONLY real, actionable events, expos, summits, workshops, grant/startup calls, or tenders in Tamil Nadu. "
        "Skip generic political news, crime, weather, or unrelated national stories.\n\n"
        "Return ONLY valid JSON: {\"events\": [...]}.\n"
        "For EACH kept item, output:\n"
        "- idx (int matching input)\n"
        "- title (clear plain-English title, max 85 chars)\n"
        "- category (strictly one of: Marketing, Investment, Startup, Tenders)\n"
        f"- district (one of the 38 Tamil Nadu districts like Chennai, Coimbatore, Madurai, Salem, etc., or \"All TN\" if statewide)\n"
        "- town (specific venue/town if known, else \"\")\n"
        "- event_date (YYYY-MM-DD of the event or deadline; if month/day only, infer nearest upcoming date from today; if no date at all, use published date)\n"
        "- date_label (short human label, e.g. \"18 Dec 2026\" or \"Deadline: 22 Dec 2026\")\n"
        "- summary (1-2 crisp, simple sentences for card preview)\n"
        "- demand_signal (ONLY facts explicitly stated in text like \"500+ exhibitors\", \"Rs 813 Cr project\", \"2,000+ attendees\"; else \"\")\n"
        "- flow (object with 5 ultra-clear, jargon-free strings for basic readers):\n"
        "  - what: 1-2 simple sentences explaining what this event/tender is.\n"
        "  - when_where: Exact date, timing if mentioned, venue and district.\n"
        "  - who: Who should attend, exhibit, or apply (in plain words).\n"
        "  - cost_entry: Ticket/registration fee, EMD, or project value if stated; else \"Not stated in notice — check official link\".\n"
        "  - next_step: Simple 1-sentence action on what the reader should do next."
    )

    payload = {
        "model": model,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(compact_items, ensure_ascii=False)},
        ],
    }

    for attempt in range(4):
        r = requests.post(
            f"{GROQ_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=60,
        )
        if r.status_code == 429:
            wait_s = int(float(r.headers.get("retry-after", "18"))) + 2
            print(f"Rate limited (429). Waiting {wait_s}s...")
            time.sleep(wait_s)
            continue
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return parsed.get("events", [])
    return []


def collect_candidates() -> list[dict]:
    seen_links = set()
    candidates = []
    for source_name, url in RSS_FEEDS:
        print(f"Fetching feed: {source_name}")
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:12]:
                link = (entry.get("link") or "").strip()
                title = clean_html(entry.get("title", ""))
                if not link or not title or link in seen_links:
                    continue
                seen_links.add(link)
                snippet = clean_html(entry.get("summary", "") or entry.get("description", ""))
                pub = (entry.get("published", "") or TODAY)[:16]
                body_text = fetch_page_text(link, snippet)
                candidates.append({
                    "source_name": source_name,
                    "source_url": link,
                    "raw_title": title,
                    "published": pub,
                    "body_text": body_text,
                })
                if len(candidates) >= MAX_CANDIDATES:
                    return candidates
        except Exception as e:
            print(f"Feed error ({source_name}): {e}")
    return candidates


def load_archive() -> list[dict]:
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_archive(events: list[dict]) -> None:
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2, ensure_ascii=False)


def normalize_district(d: str) -> str:
    if not d:
        return "All TN"
    for valid in TN_DISTRICTS:
        if valid.lower() in d.lower():
            return valid
    return d.strip()


def main():
    model = pick_active_groq_model()
    print(f"Using Groq model: {model}")

    candidates = collect_candidates()
    print(f"Collected {len(candidates)} raw candidates.")

    extracted = []
    for i in range(0, len(candidates), BATCH_SIZE):
        batch = candidates[i:i + BATCH_SIZE]
        print(f"Processing batch {i // BATCH_SIZE + 1} ({len(batch)} items)...")
        try:
            res = call_groq_batch(model, batch)
            for ev in res:
                idx = ev.get("idx")
                if idx is None or not (0 <= idx < len(batch)):
                    continue
                src = batch[idx]
                title = (ev.get("title") or src["raw_title"]).strip()
                ev_date = (ev.get("event_date") or TODAY).strip()[:10]
                if len(ev_date) != 10 or ev_date[4] != "-":
                    ev_date = TODAY
                flow = ev.get("flow") or {}
                item = {
                    "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                    "title": title,
                    "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else "Marketing",
                    "district": normalize_district(ev.get("district", "All TN")),
                    "town": (ev.get("town") or "").strip(),
                    "event_date": ev_date,
                    "date_label": (ev.get("date_label") or ev_date).strip(),
                    "summary": (ev.get("summary") or "").strip(),
                    "demand_signal": (ev.get("demand_signal") or "").strip(),
                    "flow": {
                        "what": (flow.get("what") or ev.get("summary") or "").strip(),
                        "when_where": (flow.get("when_where") or f"{ev_date} · {ev.get('district', 'Tamil Nadu')}").strip(),
                        "who": (flow.get("who") or "MSMEs, business owners, and relevant professionals.").strip(),
                        "cost_entry": (flow.get("cost_entry") or "Not stated in notice — check official link.").strip(),
                        "next_step": (flow.get("next_step") or "Open the original source link for full details and registration.").strip(),
                    },
                    "source_url": src["source_url"],
                    "source_name": src["source_name"],
                    "source_count": 1,
                    "sources": [{"name": src["source_name"], "url": src["source_url"]}],
                    "status": "archived" if ev_date < TODAY else "upcoming",
                    "synced_at": TODAY,
                }
                extracted.append(item)
        except Exception as e:
            print(f"Batch error: {e}")
        time.sleep(2)

    archive = load_archive()

    # Refresh archive statuses against TODAY
    for old in archive:
        d = old.get("event_date", TODAY)
        old["status"] = "archived" if d < TODAY else "upcoming"

    # Deduplicate & merge
    for new_ev in extracted:
        matched = None
        for old in archive:
            sim = difflib.SequenceMatcher(None, new_ev["title"].lower(), old["title"].lower()).ratio()
            if sim >= 0.72:
                matched = old
                break
        if matched:
            existing_urls = {s["url"] for s in matched.get("sources", []) if isinstance(s, dict)}
            if new_ev["source_url"] not in existing_urls:
                matched.setdefault("sources", []).append({
                    "name": new_ev["source_name"],
                    "url": new_ev["source_url"]
                })
                matched["source_count"] = len(matched["sources"])
            if not matched.get("demand_signal") and new_ev.get("demand_signal"):
                matched["demand_signal"] = new_ev["demand_signal"]
            if len(new_ev["flow"]["what"]) > len(matched.get("flow", {}).get("what", "")):
                matched["flow"] = new_ev["flow"]
        else:
            archive.append(new_ev)

    archive.sort(key=lambda x: (x.get("status") != "upcoming", x.get("event_date", "9999-99-99")))
    save_archive(archive)
    print(f"Saved {len(archive)} total events to {DATA_FILE}.")


if __name__ == "__main__":
    main()