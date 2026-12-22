# Twin Cities Flip Scout v3.3 (Multi-Source MN Edition)

Free, zero-server setup using **GitHub Actions** (runs `scraper.py` twice daily) + **GitHub Pages** (hosts `index.html` and live `deals.json`).

## Live Minnesota & Twin Cities Sources (11 Feeds)
- **Government & Municipal Surplus:** GovDeals MN (12.5% BP · USPS 10% · Getac 13.5%), MNBid MN (0% BP), Public Surplus MN (7% BP), GSA Auctions MN (0% BP), Municibid MN (9% BP), Purple Wave MN (10% BP, non-vehicle only).
- **Twin Cities Local Auctions:** K-BID Minnesota (Twin Cities metro priority, 10% BP), UMN ReUse Program (Minneapolis, 10% BP), AuctionMasters MN (15% BP), Bid-2-Buy MN (15% BP).
- **Local Classifieds:** Craigslist Minneapolis RSS (driven by live trending + seasonal queries, 0% BP / 0% tax) + FB Marketplace one-tap launchers.

## What's New in v3.3
- **Multi-source Twin Cities scraper (`scraper.py`):** Isolates individual auction cards, skips honeypots and bulky/vehicle/real-estate lots, parses exact CST/CDT closing dates for K-BID and BidWrangler auctions, and writes `sources_summary` to `deals.json`.
- **Automatic expiration & Recently Expired tab (`index.html`):** Past-due auctions are hidden from active views & KPIs and automatically move to **Recently Expired** with `ENDED` badges, relative timestamps, and a one-tap **Clear Expired** button.
- **Sunflower UI + 25-Min Thrift Check:** Espresso/amber/cream/sage theme, `390px` mobile polish, and 6 platform fee presets (including `Getac / Comm 13.5% BP`).

## Live App
`https://tiziano-devo.github.io/Tc-flip/`
