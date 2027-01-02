# System Patterns & Architecture — SunFlip

## File Architecture
- `index.html` (~6,800 lines): Single-file web app containing inline critical `<style>`, JSON-LD metadata, PostHog + eBay Partner Network tagging snippet, all 4 tab panels, modals, Supabase Auth/Sync client, Resell/Studio/Scanner JS, and Service Worker registration.
- `tailwind.css`: Minified Tailwind CSS v3.4.17 compiled from `index.html` (`--content ./index.html -o ./tailwind.css --minify`), loaded with cache-bust query `./tailwind.css?v=5.9.1`.
- `sw.js`: Offline-first Service Worker (`CACHE_NAME = 'sunflip-v63'`).
- `sunflip-config.js`: Runtime config (PostHog, eBay Camp ID, Supabase URL/anon key, Stripe links).
- `scraper.py` + `tests/test_scraper.py`: Python multi-metro scraper (GovDeals, MNBid, Public Surplus, GSA, Municibid, Purple Wave, ShopGoodwill BuyerAPI, K-BID, UMN ReUse, AuctionMasters, Bid-2-Buy, 5+ MN BidWrangler houses, regional IL/IA/WI BidWrangler + HiBid SSR portals & Gem X-Ray) + 22 offline unit tests.
- `deals.json`, `deals_free.json`, `feeds/{metro}_free.json`: Generated static feeds committed every 4 hours by `.github/workflows/refresh.yml`.
- `supabase/schema.sql`, `supabase/functions/stripe-webhook/index.ts`, `supabase/functions/create-portal-session/index.ts`: RLS policies, `{metro}_pro` feed storage, Stripe checkout/webhook sync, Customer Portal session creator.
- `manifest.json`, `icon*.png`, `icon.svg`, `apple-touch-icon.png`, `seed-spiral.svg`, `og-preview.png`, `CNAME`, `robots.txt`, `sitemap.xml`: PWA assets & custom-domain SEO.

## Key Engineering Patterns
1. **SW Anti-Cache-Skew Pattern (v5.8.1+):**
   - `install` fetches every shell asset with `new Request(asset, { cache: 'reload' })` before `self.skipWaiting()`.
   - HTML document navigations use **network-first** (fallback to cached `./index.html`) so new HTML is never paired with stale cached CSS.
   - Feeds (`deals.json`, `deals_free.json`, `feeds/*_free.json`) use **network-first** with cache fallback.
   - Versioned static shell assets use **cache-first** with background refresh.
   - Client `controllerchange` triggers a one-shot reload guarded by `sessionStorage` (`sunflip_sw_reloaded_v63`).
2. **Inline Thumbnail Size Locks & Display Overrides (v5.8.1 & v5.9.1):**
   - `.deal-thumb` (`56px` / `64px` `sm:`) and `.gem-thumb` (`48px`) live in inline `<style>` so photos never render oversized while external CSS refreshes.
   - Paired with `.deal-thumb.flex, .gem-thumb.flex { display: flex; }` and `.deal-thumb.hidden, .gem-thumb.hidden { display: none; }` so Tailwind `.hidden`/`.flex` always override `display: block`.
3. **Single-DOM-ID Responsive Split (v5.9):**
   - Never duplicate interactive control IDs for mobile vs desktop. `#resellBizPane`, `#resellSellPane`, and `#resellFindPane` toggle visibility via `hidden lg:block` / `lg:col-span-6` driven by `syncResellModeUI()`.
   - `transientResellMode` lets programmatic navigation (`.sell-btn`, `#hustleGoalBtn`, `?mode=sell|find|business`) override without overwriting a user's pinned `sunflip_resell_mode_v1`. Unpinned users re-evaluate `getDefaultResellMode()` on `switchTab('local')`.
4. **Auto-Synced Studio Linked Deal (v5.9.1):**
   - `renderDealList()` invokes both `renderReadyToListQueue()` and `syncStudioLinkedBar()`. If a linked deal is deleted, Studio clears `#promptItem`/`#promptOffer`/`#promptAsk` and hides `#studioLinkedBar`; `Sold`/`Passed` hide `Mark Listed`; `Listed` disables it as `Listed ✓`.
5. **Zero-Extra-Request Thumbnails (v5.8):**
   - `normalize_image_url` (fixes ShopGoodwill backslashes and protocol-relative URLs) and `extract_bidwrangler_image` extract images inline during catalog/feed fetches. Never send per-image `HEAD` probes (GovDeals `HEAD` returns 403 while `GET` works).
6. **Non-Destructive Feed Merge:**
   - Deterministic SHA-256 IDs (`stable_id(prefix, url)`) allow live feed refreshes to update bids/thumbnails without overwriting user statuses, notes, SKUs, prices, or `localStorage` settings.
7. **Outside-Click & Escape Dismissal:**
   - `<details id="bizDataMenu">` closes automatically when clicking any action inside, clicking outside, or pressing `Escape`.
