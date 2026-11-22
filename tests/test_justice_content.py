"""M9 justice catalogue validity (Kimi C).

Pins the loader rules from the frozen M9 contract + kickoff tone:
counts, the payoff cap, sentence/fine bands, the absolute min_age 18
rule on crimes, the tone blocklist, free defence, and free prison
activities.

Run: python3 -m unittest tests.test_justice_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import justice  # noqa: E402


class CrimeCatalogueTests(unittest.TestCase):
    def test_counts_and_the_juvenile_rule(self):
        crimes = justice.crimes()
        self.assertGreaterEqual(len(crimes), 6)
        ids = [c["crime_id"] for c in crimes]
        self.assertEqual(len(ids), len(set(ids)))
        for c in crimes:
            self.assertGreaterEqual(c["min_age"], 18, c["crime_id"])
            self.assertLessEqual(c["payoff"]["money"], 2000,
                                 c["crime_id"])
            band = c["sentence_band"]
            self.assertLessEqual(band["min_years"], band["max_years"])
            self.assertLessEqual(band["parole_after"],
                                 band["max_years"])
            self.assertGreater(c["fine_band"]["min"], 0)
            self.assertIn(c["rehab"], justice.rehab_kinds())
            self.assertGreaterEqual(len(c["stakes"].split()), 8)

    def test_tone_blocklist_rejects_glamour(self):
        # loader already enforces; pin one term raising loud
        import json
        import tempfile
        from src.game.content import justice as jmod
        bad = {"schema_version": 1, "crimes": [dict(
            justice.crimes()[0], crime_id="glamour_test",
            description="the perfect crime with a clean getaway")]}
        path = tempfile.mktemp(dir=os.path.dirname(jmod.DATA_DIR),
                               suffix=".json")
        # validate through the private hook on a copied row
        with self.assertRaises(jmod.JusticeDataError):
            jmod._validate_crimes(bad)

    def test_lookup(self):
        self.assertIsNone(justice.crime("no_such_crime"))
        self.assertIsNotNone(justice.crime("shoplifting"))


class CourtCatalogueTests(unittest.TestCase):
    def test_defence_options(self):
        options = justice.defence_options()
        self.assertGreaterEqual(len(options), 3)
        self.assertEqual(options[0]["option_id"], "self_represent")
        self.assertEqual(options[0]["fee"], 0)
        self.assertEqual(options[1]["fee"], 0)  # duty lawyer free
        for o in options:
            self.assertTrue(0 <= o["mitigation"] <= 0.4)
        hired = next(o for o in options
                     if o["option_id"] == "hire_lawyer")
        self.assertGreater(hired["fee"], 0)


class PrisonCatalogueTests(unittest.TestCase):
    def test_activities_free_and_counted(self):
        acts = justice.activities()
        self.assertGreaterEqual(len(acts), 5)
        for a in acts:
            self.assertIsNone(a.get("cost"), a["activity_id"])
            self.assertTrue(0 <= a["rehab_progress"] <= 1)

    def test_rehab_kinds(self):
        kinds = justice.rehab_kinds()
        self.assertEqual(set(kinds),
                         {"compensation", "community",
                          "apology_programme"})
        for k in kinds.values():
            self.assertGreaterEqual(k["steps_to_note"], 1)


if __name__ == "__main__":
    unittest.main()
