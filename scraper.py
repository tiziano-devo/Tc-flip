"""Twin Cities Flip Scout v3.1 - automated 12-hour feed + trend-aware query builder.

Fetches public surplus listings for Minnesota (GovDeals, MNBid, Public Surplus),
discovers trending/seasonal small-item flip queries (core evergreens + seasonal
Twin Cities rotation + live market signals + Google Trends RSS filtered for
resellable gear), scans Craigslist Minneapolis RSS feeds with those live queries,
and writes deals.json (including trending_queries) for the static web app.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; FlipScoutBot/1.0; personal tracker)"
}

BULKY_KEYWORDS = re.compile(
    r"\b(truck|pickup|forklift|trailer|tractor|mower|plow|loader|skid|"
    r"backhoe|excavator|bucket|dump|sedan|suv|van|car|boat|atv|utv|"
    r"snowmobile|pallet|pallets|flooring|i-beam|beam|container|chiller|"
    r"generator|welder|compressor|scissor lift|boom lift|crane|desk|"
    r"cabinet|chair|chairs|table|tables|mattress|sofa|land|parcel|"
    r"real estate|building|groomer|bus|ambulance|fire truck|couch|dresser|"
    r"refrigerator|fridge|washer|dryer|freezer|piano|treadmill|elliptical)\b",
    re.I,
)

SOURCES = [
    ("GovDeals", 12.5, "https://govauctions.app/platforms/govdeals/minnesota"),
    ("MNBid", 0.0, "https://govauctions.app/platforms/mnbid/minnesota"),
    ("Public Surplus", 7.0, "https://govauctions.app/platforms/publicsurplus/minnesota"),
]

# Proven, year-round, trunk-friendly high-value-density flips
CORE_QUERIES: List[str] = [
    "hp toner",
    "fluke",
    "cyberpower ups",
    "sonos amp",
    "iridium",
]

# Month-aware Twin Cities seasonal rotation (trunk-friendly only)
SEASONAL_BY_MONTH: Dict[int, List[str]] = {
    1:  ["thermal camera", "garmin watch", "makita battery", "cisco switch"],
    2:  ["thermal camera", "oscilloscope", "milwaukee m18", "ubiquiti"],
    3:  ["camera lens", "garmin gps", "laser level", "cisco switch"],
    4:  ["camera lens", "dewalt 20v", "laser level", "dji drone"],
    5:  ["dji drone", "gopro", "garmin gps", "sony lens"],
    6:  ["dji drone", "gopro", "bose speaker", "nikon lens"],
    7:  ["garmin watch", "gopro", "camera lens", "makita"],
    8:  ["canon lens", "cisco switch", "ipad pro", "flir camera"],
    9:  ["thermal camera", "cisco switch", "zebra printer", "milwaukee m18"],
    10: ["thermal camera", "apc ups", "canon toner", "sonos"],
    11: ["sony lens", "sonos", "apc ups", "zebra scanner"],
    12: ["thermal camera", "garmin watch", "dji drone", "oscilloscope"],
}

# Resellable small/pro brand & gear patterns mined from live titles & Google Trends
RESALE_SIGNAL_PATTERNS: List[Tuple[str, str]] = [
    (r"\bubiquiti|unifi\b", "ubiquiti"),
    (r"\bmikrotik\b", "mikrotik"),
    (r"\bcisco\b", "cisco switch"),
    (r"\bflir\b", "flir camera"),
    (r"\btrimble\b", "trimble gps"),
    (r"\bzebra\b", "zebra printer"),
    (r"\ballen[\s-]?bradley\b", "allen bradley"),
    (r"\bkeyence\b", "keyence"),
    (r"\boscilloscope|tektronix|rigol\b", "oscilloscope"),
    (r"\bmotorola\b", "motorola radio"),
    (r"\bmakita\b", "makita"),
    (r"\bmilwaukee\b", "milwaukee m18"),
    (r"\bdewalt\b", "dewalt 20v"),
    (r"\bcanon\s+toner\b", "canon toner"),
    (r"\bcanon\s+(?:eos|rf|ef|lens|camera)\b", "canon lens"),
    (r"\bnikon\b", "nikon lens"),
    (r"\bsony\s+(?:a7|alpha|lens|fx|g\s?master)\b", "sony lens"),
    (r"\bdji|autel\b", "dji drone"),
    (r"\bgarmin\b", "garmin gps"),
    (r"\bapc\s+(?:ups|smart[\s-]?ups)?\b", "apc ups"),
    (r"\bcyberpower\b", "cyberpower ups"),
    (r"\bstarlink\b", "starlink"),
    (r"\bplaystation|ps5|nintendo switch|xbox\b", "nintendo switch"),
    (r"\bipad|macbook\b", "ipad pro"),
    (r"\bsteam deck\b", "steam deck"),
    (r"\bsonos\b", "sonos"),
    (r"\bshure|sennheiser\b", "shure mic"),
    (r"\bpanasonic\s+toughbook|toughbook\b", "toughbook"),
]

MAX_BID_USD = 5000.0
MAX_CL_PRICE_USD = 450.0


def parse_price(text: str) -> float:
    m = re.search(r"\$([0-9,]+(?:\.[0-9]{1,2})?)", text or "")
    return float(m.group(1).replace(",", "")) if m else 0.0


def stable_id(prefix: str, url: str) -> str:
    digest = hashlib.sha256((url or "").encode("utf-8")).hexdigest()[:8].upper()
    return f"{prefix}-{digest}"


def fetch_source(platform: str, default_bp: float, url: str) -> List[Dict]:
    items: List[Dict] = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except Exception as exc:
        print(f"[warn] {platform} fetch failed: {exc}")
        return items

    soup = BeautifulSoup(resp.text, "html.parser")
    seen = set()

    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/auction/" not in href:
            continue
        title = " ".join(link.get_text(" ", strip=True).split())
        if not title or len(title) < 5 or title in seen:
            continue
        if BULKY_KEYWORDS.search(title):
            continue

        parent_text = " ".join(link.parent.get_text(" ", strip=True).split())
        bid = parse_price(parent_text)
        if bid <= 0 or bid > MAX_BID_USD:
            continue

        seen.add(title)
        full_url = href if href.startswith("http") else f"https://govauctions.app{href}"
        est_resale = round(bid * 2.0, 2)

        items.append({
            "id": stable_id(platform[:3].upper(), full_url),
            "mode": "Auction",
            "status": "Watching",
            "name": title[:95],
            "platform": platform,
            "location": "Minnesota (verify pickup)",
            "deadline": (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d 23:59"),
            "deadlineLabel": "Verify close on listing",
            "closingToday": False,
            "bid": bid,
            "maxBid": round(bid * 1.25, 2),
            "bp": default_bp,
            "taxExempt": False,
            "inbound": 0,
            "resale": est_resale,
            "sellFeePct": 13.25,
            "outbound": 20,
            "size": "Verify trunk fit",
            "note": f"Auto-fetched from {platform} — check _sop=15 eBay comps before bidding",
            "url": full_url,
        })
    return items[:12]


def fetch_google_trends_signals() -> List[str]:
    """Pull Google Trends US daily RSS and keep only resellable gear signals."""
    found: List[str] = []
    rss_url = "https://trends.google.com/trending/rss?geo=US"
    try:
        resp = requests.get(rss_url, headers=HEADERS, timeout=12)
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except Exception as exc:
        print(f"[warn] Google Trends RSS failed: {exc}")
        return found

    for node in root.iter():
        if not node.tag.endswith("item"):
            continue
        title_el = next((c for c in node if c.tag.endswith("title")), None)
        text = (title_el.text or "").strip() if title_el is not None else ""
        if not text:
            continue
        for pattern, canonical in RESALE_SIGNAL_PATTERNS:
            if re.search(pattern, text, re.I) and canonical not in found:
                found.append(canonical)
    return found


def mine_market_signals(titles: List[str]) -> List[str]:
    """Count resellable high-margin gear keywords appearing in live auction titles."""
    counts: Counter = Counter()
    for title in titles:
        for pattern, canonical in RESALE_SIGNAL_PATTERNS:
            if re.search(pattern, title, re.I):
                counts[canonical] += 1
    return [kw for kw, _ in counts.most_common(6)]


def build_trending_queries(live_titles: List[str], now_utc: datetime) -> List[Dict]:
    """Build deduplicated, tagged search query list (up to 12 items)."""
    seen = set()
    queries: List[Dict] = []

    def add_q(q: str, tag: str, reason: str) -> None:
        key = q.strip().lower()
        if not key or key in seen or len(queries) >= 12:
            return
        seen.add(key)
        queries.append({"q": q.strip(), "tag": tag, "reason": reason})

    # 1. Core proven flips
    for q in CORE_QUERIES:
        add_q(q, "core", "Evergreen high-margin flip")

    # 2. Live signals from Google Trends RSS (gear-filtered)
    for q in fetch_google_trends_signals():
        add_q(q, "live", "Google Trends US tech/gear spike")

    # 3. Live signals mined from today's MN surplus titles
    for q in mine_market_signals(live_titles):
        add_q(q, "live", "Active in today's MN surplus feed")

    # 4. Month-aware Twin Cities seasonal rotation
    seasonal = SEASONAL_BY_MONTH.get(now_utc.month, SEASONAL_BY_MONTH[12])
    month_name = now_utc.strftime("%b")
    for q in seasonal:
        add_q(q, "seasonal", f"{month_name} Twin Cities seasonal pick")

    return queries


def fetch_craigslist_rss(queries: List[str]) -> List[Dict]:
    items: List[Dict] = []
    seen_urls = set()

    for query in queries[:10]:
        rss_url = (
            f"https://minneapolis.craigslist.org/search/sss"
            f"?query={quote_plus(query)}&max_price={int(MAX_CL_PRICE_USD)}&sort=date&format=rss"
        )
        try:
            resp = requests.get(rss_url, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
        except Exception as exc:
            print(f"[warn] Craigslist RSS '{query}' failed: {exc}")
            continue

        # Support RSS 1.0 (RDF) and RSS 2.0 item elements
        added_for_query = 0
        default_cl_deadline = (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d 23:59")
        for node in root.iter():
            if not node.tag.endswith("item"):
                continue
            title_el = next((c for c in node if c.tag.endswith("title")), None)
            link_el = next((c for c in node if c.tag.endswith("link")), None)
            raw_title = html_lib.unescape((title_el.text or "").strip()) if title_el is not None else ""
            href = (link_el.text or "").strip() if link_el is not None else ""
            if not raw_title or not href or href in seen_urls:
                continue
            if BULKY_KEYWORDS.search(raw_title):
                continue

            price = parse_price(raw_title)
            if price <= 0 or price > MAX_CL_PRICE_USD:
                continue

            seen_urls.add(href)
            clean_title = re.sub(r"\s*\([^)]*\)\s*$", "", raw_title).strip()
            clean_title = re.sub(r"\s*\$[0-9,]+(?:\.[0-9]{1,2})?\s*$", "", clean_title).strip()
            loc_match = re.search(r"\(([^)]+)\)\s*\$", raw_title) or re.search(r"\(([^)]+)\)\s*$", raw_title)
            loc = loc_match.group(1).strip() if loc_match else "Twin Cities, MN"

            items.append({
                "id": stable_id("CL", href),
                "mode": "Local",
                "status": "Watching",
                "name": clean_title[:95] or raw_title[:95],
                "platform": "Craigslist",
                "location": loc,
                "deadline": default_cl_deadline,
                "deadlineLabel": "Cash / local pickup",
                "closingToday": False,
                "bid": price,
                "maxBid": price,
                "bp": 0.0,
                "taxExempt": True,
                "inbound": 0,
                "resale": round(price * 2.0, 2),
                "sellFeePct": 13.25,
                "outbound": 15,
                "size": "Car trunk friendly",
                "note": f"CL RSS match: '{query}' — verify _sop=15 eBay comps before messaging",
                "url": href,
            })

            added_for_query += 1
            if added_for_query >= 3:
                break

    return items[:20]


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    auction_deals: List[Dict] = []
    for platform, bp, url in SOURCES:
        auction_deals.extend(fetch_source(platform, bp, url))

    trending_queries = build_trending_queries([d["name"] for d in auction_deals], now_utc)
    cl_deals = fetch_craigslist_rss([t["q"] for t in trending_queries])
    all_deals = auction_deals + cl_deals

    payload = {
        "updated_at": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(all_deals),
        "trending_queries": trending_queries,
        "deals": all_deals,
    }
    out = Path(__file__).parent / "deals.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {len(all_deals)} deals & {len(trending_queries)} trending queries to {out}")


if __name__ == "__main__":
    main()
