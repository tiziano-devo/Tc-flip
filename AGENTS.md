# AGENTS.md — SunFlip (`tiziano-devo/Tc-flip`)

Shared agent instructions for Antigravity, Cline, Claude Code, Cursor, and any automated coding assistant working in this repository.

## Source of Truth
Read `memory-bank/` before making changes, and keep it synced after shipping:
- `memory-bank/projectbrief.md` — scope, live URL, monetization, value loop
- `memory-bank/productContext.md` — target users, UX rules, tab structure
- `memory-bank/systemPatterns.md` — architecture, SW anti-cache-skew, inline CSS locks
- `memory-bank/techContext.md` — 5 metros (`METRO_CONFIGS`), BP/fee math, `localStorage` keys, commands
- `memory-bank/activeContext.md` — current version (`v5.9.1`, `sunflip-v63`) & recent changes
- `memory-bank/progress.md` — shipped history & backlog

## Core Guardrails
0. **Mandatory Git Sync & Never Force-Push `main`:** Before reading or editing files in a new session, run `git fetch origin && git status -sb` and fast-forward `main` (`git pull --ff-only origin main`). If local `main` ever diverged from `origin/main`, STOP and ask the user before pushing — **NEVER run `git push --force` on `main`**.
1. **Live site:** `https://sunflip.app/` (GitHub Pages via `CNAME`). Keep `index.html` single-file, `tailwind.css` minified, `sw.js` synced, and `scraper.py` polite (`robots.txt`, no extra per-image `HEAD` requests, 15s ShopGoodwill timeout).
2. **Sunflower palette only:** Dark `#1E140B` + `./seed-spiral.svg`, espresso `#26190E`, warm ivory `.glass-panel`. **Zero `emerald-*`** anywhere; avoid `blue-*`/`purple-*`/`slate-*` in UI cards/chips.
3. **Responsive & Plain-English UX:** Zero horizontal overflow at `360×800`, `390×844`, and `1440×900`. Plain-English labels, zero fake/sample deals or Studio defaults, progressive disclosure on mobile.
4. **Domain & Data Integrity:** Keep `LH_Sold=1&LH_Complete=1&_sop=15` on all eBay Sold URLs; keep all 5 metros synchronized in `METRO_CONFIGS`; never wipe user `localStorage` keys or bypass `isEffectivePro()` gating.
5. **Validation commands before merging:**
   ```bash
   npx --yes tailwindcss@3.4.17 --content ./index.html -o ./tailwind.css --minify
   node --check sw.js
   python3 -m py_compile scraper.py
   python3 -m unittest discover -s tests -v
   ```
   Also syntax-check inline `<script>` blocks, JSON-LD, duplicate IDs, tag balance inside `#panelLocal`, `emerald-*` = 0, and `#panelLocal` `blue-*`/`purple-*`/`slate-*` = 0.
6. **Release workflow:** Bump `?v=<ver>` in `index.html` + `sw.js`, `CACHE_NAME` in `sw.js`, and `sunflip_sw_reloaded_v<N>` in `index.html`. Ship via branch → PR → merge (`--delete-branch`) → verify live on `https://sunflip.app/`. Remember `.github/workflows/refresh.yml` commits updated feeds every 4 hours, so pull/rebase `main` if needed.
