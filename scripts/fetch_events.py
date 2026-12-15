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
SEEN_FILE = os.path.join("data", "seen_urls.json")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_BASE = "https://api.groq.com/openai/v1"

BATCH_SIZE = 5
MAX_PER_FEED = 4
MAX_NEW_PER_RUN = 56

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

def gn_en(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-IN&gl=IN&ceid=IN:en"

def gn_ta(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=ta&gl=IN&ceid=IN:ta"

RSS_FEEDS = [
    ("EN - TN Expos & Trade Fairs",
     gn_en('(Tamil Nadu OR Chennai OR Coimbatore OR Madurai OR Salem) (expo OR "trade fair" OR exhibition OR mela OR conclave) when:30d')),
    ("TA - TN Expos & Camps",
     gn_ta('(தமிழ்நாடு OR சென்னை OR கோவை OR மதுரை OR சேலம்) (தொழில் கண்காட்சி OR வர்த்தக கண்காட்சி OR முகாம்) when:30d')),
    ("EN - TN Investment & MSME",
     gn_en('(Tamil Nadu OR SIPCOT OR TIDCO OR Guidance OR MSME) (summit OR "investor meet" OR conclave OR subsidy OR scheme OR registration) when:30d')),
    ("TA - TN MSME & Industry",
     gn_ta('(தமிழ்நாடு OR சிறு தொழில் OR MSME OR சிப்காட்) (மாநாடு OR தொழில் முனைவோர் OR கடன் முகாம்) when:30d')),
    ("EN - StartupTN & Innovation",
     gn_en('(StartupTN OR "Tamil Nadu startup" OR IIT Madras OR Anna University) (hackathon OR pitch OR "demo day" OR cohort OR summit) when:30d')),
    ("EN - TN Tenders & Local Bodies",
     gn_en('(Tamil Nadu OR TNHB OR PWD OR Municipality OR Corporation OR Panchayat) (tender OR e-tender OR "bids invited") when:21d')),
    ("TA - TN Tenders & Local Bodies",
     gn_ta('(தமிழ்நாடு OR நகராட்சி OR பேரூராட்சி OR ஊராட்சி OR பொதுப்பணித்துறை) டெண்டர் when:21d')),
    ("EN - West & North TN Districts",
     gn_en('(Dharmapuri OR Krishnagiri OR Hosur OR Salem OR Erode OR Tiruppur OR Namakkal OR Karur) (expo OR MSME OR tender OR startup OR summit OR camp) when:45d')),
    ("TA - West & North TN Districts",
     gn_ta('(தருமபுரி OR கிருஷ்ணகிரி OR ஓசூர் OR சேலம் OR ஈரோடு OR திருப்பூர் OR நாமக்கல்) (முகாம் OR கண்காட்சி OR டெண்டர் OR தொழில்) when:45d')),
    ("EN - Central & Delta TN Districts",
     gn_en('(Tiruchirappalli OR Trichy OR Thanjavur OR Perambalur OR Ariyalur OR Pudukkottai OR Nagapattinam OR Tiruvarur) (expo OR MSME OR tender OR startup OR camp) when:45d')),
    ("EN - South TN Districts",
     gn_en('(Madurai OR Dindigul OR Theni OR Virudhunagar OR Sivaganga OR Ramanathapuram OR Tirunelveli OR Thoothukudi OR Tenkasi OR Kanniyakumari) (expo OR MSME OR tender OR startup OR camp) when:45d')),
    ("TA - South TN Districts",
     gn_ta('(மதுரை OR திருநெல்வேலி OR தூத்துக்குடி OR திண்டுக்கல் OR விருதுநகர் OR கன்னியாகுமரி) (முகாம் OR கண்காட்சி OR டெண்டர் OR தொழில்) when:45d')),
    ("EN - North-East TN Districts",
     gn_en('(Vellore OR Ranipet OR Tirupattur OR Tiruvannamalai OR Villupuram OR Kallakurichi OR Cuddalore OR Kanchipuram OR Chengalpattu OR Tiruvallur) (expo OR MSME OR tender OR startup OR camp) when:45d')),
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
    if not url or "news.google.com" in url:
        return fallback[:450]
    try:
        r = requests.get(url, headers=HEADERS, timeout=5, allow_redirects=True)
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            return fallback[:450]
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        paras = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        body = " ".join(" ".join(p for p in paras if len(p) > 35).split())
        if len(body) > 120:
            return body[:550]
    except Exception:
        pass
    return fallback[:450]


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
        f"You extract Tamil Nadu business, MSME, startup, investment, expo, camp, and tender events. Today is {TODAY}. "
        "Inputs may be in English OR Tamil — ALWAYS output all fields in clear, simple English. "
        "Keep ALL Tamil Nadu expos, trade fairs, investment summits, startup/hackathon/incubator calls, MSME schemes/camps, and open tenders. "
        f"Only skip crime, weather, or pure politics. If an active expo/summit/startup announcement has no exact day in the headline, keep it with event_date = {TODAY} and date_label = 'Check Notice / Upcoming'.\n\n"
        "Return ONLY valid JSON: {\"events\": [...]}.\n"
        "For EACH kept item, output:\n"
        "- idx (int matching input)\n"
        "- title (clear plain-English title, max 85 chars)\n"
        "- category (strictly one of: Marketing, Investment, Startup, Tenders)\n"
        "- district (one of the 38 Tamil Nadu districts, or \"All TN\" if statewide)\n"
        "- town (specific taluk, town, or venue if different from district, else \"\")\n"
        f"- event_date (YYYY-MM-DD of the event or deadline; if upcoming/open and no exact day is stated, use {TODAY} or nearest upcoming date >= {TODAY})\n"
        "- date_label (short human label, e.g. \"18 Dec 2026\" or \"Open / Check Notice\")\n"
        "- summary (1-2 crisp, simple sentences for card preview)\n"
        "- demand_signal (ONLY facts explicitly stated in text like \"500+ exhibitors\", \"Rs 813 Cr project\", \"2,000+ attendees\"; else \"\")\n"
        "- flow (object with 5 ultra-clear, jargon-free strings for basic readers):\n"
        "  - what: 1-2 simple sentences explaining what this event/tender/camp is.\n"
        "  - when_where: Date, timing if mentioned, taluk/town/venue and district.\n"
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
        return parsed if isinstance(parsed, list) else parsed.get("events", [])
    return []


def load_json(path: str, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, type(default)) else default
    except Exception:
        return default


def save_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def collect_candidates(seen_urls: set[str]) -> tuple[list[dict], list[str]]:
    candidates = []
    newly_checked = []
    for source_name, url in RSS_FEEDS:
        if len(candidates) >= MAX_NEW_PER_RUN:
            break
        print(f"Fetching feed: {source_name}")
        added = 0
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                if added >= MAX_PER_FEED or len(candidates) >= MAX_NEW_PER_RUN:
                    break
                link = (entry.get("link") or "").strip()
                title = clean_html(entry.get("title", ""))
                if not link or not title or link in seen_urls:
                    continue
                seen_urls.add(link)
                newly_checked.append(link)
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
                added += 1
        except Exception as e:
            print(f"Feed error ({source_name}): {e}")
    return candidates, newly_checked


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

    archive = load_json(DATA_FILE, [])
    seen_list = load_json(SEEN_FILE, [])
    seen_urls = set(seen_list)
    for ev in archive:
        if ev.get("source_url"):
            seen_urls.add(ev["source_url"])
        for s in ev.get("sources", []):
            if isinstance(s, dict) and s.get("url"):
                seen_urls.add(s["url"])

    candidates, newly_checked = collect_candidates(seen_urls)
    print(f"Collected {len(candidates)} NEW unseen candidates across all 14 feeds.")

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
                district = normalize_district(ev.get("district", "All TN"))
                town = (ev.get("town") or "").strip()
                if town.lower() == district.lower():
                    town = ""
                flow = ev.get("flow") or {}
                item = {
                    "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                    "title": title,
                    "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else "Marketing",
                    "district": district,
                    "town": town,
                    "event_date": ev_date,
                    "date_label": (ev.get("date_label") or ev_date).strip(),
                    "summary": (ev.get("summary") or "").strip(),
                    "demand_signal": (ev.get("demand_signal") or "").strip(),
                    "flow": {
                        "what": (flow.get("what") or ev.get("summary") or "").strip(),
                        "when_where": (flow.get("when_where") or f"{ev_date} · {district}").strip(),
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
        time.sleep(8)

    for old in archive:
        d = old.get("event_date", TODAY)
        old["status"] = "archived" if d < TODAY else "upcoming"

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
    save_json(DATA_FILE, archive)

    updated_seen = (seen_list + newly_checked)[-1500:]
    save_json(SEEN_FILE, updated_seen)
    print(f"Saved {len(archive)} total events to {DATA_FILE} (seen cache: {len(updated_seen)} URLs).")


if __name__ == "__main__":
    main()