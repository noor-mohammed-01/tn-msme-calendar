import difflib
import json
import os
import re
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote_plus
import feedparser
import requests
from bs4 import BeautifulSoup

IST = timezone(timedelta(hours=5, minutes=30))
NOW_IST = datetime.now(IST)
TODAY = NOW_IST.strftime("%Y-%m-%d")

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_PATH = ROOT / "data" / "events_archive.json"

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
BATCH_SIZE = 10

# Broad queries across Marketing, Investment, Startups & Tenders covering all TN regions
FEED_QUERIES = [
    ("Marketing & Expos (TN)", '("trade fair" OR "industrial expo" OR "exhibition" OR "buyer seller meet" OR "MSME expo") ("Tamil Nadu" OR Chennai OR Coimbatore OR Madurai OR Salem OR Trichy OR Hosur) (2026 OR 2027)'),
    ("Investment & Summits (TN)", '("investor summit" OR "investment conclave" OR "MSME conclave" OR "TIIC" OR "SIDBI" OR "industrial summit") ("Tamil Nadu" OR Chennai OR Coimbatore OR Krishnagiri OR Dharmapuri) (2026 OR 2027)'),
    ("Startup & Tech (TN)", '("startup" OR "StartupTN" OR "hackathon" OR "founder" OR "demo day" OR "pitch") ("Tamil Nadu" OR Chennai OR Coimbatore OR Madurai OR Hosur OR Trichy) (upcoming OR register OR 2026 OR 2027)'),
    ("Tenders & Procurement (TN)", '("floats tender" OR "invites tender" OR "e-tender" OR "GeM" OR "procurement") ("Tamil Nadu" OR Chennai OR Coimbatore OR Madurai OR Trichy OR Dharmapuri OR Thoothukudi) (2026 OR 2027)'),
    ("North-West & South TN", '(Dharmapuri OR Krishnagiri OR Hosur OR Vellore OR Tirunelveli OR Erode OR Tiruppur) (expo OR summit OR workshop OR tender OR MSME) (2026 OR 2027)'),
]

DIRECT_FEEDS = [
    ("PIB Chennai", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
]


def pick_active_groq_model() -> str:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY environment variable is missing.")
    r = requests.get(GROQ_MODELS_URL, headers={"Authorization": f"Bearer {GROQ_API_KEY}"}, timeout=15)
    r.raise_for_status()
    ids = [m["id"] for m in r.json().get("data", []) if m.get("id")]
    preferred = [
        "llama-3.1-8b-instant",
        "llama-3.3-70b-versatile",
        "qwen/qwen3-32b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
    ]
    for p in preferred:
        if p in ids:
            return p
    for mid in ids:
        low = mid.lower()
        if not any(bad in low for bad in ("whisper", "guard", "tts", "orpheus", "safeguard")):
            return mid
    raise RuntimeError(f"No usable text model found. Available: {ids}")


def build_google_news_rss(query: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    return " ".join(BeautifulSoup(raw, "html.parser").get_text(" ").split())[:280]


def load_archive() -> list[dict]:
    if not ARCHIVE_PATH.exists():
        return []
    try:
        return json.loads(ARCHIVE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_archive(items: list[dict]) -> None:
    ARCHIVE_PATH.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVE_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def refresh_statuses(items: list[dict]) -> list[dict]:
    for item in items:
        d = item.get("event_date", "")
        item["status"] = "upcoming" if (d and d >= TODAY) else "archived"
    return items


def parse_json_safe(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return json.loads(match.group(0) if match else text)


def find_similar_index(archive: list[dict], new_title: str, new_district: str) -> int | None:
    t1 = new_title.lower().strip()
    for idx, existing in enumerate(archive):
        if existing.get("district") != new_district:
            continue
        t2 = existing.get("title", "").lower().strip()
        if difflib.SequenceMatcher(None, t1, t2).ratio() >= 0.72:
            return idx
    return None


def extract_batch_with_groq(model: str, batch: list[dict]) -> list[dict]:
    compact_input = [
        {
            "idx": i,
            "hint": c["region_hint"],
            "source": c["source_name"],
            "published": c["published"],
            "title": c["title"],
            "snippet": c["snippet"],
        }
        for i, c in enumerate(batch)
    ]

    prompt = f"""Today is {TODAY} (IST). Filter these Tamil Nadu business announcements.
Keep items that are upcoming or currently open: trade expos, marketing/MSME workshops, investor summits, startup events, or open tenders/schemes on or after {TODAY}.
If a headline clearly announces an upcoming/open event or tender this month/next month without an exact day in the snippet, estimate the date from the month or published date (e.g. if published 2026-12-13 and says "this week" or "open", use {TODAY} or the stated future date). Skip clearly past recaps or unrelated crime/politics.

Return ONLY valid JSON: {{"items": [...]}} where each object has:
- "idx": integer matching input
- "title": crisp plain-English headline (max 12 words)
- "summary": 2 short, zero-jargon sentences explaining what it is and who should care
- "event_date": "YYYY-MM-DD" (on or after {TODAY})
- "district": exact Tamil Nadu district (e.g. "Chennai", "Coimbatore", "Dharmapuri", "Krishnagiri", "Madurai", "Salem", "Tiruchirappalli", "Thoothukudi", "Erode", "Tiruppur") or "Statewide" or "Online"
- "locality": town/area if mentioned (e.g. "Hosur"), else ""
- "category": one of ["Marketing", "Investment", "Tenders", "Startup"]
- "entry_type": one of ["Free", "Paid", "Registration Required", "Check Notice"]
- "demand_signal": short factual scale/interest note ONLY if stated in text (e.g. "100+ exhibitors", "₹270 Cr tender", "Registrations open", "Multi-day expo"), else ""

Input:
{json.dumps(compact_input, ensure_ascii=False)}"""

    for attempt in range(3):
        resp = requests.post(
            GROQ_CHAT_URL,
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": model,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": "Return strict JSON only: {\"items\": [...]}."},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=45,
        )
        if resp.status_code == 429:
            wait_sec = int(float(resp.headers.get("retry-after", "20"))) + 2
            print(f"[rate-limit] Waiting {wait_sec}s...")
            time.sleep(wait_sec)
            continue
        if not resp.ok:
            raise RuntimeError(f"{resp.status_code} {resp.text[:200]}")

        content = resp.json()["choices"][0]["message"]["content"]
        parsed = parse_json_safe(content).get("items", [])

        results = []
        for entry in parsed:
            idx = entry.get("idx")
            if idx is None or not (0 <= idx < len(batch)):
                continue
            event_date = str(entry.get("event_date", "")).strip()
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", event_date) or event_date < TODAY:
                continue
            src = batch[idx]
            results.append({
                "id": str(abs(hash(src["source_url"])))[:10],
                "title": str(entry.get("title", src["title"])).strip(),
                "summary": str(entry.get("summary", "")).strip(),
                "event_date": event_date,
                "district": str(entry.get("district", "Statewide")).strip(),
                "locality": str(entry.get("locality", "")).strip(),
                "category": str(entry.get("category", "Marketing")).strip(),
                "entry_type": str(entry.get("entry_type", "Registration Required")).strip(),
                "demand_signal": str(entry.get("demand_signal", "")).strip(),
                "source_count": 1,
                "source_name": src["source_name"],
                "source_url": src["source_url"],
                "fetched_at": NOW_IST.isoformat(timespec="seconds"),
                "status": "upcoming",
            })
        return results
    return []


def collect_candidates() -> list[dict]:
    candidates = []
    feeds = [(name, build_google_news_rss(q)) for name, q in FEED_QUERIES] + DIRECT_FEEDS

    for label, url in feeds:
        try:
            parsed = feedparser.parse(url)
            for entry in parsed.entries[:8]:
                link = getattr(entry, "link", "").strip()
                title = getattr(entry, "title", "").strip()
                published = getattr(entry, "published", "")[:16]
                summary = clean_html(getattr(entry, "summary", ""))
                source_obj = getattr(entry, "source", None)
                source_name = getattr(source_obj, "title", label) if source_obj else label
                if link and title:
                    candidates.append({
                        "title": title,
                        "snippet": summary,
                        "published": published,
                        "source_name": source_name,
                        "source_url": link,
                        "region_hint": label,
                    })
        except Exception as exc:
            print(f"[warn] Feed failed ({label}): {exc}")
    return candidates


def main() -> None:
    model = pick_active_groq_model()
    print(f"Using Groq model: {model}")

    archive = load_archive()
    seen_urls = {item["source_url"] for item in archive if "source_url" in item}

    candidates = [c for c in collect_candidates() if c["source_url"] not in seen_urls]
    print(f"New candidates to process: {len(candidates)} (already archived: {len(seen_urls)})")

    added = 0
    merged = 0
    for i in range(0, len(candidates), BATCH_SIZE):
        batch = candidates[i:i + BATCH_SIZE]
        try:
            extracted = extract_batch_with_groq(model, batch)
            for item in extracted:
                if item["source_url"] in seen_urls:
                    continue
                seen_urls.add(item["source_url"])

                dup_idx = find_similar_index(archive, item["title"], item["district"])
                if dup_idx is not None:
                    archive[dup_idx]["source_count"] = archive[dup_idx].get("source_count", 1) + 1
                    merged += 1
                    print(f"[~] Merged duplicate into: {archive[dup_idx]['title']} (sources: {archive[dup_idx]['source_count']})")
                else:
                    archive.append(item)
                    added += 1
                    print(f"[+] {item['event_date']} | {item['district']} | {item['category']} | {item['title']}")
        except Exception as exc:
            print(f"[error] Batch {i // BATCH_SIZE + 1} failed: {exc}")
        time.sleep(10)

    archive = refresh_statuses(archive)
    archive.sort(key=lambda x: (-x.get("source_count", 1), x.get("event_date", "")))
    save_archive(archive)
    print(f"Done. Added {added}, merged {merged} duplicates. Total archived: {len(archive)}")


if __name__ == "__main__":
    main()