import os
import re
import json
import time
import hashlib
import difflib
from datetime import datetime, timezone, timedelta
from urllib.parse import quote_plus, urljoin

import requests
import feedparser
from bs4 import BeautifulSoup

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).strftime("%Y-%m-%d")

DATA_FILE = os.path.join("data", "events_archive.json")
SEEN_FILE = os.path.join("data", "seen_urls.json")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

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

DISTRICT_ALIASES = {
    "trichirappalli": "Tiruchirappalli",
    "trichy": "Tiruchirappalli",
    "tuticorin": "Thoothukudi",
    "kanyakumari": "Kanniyakumari",
    "nagercoil": "Kanniyakumari",
    "hosur": "Krishnagiri",
    "villupuram": "Viluppuram",
    "thiruvallur": "Tiruvallur",
    "thiruvannamalai": "Tiruvannamalai",
    "thiruvarur": "Tiruvarur",
    "thiruppur": "Tiruppur",
    "sivagangai": "Sivaganga",
    "kancheepuram": "Kanchipuram",
    "guindy": "Chennai",
    "nandambakkam": "Chennai",
    "perungudi": "Chennai",
    "vadapalani": "Chennai",
    "thiruvanmiyur": "Chennai",
    "kelambakkam": "Chengalpattu",
}

INVALID_TOWNS = {"n/a", "na", "unknown", "various", "none", "null", "-", "tamil nadu", "all tn", "india"}

# Strictly MSME-relevant verified Tamil Nadu sources (non-MSME / JS-blocked sites removed)
DIRECT_EVENT_PAGES = [
    # --- Chambers, MSME Training, Govt Schemes & Incubators ---
    ("CII Tamil Nadu Events", "https://www.cii.in/Events.aspx?SectorID=&ty=N&StateID=ST00000029&id=ST00000029", "All TN", "Investment"),
    ("CII Tamil Nadu Projects & Workshops", "https://www.cii.in/Projects.aspx?SectorID=&ty=N&gid=F&StateID=ST00000029&id=ST00000029", "All TN", "Startup"),
    ("MADITSSIA Madurai Events", "https://maditssia.com/events/", "Madurai", "Investment"),
    ("NABARD MABIF Madurai", "https://www.mabif.com/events/", "Madurai", "Startup"),
    ("MSME-DFO Training", "https://msmedi-chennai.gov.in/GARMS_Admin/TrainingProgramme.aspx", "All TN", "Startup"),
    ("Startup Grants India (StartupTN)", "https://www.startupgrantsindia.com/providers/startuptn", "All TN", "Startup"),

    # --- B2B Trade Fairs, Industrial Expos & Vendor Meets ---
    ("TradeIndia Chennai Tradeshows", "https://www.tradeindia.com/tradeshows/city/chennai/187278/", "Chennai", "Marketing"),
    ("TradeIndia Coimbatore Tradeshows", "https://www.tradeindia.com/tradeshows/city/coimbatore/228082/", "Coimbatore", "Marketing"),
    ("TradeIndia Hosur", "https://www.tradeindia.com/tradeshows/venue/hosur-exhibition-center/6976/", "Krishnagiri", "Marketing"),
    ("Chennai Trade Centre (TheExpoCo)", "https://theexpoco.com/venue/chennai-trade-centre", "Chennai", "Marketing"),
    ("Leadline CODISSIA Coimbatore", "https://leadline.in/venues/codissia-coimbatore", "Coimbatore", "Marketing"),
    ("Leadline Coimbatore Tradeshows", "https://leadline.in/trade-shows/coimbatore", "Coimbatore", "Marketing"),
    ("AllEvents Chennai Business", "https://allevents.in/chennai/business", "Chennai", "Marketing"),
    ("AllEvents Coimbatore Business", "https://allevents.in/coimbatore/business", "Coimbatore", "Marketing"),
    ("AllEvents Coimbatore Exhibitions", "https://allevents.in/coimbatore/exhibitions", "Coimbatore", "Marketing"),
    ("Global Trade Fairs TN", "https://globaltradefairs.com/tradefairs/events_summit_search/india/tamil-nadu", "All TN", "Marketing"),
    ("CODISSIA Subcon", "https://www.subcon.codissia.com/", "Coimbatore", "Marketing"),
    ("Franchise India Events (TN)", "https://www.franchiseindia.in/event.php", "All TN", "Marketing"),

    # --- MSME-Accessible Tenders, Shop/Stall Allotments & District Works ---
    ("InfraLens TN Tenders", "https://tenders.infralens.in/tamil-nadu-tenders", "All TN", "Tenders"),
    ("InfraLens TN Rural Tenders", "https://tenders.infralens.in/browse/rural/tamil-nadu", "All TN", "Tenders"),
    ("TenderDetail TN Hub", "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders", "All TN", "Tenders"),
    ("TenderDetail Salem", "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/salem-tenders", "Salem", "Tenders"),
    ("TenderDetail Tiruppur", "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/tiruppur-tenders", "Tiruppur", "Tenders"),
    ("TenderDetail Dharmapuri", "https://www.tenderdetail.com/State-tenders/tamil-nadu-tenders/dharmapuri-district-tenders", "Dharmapuri", "Tenders"),
    ("TenderKart Shops & Stalls TN", "https://tenderkart.in/tenders/shops-stalls/tamil-nadu/active", "All TN", "Tenders"),
    ("TamilNaduTenders Exhibition", "https://www.tamilnadutenders.in/quicksearch.aspx?st=qs&o=1&si=2&tt=&SerCat=4&SerText=Exhibition%2FEvent+Management&tenders=Exhibition%2FEvent+Management+tenders", "All TN", "Tenders"),
    ("TamilNadu-Tenders.co.in", "https://www.tamilnadu-tenders.co.in/", "All TN", "Tenders"),
]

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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}


def gn_en(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-IN&gl=IN&ceid=IN:en"


def gn_ta(q: str) -> str:
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=ta&gl=IN&ceid=IN:ta"


RSS_FEEDS = [
    ("EN - TN Expos & Trade Fairs",
     gn_en('(Tamil Nadu OR Chennai OR Coimbatore OR Madurai OR Salem) (expo OR "trade fair" OR exhibition OR "buyer seller") when:30d')),
    ("TA - TN Expos & Camps",
     gn_ta('(தமிழ்நாடு OR சென்னை OR கோவை OR மதுரை OR சேலம்) (தொழில் கண்காட்சி OR வர்த்தக கண்காட்சி OR முகாம்) when:30d')),
    ("EN - TN Investment & MSME",
     gn_en('(Tamil Nadu OR SIPCOT OR TIDCO OR MSME OR DIC) ("upcoming" OR summit OR "investor meet" OR subsidy OR scheme) when:30d')),
    ("TA - TN MSME & Industry",
     gn_ta('(தமிழ்நாடு OR சிறு தொழில் OR MSME OR சிப்காட்) (மாநாடு OR தொழில் முனைவோர் OR கடன் முகாம்) when:30d')),
    ("EN - West & North TN MSME",
     gn_en('(Dharmapuri OR Krishnagiri OR Hosur OR Salem OR Erode OR Tiruppur OR Namakkal OR Karur) (MSME OR expo OR SIDCO OR SIPCOT OR camp) when:45d')),
    ("TA - West & North TN MSME",
     gn_ta('(தருமபுரி OR கிருஷ்ணகிரி OR ஓசூர் OR சேலம் OR ஈரோடு OR திருப்பூர் OR நாமக்கல்) (முகாம் OR கண்காட்சி OR தொழில்) when:45d')),
    ("EN - Central & Delta TN MSME",
     gn_en('(Tiruchirappalli OR Trichy OR Thanjavur OR Perambalur OR Ariyalur OR Pudukkottai OR Nagapattinam OR Tiruvarur) (MSME OR expo OR camp OR summit) when:45d')),
    ("EN - South TN MSME",
     gn_en('(Madurai OR Dindigul OR Theni OR Virudhunagar OR Sivaganga OR Ramanathapuram OR Tirunelveli OR Thoothukudi OR Tenkasi OR Kanniyakumari) (MSME OR expo OR camp OR summit) when:45d')),
    ("EN - North-East TN MSME",
     gn_en('(Vellore OR Ranipet OR Tirupattur OR Tiruvannamalai OR Villupuram OR Kallakurichi OR Cuddalore OR Kanchipuram OR Chengalpattu OR Tiruvallur) (MSME OR expo OR camp OR summit) when:45d')),
    ("PIB Chennai",
     "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3"),
]


def format_inr(val) -> str:
    try:
        n = float(val)
        if n <= 0:
            return ""
        if n >= 1e7:
            return f"₹{n / 1e7:.2f} Cr"
        if n >= 1e5:
            return f"₹{n / 1e5:.2f} Lakh"
        return f"₹{int(n):,}"
    except Exception:
        return ""


def clean_town(town: str, dist: str) -> str:
    t = (town or "").strip()
    if not t or t.lower() in INVALID_TOWNS or t.lower() == dist.lower() or len(t) > 45:
        return ""
    return t


def clean_html(raw: str) -> str:
    if not raw:
        return ""
    soup = BeautifulSoup(raw, "html.parser")
    return " ".join(soup.get_text(" ", strip=True).split())


def normalize_district(text: str, fallback: str = "All TN") -> str:
    if not text:
        return fallback
    low = text.lower()
    for alias, canonical in DISTRICT_ALIASES.items():
        if alias in low:
            return canonical
    for valid in TN_DISTRICTS:
        if valid.lower() in low:
            return valid
    return fallback


def parse_json_events(raw_text: str) -> list[dict]:
    if not raw_text:
        return []
    txt = raw_text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", txt, flags=re.S | re.I)
    if m:
        txt = m.group(1).strip()
    try:
        parsed = json.loads(txt)
        return parsed if isinstance(parsed, list) else parsed.get("events", [])
    except Exception:
        m2 = re.search(r"(\{.*\}|\[.*\])", txt, flags=re.S)
        if m2:
            try:
                parsed = json.loads(m2.group(1))
                return parsed if isinstance(parsed, list) else parsed.get("events", [])
            except Exception:
                pass
    return []


def fetch_html(url: str) -> str:
    if not url or "news.google.com" in url or "linkedin.com" in url:
        return ""
    try:
        r = requests.get(url, headers=HEADERS, timeout=15, allow_redirects=True)
        if r.status_code == 200 and "text/html" in r.headers.get("content-type", ""):
            return r.text
    except Exception:
        pass
    return ""


def html_to_clean_text_with_links(html: str, base_url: str, max_chars: int = 9500) -> str:
    """Preserves direct event/tender hrefs inline so the LLM returns deep links instead of homepages."""
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        label = " ".join(a.get_text(" ", strip=True).split())
        if not label or len(label) < 6:
            continue
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full_url = urljoin(base_url, href)
        if any(skip in full_url.lower() for skip in ["login", "register", "signup", "whatsapp", "facebook.com", "twitter.com", "linkedin.com", "instagram.com"]):
            continue
        a.replace_with(f" {label} [LINK: {full_url}] ")
    return " ".join(soup.get_text(" ", strip=True).split())[:max_chars]


def fetch_page_text(url: str, fallback: str, max_chars: int = 600) -> str:
    html = fetch_html(url)
    if not html:
        return fallback[:max_chars]
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
        tag.decompose()
    text = " ".join(soup.get_text(" ", strip=True).split())[:max_chars]
    return text if len(text) > 100 else fallback[:max_chars]


def _walk_jsonld(obj, found: list):
    if isinstance(obj, list):
        for item in obj:
            _walk_jsonld(item, found)
    elif isinstance(obj, dict):
        if "event" in str(obj.get("@type", "")).lower():
            found.append(obj)
        if "@graph" in obj:
            _walk_jsonld(obj["@graph"], found)


def extract_jsonld_events(html: str, page_url: str, source_name: str, default_dist: str, default_cat: str) -> list[dict]:
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    raw_items = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            _walk_jsonld(json.loads(script.string or "{}"), raw_items)
        except Exception:
            continue

    results, seen_local = [], set()
    for item in raw_items:
        title = clean_html(item.get("name") or "")[:85]
        start_raw = str(item.get("startDate") or "").strip()
        end_raw = str(item.get("endDate") or "").strip()
        if not title or len(start_raw) < 10 or start_raw[4] != "-":
            continue
        ev_date = start_raw[:10]
        end_date = end_raw[:10] if len(end_raw) >= 10 and end_raw[4] == "-" else ev_date
        if end_date < TODAY:
            continue
        if ev_date < TODAY <= end_date:
            ev_date = TODAY

        ev_url = urljoin(page_url, str(item.get("url") or page_url).strip())
        key = f"{title.lower()}|{ev_date}"
        if key in seen_local:
            continue
        seen_local.add(key)

        loc_obj = item.get("location") if isinstance(item.get("location"), dict) else {}
        addr_obj = loc_obj.get("address") if isinstance(loc_obj.get("address"), dict) else {}
        venue_name = clean_html(loc_obj.get("name") or "")
        locality = clean_html(addr_obj.get("addressLocality") or "")
        dist = normalize_district(f"{venue_name} {locality} {title}", fallback=default_dist)
        town = clean_town(locality or venue_name, dist)

        desc = clean_html(item.get("description") or "")[:240]
        date_label = ev_date if end_date == ev_date else f"{ev_date} to {end_date}"
        is_free = item.get("isAccessibleForFree")
        offers = item.get("offers") if isinstance(item.get("offers"), dict) else {}
        price = offers.get("price")
        cost_str = "Free entry" if is_free is True else (f"₹{price}" if price else "Check official event page.")

        results.append({
            "id": hashlib.md5(key.encode()).hexdigest()[:12],
            "title": title,
            "category": default_cat,
            "district": dist,
            "town": town,
            "event_date": ev_date,
            "end_date": end_date,
            "date_type": "dated",
            "date_label": date_label,
            "summary": desc or f"{title} in {town or dist}.",
            "demand_signal": "Free entry" if is_free is True else "",
            "flow": {
                "what": desc or f"{title} listed via {source_name}.",
                "when_where": f"{date_label} · {venue_name or town or dist}",
                "who": "TN MSMEs, manufacturers, traders, and business owners.",
                "cost_entry": cost_str,
                "next_step": "Open the direct event page below to register or check stall details.",
            },
            "source_url": ev_url,
            "source_name": source_name,
            "source_count": 1,
            "sources": [{"name": source_name, "url": ev_url}],
            "status": "upcoming",
            "synced_at": TODAY,
        })
    return results


def fetch_reclaim_tenders() -> list[dict]:
    events, seen_ids = [], set()
    for default_dist, q in RECLAIM_QUERIES:
        try:
            params = {"status": "live", "limit": 12}
            if q:
                params["q"] = q
            r = requests.get("https://api.reclaim.city/tenders/v1/tenders", params=params, headers=HEADERS, timeout=15)
            if r.status_code != 200:
                continue
            for row in (r.json().get("results") or []):
                tid = str(row.get("tender_id") or "").strip()
                title = (row.get("title") or row.get("short_name") or "").strip()
                if not tid or not title or tid in seen_ids:
                    continue
                seen_ids.add(tid)

                raw_close = str(row.get("closing_at") or TODAY)
                ev_date = raw_close[:10] if len(raw_close) >= 10 and raw_close[4] == "-" else TODAY
                if ev_date < TODAY:
                    continue

                org = (row.get("organisation") or "TN Govt Department").strip()
                loc = (row.get("location") or default_dist).strip()
                prod_cat = (row.get("product_category") or row.get("category") or "Works").strip()
                dist = normalize_district(f"{loc} {title} {org}", fallback=default_dist)

                val_str = format_inr(row.get("value_inr"))
                corr = row.get("corrigendum_count") or 0
                demand_parts = []
                if val_str:
                    demand_parts.append(f"Tender Value: {val_str}")
                if corr:
                    demand_parts.append(f"{corr} corrigendum" + ("s" if corr > 1 else ""))

                url = row.get("page_url") or f"https://tenders.reclaimchennai.city/tender/{tid}"
                town_clean = clean_town(loc, dist)
                events.append({
                    "id": hashlib.md5(tid.encode()).hexdigest()[:12],
                    "title": title[:85],
                    "category": "Tenders",
                    "district": dist,
                    "town": town_clean,
                    "event_date": ev_date,
                    "end_date": ev_date,
                    "date_type": "dated",
                    "date_label": f"Closes {ev_date}",
                    "summary": f"{org} ({prod_cat}) — bids close {ev_date} in {town_clean or dist}.",
                    "demand_signal": " · ".join(demand_parts),
                    "flow": {
                        "what": f"{title} (ID: {tid}) issued by {org} under {prod_cat}.",
                        "when_where": f"Closes {raw_close.replace('T', ' ')[:16]} · Location: {loc[:60] or dist}" + (f" (Pin {row.get('pincode')})" if row.get("pincode") else ""),
                        "who": f"MSME suppliers & registered contractors in {prod_cat}.",
                        "cost_entry": f"Tender Value: {val_str or 'As per BOQ'}. Check notice for MSME EMD exemption.",
                        "next_step": "Open the direct tender page below to download BOQ/NIT PDFs.",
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


def get_active_gemini_models() -> list[str]:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing.")
    r = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={GEMINI_API_KEY}", timeout=15)
    r.raise_for_status()
    models = []
    for m in r.json().get("models", []):
        methods = m.get("supportedGenerationMethods") or []
        mid = (m.get("name") or "").replace("models/", "")
        low = mid.lower()
        # Keep fast, stable flash models; exclude 3.7/3.8 which stall at 120s+
        if "generateContent" in methods and "flash" in low and not any(x in low for x in ["tts", "image", "audio", "robotics", "computer", "3.7", "3.8"]):
            models.append(mid)
    models.sort(key=lambda x: (0 if "3.5" in x else 1 if "3.6" in x else 2, len(x)))
    if not models:
        raise RuntimeError("No active Gemini flash models found for this key.")
    return models[:3]


def call_gemini_reliable(gemini_models: list[str], system_prompt: str, user_content: str) -> list[dict]:
    """Patient, zero-drop Gemini caller with 150s timeout and polite 25s cooldown on 429/503."""
    for round_idx in range(3):
        for model in list(gemini_models):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_content}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
            }
            try:
                r = requests.post(url, json=payload, timeout=150)
                if r.status_code == 404:
                    print(f"  -> {model} HTTP 404 (removed)")
                    if model in gemini_models:
                        gemini_models.remove(model)
                    continue
                if r.status_code in (429, 503):
                    print(f"  -> {model} HTTP {r.status_code}, cooling down 25s...")
                    time.sleep(25)
                    continue
                if r.status_code != 200:
                    print(f"  -> {model} HTTP {r.status_code}")
                    continue
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                time.sleep(6.5)  # Polite ~9 RPM pacing to avoid hitting 15 RPM free limit
                return parse_json_events(text)
            except Exception as e:
                print(f"  -> {model} error: {e}")
                time.sleep(5)
        if round_idx < 2:
            print("  -> Waiting 30s before retry round...")
            time.sleep(30)
    return []


def extract_direct_venue_events(gemini_models: list[str]) -> list[dict]:
    all_events = []
    for name, url, default_dist, default_cat in DIRECT_EVENT_PAGES:
        print(f"Scanning direct event site: {name}")
        html = fetch_html(url)
        if not html:
            print("  -> Blocked or empty HTML (skipped)")
            continue

        jsonld_evs = extract_jsonld_events(html, url, name, default_dist, default_cat)
        if jsonld_evs:
            print(f"  -> Extracted {len(jsonld_evs)} structured JSON-LD events (0 tokens)")
            all_events.extend(jsonld_evs)
            continue

        page_text = html_to_clean_text_with_links(html, url, max_chars=9500)
        if len(page_text) < 120:
            print("  -> JS-rendered or minimal text (<120 chars, skipped)")
            continue

        system_prompt = (
            f"Today is {TODAY}. Extract ONLY Tamil Nadu MSME-relevant upcoming events, B2B trade fairs, buyer-seller meets, DIC/SIDCO/SIPCOT workshops, or MSME-accessible tenders from {name} (default district: {default_dist}). "
            "STRICTLY SKIP college student hackathons, general IT/social meetups, lifestyle flea markets, non-TN events, and mega ₹100Cr+ highway consultancy DPRs. "
            f"Include up to 15 soonest upcoming items with end_date >= {TODAY}. Keep each flow field to 1 short sentence. "
            "CRITICAL: Notice [LINK: https://...] markers in the text — set event_url to the exact specific link for that event/tender if present, else ''. "
            'Return ONLY valid JSON: {"events": [...]}.\n'
            "Fields: title (max 85 chars), category (Marketing|Investment|Startup|Tenders), "
            f"district (exact single district from 38 TN districts, or '{default_dist}' if truly statewide), town, event_date (YYYY-MM-DD), end_date (YYYY-MM-DD), date_label, "
            "event_url, summary (1-2 sentences), demand_signal (ONLY stated numbers like '₹15 Lakh', '2000+ exhibitors'; else ''), "
            "flow ({what, when_where, who, cost_entry, next_step})."
        )
        evs = call_gemini_reliable(gemini_models, system_prompt, page_text)
        print(f"  -> Gemini extracted {len(evs)} MSME items")
        for ev in evs:
            if not isinstance(ev, dict):
                continue
            ev_date = (ev.get("event_date") or "").strip()[:10]
            end_date = (ev.get("end_date") or ev_date).strip()[:10]
            if len(ev_date) != 10 or ev_date[4] != "-":
                continue
            if len(end_date) != 10 or end_date[4] != "-":
                end_date = ev_date
            if end_date < TODAY:
                continue
            if ev_date < TODAY <= end_date:
                ev_date = TODAY
            title = (ev.get("title") or "").strip()
            if not title:
                continue
            dist = normalize_district(ev.get("district") or default_dist, fallback=default_dist)
            town = clean_town(ev.get("town") or "", dist)
            ev_url = (ev.get("event_url") or "").strip()
            if not ev_url.startswith("http"):
                ev_url = url
            flow = ev.get("flow") if isinstance(ev.get("flow"), dict) else {}
            all_events.append({
                "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                "title": title,
                "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else default_cat,
                "district": dist,
                "town": town,
                "event_date": ev_date,
                "end_date": end_date,
                "date_type": "dated",
                "date_label": (ev.get("date_label") or (ev_date if end_date == ev_date else f"{ev_date} to {end_date}")).strip(),
                "summary": (ev.get("summary") or "").strip(),
                "demand_signal": (ev.get("demand_signal") or "").strip(),
                "flow": {
                    "what": (flow.get("what") or ev.get("summary") or "").strip(),
                    "when_where": (flow.get("when_where") or f"{ev.get('date_label', ev_date)} · {dist}").strip(),
                    "who": (flow.get("who") or "TN MSMEs, manufacturers, and traders.").strip(),
                    "cost_entry": (flow.get("cost_entry") or "Check direct event/tender link.").strip(),
                    "next_step": (flow.get("next_step") or "Open the direct link below for full details.").strip(),
                },
                "source_url": ev_url,
                "source_name": name,
                "source_count": 1,
                "sources": [{"name": name, "url": ev_url}],
                "status": "upcoming",
                "synced_at": TODAY,
            })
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
    candidates, newly_checked = [], []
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
                body_text = fetch_page_text(link, snippet, max_chars=550)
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


def clean_existing_archive(archive: list[dict]) -> list[dict]:
    drop_sources = {"Knowafest TN Hackathons", "TechSnap Open Hackathons (TN)", "Founders Wing Tamil Nadu", "InfraLens TN Consultancy Tenders"}
    past_news_re = re.compile(r"\b(mous?\s+worth|secures\s+rs|pledged|breaks\s+ground|signed\s+mous?|held\s+yesterday|concluded|hackathon)\b", re.I)
    cleaned = []
    for ev in archive:
        if ev.get("source_name") in drop_sources:
            continue
        if ev.get("date_type") == "undated" and past_news_re.search(f"{ev.get('title','')} {ev.get('summary','')}"):
            continue
        dist = normalize_district(f"{ev.get('district','')} {ev.get('town','')}", fallback=ev.get("district", "All TN"))
        ev["district"] = dist
        ev["town"] = clean_town(ev.get("town", ""), dist)
        d = ev.get("end_date") or ev.get("event_date", TODAY)
        ev["status"] = "archived" if (ev.get("date_type") == "dated" and d < TODAY) else "upcoming"
        cleaned.append(ev)
    return cleaned


def merge_events(archive: list[dict], new_events: list[dict]) -> list[dict]:
    for new_ev in new_events:
        matched = None
        for old in archive:
            sim = difflib.SequenceMatcher(None, new_ev["title"].lower(), old["title"].lower()).ratio()
            same_day = (new_ev.get("event_date") == old.get("event_date")) or (new_ev.get("date_type") == "undated") or (old.get("date_type") == "undated")
            if sim >= 0.75 and same_day:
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
            if len(new_ev.get("source_url", "")) > len(matched.get("source_url", "")):
                matched["source_url"] = new_ev["source_url"]
            if not matched.get("demand_signal") and new_ev.get("demand_signal"):
                matched["demand_signal"] = new_ev["demand_signal"]
            if new_ev.get("date_type") == "dated" and matched.get("date_type") != "dated":
                matched["event_date"] = new_ev["event_date"]
                matched["end_date"] = new_ev.get("end_date", new_ev["event_date"])
                matched["date_label"] = new_ev["date_label"]
                matched["date_type"] = "dated"
            if len(new_ev["flow"]["what"]) > len(matched.get("flow", {}).get("what", "")):
                matched["flow"] = new_ev["flow"]
        else:
            archive.append(new_ev)
    return archive


def main():
    gemini_models = get_active_gemini_models()
    print(f"Gemini-only reliable mode -> Active models: {gemini_models}")

    archive = clean_existing_archive(load_json(DATA_FILE, []))
    seen_list = load_json(SEEN_FILE, [])
    seen_urls = set(seen_list)
    for ev in archive:
        if ev.get("source_url"):
            seen_urls.add(ev["source_url"])

    reclaim_events = fetch_reclaim_tenders()
    print(f"Fetched {len(reclaim_events)} live dated tenders from Reclaim API.")

    direct_events = extract_direct_venue_events(gemini_models)
    print(f"Extracted {len(direct_events)} MSME events from direct sites.")

    candidates, newly_checked = collect_rss_candidates(seen_urls)
    print(f"Collected {len(candidates)} NEW unseen RSS candidates.")

    rss_events = []
    rss_system_prompt = (
        f"You extract UPCOMING Tamil Nadu MSME, manufacturing, trade fair, subsidy, credit camp, and tender events. Today is {TODAY}. "
        "Inputs may be in English OR Tamil — ALWAYS output all fields in clear, simple English. "
        "STRICTLY SKIP post-event news reports ('MoUs signed', 'pledged', 'breaks ground'), college hackathons, crime, weather, and politics. "
        "Keep ONLY genuine upcoming MSME events, expos, schemes, or tenders a business owner can attend or apply for. "
        f"If an exact future date is stated, set has_exact_date=true and event_date=YYYY-MM-DD. Else set has_exact_date=false, event_date={TODAY}, date_label='Open / Check Notice'.\n\n"
        'Return ONLY valid JSON: {"events": [...]}.\n'
        "Fields: idx, title (max 85 chars), category (Marketing|Investment|Startup|Tenders), district (exact single district from 38 TN districts or 'All TN'), "
        "town, has_exact_date (boolean), event_date (YYYY-MM-DD), end_date (YYYY-MM-DD), date_label, summary (1-2 sentences), demand_signal (ONLY stated numbers/scale, else ''), "
        "flow ({what, when_where, who, cost_entry, next_step})."
    )

    for b_idx, i in enumerate(range(0, len(candidates), BATCH_SIZE)):
        batch = candidates[i:i + BATCH_SIZE]
        compact = [
            {"idx": j, "source": it["source_name"], "published": it["published"], "title": it["raw_title"], "details": it["body_text"]}
            for j, it in enumerate(batch)
        ]
        print(f"Processing RSS batch {b_idx + 1} ({len(batch)} items)...")
        res = call_gemini_reliable(gemini_models, rss_system_prompt, json.dumps(compact, ensure_ascii=False))
        for ev in res:
            if not isinstance(ev, dict):
                continue
            idx = ev.get("idx")
            if idx is None or not (0 <= idx < len(batch)):
                continue
            src = batch[idx]
            title = (ev.get("title") or src["raw_title"]).strip()
            has_date = bool(ev.get("has_exact_date"))
            ev_date = (ev.get("event_date") or TODAY).strip()[:10]
            end_date = (ev.get("end_date") or ev_date).strip()[:10]
            if len(ev_date) != 10 or ev_date[4] != "-":
                ev_date = TODAY
                end_date = TODAY
                has_date = False
            if len(end_date) != 10 or end_date[4] != "-":
                end_date = ev_date
            dist = normalize_district(ev.get("district", "All TN"), fallback="All TN")
            town = clean_town(ev.get("town") or "", dist)
            flow = ev.get("flow") if isinstance(ev.get("flow"), dict) else {}
            rss_events.append({
                "id": hashlib.md5(f"{title.lower()}|{ev_date}".encode()).hexdigest()[:12],
                "title": title,
                "category": ev.get("category") if ev.get("category") in {"Marketing", "Investment", "Startup", "Tenders"} else "Marketing",
                "district": dist,
                "town": town,
                "event_date": ev_date,
                "end_date": end_date,
                "date_type": "dated" if has_date else "undated",
                "date_label": (ev.get("date_label") or ("Open / Check Notice" if not has_date else ev_date)).strip(),
                "summary": (ev.get("summary") or "").strip(),
                "demand_signal": (ev.get("demand_signal") or "").strip(),
                "flow": {
                    "what": (flow.get("what") or ev.get("summary") or "").strip(),
                    "when_where": (flow.get("when_where") or f"{ev_date} · {dist}").strip(),
                    "who": (flow.get("who") or "TN MSMEs, manufacturers, and business owners.").strip(),
                    "cost_entry": (flow.get("cost_entry") or "Not stated in notice — check official link.").strip(),
                    "next_step": (flow.get("next_step") or "Open the original link for full details.").strip(),
                },
                "source_url": src["source_url"],
                "source_name": src["source_name"],
                "source_count": 1,
                "sources": [{"name": src["source_name"], "url": src["source_url"]}],
                "status": "archived" if (has_date and end_date < TODAY) else "upcoming",
                "synced_at": TODAY,
            })

    archive = merge_events(archive, reclaim_events + direct_events + rss_events)
    archive.sort(key=lambda x: (x.get("status") != "upcoming", x.get("date_type") != "dated", x.get("event_date", "9999-99-99")))
    save_json(DATA_FILE, archive)

    updated_seen = (seen_list + newly_checked)[-1500:]
    save_json(SEEN_FILE, updated_seen)
    print(f"Saved {len(archive)} total MSME events to {DATA_FILE} (seen cache: {len(updated_seen)} URLs).")


if __name__ == "__main__":
    main()