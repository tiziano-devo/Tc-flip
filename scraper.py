#!/usr/bin/env python3
"""TC Flip Scout v2 — Multi-platform surplus scraper & feed merger.

Stdlib-only Python 3.11+ script designed for GitHub Actions (twice daily) and
reusable inside a future Cloudflare Worker / Python API.

Targets:
  - GovDeals (Minnesota local + USPS shippable)
  - MNBid (0% buyer's premium)
  - Public Surplus (Twin Cities schools/municipalities)
  - K-BID (Minnesota business liquidations / hand tools)
"""

from __future__ import annotations

import argparse
import html
import json
import logging
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

LOG = logging.getLogger("tc_flip_scout.scraper")

SCHEMA_VERSION = "2.0"
BUDGET_CAP = 5000.0
USER_AGENT = "TCFlipScout/2.0 (+https://github.com/your-org/tc-flip-scout)"
HTTP_TIMEOUT = 15

# Strict Saint Paul / Twin Cities logistics exclusion rules
EXCLUDED_KEYWORDS = (
    "vehicle",
    "truck",
    "pickup",
    "sedan",
    "suv",
    "van ",
    "bus ",
    "forklift",
    "trailer",
    "tractor",
    "snowmobile",
    "atv ",
    "utv ",
    "boat",
    "pallet of",
    "full pallet",
    "ltl freight",
    "freight only",
    "heavy machinery",
    "excavator",
    "skid steer",
    "backhoe",
    "mower deck",
    "zero turn",
    "desk ",
    "cubicle",
    "conference table",
    "filing cabinet",
    "sofa",
    "couch",
    "office chair lot",
    "bleacher",
    "flooring pallet",
)

# Keywords indicating strong trunk-friendly / shippable fit
PREFERRED_KEYWORDS = (
    "toner",
    "cartridge",
    "imaging drum",
    "iridium",
    "satellite",
    "drone",
    "matrice",
    "autel",
    "phantom",
    "thermostat",
    "whelen",
    "cantrol",
    "switch",
    "router",
    "server",
    "dock",
    "camera",
    "lens",
    "snap-on",
    "mac tools",
    "oscilloscope",
    "analyzer",
    "medical",
    "lab ",
)

REQUIRED_LOT_FIELDS = (
    "id",
    "lotNumber",
    "platform",
    "title",
    "currentBid",
    "prev_bid",
    "bid_delta",
    "sourceUrl",
    "url_verified",
    "closed",
)


def is_allowed_lot(
    title: str,
    notes: str = "",
    current_bid: float | int | None = 0,
    budget_cap: float = BUDGET_CAP,
) -> tuple[bool, str]:
    """Apply strict Saint Paul/Twin Cities logistics & budget filters.

    Returns (allowed, reason).
    """
    price = float(current_bid or 0)
    if price >= budget_cap:
        return False, f"exceeds ${budget_cap:,.0f} budget cap"

    hay = f" {title} {notes} ".lower()

    # Check explicit carve-out: e.g. tool auctions that mention "skip snowmobiles/ATV"
    if "small tools only" in hay or "skip snowmobiles" in hay:
        return True, "car-trunk tool carve-out"

    for kw in EXCLUDED_KEYWORDS:
        if kw in hay:
            return False, f"excluded bulky/freight keyword: {kw.strip()}"

    return True, "ok"


def build_govdeals_asset_url(lot_id: str) -> tuple[str, bool]:
    """Build a direct GovDeals asset URL from '<seller>-<lot>'.

    Returns (url, is_direct). Never fabricates an asset URL for bulk/malformed IDs.
    """
    raw = (lot_id or "").strip()
    m = re.fullmatch(r"(\d+)-(\d+)", raw)
    if m:
        seller_id, asset_id = m.group(1), m.group(2)
        return f"https://www.govdeals.com/en/asset/{asset_id}/{seller_id}", True

    if raw.lower().endswith("-bulk") and re.match(r"^\d+-", raw):
        seller_id = raw.split("-", 1)[0]
        return f"https://www.govdeals.com/en/search?seller={seller_id}", False

    return "https://www.govdeals.com/en/minnesota", False


def build_ebay_sold_url(query: str) -> str:
    """Build an eBay Sold & Completed comp URL sorted by Price + Shipping: lowest first (_sop=15)."""
    q = urllib.parse.quote_plus((query or "").strip())
    return f"https://www.ebay.com/sch/i.html?_nkw={q}&LH_Sold=1&LH_Complete=1&_sop=15"



def detect_lock_risk(title: str, notes: str = "") -> bool:
    """Flag Apple/cloud-locked or laptop lots needing iCloud/MDM/BIOS lock verification."""
    hay = f" {title} {notes} ".lower()
    return any(
        kw in hay
        for kw in (
            "macbook",
            "iphone",
            "ipad",
            "imac",
            "apple ",
            "icloud",
            "mdm",
            "activation lock",
            "bios lock",
            "elitebook",
            "latitude",
            "precision",
            "thinkpad",
            "surface",
        )
    )


def detect_risk_warning(title: str, notes: str = "") -> str | None:
    """Return a concise risk warning string for high-risk categories (cloud-lock, perfumes, watches)."""
    hay = f" {title} {notes} ".lower()
    if any(kw in hay for kw in ("perfume", "fragrance", "cologne", "eau de")):
        return "Perfume/fragrance risk: verify seal, authenticity & hazmat shipping."
    if any(kw in hay for kw in ("rolex", "omega", "tag heuer", "designer watch", "cartier", "breitling")):
        return "Designer watch risk: counterfeit exposure — verify provenance & serial."
    if detect_lock_risk(title, notes):
        return "Verify iCloud/MDM/BIOS lock status before bidding."
    return None


def detect_weekday_pickup(location: str = "", shipping_method: str = "", notes: str = "") -> bool:
    """Flag local pickup / weekday business-day pickup auctions that filter out casual bidders."""
    hay = f" {location} {shipping_method} {notes} ".lower()
    is_local = (
        "local pickup" in hay
        or "pickup only" in hay
        or "bus. days" in hay
        or "business days" in hay
        or "mn (" in hay
        or "minnesota" in hay
    )
    is_ship_only = (
        "free shipping" in hay
        or "shipping available" in hay
        or "seller will ship" in hay
        or "small parcel" in hay
    ) and "local pickup" not in hay
    return is_local and not is_ship_only


def estimate_time_flag(title: str, notes: str = "", shipping_method: str = "") -> str:
    """Classify lot speed/effort: 'Fast Ship' vs '20m+ Check'."""
    hay = f" {title} {notes} {shipping_method} ".lower()
    if any(
        kw in hay
        for kw in (
            "bulk",
            "assorted",
            "various",
            "34 lots",
            "16 electronics",
            "17 new",
            "pdf",
            "damaged",
            "as-is",
            "untested",
            "verify exact",
            "confirm ",
            "unindexed",
        )
    ):
        return "20m+ Check"
    return "Fast Ship"

def _http_get(url: str, timeout: int = HTTP_TIMEOUT) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _extract_govdeals_cards(page_html: str, default_stream: str, default_bp: float) -> list[dict[str, Any]]:
    """Best-effort HTML extractor for GovDeals listing snippets.

    Extracts Lot#: <seller>-<asset>, nearby USD price, and title text.
    """
    lots: list[dict[str, Any]] = []
    seen: set[str] = set()
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", page_html))
    cleaned = re.sub(r"\s+", " ", cleaned)

    for m in re.finditer(r"Lot#?:?\s*(\d{4,6}-\d{1,6})", cleaned):
        lot_id = m.group(1)
        if lot_id in seen:
            continue
        seen.add(lot_id)

        start = max(0, m.start() - 180)
        end = min(len(cleaned), m.end() + 180)
        window = cleaned[start:end]

        price_m = re.search(r"(?:USD|\$)\s*([0-9][0-9,]*(?:\.\d{2})?)", window)
        current_bid = float(price_m.group(1).replace(",", "")) if price_m else 0.0

        # Heuristic title from preceding snippet
        pre = cleaned[max(0, m.start() - 140) : m.start()].strip(" .|-:")
        title = pre[-90:].strip() if pre else f"GovDeals Lot {lot_id}"

        allowed, _ = is_allowed_lot(title, "", current_bid)
        if not allowed:
            continue

        url, is_direct = build_govdeals_asset_url(lot_id)
        lots.append(
            {
                "id": lot_id,
                "lotNumber": lot_id,
                "stream": default_stream,
                "platform": "GovDeals (USPS)" if default_bp == 10.0 else "GovDeals",
                "title": title,
                "location": "Minnesota" if default_stream == "Local Pickup" else "Out-of-State (USPS)",
                "shippingMethod": "Local Pickup" if default_stream == "Local Pickup" else "Small Parcel",
                "currentBid": current_bid,
                "bpPct": default_bp,
                "taxPct": 8.0,
                "inboundShip": 0.0 if default_stream == "Local Pickup" else 35.0,
                "sourceUrl": url,
                "url_verified": "direct" if is_direct else "unindexed",
                "urlBadge": "Direct GovDeals" if is_direct else "Seller Page (Unindexed)",
                "closed": False,
            }
        )
    return lots


def fetch_govdeals_mn(fetcher: Callable[[str], str] = _http_get) -> list[dict[str, Any]]:
    body = fetcher("https://www.govdeals.com/en/minnesota")
    return _extract_govdeals_cards(body, default_stream="Local Pickup", default_bp=12.5)


def fetch_govdeals_usps(fetcher: Callable[[str], str] = _http_get) -> list[dict[str, Any]]:
    body = fetcher("https://www.govdeals.com/en/unitedstatespostalservice")
    return _extract_govdeals_cards(body, default_stream="Shippable", default_bp=10.0)


def fetch_mnbid(fetcher: Callable[[str], str] = _http_get) -> list[dict[str, Any]]:
    body = fetcher("https://mnbid.mn.gov/")
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lots: list[dict[str, Any]] = []
    for m in re.finditer(r"(?:Auction|Item)\s*#?\s*(\d{4,8})", cleaned):
        aid = m.group(1)
        window = cleaned[max(0, m.start() - 100) : min(len(cleaned), m.end() + 140)]
        title = re.sub(r"\s+", " ", window)[:90].strip()
        if not any(kw in title.lower() for kw in PREFERRED_KEYWORDS):
            continue
        allowed, _ = is_allowed_lot(title, "", 0.0)
        if not allowed:
            continue
        lots.append(
            {
                "id": f"MNBID-{aid}",
                "lotNumber": f"MNBID-{aid}",
                "stream": "MN Multi-Platform",
                "platform": "MNBid",
                "title": title,
                "location": "Minnesota",
                "shippingMethod": "Local Pickup",
                "currentBid": 0.0,
                "bpPct": 0.0,
                "taxPct": 8.0,
                "inboundShip": 0.0,
                "sourceUrl": f"https://mnbid.mn.gov/auction/{aid}",
                "url_verified": "direct",
                "urlBadge": "Direct MNBid",
                "closed": False,
            }
        )
    return lots


def fetch_public_surplus(fetcher: Callable[[str], str] = _http_get) -> list[dict[str, Any]]:
    url = "https://www.publicsurplus.com/sms/mn,mn/browse/home"
    body = fetcher(url)
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lots: list[dict[str, Any]] = []
    for m in re.finditer(r"auc=(\d{5,9})", body):
        aid = m.group(1)
        idx = min(m.start(), len(cleaned) - 1)
        window = cleaned[max(0, idx - 80) : min(len(cleaned), idx + 120)]
        title = re.sub(r"\s+", " ", window)[:90].strip()
        if not any(kw in title.lower() for kw in PREFERRED_KEYWORDS):
            continue
        allowed, _ = is_allowed_lot(title, "", 0.0)
        if not allowed:
            continue
        lots.append(
            {
                "id": f"PS-{aid}",
                "lotNumber": f"PS-{aid}",
                "stream": "MN Multi-Platform",
                "platform": "Public Surplus",
                "title": title,
                "location": "Twin Cities, MN",
                "shippingMethod": "Local Pickup",
                "currentBid": 0.0,
                "bpPct": 7.0,
                "taxPct": 8.0,
                "inboundShip": 0.0,
                "sourceUrl": f"https://www.publicsurplus.com/sms/auction/view?auc={aid}",
                "url_verified": "direct",
                "urlBadge": "Direct Public Surplus",
                "closed": False,
            }
        )
    return lots


def fetch_kbid(fetcher: Callable[[str], str] = _http_get) -> list[dict[str, Any]]:
    body = fetcher("https://www.k-bid.com/auction/list")
    lots: list[dict[str, Any]] = []
    seen: set[str] = set()
    for m in re.finditer(r"/auction/(\d{4,7})", body):
        aid = m.group(1)
        if aid in seen:
            continue
        seen.add(aid)
        snippet = html.unescape(re.sub(r"<[^>]+>", " ", body[max(0, m.start() - 120) : m.end() + 220]))
        snippet = re.sub(r"\s+", " ", snippet).strip()
        if not any(kw in snippet.lower() for kw in PREFERRED_KEYWORDS):
            continue
        allowed, _ = is_allowed_lot(snippet, "", 0.0)
        if not allowed:
            continue
        lots.append(
            {
                "id": f"KBID-{aid}",
                "lotNumber": f"KBID-{aid}",
                "stream": "MN Multi-Platform",
                "platform": "K-BID",
                "title": snippet[:95],
                "location": "Minnesota",
                "shippingMethod": "Local Pickup",
                "currentBid": 0.0,
                "bpPct": 12.0,
                "taxPct": 8.0,
                "inboundShip": 0.0,
                "sourceUrl": f"https://www.k-bid.com/index.php/auction/{aid}",
                "url_verified": "direct",
                "urlBadge": "Direct K-BID",
                "closed": False,
            }
        )
    return lots


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def merge_lots(
    prev_lots: list[dict[str, Any]],
    fresh_lots: list[dict[str, Any]],
    now: datetime | None = None,
    mark_missing_closed: bool = False,
) -> list[dict[str, Any]]:
    """Merge freshly scraped lots into prior lots without losing history.

    - Tracks ``prev_bid`` and ``bid_delta`` when ``currentBid`` changes.
    - Preserves curated fields (maxBid, estResale, estFees, notes, comps) from prev.
    - Marks lots past their ``deadlineISO`` (or missing when requested) as ``closed=True``.
    """
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    by_id: dict[str, dict[str, Any]] = {}
    for prev in prev_lots:
        lot_copy = dict(prev)
        lot_copy.setdefault("prev_bid", lot_copy.get("currentBid", 0))
        lot_copy.setdefault("bid_delta", 0)
        lot_copy.setdefault("closed", False)
        by_id[str(lot_copy["id"])] = lot_copy

    fresh_ids: set[str] = set()
    for fresh in fresh_lots:
        fid = str(fresh["id"])
        fresh_ids.add(fid)

        if fid in by_id:
            existing = by_id[fid]
            old_bid = float(existing.get("currentBid") or 0)
            new_bid = float(fresh.get("currentBid") if fresh.get("currentBid") is not None else old_bid)
            if new_bid != old_bid:
                existing["prev_bid"] = old_bid
                existing["bid_delta"] = round(new_bid - old_bid, 2)
                existing["currentBid"] = new_bid
            else:
                existing.setdefault("prev_bid", old_bid)
                existing.setdefault("bid_delta", 0)

            # Upgrade unindexed/generic URL only if fresh provides a verified direct URL
            if fresh.get("url_verified") == "direct" and existing.get("url_verified") != "direct":
                existing["sourceUrl"] = fresh["sourceUrl"]
                existing["url_verified"] = "direct"
                existing["urlBadge"] = fresh.get("urlBadge", "Direct Link")

            if fresh.get("closed"):
                existing["closed"] = True
                existing["sheetStatus"] = "CLOSED"
        else:
            new_entry = dict(fresh)
            cur = float(new_entry.get("currentBid") or 0)
            new_entry.setdefault("prev_bid", cur)
            new_entry.setdefault("bid_delta", 0)
            new_entry.setdefault("maxBid", round(cur * 1.25, 2) if cur > 0 else 100.0)
            new_entry.setdefault("estResale", round(cur * 2.0, 2) if cur > 0 else 250.0)
            new_entry.setdefault("estFees", 40.0)
            new_entry.setdefault("comp_low", None)
            new_entry.setdefault("comp_median", new_entry.get("estResale"))
            new_entry.setdefault("comp_high", None)
            new_entry.setdefault("comp_source", "Auto-scraped")
            new_entry.setdefault("notes", "")
            new_entry.setdefault("closed", False)
            new_entry.setdefault("sheetStatus", "Active")
            by_id[fid] = new_entry

    # Mark expired or missing lots as closed rather than deleting them
    for fid, lot in by_id.items():
        dl = _parse_iso(lot.get("deadlineISO"))
        if dl and dl <= ref_now:
            lot["closed"] = True
            lot["sheetStatus"] = "CLOSED"
        elif mark_missing_closed and fid not in fresh_ids:
            lot["closed"] = True
            lot["sheetStatus"] = "CLOSED"

    # Ensure risk/speed classification fields exist on every lot
    for lot in by_id.values():
        t = lot.get("title", "")
        n = lot.get("notes", "")
        loc = lot.get("location", "")
        ship = lot.get("shippingMethod", "")
        lot["lockRisk"] = detect_lock_risk(t, n)
        warn = detect_risk_warning(t, n)
        if warn:
            lot["riskWarning"] = warn
        lot["weekdayPickup"] = detect_weekday_pickup(loc, ship, n)
        lot["timeCheck"] = estimate_time_flag(t, n, ship)

    # Sort: open lots first by deadline ascending, closed lots after
    def sort_key(item: dict[str, Any]) -> tuple[int, str]:
        closed_rank = 1 if item.get("closed") else 0
        dl_str = item.get("deadlineISO") or "9999-12-31T23:59:59+00:00"
        return (closed_rank, dl_str)

    return sorted(by_id.values(), key=sort_key)


def validate_feed(feed: dict[str, Any]) -> list[str]:
    """Validate feed schema and return a list of error strings (empty = valid)."""
    errors: list[str] = []
    for top in ("schema_version", "updated_at", "sources", "lots"):
        if top not in feed:
            errors.append(f"missing top-level key: {top}")
    if not isinstance(feed.get("lots"), list):
        errors.append("lots must be a list")
        return errors

    for idx, lot in enumerate(feed["lots"]):
        if not isinstance(lot, dict):
            errors.append(f"lot[{idx}] is not a dict")
            continue
        for req in REQUIRED_LOT_FIELDS:
            if req not in lot:
                errors.append(f"lot[{idx}] ({lot.get('id', '?')}) missing field: {req}")
    return errors


def load_previous_feed(deals_path: Path) -> dict[str, Any]:
    if not deals_path.exists():
        return {"schema_version": SCHEMA_VERSION, "updated_at": None, "sources": {}, "lots": []}
    return json.loads(deals_path.read_text(encoding="utf-8"))


def run_scrape(
    deals_path: Path,
    now: datetime | None = None,
    platform_fetchers: dict[str, Callable[[], list[dict[str, Any]]]] | None = None,
) -> dict[str, Any]:
    """Run all platform fetchers with isolated error handling and merge into deals.json."""
    ref_now = now or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    prev_feed = load_previous_feed(deals_path)
    prev_lots = prev_feed.get("lots", [])

    fetchers = platform_fetchers or {
        "govdeals_mn": fetch_govdeals_mn,
        "govdeals_usps": fetch_govdeals_usps,
        "mnbid": fetch_mnbid,
        "public_surplus": fetch_public_surplus,
        "kbid": fetch_kbid,
    }

    sources_status: dict[str, dict[str, Any]] = {}
    fresh_lots: list[dict[str, Any]] = []

    for name, fn in fetchers.items():
        try:
            items = fn()
            fresh_lots.extend(items)
            sources_status[name] = {"status": "ok", "count": len(items), "error": None}
        except Exception as exc:  # noqa: BLE001 — isolate per-platform failures
            LOG.warning("Source %s failed: %s", name, exc)
            sources_status[name] = {"status": "error", "count": 0, "error": str(exc)[:200]}

    merged = merge_lots(prev_lots, fresh_lots, now=ref_now, mark_missing_closed=False)
    feed = {
        "schema_version": SCHEMA_VERSION,
        "updated_at": ref_now.isoformat(),
        "sources": sources_status,
        "lots": merged,
    }
    return feed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh TC Flip Scout v2 deals.json")
    parser.add_argument("--deals", type=Path, default=Path("deals.json"), help="Path to deals.json")
    parser.add_argument("--dry-run", action="store_true", help="Do not write deals.json")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    feed = run_scrape(args.deals)
    errors = validate_feed(feed)
    if errors:
        LOG.error("Feed validation failed: %s", errors)
        return 1

    if not args.dry_run:
        args.deals.write_text(json.dumps(feed, indent=2) + "\n", encoding="utf-8")
        LOG.info("Wrote %d lots to %s", len(feed["lots"]), args.deals)
    else:
        LOG.info("Dry run complete: %d lots validated", len(feed["lots"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
