# Active Context — SunFlip (`v5.9.2`)

**Last Updated:** 2026-12-31
**Live URL:** `https://sunflip.app/`
**SW Cache:** `sunflip-v64` · **Tailwind Asset:** `./tailwind.css?v=5.9.2` · **SW Reload Key:** `sunflip_sw_reloaded_v64`

## Canonical Baseline (`v5.9.2`)
`v5.9.2` — the single-file `index.html` app + `tailwind.css?v=5.9.2` + `sw.js` (`sunflip-v64`) + `scraper.py` (with **no** separate `js/*.js` or `desktop.css` files) — is the **authoritative `main` baseline**, restored over an older Dec 28 local force-push (`64ad3cb`). All new work (including Cline sessions) MUST start from a fresh `git fetch origin && git checkout main && git pull --ff-only origin main` (never force-push `main`).

## Recent Shipped Releases (v5.6 → v5.9.2)
- **v5.9.2:** Made Price Check (`#lookupCard`) placeholder-only (`value=""`, gray example placeholder) unless opened from a listing (`Check Price` / `Load`), added `#clearItemNameBtn` (`×`) and `#closeLookupCardBtn` (`Close ×`), hid `#cleanQueryRow` when empty, guarded empty lookup link clicks and `Drop Last Word`, removed fake `'surplus electronics'` fallback in `#localPriceCheckBtn`, moved `#clearPhotoBtn` under the photo box, and cleaned up `#lookupCard` `slate-*` classes to sunflower tokens.
- **v5.9.1 ([PR #40](https://github.com/tiziano-devo/Tc-flip/pull/40)):** Fixed `.deal-thumb`/`.gem-thumb` CSS display overrides (`.hidden`/`.flex` now win, removing empty dark 48×48 box when linked deal has no photo), auto-synced & cleared deleted Studio linked deals inside `renderDealList()`, disabled `Listed ✓` button (`Sold`/`Passed` hide it), added `transientResellMode` + unpinned `getDefaultResellMode()` re-evaluation + `?mode=` deep-link, closed `Data ▾` (`#bizDataMenu`) on outside click / `Escape`, and made `#buildRouteBtn` metro-aware (`ShopGoodwill IA` + `ShopGoodwill MN`, metro filter, state suffix).
- **v5.9 ([PR #39](https://github.com/tiziano-devo/Tc-flip/pull/39)):** Reworked `#panelLocal` (Resell tab) into 3 mobile modes (`Sell`, `Find`, `Business`) with desktop side-by-side (`Business` strip on top, `Sell` left, `Find` right). Added thumbnail-backed **Ready to List** queue, 3-step empty-default Studio (`Copy listing` typo fix, `Mark Listed`, shipping tiers only in eBay mode), unified local search bar + top-8 trending row with inline quick-open links + collapsed `More ideas & custom pins`, merged `Found something?` card, collapsed 4-KPI Business strip + `Data ▾` menu, metro-aware `tripPresets` across all 5 metros, and full sunflower palette cleanup inside `#panelLocal`.
- **v5.8.1 ([PR #38](https://github.com/tiziano-devo/Tc-flip/pull/38)):** Fixed 360px gem row 1-letter-per-line wrapping with 2-row `flex-col` layout, locked thumbnail sizes inline, switched `sw.js` to `cache: 'reload'` + network-first HTML + one-shot `controllerchange` reload.
- **v5.8 ([PR #37](https://github.com/tiziano-devo/Tc-flip/pull/37)):** Extracted and displayed real item thumbnails with zero extra HTTP requests (`normalize_image_url`, `extract_bidwrangler_image`, 100% coverage across all 5 metros) and pre-filled Google Lens image URL input.
- **v5.7 ([PR #36](https://github.com/tiziano-devo/Tc-flip/pull/36)):** Removed fake/sample `DEFAULT_DEALS` entirely and shipped Mobile Discovery Mode to hide overwhelming controls on phones.
- **v5.6 ([PR #35](https://github.com/tiziano-devo/Tc-flip/pull/35)):** Added desktop widescreen layout, weighted ROI fix, and expanded high-appeal gem discovery scoring.

## Active Constraints & Known Notes
- **Note on `ebayActiveLink`:** Only the 2 explicit `eBay Active` comparison URLs (`#ebayActiveLink`) omit `LH_Sold=1`/`LH_Complete=1` intentionally for demand checks. All other 9+ eBay Sold URLs keep `LH_Sold=1&LH_Complete=1&_sop=15`.
- **Note on `clearExpiredBtn`:** Rendered dynamically inside JS (`renderDealList()`), so static HTML ID checks will flag it unless skipped.
- **Note on 4-hour feed bot:** `.github/workflows/refresh.yml` commits updated JSON feeds every 4 hours (`0 */4 * * *`). Pull/rebase `main` if a feed commit lands mid-branch.
- **Brain Sync:** Antigravity's 5 custom skills (`tc-flip-domain-rules`, `sunflower-theme-guard`, `pwa-mobile-web`, `web-scraping`, `github-actions-ci`) are synced to **v5.9.1** alongside this Cline Memory Bank.

## Next Potential Opportunities
- Expand non-MN BidWrangler / regional estate catalog scrapers for Chicago, Milwaukee, and Des Moines (`feeds/*_free.json`).
- Add direct photo/condition checklist or eBay draft export helper inside `Reselling Studio`.
- Consider separating `index.html` modules only if single-file maintenance becomes painful (keep offline PWA caching & anti-cache-skew intact).
