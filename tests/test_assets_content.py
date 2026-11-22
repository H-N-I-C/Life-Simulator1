"""M5 assets catalogue validity (Kimi C).

Every load validates loudly; these tests pin the loader rules from the
frozen M5 contract §1: tier coverage over the frozen COUNTRIES list,
home rent/buy price bands, the sub-2000 used car, possession price
bands, loan/insurance product shapes, and the single price-variation
rule (tier multiplier).

Run: python3 -m unittest tests.test_assets_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import assets  # noqa: E402


class TierTests(unittest.TestCase):
    def test_three_tiers_with_multipliers(self):
        tiers = assets.load_tiers()["tiers"]
        self.assertEqual(set(tiers),
                         {"high", "medium", "low"})
        self.assertEqual(tiers["high"]["multiplier"], 1.0)
        self.assertLess(tiers["medium"]["multiplier"], 1.0)
        self.assertLess(tiers["low"]["multiplier"],
                        tiers["medium"]["multiplier"])
        self.assertIn(assets.load_tiers()["default_tier"], tiers)

    def test_covers_frozen_country_list_exactly(self):
        # loader already enforces this (loud); pin it so a broken
        # countries.py or tiers file cannot slip past
        from src.lifesim_lib.translation import _  # noqa: F401
        import builtins
        builtins._ = _
        from src.countries.countries import COUNTRIES
        seen = []
        for t in assets.load_tiers()["tiers"].values():
            seen.extend(t["countries"])
        self.assertEqual(sorted(seen), sorted(str(c) for c in COUNTRIES))

    def test_tier_lookup_and_default(self):
        self.assertEqual(assets.tier_for_country("Australia"), "high")
        self.assertEqual(assets.tier_for_country("Nepal"), "low")
        self.assertEqual(assets.tier_for_country("Nowhere Land"),
                         assets.load_tiers()["default_tier"])

    def test_quote_is_the_only_price_variation(self):
        aus = assets.quote(10000, "Australia")
        nep = assets.quote(10000, "Nepal")
        bra = assets.quote(10000, "Brazil")
        self.assertEqual(aus, 10000)
        self.assertEqual(nep, 2200)
        self.assertEqual(bra, 5500)
        self.assertGreaterEqual(assets.quote(1, "Nepal"), 1)


class HomeCatalogueTests(unittest.TestCase):
    def test_counts_and_tenure(self):
        homes = assets.homes()
        self.assertGreaterEqual(len(homes), 8)
        rentable = [h for h in homes if "rent" in h["tenure"]]
        buyable = [h for h in homes if "buy" in h["tenure"]]
        self.assertGreaterEqual(len(rentable), 8)
        self.assertGreaterEqual(len(buyable), 8)

    def test_rent_buy_price_band(self):
        for h in assets.homes():
            if "buy" in h["tenure"]:
                self.assertGreater(h["base_price"],
                                   h["base_rent_per_year"] * 8)
                self.assertLess(h["base_price"],
                                h["base_rent_per_year"] * 40)

    def test_cheapest_rent_survives_the_low_tier(self):
        cheapest = min(assets.homes(), key=lambda h: h["base_rent_per_year"])
        low_rent = assets.home_rent(cheapest, "Nepal")
        self.assertGreater(low_rent, 0)
        # poor-life liveness: the cheapest rent at the low multiplier
        # must stay in pocket-money territory (pinned band, D probes the
        # wage side through the real routes)
        self.assertLessEqual(low_rent, 1500)

    def test_lookup_miss_returns_none(self):
        self.assertIsNone(assets.home("no_such_home"))


class CarCatalogueTests(unittest.TestCase):
    def test_count_and_classes(self):
        cars = assets.cars()
        self.assertGreaterEqual(len(cars), 8)
        classes = {c["class"] for c in cars}
        self.assertTrue({"city", "compact", "family"} & classes)

    def test_sub_2000_used_city_car_exists(self):
        cheap = [c for c in assets.cars()
                 if assets.car_price(c, "Australia", "used") < 2000]
        self.assertTrue(cheap, "a poor life must be able to own a car")
        self.assertTrue(any(c["class"] == "city" for c in cheap))

    def test_used_discount_band(self):
        for c in assets.cars():
            self.assertTrue(0.2 < c["used_discount"] < 0.8)
            self.assertLess(assets.car_price(c, "Australia", "used"),
                            assets.car_price(c, "Australia", "new"))

    def test_insurance_groups_and_reliability(self):
        for c in assets.cars():
            self.assertTrue(1 <= c["insurance_group"] <= 5)
            self.assertIn(c["reliability"], {"high", "medium", "low"})
            self.assertTrue(1 <= c["breakdown_weight"] <= 3)


class PossessionCatalogueTests(unittest.TestCase):
    def test_count_bands_categories(self):
        items = assets.possessions()
        self.assertGreaterEqual(len(items), 12)
        self.assertGreaterEqual(sum(1 for p in items
                                    if p["base_price"] < 150), 3)
        cats = {p["category"] for p in items}
        self.assertTrue({"instrument", "electronics", "sports",
                         "collection", "appliance"} <= cats)

    def test_depreciation_band_and_appreciating_collections(self):
        for p in assets.possessions():
            self.assertTrue(0 <= p["value_depreciation_per_year"] <= 0.5)
        self.assertTrue(any(p["category"] == "collection"
                            and p["value_depreciation_per_year"] == 0
                            for p in assets.possessions()))


class ProductTests(unittest.TestCase):
    def test_loan_products(self):
        products = {p["product_id"]: p for p in assets.loan_products()}
        self.assertIn("personal_loan", products)
        self.assertIn("car_loan", products)
        mortgage = products["home_mortgage"]
        self.assertEqual(mortgage["kind"], "mortgage")
        for p in products.values():
            self.assertLessEqual(p["min_amount"], p["max_amount"])
            self.assertEqual(set(p["rate_bp_by_band"]),
                             {"good", "fair", "poor"})
            self.assertLess(p["rate_bp_by_band"]["good"],
                            p["rate_bp_by_band"]["poor"])
            self.assertTrue(p["term_years"])
        self.assertTrue(0 < mortgage["deposit_fraction"] < 0.5)

    def test_insurance_products(self):
        products = assets.insurance_products()
        self.assertGreaterEqual(len(products), 2)
        for p in products:
            self.assertEqual(p["kind"], "car_insurance")
            self.assertTrue(1 <= p["rate_bp"] <= 2000)
            self.assertGreater(p["min_premium"], 0)
        cheaper = assets.insurance_product("third_party")
        car = assets.car("compact_hatch")
        self.assertLess(
            assets.car_premium(cheaper, car, 8000, "Australia"),
            assets.car_premium(assets.insurance_product(
                "fully_comprehensive"), car, 8000, "Australia"))

    def test_credit_band_is_deterministic(self):
        env = {"assets": {"loans": {}}}
        self.assertEqual(assets.credit_band(None, env), "good")
        env["assets"]["loans"]["l_1"] = {"status": "active",
                                         "missed_years": 0}
        self.assertEqual(assets.credit_band(None, env), "fair")
        env["assets"]["loans"]["l_1"]["missed_years"] = 1
        self.assertEqual(assets.credit_band(None, env), "poor")
        env["assets"]["loans"]["l_1"]["status"] = "paid_off"
        self.assertEqual(assets.credit_band(None, env), "good")


class CatalogueAccessorTests(unittest.TestCase):
    def test_catalogue_covers_everything_for_b(self):
        cat = assets.catalogue()
        for h in assets.homes():
            self.assertEqual(cat[h["home_id"]]["category"], "home")
        for c in assets.cars():
            self.assertEqual(cat[c["car_id"]]["category"], "car")
        for p in assets.possessions():
            rec = cat[p["possession_id"]]
            self.assertEqual(rec["category"], "possession")
            self.assertEqual(rec["possession_category"], p["category"])


if __name__ == "__main__":
    unittest.main()
