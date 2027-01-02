# Technical Context — SunFlip

## Runtime & Tooling
- **Frontend:** Static HTML5 + Vanilla ES6 JS + Tailwind CSS v3.4.17 (pre-compiled minified `./tailwind.css`) + Google Fonts (`Space Grotesk`, `Inter`).
- **Scraper:** Python 3.11+ (`requests`, `beautifulsoup4`), `unittest` offline suite (`tests/test_scraper.py` — 22 tests). Cross-platform close labels via `format_close_label()`. Regional metros (`chicago`, `desmoines`, `milwaukee`) combine BidWrangler `/api/auctions` + HiBid SSR `<script id="hibid-state">` (enforcing root `hibid.com/robots.txt`, reading `lotState.highBid` / `minBid` and ignoring placeholder `Lot.bidAmount: 123.45`).
- **CI/CD:** GitHub Actions (`.github/workflows/refresh.yml`, cron `0 */4 * * *` + `workflow_dispatch`, `permissions: contents: write`) + GitHub Pages (`main` branch → `https://sunflip.app/`).
- **Cloud & Payments:** Supabase (`zuyqqclhqeolovgddyse`), Stripe Monthly (`$15`) & Annual (`$119`) redirecting to `https://sunflip.app/?upgraded=1`, PostHog analytics, eBay Partner Network affiliate link tagging.
- **Node/CLI Tools:** `node` (SW check + inline JS validation), `npx --yes tailwindcss@3.4.17`, `gh` CLI.

## 5 Metros (`METRO_CONFIGS` in `index.html`)
| Key | Name | State | Tax Rate | ShopGoodwill Seller | CL / FB Slug | Default City | Mileage Presets (`$0.70/mi`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `twincities` | Twin Cities, MN | MN | `8%` | `#106` (Brooklyn Park) | `minneapolis` | Roseville, MN | Brooklyn Park (24), St. Paul Bins (16), UMN ReUse (14), Plymouth / MG (28) |
| `chicago` | Chicago, IL | IL | `10.25%` | `#135` | `chicago` | Evanston, IL | Romeoville Bins (32), Sturtevant Bins (54), North Suburbs (22), West Suburbs (26) |
| `milwaukee` | Milwaukee, WI | WI | `7.9%` | `#134` | `milwaukee` | Wauwatosa, WI | Sturtevant Bins (28), Waukesha Run (24), North Shore (18), West Allis (14) |
| `desmoines` | Des Moines, IA | IA | `7%` | `#102` (Johnston IA) | `desmoines` | West Des Moines, IA | Johnston Goodwill (16), Des Moines Bins (14), Ankeny Run (22), Ames Run (64) |
| `duluth` | Duluth, MN | MN | `8.875%` | `#106` (GESMN) | `duluth` | Hermantown, MN | Hermantown Run (14), Superior, WI (16), Cloquet Run (38), Twin Cities Run (300) |

## Fee, Cap & Tax Constants
- Auction bid cap: `< $5,000` (`MAX_BID_USD = 5000.0`); Craigslist cap: `<= $450` (`MAX_CL_PRICE_USD = 450.0`).
- BP rates: MNBid/GSA/ShopGoodwill `0%` (`~$2.99–$3` SGW handling), Public Surplus `7%`, Municibid `9%`, K-BID/UMN ReUse/Purple Wave/GovDeals USPS `10%`, GovDeals `12.5%`, Getac `13.5%`, AuctionMasters/Bid-2-Buy/BidWrangler `15%`, local cash CL/FB `0%` BP + `taxExempt: true`.
- eBay selling fee: `13.25%` + outbound shipping (`$15` local / `$20` auction; Studio tiers `$6`/`$12`/`$20`/`$0`).
- IRS mileage rate: `$0.70/mi`. Tax reserve estimate: `25%` of `(realized profit - expenses)`.
- Mandatory eBay Sold URL params: `LH_Sold=1&LH_Complete=1&_sop=15`.

## `localStorage` & `sessionStorage` Keys
- `tc_flip_scout_deals_v3` — deals & pipeline items
- `tc_flip_scout_pinned_kw_v1` — pinned local search keywords (max 8)
- `tc_flip_scout_expenses_v1` — Schedule C mileage & supplies entries
- `tc_flip_scout_bolo_v1` — saved BOLO keywords
- `tc_flip_scout_float_v1` — sourcing float cap (default `3000`)
- `tc_flip_scout_metro_v1` — active metro key (default `twincities`)
- `sunflip_resell_mode_v1` — pinned Resell mobile mode (`sell` / `find` / `business`)
- `sessionStorage`: `sunflip_sw_reloaded_v63` — one-shot SW update reload guard

## Deep-Link Query Params (`applyLaunchParams`)
- `?tab=list|local|auction|thrift`
- `?mode=sell|find|business`
- `?pricecheck=1`
- `?upgraded=1`

## Local Validation Commands
```bash
npx --yes tailwindcss@3.4.17 --content ./index.html -o ./tailwind.css --minify
node --check sw.js
python3 -m py_compile scraper.py
python3 -m unittest discover -s tests -v
```
*(Also run an inline Node script verifying JSON-LD, inline `<script>` syntax via `new Function()`, 0 duplicate HTML IDs, expected `el(id)` refs — only dynamic `clearExpiredBtn` may be absent from static HTML — `emerald-*` = 0, `#panelLocal` `blue-*`/`purple-*`/`slate-*` = 0, balanced `<section>`/`<div>`/`<details>`, and `LH_Sold=1&LH_Complete=1&_sop=15` on all eBay Sold URLs.)*
