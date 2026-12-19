name: Refresh TC Flip Scout Deals

on:
  schedule:
    # Twice daily: 06:00 & 18:00 UTC (midnight & noon CST)
    - cron: '0 6,18 * * *'
  workflow_dispatch:

permissions:
  contents: write

jobs:
  refresh-deals:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Run unit tests
        run: python3 -m unittest discover -s tests -v

      - name: Run scraper
        run: python3 scraper.py --deals deals.json

      - name: Validate deals.json
        run: python3 -m json.tool deals.json > /dev/null

      - name: Commit updated deals.json if changed
        run: |
          if git diff --quiet deals.json; then
            echo "No changes in deals.json; skipping commit."
          else
            git config user.name "github-actions[bot]"
            git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
            git add deals.json
            git commit -m "chore: refresh deals.json ($(date -u +'%Y-%m-%d %H:%M UTC'))"
            git push
          fi
