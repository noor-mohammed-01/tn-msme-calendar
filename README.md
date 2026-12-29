# TN MSME Events Radar

A plain-English and Tamil, source-linked calendar of upcoming **Tamil Nadu MSME trade fairs, govt camps, workshops, schemes, and tenders** across all 38 districts.

## Release Status
- **Production (`main`):** `v1.2` — live at `https://tn-msme-calendar.noor-01.workers.dev` (kept intact for the v1 demo video)
- **Active Staging (`feat/radar-v2-ui`):** `v2.0.0-beta` — mobile-first UI overhaul (preview branch for review)
- **Snapshot:** All `38` districts covered · `900` Tamil voice briefs indexed (current data read date `16.12.2026`)

## How the System Works
1. **Cloud Scheduler (`.github/workflows/sync.yml`):**
   - Runs automatically twice daily (`cron: "23 2,14 * * *"` → 7:53 AM & 7:53 PM IST) or manually via `workflow_dispatch`.
   - Executes `scripts/fetch_events.py` on Ubuntu, commits updated JSON to `main`, and triggers Cloudflare Workers auto-deploy.
2. **3-Layer Extraction (`scripts/fetch_events.py`):**
   - **Zero-AI Structured Feeds:** Reclaim TN Tenders API + `schema.org` JSON-LD (`AllEvents`) parsed directly with 0 LLM tokens.
   - **Direct MSME Directories:** Fetches verified TN chambers, expos, and tender portals (`CII TN`, `MADITSSIA`, `NABARD MABIF`, `TradeIndia`, `Leadline CODISSIA`, `TheExpoCo`, `TenderDetail`, `TenderKart`, `TamilNaduTenders`, plus district `.nic.in`, `FaMeTN`, `EDII-TN`, and `TAHDCO` portals), preserving direct event/tender deep-links.
   - **English + Tamil Regional RSS:** Tracks district-level MSME/DIC/SIPCOT notices and translates/simplifies them into plain English.
3. **Deduplication & Persistent Archive (`data/events_archive.json`):**
   - Merges duplicate notices across sources (`source_count`) and marks past events `archived` instead of deleting them.
4. **Tamil Voice Briefs (`public/audio/` + `manifest.json`):**
   - Serves generated Tamil audio summaries alongside transcripts inside the event cards and View Brief modal (`900` briefs currently generated).
5. **Static Edge UI (`src/pages/index.astro`):**
   - Built with Astro and hosted on Cloudflare Workers — flat-print 4-color UI, two-layer book-paper texture, 38-district Coral monoline landmark strip, zero-jump calendar with circular green count badges, and a framed 5-step View Brief modal.

## Roadmap / What's Left
- [ ] **Remaining Tamil Summaries & Voice Briefs:** Automatically fetch, summarize, and attach Tamil audio briefs for the remaining indexed events beyond the current `900`.
- [ ] **Automated Audio Pipeline (GitHub Actions):** Build a scheduled summarize → synthesize Tamil audio → update `manifest.json` → commit workflow mirroring `.github/workflows/sync.yml`.
- [ ] **Stabilize Event Sync Workflow:** Resolve recurring failures in `Sync TN MSME Events` so snapshots keep updating cleanly past `16.12.2026`.
- [ ] **Parallel Fetching & Multi-API Allocation:** Split scraping and LLM extraction into parallel batches distributed across more free-tier API endpoints/keys to respect rate limits and speed up sync runs.
- [ ] **Broader Source Coverage:** Expand beyond the current directories and district `.nic.in` feeds to cover more Tamil Nadu departments, collectorates, tenders, and MSME expos.
- [ ] **Dedicated Desktop (PC) UI & Richer Motion:** Build a true wide-screen desktop layout (e.g., sticky district + calendar panel beside scrolling event cards) and expand transitions, micro-interactions, and animations.
- [ ] **Merge `v2.0.0` to `main`:** Review preview feedback, record the v1 showcase video, merge `feat/radar-v2-ui` into `main`, and bump `package.json` to `2.0.0`.