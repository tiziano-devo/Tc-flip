# Twin Cities Flip Scout v3.1 (Auto-Trending Edition)

Free, zero-server setup using **GitHub Actions** (runs `scraper.py` twice daily) + **GitHub Pages** (hosts `index.html` and live `deals.json`).

## What's New in v3.1
- **Auto-updating trending search queries (`scraper.py` + `index.html`):**
  - Twice a day, `scraper.py` builds a fresh `trending_queries` list by combining **core evergreens** (`hp toner`, `fluke`, `cyberpower ups`, `sonos amp`, `iridium`), **live Google Trends US tech/gear signals** (filtered against a resellable gear list so random noise stays out), **live MN surplus feed signals** (brands/models appearing in active auctions), and a **month-aware Twin Cities seasonal rotation**.
  - Craigslist Minneapolis RSS scanning automatically uses those live trending queries too.
  - In the `Local / FB` tab, chips display `LIVE`, `SEASON`, or `PIN` badges. You can pin your own custom keywords or tap **Reset** anytime.
- **FB Marketplace & Craigslist tools + FB Resale Prompter** (from v3): one-tap search links, 0% BP / 0% tax quick-add form, `_sop=15` eBay sold comps, and copy-paste buyer/seller Messenger copy.

## Updating Your Live Repo
1. Upload the new `index.html` and `scraper.py` to your `tiziano-devo/Tc-flip` repository (replace existing files).
2. Go to **Actions → Refresh Flip Scout Feed → Run workflow** to regenerate `deals.json` with `trending_queries`.
3. Hard-refresh `https://tiziano-devo.github.io/Tc-flip/` on your phone.
