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
MAX_PER_FEED = 3
MAX_RSS_NEW_PER_RUN = 25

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

# Non-Chennai + Statewide direct event/chamber/expo sites (real future dates)
DIRECT_EVENT_PAGES = [
    ("TradeFairDates Tamil Nadu", "https://www.tradefairdates.com/Fairs-Tamil-Nadu-R1143-T2-S0.html", "All TN", "Marketing"),
    ("Global Trade Fairs TN", "https://globaltradefairs.com/tradefairs/events_summit_search/india/tamil-nadu", "All TN", "Marketing"),
    ("Global Trade Fairs Madurai", "https://globaltradefairs.com/tradefairs/events/madurai", "Madurai", "Marketing"),
    ("MADITSSIA Madurai", "https://maditssia.com/", "Madurai", "Marketing"),
    ("TradeIndia Hosur", "https://www.tradeindia.com/tradeshows/venue/hosur-exhibition-center/6976/", "Krishnagiri", "Marketing"),
    ("HOSTIA Hosur", "https://www.hostiahosur.com/", "Krishnagiri", "Marketing"),
    ("TradeIndia Coimbatore", "https://www.tradeindia.com/tradeshows/city/coimbatore/228082/upcoming/", "Coimbatore", "Marketing"),
    ("CODISSIA Build Intec", "https://www.buildintec.codissia.com/", "Coimbatore", "Marketing"),
    ("CODISSIA Subcon", "https://www.subcon.codissia.com/", "Coimbatore", "Marketing"),
    ("CODISSIA Agri Intex", "https://agriintex.codissia.com/", "Coimbatore", "Marketing"),
    ("TradeIndia Chennai", "https://www.tradeindia.com/tradeshows/city/chennai/187278/upcoming/", "Chennai", "Marketing"),
    ("EDII-TN IEDP Events", "https://www.editn.in/IEDPmain.html", "All TN", "Startup"),
    ("MSME-DFO Training", "https://msmedi-chennai.gov.in/GARMS_Admin/TrainingProgramme.aspx", "All TN", "Startup"),
    ("CII Tamil Nadu", "https://www.cii.in/States.aspx?StateID=ST00000029&gid=F", "All TN", "Investment"),
    ("StartupTN Events", "https://startuptn.in/", "All TN", "Startup"),
]

# Reclaim TN Tenders API district queries (Zero Groq tokens!)
RECLAIM_QUERIES = [
    ("All TN", ""),
    ("Dharmapuri", "Dharmapuri"),
    ("Salem", "Salem"),
    ("Krishnagiri", "Hosur"),
    ("Madurai", "Madurai"),
    ("Coimbatore", "Coimbatore"),
    ("Tiruchirappalli", "Tiruchirappalli"),
    ("Vellore", "Vellore"),
    ("Erode", "Erode"),
    ("Tirunelveli", "Tirunelveli"),
]

def gn_en(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-IN&gl=IN&ceid=IN:en"

def gn_ta(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=ta&gl=IN&ceid=IN:ta"

RSS_FEEDS = [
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
    ("EN - TN Expos & Trade Fairs",
     gn_en('(Tamil Nadu OR Chennai OR Coimbatore OR Madurai OR Salem) (expo OR "trade fair" OR exhibition OR mela OR conclave) when:30d')),
    ("TA - TN Expos & Camps",
     gn_ta('(தமிழ்நாடு OR சென்னை OR கோவை OR மதுரை OR சேலம்) (தொழில் கண்காட்சி OR வர்த்தக கண்காட்சி OR முகாம்) when:30d')),
    ("EN - TN Investment & MSME",
     gn_en('(Tamil Nadu OR SIPCOT OR TIDCO OR Guidance OR MSME) (summit OR "investor meet" OR conclave OR subsidy OR scheme) when:30d')),
    ("EN - StartupTN & Innovation",
     gn_en('(StartupTN OR "Tamil Nadu startup" OR IIT Madras OR Anna University) (hackathon OR pitch OR "demo day" OR cohort OR summit) when:30d')),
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


def fetch_page_text(url: str, fallback: str, max_chars: int = 550) -> str:
    if not url or "news.google.com" in url:
        return fallback[:max_chars]
    try:
        r = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            return fallback[:max_chars]
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()
        text = " ".join(soup.get_text(" ", strip=True).split())
        if len(text) > 100:
            return text[:max_chars]
    except Exception:
        pass
    return fallback[:max_chars]


def normalize_district(d: str) -> str:
    if not d:
        return "All TN"
    low = d.lower()
    if "hosur" in low:
        return "Krishnagiri"
    if "trichy" in low:
        return "Tiruchirappalli"
    for valid in TN_DISTRICTS:
        if valid.lower() in low:
            return valid
    return d.strip()


def fetch_reclaim_tenders() -> list[dict]:
    """Pull live dated TN tenders from Reclaim API across districts with 0 Groq tokens."""
    events = []
    seen_ids = set()
    for default_dist, q in RECLAIM_QUERIES:
        try:
            params = {"status": "live", "limit": 8}
            if q:
                params["q"] = q
            r = requests.get("https://api.reclaim.city/tenders/v1/tenders", params=params, headers=HEADERS, timeout=12)
            if r.status_code != 200:
                continue
            payload = r.json()
            rows = payload if isinstance(payload, list) else (payload.get("tenders") or payload.get("items") or payload.get("data") or [])
            for row in rows:
                tid = str(row.get("tender_id") or row.get("id") or "").strip()
                title = (row.get("title") or row.get("work_description") or "").strip()
                if not tid or not title or tid in seen_ids:
                    continue
                seen_ids.add(tid)

                raw_close = str(row.get("bid_submission_end_date") or row.get("closing_date") or row.get("close_date") or TODAY)
                ev_date = raw_close[:10] if len(raw_close) >= 10 and raw_close[4] == "-" else TODAY
                if ev_date < TODAY:
                    continue

                org = (row.get("organisation") or row.get("department") or "TN Govt Department").strip()
                loc = (row.get("location") or row.get("district") or default_dist).strip()
                dist = normalize_district(f"{loc} {title} {org}")
                if dist == "All TN" and default_dist != "All TN":
                    dist = default_dist

                val = row.get("tender_value") or row.get("value")
                emd = row.get("emd_amount") or row.get("emd")
                val_str = f"Rs {int(float(val)):,}" if val and str(val).replace(".", "", 1).isdigit() and float(val) > 0 else ""
                emd_str = f"Rs {int(float(emd)):,}" if emd and str(emd).replace(".", "", 1).isdigit() and float(emd) > 0 else "Check notice"

                demand_parts = []
                if val_str:
                    demand_parts.append(f"Tender Value: {val_str}")
                if emd_str != "Check notice":
                    demand_parts.append(f"EMD: {emd_str}")

                url = f"https://tenders.reclaimchennai.city/tender/{tid}"
                events.append({
                    "id": hashlib.md5(tid.encode()).hexdigest()[:12],
                    "title": title[:85],
                    "category": "Tenders",
                    "district": dist,
                    "town": loc if loc.lower() != dist.lower() else "",
                    "event_date": ev_date,
                    "date_label": f"Closes {ev_date}",
                    "summary": f"{org} has invited bids for this tender in {loc or dist}.",
                    "demand_signal": " · ".join(demand_parts),
                    "flow": {
                        "what": f"{title} (Tender ID: {tid}) issued by {org}.",
                        "when_where": f"Closes on {ev_date} · Location: {loc or dist}.",
                        "who": "Eligible registered contractors, suppliers, and MSMEs matching tender class.",
                        "cost_entry": f"Tender Value: {val_str or 'As per BOQ'} · EMD: {emd_str}.",
                        "next_step": "Open the indexed notice below to download BOQ/NIT PDFs and verify on tntenders.gov.in.",
                    },
                    "source_url": url,
                    "source_name": "Reclaim TN Tenders API",
                    "source_count": 1,
                    "sources": [{"name": "Reclaim TN Tenders API", "url": url}],
                    "status": "upcoming",
                    "synced_at": TODAY,
                })
        except Exception as e:
            print(f"Reclaim API error ({q or 'all'}): {e}")
    return events


def get_active_groq_models() -> list[str]:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing.")
    r = requests.get(
        f"{GROQ_BASE}/models",
        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
        timeout=15,
    )
    r.raise_for_status()
    available = {m["id"] for m in r.json().get("data", []) if m.get("active", True)}
    preferred = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "meta-llama/llama-4-scout-17b-16e-instruct",
        "qwen/qwen3-32b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
    ]
    pool = [m for m in preferred if m in available]
    for m in available:
        low = m.lower()
        if m not in pool and not any(x in low for x in ["whisper", "guard", "tts", "playai", "safeguard", "prompt"]):
            pool.append(m)
    if not pool:
        raise RuntimeError(f"No usable text models found: {available}")
    return pool


def call_groq_chat(models_pool: list[str], start_idx: int, system_prompt: str, user_content: str) -> list[dict]:
    for attempt in range(len(models_pool) + 2):
        model = models_pool[(start_idx + attempt) % len(models_pool)]
        payload = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }
        try:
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
                wait_s = min(int(float(r.headers.get("retry-after", "12"))) + 2, 25)
                print(f"429 on {model} — rotating/waiting {wait_s}s...")
                time.sleep(wait_s)
                continue
            if r.status_code == 400:
                print(f"400 on {model} — trying next model...")
                continue
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            return parsed if isinstance(parsed, list) else parsed.get("events", [])
        except Exception as e:
            print(f"Model {model} error: {e}")
            time.sleep(2)
    return []


def extract_direct_venue_events(models_pool: list[str]) -> list[dict]:
    all_events = []
    for idx, (name, url, default_dist, default_cat) in enumerate(DIRECT_EVENT_PAGES):
        print(f"Scanning direct event site: {name}")
        page_text = fetch_page_text(url, "", max_chars=4200)
        if len(page_text) < 120:
            continue

        system_prompt = (
            f"Today is {TODAY}. Extract ALL upcoming events, expos, training programmes, or conferences listed on this webpage ({name}, default district: {default_dist}). "
            f"Include ONLY events whose date is >= {TODAY} (skip already-held past events). "
            "Return ONLY valid JSON: {\"events\": [...]}.\n"
            "Each item MUST have: title (max 85 chars), category (Marketing|Investment|Startup|Tenders), "
            f"district (38 TN districts or {default_dist}), town, event_date (YYYY-MM-DD), date_label, summary (1-2 sentences), "
            "demand_signal (ONLY stated numbers like '2000+ exhibitors', 'Free entry', 'Rs 1000M+ trade value'; else ''), "
            "flow ({what, when_where, who, cost_entry, next_step})."
        )
        evs = call_groq_chat(models_pool, idx, system_prompt, page_text)
        for ev in evs:
            ev_date = (ev.get("event_date") or "").strip()[:10]
            if len(ev_date) != 10 or ev_date < TODAY:
                continue
            title = (ev.get("title") or "").strip()
            if not title:
                continue
            dist = normalize_district(ev.get("district") or default_dist)
            town = (ev.get("town") or "").strip()
            if town.lower() == dist.lower():
                town = ""
            flow = ev.get("flow") or {}
            all_events.append({
                "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                "title": title,
                "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else default_cat,
                "district": dist,
                "town": town,
                "event_date": ev_date,
                "date_label": (ev.get("date_label") or ev_date).strip(),
                "summary": (ev.get("summary") or "").strip(),
                "demand_signal": (ev.get("demand_signal") or "").strip(),
                "flow": {
                    "what": (flow.get("what") or ev.get("summary") or "").strip(),
                    "when_where": (flow.get("when_where") or f"{ev.get('date_label', ev_date)} · {dist}").strip(),
                    "who": (flow.get("who") or "MSMEs, manufacturers, startups, and business owners.").strip(),
                    "cost_entry": (flow.get("cost_entry") or "Check official event website.").strip(),
                    "next_step": (flow.get("next_step") or "Open the official website below to register.").strip(),
                },
                "source_url": url,
                "source_name": name,
                "source_count": 1,
                "sources": [{"name": name, "url": url}],
                "status": "upcoming",
                "synced_at": TODAY,
            })
        time.sleep(3)
    return all_events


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


def collect_rss_candidates(seen_urls: set[str]) -> tuple[list[dict], list[str]]:
    candidates = []
    newly_checked = []
    for source_name, url in RSS_FEEDS:
        if len(candidates) >= MAX_RSS_NEW_PER_RUN:
            break
        print(f"Fetching feed: {source_name}")
        added = 0
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                if added >= MAX_PER_FEED or len(candidates) >= MAX_RSS_NEW_PER_RUN:
                    break
                link = (entry.get("link") or "").strip()
                title = clean_html(entry.get("title", ""))
                if not link or not title or link in seen_urls:
                    continue
                seen_urls.add(link)
                newly_checked.append(link)
                snippet = clean_html(entry.get("summary", "") or entry.get("description", ""))
                pub = (entry.get("published", "") or TODAY)[:16]
                body_text = fetch_page_text(link, snippet, max_chars=450)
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


def merge_events(archive: list[dict], new_events: list[dict]) -> list[dict]:
    for new_ev in new_events:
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
            if new_ev["event_date"] > TODAY and matched["event_date"] == TODAY:
                matched["event_date"] = new_ev["event_date"]
                matched["date_label"] = new_ev["date_label"]
            if len(new_ev["flow"]["what"]) > len(matched.get("flow", {}).get("what", "")):
                matched["flow"] = new_ev["flow"]
        else:
            archive.append(new_ev)
    return archive


def main():
    models_pool = get_active_groq_models()
    print(f"Active Groq models rotating: {models_pool}")

    archive = load_json(DATA_FILE, [])
    seen_list = load_json(SEEN_FILE, [])
    seen_urls = set(seen_list)
    for ev in archive:
        if ev.get("source_url"):
            seen_urls.add(ev["source_url"])

    # 1. Zero-Groq Live District Tenders (Reclaim API)
    reclaim_events = fetch_reclaim_tenders()
    print(f"Fetched {len(reclaim_events)} live dated tenders from Reclaim API.")

    # 2. Direct statewide & Tier-2/3 expo/chamber/training pages
    direct_events = extract_direct_venue_events(models_pool)
    print(f"Extracted {len(direct_events)} dated events from direct sites.")

    # 3. Regional EN + TA RSS feeds
    candidates, newly_checked = collect_rss_candidates(seen_urls)
    print(f"Collected {len(candidates)} NEW unseen RSS candidates.")

    rss_events = []
    rss_system_prompt = (
        f"You extract Tamil Nadu business, MSME, startup, investment, expo, camp, and tender events. Today is {TODAY}. "
        "Inputs may be in English OR Tamil — ALWAYS output all fields in clear, simple English. "
        "Keep ALL Tamil Nadu expos, trade fairs, investment summits, startup/hackathon/incubator calls, MSME schemes/camps, and open tenders. "
        f"Only skip crime, weather, or pure politics. If no exact future day is stated, use {TODAY} and date_label = 'Open / Check Notice'.\n\n"
        "Return ONLY valid JSON: {\"events\": [...]}.\n"
        "For EACH kept item: idx, title (max 85 chars), category (Marketing|Investment|Startup|Tenders), district (38 TN districts or All TN), "
        "town, event_date (YYYY-MM-DD), date_label, summary (1-2 sentences), demand_signal (ONLY stated numbers/scale, else \"\"), "
        "flow ({what, when_where, who, cost_entry, next_step})."
    )

    for b_idx, i in enumerate(range(0, len(candidates), BATCH_SIZE)):
        batch = candidates[i:i + BATCH_SIZE]
        compact = [
            {"idx": j, "source": it["source_name"], "published": it["published"], "title": it["raw_title"], "details": it["body_text"]}
            for j, it in enumerate(batch)
        ]
        print(f"Processing RSS batch {b_idx + 1} ({len(batch)} items)...")
        res = call_groq_chat(models_pool, b_idx, rss_system_prompt, json.dumps(compact, ensure_ascii=False))
        for ev in res:
            idx = ev.get("idx")
            if idx is None or not (0 <= idx < len(batch)):
                continue
            src = batch[idx]
            title = (ev.get("title") or src["raw_title"]).strip()
            ev_date = (ev.get("event_date") or TODAY).strip()[:10]
            if len(ev_date) != 10 or ev_date[4] != "-":
                ev_date = TODAY
            dist = normalize_district(ev.get("district", "All TN"))
            town = (ev.get("town") or "").strip()
            if town.lower() == dist.lower():
                town = ""
            flow = ev.get("flow") or {}
            rss_events.append({
                "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                "title": title,
                "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else "Marketing",
                "district": dist,
                "town": town,
                "event_date": ev_date,
                "date_label": (ev.get("date_label") or ev_date).strip(),
                "summary": (ev.get("summary") or "").strip(),
                "demand_signal": (ev.get("demand_signal") or "").strip(),
                "flow": {
                    "what": (flow.get("what") or ev.get("summary") or "").strip(),
                    "when_where": (flow.get("when_where") or f"{ev_date} · {dist}").strip(),
                    "who": (flow.get("who") or "MSMEs, business owners, and relevant professionals.").strip(),
                    "cost_entry": (flow.get("cost_entry") or "Not stated in notice — check official link.").strip(),
                    "next_step": (flow.get("next_step") or "Open the original source link for full details.").strip(),
                },
                "source_url": src["source_url"],
                "source_name": src["source_name"],
                "source_count": 1,
                "sources": [{"name": src["source_name"], "url": src["source_url"]}],
                "status": "archived" if ev_date < TODAY else "upcoming",
                "synced_at": TODAY,
            })
        time.sleep(3)

    for old in archive:
        d = old.get("event_date", TODAY)
        old["status"] = "archived" if d < TODAY else "upcoming"

    archive = merge_events(archive, reclaim_events + direct_events + rss_events)
    archive.sort(key=lambda x: (x.get("status") != "upcoming", x.get("event_date", "9999-99-99")))
    save_json(DATA_FILE, archive)

    updated_seen = (seen_list + newly_checked)[-1500:]
    save_json(SEEN_FILE, updated_seen)
    print(f"Saved {len(archive)} total events to {DATA_FILE} (seen cache: {len(updated_seen)} URLs).")


if __name__ == "__main__":
    main()