# Project Brief — SunFlip

- **Repo:** `tiziano-devo/Tc-flip`
- **Live URL:** `https://sunflip.app/` (GitHub Pages with Porkbun DNS + `CNAME`)
- **Current Version:** `v5.9.1` (`sw.js` cache: `sunflip-v63`)
- **Identity:** Formerly *Twin Cities Flip Scout*; rebranded in v5.1 to **SunFlip** — a mobile-first SaaS PWA for Android, iOS, and desktop resellers.

## Core Mission
Help solo resellers find undervalued, car-trunk-friendly or shippable local surplus & estate auction flips, verify real sold prices in one tap, split thrift-store hauls, draft listings, and track net profit toward replacing a 9–5 income.

## End-to-End Value Loop
1. **Discover (`Watch` tab):** 4-hour automated sweeps across **5 Midwest metros** (Twin Cities, Chicago, Milwaukee, Des Moines, Duluth) surface live auctions, ShopGoodwill BuyerAPI finds, and hidden **Catalog Gem X-Ray** lots with real item thumbnails.
2. **Verify (`Price Check` + `Auction` / `Thrift` tabs):** One-tap clean eBay Sold links (`LH_Sold=1&LH_Complete=1&_sop=15`), PriceCharting, Google Lens URL lookup (pre-filled from thumbnails), sell-through demand calculator, exact platform BP + metro sales tax math, and Goodwill Bins cart splitting.
3. **Flip & Track (`Resell` tab):**
   - **Sell:** `Ready to List` queue pulled from `Bought`/`Listed` deals → 3-step Reselling Studio (eBay / Facebook / Buyer offer) → live net compare → `Copy listing` + 1-tap `Mark Listed`.
   - **Find:** Single metro-aware search bar across Goodwill, Craigslist, Facebook, and eBay Sold + top-8 trending chips + `Found something?` merged quick-add/price-check card.
   - **Business:** Collapsed 4-KPI summary strip (`Goal`, `Profit Banked`, `Profit Waiting`, `Tax Set-Aside`) with expandable Ledger, Schedule C Mileage & Supplies (`$0.70/mi`, metro-aware presets), Source Stats, and `Data ▾` backup/CSV menu.

## Monetization & Cloud Tiers
- **Free:** Live regional feeds (`deals_free.json`, `feeds/*_free.json`), calculators, local Watchlist/Studio/Business tools, 1 BOLO alert keyword.
- **Pro (`$15/mo` or `$119/yr` via Stripe Payment Links → `https://sunflip.app/?upgraded=1`):** Full RLS-gated `{metro}_pro` Supabase feeds (all unlocked Catalog Gems), cross-device Cloud Sync, and multi-keyword BOLO push alerts.
- **Backend:** Supabase project `zuyqqclhqeolovgddyse` (Auth, `profiles` + Pro feeds RLS, Edge Functions for Stripe webhook & Customer Portal).
