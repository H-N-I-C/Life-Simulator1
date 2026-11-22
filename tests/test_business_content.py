"""M10 business catalogue validity (Kimi C).

Pins the loader rules from the frozen M10 contract + rulings:
counts, the honesty bands (a bad year loses, a good year profits),
the no-debt-trap capital band A validates against, the market bands,
and the tenant names.

Run: python3 -m unittest tests.test_business_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import business  # noqa: E402


class BusinessCatalogueTests(unittest.TestCase):
    def test_counts_and_sectors(self):
        items = business.businesses()
        self.assertGreaterEqual(len(items), 6)
        ids = [b["business_id"] for b in items]
        self.assertEqual(len(ids), len(set(ids)))
        sectors = {b["sector"] for b in items}
        self.assertEqual(sectors, set(business.sectors()))

    def test_honesty_bands_straddle_costs(self):
        for b in business.businesses():
            costs_worst = b["overhead_per_year"] \
                + b["wage_per_staff_per_year"] * max(1, b["staff_max"])
            costs_best = b["overhead_per_year"] \
                + b["wage_per_staff_per_year"] * max(0, b["staff_min"])
            lo, hi = b["revenue_band_per_year"]
            self.assertLess(lo, costs_worst,
                            "%s: a bad year must be able to lose"
                            % b["business_id"])
            self.assertGreater(hi, costs_best,
                               "%s: a good year must be able to profit"
                               % b["business_id"])
            self.assertTrue(0 < b["failure_chance"] < 0.3)

    def test_no_debt_trap_and_capital_band(self):
        for b in business.businesses():
            self.assertGreaterEqual(b["min_cash_to_start"],
                                    b["startup_cost"])
            self.assertEqual(b["capital_min"], b["startup_cost"])
            self.assertEqual(b["capital_max"], b["min_cash_to_start"])
            self.assertGreaterEqual(b["min_age"], 18)

    def test_lookup(self):
        self.assertIsNone(business.business("no_such_business"))
        self.assertIsNotNone(business.business("corner_bakery"))


class MarketCatalogueTests(unittest.TestCase):
    def test_sectors_span_negative(self):
        for name, s in business.sectors().items():
            lo, hi = s["drift_per_year"]
            self.assertLess(lo, 0)
            self.assertGreater(hi, 0)
            self.assertLessEqual(hi, 0.5)

    def test_instruments(self):
        items = business.instruments()
        self.assertGreaterEqual(len(items), 3)
        self.assertTrue(any(len(i["sectors"]) > 1 for i in items))
        for i in items:
            self.assertTrue(all(s in business.sectors()
                                for s in i["sectors"]))
            self.assertGreaterEqual(i["fee_per_trade"], 0)
            self.assertGreaterEqual(i["min_age"], 18)


class RentalsContentTests(unittest.TestCase):
    def test_names_and_constants(self):
        names = business.tenant_names()
        self.assertGreaterEqual(len(names), 12)
        self.assertEqual(len(set(names)), len(names))
        consts = business.rent_constants()
        self.assertTrue(1.0 <= consts["rent_multiplier_of_upkeep"] <= 6)
        self.assertTrue(0 <= consts["vacancy_chance"] < 1)
        self.assertTrue(1 <= consts["default_lease_years"] <= 5)


if __name__ == "__main__":
    unittest.main()
