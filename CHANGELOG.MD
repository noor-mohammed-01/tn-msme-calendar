# Changelog

## v1.1 (2026-12-16)
- **Exact District Filtering:** Fixed `All TN` leakage so selecting any of the 38 districts shows only events in that district, with a dedicated `Statewide (All TN)` filter option.
- **MSME-Only Curation:** Removed non-MSME college hackathons, lifestyle meetups, and mega-highway DPRs; kept strictly MSME-accessible trade fairs, govt camps, workshops, and tenders.
- **Direct Event Deep-Links:** Preserved `[LINK: ...]` URLs during HTML extraction so cards link directly to the specific event/tender page rather than directory homepages.
- **Gemini-Only Reliable Pipeline:** Removed stalling `3.7`/`3.8` models, increased timeout to `150s`, and added `6.5s` pacing + `25s` cooldown retries.
- **UI Polish:** Moved Category dropdown directly above the results grid and added `v1.1` header badge.

## v1.0 (2026-12-14)
- Initial launch with Reclaim TN Tenders API, JSON-LD extraction, 5-step plain-English modal, WhatsApp-green calendar badges, and GitHub Actions sync.
