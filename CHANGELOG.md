# Changelog — SunFlip (formerly Twin Cities Flip Scout)

## 2027-01-02 — v6.1.0 (Revenue Leaks Fixed & Regional HiBid Scrapers)
- **Guest Impulse Stripe Checkout:** Removed the pre-checkout sign-in wall in `openStripeCheckout()` so visitors can pay directly via Apple Pay / Google Pay / Stripe Payment Links. Added `public.pending_pro_entitlements` + auto-claiming `handle_new_user()` trigger in `supabase/schema.sql`, and updated `stripe-webhook/index.ts` to store pending guest entitlements and send 1-tap `inviteUserByEmail` activation links automatically.
- **Chicago, Des Moines & Milwaukee Locked Pro Gems:** Added polite HiBid SSR scraper + Catalog Gem X-Ray (`_is_hibid_allowed()` enforcing root `hibid.com/robots.txt`, ignoring placeholder `Lot.bidAmount: 123.45`) and expanded `REGIONAL_METRO_SPECS` (`Powers Auction IL/IA/WI`, `ABJ Sales WI`, HiBid Chicagoland/Des Moines/Milwaukee). Added NFKD ASCII folding for accented titles (`Pokémon`) and refined Milwaukee tool vs. sports regex. Regenerated feeds: **Chicago** `0 → 26` locked gems (`31` Pro gems), **Des Moines** `0 → 31` locked gems (`36` Pro gems), **Milwaukee** `30 → 70` locked gems (`80` Pro gems).
- **Flipwise Paywall Alignment:** Aligned `#proModal` bullets 1-to-1 with real `isEffectivePro()` gates — Free keeps calculators, JSON backup/import, and up to **25 active inventory items** (`Bought`/`Listed`); Pro unlocks **unlimited inventory**, **cross-device Cloud Sync**, and **1-click CPA Schedule C Tax Packet CSV (`#exportTaxPacketBtn`) + Ledger/Tax CSV exports**.
- **Buyer-Intent EPN Affiliate Links:** Preserved all `LH_Sold=1&LH_Complete=1&_sop=15` URLs and added high-intent Buy-It-Now **Buy Part / Charger ↗** links (`LH_BIN=1&_sop=15`) in Auction Calculator (`#aucEbayPartsLink`) and Reselling Studio (`#studioEbayPartsLink`), plus **eBay Ending Soon ↗** (`LH_Auction=1&_sop=1`) sourcing pills in Resell → Find.
- **Cross-Platform Scraper Dates, Header Declutter & Cache Bump:** Replaced all 4 Unix-only `%-d`/`%-I` `strftime` calls with `format_close_label()` (`22/22` tests passing on Windows 11 & Linux). Removed the version pill and tax pill from the top `<header>` (keeping the ST3 Sales Tax toggle inside the Watch Filters drawer across all screen sizes and lighting `#mobileFiltersDot` when active). Bumped `tailwind.css?v=6.1.0`, `sw.js` → `sunflip-v67`, `sunflip_sw_reloaded_v67`.

## 2027-01-01 — v6.0.1 (Live QA Polish)
- Fixed half-up decimal rounding in Thrift Bins per-lb pricing (`2.5 × $1.99` now outputs `$4.98` instead of `$4.97`).
- Tightened Auction platform preset button spacing on `360px` Android screens so `ShopGoodwill` renders completely unclipped.
- Cache bump: `tailwind.css?v=6.0.1`, `sw.js` → `sunflip-v66`, `sunflip_sw_reloaded_v66`.

## 2027-01-01 — v6.0 (Complete Usability Overhaul)
- **Global UX & On-Demand Price Check:** Upgraded `showToast(msg, actionOpts)` with interactive amber pill buttons (`Undo`, `List Now →`), added 1-tap `Undo` on Watch deletion, added floating `#backToTopBtn` (`↑ Top`), made `#lookupCard` toggleable cleanly across ALL 4 tabs with `#closeLookupCardBtn` always shown, folded Median/Demand/Lens helpers into `<details id="lookupExtrasFold">` (auto-opened when targeting a listing), and preserved `metro` when promoting catalog gems.
- **Watch Tab Polish:** Moved `#listSearchInput` above the collapsible mobile filter drawer with inline `#clearListSearchBtn` (`×`) and desktop `/` keyboard shortcut, excluded search text from `#mobileFiltersDot`, added 1-tap `Reset Filters` on empty filtered views, made `#buildRouteBtn` tooltip metro-neutral, routed `#hustleUnlistedBtn` straight to `Resell → Sell` (`Ready to List`), and replaced remaining `slate-*` classes with sunflower `stone-*`/`amber-*`.
- **Auction Tab Overhaul:** Replaced leftover `$180/$1,400` defaults with empty-safe `READY` state, added built-in `#aucTitleInput` + `#aucEbaySoldLink` (`LH_Sold=1&LH_Complete=1&_sop=15`) + `Clear`, updated 6 platform presets (`GovDeals 12.5%`, `K-BID 10%`, `Local / Estate 15%`, `ShopGoodwill 0% + $2.99`, `MNBid 0%`, `Pub. Surplus 7%`), tucked secondary inputs + Lot Splitter into `<details id="aucMoreOptionsFold">` with live summary, fixed `metro: activeMetro` bug on save, added **`Won / Bought ✓`** with `[List Now →]` toast, and cleaned `slate-*` → `stone-*`/`amber-*`.
- **Thrift & Bins Overhaul + Real Metro Addresses:** Added sticky mobile 3-mode switcher (`Check Item` / `Cart Split` / `Spots & Guide`) with desktop side-by-side layout, empty-safe `READY` state, built-in `eBay Sold ↗`, Flat Tag ($) vs **Bins Per-Pound (`lb × $/lb`, `$1.79`/`$1.99`/`$2.29` quick pills)** toggle, dual `Save to Watch` / **`Bought It ✓`** (`[List Now →]` toast), empty-safe Cart Split redirecting straight to `Ready to List` with `metro: activeMetro`, verified real Goodwill Outlet addresses with Google Maps `Map ↗` links for all 5 metros (`METRO_CONFIGS.thriftSpots` + `thriftSpotOptions`), and collapsible 25-Min Thrift Check with live progress (`0/6 checked`).
- **Cache Bump:** `tailwind.css?v=6.0`, `sw.js` → `sunflip-v65`, `sunflip_sw_reloaded_v65`.

## 2026-12-31 — v5.9.2 (Placeholder-Only Price Check & Clear/Close Polish)
- **No Fake Auto-Fill:** Cleared the old default `"Lot of 10 NEW HP 508X LaserJet Toner"` value from `#itemNameInput` in favor of a gray example placeholder (`"e.g., Bose Wave Radio, Fluke 87V, HP 508X Toner"`) and removed the `'surplus electronics'` fallback in `#localPriceCheckBtn`. Price-checking from any deal card or catalog gem still auto-fills that item's title.
- **Clear & Close Controls:** Added `#clearItemNameBtn` (`×`), `#closeLookupCardBtn` (`Close ×`, hidden on Auction/Thrift tabs), hid `#cleanQueryRow` when empty, guarded empty lookup link clicks and `Drop Last Word`, and moved `#clearPhotoBtn` under the photo box so snapped photos remain removable even with an empty title.
- **Palette & Cache Bump:** Swapped `#lookupCard` `slate-*` classes for sunflower `amber-*`/`stone-*` tokens, bumped `tailwind.css?v=5.9.2`, `sw.js` → `sunflip-v64`, `sunflip_sw_reloaded_v64`.

## 2026-12-30 — v5.9.1 (Resell Polish Follow-Ups & Auto-Synced Studio)
- **Thumbnail CSS Override Fix:** Added `.deal-thumb.hidden/.gem-thumb.hidden` and `.deal-thumb.flex/.gem-thumb.flex` display overrides so photo-less linked deals in Studio no longer show an empty `48×48` box and fallback box icons center cleanly.
- **Auto-Sync Studio Linked Bar:** `renderDealList()` now invokes `syncStudioLinkedBar()`, automatically clearing Studio inputs and hiding `#studioLinkedBar` if a linked deal is deleted, hiding `Mark Listed` on `Sold`/`Passed` deals, and disabling it as `Listed ✓` once listed.
- **Smart Mode & Deep-Links:** Added `transientResellMode` so programmatic jumps and `?mode=sell|find|business` win without overwriting pinned preferences, while unpinned users re-evaluate `getDefaultResellMode()` on entering `Resell`.
- **UX & Metro Routes:** Closed `#bizDataMenu` (`Data ▾`) on outside click or `Escape`, and made `#buildRouteBtn` metro-aware (`ShopGoodwill IA` + `ShopGoodwill MN`, metro filter, state suffix, metro toast copy).
- **Cache Bump:** `tailwind.css?v=5.9.1`, `sw.js` → `sunflip-v63`, `sunflip_sw_reloaded_v63`.

## 2026-12-30 — v5.9 (Resell & Local Scanner Rework)
- **3-Mode Resell Workbench (`#panelLocal`):** Added sticky mobile pill switcher (**Sell** / **Find** / **Business**); desktop (`>=1024px`) displays the collapsed Business strip full-width on top and **Sell** + **Find** side-by-side.
- **Sell Mode:** Added thumbnail-backed **Ready to List** queue (`Bought` + `Listed` deals), removed fake `"Sonos Amp"` defaults, rebuilt Reselling Studio as a 3-step flow (`Item & price` → `Where to sell` → `Compare & copy`), hid shipping tiers outside eBay mode, fixed `"Copy Copy/Message"` → `Copy listing`, and added 1-tap `Mark Listed`.
- **Find Mode:** Replaced 3 walls of 16 chips with a unified metro-aware search bar (`Goodwill`, `Craigslist`, `Facebook`, `eBay Sold`), a single top-8 trending row with inline quick-open links, a collapsed `More ideas & custom pins` fold, and a merged **Found something?** quick-add/price-check card.
- **Business Mode & Theme Cleanup:** Added collapsed 4-KPI strip (`Goal`, `Profit Banked`, `Profit Waiting`, `Tax Set-Aside`), folded Ledger / Mileage / Source Stats, tucked Import/Export/Backup into `Data ▾`, added metro-aware `tripPresets` across all 5 `METRO_CONFIGS` entries, and removed off-palette `blue-*`/`purple-*`/`slate-*` classes inside `#panelLocal`.
- **Cache Bump:** `tailwind.css?v=5.9`, `sw.js` → `sunflip-v62`, `sunflip_sw_reloaded_v62`.

## 2026-12-30 — v5.8.1 (Mobile Gem Layout & SW Anti-Cache-Skew)
- Switched gem rows to a 2-row `flex-col` layout to prevent 1-letter-per-line title wrapping at `360px`, kept `Show all ▾` `whitespace-nowrap`, and locked `.deal-thumb`/`.gem-thumb` dimensions inline.
- Upgraded `sw.js` (`sunflip-v61`) with `cache: 'reload'` on install, network-first HTML navigations, `?v=` cache-busting, and a one-shot `controllerchange` reload guard.

## 2026-12-30 — v5.8 (Zero-Extra-Request Real Item Thumbnails)
- Extracted real item thumbnails inline across all 5 metros (`normalize_image_url`, `extract_bidwrangler_image`, 0 extra HTTP requests; 100% photo coverage on initial sweep).
- Rendered thumbnails on deal cards and gem rows, and pre-filled the Google Lens image URL input.

## 2026-12-30 — v5.7 (Live-Only Feeds & Mobile Discovery Mode)
- Removed fake/sample `DEFAULT_DEALS` entirely so visitors always see live data or an honest offline message.
- Added Mobile Discovery Mode to hide overwhelming secondary filters and tools on narrow phone screens.

## 2026-12-29 — v5.6 (Desktop Widescreen Layout & More Gems)
- Added widescreen `1440px` layout improvements, weighted ROI fixes, and expanded Catalog Gem X-Ray appeal scoring and junk rejections.

## 2026-12-25 to 2026-12-27 — v5.1–v5.5 (SunFlip Rebrand, Cloud Sync, Stripe Pro & 5 Metros)
- Rebranded to **SunFlip** with 3C sunflower logo, dark Fibonacci seed-spiral backdrop, and custom domain **`https://sunflip.app/`**.
- Added **Supabase** Auth, cross-device Cloud Sync, RLS-gated `{metro}_pro` feeds, **Stripe** Monthly (`$15`) / Annual (`$119`) checkout & Customer Portal, iOS/Android cross-platform polish, 5 Midwest metros (`twincities`, `chicago`, `milwaukee`, `desmoines`, `duluth`), per-user BOLO push alerts, and shareable Flip Win Cards.
- Moved feed refreshes to every 4 hours UTC (`0 */4 * * *`) in `.github/workflows/refresh.yml` and simplified user-facing jargon (`comp`/`STR` labels).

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
