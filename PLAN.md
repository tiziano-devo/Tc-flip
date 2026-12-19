# TC Flip Scout v2 (GitHub Pages + Actions) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Package TC Flip Scout v2 as a zero-dependency GitHub Pages + GitHub Actions auto-updating web app backed by static `deals.json`, with a swappable data-source adapter so an on-demand Cloudflare Worker live-refresh API can be plugged in later without rewriting the UI.

**Architecture:** `scraper.py` (Python 3 stdlib) fetches GovDeals (MN + USPS), MNBid, Public Surplus, and K-BID, filters strictly for car-trunk-friendly/shippable items under $5,000, merges against the prior `deals.json` to preserve `prev_bid`/`bid_delta` and flag closed lots, and writes `deals.json`. `.github/workflows/refresh.yml` runs twice daily (06:00 & 18:00 UTC = midnight & noon CST) plus `workflow_dispatch`. `index.html` consumes `./deals.json` through `window.FLIP_SCOUT_CONFIG` and `DataAdapter` (`fetchDealsFeed`, `refreshSingleLot`), merging live updates into `localStorage` without overwriting user Watchlist statuses, notes, ST3 tax toggles, or BP overrides.

**Tech Stack:** Python 3.11+ stdlib (`urllib`, `html.parser`, `json`, `re`, `datetime`, `pathlib`), pytest / unittest, GitHub Actions, GitHub Pages, single-file HTML + Tailwind CDN (`3.4.17`) + Lucide CDN (`0.460.0`).

**Spec:** User request for `tc_flip_scout_autoupdate_v2.zip` (Saint Paul, MN surplus flipping constraints: <$5,000, car-trunk/shippable only, direct asset URLs, non-destructive `localStorage` merge, future Cloudflare Worker hook).

## Global Constraints
- Zero third-party Python runtime dependencies in `scraper.py` (stdlib only so GitHub Actions runs cleanly in seconds).
- Strict logistics filter: exclude vehicles, forklifts, trailers, large pallets, LTL freight, heavy shop machinery, and bulky furniture; cap bid/landed estimate at `< $5,000`.
- Direct asset URLs only where an asset ID exists (`https://www.govdeals.com/en/asset/<lot>/<seller>`), never generic search/category URLs when an asset ID is parsed.
- Non-destructive client merge: refreshing `deals.json` never wipes user `userStatus`, `notes`, `taxPct`, `bpPct`, `maxBid`, or `photoData` in `localStorage`.
- Swappable API seam: `window.FLIP_SCOUT_CONFIG = { mode: 'static', dealsUrl: './deals.json', apiBaseUrl: null }`.
- Twice-daily schedule: `0 6,18 * * *` UTC (midnight & noon CST), plus `workflow_dispatch`.

## Review Focus
1. One platform timing out or returning unexpected HTML must never crash or wipe out lots from the other three platforms.
2. GovDeals asset URLs must handle both `seller-lot` strings (e.g. `25804-3513`) and missing/bulk IDs cleanly without fabricating broken asset URLs.
3. Merging a new scrape when `currentBid` drops or stays unchanged must still record accurate `prev_bid` and `bid_delta` (including `0` and negative values) without throwing on `None`.
4. Lots present in the previous `deals.json` that disappear or pass their deadline must be marked `status: "closed"` rather than silently deleted, preserving user Watchlist history.
5. Opening `index.html` locally (`file://`) or in Canvas where `./deals.json` cannot be fetched must fall back seamlessly to embedded default lots and show a clear non-blocking status badge.

---

### Task 1: Seeded `deals.json` Schema
**Files:**
- Create: `deals.json`

**Interfaces:**
- Produces: Top-level JSON `{ schema_version, updated_at, sources, lots[] }` consumed by both `scraper.py` and `index.html`.
- [x] Seed all 13 verified lots with `id`, `lotNumber`, `stream`, `platform`, `title`, `location`, `shippingMethod`, `deadlineISO`, `deadlineLabel`, `currentBid`, `prev_bid`, `bid_delta`, `maxBid`, `bpPct`, `taxPct`, `inboundShip`, `estResale`, `estFees`, `comp_low`, `comp_median`, `comp_high`, `comp_source`, `notes`, `sourceUrl`, `url_verified`, `urlBadge`, `urlNote`, `closed`.
- [x] Verify JSON parses cleanly with `python3 -m json.tool`.

### Task 2: Modular `scraper.py` & Unit Tests (`tests/test_scraper.py`)
**Files:**
- Create: `scraper.py`
- Create: `tests/test_scraper.py`

**Interfaces:**
- Consumes: Previous `deals.json` path.
- Produces: `is_allowed_lot(title, notes, price) -> tuple[bool, str]`, `build_govdeals_asset_url(lot_id) -> tuple[str, bool]`, `merge_lots(prev_lots, fresh_lots, now) -> list[dict]`, `validate_feed(feed) -> list[str]`, `run_scrape(deals_path, now=None) -> dict`.
- [x] Write compact unit tests covering logistics filtering, GovDeals URL construction, `prev_bid`/`bid_delta` merge logic, closed-lot handling, per-platform error isolation, and schema validation.
- [x] Implement `scraper.py` with stdlib-only parsers for GovDeals, MNBid, Public Surplus, and K-BID wrapped in per-platform error isolation.
- [x] Run `python3 -m unittest` / `pytest` and verify 100% pass.

### Task 3: GitHub Actions Workflow & Setup Docs
**Files:**
- Create: `.github/workflows/refresh.yml`
- Create: `README.md`

- [x] Schedule `cron: '0 6,18 * * *'` plus `workflow_dispatch`.
- [x] Commit `deals.json` only when content changes (`git diff --quiet deals.json`).
- [x] Document GitHub Pages setup + Cloudflare Worker live-refresh upgrade steps.

### Task 4: Upgraded `index.html` with Swappable Live-API Adapter
**Files:**
- Create: `index.html`

**Interfaces:**
- Consumes: `window.FLIP_SCOUT_CONFIG`, `./deals.json`, or future `${apiBaseUrl}/deals` & `${apiBaseUrl}/lot/${id}`.
- Produces: `window.FlipScoutAdapter = { fetchDealsFeed, refreshSingleLot }`, header Refresh button, `Last synced` badge, `bid_delta` badges, `comp_low`/`comp_median`/`comp_high` display, `url_verified` status pills, closed badges, and non-destructive `localStorage` merge.
- [x] Validate JS syntax & DOM checks (`check_web_app.py`).
- [x] Zip cleanly to `tc_flip_scout_autoupdate_v2.zip` and verify archive contents.

### Task 5: Future Live-Refresh Upgrade Path (Cloudflare Worker — Optional Later)
- [ ] Deploy a small Cloudflare Worker exposing `GET /deals` (returns the same `deals.json` schema with CORS headers) and `GET /lot/:id` (fetches a single lot page on demand and returns updated `{ currentBid, prev_bid, bid_delta, closed, updated_at }`).
- [ ] Change two lines in `index.html`:
  ```js
  window.FLIP_SCOUT_CONFIG = {
    mode: 'api',
    dealsUrl: './deals.json',
    apiBaseUrl: 'https://tc-flip-scout-api.<your-subdomain>.workers.dev'
  };
  ```
- [ ] Zero UI rewrite required — the Refresh button and single-lot refresh action automatically route through `apiBaseUrl` and gracefully fall back to `./deals.json` if the Worker is unreachable.

### Task 6: Completed Dec 18, 2026 Upgrades (v2.2)
- [x] Verified direct/mirror/fallback listing URLs for all 13 lots (flagged `25803-2783` as `"no longer available"`).
- [x] Added browser-side `BarcodeDetector` API scanning + lazy-loaded `tesseract.js` (`5.1.1`) OCR with tappable text chips that auto-fill Title/Model and the collapsible External Lookup drawer.
- [x] Added `FlipScoutAdapter.identifyPhoto(blob)` stub hook tied to `window.FLIP_SCOUT_CONFIG.apiBaseUrl`.
- [x] Added Fast Buy / Pass Thrift Calculator (Per-Pound Bins `$1.79/$1.99/$2.29/lb` vs. Flat Tag ReUse) and bold **BUY / MAYBE / PASS** verdict.
- [x] Added unified Thrift Haul log (`source_type: "thrift"`), **Thrift** filter pill, **Auctions vs. Thrift Haul** totals strip, and expanded JSON/CSV export fields.
- [x] Synced Google Sheet (`GovDeals Twin Cities Flip Tracker (Dec 2026)`) and `deals.json` statuses for Dec 18 (`CLOSED` on Dec 17 lots, `CLOSING TODAY` on Dec 18 lots).
- eBay Sold comp links always sort by **Price + Shipping: lowest first** (`LH_Sold=1&LH_Complete=1&_sop=15`) so results stay anchored to exact keywords.


## v2.3 (r/Flipping 2026 Playbook Upgrades)
- Synced 3 new K-BID Twin Cities lots (`K-BID-FFMN`, `K-BID-LAFT`, `K-BID-MVP`), Autel Evo 2 `$925` (`+$50`), and closed HP 508X (`25804-3513`).
- Added 50% Anchor Lot Rule button, ABP vs. ATP KPI strip, 3 Reselling Model tiers, lock-risk / weekday pickup / speed badges + 18% BP preset, and expanded Field Guide with 1-tap eBay return policy copy.
