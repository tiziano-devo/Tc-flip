# TC Flip Scout v2 — GitHub Pages + Actions Auto-Update Package

Mobile-first surplus flipping tracker tuned for **Saint Paul / Twin Cities, MN** (car-trunk / shippable only, `< $5,000` per-deal cap).

## What's Inside
- `index.html` — Mobile-first web app with bottom tabs (`Deals`, `Comps`, `Watchlist`, `Guide`), live CST countdowns, inline profit/ROI math, `prev_bid` / `bid_delta` badges, comp ranges, `url_verified` badges, browser-side `BarcodeDetector` + lazy `tesseract.js` OCR, Fast Buy/Pass Thrift Calculator (Bins $/lb vs. Flat Tag ReUse), unified Auctions + Thrift Haul log/export, header **Refresh** button, and swappable live-API adapter (`window.FLIP_SCOUT_CONFIG` + `FlipScoutAdapter.identifyPhoto`).
- `CHANGELOG.md` — Full milestone log through December 18, 2026.
- `deals.json` — Pre-seeded with all 23 verified lots (17 open, 6 closed) so the app works immediately on Day 1.
- `scraper.py` — Stdlib-only Python 3 scraper targeting GovDeals (MN + USPS), MNBid, Public Surplus, and K-BID with strict logistics filters and per-platform error isolation.
- `.github/workflows/refresh.yml` — Runs twice daily at **06:00 & 18:00 UTC** (midnight & noon CST), plus a manual **Run workflow** button.
- `tests/test_scraper.py` — Unit tests for filtering, URL building, bid delta merging, closed lots, error isolation, and schema validation.
- `PLAN.md` — Implementation plan and future Cloudflare Worker upgrade path.

## 5-Minute GitHub Pages Setup (Tonight on PC)
1. Create a new GitHub repository (e.g., `tc-flip-scout`). Public repos get free GitHub Pages & unlimited Actions minutes.
2. Upload/push all files from this zip (including the hidden `.github/workflows/refresh.yml` folder).
3. In GitHub: **Settings → Pages → Build and deployment**:
   - Source: **Deploy from a branch**
   - Branch: **main** / **/(root)** → **Save**
4. In GitHub: **Settings → Actions → General → Workflow permissions**:
   - Select **Read and write permissions** → **Save** (so the Action can commit updated `deals.json`).
5. Trigger the first run manually: **Actions → Refresh TC Flip Scout Deals → Run workflow**.
6. Open `https://<your-username>.github.io/tc-flip-scout/` on your phone and **Add to Home Screen**.

## Local Testing
```bash
python3 -m unittest discover -s tests -v
python3 scraper.py --deals deals.json --dry-run
python3 -m http.server 8000
# Open http://localhost:8000
```

## Plugging in a Live Cloudflare Worker Later (Zero UI Rewrite)
`index.html` already routes refreshes through `window.FLIP_SCOUT_CONFIG`:
```js
window.FLIP_SCOUT_CONFIG = {
  mode: 'static',        // change to 'api'
  dealsUrl: './deals.json',
  apiBaseUrl: null       // change to 'https://your-worker.workers.dev'
};
```
When your Worker exposes:
- `GET /deals` → returns the same JSON schema as `deals.json` (with `Access-Control-Allow-Origin: *`)
- `GET /lot/:id` → returns an updated single lot `{ id, currentBid, prev_bid, bid_delta, closed, updated_at }`

the header **Refresh** button and per-lot refresh automatically hit the live API and gracefully fall back to `./deals.json` if the Worker is unreachable.

## Existing Google Sheet Schedules
Once `refresh.yml` is live and updating `deals.json` cleanly, you can pause your two daily Google Sheet refresh schedules (`Update flip tracker daytime` and `Refresh flip tracker overnight`) if you no longer need the Sheet updated in parallel.

## Comp Search Rule
- eBay Sold comp links always sort by **Price + Shipping: lowest first** (`LH_Sold=1&LH_Complete=1&_sop=15`) so results stay anchored to exact keywords.

- Includes **r/Flipping 2026 Playbook** upgrades: 50% Anchor Lot Rule, ABP/ATP KPI strip, 3 Reselling Model tiers, `Verify Lock` / `Weekday Pickup` / `Fast Ship` / `20m+ Check` badges, 18% BP preset, and 1-tap eBay return policy copy.
