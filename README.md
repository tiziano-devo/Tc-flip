# SunFlip v6.0 — Auction X-Ray & Reseller OS

Mobile-first Android, iPhone & Desktop reselling SaaS PWA powered by **GitHub Actions** (4-hour 5-metro auction & Catalog Gem X-Ray sweeps + per-user BOLO push alerts), **Supabase** (Auth, cross-device Cloud Sync, RLS-gated Pro feeds), **Stripe** (Pro checkout & Customer Portal), and **GitHub Pages**.

**Live App:** https://sunflip.app/

## Five Live Midwest Metros (`METRO_CONFIGS`)
- **Twin Cities, MN** (`twincities` · 8% tax · ShopGoodwill MN `#106` Brooklyn Park pickup · St. Paul Bins · Craigslist/FB `minneapolis`)
- **Chicago, IL** (`chicago` · 10.25% tax · ShopGoodwill IL `#135` · Romeoville & Sturtevant Bins · Craigslist/FB `chicago`)
- **Milwaukee, WI** (`milwaukee` · 7.9% tax · ShopGoodwill WI `#134` · Milwaukee & Sturtevant Bins · Craigslist/FB `milwaukee`)
- **Des Moines, IA** (`desmoines` · 7% tax · ShopGoodwill IA `#102` Johnston pickup · Des Moines Bins · Craigslist/FB `desmoines`)
- **Duluth, MN** (`duluth` · 8.875% tax · ShopGoodwill MN `#106` GESMN · Duluth Bins · Craigslist/FB `duluth`)

Sources include GovDeals (standard, USPS, Getac), MNBid, Public Surplus, GSA Auctions, Municibid, Purple Wave (non-vehicle only), ShopGoodwill BuyerAPI, K-BID, UMN ReUse, AuctionMasters, Bid-2-Buy, and 5+ MN BidWrangler houses.

## Key Features (through v6.0)
- **Complete Usability Overhaul (v6.0):** Actionable toast notifications (`Undo` on Watch deletion, `List Now →` from Bought items into Studio), floating `↑ Top` button, on-demand placeholder-only Price Check (`#lookupCard`) toggleable on all 4 tabs with folded Median/Demand/Lens tools, always-visible mobile Watch search with inline `×` clear & desktop `/` shortcut, empty-safe `READY` Auction calculator (built-in `eBay Sold ↗`, 6 real-world presets incl. `Local / Estate 15%` & `ShopGoodwill 0% + $2.99`, folded secondary options, `Won / Bought ✓`), and 3-mode mobile **Thrift & Bins** tab (`Check Item` / `Cart Split` / `Spots & Guide`) with Flat Tag vs Bins Per-lb pricing, Cart Split → Ready to List, verified real Goodwill Outlet addresses (`Map ↗`) for all 5 metros, and collapsible 25-Min Thrift Check (`0/6 checked`).
- **Catalog Gem X-Ray & Real Item Thumbnails (v5.6–v5.8.1):** Extracts hidden high-margin lots and real item thumbnails inline with zero extra HTTP requests, 2-row `flex-col` gem rows for `360px` Android screens, inline thumbnail size locks, and pre-filled Google Lens image URLs.
- **Live-Only & Mobile Discovery Mode (v5.7):** Removed all fake/sample deals and fake Studio/Calculator defaults; dense filters tuck away on mobile so live flips take center stage.
- **Reworked 3-Mode Resell & Local Finds Tab (v5.9–v5.9.1):**
  - **Sell:** Thumbnail-backed **Ready to List** queue (`Bought` + `Listed` deals) wired into a 3-step Reselling Studio (eBay / Facebook / Buyer offer), eBay shipping tiers shown only in eBay mode, live net compare, `Copy listing`, 1-tap `Mark Listed`, and auto-sync/clear when deals change or get deleted in Watch.
  - **Find:** Single metro-aware search bar (`Goodwill`, `Craigslist`, `Facebook`, `eBay Sold`), top-8 trending chips with inline quick-open links, collapsed `More ideas & custom pins` fold, and merged **Found something?** quick-add/price-check card.
  - **Business:** Collapsed 4-KPI summary strip (`Goal`, `Profit Banked`, `Profit Waiting`, `Tax Set-Aside`), expandable Ledger / Schedule C Mileage & Supplies (`$0.70/mi`, metro-aware pickup presets) / Source Stats folds, and a `Data ▾` menu (Import JSON, Export CSV, Backup JSON) that closes on outside click / `Escape`.
  - **Desktop (`>=1024px`):** Business strip spans full width on top while Sell and Find render side-by-side.
- **Offline PWA & Anti-Cache-Skew Service Worker (`sw.js` `sunflip-v65`):** Uses `cache: 'reload'` on install, network-first HTML navigations, network-first feeds with cache fallback, and a one-shot `controllerchange` reload guard.
- **Supabase Cloud Sync, Stripe Pro & BOLO Push Alerts (v5.2–v5.5):** Cross-device Watchlist/settings sync, RLS-gated `{metro}_pro` feeds, Stripe Monthly (`$15`) / Annual (`$119`) checkout + Customer Portal, Flip Win Card sharing, and optional `ntfy.sh` / Discord drop & closing-soon alerts.
- **Metro-Aware Pickup Routes & Deep-Links:** Google Maps `#buildRouteBtn` filters by active metro (`ShopGoodwill MN`/`IA` mapped), and `applyLaunchParams()` supports `?tab=list|local|auction|thrift&mode=sell|find|business&pricecheck=1`.

## Optional: Enable Free Phone Push Alerts (2 Minutes)
1. Install the free **ntfy** app (iOS / Android) and subscribe to a private topic name (e.g. `tc-flip-yourname-9482`), or create a Discord channel webhook.
2. In your GitHub repo go to **Settings → Secrets and variables → Actions → New repository secret**:
   - Add `NTFY_TOPIC` and/or `DISCORD_WEBHOOK_URL`
   - *(Optional Pro backend)* `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`
3. Every 4 hours UTC (or manual **Actions → Refresh TC Flip Scout Deals → Run workflow**), GitHub Actions runs tests, refreshes all 5 metro feeds, validates JSON, and commits any changes.

## Local Validation
```bash
npx --yes tailwindcss@3.4.17 --content ./index.html -o ./tailwind.css --minify
node --check sw.js
python3 -m py_compile scraper.py
python3 -m unittest discover -s tests -v
```

## AI Agent Memory & Rules
Project context, design guardrails, and architecture live in:
- [`AGENTS.md`](./AGENTS.md) — shared agent instructions
- [`.clinerules`](./.clinerules) — Cline Memory Bank rules
- [`memory-bank/`](./memory-bank/) — `projectbrief.md`, `productContext.md`, `systemPatterns.md`, `techContext.md`, `activeContext.md`, `progress.md`
