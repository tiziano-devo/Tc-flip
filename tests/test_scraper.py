"""Offline unit tests for Twin Cities Flip Scout scraper.py parsers, filters & alerts."""
from datetime import datetime, timezone
import os
import unittest
from unittest import mock

from bs4 import BeautifulSoup

import scraper


class TestScraperDomainRules(unittest.TestCase):
    def test_bulky_keywords_filter(self):
        # Must reject vehicles, furniture, pallets, and real estate
        for bad in [
            "2018 Ford F-150 Pickup Truck 145,000 mi",
            "Lot of 4 Pallets of Office Desks and Chairs",
            "Tax Forfeiture Real Estate Parcel - Ramsey County",
            "Commercial Refrigerator and Industrial Mixer",
        ]:
            self.assertIsNotNone(scraper.BULKY_KEYWORDS.search(bad), f"Should reject: {bad}")

        # Must allow trunk-friendly high-value electronics & tools
        for good in [
            "DJI Mavic 3T Thermal Drone",
            "Fluke 87V Industrial Multimeter",
            "Sonos Amp Wireless Audio Amplifier",
            "Bose SoundLink Color Bluetooth Speaker",
            "Getac F110 Rugged Tablet",
        ]:
            self.assertIsNone(scraper.BULKY_KEYWORDS.search(good), f"Should keep: {good}")

    def test_resolve_bp_rates(self):
        self.assertEqual(scraper.resolve_bp("GovDeals", "Getac F110 Rugged Tablet", 12.5), 13.5)
        self.assertEqual(scraper.resolve_bp("GovDeals", "USPS Lot of 5 Iridium Phones", 12.5), 10.0)
        self.assertEqual(scraper.resolve_bp("GovDeals", "DJI Mavic 3T Thermal Drone", 12.5), 12.5)
        self.assertEqual(scraper.resolve_bp("MNBid", "Cisco Catalyst Switch", 0.0), 0.0)
        self.assertEqual(scraper.resolve_bp("Public Surplus", "Nikon Camera", 7.0), 7.0)

    def test_parse_auction_card_price_isolation(self):
        html = """
        <div class="grid">
          <a href="/auction/lot-1">
            <h3>Fluke 87V Multimeter</h3>
            <span>$145.00</span>
            <span>Electronics</span>
            <span>Plymouth, MN</span>
            <span>12 bids</span>
          </a>
          <a href="/auction/lot-2">
            <h3>Cisco Switch 2960</h3>
            <span>$60.00</span>
            <span>IT Equipment</span>
            <span>Saint Paul, MN</span>
            <span>3 bids</span>
          </a>
        </div>
        """
        soup = BeautifulSoup(html, "html.parser")
        links = soup.find_all("a", href=True)
        t1, b1, cat1, loc1, bids1 = scraper.parse_auction_card(links[0])
        t2, b2, cat2, loc2, bids2 = scraper.parse_auction_card(links[1])

        self.assertEqual(t1, "Fluke 87V Multimeter")
        self.assertEqual(b1, 145.0)
        self.assertEqual(loc1, "Plymouth, MN")
        self.assertEqual(bids1, "12 bids")

        self.assertEqual(t2, "Cisco Switch 2960")
        self.assertEqual(b2, 60.0)
        self.assertEqual(loc2, "Saint Paul, MN")
        self.assertEqual(bids2, "3 bids")

    def test_kbid_and_bidwrangler_close_rollover(self):
        kbid_dl, kbid_lbl = scraper.parse_kbid_close("Closes 01/04/2027 07:00 pm")
        self.assertEqual(kbid_dl, "2027-01-04 19:00")
        self.assertIn("Jan 4", kbid_lbl)

        now_dec = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)
        bw_dl, bw_lbl = scraper.parse_bidwrangler_close("Jan 3 @ 6:30pm CST (End)", now_dec)
        self.assertEqual(bw_dl, "2027-01-03 18:30")
        self.assertIn("Jan 3", bw_lbl)

    def test_mine_market_signals_and_alerts(self):
        titles = [
            "DJI Mavic 3T Thermal Drone",
            "Bose Wave Music System III",
            "Sonos Play:1 Wireless Speaker",
            "Random Unbranded Cable Box",
        ]
        signals = scraper.mine_market_signals(titles)
        labels = [lbl for lbl, _ in signals]
        self.assertIn("dji drone", labels)
        self.assertIn("bose speaker", labels)
        self.assertIn("sonos", labels)

        now_utc = datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc)  # 12:00 PM CST
        deals = [
            {
                "id": "SGW-1001",
                "name": "Bose Wave Radio Tested",
                "platform": "ShopGoodwill MN",
                "bid": 45.0,
                "deadline": "2026-12-25 18:00",
                "deadlineLabel": "Dec 25 · 6:00 PM CST",
                "url": "https://shopgoodwill.com/item/1001",
            },
            {
                "id": "SGW-1002",
                "name": "Garmin Fenix Watch",
                "platform": "ShopGoodwill MN",
                "bid": 55.0,
                "deadline": "2026-12-22 15:00",  # 3 hours from 12:00 PM CST
                "deadlineLabel": "Dec 22 · 3:00 PM CST",
                "url": "https://shopgoodwill.com/item/1002",
            },
            {
                "id": "KBID-9999",
                "name": "Sonos Catalog Sale",
                "platform": "K-BID",
                "isCatalog": True,
                "bid": 0.0,
                "deadline": "2026-12-22 14:00",
                "deadlineLabel": "Dec 22 · 2:00 PM CST",
                "url": "https://www.k-bid.com/auction/9999",
            },
        ]
        # SGW-1002 is already in prev_ids, but closing in <6h -> still alerted as CLOSING <6h
        # SGW-1001 is brand new high-signal -> alerted as NEW BOSE SPEAKER
        # KBID-9999 is catalog -> skipped
        alerts = scraper.find_alertable_deals(deals, prev_ids={"SGW-1002"}, now_utc=now_utc)
        reasons = {d["id"]: r for r, d in alerts}
        self.assertEqual(reasons.get("SGW-1001"), "NEW BOSE SPEAKER")
        self.assertEqual(reasons.get("SGW-1002"), "CLOSING <6h")
        self.assertNotIn("KBID-9999", reasons)

        msg = scraper.format_alert_message(alerts)
        self.assertIn("https://sunflip.app/", msg)
        self.assertIn("Bose Wave Radio Tested", msg)

    def test_parse_kbid_catalog_gems(self):
        html = """
        <div class="catalog">
          <div class="lot-card">
            <a href="/auction/68060/item/2SK?offset=2">VisualSonics 55 MHz Transducer, MS550D</a>
            <a href="/auction/68060/item/2SK?offset=2">Lot: 2SK</a>
            <span>Current Bid: $25.00</span>
          </div>
          <div class="lot-card">
            <a href="/auction/68060/item/3SK?offset=3">Oak Office Desk and Chair Set</a>
            <span>Current Bid: $10.00</span>
          </div>
          <div class="lot-card">
            <a href="/auction/68060/item/4SK?offset=4">Digital Torque Wrench 1/2 Drive</a>
            <span>Current Bid: $31.00</span>
          </div>
        </div>
        """
        gems = scraper.parse_kbid_catalog_gems(html, "https://www.k-bid.com/auction/68060")
        self.assertEqual(len(gems), 2)
        self.assertEqual(gems[0]["lot"], "2SK")
        self.assertEqual(gems[0]["bid"], 25.0)
        self.assertEqual(gems[0]["tag"], "lab / scientific")
        self.assertEqual(gems[0]["url"], "https://www.k-bid.com/auction/68060/item/2SK")
        self.assertEqual(gems[1]["lot"], "4SK")
        self.assertEqual(gems[1]["tag"], "pro tool")

    def test_parse_kbid_catalog_gems_sibling_bid(self):
        # Mirrors real K-BID markup where Current Bid sits in a sibling block after the title/lot container
        html = """
        <div class="list-wrap">
          <div class="title-block">
            <a href="/auction/68115/item/646?offset=1">Digital Torque Wrench 1/2 Drive</a>
            <a href="/auction/68115/item/646?offset=1">Lot: 646</a>
          </div>
          <div class="bid-block">
            <span>Current Bid:</span> <span>$31.00</span>
            <span>Next Required Bid:</span> <span>$32.00</span>
          </div>
          <div class="title-block">
            <a href="/auction/68115/item/664?offset=2">T-SUN 16" Fan Compatible with Dewalt 20V</a>
            <a href="/auction/68115/item/664?offset=2">Lot: 664</a>
          </div>
          <div class="bid-block">
            <span>Current Bid:</span> <span>$14.50</span>
          </div>
        </div>
        """
        gems = scraper.parse_kbid_catalog_gems(html, "https://www.k-bid.com/auction/68115")
        self.assertEqual(len(gems), 2)
        self.assertEqual(gems[0]["bid"], 31.0)
        self.assertEqual(gems[1]["bid"], 14.5)

    def test_robots_txt_enforcement(self):
        rp = scraper.parse_robots_text("User-agent: *\nDisallow: /private/\nAllow: /auction/\n")
        self.assertFalse(rp.can_fetch(scraper.USER_AGENT, "https://example.com/private/lot"))
        self.assertTrue(rp.can_fetch(scraper.USER_AGENT, "https://example.com/auction/123"))

    def test_evaluate_source_health(self):
        ok = scraper.evaluate_source_health(
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 5, "AuctionMasters": 4, "GovDeals": 5},
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 5, "AuctionMasters": 4, "GovDeals": 4},
        )
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(ok["dead_sources"], [])

        core_dead = scraper.evaluate_source_health(
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 0, "AuctionMasters": 4},
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 5, "AuctionMasters": 4},
        )
        self.assertEqual(core_dead["status"], "degraded")
        self.assertIn("Bid-2-Buy", core_dead["dead_sources"])

        prev_dead = scraper.evaluate_source_health(
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 5, "AuctionMasters": 4, "Do-Bid MN": 0},
            {"ShopGoodwill MN": 10, "Bid-2-Buy": 5, "AuctionMasters": 4, "Do-Bid MN": 3},
        )
        self.assertEqual(prev_dead["status"], "degraded")
        self.assertIn("Do-Bid MN", prev_dead["dead_sources"])

    def test_build_free_tier_payload(self):
        full = {
            "updated_at": "2026-12-26 00:00 UTC",
            "count": 1,
            "sources_summary": {"K-BID": 1},
            "trending_queries": [{"q": f"kw{i}"} for i in range(12)],
            "deals": [
                {
                    "id": "cat-1",
                    "name": "Test Catalog",
                    "gems": [
                        {"lot": "1", "name": "Fluke 87V", "bid": 25},
                        {"lot": "2", "name": "Bose Wave", "bid": 15},
                        {"lot": "3", "name": "Nikon Lens", "bid": 40},
                    ],
                }
            ],
        }
        free = scraper.build_free_tier_payload(full)
        self.assertEqual(free["tier"], "free")
        self.assertEqual(len(free["deals"][0]["gems"]), 1)
        self.assertEqual(free["deals"][0]["lockedGemsCount"], 2)
        self.assertEqual(len(free["trending_queries"]), 8)
        # Ensure original full payload was not mutated
        self.assertEqual(len(full["deals"][0]["gems"]), 3)

    def test_push_pro_feed_to_supabase_sanitizes_and_supports_sb_secret(self):
        captured = {}

        class FakeResp:
            ok = True
            status_code = 201
            text = ""

        def fake_post(url, json=None, headers=None, timeout=None):
            captured["url"] = url
            captured["headers"] = headers
            return FakeResp()

        with mock.patch.dict(
            os.environ,
            {
                "SUPABASE_URL": " https://example.supabase.co/\n",
                "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_abc\r\n123 ",
            },
            clear=False,
        ), mock.patch.object(scraper.requests, "post", side_effect=fake_post):
            ok = scraper.push_pro_feed_to_supabase({"count": 5, "deals": []})

        self.assertTrue(ok)
        self.assertEqual(captured["url"], "https://example.supabase.co/rest/v1/feeds")
        self.assertEqual(captured["headers"]["apikey"], "sb_secret_abc123")
        self.assertNotIn("Authorization", captured["headers"])

    def test_parse_bidwrangler_catalog_gems(self):
        sample_items = [
            {"id": 1, "lot_identifier": "0A", "name": "PAYMENT AND PICKUP INFORMATION", "start_amount": 0},
            {"id": 2, "lot_identifier": "1", "name": "2010 Ford F-150 Pickup Truck", "api_bidding_state": {"high": {"amount": 400}}},
            {"id": 3, "lot_identifier": "132", "name": "Denon 7.2 Channel HD 4K Receiver", "api_bidding_state": {"high": {"amount": 102}}},
            {"id": 4, "lot_identifier": "77", "name": "Craftsman Gas 25CC Pole Saw", "api_bidding_state": {"high": {"amount": 16}}},
        ]
        gems = scraper.parse_bidwrangler_catalog_gems(sample_items, "bid.bid-2-buy.com", "175020", max_gems=6)
        self.assertEqual(len(gems), 2)
        self.assertEqual(gems[0]["lot"], "132")
        self.assertEqual(gems[0]["bid"], 102.0)
        self.assertEqual(gems[0]["url"], "https://bid.bid-2-buy.com/ui/auctions/175020/3")

    def test_craftsman_style_doors_and_furniture_rejected(self):
        # Architectural "Craftsman Style" doors & bulky snowblowers/furniture must not leak as gems
        sample_items = [
            {"id": 10, "lot_identifier": "138", "name": "Craftsman Style Door Slab", "start_amount": 4},
            {"id": 11, "lot_identifier": "144", "name": "Therma-Tru Craftsman Entry Door", "start_amount": 4},
            {"id": 12, "lot_identifier": "62", "name": '32" Craftsman Snowblower with Snow Shield', "start_amount": 185},
            {"id": 13, "lot_identifier": "57", "name": "Milwaukee Packout", "start_amount": 36},
            {"id": 14, "lot_identifier": "80", "name": "Craftsman 20V Cordless Drill Set", "start_amount": 18},
        ]
        gems = scraper.parse_bidwrangler_catalog_gems(sample_items, "bid.auctionmasters.com", "175693", max_gems=6)
        self.assertEqual([g["lot"] for g in gems], ["57", "80"])
        self.assertTrue(bool(scraper.BULKY_KEYWORDS.search("Home Furniture & More")))
        # Multi-lot mixed tool catalogs (>=15 lots) should not be rejected just for "Material Handling"
        self.assertFalse(bool(scraper.CATALOG_SKIP_KEYWORDS.search("Industrial Equipment, Material Handling, Tools & More")))

    def test_load_existing_feed_state_prefers_supabase(self):
        class FakeGetResp:
            ok = True

            def json(self):
                return [{
                    "payload": {
                        "sources_summary": {"K-BID": 2},
                        "deals": [{"id": "KBID-999", "platform": "K-BID", "gems": [{"lot": "1"}, {"lot": "2"}]}],
                    }
                }]

        with mock.patch.dict(
            os.environ,
            {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_test"},
            clear=False,
        ), mock.patch.object(scraper.requests, "get", return_value=FakeGetResp()):
            ids, summary, deals = scraper.load_existing_feed_state(scraper.Path("/nonexistent/deals.json"))

        self.assertIn("KBID-999", ids)
        self.assertEqual(summary.get("K-BID"), 2)
        self.assertEqual(len(deals[0]["gems"]), 2)

    def test_parse_auction_card_multi_state(self):
        html = """
        <div class="grid">
          <a href="/auction/wi-1">
            <h3>Milwaukee M18 Fuel Impact Kit</h3>
            <span>$95.00</span>
            <span>Tools</span>
            <span>Waukesha, WI</span>
            <span>4 bids</span>
          </a>
          <a href="/auction/il-1">
            <h3>Shure SM7B Dynamic Microphone</h3>
            <span>$140.00</span>
            <span>Audio</span>
            <span>Naperville, IL</span>
          </a>
          <a href="/auction/ia-1">
            <h3>Garmin Edge 1040 Bike Computer</h3>
            <span>$110.00</span>
            <span>Electronics</span>
            <span>3 bids</span>
          </a>
        </div>
        """
        soup = BeautifulSoup(html, "html.parser")
        links = soup.find_all("a", href=True)

        t_wi, b_wi, c_wi, loc_wi, bids_wi = scraper.parse_auction_card(
            links[0], state_code="WI", state_name="Wisconsin"
        )
        self.assertEqual(t_wi, "Milwaukee M18 Fuel Impact Kit")
        self.assertEqual(b_wi, 95.0)
        self.assertEqual(c_wi, "Tools")
        self.assertEqual(loc_wi, "Waukesha, WI")
        self.assertEqual(bids_wi, "4 bids")

        _, _, _, loc_il, _ = scraper.parse_auction_card(
            links[1], state_code="IL", state_name="Illinois"
        )
        self.assertEqual(loc_il, "Naperville, IL")

        _, _, _, loc_ia, _ = scraper.parse_auction_card(
            links[2], state_code="IA", state_name="Iowa"
        )
        self.assertEqual(loc_ia, "Iowa (verify pickup)")

    def test_match_user_bolos_and_dispatch_pro_alerts(self):
        payload = {
            "deals": [
                {
                    "id": "SGW-500",
                    "name": "Fluke 87V True RMS Multimeter",
                    "platform": "ShopGoodwill WI",
                    "bid": 82.0,
                    "url": "https://shopgoodwill.com/item/500",
                },
                {
                    "id": "BW-700",
                    "name": "Estate Tool & Audio Catalog",
                    "platform": "WI Estate Solutions",
                    "isCatalog": True,
                    "bid": 0.0,
                    "url": "https://bid.wisconsinestatesolutions.com/ui/auctions/700",
                    "gems": [
                        {
                            "lot": "42",
                            "name": "Sonos Beam Gen 2 Soundbar",
                            "bid": 45.0,
                            "url": "https://bid.wisconsinestatesolutions.com/ui/auctions/700/999",
                        },
                        {
                            "lot": "43",
                            "name": "Fluke 117 Electrician Meter",
                            "bid": 30.0,
                            "url": "https://bid.wisconsinestatesolutions.com/ui/auctions/700/1000",
                        },
                    ],
                },
            ]
        }
        matches = scraper.match_user_bolos_in_payload(
            ["Fluke", "Sonos"],
            payload,
            already_alerted={"BW-700:LOT-43"},
        )
        self.assertEqual([m[0] for m in matches], ["SGW-500", "BW-700:LOT-42"])
        self.assertEqual(matches[0][1], "Fluke")
        self.assertEqual(matches[1][1], "Sonos")

        sent_ntfy = {}
        patched_state = {}

        class FakeResp:
            def __init__(self, data=None, ok=True):
                self._data = data
                self.ok = ok

            def json(self):
                return self._data

        def fake_get(url, headers=None, timeout=None):
            if "/profiles?" in url:
                return FakeResp([{"id": "user-1", "metro": "milwaukee"}])
            return FakeResp([
                {
                    "user_id": "user-1",
                    "bolos": ["Sonos"],
                    "alert_ntfy_topic": "sunflip-bolo-test99",
                    "last_alerted_ids": [],
                }
            ])

        def fake_post(url, data=None, headers=None, timeout=None):
            sent_ntfy["url"] = url
            sent_ntfy["body"] = data.decode("utf-8")
            return FakeResp(ok=True)

        def fake_patch(url, json=None, headers=None, timeout=None):
            patched_state["url"] = url
            patched_state["json"] = json
            return FakeResp(ok=True)

        with mock.patch.dict(
            os.environ,
            {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_SERVICE_ROLE_KEY": "sb_secret_test"},
            clear=False,
        ), mock.patch.object(scraper.requests, "get", side_effect=fake_get), mock.patch.object(
            scraper.requests, "post", side_effect=fake_post
        ), mock.patch.object(scraper.requests, "patch", side_effect=fake_patch):
            count = scraper.dispatch_pro_user_bolo_alerts({"twincities": {"deals": []}, "milwaukee": payload})

        self.assertEqual(count, 1)
        self.assertEqual(sent_ntfy["url"], "https://ntfy.sh/sunflip-bolo-test99")
        self.assertIn("Lot #42 Sonos Beam Gen 2 Soundbar", sent_ntfy["body"])
        self.assertEqual(patched_state["json"]["last_alerted_ids"], ["BW-700:LOT-42"])

    def test_v56_junk_rejections_and_expanded_gems(self):
        for junk in [
            "1997 John Deere 9600 RWA Combine",
            "Tail gate, rear bumper, front valance",
            "TIRES",
            "Milwaukee Black Leather Chaps",
            "HP OfficeJet Pro 8025e",
            "2-Stacks of Dart Foam Dinner Ware",
            "No image Infusion Pumps",
        ]:
            self.assertIsNotNone(scraper.BULKY_KEYWORDS.search(junk), f"Should reject junk: {junk}")

        self.assertEqual(scraper.match_gem_tag("Zenith Trans-Oceanic Vintage Tube Radio"), "vintage audio")
        self.assertEqual(scraper.match_gem_tag("1989 Upper Deck Ken Griffey Jr PSA 9 Sports Cards"), "gaming / cards")
        self.assertEqual(scraper.match_gem_tag("GameCube Console w/ Controllers"), "gaming / cards")
        self.assertEqual(scraper.match_gem_tag("Le Creuset Dutch Oven"), "kitchen/home pro")
        self.assertEqual(scraper.match_gem_tag("Griswold #8 Cast Iron Skillet"), "coins / vintage")
        self.assertFalse(scraper.is_appealing_empty_catalog("Home Furniture & More"))
        self.assertTrue(scraper.is_appealing_empty_catalog("Modern Sports Card Online Auction"))

    def test_v56_score_gem_appeal_and_resale_floors(self):
        tested_fluke = scraper.score_gem_appeal("Fluke 87V True RMS Multimeter Tested Working", "oscilloscope", 45.0, 5)
        bose_good = scraper.score_gem_appeal("Bose Wave Music System III Powers On", "bose speaker", 25.0, 3)
        parts_item = scraper.score_gem_appeal("Craftsman 20V Drill Untested For Parts", "power tool", 25.0, 0)
        self.assertGreater(tested_fluke, parts_item)
        self.assertGreater(bose_good, parts_item)

        sample_items = [
            {"id": 1, "lot_identifier": "1", "name": "Craftsman 20V Drill Untested For Parts", "api_bidding_state": {"high": {"amount": 20}, "bid_count": 0}},
            {"id": 2, "lot_identifier": "2", "name": "Fluke 87V Multimeter Tested Working", "api_bidding_state": {"high": {"amount": 40}, "bid_count": 4}},
            {"id": 3, "lot_identifier": "3", "name": "Zenith Vintage Tube Radio", "api_bidding_state": {"high": {"amount": 22}, "bid_count": 2}},
        ]
        gems = scraper.parse_bidwrangler_catalog_gems(sample_items, "bid.hansenauctiongroup.com", "175361", max_gems=10)
        self.assertEqual(gems[0]["lot"], "2")
        self.assertGreaterEqual(gems[0]["estResale"], 125)
        self.assertIn("score", gems[0])
        self.assertEqual(gems[-1]["lot"], "1")

        self.assertGreaterEqual(scraper.estimate_resale_usd("Bose Wave Music System III", 16.0, is_sgw=True), 125.0)
        self.assertGreaterEqual(scraper.estimate_resale_usd("HP EliteBook X360 G8", 22.0, is_sgw=False), 180.0)
        self.assertGreaterEqual(scraper.estimate_resale_usd("Unbranded Surplus Item", 25.0, is_sgw=False), 50.0)
        self.assertGreaterEqual(scraper.estimate_resale_usd("Unbranded Surplus Item", 10.0, is_sgw=False), 45.0)
        self.assertIsNone(scraper.match_gem_tag('Pioneer 12" Globe'))
        dup_items = [
            {"id": 10, "lot_identifier": "10", "name": "(5) Konus Konusvue 10x50 W.A. Binoculars", "api_bidding_state": {"high": {"amount": 41}, "bid_count": 2}},
            {"id": 11, "lot_identifier": "11", "name": "(5) Konus Konusvue 10x50 W.A. Binoculars", "api_bidding_state": {"high": {"amount": 37}, "bid_count": 1}},
        ]
        self.assertEqual(len(scraper.parse_bidwrangler_catalog_gems(dup_items, "bid.hansenauctiongroup.com", "175722", max_gems=10)), 1)

    def test_v58_thumbnail_normalization_and_extraction(self):
        sgw_raw = r"https://shopgoodwillimages.azureedge.net/production/106\Items\2026-12-21\145d17e7-test.jpeg"
        self.assertEqual(
            scraper.normalize_image_url(sgw_raw),
            "https://shopgoodwillimages.azureedge.net/production/106/Items/2026-12-21/145d17e7-test.jpeg",
        )
        proxied = "/api/image?url=https%3A%2F%2Ffiles.lqdt1.com%2Fabc%2Fphoto.jpg&w=640"
        self.assertEqual(
            scraper.normalize_image_url(proxied, base_origin="https://govauctions.app"),
            "https://files.lqdt1.com/abc/photo.jpg",
        )
        self.assertEqual(
            scraper.normalize_image_url("/uploads/lot-12.jpg", base_origin="https://www.k-bid.com"),
            "https://www.k-bid.com/uploads/lot-12.jpg",
        )
        self.assertEqual(scraper.normalize_image_url("data:image/png;base64,AAAA"), "")
        self.assertEqual(scraper.normalize_image_url("https://example.com/assets/no-image.png"), "")
        self.assertEqual(scraper.normalize_image_url("https://example.com/icons/camera.svg"), "")
        self.assertEqual(scraper.normalize_image_url("https://example.com/img/spacer.gif"), "")

        bw_items = [
            {
                "id": 9001,
                "lot_identifier": "44",
                "name": "Fluke 87V Multimeter Tested",
                "api_bidding_state": {"high": {"amount": 42}, "bid_count": 3},
                "images": [{"xs": "https://d123.cloudfront.net/lots/fluke-xs.png", "sm": "https://d123.cloudfront.net/lots/fluke-sm.png"}],
            }
        ]
        gems = scraper.parse_bidwrangler_catalog_gems(bw_items, "bid.hansenauctiongroup.com", "175361", max_gems=10)
        self.assertEqual(gems[0].get("image"), "https://d123.cloudfront.net/lots/fluke-xs.png")


if __name__ == "__main__":
    unittest.main()
