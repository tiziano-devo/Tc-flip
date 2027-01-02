"""SunFlip v5.8 - polite 4-hour multi-source MN feed, catalog gem scanner, thumbnails, health monitor & alerts.

Fetches public surplus & local auction listings for Minnesota & the Twin Cities:
- GovDeals MN, MNBid MN, Public Surplus MN, GSA Auctions MN, Municibid MN, Purple Wave MN
- ShopGoodwill MN (Goodwill-Easter Seals MN, Brooklyn Park local pickup)
- K-BID Minnesota & UMN ReUse Program (capped to 1 polite daily sweep, <=6/day + gem preservation)
- Bid-2-Buy, AuctionMasters, Do-Bid MN, MNauction, Hansen Auctions MN, Graves & Southern MN Auctions (BidWrangler JSON + Gem X-Ray)
- Craigslist Minneapolis RSS (driven by live trending + seasonal queries)
Honors robots.txt, throttles per-host requests, monitors dead/zero-result sources, pushes full Pro feed
to RLS-gated Supabase public.feeds, writes public Free feed snapshots, and sends optional ntfy/Discord alerts.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import html as html_lib
import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import parse_qs, quote_plus, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

USER_AGENT = "SunFlip/5.8 (+https://sunflip.app/)"
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_ROBOTS_CACHE: Dict[str, Optional[RobotFileParser]] = {}
_LAST_HOST_HIT: Dict[str, float] = {}


def parse_robots_text(robots_txt: str) -> RobotFileParser:
    rp = RobotFileParser()
    rp.parse(robots_txt.splitlines())
    return rp


def is_allowed_by_robots(url: str, user_agent: str = USER_AGENT) -> bool:
    """Check origin robots.txt (cached per host); strictly honors Disallow rules."""
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if not parsed.scheme or not parsed.netloc:
        return True
    if origin not in _ROBOTS_CACHE:
        try:
            r = requests.get(f"{origin}/robots.txt", headers={"User-Agent": user_agent}, timeout=6)
            if r.status_code == 200 and r.text:
                _ROBOTS_CACHE[origin] = parse_robots_text(r.text)
            else:
                _ROBOTS_CACHE[origin] = None
        except Exception:
            _ROBOTS_CACHE[origin] = None
    rp = _ROBOTS_CACHE[origin]
    if rp is None:
        return True
    return rp.can_fetch(user_agent, url) and rp.can_fetch("*", url)


def polite_get(url: str, timeout: int = 15, min_delay: float = 0.8) -> Optional[requests.Response]:
    """Polite GET wrapper: obeys robots.txt, throttles per-host, and backs off on 429."""
    if not is_allowed_by_robots(url):
        print(f"[robots] Skipping disallowed URL: {url}")
        return None
    host = urlparse(url).netloc
    now = time.monotonic()
    prev = _LAST_HOST_HIT.get(host, 0.0)
    wait = min_delay - (now - prev)
    if wait > 0:
        time.sleep(wait)
    _LAST_HOST_HIT[host] = time.monotonic()
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    if resp.status_code == 429:
        print(f"[polite] 429 Too Many Requests from {host}; backing off cleanly.")
        return None
    resp.raise_for_status()
    return resp

BULKY_KEYWORDS = re.compile(
    r"\b(truck|pickup|forklift|trailer|tractor|mower|plow|loader|skid|"
    r"backhoe|excavator|bucket|dump|sedan|suv|van|car|boat|atv|utv|"
    r"snowmobile|snowmobiles|snowblower|snow\s+blower|pallet|pallets|flooring|i-beam|beam|container|"
    r"chiller|generator|welder|compressor|scissor lift|boom lift|genie lift|"
    r"crane|desk|cabinet|chair|chairs|table|tables|mattress|sofa|land|parcel|"
    r"real estate|tax[\s-]?forfeit(?:ure)?|building|groomer|bus|ambulance|"
    r"fire truck|couch|dresser|furniture|refrigerator|fridge|washer|dryer|freezer|"
    r"piano|organ|treadmill|elliptical|floor stripper|burnisher|scrubber|"
    r"lumber|cleanroom|impound|office furniture|restaurant|restaurants|"
    r"brewery|taproom|paving|ag equipment|construction|lockers|tent|"
    r"door|doors|entry door|door slab|window|windows|tire changing|"
    r"industrial mixer|toilet paper|electric cart|material handling|"
    r"sierra|silverado|taurus|camry|rogue|durango|impala|charger|explorer|"
    r"escape|tahoe|suburban|expedition|equinox|traverse|f-?150|f-?250|f-?350|"
    r"dodge\s+ram|ram\s*(?:1500|2500|3500)|auto\s+auction|vehicle|vehicles|"
    r"2500hd|1500hd|4x4|4wd|awd|outboard|super duty|"
    r"combine|john\s+deere|tail\s*gate|bumper|valance|fender|tires?|wheelchair|"
    r"dust\s+collector|feed\s+bin|parallel\s+bars|wavemaster|punching\s+bag|"
    r"band\s+saw|table\s+saw|radial\s+arm\s+saw|patio\s+set|planters?|"
    r"dining\s+set|foam\s+dinner|tableware|disassembled\s+shelves|"
    r"sodium\s+lights|paper\s+cutter|weatherguard|toolbox|baleage|firewood|"
    r"day\s+cab|sleeper\s+truck|infusion\s+pumps?|leather\s+chaps|chaps|"
    r"officejet|deskjet|pixma|miscellaneous\s+industrial|miscellaneous\s+electronic)\b|\b\d{1,3},\d{3}\s*mi\b",
    re.I,
)

# Multi-lot umbrella catalogs (>=15 lots) often mix heavy shop gear with shippable Fluke/Milwaukee gems;
# only skip pure vehicle/impound/real-estate/lumber/furniture-only catalogs at the headline level.
CATALOG_SKIP_KEYWORDS = re.compile(
    r"\b(impound|real estate|tax[\s-]?forfeit(?:ure)?|auto\s+auction|vehicle\s+online\s+auction|"
    r"trailers?\s*&\s*autos?|lumber|cleanroom|nursery\s+overstock|office\s+furniture|"
    r"home\s+furniture|commercial\s+restaurant|building\s+materials|auto,\s*farm|"
    r"farm\s+retirement|hay\s+consignment|day\s+cab|container|bedroom\s+home|"
    r"land\s+auction|farmland|demo\s+auction|paving\s+contractor|recreational\s+vehicles|"
    r"straight\s+truck|pole\s+barn|\bacres\b)\b",
    re.I,
)

EXCLUDED_CATEGORIES = {"vehicles", "real estate", "furniture"}

TWIN_CITIES_RE = re.compile(
    r"\b(minneapolis|saint paul|st\.?\s*paul|burnsville|eagan|bloomington|"
    r"maple grove|plymouth|blaine|roseville|edina|minnetonka|eden prairie|"
    r"shakopee|savage|apple valley|lakeville|woodbury|white bear lake|"
    r"little canada|coon rapids|fridley|brooklyn park|brooklyn center|"
    r"richfield|st\.?\s*louis park|golden valley|hopkins|chanhassen|chaska|"
    r"farmington|stillwater|inver grove|arden hills|shoreview|new brighton|"
    r"maplewood|oakdale|cottage grove|prior lake|hastings|anoka|ramsey|"
    r"rogers|osseo|mendota|lexington|circle pines|forest lake|shorewood|"
    r"wayzata|excelsior|columbia heights|crystal|new hope|robbinsdale|"
    r"spring lake park|mounds view|vadnais heights|west st\.?\s*paul|"
    r"south st\.?\s*paul|north st\.?\s*paul|ham lake|andover|champlain|"
    r"champlin|elk river|otsego|albertville|dayton|corcoran|medina|"
    r"orono|mound|waconia|victoria|carver|jordan|belle plaine|nowthen|"
    r"550\d{2}|551\d{2}|553\d{2}|554\d{2})\b",
    re.I,
)

SOURCES = [
    ("GovDeals", 12.5, "https://govauctions.app/platforms/govdeals/minnesota"),
    ("MNBid", 0.0, "https://govauctions.app/platforms/mnbid/minnesota"),
    ("Public Surplus", 7.0, "https://govauctions.app/platforms/publicsurplus/minnesota"),
    ("GSA Auctions", 0.0, "https://govauctions.app/platforms/gsa-auctions/minnesota"),
    ("Municibid", 9.0, "https://govauctions.app/platforms/municibid/minnesota"),
    ("Purple Wave", 10.0, "https://govauctions.app/platforms/purple-wave/minnesota"),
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
    (r"\bflir|thermal\s+(?:camera|imaging|drone)|scott\s+safety\b", "thermal camera"),
    (r"\btrimble\b", "trimble gps"),
    (r"\bzebra\s+(?:printer|scanner|label|thermal|gk\d|gx\d|zd\d|zp\d|zt\d)\b", "zebra printer"),
    (r"\ballen[\s-]?bradley\b", "allen bradley"),
    (r"\bkeyence\b", "keyence"),
    (r"\boscilloscope|tektronix|rigol\b", "oscilloscope"),
    (r"\bmotorola\b", "motorola radio"),
    (r"\bmakita\b", "makita"),
    (r"\bmilwaukee\b(?!\s+(?:brewers|bucks|admirals|wi\b|wisconsin|ave|st\b|rd\b|county))", "milwaukee m18"),
    (r"\bdewalt\b", "dewalt 20v"),
    (r"\bsnap[\s-]?on|klein\s+tools\b", "snap-on tools"),
    (r"\bcanon\s+toner\b", "canon toner"),
    (r"\bcanon\s+(?:eos|rf|ef|lens|camera|35mm|slr)\b", "canon camera"),
    (r"\bnikon\b", "nikon camera"),
    (r"\bsony\b", "sony audio/cam"),
    (r"\bbose\b", "bose speaker"),
    (r"\bdji|autel\b", "dji drone"),
    (r"\bgarmin\b", "garmin watch"),
    (r"\bapc\s+(?:ups|smart[\s-]?ups|back[\s-]?ups)?\b", "apc ups"),
    (r"\bcyberpower\b", "cyberpower ups"),
    (r"\bstarlink\b", "starlink"),
    (r"\bplaystation|ps5|nintendo|xbox\b", "nintendo switch"),
    (r"\bipad|macbook\b", "ipad pro"),
    (r"\bsteam deck\b", "steam deck"),
    (r"\bsonos\b", "sonos"),
    (r"\bshure|sennheiser\b", "shure mic"),
    (r"\bpanasonic\s+toughbook|toughbook|getac\b", "rugged tablet"),
    (r"\belitebook|thinkpad\b", "business laptop"),
    (r"\bseiko|citizen\s+eco|bulova\b", "seiko watch"),
    (r"\bpyrex|le\s+creuset|kitchenaid|vitamix|dyson\b", "kitchen/home pro"),
    (r"\blego|pokemon\b", "lego / pokemon"),
]

MAX_BID_USD = 5000.0
MAX_CL_PRICE_USD = 450.0


def parse_price(text: str) -> float:
    m = re.search(r"\$([0-9,]+(?:\.[0-9]{1,2})?)", text or "")
    return float(m.group(1).replace(",", "")) if m else 0.0


def stable_id(prefix: str, url: str) -> str:
    digest = hashlib.sha256((url or "").encode("utf-8")).hexdigest()[:8].upper()
    return f"{prefix}-{digest}"


_BAD_IMG_RE = re.compile(r"(\.svg$|no[-_]?image|placeholder|spacer\.gif)", re.I)


def normalize_image_url(raw_url: Optional[str], base_origin: str = "") -> str:
    """Normalize and validate an auction thumbnail URL without making HTTP requests."""
    if not raw_url:
        return ""
    u = html_lib.unescape(str(raw_url)).strip()
    if not u or u.lower().startswith("data:"):
        return ""
    u = u.replace("\\", "/")
    parsed = urlparse(u)
    if parsed.path.endswith("/api/image") and parsed.query:
        qs = parse_qs(parsed.query)
        inner = (qs.get("url") or [""])[0]
        if inner:
            u = html_lib.unescape(inner).strip().replace("\\", "/")
            if not u or u.lower().startswith("data:"):
                return ""
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("/") and base_origin:
        u = base_origin.rstrip("/") + u
    parsed = urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    if _BAD_IMG_RE.search(parsed.path or ""):
        return ""
    return u


def _pick_image_entry(entries: object) -> str:
    if not isinstance(entries, list):
        return ""
    for entry in entries[:2]:
        if isinstance(entry, dict):
            for key in ("xs", "sm", "lg", "url"):
                url = normalize_image_url(entry.get(key))
                if url:
                    return url
        elif isinstance(entry, str):
            url = normalize_image_url(entry)
            if url:
                return url
    return ""


def extract_bidwrangler_image(obj: Dict) -> str:
    """Extract a pre-sized thumbnail URL from a BidWrangler auction or item dict."""
    if not isinstance(obj, dict):
        return ""
    img = _pick_image_entry(obj.get("images"))
    if img:
        return img
    for key in ("thumbnail", "photo_url"):
        img = normalize_image_url(obj.get(key))
        if img:
            return img
    return _pick_image_entry(obj.get("featured_images"))


def resolve_bp(platform: str, title: str, default_bp: float) -> float:
    if platform == "GovDeals":
        if re.search(r"\bgetac\b", title, re.I):
            return 13.5
        if re.search(r"\busps\b", title, re.I):
            return 10.0
    return default_bp


_HIGH_TICKET_FLOOR_RE = re.compile(
    r"\b(dji|autel|flir|thermal\s+(?:camera|imaging|drone)|oscilloscope|tektronix|rigol|"
    r"starlink|trimble|macbook|iphone\s*1[2-7]|ipad\s*pro|toughbook|getac|elitebook|"
    r"thinkpad|sony\s+alpha|a7\w*|leica|mcintosh|marantz|festool|sawstop|rolex|"
    r"omega\s+watch|tag\s+heuer|mitutoyo)\b",
    re.I,
)
_STRONG_TICKET_FLOOR_RE = re.compile(
    r"\b(fluke|sonos|bose\s+wave|bose\s+(?:quietcomfort|901|301|soundlink|lifestyle)|"
    r"nikon\s+(?:d\d|z\d|nikkor)|canon\s+(?:eos|rf|ef|l\s+lens)|"
    r"garmin\s+(?:fenix|epix|forerunner|edge|gpsmap|inreach)|milwaukee\s+m18|makita|"
    r"dewalt\s+20v|snap[\s-]?on|hilti|shure\s+(?:sm7|beta|qlx|ulx)|sennheiser|denon|"
    r"pioneer(?!\s+(?:\d+\"?\s*)?(?:globe|woman|seed|hybrid|school|book))|yamaha|klipsch|technics|turntable|breville|vitamix|kitchenaid|dyson|"
    r"zebra|cisco|ubiquiti|unifi|synology|steam\s+deck|ps5|playstation\s*5|"
    r"nintendo\s+switch|gamecube|le\s+creuset|patagonia|arc'?teryx|benchmade|"
    r"spyderco|leupold|vortex)\b",
    re.I,
)


def estimate_resale_usd(title: str, bid: float, is_sgw: bool = False) -> float:
    """Return a conservative category-aware resale estimate so low early bids show realistic ROI."""
    mult = 2.2 if is_sgw else 2.0
    base = max(0.0, float(bid or 0.0)) * mult
    t = str(title or "")
    if _HIGH_TICKET_FLOOR_RE.search(t):
        floor = 180.0
    elif _STRONG_TICKET_FLOOR_RE.search(t):
        floor = 125.0
    elif match_gem_tag(t):
        floor = 68.0
    else:
        floor = 45.0
    return round(max(base, floor), 2)


def parse_auction_card(
    link, state_code: str = "MN", state_name: str = "Minnesota"
) -> Tuple[str, float, str, str, str]:
    """Extract (title, bid, category, location, bids_label) from one auction <a> card."""
    parts = [
        " ".join(html_lib.unescape(s).split())
        for s in link.stripped_strings
    ]
    parts = [p for p in parts if p and p != "·"]
    joined = " ".join(parts)

    price_idx = next((i for i, p in enumerate(parts) if "$" in p and parse_price(p) > 0), -1)
    if price_idx >= 0:
        title = " ".join(parts[:price_idx]).strip() or parts[0]
        bid = parse_price(parts[price_idx])
        meta = parts[price_idx + 1 :]
    else:
        title = joined
        bid = parse_price(joined)
        # Only inspect parent if it isolates this single auction card
        if bid <= 0 and link.parent is not None:
            sibling_links = [
                a for a in link.parent.find_all("a", href=True)
                if "/auction/" in a["href"] and "_honeypot" not in a["href"]
            ]
            if len(sibling_links) == 1:
                parent_text = " ".join(html_lib.unescape(link.parent.get_text(" ", strip=True)).split())
                bid = parse_price(parent_text)
        meta = []

    st_re = rf"\b{re.escape(state_code)}\b"
    category = next(
        (p for p in meta if p.strip().lower() in EXCLUDED_CATEGORIES),
        meta[0] if meta and not re.search(rf"{st_re}|\bbids?\b|starting|not open", meta[0], re.I) else "",
    )
    location = next(
        (p for p in meta if re.search(rf",\s*{re.escape(state_code)}\b|^{re.escape(state_code)}$", p)),
        f"{state_name} (verify pickup)",
    )
    bids_match = re.search(r"\b(\d+\s+bids?)\b", joined, re.I)
    bids_label = bids_match.group(1) if bids_match else ""
    return title, bid, category, location, bids_label


def fetch_source(
    platform: str,
    default_bp: float,
    url: str,
    state_code: str = "MN",
    state_name: str = "Minnesota",
    limit: int = 12,
) -> List[Dict]:
    items: List[Dict] = []
    try:
        resp = polite_get(url, timeout=20)
        if resp is None:
            return items
    except Exception as exc:
        print(f"[warn] {platform} ({state_code}) fetch failed: {exc}")
        return items

    soup = BeautifulSoup(resp.text, "html.parser")
    seen = set()

    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "/auction/" not in href or "_honeypot" in href:
            continue

        title, bid, category, location, bids_label = parse_auction_card(
            link, state_code=state_code, state_name=state_name
        )
        if not title or len(title) < 5 or title in seen:
            continue
        if category.strip().lower() in EXCLUDED_CATEGORIES:
            continue
        if BULKY_KEYWORDS.search(f"{title} {category}"):
            continue
        if bid <= 0 or bid >= MAX_BID_USD:
            continue
        if bid < 8.0 and not match_gem_tag(title):
            continue

        seen.add(title)
        full_url = href if href.startswith("http") else f"https://govauctions.app{href}"
        img_el = link.find("img")
        if not img_el and link.parent:
            parent_hrefs = {
                a["href"] for a in link.parent.find_all("a", href=True)
                if "/auction/" in a["href"] and "_honeypot" not in a["href"]
            }
            if len(parent_hrefs) == 1:
                img_el = link.parent.find("img")
        raw_img = (img_el.get("src") or img_el.get("data-src") or "") if img_el else ""
        img_url = normalize_image_url(raw_img, base_origin="https://govauctions.app")
        est_resale = estimate_resale_usd(title, bid, is_sgw=False)
        bid_note = f" ({bids_label})" if bids_label else ""

        deal_obj = {
            "id": stable_id(platform[:3].upper(), full_url),
            "mode": "Auction",
            "status": "Watching",
            "name": title[:95],
            "platform": platform,
            "location": location,
            "deadline": (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d 23:59"),
            "deadlineLabel": "Verify close on listing",
            "closingToday": False,
            "bid": bid,
            "maxBid": round(max(bid * 1.25, est_resale * 0.42), 2),
            "bp": resolve_bp(platform, title, default_bp),
            "taxExempt": False,
            "inbound": 0,
            "resale": est_resale,
            "sellFeePct": 13.25,
            "outbound": 20,
            "size": "Verify trunk fit",
            "note": f"Auto-fetched from {platform}{bid_note} — check _sop=15 eBay comps before bidding",
            "url": full_url,
        }
        if img_url:
            deal_obj["image"] = img_url
        items.append(deal_obj)
        if len(items) >= limit:
            break
    return items[:limit]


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


def mine_market_signals(titles: List[str]) -> List[Tuple[str, int]]:
    """Count resellable high-margin gear keywords appearing in live MN auction & Goodwill titles."""
    counts: Counter = Counter()
    for title in titles:
        for pattern, canonical in RESALE_SIGNAL_PATTERNS:
            if re.search(pattern, title, re.I):
                counts[canonical] += 1
    return counts.most_common(8)


def build_trending_queries(live_titles: List[str], now_utc: datetime) -> List[Dict]:
    """Build deduplicated, tagged search query list (up to 16 items, live signals first)."""
    seen = set()
    queries: List[Dict] = []

    def add_q(q: str, tag: str, reason: str) -> None:
        key = q.strip().lower()
        if not key or key in seen or len(queries) >= 16:
            return
        seen.add(key)
        queries.append({"q": q.strip(), "tag": tag, "reason": reason})

    # 1. Live signals mined from today's MN surplus & ShopGoodwill titles
    for q, cnt in mine_market_signals(live_titles):
        add_q(q, "live", f"{cnt} active MN lot{'s' if cnt != 1 else ''} in today's feed")

    # 2. Live signals from Google Trends RSS (gear-filtered)
    for q in fetch_google_trends_signals():
        add_q(q, "live", "Google Trends US tech/gear spike")

    # 3. Core proven flips
    for q in CORE_QUERIES:
        add_q(q, "core", "Evergreen high-margin flip")

    # 4. Month-aware Twin Cities seasonal rotation
    seasonal = SEASONAL_BY_MONTH.get(now_utc.month, SEASONAL_BY_MONTH[12])
    month_name = now_utc.strftime("%b")
    for q in seasonal:
        add_q(q, "seasonal", f"{month_name} Twin Cities seasonal pick")

    return queries


def fetch_craigslist_rss(
    queries: List[str],
    subdomain: str = "minneapolis",
    default_location: str = "Twin Cities, MN",
    max_queries: int = 10,
) -> List[Dict]:
    items: List[Dict] = []
    seen_urls = set()

    for query in queries[:max_queries]:
        rss_url = (
            f"https://{subdomain}.craigslist.org/search/sss"
            f"?query={quote_plus(query)}&max_price={int(MAX_CL_PRICE_USD)}&sort=date&format=rss"
        )
        try:
            resp = requests.get(rss_url, headers=HEADERS, timeout=15)
            if resp.status_code == 403:
                print(f"[info] Craigslist RSS ({subdomain}) returned 403 from this IP; skipping remaining CL RSS queries.")
                break
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
        except Exception as exc:
            print(f"[warn] Craigslist RSS ({subdomain}) '{query}' failed: {exc}")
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
            loc = loc_match.group(1).strip() if loc_match else default_location
            enc_el = next((c for c in node if c.tag.endswith("enclosure")), None)
            raw_img = (enc_el.attrib.get("resource") or enc_el.attrib.get("url") or "") if enc_el is not None else ""
            img_url = normalize_image_url(raw_img)

            deal_obj = {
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
            }
            if img_url:
                deal_obj["image"] = img_url
            items.append(deal_obj)

            added_for_query += 1
            if added_for_query >= 3:
                break

    return items[:20]


def format_close_label(dt: datetime, tz_str: str = "CST") -> str:
    """Format close timestamp as 'Mon D · H:MM AM/PM TZ' cross-platform (avoids Unix-only %-d/%-I)."""
    hour_12 = dt.hour % 12 or 12
    ampm = "AM" if dt.hour < 12 else "PM"
    return f"{dt.strftime('%b')} {dt.day} · {hour_12}:{dt.minute:02d} {ampm} {tz_str}"


def parse_kbid_close(text: str) -> Tuple[Optional[str], str]:
    """Parse K-BID close timestamp 'MM/DD/YYYY HH:MM am/pm' into ('YYYY-MM-DD HH:MM', label)."""
    m = re.search(r"(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}:\d{2}\s*[ap]m)", text, re.I)
    if not m:
        return None, "Verify close on K-BID"
    try:
        dt = datetime.strptime(f"{m.group(1)} {m.group(2).upper()}", "%m/%d/%Y %I:%M %p")
        label = format_close_label(dt, "CST")
        return dt.strftime("%Y-%m-%d %H:%M"), label
    except ValueError:
        return None, "Verify close on K-BID"


def parse_bidwrangler_close(text: str, now_utc: datetime) -> Tuple[Optional[str], str]:
    """Parse BidWrangler end timestamp 'Mon DD @ H:MMam/pm CST/CDT (End)' with year rollover."""
    m = re.search(
        r"([A-Z][a-z]{2})\s+(\d{1,2})\s*@\s*(\d{1,2}:\d{2}\s*[ap]m)\s*(CST|CDT)?\s*\(End\)",
        text,
        re.I,
    )
    if not m:
        return None, "Verify close on listing"
    mon_str, day_str, time_str, tz_str = m.group(1), m.group(2), m.group(3), (m.group(4) or "CST").upper()
    time_clean = re.sub(r"\s+", "", time_str.upper())
    year = now_utc.year
    try:
        dt = datetime.strptime(f"{year} {mon_str} {day_str} {time_clean}", "%Y %b %d %I:%M%p")
    except ValueError:
        return None, "Verify close on listing"
    # Handle Dec -> Jan rollover when current month is late in year and close month is early
    if (now_utc.replace(tzinfo=None) - dt).days > 45:
        dt = dt.replace(year=year + 1)
    label = format_close_label(dt, tz_str)
    return dt.strftime("%Y-%m-%d %H:%M"), label


def fetch_kbid_auctions(
    url: str,
    platform: str,
    default_bp: float,
    now_utc: datetime,
    limit: int = 8,
    twin_cities_only: bool = True,
) -> List[Dict]:
    """Fetch active local Minnesota auctions from K-BID (Twin Cities metro or specific auctioneer)."""
    items: List[Dict] = []
    try:
        resp = polite_get(url, timeout=20)
        if resp is None:
            return items
    except Exception as exc:
        print(f"[warn] {platform} fetch failed: {exc}")
        return items

    soup = BeautifulSoup(resp.text, "html.parser")
    seen_ids = set()
    now_cst_naive = (now_utc - timedelta(hours=6)).replace(tzinfo=None)

    for link in soup.find_all("a", href=re.compile(r"^/auction/(\d+)$")):
        aid = link["href"].rsplit("/", 1)[-1]
        if aid in seen_ids:
            continue
        seen_ids.add(aid)

        # Isolate single-auction container
        card = link
        for _ in range(6):
            if not card.parent:
                break
            p = card.parent
            ids_in_p = {
                a["href"].rsplit("/", 1)[-1]
                for a in p.find_all("a", href=re.compile(r"^/auction/\d+$"))
            }
            if len(ids_in_p) == 1:
                card = p
            else:
                break

        parts = [" ".join(html_lib.unescape(s).split()) for s in card.stripped_strings]
        parts = [p for p in parts if p]
        joined = " | ".join(parts)

        # Extract title (usually the segment right after 'View Auction')
        title = ""
        if "View Auction" in parts:
            va_idx = parts.index("View Auction")
            if va_idx + 1 < len(parts):
                title = parts[va_idx + 1]
        if not title:
            title = next((p for p in parts if len(p) >= 14 and not re.search(r"Begins Closing|\d{2}/\d{2}/\d{4}", p)), "")
        if not title or len(title) < 6:
            continue

        # Extract MN street/city location
        loc = next((p for p in parts if re.search(r",\s*MN\b", p)), "Minnesota (K-BID)")
        if twin_cities_only and not TWIN_CITIES_RE.search(f"{loc} {title}"):
            continue

        if BULKY_KEYWORDS.search(title):
            continue

        deadline_str, deadline_label = parse_kbid_close(joined)
        if deadline_str:
            try:
                close_dt = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M")
                if close_dt < now_cst_naive:
                    continue
            except ValueError:
                pass
        else:
            deadline_str = (now_utc + timedelta(days=7)).strftime("%Y-%m-%d 23:59")

        auctioneer = parts[0] if parts and parts[0] != title else platform
        full_url = f"https://www.k-bid.com/auction/{aid}"

        items.append({
            "id": f"KBID-{aid}",
            "mode": "Auction",
            "status": "Watching",
            "isCatalog": True,
            "name": title[:95],
            "platform": platform,
            "location": loc[:70],
            "deadline": deadline_str,
            "deadlineLabel": deadline_label,
            "closingToday": deadline_str[:10] == now_cst_naive.strftime("%Y-%m-%d"),
            "bid": 0.0,
            "maxBid": 0.0,
            "bp": default_bp,
            "taxExempt": False,
            "inbound": 0,
            "resale": 0.0,
            "sellFeePct": 13.25,
            "outbound": 20,
            "size": "Verify trunk fit",
            "note": f"{auctioneer} — multi-lot local catalog; open listing to scout individual lots",
            "url": full_url,
        })
        if len(items) >= limit:
            break

    return items


EXTRA_GEM_PATTERNS: List[Tuple[str, str]] = [
    (r"\btransducer|spectrometer|centrifuge|microscope|pipette|calibrator|autoclave|analyzer\b", "lab / scientific"),
    (r"\btorque\s+wrench|laser\s+level|impact\s+(?:wrench|driver)|rotary\s+hammer|obd2|diagnostic\s+scanner|hilti|knipex|wera\b", "pro tool"),
    (r"\b(?:bosch|ridgid|ryobi|stihl)\b|\bcraftsman\b(?!\s+(?:style|door|trim|window|home|house))|\becho\s+(?:chainsaw|trimmer|blower)\b", "power tool"),
    (r"\bpioneer(?!\s+(?:\d+\"?\s*)?(?:globe|woman|seed|hybrid|school|book))|marantz|denon|yamaha|klipsch|jbl|fender|gibson|roland|korg|technics|turntable|(?:stereo|av|audio|home\s+theater)\s+receiver|amplifier\b", "audio / hi-fi"),
    (r"\bleica|zeiss|pentax|olympus|fujifilm|gopro|insta360|binoculars|spotting\s+scope|rangefinder\b", "camera / optics"),
    (r"\biphone|airpods|apple\s+watch|imac|synology|qnap|nvidia|rtx\s*\d{4}|wacom|epson\s+ecotank\b", "tech / apple"),
    (r"\bbreville|ninja\s+(?:creami|foodi|espresso|blender)|yeti|roomba|shark\s+(?:robot|vacuum)|espresso\b", "home / kitchen pro"),
    (r"\bpelican\s+case|arc'?teryx|patagonia|north\s+face|benchmade|spyderco|leatherman|sterling\s+silver|14k\s+gold|18k\s+gold\b", "edc / collectible"),
    # Vintage Audio & Radios
    (r"\b(zenith|philco|tube\s+radio|vacuum\s+tube|vintage\s+radio|transistor\s+radio|shortwave|ham\s+radio|hallicrafters|heathkit|mcintosh|sansui|nakamichi|akai|teac|revox|bang\s*&\s*olufsen|polk\s+audio|vinyl\s+(?:lp|record)s?|phonograph|walkman|discman|boombox)\b", "vintage audio"),
    # Retro Gaming & Sports/Trading Cards
    (r"\b(gamecube|snes|super\s+nintendo|n64|nintendo\s+64|game\s*boy|sega\s+(?:genesis|saturn|dreamcast)|atari|turbografx|sports?\s+cards?|trading\s+cards?|psa\s*\d|bgs\s*\d|sgc\s*\d|topps|panini|prizm|bowman|upper\s+deck|magic\s+the\s+gathering|yu[\s-]?gi[\s-]?oh|hot\s+wheels|star\s+wars|barbie|american\s+girl|lionel\s+train|funko|diecast)\b", "gaming / cards"),
    # Silver, Coins, Watches & Fine Glass/Cast Iron
    (r"\b(sterling|925\s+silver|silver\s+eagle|morgan\s+dollar|peace\s+dollar|bullion|rolex|omega\s+watch|hamilton\s+watch|tissot|movado|tag\s+heuer|citizen\s+watch|orient\s+watch|swatch|fenton|murano|waterford|swarovski|tiffany|royal\s+doulton|wedgwood|crown\s+ducal|lenox|hummel|lladro|griswold|wagner\s+ware|cast\s+iron|corningware|fiestaware)\b", "coins / vintage"),
    # Outdoor, Optics, Fishing & Heritage Gear
    (r"\b(woolrich|pendleton|carhartt|red\s+wing|filson|oakley|ray[\s-]?ban|leupold|vortex|bushnell|shimano|daiwa|rapala|abu\s+garcia|coleman\s+lantern|zippo|ka[\s-]?bar|buck\s+knife|gerber|victorinox|chris\s+reeve)\b", "outdoor / gear"),
    # Pro Woodworking, Shop & Instruments
    (r"\b(festool|sawstop|starrett|mitutoyo|greenlee|mac\s+tools|matco|cornwell|wiha|channellock|husqvarna|martin\s+guitar|taylor\s+guitar|ibanez|marshall\s+amp|moog|akg|neumann|audio[\s-]?technica|rode\s+(?:mic|nt|podmic|wireless)|blue\s+yeti)\b", "shop / music"),
    (r"\bfluke\b", "fluke meter"),
]

_HIGH_DEMAND_TAGS = {
    "fluke meter", "thermal camera", "dji drone", "oscilloscope", "sonos", "bose speaker",
    "milwaukee m18", "snap-on tools", "audio / hi-fi", "vintage audio",
    "gaming / cards", "camera / optics", "tech / apple", "lab / scientific",
    "garmin watch", "shure mic", "rugged tablet", "business laptop",
    "nikon camera", "canon camera", "sony audio/cam", "starlink",
    "trimble gps", "seiko watch", "coins / vintage",
}
_SOLID_DEMAND_TAGS = {
    "pro tool", "makita", "dewalt 20v", "zebra printer", "cisco switch",
    "ubiquiti", "home / kitchen pro", "kitchen/home pro", "edc / collectible",
    "outdoor / gear", "shop / music", "lego / pokemon", "nintendo switch",
    "ipad pro", "steam deck",
}
_GOOD_COND_RE = re.compile(
    r"\b(tested|working|works|powers?\s+on|new\s+in\s+box|nib|bnib|sealed|mint|in\s+box|iob)\b",
    re.I,
)
_BAD_COND_RE = re.compile(
    r"\b(untested|for\s+parts|as[\s-]?is|broken|damaged|cracked|needs?\s+repair|"
    r"not\s+working|no\s+power|empty\s+box|box\s+only|manual\s+only)\b",
    re.I,
)
_APPEALING_EMPTY_CAT_RE = re.compile(
    r"\b(coins?|silver|gold|bullion|sports?\s+cards?|trading\s+cards?|vintage\s+radio|"
    r"audio|cameras?|watch(?:es)?|tools?|estate|collectibles?|antiques?|electronics?|"
    r"jewelry|sporting|outdoor|fishing|knives|video\s+games?|toys?)\b",
    re.I,
)
_UNAPPEALING_EMPTY_CAT_RE = re.compile(
    r"\b(furniture|restaurant|container|real\s+estate|farm|hay|paving|commercial\s+kitchen)\b",
    re.I,
)


def score_gem_appeal(title: str, tag: str, bid: float, num_bids: int = 0) -> int:
    """Rank individual lots 1–100 by resale demand, bid sweet spot, activity & condition."""
    score = 50
    t_norm = str(tag or "").strip().lower()
    if t_norm in _HIGH_DEMAND_TAGS:
        score += 25
    elif t_norm in _SOLID_DEMAND_TAGS:
        score += 15
    else:
        score += 5

    b = max(0.0, float(bid or 0.0))
    if 10.0 <= b <= 250.0:
        score += 12
    elif (1.0 <= b < 10.0) or (250.0 < b <= 600.0):
        score += 6
    elif b == 0.0:
        score += 2

    if num_bids > 0:
        score += min(10, int(num_bids) * 2)

    txt = str(title or "")
    if _GOOD_COND_RE.search(txt):
        score += 12
    if _BAD_COND_RE.search(txt):
        score -= 22

    return max(1, min(100, int(score)))


def is_appealing_empty_catalog(title: str) -> bool:
    """Keep a 0-gem catalog only if its title strongly signals desirable small-item categories."""
    t = str(title or "")
    if CATALOG_SKIP_KEYWORDS.search(t) or _UNAPPEALING_EMPTY_CAT_RE.search(t):
        return False
    return bool(_APPEALING_EMPTY_CAT_RE.search(t))


def _select_diverse_top_gems(candidates: List[Dict], max_gems: int, per_tag_cap: int = 3) -> List[Dict]:
    """Rank candidates by (-score, -bid), deduplicate identical titles, and enforce a per-tag cap."""
    ranked = sorted(
        candidates,
        key=lambda g: (-int(g.get("score") or 0), -float(g.get("bid") or 0.0)),
    )
    selected: List[Dict] = []
    overflow: List[Dict] = []
    tag_counts: Counter = Counter()
    seen_titles: Set[str] = set()
    for g in ranked:
        norm_name = re.sub(r"[^a-z0-9]+", " ", str(g.get("name") or "").lower()).strip()[:40]
        if norm_name and norm_name in seen_titles:
            continue
        if norm_name:
            seen_titles.add(norm_name)
        t = str(g.get("tag") or "gem").lower()
        if tag_counts[t] < per_tag_cap:
            selected.append(g)
            tag_counts[t] += 1
            if len(selected) >= max_gems:
                return selected
        else:
            overflow.append(g)
    for g in overflow:
        selected.append(g)
        if len(selected) >= max_gems:
            break
    return selected


def match_gem_tag(title: str) -> Optional[str]:
    raw = str(title or "")
    folded = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    candidates = (raw, folded) if folded != raw else (raw,)
    for pattern, label in RESALE_SIGNAL_PATTERNS:
        if any(re.search(pattern, c, re.I) for c in candidates):
            return label
    for pattern, label in EXTRA_GEM_PATTERNS:
        if any(re.search(pattern, c, re.I) for c in candidates):
            return label
    return None


def parse_kbid_catalog_gems(html_text: str, auction_url: str, max_gems: int = 8) -> List[Dict]:
    """Parse individual worth-chasing lots from a K-BID catalog page HTML."""
    soup = BeautifulSoup(html_text, "html.parser")
    gems: List[Dict] = []
    seen_paths: Set[str] = set()
    item_re = re.compile(r"^/auction/\d+/item/([^/?#]+)")

    for a in soup.find_all("a", href=item_re):
        raw_path = a["href"].split("?")[0]
        if raw_path in seen_paths:
            continue
        title = " ".join(html_lib.unescape(a.get_text(" ", strip=True)).split())
        if not title or len(title) < 5 or title.startswith(("Lot:", "Click for")):
            continue
        seen_paths.add(raw_path)

        if BULKY_KEYWORDS.search(title):
            continue
        tag = match_gem_tag(title)
        if not tag:
            continue

        # Isolate this single item's card container to read its Current Bid
        card = a
        for _ in range(6):
            if not card.parent:
                break
            p = card.parent
            item_paths = {
                x["href"].split("?")[0]
                for x in p.find_all("a", href=item_re)
            }
            if len(item_paths) == 1:
                card = p
            else:
                break

        card_text = " ".join(html_lib.unescape(card.get_text(" ", strip=True)).split())
        m_cur = re.search(r"Current\s+Bid:\s*\$([0-9,]+(?:\.[0-9]{1,2})?)", card_text, re.I)
        if not m_cur:
            # K-BID places "Current Bid: $XX.XX" in a sibling block after the title/lot container
            chunks: List[str] = []
            for node in a.next_elements:
                if getattr(node, "name", None) == "a" and node.has_attr("href"):
                    nh = node["href"].split("?")[0]
                    if item_re.match(nh) and nh != raw_path:
                        break
                if type(node).__name__ == "NavigableString":
                    t = " ".join(html_lib.unescape(str(node)).split())
                    if t:
                        chunks.append(t)
                        if len(chunks) >= 40:
                            break
            after_text = " ".join(chunks)
            m_cur = re.search(r"Current\s+Bid:\s*\$([0-9,]+(?:\.[0-9]{1,2})?)", after_text, re.I)
        bid = float(m_cur.group(1).replace(",", "")) if m_cur else parse_price(card_text)
        if bid >= MAX_BID_USD:
            continue

        lot_num = item_re.match(raw_path).group(1)
        clean_title = title[:95]
        img_el = card.find("img")
        raw_img = (img_el.get("src") or img_el.get("data-src") or "") if img_el else ""
        img_url = normalize_image_url(raw_img, base_origin="https://www.k-bid.com")
        gem_obj = {
            "lot": lot_num,
            "name": clean_title,
            "bid": round(bid, 2),
            "tag": tag,
            "estResale": round(estimate_resale_usd(clean_title, bid, is_sgw=False)),
            "score": score_gem_appeal(clean_title, tag, bid, 0),
            "url": f"https://www.k-bid.com{raw_path}",
        }
        if img_url:
            gem_obj["image"] = img_url
        gems.append(gem_obj)
        if len(gems) >= max_gems:
            break

    return gems


def scan_kbid_catalog_gems(auction_url: str, max_pages: int = 1, max_gems: int = 8) -> List[Dict]:
    """Fetch up to max_pages of a K-BID catalog and return top worth-chasing lots."""
    found: List[Dict] = []
    seen_urls: Set[str] = set()
    for page in range(1, max_pages + 1):
        target = auction_url if page == 1 else f"{auction_url}?page={page}"
        try:
            resp = polite_get(target, timeout=12)
            if resp is None:
                break
        except Exception:
            break
        page_gems = parse_kbid_catalog_gems(resp.text, auction_url, max_gems=max_gems)
        for g in page_gems:
            if g["url"] not in seen_urls:
                seen_urls.add(g["url"])
                found.append(g)
            if len(found) >= max_gems:
                return found
        if f"page={page + 1}" not in resp.text:
            break
    return found


def parse_bidwrangler_catalog_gems(
    items_list: List[Dict],
    bid_host: str,
    auction_id: str,
    max_gems: Optional[int] = 10,
) -> List[Dict]:
    """Parse individual worth-chasing lots from a BidWrangler /api/auctions/{id}/items payload."""
    gems: List[Dict] = []
    seen_ids: Set[str] = set()
    for it in items_list or []:
        if not isinstance(it, dict):
            continue
        item_id = str(it.get("id") or "").strip()
        if not item_id or item_id in seen_ids:
            continue
        title = " ".join(html_lib.unescape(str(it.get("name") or "")).split())
        if not title or len(title) < 5 or BULKY_KEYWORDS.search(title):
            continue
        tag = match_gem_tag(title)
        if not tag:
            continue
        bs = it.get("api_bidding_state") or {}
        high = bs.get("high") if isinstance(bs, dict) else None
        raw_bid = (
            high.get("amount")
            if isinstance(high, dict) and high.get("amount") is not None
            else it.get("start_amount")
        )
        try:
            bid = float(raw_bid) if raw_bid is not None else 0.0
        except (TypeError, ValueError):
            bid = 0.0
        if bid >= MAX_BID_USD:
            continue
        try:
            num_bids = int(bs.get("bid_count") or 0) if isinstance(bs, dict) else 0
        except (TypeError, ValueError):
            num_bids = 0
        seen_ids.add(item_id)
        lot_num = str(it.get("lot_identifier") or it.get("sequence") or item_id)
        clean_title = title[:95]
        img_url = extract_bidwrangler_image(it)
        gem_obj = {
            "lot": lot_num,
            "name": clean_title,
            "bid": round(bid, 2),
            "tag": tag,
            "estResale": round(estimate_resale_usd(clean_title, bid, is_sgw=False)),
            "score": score_gem_appeal(clean_title, tag, bid, num_bids),
            "url": f"https://{bid_host}/ui/auctions/{auction_id}/{item_id}",
        }
        if img_url:
            gem_obj["image"] = img_url
        gems.append(gem_obj)
    if max_gems is not None:
        return _select_diverse_top_gems(gems, max_gems=max_gems, per_tag_cap=3)
    return gems


def scan_bidwrangler_catalog_gems(
    auction_url: str, max_pages: int = 4, max_gems: int = 10
) -> List[Dict]:
    """Deep-scan up to max_pages (600 items) of a BidWrangler catalog and return top ranked diverse gems."""
    m = re.match(
        r"^https?://(?:www\.)?([^/]+)/(?:auctions/detail/bw|ui/auctions/)(\d+)",
        str(auction_url or ""),
        re.I,
    )
    if not m:
        return []
    domain, auction_id = m.group(1).lower(), m.group(2)
    bid_host = domain if (domain.startswith("bid.") or domain.endswith(".bidwrangler.com")) else f"bid.{domain}"
    found: List[Dict] = []
    seen_urls: Set[str] = set()
    for page in range(1, max_pages + 1):
        api_url = f"https://{bid_host}/api/auctions/{auction_id}/items?per_page=150&page={page}"
        try:
            resp = polite_get(api_url, timeout=15)
            if resp is None:
                break
            data = resp.json()
        except Exception:
            break
        batch = data.get("items") if isinstance(data, dict) else []
        if not batch:
            break
        for g in parse_bidwrangler_catalog_gems(batch, bid_host, auction_id, max_gems=None):
            if g["url"] not in seen_urls:
                seen_urls.add(g["url"])
                found.append(g)
        total = int(data.get("total") or 0) if isinstance(data, dict) else 0
        if page * 150 >= total:
            break
    return _select_diverse_top_gems(found, max_gems=max_gems, per_tag_cap=3)


def fetch_bidwrangler_api_auctions(
    bid_host: str,
    platform: str,
    default_bp: float,
    now_utc: datetime,
    limit: int = 6,
    target_state: str = "MN",
    target_state_name: str = "Minnesota",
) -> List[Dict]:
    """Fetch active regional auctions from a BidWrangler host's public /api/auctions endpoint (robots.txt allowed)."""
    items: List[Dict] = []
    api_url = f"https://{bid_host}/api/auctions"
    try:
        resp = polite_get(api_url, timeout=20)
        if resp is None:
            return items
        raw = resp.json()
    except Exception as exc:
        print(f"[warn] {platform} API fetch failed: {exc}")
        return items

    aucs = raw if isinstance(raw, list) else (raw.get("auctions") if isinstance(raw, dict) else [])
    now_cst_naive = (now_utc - timedelta(hours=6)).replace(tzinfo=None)

    for a in aucs or []:
        if not isinstance(a, dict):
            continue
        if not a.get("active") or a.get("complete") or a.get("archived"):
            continue
        status = str(a.get("status") or "").lower()
        if status and status not in ("accepting_bids", "open", "live"):
            continue
        pub_count = int(a.get("published_items_count") or a.get("items_count") or 0)
        if pub_count <= 0:
            continue

        title = " ".join(html_lib.unescape(str(a.get("name") or "")).split())
        if not title or len(title) < 6:
            continue
        if CATALOG_SKIP_KEYWORDS.search(title) or (pub_count < 15 and BULKY_KEYWORDS.search(title)):
            continue
        if re.search(r"now accepting.*consignments|\*\*preview\*\*", title, re.I):
            continue

        loc_obj = a.get("location") if isinstance(a.get("location"), dict) else {}
        state = str(loc_obj.get("state") or "").strip().upper()
        city = str(loc_obj.get("city") or "").strip()
        # Keep target state auctions (or auctions whose title mentions target state when state is omitted)
        if state and state != target_state.upper():
            continue
        if not state and not re.search(
            rf"\b{re.escape(target_state)}\b|{re.escape(target_state_name)}", title, re.I
        ):
            continue
        loc_str = f"{city}, {target_state.upper()}" if city else target_state_name

        end_unix = a.get("scheduled_end_time_unix")
        if end_unix:
            try:
                end_cst = datetime.fromtimestamp(int(end_unix), tz=timezone.utc) - timedelta(hours=6)
                end_cst_naive = end_cst.replace(tzinfo=None)
                if end_cst_naive < now_cst_naive:
                    continue
                deadline_str = end_cst_naive.strftime("%Y-%m-%d %H:%M")
                deadline_label = format_close_label(end_cst_naive, "CST")
            except (TypeError, ValueError, OSError):
                deadline_str = (now_utc + timedelta(days=7)).strftime("%Y-%m-%d 23:59")
                deadline_label = str(a.get("formatted_scheduled_end_time") or "Verify close on site")
        else:
            deadline_str = (now_utc + timedelta(days=7)).strftime("%Y-%m-%d 23:59")
            deadline_label = str(a.get("formatted_scheduled_end_time") or "Verify close on site")

        aid = str(a.get("id") or "").strip()
        if not aid:
            continue
        full_url = f"https://{bid_host}/ui/auctions/{aid}"
        img_url = extract_bidwrangler_image(a)
        deal_obj = {
            "id": f"{re.sub(r'[^A-Z0-9]', '', platform.upper())[:4]}-{aid}",
            "mode": "Auction",
            "status": "Watching",
            "isCatalog": True,
            "name": title[:95],
            "platform": platform,
            "location": loc_str[:70],
            "deadline": deadline_str,
            "deadlineLabel": deadline_label,
            "closingToday": deadline_str[:10] == now_cst_naive.strftime("%Y-%m-%d"),
            "bid": 0.0,
            "maxBid": 0.0,
            "bp": default_bp,
            "taxExempt": False,
            "inbound": 0,
            "resale": 0,
            "sellFeePct": 13.25,
            "outbound": 0,
            "size": f"{pub_count} lots · local {target_state.upper()} catalog",
            "note": f"Open catalog ({pub_count} lots, {default_bp:.0f}% BP) to browse & price-check individual lots",
            "url": full_url,
        }
        if img_url:
            deal_obj["image"] = img_url
        items.append(deal_obj)
        if len(items) >= limit:
            break

    return items


def _resolve_apollo_ref(val: object, apollo_state: Dict) -> Optional[Dict]:
    """Resolve an Apollo GraphQL dict or {'__ref': key} pointer against apollo_state."""
    if isinstance(val, dict) and "__ref" in val:
        target = apollo_state.get(str(val["__ref"]))
        return target if isinstance(target, dict) else None
    return val if isinstance(val, dict) else None


def _extract_hibid_apollo_state(html_text: str) -> Tuple[Dict, Dict]:
    """Extract (hibid_state_dict, apollo_state_dict) from SSR <script id='hibid-state'>."""
    try:
        soup = BeautifulSoup(html_text, "html.parser")
        tag = soup.find("script", id="hibid-state")
        if not tag or not tag.string:
            return {}, {}
        data = json.loads(tag.string)
        if not isinstance(data, dict):
            return {}, {}
        ap = data.get("apollo.state")
        return data, (ap if isinstance(ap, dict) else {})
    except Exception:
        return {}, {}


def _is_hibid_allowed(url: str) -> bool:
    """Enforce root hibid.com/robots.txt (including wildcard rules) across all subdomains."""
    parsed = urlparse(url)
    path_l = (parsed.path or "/").lower()
    disallowed_segments = (
        "/livecatalog/",
        "/webcast/",
        "/auctioneer/",
        "/account/",
        "/catalog/print/",
        "/error/",
        "/auctions/current/map/",
        "/hibiddemo/",
    )
    if any(seg in path_l for seg in disallowed_segments):
        return False
    if "/auctions/past/" in path_l and ("q=" in (parsed.query or "").lower()):
        return False
    root_url = f"https://hibid.com{parsed.path or '/'}"
    if parsed.query:
        root_url = f"{root_url}?{parsed.query}"
    return is_allowed_by_robots(root_url) and is_allowed_by_robots(url)


def extract_hibid_bp(text: str, default_bp: float = 15.0) -> float:
    """Extract buyer's premium percentage from HiBid notice/description text (0..28% only)."""
    t = str(text or "")
    patterns = (
        r"(\d{1,2}(?:\.\d+)?)\s*%\s*(?:online\s+|internet\s+)?(?:buyer['’]?s?\s*premium|\bbp\b)",
        r"(?:buyer['’]?s?\s*premium|\bbp\b)\s*(?:of|is|:|-)?\s*(\d{1,2}(?:\.\d+)?)\s*%",
    )
    for pat in patterns:
        m = re.search(pat, t, re.I)
        if m:
            try:
                val = float(m.group(1))
                if 0.0 <= val <= 28.0:
                    return round(val, 2)
            except ValueError:
                continue
    return default_bp


def parse_hibid_auctions(
    html_text: str,
    platform: str,
    default_bp: float,
    now_utc: datetime,
    target_state: str = "IL",
    target_state_name: str = "Illinois",
    limit: int = 5,
) -> List[Dict]:
    """Parse active regional catalogs from a HiBid SSR auctions page."""
    st_data, ap = _extract_hibid_apollo_state(html_text)
    if not ap:
        return []

    ordered_keys: List[str] = []
    seen_keys: Set[str] = set()
    for k, v in st_data.items():
        if not str(k).startswith("hb.v2-search./v1/search/auction") or not isinstance(v, dict):
            continue
        body = v.get("body") if isinstance(v.get("body"), dict) else v
        data_node = body.get("data") if isinstance(body.get("data"), dict) else {}
        for row in data_node.get("auctions") or []:
            if not isinstance(row, dict):
                continue
            ak = f"Auction:{row.get('id')}"
            if ak in ap and ak not in seen_keys:
                ordered_keys.append(ak)
                seen_keys.add(ak)
    for k in ap:
        if str(k).startswith("Auction:") and k not in seen_keys:
            ordered_keys.append(k)
            seen_keys.add(k)

    now_cst_naive = (now_utc - timedelta(hours=6)).replace(tzinfo=None)
    items: List[Dict] = []
    for ak in ordered_keys:
        a = ap.get(ak)
        if not isinstance(a, dict):
            continue
        aid = str(a.get("id") or ak.split(":", 1)[-1]).strip()
        if not aid:
            continue
        a_state = _resolve_apollo_ref(a.get("auctionState"), ap) or {}
        if "OPEN" not in str(a_state.get("auctionStatus") or "").upper():
            continue
        try:
            lot_count = int(a_state.get("openLotCount") or a.get("lotCount") or 0)
        except (TypeError, ValueError):
            lot_count = 0
        if lot_count <= 0:
            continue

        ev_state = str(a.get("eventState") or "").strip().upper()
        if ev_state and ev_state != target_state.upper():
            continue

        raw_name = str(a.get("eventName") or "").strip()
        if not raw_name:
            auc_obj = _resolve_apollo_ref(a.get("auctioneer"), ap) or {}
            raw_name = str(auc_obj.get("name") or "").strip()
        if not raw_name:
            raw_name = str(a.get("description") or "").splitlines()[0] if a.get("description") else ""
        title = " ".join(html_lib.unescape(raw_name).split())
        if not title or len(title) < 5:
            continue
        if CATALOG_SKIP_KEYWORDS.search(title) or (lot_count < 15 and BULKY_KEYWORDS.search(title)):
            continue

        raw_close = str(a.get("bidCloseDateTime") or "").split(".")[0]
        try:
            end_dt = datetime.strptime(raw_close, "%Y-%m-%dT%H:%M:%S")
            if end_dt < now_cst_naive:
                continue
            deadline_str = end_dt.strftime("%Y-%m-%d %H:%M")
            deadline_label = format_close_label(end_dt, "CST")
        except ValueError:
            deadline_str = (now_utc + timedelta(days=7)).strftime("%Y-%m-%d 23:59")
            deadline_label = "Verify close on HiBid"

        notice_text = " ".join(
            str(a.get(f) or "") for f in ("biddingNotice", "auctionNotice", "description")
        )
        bp = extract_hibid_bp(notice_text, default_bp)
        ev_city = str(a.get("eventCity") or "").strip()
        loc_str = f"{ev_city}, {target_state.upper()}" if ev_city else target_state_name

        fp = _resolve_apollo_ref(a.get("featuredPicture"), ap) or {}
        raw_img = fp.get("hdThumbnailLocation") or fp.get("thumbnailLocation") or fp.get("fullSizeLocation") or ""
        img_url = normalize_image_url(str(raw_img))

        deal_obj = {
            "id": f"HB-{aid}",
            "mode": "Auction",
            "status": "Watching",
            "isCatalog": True,
            "name": title[:95],
            "platform": platform,
            "location": loc_str[:70],
            "deadline": deadline_str,
            "deadlineLabel": deadline_label,
            "closingToday": deadline_str[:10] == now_cst_naive.strftime("%Y-%m-%d"),
            "bid": 0.0,
            "maxBid": 0.0,
            "bp": bp,
            "taxExempt": False,
            "inbound": 0,
            "resale": 0,
            "sellFeePct": 13.25,
            "outbound": 0,
            "size": f"{lot_count} lots · local {target_state.upper()} catalog",
            "note": f"Open catalog ({lot_count} lots, {bp:g}% BP) to browse & price-check individual lots",
            "url": f"https://hibid.com/catalog/{aid}",
        }
        if img_url:
            deal_obj["image"] = img_url
        items.append(deal_obj)
        if len(items) >= limit:
            break

    return items


def fetch_hibid_metro_auctions(
    portal_host: str,
    zip_code: str,
    miles: int,
    platform: str,
    default_bp: float,
    now_utc: datetime,
    target_state: str,
    target_state_name: str,
    limit: int = 5,
) -> List[Dict]:
    """Fetch active regional catalogs from a HiBid state portal (enforces root hibid.com/robots.txt)."""
    url = f"https://{portal_host}/auctions?zip={zip_code}&miles={miles}"
    if not _is_hibid_allowed(url):
        print(f"[robots] Skipping disallowed HiBid URL: {url}")
        return []
    try:
        resp = polite_get(url, timeout=20, min_delay=2.0)
        if resp is None:
            return []
        return parse_hibid_auctions(
            resp.text,
            platform=platform,
            default_bp=default_bp,
            now_utc=now_utc,
            target_state=target_state,
            target_state_name=target_state_name,
            limit=limit,
        )
    except Exception as exc:
        print(f"[warn] {platform} HiBid fetch failed: {exc}")
        return []


def parse_hibid_catalog_gems(html_text: str, max_gems: Optional[int] = 10) -> List[Dict]:
    """Parse worth-chasing lots from a HiBid SSR catalog page (ignores placeholder Lot.bidAmount)."""
    _, ap = _extract_hibid_apollo_state(html_text)
    if not ap:
        return []

    gems: List[Dict] = []
    seen_ids: Set[str] = set()
    for k, it in ap.items():
        if not str(k).startswith("Lot:") or not isinstance(it, dict):
            continue
        lot_id = str(it.get("id") or k.split(":", 1)[-1]).strip()
        if not lot_id or lot_id in seen_ids:
            continue

        lead = " ".join(html_lib.unescape(str(it.get("lead") or "")).split())
        desc = " ".join(html_lib.unescape(str(it.get("description") or "")).split())
        clean_title = (lead if len(lead) >= 5 else desc)[:95]
        if len(clean_title) < 5 or BULKY_KEYWORDS.search(clean_title):
            continue

        tag = match_gem_tag(f"{lead} {desc[:120]}")
        if not tag:
            continue

        ls = _resolve_apollo_ref(it.get("lotState"), ap) or {}
        if ls.get("isClosed") or ls.get("isArchived") or ls.get("isHidden"):
            continue
        try:
            high_bid = float(ls.get("highBid") or 0.0)
        except (TypeError, ValueError):
            high_bid = 0.0
        try:
            min_bid = float(ls.get("minBid") or 0.0)
        except (TypeError, ValueError):
            min_bid = 0.0
        # Never read Lot.bidAmount — HiBid populates it with a static placeholder (123.45).
        bid = high_bid if high_bid > 0 else min_bid
        if bid < 0 or bid >= MAX_BID_USD:
            continue
        try:
            num_bids = int(ls.get("bidCount") or 0)
        except (TypeError, ValueError):
            num_bids = 0

        seen_ids.add(lot_id)
        lot_num = str(it.get("lotNumber") or lot_id)
        fp = _resolve_apollo_ref(it.get("featuredPicture"), ap) or {}
        raw_img = fp.get("hdThumbnailLocation") or fp.get("thumbnailLocation") or fp.get("fullSizeLocation") or ""
        img_url = normalize_image_url(str(raw_img))

        gem_obj = {
            "lot": lot_num,
            "name": clean_title,
            "bid": round(bid, 2),
            "tag": tag,
            "estResale": round(estimate_resale_usd(clean_title, bid, is_sgw=False)),
            "score": score_gem_appeal(clean_title, tag, bid, num_bids),
            "url": f"https://hibid.com/lot/{lot_id}",
        }
        if img_url:
            gem_obj["image"] = img_url
        gems.append(gem_obj)

    if max_gems is not None:
        return _select_diverse_top_gems(gems, max_gems=max_gems, per_tag_cap=3)
    return gems


def scan_hibid_catalog_gems(
    auction_url: str, max_pages: int = 2, max_gems: int = 10
) -> List[Dict]:
    """Scan up to max_pages (200 lots) of a HiBid catalog politely for high-appeal flip gems."""
    m = re.match(
        r"^https?://(?:[a-z0-9-]+\.)?hibid\.com/(?:[a-z-]+/)?catalog/(\d+)",
        str(auction_url or ""),
        re.I,
    )
    if not m:
        return []
    aid = m.group(1)
    found: List[Dict] = []
    seen_urls: Set[str] = set()
    for page in range(1, max_pages + 1):
        target = f"https://hibid.com/catalog/{aid}" if page == 1 else f"https://hibid.com/catalog/{aid}?apage={page}"
        if not _is_hibid_allowed(target):
            break
        try:
            resp = polite_get(target, timeout=18, min_delay=2.0)
            if resp is None:
                break
        except Exception:
            break
        _, ap = _extract_hibid_apollo_state(resp.text)
        lot_entries = sum(1 for k in ap if str(k).startswith("Lot:"))
        for g in parse_hibid_catalog_gems(resp.text, max_gems=None):
            if g["url"] not in seen_urls:
                seen_urls.add(g["url"])
                found.append(g)
        if lot_entries < 80:
            break
    return _select_diverse_top_gems(found, max_gems=max_gems, per_tag_cap=3)


def fetch_bidwrangler_auctions(
    base_url: str,
    platform: str,
    default_bp: float,
    now_utc: datetime,
    limit: int = 6,
) -> List[Dict]:
    """Fetch active MN local auctions from BidWrangler-powered sites (AuctionMasters, Bid-2-Buy)."""
    items: List[Dict] = []
    list_url = f"{base_url.rstrip('/')}/auctions"
    try:
        resp = polite_get(list_url, timeout=20)
        if resp is None:
            return items
    except Exception as exc:
        print(f"[warn] {platform} fetch failed: {exc}")
        return items

    soup = BeautifulSoup(resp.text, "html.parser")
    seen_ids = set()
    now_cst_naive = (now_utc - timedelta(hours=6)).replace(tzinfo=None)

    for link in soup.find_all("a", href=re.compile(r"^/auctions/detail/(bw\d+)$")):
        aid = link["href"].rsplit("/", 1)[-1]
        if aid in seen_ids:
            continue
        seen_ids.add(aid)

        # Isolate single-auction card container
        card = link
        for _ in range(8):
            if not card.parent:
                break
            p = card.parent
            ids_in_p = {
                a["href"].rsplit("/", 1)[-1]
                for a in p.find_all("a", href=re.compile(r"^/auctions/detail/(bw\d+)$"))
            }
            if len(ids_in_p) == 1:
                card = p
            else:
                break

        parts = [" ".join(html_lib.unescape(s).split()) for s in card.stripped_strings]
        parts = [p for p in parts if p]
        joined = " | ".join(parts)

        if re.search(r"now accepting.*consignments", joined, re.I):
            continue

        # Must be in Minnesota (skip out-of-state auctions like Rhode Island)
        loc = next((p for p in parts if re.search(r",\s*MN\b", p)), "")
        if not loc:
            continue

        # Extract title (first substantial descriptive line that isn't date/status/address)
        title = next(
            (
                p for p in parts
                if len(p) >= 12
                and not re.match(r"^(BID NOW!?|Opening Soon!?|Add to Calendar|View Auction|Enter Auction Here)$", p, re.I)
                and not re.search(r"\((Start|End)\)|,\s*MN\b|^ID:\s*\d+", p, re.I)
            ),
            "",
        )
        if not title or BULKY_KEYWORDS.search(title):
            continue

        deadline_str, deadline_label = parse_bidwrangler_close(joined, now_utc)
        if deadline_str:
            try:
                close_dt = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M")
                if close_dt < now_cst_naive:
                    continue
            except ValueError:
                pass
        else:
            deadline_str = (now_utc + timedelta(days=7)).strftime("%Y-%m-%d 23:59")

        full_url = f"{base_url.rstrip('/')}/auctions/detail/{aid}"
        items.append({
            "id": f"{platform[:3].upper()}-{aid.upper()}",
            "mode": "Auction",
            "status": "Watching",
            "isCatalog": True,
            "name": title[:95],
            "platform": platform,
            "location": re.sub(r",\s*US$", "", loc).strip()[:70],
            "deadline": deadline_str,
            "deadlineLabel": deadline_label,
            "closingToday": deadline_str[:10] == now_cst_naive.strftime("%Y-%m-%d"),
            "bid": 0.0,
            "maxBid": 0.0,
            "bp": default_bp,
            "taxExempt": False,
            "inbound": 0,
            "resale": 0.0,
            "sellFeePct": 13.25,
            "outbound": 20,
            "size": "Verify trunk fit",
            "note": f"{platform} MN local catalog — open listing to scout individual lots",
            "url": full_url,
        })
        if len(items) >= limit:
            break

    return items


SGW_MN_KEYWORDS: List[str] = [
    "fluke",
    "sonos",
    "bose wave",
    "garmin",
    "nikon dslr",
    "canon eos",
    "sony alpha",
    "shure",
    "seiko automatic",
    "nintendo",
    "gamecube",
    "playstation",
    "lego",
    "pyrex",
    "le creuset",
    "kitchenaid",
    "dyson",
    "patagonia",
    "pioneer receiver",
    "marantz",
    "turntable",
    "milwaukee m18",
    "makita",
    "benchmade",
    "yeti",
    "breville",
]


def fetch_shopgoodwill_seller(
    now_utc: datetime,
    seller_ids: str = "106",
    platform: str = "ShopGoodwill MN",
    location: str = "Brooklyn Park, MN (Local Pickup)",
    limit: int = 14,
) -> List[Dict]:
    """Fetch high-margin regional auctions from a ShopGoodwill local-pickup seller."""
    items: List[Dict] = []
    seen_ids = set()
    now_cst_naive = (now_utc - timedelta(hours=6)).replace(tzinfo=None)
    sgw_headers = {
        "User-Agent": HEADERS["User-Agent"],
        "Content-Type": "application/json",
        "Origin": "https://shopgoodwill.com",
        "Referer": "https://shopgoodwill.com/",
    }
    endpoint = "https://buyerapi.shopgoodwill.com/api/Search/ItemListing"

    for kw in SGW_MN_KEYWORDS:
        if len(items) >= limit:
            break
        body = {
            "isSize": False,
            "isWeddingCatagory": "false",
            "isMultipleCategoryIds": False,
            "isFromHeaderMenuTab": False,
            "layout": "",
            "isFromHomePage": False,
            "searchText": kw,
            "selectedGroup": "",
            "selectedCategoryIds": "",
            "selectedSellerIds": seller_ids,
            "lowPrice": "1",
            "highPrice": "500",
            "searchBuyNowOnly": "",
            "searchPickupOnly": "false",
            "searchNoPickupOnly": "false",
            "searchOneCentShippingOnly": "false",
            "searchDescriptions": "false",
            "searchClosedAuctions": "false",
            "closedAuctionEndingDate": now_utc.strftime("%m/%d/%Y"),
            "closedAuctionDaysBack": "7",
            "searchCanadaShipping": "false",
            "searchInternationalShippingOnly": "false",
            "sortColumn": "1",
            "page": "1",
            "pageSize": "12",
            "sortDescending": "false",
            "savedSearchId": 0,
            "useBuyerPrefs": "true",
            "searchUSOnlyShipping": "false",
            "categoryLevelNo": "1",
            "partNumber": "",
            "catIds": "",
            "categoryLevel": 1,
        }
        try:
            resp = requests.post(endpoint, json=body, headers=sgw_headers, timeout=15)
            resp.raise_for_status()
            rows = resp.json().get("searchResults", {}).get("items", []) or []
        except Exception as exc:
            print(f"[warn] {platform} '{kw}' failed: {exc}")
            break

        candidates: List[Tuple[int, int, Dict]] = []
        for row in rows:
            item_id = row.get("itemId")
            title = " ".join(html_lib.unescape(str(row.get("title") or "")).split())
            price = float(row.get("currentPrice") or 0.0)
            if not item_id or item_id in seen_ids or not title or price <= 0 or price >= 500:
                continue
            if BULKY_KEYWORDS.search(title):
                continue

            # ShopGoodwill endTime is Pacific Time ('YYYY-MM-DDTHH:MM:SS') -> convert +2h to CST
            raw_end = str(row.get("endTime") or "").split(".")[0]
            try:
                end_pt = datetime.strptime(raw_end, "%Y-%m-%dT%H:%M:%S")
                end_cst = end_pt + timedelta(hours=2)
                if end_cst < now_cst_naive:
                    continue
                deadline_str = end_cst.strftime("%Y-%m-%d %H:%M")
                deadline_label = format_close_label(end_cst, "CST")
            except ValueError:
                deadline_str = (now_utc + timedelta(days=5)).strftime("%Y-%m-%d 23:59")
                deadline_label = "Verify close on ShopGoodwill"

            num_bids = int(row.get("numBids") or 0)
            tag = match_gem_tag(title) or kw
            score = score_gem_appeal(title, tag, price, num_bids)
            bid_note = f"{num_bids} bid{'s' if num_bids != 1 else ''}"
            est_resale = estimate_resale_usd(title, price, is_sgw=True)
            img_url = normalize_image_url(row.get("imageURL") or row.get("imageUrl") or "")
            deal_obj = {
                "id": f"SGW-{item_id}",
                "mode": "Auction",
                "status": "Watching",
                "name": title[:95],
                "platform": platform,
                "location": location,
                "deadline": deadline_str,
                "deadlineLabel": deadline_label,
                "closingToday": deadline_str[:10] == now_cst_naive.strftime("%Y-%m-%d"),
                "bid": round(price, 2),
                "maxBid": round(max(price * 1.25, est_resale * 0.45), 2),
                "bp": 0.0,
                "taxExempt": False,
                "inbound": 2.99,
                "resale": est_resale,
                "sellFeePct": 13.25,
                "outbound": 15,
                "size": "Car trunk friendly",
                "note": f"{platform} match '{kw}' ({bid_note}, ~$3 handling) — check _sop=15 comps",
                "url": f"https://shopgoodwill.com/item/{item_id}",
                "_item_id": item_id,
            }
            if img_url:
                deal_obj["image"] = img_url
            candidates.append((score, num_bids, deal_obj))

        if not candidates:
            continue
        non_parts = [c for c in candidates if not _BAD_COND_RE.search(c[2]["name"])]
        pool = non_parts if non_parts else candidates
        pool.sort(key=lambda x: (-x[0], -x[1]))
        best = pool[0][2]
        seen_ids.add(best.pop("_item_id"))
        items.append(best)

    return items


def fetch_shopgoodwill_mn(now_utc: datetime, limit: int = 14) -> List[Dict]:
    """Fetch high-margin local auctions from Goodwill-Easter Seals MN (sellerId=106, Brooklyn Park)."""
    return fetch_shopgoodwill_seller(
        now_utc,
        seller_ids="106",
        platform="ShopGoodwill MN",
        location="Brooklyn Park, MN (Local Pickup)",
        limit=limit,
    )


def fetch_pro_feed_from_supabase(feed_id: str = "twincities_pro") -> Optional[Dict]:
    """Read previous full Pro feed from Supabase public.feeds when service credentials are configured."""
    sb_url = "".join((os.environ.get("SUPABASE_URL") or "").split()).rstrip("/")
    sb_key = "".join((os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").split())
    if not sb_url or not sb_key:
        return None
    endpoint = f"{sb_url}/rest/v1/feeds?id=eq.{quote_plus(feed_id)}&select=payload"
    headers = {"apikey": sb_key, "Accept": "application/json"}
    if sb_key.count(".") == 2:
        headers["Authorization"] = f"Bearer {sb_key}"
    try:
        resp = requests.get(endpoint, headers=headers, timeout=12)
        if resp.ok:
            rows = resp.json()
            if isinstance(rows, list) and rows and isinstance(rows[0].get("payload"), dict):
                return rows[0]["payload"]
    except Exception:
        pass
    return None


def load_existing_feed_state(path: Path) -> Tuple[Set[str], Dict[str, int], List[Dict]]:
    try:
        data = fetch_pro_feed_from_supabase()
        if not isinstance(data, dict):
            if not path.exists():
                return set(), {}, []
            data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return set(), {}, []
        deals = [d for d in data.get("deals", []) if isinstance(d, dict)]
        ids = {str(d.get("id")) for d in deals if d.get("id")}
        raw_summary = data.get("sources_summary") or {}
        summary = (
            {str(k): int(v) for k, v in raw_summary.items() if isinstance(v, (int, float))}
            if isinstance(raw_summary, dict)
            else {}
        )
        return ids, summary, deals
    except Exception:
        return set(), {}, []


def load_existing_deal_ids(path: Path) -> Set[str]:
    ids, _, _ = load_existing_feed_state(path)
    return ids


CORE_EXPECTED_SOURCES: Tuple[str, ...] = ("ShopGoodwill MN", "Bid-2-Buy", "AuctionMasters")


def evaluate_source_health(
    current_summary: Dict[str, int],
    prev_summary: Optional[Dict[str, int]] = None,
    core_sources: Tuple[str, ...] = CORE_EXPECTED_SOURCES,
) -> Dict:
    """Detect zero-result / broken scraper sources before paying users see stale data."""
    prev = prev_summary or {}
    dead_sources: List[str] = []
    warnings: List[str] = []

    for src in core_sources:
        if int(current_summary.get(src, 0)) == 0:
            dead_sources.append(src)
            warnings.append(f"Core source '{src}' returned 0 lots")

    for src, prev_count in prev.items():
        if src in dead_sources:
            continue
        if int(prev_count) >= 2 and int(current_summary.get(src, 0)) == 0:
            dead_sources.append(src)
            warnings.append(
                f"Previously active source '{src}' dropped from {int(prev_count)} lots to 0"
            )

    total_deals = sum(int(v) for v in current_summary.values())
    if total_deals == 0:
        warnings.append("Total scraped deals across all sources is 0")

    status = "degraded" if (dead_sources or total_deals == 0) else "ok"
    return {
        "status": status,
        "total_deals": total_deals,
        "dead_sources": dead_sources,
        "warnings": warnings,
    }


def send_health_alert(health: Dict) -> None:
    if not health or health.get("status") == "ok":
        return
    ntfy_topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    discord_url = (os.environ.get("DISCORD_WEBHOOK_URL") or "").strip()
    if not ntfy_topic and not discord_url:
        return

    warnings = health.get("warnings") or ["One or more sources returned 0 lots"]
    body = "⚠️ SunFlip Scraper Health Check:\n" + "\n".join(f"• {w}" for w in warnings)
    if ntfy_topic:
        target = (
            ntfy_topic
            if ntfy_topic.startswith(("http://", "https://"))
            else f"https://ntfy.sh/{ntfy_topic}"
        )
        try:
            requests.post(
                target,
                data=body.encode("utf-8"),
                headers={
                    "Title": "SunFlip: Scraper Source Warning",
                    "Priority": "default",
                    "Tags": "warning,wrench",
                },
                timeout=10,
            )
        except Exception as exc:
            print(f"[warn] ntfy health alert failed: {exc}")

    if discord_url:
        try:
            requests.post(discord_url, json={"content": body[:1950]}, timeout=10)
        except Exception as exc:
            print(f"[warn] Discord health alert failed: {exc}")


def is_high_signal_deal(deal: Dict) -> Optional[str]:
    title = str(deal.get("name") or "")
    for pattern, label in RESALE_SIGNAL_PATTERNS:
        if re.search(pattern, title, re.I):
            return label
    return None


def is_closing_within_hours(deal: Dict, now_utc: datetime, hours: float = 6.0) -> bool:
    if deal.get("isCatalog"):
        return False
    dl = str(deal.get("deadline") or "").strip()
    if not dl or "verify" in str(deal.get("deadlineLabel") or "").lower():
        return False
    try:
        dt_cst = datetime.strptime(dl[:16], "%Y-%m-%d %H:%M")
        # Treat feed deadlines as CST (UTC-6)
        dt_utc = (dt_cst + timedelta(hours=6)).replace(tzinfo=timezone.utc)
        delta_h = (dt_utc - now_utc).total_seconds() / 3600.0
        return 0 < delta_h <= hours
    except ValueError:
        return False


def find_alertable_deals(
    deals: List[Dict], prev_ids: Set[str], now_utc: datetime, max_alerts: int = 6
) -> List[Tuple[str, Dict]]:
    alerts: List[Tuple[str, Dict]] = []
    seen: Set[str] = set()
    for d in deals:
        did = str(d.get("id") or "")
        if not did or did in seen:
            continue
        closing_soon = is_closing_within_hours(d, now_utc, hours=6.0)
        signal = is_high_signal_deal(d)
        is_new = did not in prev_ids

        if closing_soon:
            alerts.append(("CLOSING <6h", d))
            seen.add(did)
        elif is_new and signal and not d.get("isCatalog"):
            alerts.append((f"NEW {signal.upper()}", d))
            seen.add(did)
        if len(alerts) >= max_alerts:
            break
    return alerts


def format_alert_message(alerts: List[Tuple[str, Dict]]) -> str:
    lines = ["SunFlip — Hot MN Drops:"]
    for reason, d in alerts:
        bid = float(d.get("bid") or 0)
        price_str = f"${bid:,.0f}" if bid > 0 else "Catalog"
        url = d.get("url") or "https://sunflip.app/"
        lines.append(
            f"• [{reason}] {d.get('name')} ({d.get('platform')}, {price_str}) — {url}"
        )
    lines.append("Open SunFlip: https://sunflip.app/")
    return "\n".join(lines)


def send_alerts(alerts: List[Tuple[str, Dict]]) -> None:
    if not alerts:
        return
    ntfy_topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    discord_url = (os.environ.get("DISCORD_WEBHOOK_URL") or "").strip()
    if not ntfy_topic and not discord_url:
        return

    body = format_alert_message(alerts)
    if ntfy_topic:
        target = ntfy_topic if ntfy_topic.startswith(("http://", "https://")) else f"https://ntfy.sh/{ntfy_topic}"
        try:
            requests.post(
                target,
                data=body.encode("utf-8"),
                headers={
                    "Title": f"SunFlip: {len(alerts)} Hot MN Drop{'s' if len(alerts) != 1 else ''}",
                    "Priority": "default",
                    "Tags": "moneybag,bell",
                    "Click": "https://sunflip.app/",
                },
                timeout=10,
            )
            print(f"[alert] Sent {len(alerts)} alert(s) to ntfy")
        except Exception as exc:
            print(f"[warn] ntfy alert failed: {exc}")

    if discord_url:
        try:
            requests.post(
                discord_url,
                json={"content": body[:1950]},
                timeout=10,
            )
            print(f"[alert] Sent {len(alerts)} alert(s) to Discord")
        except Exception as exc:
            print(f"[warn] Discord alert failed: {exc}")


def build_free_tier_payload(full_payload: Dict) -> Dict:
    """Create a public Free-tier feed snapshot: 1 preview gem per catalog + lockedGemsCount."""
    free_deals: List[Dict] = []
    for raw in full_payload.get("deals") or []:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        gems = item.get("gems")
        if isinstance(gems, list) and len(gems) > 1:
            item["lockedGemsCount"] = len(gems) - 1
            item["gems"] = [dict(gems[0])]
        elif isinstance(gems, list):
            item["gems"] = [dict(g) for g in gems]
        free_deals.append(item)

    return {
        "tier": "free",
        "updated_at": full_payload.get("updated_at"),
        "count": len(free_deals),
        "sources_summary": full_payload.get("sources_summary") or {},
        "health": full_payload.get("health") or {"status": "ok"},
        "trending_queries": (full_payload.get("trending_queries") or [])[:8],
        "deals": free_deals,
    }


def push_pro_feed_to_supabase(full_payload: Dict, feed_id: str = "twincities_pro") -> bool:
    """Optionally push the full live Pro feed into Supabase public.feeds (Pro-only RLS)."""
    sb_url = "".join((os.environ.get("SUPABASE_URL") or "").split()).rstrip("/")
    sb_key = "".join((os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").split())
    if not sb_url or not sb_key:
        return False

    endpoint = f"{sb_url}/rest/v1/feeds"
    row = {
        "id": feed_id,
        "payload": full_payload,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    headers = {
        "apikey": sb_key,
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }
    # Legacy JWT service_role keys (eyJ...) require Authorization: Bearer;
    # newer opaque sb_secret_... keys authenticate via apikey alone.
    if sb_key.count(".") == 2:
        headers["Authorization"] = f"Bearer {sb_key}"

    try:
        resp = requests.post(
            endpoint,
            json=row,
            headers=headers,
            timeout=15,
        )
        if resp.ok:
            print(f"[supabase] Pushed Pro feed '{feed_id}' ({full_payload.get('count', 0)} deals)")
            return True
        print(f"[warn] Supabase Pro feed push HTTP {resp.status_code}: {resp.text[:160]}")
    except Exception as exc:
        print(f"[warn] Supabase Pro feed push failed: {exc}")
    return False


REGIONAL_METRO_SPECS: Dict[str, Dict] = {
    "chicago": {
        "label": "Chicago, IL",
        "state_code": "IL",
        "state_name": "Illinois",
        "gov_slug": "illinois",
        "cl_sub": "chicago",
        "sgw_sellers": "135,132",
        "sgw_limit": 14,
        "sgw_platform": "ShopGoodwill IL",
        "sgw_location": "Chicagoland / Northern IL (Pickup & Ship)",
        "bidwrangler": [
            ("bid.powersauction.com", "Powers Auction IL", 15.0, 4),
        ],
        "hibid": [
            ("illinois.hibid.com", "60601", 85, "HiBid Chicagoland", 15.0, 6),
        ],
    },
    "milwaukee": {
        "label": "Milwaukee, WI",
        "state_code": "WI",
        "state_name": "Wisconsin",
        "gov_slug": "wisconsin",
        "cl_sub": "milwaukee",
        "sgw_sellers": "134",
        "sgw_limit": 12,
        "sgw_platform": "ShopGoodwill WI",
        "sgw_location": "Wisconsin Goodwill (Pickup & Ship)",
        "bidwrangler": [
            ("bid.hansenauctiongroup.com", "Hansen Auctions WI", 15.0, 5),
            ("bid.wisconsinestatesolutions.com", "WI Estate Solutions", 0.0, 4),
            ("bid.abjsalesauctions.com", "ABJ Sales WI", 15.0, 4),
            ("bid.powersauction.com", "Powers Auction WI", 15.0, 4),
            ("bid.jonesauctionservice.com", "Jones Auction WI", 10.0, 3),
            ("northcentralsalesauction.bidwrangler.com", "North Central WI", 10.0, 3),
            ("sellitnowstore.bidwrangler.com", "Sell It Now WI", 15.0, 3),
            ("bid.estateauctionsvc.com", "Estate Auction WI", 10.0, 3),
        ],
        "hibid": [
            ("wisconsin.hibid.com", "53202", 65, "HiBid Milwaukee", 15.0, 5),
        ],
    },
    "desmoines": {
        "label": "Des Moines, IA",
        "state_code": "IA",
        "state_name": "Iowa",
        "gov_slug": "iowa",
        "cl_sub": "desmoines",
        "sgw_sellers": "102",
        "sgw_limit": 12,
        "sgw_platform": "ShopGoodwill IA",
        "sgw_location": "Johnston / Des Moines, IA (Local Pickup)",
        "bidwrangler": [
            ("bid.powersauction.com", "Powers Auction IA", 15.0, 4),
            ("bid.everitttractors.com", "Everitt Auctions IA", 10.0, 3),
        ],
        "hibid": [
            ("iowa.hibid.com", "50309", 85, "HiBid Des Moines", 15.0, 6),
        ],
    },
    "duluth": {
        "label": "Duluth, MN",
        "state_code": "MN",
        "state_name": "Minnesota",
        "gov_slug": "minnesota",
        "cl_sub": "duluth",
        "sgw_sellers": "106",
        "sgw_limit": 12,
        "sgw_platform": "ShopGoodwill MN",
        "sgw_location": "Minnesota Goodwill (Ship / MN Pickup)",
        "bidwrangler": [
            ("bid.do-bid.com", "Do-Bid Northland", 10.0, 5),
            ("bid.hansenauctiongroup.com", "Hansen Auctions MN", 15.0, 3),
            ("bid.bid-2-buy.com", "Bid-2-Buy MN", 15.0, 3),
            ("upnorthestateservices.bidwrangler.com", "Up North Estate MN", 10.0, 3),
        ],
        "hibid": [],
    },
}


def build_regional_metro_payload(
    metro_key: str,
    spec: Dict,
    now_utc: datetime,
    base_trending: List[Dict],
    prev_payload: Optional[Dict] = None,
) -> Tuple[Dict, int]:
    """Build a complete Pro feed payload + Catalog Gem X-Ray for a regional metro."""
    st_code = spec["state_code"]
    st_name = spec["state_name"]
    slug = spec["gov_slug"]
    gov_sources = [
        ("GovDeals", 12.5, f"https://govauctions.app/platforms/govdeals/{slug}"),
        ("Public Surplus", 7.0, f"https://govauctions.app/platforms/publicsurplus/{slug}"),
        ("GSA Auctions", 0.0, f"https://govauctions.app/platforms/gsa-auctions/{slug}"),
        ("Municibid", 9.0, f"https://govauctions.app/platforms/municibid/{slug}"),
    ]

    raw_deals: List[Dict] = []
    for plat, bp, url in gov_sources:
        raw_deals.extend(
            fetch_source(plat, bp, url, state_code=st_code, state_name=st_name, limit=6)
        )

    raw_deals.extend(
        fetch_shopgoodwill_seller(
            now_utc,
            seller_ids=spec["sgw_sellers"],
            platform=spec["sgw_platform"],
            location=spec["sgw_location"],
            limit=int(spec.get("sgw_limit") or 12),
        )
    )

    for bw_host, bw_plat, bw_bp, bw_lim in spec.get("bidwrangler") or []:
        raw_deals.extend(
            fetch_bidwrangler_api_auctions(
                bw_host,
                platform=bw_plat,
                default_bp=bw_bp,
                now_utc=now_utc,
                limit=bw_lim,
                target_state=st_code,
                target_state_name=st_name,
            )
        )

    for hb_host, hb_zip, hb_miles, hb_plat, hb_bp, hb_lim in spec.get("hibid") or []:
        raw_deals.extend(
            fetch_hibid_metro_auctions(
                hb_host,
                zip_code=hb_zip,
                miles=hb_miles,
                platform=hb_plat,
                default_bp=hb_bp,
                now_utc=now_utc,
                target_state=st_code,
                target_state_name=st_name,
                limit=hb_lim,
            )
        )

    cl_sub = spec.get("cl_sub")
    if cl_sub and base_trending:
        raw_deals.extend(
            fetch_craigslist_rss(
                [t["q"] for t in base_trending if isinstance(t, dict) and t.get("q")],
                subdomain=cl_sub,
                default_location=spec["label"],
                max_queries=4,
            )
        )

    deduped: List[Dict] = []
    seen_urls: Set[str] = set()
    for d in raw_deals:
        u = d.get("url", "")
        if u and u in seen_urls:
            continue
        if u:
            seen_urls.add(u)
        item = dict(d)
        item["metro"] = metro_key
        deduped.append(item)

    gems_count = 0
    filtered_deals: List[Dict] = []
    for d in deduped:
        if not d.get("isCatalog"):
            filtered_deals.append(d)
            continue
        u = str(d.get("url") or "")
        gems: List[Dict] = []
        if "/auctions/detail/bw" in u or "/ui/auctions/" in u:
            gems = scan_bidwrangler_catalog_gems(u, max_pages=4, max_gems=10)
        elif "hibid.com/" in u and "/catalog/" in u:
            gems = scan_hibid_catalog_gems(u, max_pages=2, max_gems=10)
        if gems:
            d["gems"] = gems
            if not d.get("image"):
                cover = next((g.get("image") for g in gems if g.get("image")), "")
                if cover:
                    d["image"] = cover
            d["note"] = f"{len(gems)} worth-chasing lot{'s' if len(gems) != 1 else ''} found inside ({d['bp']:g}% BP)"
            gems_count += len(gems)
        if d.get("gems") or is_appealing_empty_catalog(d.get("name", "")):
            filtered_deals.append(d)
    deduped = filtered_deals

    # Per-source active fallback: preserve non-expired prior deals/gems when a regional source temporarily returns 0
    now_cst_str = (now_utc - timedelta(hours=6)).strftime("%Y-%m-%d %H:%M")
    if isinstance(prev_payload, dict) and prev_payload.get("deals"):
        live_platforms = {d.get("platform") for d in deduped if d.get("platform")}
        for prev_d in prev_payload["deals"]:
            if not isinstance(prev_d, dict):
                continue
            plat = prev_d.get("platform")
            if not plat or plat in live_platforms or plat == "Craigslist":
                continue
            pname = str(prev_d.get("name") or "")
            if prev_d.get("isCatalog"):
                if CATALOG_SKIP_KEYWORDS.search(pname):
                    continue
                if not prev_d.get("gems") and not is_appealing_empty_catalog(pname):
                    continue
            else:
                if BULKY_KEYWORDS.search(pname):
                    continue
            dl = str(prev_d.get("deadline") or "")
            if dl and dl >= now_cst_str:
                u = prev_d.get("url", "")
                if u and u in seen_urls:
                    continue
                if u:
                    seen_urls.add(u)
                prev_copy = dict(prev_d, metro=metro_key)
                deduped.append(prev_copy)
                if prev_copy.get("gems"):
                    gems_count += len(prev_copy["gems"])

    summary = dict(Counter(d.get("platform", "Unknown") for d in deduped))
    payload = {
        "tier": "pro",
        "metro": metro_key,
        "updated_at": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(deduped),
        "sources_summary": summary,
        "health": {"status": "ok" if deduped else "degraded", "total_deals": len(deduped)},
        "trending_queries": base_trending,
        "deals": deduped,
    }
    return payload, gems_count


def match_user_bolos_in_payload(
    bolos: List[str], payload: Dict, already_alerted: Set[str], max_matches: int = 6
) -> List[Tuple[str, str, str, float, str]]:
    """Return [(unique_id, matched_bolo, title, bid, url)] across both top-level lots and catalog gems."""
    clean_bolos = [str(b).strip() for b in (bolos or []) if str(b).strip()]
    if not clean_bolos or not isinstance(payload, dict):
        return []

    matches: List[Tuple[str, str, str, float, str]] = []
    for d in payload.get("deals") or []:
        if not isinstance(d, dict):
            continue
        did = str(d.get("id") or "")
        dname = str(d.get("name") or "")
        durl = str(d.get("url") or "https://sunflip.app/")
        dbid = float(d.get("bid") or 0.0)
        dplat = str(d.get("platform") or "Auction")

        if did and did not in already_alerted and not d.get("isCatalog"):
            hit = next((b for b in clean_bolos if b.lower() in dname.lower()), None)
            if hit:
                matches.append((did, hit, f"{dname} ({dplat})", dbid, durl))
                if len(matches) >= max_matches:
                    return matches

        for g in d.get("gems") or []:
            if not isinstance(g, dict):
                continue
            gname = str(g.get("name") or "")
            gid = f"{did}:LOT-{g.get('lot')}"
            if gid in already_alerted:
                continue
            hit = next((b for b in clean_bolos if b.lower() in gname.lower()), None)
            if hit:
                gbid = float(g.get("bid") or 0.0)
                gurl = str(g.get("url") or durl)
                matches.append((gid, hit, f"Lot #{g.get('lot')} {gname} ({dplat})", gbid, gurl))
                if len(matches) >= max_matches:
                    return matches

    return matches


def dispatch_pro_user_bolo_alerts(metro_payloads: Dict[str, Dict]) -> int:
    """Send personalized ntfy push notifications to active Pro subscribers when their custom BOLOs drop."""
    sb_url = "".join((os.environ.get("SUPABASE_URL") or "").split()).rstrip("/")
    sb_key = "".join((os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").split())
    if not sb_url or not sb_key:
        return 0

    headers = {"apikey": sb_key, "Accept": "application/json", "Content-Type": "application/json"}
    if sb_key.count(".") == 2:
        headers["Authorization"] = f"Bearer {sb_key}"

    try:
        p_res = requests.get(
            f"{sb_url}/rest/v1/profiles?plan=eq.pro&select=id,metro",
            headers=headers,
            timeout=12,
        )
        s_res = requests.get(
            f"{sb_url}/rest/v1/user_state?alert_enabled=eq.true&select=user_id,bolos,alert_ntfy_topic,last_alerted_ids",
            headers=headers,
            timeout=12,
        )
        if not p_res.ok or not s_res.ok:
            return 0
        pro_by_id = {str(r.get("id")): (r.get("metro") or "twincities") for r in (p_res.json() or []) if isinstance(r, dict)}
        states = [r for r in (s_res.json() or []) if isinstance(r, dict)]
    except Exception as exc:
        print(f"[warn] Pro BOLO alert lookup failed: {exc}")
        return 0

    sent_users = 0
    for st in states:
        uid = str(st.get("user_id") or "")
        if uid not in pro_by_id:
            continue
        topic = "".join(str(st.get("alert_ntfy_topic") or "").split())
        if len(topic) < 6 or not re.match(r"^[A-Za-z0-9_-]+$", topic):
            continue
        bolos = st.get("bolos") if isinstance(st.get("bolos"), list) else []
        if not bolos:
            continue
        metro_key = pro_by_id[uid] if pro_by_id[uid] in metro_payloads else "twincities"
        prev_list = [str(x) for x in (st.get("last_alerted_ids") or []) if x]
        matches = match_user_bolos_in_payload(bolos, metro_payloads[metro_key], set(prev_list), max_matches=6)
        if not matches:
            continue

        lines = [f"SunFlip Pro BOLO Match ({metro_key.upper()}):"]
        for _, hit, title, bid, url in matches:
            p_txt = f"${bid:,.0f}" if bid > 0 else "Open"
            lines.append(f"• [{hit.upper()}] {title} · {p_txt} — {url}")
        body = "\n".join(lines)

        try:
            n_resp = requests.post(
                f"https://ntfy.sh/{topic}",
                data=body.encode("utf-8"),
                headers={
                    "Title": f"SunFlip BOLO: {len(matches)} New Drop{'s' if len(matches) != 1 else ''}",
                    "Priority": "high",
                    "Tags": "sunflower,moneybag",
                    "Click": "https://sunflip.app/",
                },
                timeout=10,
            )
            if n_resp.ok:
                sent_users += 1
                updated_ids = ([m[0] for m in matches] + prev_list)[:150]
                requests.patch(
                    f"{sb_url}/rest/v1/user_state?user_id=eq.{quote_plus(uid)}",
                    json={"last_alerted_ids": updated_ids},
                    headers=headers,
                    timeout=10,
                )
        except Exception as exc:
            print(f"[warn] User BOLO push failed for {uid[:8]}: {exc}")

    if sent_users:
        print(f"[bolo-alerts] Sent personalized BOLO push alerts to {sent_users} Pro user(s)")
    return sent_users


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    base_dir = Path(__file__).parent
    out = base_dir / "deals.json"
    out_free = base_dir / "deals_free.json"
    feeds_dir = base_dir / "feeds"
    feeds_dir.mkdir(exist_ok=True)
    prev_ids, prev_summary, prev_deals = load_existing_feed_state(out)
    auction_deals: List[Dict] = []

    # 1. Government surplus aggregators (6 MN platforms)
    for platform, bp, url in SOURCES:
        auction_deals.extend(fetch_source(platform, bp, url))

    # 2. Goodwill-Easter Seals Minnesota (ShopGoodwill sellerId=106, Brooklyn Park pickup)
    auction_deals.extend(fetch_shopgoodwill_mn(now_utc, limit=14))

    # 3 & 4. K-BID & UMN ReUse — capped to 1 polite sweep/day (max 6 auctions/day) during morning CST window;
    # on all other sweeps (or if K-BID WAF returns 403), non-expired K-BID lots & gems are preserved below.
    if now_utc.hour in (12, 13, 14, 15):
        auction_deals.extend(
            fetch_kbid_auctions(
                "https://www.k-bid.com/auction/list?auctioneer=480286",
                platform="UMN ReUse",
                default_bp=10.0,
                now_utc=now_utc,
                limit=2,
                twin_cities_only=False,
            )
        )
        auction_deals.extend(
            fetch_kbid_auctions(
                "https://www.k-bid.com/auction/list/minnesota",
                platform="K-BID",
                default_bp=10.0,
                now_utc=now_utc,
                limit=4,
                twin_cities_only=True,
            )
        )
    else:
        print("[info] K-BID daily cap (6/day): skipping live K-BID sweep outside morning window; preserving active lots.")

    # 5. Crawler-friendly MN commercial & estate auction houses (BidWrangler JSON API, robots.txt allowed)
    bidwrangler_houses = [
        ("bid.bid-2-buy.com", "Bid-2-Buy", 15.0, 6),
        ("bid.auctionmasters.com", "AuctionMasters", 15.0, 5),
        ("bid.hansenauctiongroup.com", "Hansen Auctions MN", 15.0, 5),
        ("bid.do-bid.com", "Do-Bid MN", 10.0, 4),
        ("bid.mnauction.com", "MNauction", 10.0, 3),
        ("gravesonlineauctions.bidwrangler.com", "Graves Auctions MN", 10.0, 3),
        ("southernmnauctions.bidwrangler.com", "Southern MN Auctions", 14.0, 3),
    ]
    for bw_host, bw_platform, bw_bp, bw_limit in bidwrangler_houses:
        auction_deals.extend(
            fetch_bidwrangler_api_auctions(
                bw_host,
                platform=bw_platform,
                default_bp=bw_bp,
                now_utc=now_utc,
                limit=bw_limit,
            )
        )

    # Deduplicate by URL across all auction sources
    deduped_auctions: List[Dict] = []
    seen_urls = set()
    for d in auction_deals:
        u = d.get("url", "")
        if u and u in seen_urls:
            continue
        if u:
            seen_urls.add(u)
        d["metro"] = "twincities"
        deduped_auctions.append(d)

    # Deep-scan K-BID (max 1 page) & all BidWrangler MN catalogs (up to 4 pages, top 10 diverse gems)
    total_gems = 0
    gem_titles: List[str] = []
    kept_auctions: List[Dict] = []
    for d in deduped_auctions:
        if not d.get("isCatalog"):
            kept_auctions.append(d)
            continue
        u = str(d.get("url") or "")
        gems: List[Dict] = []
        if "k-bid.com/auction/" in u:
            gems = scan_kbid_catalog_gems(u, max_pages=1, max_gems=8)
        elif "/auctions/detail/bw" in u or "/ui/auctions/" in u:
            gems = scan_bidwrangler_catalog_gems(u, max_pages=4, max_gems=10)
        if gems:
            d["gems"] = gems
            if not d.get("image"):
                cover = next((g.get("image") for g in gems if g.get("image")), "")
                if cover:
                    d["image"] = cover
            d["note"] = f"{len(gems)} worth-chasing lot{'s' if len(gems) != 1 else ''} found inside ({d['bp']:.0f}% BP)"
            total_gems += len(gems)
            gem_titles.extend(g["name"] for g in gems)
        if gems or is_appealing_empty_catalog(d.get("name", "")):
            kept_auctions.append(d)
    deduped_auctions = kept_auctions

    # Per-source stale fallback: if a platform temporarily 403s/returns 0 lots, preserve still-active non-junk prev lots + gems
    now_cst_str = (now_utc - timedelta(hours=6)).strftime("%Y-%m-%d %H:%M")
    live_platforms = {d.get("platform") for d in deduped_auctions if d.get("platform")}
    for prev_d in prev_deals:
        plat = prev_d.get("platform")
        if not plat or plat in live_platforms or plat == "Craigslist":
            continue
        pname = str(prev_d.get("name") or "")
        if prev_d.get("isCatalog"):
            if CATALOG_SKIP_KEYWORDS.search(pname):
                continue
            if not prev_d.get("gems") and not is_appealing_empty_catalog(pname):
                continue
        else:
            if BULKY_KEYWORDS.search(pname):
                continue
        dl = str(prev_d.get("deadline") or "")
        if dl and dl >= now_cst_str:
            u = prev_d.get("url", "")
            if u and u in seen_urls:
                continue
            if u:
                seen_urls.add(u)
            prev_copy = dict(prev_d, metro="twincities")
            deduped_auctions.append(prev_copy)
            if prev_copy.get("gems"):
                total_gems += len(prev_copy["gems"])
                gem_titles.extend(g.get("name", "") for g in prev_copy["gems"] if isinstance(g, dict))

    trending_queries = build_trending_queries(
        [d["name"] for d in deduped_auctions] + gem_titles, now_utc
    )
    cl_deals = [dict(x, metro="twincities") for x in fetch_craigslist_rss([t["q"] for t in trending_queries])]
    all_deals = deduped_auctions + cl_deals
    raw_sources_summary = dict(Counter(d["platform"] for d in all_deals))
    health = evaluate_source_health(raw_sources_summary, prev_summary)

    # Stale-feed protection: never overwrite a populated feed with 0 deals during a transient network outage
    if not all_deals and prev_deals:
        print("[warn] All live sources returned 0 deals — preserving previous deals.json snapshot")
        all_deals = [dict(x, metro="twincities") for x in prev_deals]
        sources_summary = prev_summary or dict(Counter(d.get("platform", "Unknown") for d in all_deals))
    else:
        sources_summary = raw_sources_summary

    payload = {
        "tier": "pro",
        "metro": "twincities",
        "updated_at": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(all_deals),
        "sources_summary": sources_summary,
        "health": health,
        "trending_queries": trending_queries,
        "deals": all_deals,
    }
    free_payload = build_free_tier_payload(payload)
    free_payload["metro"] = "twincities"
    pushed_pro = push_pro_feed_to_supabase(payload, feed_id="twincities_pro")
    # When Supabase Pro feed push succeeds, keep public GitHub Pages deals.json redacted to Free tier
    # so locked Pro catalog gems cannot be scraped from the public repo URL.
    public_deals_payload = free_payload if pushed_pro else payload
    out.write_text(json.dumps(public_deals_payload, indent=2), encoding="utf-8")
    out_free.write_text(json.dumps(free_payload, indent=2), encoding="utf-8")
    print(
        f"Wrote Twin Cities: {len(all_deals)} deals ({sources_summary}), {total_gems} catalog gems & "
        f"{len(trending_queries)} trending queries [health={health['status']}, public_tier={public_deals_payload.get('tier')}]"
    )

    # 6. Build, write & push the other 4 regional Metros (Chicago, Milwaukee, Des Moines, Duluth)
    metro_payloads: Dict[str, Dict] = {"twincities": payload}
    for m_key, m_spec in REGIONAL_METRO_SPECS.items():
        prev_m = fetch_pro_feed_from_supabase(feed_id=f"{m_key}_pro")
        m_payload, m_gems = build_regional_metro_payload(
            m_key, m_spec, now_utc, trending_queries, prev_payload=prev_m
        )
        metro_payloads[m_key] = m_payload
        m_free = build_free_tier_payload(m_payload)
        m_free["metro"] = m_key
        (feeds_dir / f"{m_key}_free.json").write_text(json.dumps(m_free, indent=2), encoding="utf-8")
        push_pro_feed_to_supabase(m_payload, feed_id=f"{m_key}_pro")
        print(
            f"Wrote {m_spec['label']} ({m_key}): {m_payload['count']} deals ({m_payload['sources_summary']}), {m_gems} catalog gems"
        )

    # 7. Dispatch personalized per-user Pro BOLO push alerts across all 5 metros
    dispatch_pro_user_bolo_alerts(metro_payloads)

    if health["status"] != "ok":
        print(f"[health-warn] {health['warnings']}")
        send_health_alert(health)

    alerts = find_alertable_deals(all_deals, prev_ids, now_utc)
    send_alerts(alerts)


if __name__ == "__main__":
    main()
