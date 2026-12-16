# TN MSME Events Radar

A plain-English, source-linked calendar of upcoming **Tamil Nadu MSME trade fairs, govt camps, workshops, and tenders** across all 38 districts.

## How the System Works
1. **Cloud Scheduler (`.github/workflows/sync.yml`):**
   - Runs automatically twice daily (`cron: "23 2,14 * * *"` → 7:53 AM & 7:53 PM IST) or manually via `workflow_dispatch`.
   - Executes `scripts/fetch_events.py` on Ubuntu, commits updated JSON to `main`, and triggers Cloudflare Workers auto-deploy.
2. **3-Layer Extraction (`scripts/fetch_events.py`):**
   - **Zero-AI Structured Feeds:** Reclaim TN Tenders API + `schema.org` JSON-LD (`AllEvents`) parsed directly with 0 LLM tokens.
   - **Direct MSME Directories:** Fetches verified TN chambers, expos, and tender portals (`CII TN`, `MADITSSIA`, `NABARD MABIF`, `TradeIndia`, `Leadline CODISSIA`, `TheExpoCo`, `TenderDetail`, `TenderKart`, `TamilNaduTenders`), preserving direct event/tender deep-links.
   - **English + Tamil Regional RSS:** Tracks district-level MSME/DIC/SIPCOT notices and translates/simplifies them into plain English.
3. **Deduplication & Persistent Archive (`data/events_archive.json`):**
   - Merges duplicate notices across sources (`source_count`) and marks past events `archived` instead of deleting them.
4. **Static Edge UI (`src/pages/index.astro`):**
   - Built with Astro and hosted on Cloudflare Workers — exact district filtering across all 38 districts, green daily count badges, and a 5-step easy-read modal.
