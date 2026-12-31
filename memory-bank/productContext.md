# Product Context — SunFlip

## Target Users
- **Mobile-first flippers** (Android & iOS PWA users — the owner uses Android, so Android and iOS receive equal polish) browsing thrift aisles, estate sales, or quick breaks from a TikTok ad landing visit.
- **Desktop power flippers** (`1440px+`) scanning multiple catalogs, checking sold prices, drafting eBay listings, and reviewing monthly P&L.

## UX Principles (Learned Through v5.6–v5.9.1)
1. **Show real flips immediately:** Zero fake/sample deals and zero fake Studio defaults (e.g., `"Sonos Amp"` removed in v5.9). First impression must be live items with real photos.
2. **Hide overwhelming data on mobile:** Users coming from social ads bounce on dense filter walls and 48-chip scanners. Keep primary views clean with progressive disclosure (`Details ▾`, `More ideas & custom pins`, `More options`, `Add listing URL or notes`).
3. **Plain-English copy:** Prefer clear terms over flipper jargon (`eBay Sold`, `Demand`, `Ready to List`, `Profit Banked`, `Profit Waiting`, `Tax Set-Aside`, `Found something?`) rather than unexplained abbreviations like `"comp"` or `"STR"`.
4. **Thumb-safe at `360×800` & `390×844`:** Prevent horizontal overflow, keep action pills single-line (`whitespace-nowrap`), and use 2-row `flex-col` gem rows so titles never stack one letter per line.
5. **Warm Sunflower brand identity:** Dark `#1E140B` Fibonacci seed-spiral backdrop with espresso hero shell and warm sunlit ivory cards — distinct from generic blue/gray/emerald SaaS dashboards.

## Navigation & Tab Structure
- **`Watch` (`#tabList` / `#panelList`):** Active live auction & local lots, Catalog Gem X-Ray previews, Mobile Discovery Mode filters, pipeline status tracking (`Watching` → `Bid Placed` → `Bought` → `Listed` → `Sold` / `Passed`), `Close Sale` modal, `Share Flip Win Card`, and metro-aware Google Maps pickup route builder (`#buildRouteBtn`).
- **`Resell` (`#tabLocal` / `#panelLocal`):**
  - *Mobile:* Sticky `#resellModeBar` switching between **Sell**, **Find**, and **Business** (unpinned smart default opens **Sell** when `Bought` items exist, else **Find**).
  - *Desktop (`>=1024px`):* Full-width collapsible **Business Summary** on top + **Sell** (left) and **Find** (right) side-by-side (`lg:grid-cols-12`).
- **`Auction` (`#tabAuction` / `#panelAuction`):** Max-bid and landed-cost calculator with BP presets, active metro sales tax / ST3 toggle, inbound/outbound shipping, and ROI hurdles.
- **`Thrift` (`#tabThrift` / `#panelThrift`):** Per-pound (Goodwill Bins) vs. flat-tag calculator, Bins Cart Split into `Bought` inventory, and metro-aware Estate & Garage Sales links.
