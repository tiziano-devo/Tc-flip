# Changelog — Twin Cities Flip Scout

## 2026-12-22 — v3.8 (Instant Phone Alerts, Offline CI Tests & Docs Refresh)
- **Instant Phone Alerts (`scraper.py` + `refresh.yml`):** Added `find_alertable_deals()` and `send_alerts()` supporting optional `NTFY_TOPIC` and `DISCORD_WEBHOOK_URL` GitHub Actions secrets for brand-new high-signal MN drops and auctions closing within 6 hours.
- **Offline Unit Test Suite (`tests/test_scraper.py`):** Added unit tests covering `BULKY_KEYWORDS`, `resolve_bp()`, `parse_auction_card()` price isolation, K-BID/BidWrangler year-rollover date parsing, market signal mining, and alert deduplication; wired into `.github/workflows/refresh.yml`.
- **Docs Refresh:** Updated `README.md` and `CHANGELOG.md` through v3.8.

## 2026-12-22 — v3.7 (Offline PWA, Inline Bin/SKU & Reprice Reset, Schedule C Log)
- **Installable Offline PWA:** Added `manifest.json`, `icon.svg`, `sw.js` (cache-first app shell + stale-while-revalidate `deals.json`), and mobile home-screen meta tags.
- **Inline Bin/SKU & Reprice ↻ Timer Reset:** Added clickable `+ Bin` / `BIN ✎` pills and a `Reprice ↻` inline drawer on `Bought`/`Listed` cards to drop list price and reset the 7/14/30-day velocity clock.
- **Mileage & Supplies Tax Log (Schedule C):** Added 1-tap Twin Cities pickup mileage presets ($0.70/mi IRS rate), manual supplies/overhead logging, Tax CSV export, JSON sync, and automatic deduction from the 9–5 Monthly Net Goal bar.

## 2026-12-22 — v3.6 (9–5 Exit Goal Tracker, Actual Sold Modal & 7/14/30d Velocity Loop)
- **9–5 Exit Scoreboard:** Added editable Monthly Net Goal bar, MTD realized net, flips-to-goal estimator, and unlisted/stale counters on the Resell tab.
- **Close Flip · Realized Net Modal:** Captures actual sold price, channel (eBay/Mercari/FB Cash/CL Cash), actual fees, shipping, sold date, and Bin/SKU.
- **Velocity Loop & JSON Restore:** Added `Reprice / List` filter chip with `UNLISTED 2d+`, `7d · SEND OFFERS`, `14d · DROP 10%`, and `30d+ · SELL SIMILAR` badges, plus **Import JSON** backup restore and expanded CSV export.

## 2026-12-22 — v3.5 (Global Price Check, STR Calculator & Live MN Trends)
- Added header **Price Check** toggle, Watchlist **Comp** button targeting individual lots, eBay Active / PriceCharting / Google Shop links, and a 90-day Sell-Through Rate (STR) calculator.
- Expanded `RESALE_SIGNAL_PATTERNS` so live MN market signals prioritize trending chips, added multi-site quick search and trend filter pills, and self-healed legacy `$700` catalog defaults.

## 2026-12-22 — v3.4 (ShopGoodwill MN & Reselling Studio)
- Added **ShopGoodwill MN** (`sellerId=106`, Brooklyn Park local pickup) via BuyerAPI, multi-lot `Catalog` badges, Watchlist source filter, and rebuilt **Resell** tab with Resell Ledger + 3-mode Reselling Studio (Buyer / FB Sell / eBay 80-char SEO).

## 2026-12-22 — v3.2–v3.3 (Sunflower UI, Recently Expired Tab & 11 MN Sources)
- Launched Sunflower design system, fixed scraper card price isolation & bulky filters, added automatic **Recently Expired** tab, and expanded to GovDeals, MNBid, Public Surplus, GSA, Municibid, Purple Wave, K-BID MN, UMN ReUse, AuctionMasters, and Bid-2-Buy.

## 2026-12-18 — v2.3 (r/Flipping 2026 Playbook Upgrades + K-BID Sync)
- **Synced 3 new K-BID Twin Cities lots (`NEW`):** `K-BID-FFMN` (Maple Grove, direct `#67895`), `K-BID-LAFT` (Apple Valley, auctioneer `#518731`), and `K-BID-MVP` (Farmington, affiliate `#523770`). Total feed is now 23 lots (17 open, 6 closed).
- **Updated bids & closures:** `23705-206` (Autel Evo 2 Enterprise V3) bumped to `$925` (`prev_bid: $875`, `+$50` delta, 13 bids); `25804-3513` (HP 508X toner, closed 11:48 AM CST) marked `CLOSED`.
- **50% Anchor Lot Rule button:** 1-tap Max Bid setter (`0.50 × estResale` / sellable subtotal) in both **Deals** inline expanded cards and **Comps** Sold Comps Median Helper.
- **ABP vs. ATP KPI strip (`Watchlist`):** Displays Average Buy Price (landed cost across `Won` lots) vs. Average Ticket Price (est. resale).
- **3 Reselling Model tier presets (`Comps / Thrift Calculator`):** Quick-tap **Bread & Butter ($1–$5)**, **Mid-Tier (<$25)**, and **High-Ticket ($500+)** pills dynamically updating BUY/MAYBE/PASS ROI and net floor hurdles.
- **Risk & Speed badges + 18% BP preset (`Deals` & `scraper.py`):** Added `detect_lock_risk()`, `detect_risk_warning()`, `detect_weekday_pickup()`, and `estimate_time_flag()` in `scraper.py` + `Verify Lock` / `Weekday Pickup` / `Fast Ship` / `20m+ Check` pills and **High/HiBid 18%** BP preset in the UI.
- **Expanded Field Guide:** Added **2026 Playbook** summary (B2B office toner calls, vintage purses & NWT larger sizes), 1-tap **Copy eBay Policy** button (`"Returns accepted for full refund upon return; no partial refunds."`), and **Vintage Purses / Apparel** niche benchmark chip.

## 2026-12-18 — v2.2.1 (eBay Sold Lowest+Ship Sort)
- eBay Sold comp links always sort by **Price + Shipping: lowest first** (`LH_Sold=1&LH_Complete=1&_sop=15`) so results stay anchored to exact keywords.

## 2026-12-18 — v2.2 (Browser-Side Thrift Scout + Dec 18 Sync)
- **Browser-side Barcode & Lazy OCR (`Comps` tab):** Added native `BarcodeDetector` scanning on snapped/uploaded photos (with graceful fallback message on browsers without support, e.g., iOS Safari) and on-demand `tesseract.js` (`5.1.1`) OCR extracting tappable brand/model/SKU chips that auto-fill Title/Model and the collapsible **External Lookup** drawer.
- **Future Vision API Hook:** Added `FlipScoutAdapter.identifyPhoto(blob)` stub wired to `window.FLIP_SCOUT_CONFIG.apiBaseUrl`.
- **Fast Buy / Pass Thrift Calculator:** Added thumb-friendly **Per-Pound (Goodwill Bins)** (`$1.79` / `$1.99` / `$2.29`/lb presets + custom) vs. **Flat Tag (UMN ReUse / Thrift)** toggle with instant **Cost**, **Fees + Ship**, **Max Safe Buy**, **Net / ROI**, and bold **BUY / MAYBE / PASS** verdict.
- **Unified Thrift Haul Log:** Added one-tap **+ Save to Haul** persisting `source_type: "thrift"` entries (compressed thumbnail, sourcing spot, condition, cost, resale, verdict, notes) alongside auction lots in **Watchlist**, plus a **Thrift** filter pill, **Auctions vs. Thrift Haul** totals strip, and expanded JSON/CSV export fields.
- **Dec 18 Status & Sheet Sync:** Aligned `deals.json` and Google Sheet (`GovDeals Twin Cities Flip Tracker (Dec 2026)`) — marked 4 Dec 17 lots `CLOSED`, marked 4 Dec 18 lots `CLOSING TODAY` (flagging `25803-2783` as `"no longer available"`), verified direct/mirror/fallback listing URLs, and logged the Dec 18 upgrade entry in `Dashboard & Rules`.

## 2026-12-17 — v2.1 (GitHub Pages + Actions Auto-Update Package)
- Packaged standalone GitHub Pages + Actions bundle: `index.html`, `deals.json`, `scraper.py`, `tests/test_scraper.py`, `.github/workflows/refresh.yml`, `PLAN.md`, `README.md`.
- Added swappable `window.FLIP_SCOUT_CONFIG` and `FlipScoutAdapter` (`fetchDealsFeed`, `refreshSingleLot`) for zero-rewrite Cloudflare Worker upgrades.
- Added header **Refresh** button, `Last synced` badge, `bid_delta` badges, `comp_low`/`comp_median`/`comp_high` display, `url_verified` badges, `CLOSED` flags, and non-destructive `localStorage` merging.
- Verified direct URLs across all 13 active lots (direct GovDeals/K-BID, verified GovAuctions mirrors, clearly labeled bulk/unindexed seller fallbacks).

## 2026-12-17 — v2.0 (Mobile-First Standalone Rebuild)
- Rebuilt single-page mobile-first Canvas web app with bottom tab navigation (`Deals`, `Comps`, `Watchlist`, `Guide`), full 13-lot dataset, live CST countdowns, inline profit/ROI math, ST3 tax toggle (0% vs 8%), platform BP presets, and `localStorage` persistence.
