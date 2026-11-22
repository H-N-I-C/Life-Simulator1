"""M7 places catalogue validity (Kimi C).

Pins the loader rules from the frozen M7 contract: city tier/country
consistency against the M5 table, move table, pet bands and free
paths, licence ladder, holiday event references, venue adults_only,
and the one-currency quote rule.

Run: python3 -m unittest tests.test_places_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import places  # noqa: E402


class CityCatalogueTests(unittest.TestCase):
    def test_counts_tiers_countries(self):
        cities = places.cities()
        self.assertGreaterEqual(len(cities), 10)
        self.assertEqual({c["tier"] for c in cities},
                         {"high", "medium", "low"})
        self.assertGreaterEqual(len({c["country"] for c in cities}), 6)
        self.assertTrue(any(c["country"] == "Australia"
                            for c in cities))

    def test_tier_matches_country_table(self):
        # loader enforces; pin it so a tiers-table change fails here
        from src.game.content import assets as assets_content
        for c in places.cities():
            self.assertEqual(c["tier"],
                             assets_content.tier_for_country(
                                 c["country"]), c["city_id"])

    def test_move_requirements(self):
        for c in places.cities():
            req = c["move_requirements"]
            self.assertGreaterEqual(req["min_cash"], 0)
            self.assertIn(req["visa"], ("none", "job_offer", "family"))

    def test_lookup_and_quote(self):
        self.assertIsNone(places.city("no_such_city"))
        self.assertEqual(places.quote(0, "Australia"), 0)
        self.assertEqual(places.quote(1000, "Nepal"), 220)


class PetCatalogueTests(unittest.TestCase):
    def test_species_and_free_paths(self):
        species = places.species()
        self.assertGreaterEqual(len(species), 6)
        self.assertGreaterEqual(sum(1 for s in species
                                    if s["adoption_fee"] == 0), 2)
        kinds = {s["species"] for s in species}
        self.assertTrue({"dog", "cat"} <= kinds)

    def test_lifespan_bands_and_care(self):
        for s in places.species():
            lo, hi = s["lifespan_years"]
            self.assertLess(lo, hi)
            self.assertGreater(s["care_cost_per_year"], 0)
        # A-facing dual accessor: list and lookup
        self.assertIs(places.species("shelter_dog"),
                      places.pet_species("shelter_dog"))
        self.assertIsNone(places.species("no_such"))


class LicenceCatalogueTests(unittest.TestCase):
    def test_ladder_and_fees(self):
        driving = places.licence("driving")
        self.assertLess(driving["learner_min_age"],
                        driving["full_min_age"])
        self.assertGreaterEqual(driving["theory"]["fee"], 0)
        self.assertGreaterEqual(
            driving["practical"]["attempts_per_year"], 1)


class HolidayCatalogueTests(unittest.TestCase):
    def test_packages_and_event_refs(self):
        pkgs = places.packages()
        self.assertGreaterEqual(len(pkgs), 5)
        self.assertTrue(any(p["base_price"] < 300 for p in pkgs))
        from src.game import events as event_mod
        engine = event_mod.EventEngine(event_mod.load_event_files())
        ids = {e["id"] for e in engine.events}
        for p in pkgs:
            self.assertTrue(p["events_while_away"])
            for eid in p["events_while_away"]:
                self.assertIn(eid, ids,
                              "%s names missing event %s"
                              % (p["package_id"], eid))


class VenueCatalogueTests(unittest.TestCase):
    def test_venues_adults_only_and_city_gates(self):
        venues = places.venues()
        self.assertGreaterEqual(len(venues), 5)
        for v in venues:
            self.assertTrue(v["adults_only"], v["venue_id"])
            self.assertTrue(v["city_gate"])
            for cid in v["city_gate"]:
                self.assertIsNotNone(places.city(cid),
                                     "%s gates on unknown %s"
                                     % (v["venue_id"], cid))
            self.assertGreaterEqual(v["cover_charge"], 0)


if __name__ == "__main__":
    unittest.main()
