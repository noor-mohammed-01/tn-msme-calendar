import datetime
import hashlib
import html as html_lib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ARCHIVE_FILE = DATA_DIR / "events_archive.json"
SEEN_FILE = DATA_DIR / "seen_urls.json"

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
TODAY_IST = datetime.datetime.now(IST).strftime("%Y-%m-%d")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

VALID_CATEGORIES = {
    "Tenders",
    "Marketing",
    "Govt Schemes & Subsidies",
    "Startup",
    "Investment",
}

TN_DISTRICTS = [
    "Ariyalur", "Chengalpattu", "Chennai", "Coimbatore", "Cuddalore",
    "Dharmapuri", "Dindigul", "Erode", "Kallakurichi", "Kancheepuram",
    "Kanniyakumari", "Karur", "Krishnagiri", "Madurai", "Mayiladuthurai",
    "Nagapattinam", "Namakkal", "Nilgiris", "Perambalur", "Pudukkottai",
    "Ramanathapuram", "Ranipet", "Salem", "Sivaganga", "Tenkasi",
    "Thanjavur", "Theni", "Thoothukudi", "Tiruchirappalli", "Tirunelveli",
    "Tirupattur", "Tiruppur", "Tiruvallur", "Tiruvannamalai", "Tiruvarur",
    "Vellore", "Villupuram", "Virudhunagar", "Statewide (All TN)"
]

DIRECT_EVENT_PAGES = [
    # Chambers, MSME & Startups
    {"name": "CII Tamil Nadu Events", "url": "https://www.cii.in/Events.aspx?SectorID=&ty=N&StateID=ST00000029&id=ST00000029"},
    {"name": "CII Tamil Nadu Projects & Workshops", "url": "https://www.cii.in/Projects.aspx?SectorID=&ty=N&gid=F&StateID=ST00000029&id=ST00000029"},
    {"name": "MADITSSIA Madurai Events", "url": "https://www.maditssia.com/events/"},
    {"name": "NABARD MABIF Madurai", "url": "https://www.mabif.com/events/"},
    {"name": "MSME-DFO Training", "url": "https://msmedi-chennai.gov.in/GARMS_Admin/TrainingProgramme.aspx"},
    {"name": "Startup Grants India (StartupTN)", "url": "https://www.startupgrantsindia.com/providers/startuptn"},

    # Govt Schemes, Rural, Taluk & District Portals (New in v1.2)
    {"name": "FaMeTN Events", "url": "https://www.fametn.com/events"},
    {"name": "FaMeTN RAMP VDP", "url": "https://www.fametn.com/ramp/vdp"},
    {"name": "EDII-TN Schemes & Training", "url": "https://www.editn.in/"},
    {"name": "TN MSME Online Portal", "url": "https://www.msmeonline.tn.gov.in/"},
    {"name": "TAHDCO Events & Expos", "url": "https://tahdco.com/events"},
    {"name": "TN Chamber CTF 2026 (Madurai)", "url": "https://www.tnchamber.in/ctf-2026"},
    {"name": "TN DEO District Job Melas", "url": "https://www.tnprivatejobs.tn.gov.in/Home/job_mela"},
    {"name": "PIB Chennai MSME Releases", "url": "https://www.pib.gov.in/indexd.aspx?reg=6&lang=1"},
    {"name": "NRT Day Exhibition TN", "url": "https://nrtamils.tn.gov.in/nrtday/"},
    {"name": "Coimbatore NIC Press Releases", "url": "https://coimbatore.nic.in/category/press-release/"},
    {"name": "Salem NIC Notices", "url": "https://salem.nic.in/"},
    {"name": "Dharmapuri NIC Portal", "url": "https://dharmapuri.nic.in/"},
    {"name": "Krishnagiri NIC Portal", "url": "https://krishnagiri.nic.in/"},
    {"name": "Madurai NIC Portal", "url": "https://madurai.nic.in/"},
    {"name": "Tiruppur NIC Portal", "url": "https://tiruppur.nic.in/"},
    {"name": "Erode NIC Portal", "url": "https://erode.nic.in/"},
    {"name": "Karur NIC Portal", "url": "https://karur.nic.in/"},
    {"name": "Virudhunagar NIC Portal", "url": "https://virudhunagar.nic.in/"},
    {"name": "Thanjavur NIC Portal", "url": "https://thanjavur.nic.in/"},
    {"name": "Tirunelveli NIC Portal", "url": "https://tirunelveli.nic.in/"},

    # Trade Fairs & Expos
    {"name": "TradeIndia Chennai Tradeshows", "url": "https://www.tradeindia.com/tradeshows/city/chennai/187278/"},
    {"name": "TradeIndia Coimbatore Tradeshows", "url": "https://www.tradeindia.com/tradeshows/city/coimbatore/228082/"},
    {"name": "TradeIndia Hosur", "url": "https://www.tradeindia.com/tradeshows/venue/hosur-exhibition-center/6976/"},
    {"name": "Chennai Trade Centre (TheExpoCo)", "url": "https://www.theexpoco.com/venue/chennai-trade-centre"},
    {"name": "Leadline CODISSIA Coimbatore", "url": "https://www.leadline.in/venues/codissia-coimbatore"},
    {"name": "Leadline Coimbatore Tradeshows", "url": "https://www.leadline.in/trade-shows/coimbatore"},
    {"name": "AllEvents Chennai Business", "url": "https://allevents.in/chennai/business"},
    {"name": "AllEvents Coimbatore Business", "url": "https://allevents.in/coimbatore/business"},
    {"name": "AllEvents Coimbatore Exhibitions", "url": "https://allevents.in/coimbatore/exhibitions"},
    {"name": "Global Trade Fairs TN", "url": "https://www.globaltradefairs.com/tradefairs/events_summit_search/india/tamil-nadu"},
    {"name": "CODISSIA Subcon", "url": "https://subcon.codissia.com/"},
    {"name": "Franchise India Events (TN)", "url": "https://www.franchiseindia.in/event.php"},

    # MSME Tenders
    {"name": "InfraLens TN Tenders", "url": "https://tenders.infralens.in/tamil-nadu-tenders"},
    {"name": "InfraLens TN Rural Tenders", "url": "https://tenders.infralens.in/browse/rural/tamil-nadu"},
    {"name": "TenderDetail TN Hub", "url": "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders"},
    {"name": "TenderDetail Salem", "url": "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/salem-tenders"},
    {"name": "TenderDetail Tiruppur", "url": "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/tiruppur-tenders"},
    {"name": "TenderDetail Dharmapuri", "url": "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/dharmapuri-district-tenders"},
    {"name": "TenderKart Shops & Stalls TN", "url": "https://www.tenderkart.in/tenders/shops-stalls/tamil-nadu/active"},
    {"name": "TamilNaduTenders Exhibition", "url": "https://www.tamilnadutenders.in/quicksearch.aspx?st=qs&o=1&si=2&tt=&SerCat=4&SerText=Exhibition%2FEvent+Management&tenders=Exhibition%2FEvent+Management+tenders"},
    {"name": "TamilNadu-Tenders.co.in", "url": "https://www.tamilnadu-tenders.co.in/"},
]

RSS_FEEDS = [
    ("EN - TN Expos & Trade Fairs", "https://news.google.com/rss/search?q=Tamil+Nadu+MSME+expo+OR+trade+fair+OR+exhibition+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("TA - TN Expos & Camps", "https://news.google.com/rss/search?q=%E0%AE%A4%E0%AE%AE%E0%AE%BF%E0%AE%B4%E0%AF%8D%E0%AE%A8%E0%AE%BE%E0%AE%9F%E0%AF%81+%E0%AE%95%E0%AE%A3%E0%AF%8D%E0%AE%95%E0%AE%BE%E0%AE%9F%E0%AF%8D%E0%AE%9A%E0%AE%BF+OR+%E0%AE%95%E0%AE%9F%E0%AE%A9%E0%AF%8D+%E0%AE%AE%E0%AF%81%E0%AE%95%E0%AE%BE%E0%AE%AE%E0%AF%8D+when:7d&hl=ta-IN&gl=IN&ceid=IN:ta"),
    ("EN - TN Investment & MSME", "https://news.google.com/rss/search?q=Tamil+Nadu+MSME+subsidy+OR+NEEDS+OR+UYEGP+OR+TNRTP+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("TA - TN MSME & Industry", "https://news.google.com/rss/search?q=%E0%AE%AE%E0%AE%BE%E0%AE%A8%E0%AE%BF%E0%AE%B2+%E0%AE%9A%E0%AE%BF%E0%AE%B1%E0%AF%81+%E0%AE%A4%E0%AF%8A%E0%AE%B4%E0%AE%BF%E0%AE%B2%E0%AF%8D+OR+%E0%AE%AE%E0%AE%BE%E0%AE%A9%E0%AE%BF%E0%AE%AF%E0%AE%AE%E0%AF%8D+when:7d&hl=ta-IN&gl=IN&ceid=IN:ta"),
    ("EN - West & North TN MSME", "https://news.google.com/rss/search?q=(Coimbatore+OR+Tiruppur+OR+Erode+OR+Salem+OR+Hosur+OR+Dharmapuri)+MSME+OR+expo+OR+camp+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("EN - Central & Delta TN MSME", "https://news.google.com/rss/search?q=(Trichy+OR+Thanjavur+OR+Karur+OR+Pudukkottai+OR+Ariyalur)+MSME+OR+expo+OR+camp+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
    ("EN - South TN MSME", "https://news.google.com/rss/search?q=(Madurai+OR+Tirunelveli+OR+Thoothukudi+OR+Virudhunagar+OR+Tenkasi+OR+Theni)+MSME+OR+expo+OR+camp+when:7d&hl=en-IN&gl=IN&ceid=IN:en"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
}


def clean_iso_date(value) -> str:
    s = str(value or "").strip()[:10]
    return s if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else ""


def make_event_id(ev: dict) -> str:
    existing_id = str(ev.get("id") or "").strip()
    if existing_id:
        return existing_id
    raw = (
        f"{(ev.get('title') or '').strip().lower()}|"
        f"{clean_iso_date(ev.get('event_date'))}|"
        f"{(ev.get('district') or '').strip().lower()}"
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def compute_effective_status(ev: dict, today_ist: str = TODAY_IST) -> str:
    start_d = clean_iso_date(ev.get("event_date"))
    end_d = clean_iso_date(ev.get("end_date"))
    cutoff_d = end_d if end_d else start_d
    if not cutoff_d:
        return ev.get("status") if ev.get("status") in {"upcoming", "archived"} else "upcoming"
    return "archived" if cutoff_d < today_ist else "upcoming"


def fetch_url(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return raw.decode("utf-8", errors="replace")


def html_to_clean_text_with_links(raw_html: str, base_url: str) -> str:
    cleaned = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)

    def repl_a(match):
        href = match.group(1) or ""
        inner = re.sub(r"<[^>]+>", " ", match.group(2) or "")
        inner = re.sub(r"\s+", " ", html_lib.unescape(inner)).strip()
        if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
            abs_url = urllib.parse.urljoin(base_url, href)
            return f" {inner} [LINK: {abs_url}] "
        return f" {inner} "

    cleaned = re.sub(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', repl_a, cleaned, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", cleaned)
    text = html_lib.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def get_active_gemini_models() -> list[str]:
    if not GEMINI_API_KEY:
        return []
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}"
    try:
        data = json.loads(fetch_url(url, timeout=15))
        models = []
        for m in data.get("models", []):
            name = m.get("name", "").replace("models/", "")
            methods = m.get("supportedGenerationMethods", [])
            if "generateContent" not in methods:
                continue
            if "flash" not in name.lower():
                continue
            if any(bad in name.lower() for bad in ["3.7", "3.8", "thinking", "audio", "tts", "image", "2.5"]):
                continue
            models.append(name)

        def sort_key(n: str):
            if "3.5-flash" in n and "lite" not in n:
                return (0, n)
            if "3.5-flash-lite" in n:
                return (1, n)
            if "3.6-flash" in n:
                return (2, n)
            return (3, n)

        models.sort(key=sort_key)
        return models[:4] if models else ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
    except Exception:
        return ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


ACTIVE_MODELS = get_active_gemini_models()
LAST_CALL_TS = 0.0


def call_gemini_json(prompt: str) -> list[dict]:
    global LAST_CALL_TS
    if not ACTIVE_MODELS or not GEMINI_API_KEY:
        return []

    dead_models = set()
    for _round_idx in range(3):
        for model in list(ACTIVE_MODELS):
            if model in dead_models:
                continue
            elapsed = time.time() - LAST_CALL_TS
            if elapsed < 6.5:
                time.sleep(6.5 - elapsed)

            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            LAST_CALL_TS = time.time()
            try:
                with urllib.request.urlopen(req, timeout=150) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                    txt = res["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(txt)
                    return parsed if isinstance(parsed, list) else parsed.get("events", [])
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    dead_models.add(model)
                    continue
                if e.code in (429, 503):
                    print(f"  -> {model} HTTP {e.code}, cooling down 25s...")
                    time.sleep(25)
                    continue
                return []
            except Exception:
                continue
    return []


def normalize_item(item: dict, fallback_source: str, fallback_url: str) -> dict | None:
    title = (item.get("title") or "").strip()
    date_str = clean_iso_date(item.get("event_date"))
    if not title or not date_str:
        return None

    end_str = clean_iso_date(item.get("end_date"))
    if end_str and end_str < date_str:
        end_str = ""

    cat = item.get("category", "Marketing")
    if cat not in VALID_CATEGORIES:
        cat = "Govt Schemes & Subsidies" if "scheme" in cat.lower() or "subsid" in cat.lower() else "Marketing"

    dist = item.get("district", "Statewide (All TN)")
    if dist not in TN_DISTRICTS:
        dist = "Statewide (All TN)"

    flow = item.get("flow") or {}
    record = {
        "title": title,
        "event_date": date_str,
        "district": dist,
        "town": (item.get("town") or dist).strip(),
        "category": cat,
        "status": "archived" if (end_str or date_str) < TODAY_IST else "upcoming",
        "summary": (item.get("summary") or title).strip(),
        "demand_signal": (item.get("demand_signal") or "Verified TN MSME Opportunity").strip(),
        "source_name": (item.get("source_name") or fallback_source).strip(),
        "source_url": (item.get("source_url") or fallback_url).strip(),
        "flow": {
            "what": (flow.get("what") or item.get("summary") or title).strip(),
            "when_where": (flow.get("when_where") or f"{date_str} · {dist}").strip(),
            "who": (flow.get("who") or "Tamil Nadu MSMEs, startups & entrepreneurs").strip(),
            "cost_entry": (flow.get("cost_entry") or "Check official portal").strip(),
            "how_to_apply": (flow.get("how_to_apply") or "Open official source link").strip(),
        },
    }
    if end_str:
        record["end_date"] = end_str
    if item.get("date_label"):
        record["date_label"] = str(item["date_label"]).strip()
    if item.get("id"):
        record["id"] = str(item["id"]).strip()
    record["id"] = make_event_id(record)
    return record


def fetch_reclaim_tenders() -> list[dict]:
    url = "https://api.reclaim.city/tenders/v1/tenders?status=live&limit=12"
    try:
        data = json.loads(fetch_url(url, timeout=20))
        items = data.get("data", []) if isinstance(data, dict) else data
        out = []
        for t in items:
            title = (t.get("title") or t.get("work_description") or "").strip()
            closing = clean_iso_date(t.get("closing_date") or t.get("submission_end_date"))
            if not title or not closing:
                continue
            dist = (t.get("district") or "Statewide (All TN)").strip()
            if dist not in TN_DISTRICTS:
                dist = "Statewide (All TN)"
            val = t.get("estimated_value") or t.get("tender_value") or "See tender notice"
            rec = {
                "title": title[:160],
                "event_date": closing,
                "end_date": closing,
                "district": dist,
                "town": dist,
                "category": "Tenders",
                "status": "archived" if closing < TODAY_IST else "upcoming",
                "summary": f"Live Tamil Nadu public tender closing {closing}. Value: {val}.",
                "demand_signal": "Live Govt Tender",
                "source_name": "Reclaim API",
                "source_url": t.get("source_url") or t.get("url") or "https://reclaim.city/",
                "flow": {
                    "what": title,
                    "when_where": f"Closes {closing} · {dist}, Tamil Nadu",
                    "who": "Registered MSME contractors, suppliers & service providers",
                    "cost_entry": str(val),
                    "how_to_apply": "Review tender documents and submit bid via official portal before closing date.",
                },
            }
            rec["id"] = make_event_id(rec)
            out.append(rec)
        print(f"Fetched {len(out)} live dated tenders from Reclaim API.")
        return out
    except Exception as e:
        print(f"Reclaim API error: {e}")
        return []


def extract_json_ld_allevents(raw_html: str, source_name: str, fallback_url: str) -> list[dict]:
    blocks = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', raw_html, flags=re.S | re.I)
    out = []
    for b in blocks:
        try:
            obj = json.loads(b.strip())
            candidates = obj if isinstance(obj, list) else [obj]
            for c in candidates:
                if c.get("@type") != "Event":
                    continue
                name = (c.get("name") or "").strip()
                sd = clean_iso_date(c.get("startDate"))
                if not name or not sd:
                    continue
                ed = clean_iso_date(c.get("endDate"))
                if ed and ed < sd:
                    ed = ""
                loc_obj = c.get("location") or {}
                addr = loc_obj.get("address") or {}
                city = (addr.get("addressLocality") or "").strip()
                dist = "Coimbatore" if "coimbatore" in source_name.lower() else ("Chennai" if "chennai" in source_name.lower() else "Statewide (All TN)")
                rec = {
                    "title": name,
                    "event_date": sd,
                    "district": dist,
                    "town": city or dist,
                    "category": "Marketing",
                    "status": "archived" if (ed or sd) < TODAY_IST else "upcoming",
                    "summary": (c.get("description") or name)[:240],
                    "demand_signal": "Business Expo / Networking",
                    "source_name": source_name,
                    "source_url": c.get("url") or fallback_url,
                    "flow": {
                        "what": name,
                        "when_where": f"{sd} · {loc_obj.get('name') or city or dist}",
                        "who": "MSME owners, B2B buyers, exhibitors & founders",
                        "cost_entry": "Check registration link",
                        "how_to_apply": "Open event page to register or book stall.",
                    },
                }
                if ed:
                    rec["end_date"] = ed
                rec["id"] = make_event_id(rec)
                out.append(rec)
        except Exception:
            continue
    return out


def extract_direct_sites() -> list[dict]:
    extracted = []
    for site in DIRECT_EVENT_PAGES:
        print(f"Scanning direct event site: {site['name']}")
        try:
            raw_html = fetch_url(site["url"], timeout=22)
        except Exception:
            print("  -> Blocked or empty HTML (skipped)")
            continue

        if "allevents.in" in site["url"]:
            jsonld = extract_json_ld_allevents(raw_html, site["name"], site["url"])
            if jsonld:
                print(f"  -> Extracted {len(jsonld)} structured JSON-LD events (0 tokens)")
                extracted.extend(jsonld)
                continue

        text = html_to_clean_text_with_links(raw_html, site["url"])
        if len(text) < 120:
            print("  -> JS-rendered or minimal text (<120 chars, skipped)")
            continue

        prompt = f"""Extract Tamil Nadu MSME events, tenders, expos, training camps, or government schemes/subsidies from this webpage text.
Today's IST date is {TODAY_IST}. Only include items with an explicit date (YYYY-MM-DD).
Valid categories: "Tenders", "Marketing", "Govt Schemes & Subsidies", "Startup", "Investment".
Valid districts: {', '.join(TN_DISTRICTS)}.
Use exact [LINK: url] deep-links from the text for source_url whenever present; otherwise use {site['url']}.
Return a JSON array of objects with keys:
title, event_date (YYYY-MM-DD), end_date (YYYY-MM-DD or ""), district, town, category, summary, demand_signal, source_name, source_url,
flow: {{what, when_where, who, cost_entry, how_to_apply}}.

SOURCE: {site['name']} ({site['url']})
TEXT:
{text[:11000]}"""

        rows = call_gemini_json(prompt)
        valid = []
        for r in rows:
            n = normalize_item(r, site["name"], site["url"])
            if n:
                valid.append(n)
        print(f"  -> Gemini extracted {len(valid)} MSME items")
        extracted.extend(valid)
    return extracted


def extract_rss_events(seen_urls: set[str]) -> tuple[list[dict], set[str]]:
    candidates = []
    for label, rss_url in RSS_FEEDS:
        print(f"Fetching feed: {label}")
        try:
            xml_text = fetch_url(rss_url, timeout=20)
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item")[:8]:
                link = (item.findtext("link") or "").strip()
                title = (item.findtext("title") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                if link and link not in seen_urls:
                    candidates.append({"title": title, "link": link, "pubDate": pub, "feed": label})
        except Exception:
            continue

    print(f"Collected {len(candidates)} NEW unseen RSS candidates.")
    results = []
    for i in range(0, len(candidates), 5):
        batch = candidates[i:i + 5]
        print(f"Processing RSS batch {i // 5 + 1} ({len(batch)} items)...")
        prompt = f"""Filter and convert these Tamil Nadu news items into MSME events/schemes/tenders ONLY if they represent an actionable MSME expo, camp, subsidy scheme, training, or tender with a clear date (YYYY-MM-DD). Skip generic political news.
Today's IST date is {TODAY_IST}.
Valid categories: "Tenders", "Marketing", "Govt Schemes & Subsidies", "Startup", "Investment".
Return a JSON array with keys: title, event_date, end_date, district, town, category, summary, demand_signal, source_name, source_url, flow: {{what, when_where, who, cost_entry, how_to_apply}}.
ITEMS:
{json.dumps(batch, ensure_ascii=False)}"""
        rows = call_gemini_json(prompt)
        batch_links = {c["title"].strip().lower(): c["link"] for c in batch if c.get("title")}
        fallback_link = batch[0]["link"] if batch else ""
        for r in rows:
            matched_url = batch_links.get((r.get("title") or "").strip().lower()) or fallback_link
            n = normalize_item(r, "TN News RSS", matched_url)
            if n:
                results.append(n)
        for b in batch:
            seen_urls.add(b["link"])
    return results, seen_urls


def merge_event_record(existing_ev: dict | None, incoming_ev: dict) -> dict:
    if not existing_ev:
        merged = dict(incoming_ev)
        merged["id"] = make_event_id(merged)
        merged["status"] = compute_effective_status(merged)
        return merged

    merged = dict(existing_ev)
    for k, v in incoming_ev.items():
        if k == "flow" and isinstance(v, dict):
            base_flow = dict(existing_ev.get("flow") or {})
            for fk, fv in v.items():
                if fv:
                    base_flow[fk] = fv
            merged["flow"] = base_flow
        elif v not in (None, ""):
            merged[k] = v

    if not clean_iso_date(merged.get("end_date")) and clean_iso_date(existing_ev.get("end_date")):
        merged["end_date"] = clean_iso_date(existing_ev.get("end_date"))

    merged["id"] = str(existing_ev.get("id") or "").strip() or make_event_id(merged)
    merged["status"] = compute_effective_status(merged)
    return merged


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Gemini-only reliable mode -> Active models: {ACTIVE_MODELS}")

    existing = []
    if ARCHIVE_FILE.exists():
        try:
            loaded = json.loads(ARCHIVE_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                existing = loaded
        except Exception as e:
            print(f"Warning: could not parse {ARCHIVE_FILE}: {e}")

    seen_urls = set()
    if SEEN_FILE.exists():
        try:
            loaded_seen = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
            if isinstance(loaded_seen, list):
                seen_urls = set(loaded_seen)
        except Exception as e:
            print(f"Warning: could not parse {SEEN_FILE}: {e}")

    new_items = []
    new_items.extend(fetch_reclaim_tenders())
    new_items.extend(extract_direct_sites())
    rss_items, seen_urls = extract_rss_events(seen_urls)
    new_items.extend(rss_items)

    # Deduplicate by (normalized title, event_date), preserve existing metadata, and auto-flip past dates
    merged = {}
    for ev in existing:
        if not isinstance(ev, dict):
            continue
        d = clean_iso_date(ev.get("event_date"))
        if not d:
            continue
        key = (re.sub(r"\W+", "", (ev.get("title") or "").lower())[:70], d)
        merged[key] = merge_event_record(merged.get(key), ev)

    for ev in new_items:
        if not isinstance(ev, dict):
            continue
        d = clean_iso_date(ev.get("event_date"))
        if not d:
            continue
        key = (re.sub(r"\W+", "", (ev.get("title") or "").lower())[:70], d)
        merged[key] = merge_event_record(merged.get(key), ev)

    final_list = sorted(merged.values(), key=lambda x: x.get("event_date", "9999-99-99"))
    ARCHIVE_FILE.write_text(json.dumps(final_list, indent=2, ensure_ascii=False), encoding="utf-8")
    SEEN_FILE.write_text(json.dumps(sorted(seen_urls), indent=2), encoding="utf-8")
    upcoming_cnt = sum(1 for x in final_list if x.get("status") == "upcoming")
    archived_cnt = sum(1 for x in final_list if x.get("status") == "archived")
    missing_id_cnt = sum(1 for x in final_list if not x.get("id"))
    print(
        f"Saved {len(final_list)} total MSME events to {ARCHIVE_FILE} "
        f"(upcoming: {upcoming_cnt}, archived: {archived_cnt}, missing_id: {missing_id_cnt}, "
        f"seen cache: {len(seen_urls)} URLs)."
    )


if __name__ == "__main__":
    main()