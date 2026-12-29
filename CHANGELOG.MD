# Changelog

## [v2.0.0-beta] - 2026-12-29 (Branch: `feat/radar-v2-ui`)
### Added
- **4-Color Flat-Print Design System & Paper Texture:** Implemented `Paper #FFFFFF`, `Air #8FD3FF`, `Plum #3F172D`, and restrained `Coral #F5705A`, with a two-layer uncoated book-paper texture (`280px` warm-stone mottle + `180px` fine pulp grain via `multiply`) across the canvas, cards, Air lead bodies, 4-cell title blocks, View Brief modal, and View all sheet.
- **38-District Coral Monoline Landmark Strip:** Replaced basic tiles with `All Tamil Nadu` + all `38` districts (including `Krishnagiri`), each rendered as a uniform `52×52` Coral monoline SVG (`viewBox="0 0 64 64"`, `fill="none"`) above the district name only, with hidden scrollbar, `Swipe →` / `நகர்த்துக →` cue, and active Plum state with a `7×7px` Air corner dot.
- **Card Badges & 4-Cell Title Block Icons:** Added flat Coral scalloped rosette ribbon badges beside Major Notice titles, red lollipop map pins top-right next to district names, red `#A3231C` `Closing in X days` / `Closes today` urgency tags, and uniform 4-cell title blocks with distinct Plum+Air icons (`Source` globe, `Read on` open book, status-aware icon, `Checked by` shield-check).
- **Framed View Brief Modal & Audio Transcript:** Added `12px` mobile / `24px` desktop outer margin, numbered `1–5` Air square step badges, restored 4-cell title block above the disclaimer, and `manifest.json` Tamil transcript card.
- **Filter Recovery & Accessibility:** Added active-filter strip with 1-tap `Clear all` / `அனைத்தையும் நீக்கு`, framed zero-results empty state, `aria-live="polite"` status updates, modal/sheet focus move-in and restore, `touch-action: manipulation`, safe-area bottom padding, and `prefers-reduced-motion` fallbacks.

### Changed
- **Mirrored Air Lead Cards:** Both *Closing within 7 days* and *Major department notices* now highlight their `#1` lead card with the Air `#8FD3FF` upper body and Paper 4-cell title block (consistent across SSR, language toggle, and View all sheet).
- **Zero-Jump Calendar & Circular Badges:** Rebuilt calendar grid lines with fixed summary (`min-height: 48px`) and uniform cell heights (`58px` mobile / `64px` desktop), replaced square/dot markers with circular `#1E8E4E` count pills (`border-radius: 999px`), and defaulted Explore sorting to today-first.
- **Refined Tamil Labels & Numbers Strip:** Updated UI labels to natural Tamil (`புதுப்பித்த தேதி`, `நிலுவையில் உள்ளது`, `உறுதிப்படுத்தப்பட்டது`, `படித்துக் காட்டு`, `பொருள் அரசு இணையதளம் அல்ல.`), turned Numbers Strip numerals crisp white (`#FFFFFF`), and added banned-word sanitization on SSR and client renders.

### Fixed
- **District Count & Select Layout Bugs:** Unified district tile, `<select>`, calendar summary, and list counts under one matching scope, fixed border overlap across `"Select district"`, fixed clipped tile labels (`Chengalpattu`), and verified zero horizontal overflow across `360px`–`1280px` with `npm run build` passing.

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
