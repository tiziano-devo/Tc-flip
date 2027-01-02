# Progress Log — SunFlip

## Shipped Milestones
- [x] **v2.0–v2.3** — Mobile-first Flip Scout foundation, 13-lot tracker, eBay Sold `_sop=15` sort, Barcode/OCR Thrift Calculator, K-BID sync, 2026 playbook upgrades.
- [x] **v3.2–v3.8** — Sunflower UI, Recently Expired tab, 11–12 MN sources, ShopGoodwill MN BuyerAPI, Reselling Studio, Global Price Check & STR, 9–5 Exit Goal & Close Flip modal, 7/14/30d velocity loop, Offline PWA + Schedule C log, `ntfy`/Discord alerts, offline unit test suite.
- [x] **v3.9–v4.8** — Big Balla & Daily Hustle OS, Snipe `.ics` alarm & BOLO radar, Catalog Gem X-Ray & Gem Price Check, Smart Search Cleaner, Cart Split & Pro Preview, 5-metro toggles, Android pre-launch polish.
- [x] **v4.9–v5.5** — Dark Fibonacci seed-spiral backdrop & SunFlip 3C logo rebrand, Supabase Auth + Cloud Sync + Stripe Monthly/Annual paywall, audit hardening, iOS/Android parity, 5-metro feeds, BOLO push alerts, Flip Win Cards, custom domain `https://sunflip.app/`.
- [x] **v5.6 ([PR #35](https://github.com/tiziano-devo/Tc-flip/pull/35))** — Desktop widescreen layout, weighted ROI fix, expanded high-appeal gem discovery.
- [x] **v5.7 ([PR #36](https://github.com/tiziano-devo/Tc-flip/pull/36))** — Live-only feeds (sample deals removed) & Mobile Discovery Mode.
- [x] **v5.8 ([PR #37](https://github.com/tiziano-devo/Tc-flip/pull/37))** — Zero-extra-request real item thumbnails across all 5 metros & pre-filled Lens URL.
- [x] **v5.8.1 ([PR #38](https://github.com/tiziano-devo/Tc-flip/pull/38))** — 2-row `flex-col` gem layout for 360px Android, inline thumb size locks, SW `cache: 'reload'` + network-first HTML + one-shot reload.
- [x] **v5.9 ([PR #39](https://github.com/tiziano-devo/Tc-flip/pull/39))** — Resell & Local Scanner rework (`Sell` / `Find` / `Business` modes, Ready to List queue, empty-default 3-step Studio, unified search + top-8 trends, merged `Found something?`, collapsed Business strip + `Data ▾` menu, metro-aware `tripPresets`, sunflower palette cleanup).
- [x] **v5.9.1 ([PR #40](https://github.com/tiziano-devo/Tc-flip/pull/40))** — `.deal-thumb`/`.gem-thumb` `.hidden`/`.flex` CSS overrides, Studio linked bar auto-sync & deleted-deal auto-clear, `Listed ✓` disabled state, `transientResellMode` + smart default re-evaluation + `?mode=` deep-link, `Data ▾` outside-click/`Escape` close, metro-aware `#buildRouteBtn`.
- [x] **Brain Sync (v5.9.1)** — Updated 5 Antigravity skills, added `.clinerules`, `AGENTS.md`, `memory-bank/`, and refreshed `README.md` + `CHANGELOG.md` ([PR #41](https://github.com/tiziano-devo/Tc-flip/pull/41), [PR #42](https://github.com/tiziano-devo/Tc-flip/pull/42)).
- [x] **v5.9.2** — Made Price Check (`#lookupCard`) placeholder-only unless opened from a listing, added `×` Clear and `Close ×` buttons, hid `#cleanQueryRow` when empty, guarded empty lookup clicks & `Drop Last Word`, removed fake `'surplus electronics'` fallback, and applied sunflower palette inside `#lookupCard`.
- [x] **v6.0** — Complete Usability Overhaul: actionable toast (`Undo` on Watch delete, `List Now →` on Bought), floating `↑ Top`, on-demand Price Check on all 4 tabs with folded extras, Watch mobile search + `/` shortcut + empty-state reset + sunflower palette, Auction empty-safe `READY` state + built-in `eBay Sold ↗` + 6 real-world presets + `Won / Bought ✓` + `activeMetro` fix, Thrift 3-mode mobile switcher + Bins Per-lb pricing + Cart Split → Ready to List + verified real Goodwill Outlet addresses for all 5 metros + collapsible aisle checklist.

- [x] **v6.0.1** — Bins half-up rounding fix & 360px Auction preset polish.
- [x] **v6.1.0 (local branch `feat/v610-revenue-leaks-and-hibid`, pending PR)** — Fixed all 4 revenue leaks (Guest Stripe Checkout + `pending_pro_entitlements`, HiBid regional expansion yielding `26` Chicago / `31` Des Moines / `70` Milwaukee locked Pro gems, Flipwise 25-active-item + Cloud Sync + Schedule C CSV paywall alignment, Buyer-Intent EPN `LH_BIN` parts & `LH_Auction` ending-soon links) + Windows `format_close_label()` fix (`22/22` unit tests).

## Verification Status (as of v6.1.0)
- **Offline Scraper Unit Tests:** `22/22` passing (`tests/test_scraper.py`).
- **Frontend Validation:** Static HTML/ID/palette/balance/JSON-LD/Tailwind-token checks OK (`0` dup IDs, `0` `emerald-*`, `0` `#panelLocal` bad palette, `0` missing compiled Tailwind tokens).
- **Live Browser QA (`https://sunflip.app/`):** Verified `v6.0` on `360×800`, `390×844`, and `1440×900`.

## Known Backlog / Future Ideas
- Expand regional estate / BidWrangler scrapers for Chicago, Milwaukee, and Des Moines.
- Add optional `eBay` photo/condition checklist or draft helper inside Studio.
- Add automated frontend smoke test check in CI (optional).
