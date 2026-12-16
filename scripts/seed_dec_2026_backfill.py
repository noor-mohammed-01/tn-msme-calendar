import datetime
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_FILE = ROOT / "data" / "events_archive.json"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
TODAY_IST = datetime.datetime.now(IST).strftime("%Y-%m-%d")

SEED_RECORDS = [
    # --- DEC 1–14 PAST / ARCHIVED EVENTS (LOCAL, TALUK, RURAL & STATEWIDE) ---
    ("2026-12-01", "Coimbatore", "Annur Taluk", "Marketing", "Ungalai Thedi Ungal Ooril District Collector Rural Petition & Certificate Camp", "Coimbatore NIC", "https://coimbatore.nic.in/category/press-release/?cyear=2026&cmonth=12", "Rural block-level MSME & citizen service camp"),
    ("2026-12-04", "Coimbatore", "Kurichi SIDCO Estate", "Govt Schemes & Subsidies", "MSME Department Special Industrial Loan Mela at COSIMA Conference Hall", "Coimbatore NIC", "https://coimbatore.nic.in/ta/%E0%AE%95%E0%AF%81%E0%AE%B1%E0%AE%BF%E0%AE%9A%E0%AF%8D%E0%AE%9A%E0%AE%BF-%E0%AE%9A%E0%AE%BF%E0%AE%9F%E0%AF%8D%E0%AE%95%E0%AF%8B-%E0%AE%A4%E0%AF%8A%E0%AE%B4%E0%AE%BF%E0%AE%B1%E0%AF%8D%E0%AE%AA-2/", "SIDCO estate MSME credit & subsidy mela"),
    ("2026-12-07", "Tenkasi", "Kadayanallur", "Govt Schemes & Subsidies", "MSME-DFO Chennai 6-Week ESDP on Aari Embroidery Concluded", "MSME-DFO Chennai", "https://msmedi-chennai.gov.in/GARMS_Admin/TrainingProgramme.aspx", "Free Govt ESDP skill training"),
    ("2026-12-08", "Statewide (All TN)", "Chennai / Dubai", "Startup", "StartupTN & iTNT Showcase of Tamil Nadu Startups at GITEX Global & Expand North Star Dubai", "StartupTN", "https://www.shanmugamiasacademy.in/current-affairs/3127", "International startup delegation showcase"),
    ("2026-12-10", "Salem", "Salem District", "Govt Schemes & Subsidies", "Mahalir Thittam (TNSRLM) Vetri Women Self-Help Group (SHG) Awards Call", "Salem NIC", "https://salem.nic.in/notice/mahalir-thittam-vetri-women-self-help-group-awards-10-12-2026/", "Rural & urban women SHG enterprise awards"),
    ("2026-12-11", "Statewide (All TN)", "All 38 Districts", "Govt Schemes & Subsidies", "Launch of 6 EDII-TN RAMP Flagship Entrepreneurship Programmes for 1,000 New Entrepreneurs", "EDII-TN RAMP", "https://cholandaily.com/en/articles/tamil-nadu-free-entrepreneur-training-edii-ramp", "Free training (Circular, Textiles, Food Trucks, Blue Economy, B&B)"),
    ("2026-12-11", "Statewide (All TN)", "All 38 Districts", "Govt Schemes & Subsidies", "Launch of TN Electric Auto Subsidy (Up to Rs 75,000 E-Autos & Rs 30,000 CNG Conversions)", "TN Govt Schemes", "https://vetritamil.com/post/53/tn-free-business-training-edii-food-truck-homestay-1000-seats-apply", "Up to Rs 75,000 subsidy"),
    ("2026-12-11", "Ranipet", "Ranipet District", "Govt Schemes & Subsidies", "District Administration MSME Startup & Business Loan Camp Notice", "Ranipet NIC", "https://ranipet.nic.in/", "District DIC & bank loan outreach"),
    ("2026-12-11", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai 1-Week CNC-EDM Spark Erosion & Dyeing Techniques Industrial Training Batch", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "Short-term technical skilling"),
    ("2026-12-12", "Nilgiris", "Ooty", "Marketing", "Ministry of Tribal Affairs National Tribal Food Festival & Artisan Showcase", "PIB Chennai", "https://www.pib.gov.in/PressReleaseDetail.aspx?PRID=2339146&reg=6&lang=1", "Artisan & food micro-enterprise showcase"),
    ("2026-12-12", "Theni", "Theni District", "Govt Schemes & Subsidies", "TAHDCO Bakery Production & Food Processing Entrepreneurship Training Camp", "Theni NIC / TAHDCO", "https://theni.nic.in/ta/tahdco-%E0%AE%AA%E0%AF%87%E0%AE%95%E0%AF%8D%E0%AE%95%E0%AE%B0%E0%AE%BF-%E0%AE%89%E0%AE%B1%E0%AF%8D%E0%AE%AA%E0%AE%A4%E0%AF%8D%E0%AE%A4%E0%AE%BF-%E0%AE%AE%E0%AE%B1%E0%AF%8D%E0%AE%B1%E0%AF%81%E0%AE%AE%E0%AF%8D/", "Subsidized SC/ST food processing training"),
    ("2026-12-12", "Kanniyakumari", "Nagercoil", "Govt Schemes & Subsidies", "District Collector Handloom Weavers Society & Production Inspection", "Kanniyakumari NIC", "https://kanniyakumari.nic.in/collector-inspection-handloom-department-pr-no-42/", "Handloom cluster support"),
    ("2026-12-12", "Ranipet", "Ranipet District", "Govt Schemes & Subsidies", "Ungalai Thedi Ungal Ooril & Vetri Women Self-Help Group (TNSRLM) Scheme Drive", "Ranipet NIC", "https://ranipet.nic.in/", "Taluk & SHG welfare drive"),
    ("2026-12-14", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai 1-Week Industrial Manufacturing Essentials Training Batch (14–18 Dec)", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "Manufacturing skilling batch"),
    ("2026-12-14", "Ariyalur", "Ariyalur District", "Govt Schemes & Subsidies", "TNSRLM (Mahalir Thittam) District Education & Livelihood Loan Mela", "Ariyalur NIC", "https://ariyalur.nic.in/?post_type=document&p=75700", "Rural livelihood credit mela"),
    ("2026-12-14", "Pudukkottai", "Pudukkottai District", "Govt Schemes & Subsidies", "Mahalir Thittam (TNSRLM) District SHG Livelihood & Enterprise Camp", "Pudukkottai NIC", "https://pudukkottai.nic.in/mahalir-thittam-news-14-12-2026/", "SHG micro-enterprise camp"),
    ("2026-12-14", "Tiruvallur", "Tiruvallur District", "Govt Schemes & Subsidies", "TNSRLM Successful Women Self-Help Group (SHG) District Award & Enterprise Drive", "Tiruvallur NIC", "https://tiruvallur.nic.in/pr-779_12122026/", "Women enterprise recognition"),

    # --- UPCOMING DEC 17 – FEB 28 SCHEMES, CAMPS, TENDERS & TALUK FAIRS ---
    ("2026-12-17", "Nilgiris", "Udhagamandalam", "Marketing", "District Employment & Career Guidance Centre Micro Job & Skill Fair", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Free district MSME hiring fair"),
    ("2026-12-18", "Thoothukudi", "Meelavittan", "Tenders", "SIPCOT e-Auction of Industrial Plot & Factory Building at Meelavittan SIPCOT Complex", "SIPCOT / TenderNews", "https://www.tendernews.com/tenders/latest-tender/sipcot.html", "Industrial plot & shed e-Auction"),
    ("2026-12-18", "Karur", "Manmangalam Taluk", "Marketing", "Karur District Micro Job & Industry Placement Fair (Vennaimalai)", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Free taluk-level MSME hiring fair"),
    ("2026-12-18", "Tiruppur", "Palladam Road", "Marketing", "Tiruppur District Micro Job & MSME Hiring Fair at Collectorate Campus", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Knitwear & MSME hiring fair"),
    ("2026-12-18", "Virudhunagar", "Soolakkarai Medu", "Marketing", "Virudhunagar District Micro Job & Industrial Placement Fair", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Free district placement fair"),
    ("2026-12-18", "Villupuram", "Collectorate Campus", "Marketing", "Villupuram District Private Sector & MSME Job Fair", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Free district MSME job fair"),
    ("2026-12-18", "Tenkasi", "Kuthukkalvalasai", "Marketing", "Tenkasi District Micro Job & Youth Employment Fair", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Free district hiring fair"),
    ("2026-12-18", "Kanniyakumari", "Thoothoor", "Marketing", "Kanniyakumari Rural Micro Job Fair at St. Jude's College", "TN DEO Job Mela", "https://www.tnprivatejobs.tn.gov.in/Home/job_mela", "Rural coastal MSME hiring fair"),
    ("2026-12-20", "Chennai", "Nandambakkam", "Marketing", "World Tamil Diaspora Day (NRT Day) 2027 Exhibition Stall & Award Registration Deadline", "NRT Welfare Dept", "https://nrtamils.tn.gov.in/nrtday/", "Global Tamil trade stall booking"),
    ("2026-12-20", "Statewide (All TN)", "All 38 Districts", "Startup", "StartupTN x TNSCST GI Startup Innovation Challenge 2026 Application Deadline", "StartupTN", "https://www.startupgrantsindia.com/providers/startuptn", "GI product startup grant challenge"),
    ("2026-12-22", "Madurai", "Madurai / Virtual", "Marketing", "CII Virtual Workshop on AI-Driven Quality Improvement & Defect Prevention through Kaizen", "CII Tamil Nadu", "https://www.cii.in/Projects.aspx?SectorID=&ty=N&gid=F&StateID=ST00000029&id=ST00000029", "Manufacturing quality workshop"),
    ("2026-12-23", "Tirupattur", "Tirupattur District", "Govt Schemes & Subsidies", "District Industries Centre (DIC) Tirupattur Official MSME Scheme/Tenders Notice", "DIC Tirupattur", "https://pages.newindianexpress.com/15-12-2026/CUB_TNIE_CHENNAI_15-12-2026.pdf", "Official DIC scheme & tender notice"),
    ("2026-12-24", "Madurai", "Tamukkam Convention Centre", "Marketing", "Tamil Nadu Chamber of Commerce Trade Fair 2026 (CTF 2026, 24–28 Dec)", "TN Chamber Madurai", "https://www.tnchamber.in/ctf-2026", "Southern TN flagship B2B/B2C trade fair"),
    ("2026-12-27", "Chennai", "Thiruvanmiyur", "Marketing", "Bharath MSME Expo 2026 at CERC Campus Exhibition Ground (2,000 Stalls)", "BookMyStall", "https://www.bookmystall.in/stalls/54094/Bhara-Msme-Expo-2026", "2,000-stall MSME mega expo"),
    ("2026-12-28", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai 1-Week Courses on MSA/SPC Quality Control & BS-VI Electric Two-Wheeler Servicing", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "EV & Quality Control training"),
    ("2026-12-28", "Statewide (All TN)", "SIPCOT Parks", "Tenders", "SIPCOT RFP for Plug and Play Industrial Facilities under PPP Mode on DBFOT Basis (Rs 55 Cr)", "SIPCOT / TenderNews", "https://www.tendernews.com/tenders/latest-tender/sipcot.html", "Rs 55 Cr PPP industrial infra RFP"),
    ("2026-12-29", "Statewide (All TN)", "All 38 Districts", "Startup", "StartupTN Grant & Seed Funding Cycle Deadline (Reopens 01 Jan 2027)", "StartupTN", "https://www.startupgrantsindia.com/providers/startuptn", "TANSEED / Seed funding cycle"),
    ("2026-12-31", "Statewide (All TN)", "All 38 Districts", "Govt Schemes & Subsidies", "Active TN MSME Subsidies & Credit Schemes Portal Window (NEEDS, UYEGP, PMEGP, PMFME, AABCS, KKT)", "TN MSME Online", "https://www.msmeonline.tn.gov.in/", "Up to 25%–35% capital subsidy + Rs 2,000/mo training"),
    ("2027-01-01", "Statewide (All TN)", "8 Regional Hubs", "Startup", "StartupTN TANSEED / Seed Grant & Venture Lab New Quarter Intake Opens", "StartupTN", "https://startuptn.in/", "Seed grants across 8 TN regional hubs"),
    ("2027-01-04", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai 1-Week Courses on Basic CNC Milling, LV Switchgears & CNC-EDM Spark Erosion", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "CNC & Electrical industrial skilling"),
    ("2027-01-09", "Statewide (All TN)", "All 38 Districts", "Govt Schemes & Subsidies", "EDII-TN Free Training Application Deadline for 6 RAMP Entrepreneurship Programmes (1,000 Seats)", "EDII-TN", "https://www.editn.in/", "Free 1,000-seat RAMP bootcamps"),
    ("2027-01-10", "Chennai", "Nandambakkam", "Marketing", "World Tamil Diaspora Day 2027 & MSME/NRI Trade Exhibition at Chennai Trade Centre", "NRT Welfare Dept", "https://nrtamils.tn.gov.in/nrtday/agenda", "NRI & MSME trade networking"),
    ("2027-01-11", "Virudhunagar", "E. Kumaralingapuram", "Tenders", "SIPCOT 5.0 MLD ZLD Common Effluent Treatment Plant (CETP) at PM MITRA Mega Textile Park (Rs 140.84 Cr)", "SIPCOT / TendersOnTime", "https://www.tendersontime.com/authority/state-industries-promotion-corporation-of-tamil-nadu-ltd-sipcot-3270/", "Rs 140.84 Cr PM MITRA textile park tender"),
    ("2027-01-18", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai 2-Week Industrial Aluminium TIG Welding Training Batch", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "2-week TIG welding batch"),
    ("2027-01-20", "Chennai", "Chennai", "Marketing", "CII Certificate Course on AI for Manufacturing Excellence (20 Jan – 02 Feb)", "CII Tamil Nadu", "https://www.cii.in/Projects.aspx?SectorID=&ty=N&gid=F&StateID=ST00000029&id=ST00000029", "AI for manufacturing MSMEs"),
    ("2027-02-01", "Chennai", "Guindy", "Govt Schemes & Subsidies", "NSTI Chennai February Courses on Advanced CNC Milling, Sanitary Plumbing & Electro-Pneumatics", "NSTI Chennai", "https://nstichennai.dgt.gov.in/sites/default/files/2026-06/NSTI%20Training%20Calendar%20-%202026%20-27%20%28Web%20file%29.pdf", "February NSTI skill courses"),
    ("2027-02-17", "Chennai", "Vadapalani", "Investment", "Tamil Nadu Industrial Intelligence Summit 2027 (TNIIS 2027) at Hotel Green Park", "TNIIS 2027", "https://tnintelligencesummit.com/", "Industrial automation & investment summit"),
    ("2027-02-28", "Statewide (All TN)", "Virtual / All TN", "Govt Schemes & Subsidies", "CII Southern Region Virtual Workshop Series on GST for MSMEs", "CII Tamil Nadu", "https://www.cii.in/Projects.aspx?SectorID=&ty=N&gid=F&StateID=ST00000029&id=ST00000029", "MSME GST compliance series"),
]


def main():
    existing = []
    if ARCHIVE_FILE.exists():
        existing = json.loads(ARCHIVE_FILE.read_text(encoding="utf-8"))

    merged = {}
    for ev in existing:
        d = (ev.get("event_date") or "")[:10]
        if not d:
            continue
        ev["status"] = "archived" if d < TODAY_IST else "upcoming"
        key = (re.sub(r"\W+", "", (ev.get("title") or "").lower())[:70], d)
        merged[key] = ev

    added = 0
    for dt, dist, town, cat, title, src, url, cost in SEED_RECORDS:
        status = "archived" if dt < TODAY_IST else "upcoming"
        ev = {
            "title": title,
            "event_date": dt,
            "district": dist,
            "town": town,
            "category": cat,
            "status": status,
            "summary": f"{title} ({town}, {dist}). Official listing via {src}.",
            "demand_signal": "Verified TN Govt / Rural / District MSME Record",
            "source_name": src,
            "source_url": url,
            "flow": {
                "what": title,
                "when_where": f"{dt} · {town}, {dist}",
                "who": "Tamil Nadu MSMEs, rural/taluk entrepreneurs, SHGs & contractors",
                "cost_entry": cost,
                "how_to_apply": "Click 'Open Official Source' below to view circular, eligibility, or registration form.",
            },
        }
        key = (re.sub(r"\W+", "", title.lower())[:70], dt)
        if key not in merged:
            added += 1
        merged[key] = ev

    final_list = sorted(merged.values(), key=lambda x: x.get("event_date", "9999-99-99"))
    ARCHIVE_FILE.write_text(json.dumps(final_list, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Backfill complete: added {added} records. Total archive size: {len(final_list)} events.")


if __name__ == "__main__":
    main()
