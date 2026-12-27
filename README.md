# SunFlip v5.5 — Auction X-Ray & Reseller OS

Mobile-first Android, iPhone & Web reselling SaaS PWA powered by **GitHub Actions** (4-hour 5-metro auction & Catalog Gem X-Ray sweeps + per-user BOLO push alerts), **Supabase** (Auth, cross-device Cloud Sync, RLS-gated Pro feeds), **Stripe** (Pro checkout & Customer Portal), and **GitHub Pages**.

**Live App:** https://sunflip.app/

## Live Minnesota & Twin Cities Sources (12 Feeds)
- **Government & Municipal Surplus:** GovDeals MN (12.5% BP · USPS 10% · Getac 13.5%), MNBid MN (0% BP), Public Surplus MN (7% BP), GSA Auctions MN (0% BP), Municibid MN (9% BP), Purple Wave MN (10% BP, non-vehicle only).
- **ShopGoodwill MN (Local Pickup):** Goodwill-Easter Seals Minnesota (`sellerId=106`, Brooklyn Park pickup, 0% BP, $2.99 handling) via live BuyerAPI.
- **Twin Cities Local Auctions:** K-BID Minnesota (Twin Cities metro priority, 10% BP), UMN ReUse Program (Minneapolis, 10% BP), AuctionMasters MN (15% BP), Bid-2-Buy MN (15% BP).
- **Local Classifieds:** Craigslist Minneapolis & FB Marketplace one-tap launchers driven by live MN market signals + seasonal trends.

## Key Features
- **9–5 Exit Goal Scoreboard & Realized P&L (v3.6):** Editable Monthly Net Goal, MTD progress bar, Close Flip modal capturing actual sold price/channel/fees/shipping/Bin SKU, and non-destructive JSON Backup/Import + CSV export.
- **7 / 14 / 30-Day Sell-Velocity Loop & Inline Bin/SKU (v3.6–v3.7):** Automatic `UNLISTED 2d+`, `7d · SEND OFFERS`, `14d · DROP 10%`, and `30d+ · SELL SIMILAR` badges, dedicated **Reprice / List** filter, and 1-tap `Reprice ↻` timer reset + inline Bin/SKU tags.
- **Installable Offline PWA & Schedule C Mileage Log (v3.7):** `manifest.json`, `icon.svg`, and `sw.js` for home-screen install and offline thrift-basement use, plus 1-tap Twin Cities pickup mileage presets ($0.70/mi IRS rate), supplies logging, and Tax CSV export.
- **Global Price Check & Reselling Studio (v3.4–v3.5):** One-tap eBay Sold (`_sop=15`), eBay Active, PriceCharting, and Google Shopping links, Sell-Through Rate (STR) calculator, and eBay 80-char SEO / FB Cash / Buyer Offer templates.
- **Instant Phone Alerts & Offline CI Tests (v3.8):** Optional `ntfy.sh` / Discord push alerts for new high-signal MN drops or auctions closing within 6 hours, plus `tests/test_scraper.py` running in GitHub Actions.

## Optional: Enable Free Phone Push Alerts (2 Minutes)
1. Install the free **ntfy** app (iOS / Android) and subscribe to a private topic name (e.g. `tc-flip-yourname-9482`), or create a Discord channel webhook.
2. In your GitHub repo go to **Settings → Secrets and variables → Actions → New repository secret**:
   - Add `NTFY_TOPIC` = your topic name (e.g. `tc-flip-yourname-9482`)
   - And/or `DISCORD_WEBHOOK_URL` = your Discord webhook URL
3. On every twice-daily refresh (or manual **Actions → Refresh TC Flip Scout Deals → Run workflow**), you'll get a push alert whenever a brand-new high-signal MN lot drops or an auction closes in under 6 hours.

## Local Testing
```bash
python3 -m unittest discover -s tests -v
python3 scraper.py
```
