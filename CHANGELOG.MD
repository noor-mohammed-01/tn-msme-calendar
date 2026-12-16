# Changelog

## [v1.2] - 2026-12-16
### Added
- **Compact Card UI Redesign:** Low-cognitive-load 3-column card grid featuring category pills, live IST `TODAY` indicators, lollipop map-pin location icons, and compact cost/source pills (`Details →` modal trigger).
- **New Category — `Govt Schemes & Subsidies`:** Dedicated tracking for TN MSME Online (`NEEDS`, `UYEGP`, `PMEGP`, `PMFME`, `AABCS`, `KKT`), `FaMeTN`, `EDII-TN RAMP`, `TAHDCO`, `NSTI`, and `TNSRLM / Mahalir Thittam`.
- **20+ Rural, Taluk & District Sources:** Added 11 district `.nic.in` portals (`Coimbatore`, `Salem`, `Dharmapuri`, `Krishnagiri`, `Madurai`, `Tiruppur`, `Erode`, `Karur`, `Virudhunagar`, `Thanjavur`, `Tirunelveli`), `FaMeTN`, `EDII-TN`, `TAHDCO`, `TN Chamber CTF 2026`, `TN DEO Job Melas`, `PIB Chennai`, and `NRT Day`.
- **Dec 1–14 Historical Backfill (`seed_dec_2026_backfill.py`):** Populated early-December past/archived MSME, taluk, and SHG camps alongside Dec 17–Feb 28 schemes and tenders.

### Fixed
- **Full-Text Multi-Word Search:** Search bar now pre-indexes all 5 `flow` sections, `summary`, `demand_signal`, and `source_name` with multi-token matching (`< 2ms` client-side).
- **Live IST Date Auto-Archiving:** Frontend and sync script automatically mark events prior to today's IST date as `archived` and highlight today's date cell.


## v1.1 (2026-12-16)
- **Exact District Filtering:** Fixed `All TN` leakage so selecting any of the 38 districts shows only events in that district, with a dedicated `Statewide (All TN)` filter option.
- **MSME-Only Curation:** Removed non-MSME college hackathons, lifestyle meetups, and mega-highway DPRs; kept strictly MSME-accessible trade fairs, govt camps, workshops, and tenders.
- **Direct Event Deep-Links:** Preserved `[LINK: ...]` URLs during HTML extraction so cards link directly to the specific event/tender page rather than directory homepages.
- **Gemini-Only Reliable Pipeline:** Removed stalling `3.7`/`3.8` models, increased timeout to `150s`, and added `6.5s` pacing + `25s` cooldown retries.
- **UI Polish:** Moved Category dropdown directly above the results grid and added `v1.1` header badge.

## v1.0 (2026-12-14)
- Initial launch with Reclaim TN Tenders API, JSON-LD extraction, 5-step plain-English modal, WhatsApp-green calendar badges, and GitHub Actions sync.
