"""M6 projects catalogue validity (Kimi C).

Every load validates loudly; these tests pin the loader rules from the
frozen M6 contract §1: family table, per-family counts, duration band
at the middle hours option, hours_options subset, price bands, and the
abandon_hook shape (chain:prj: source keys, 1..10 due offsets,
>=6-word journal text). Also pins the A-facing accessors (A's engine
reads content.project / hours_options directly).

Run: python3 -m unittest tests.test_projects_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import projects  # noqa: E402


class CatalogueTests(unittest.TestCase):
    def test_families_and_counts(self):
        self.assertEqual(set(projects.families()),
                         {"instrument", "writing", "training", "craft",
                          "language"})
        for fam in projects.families():
            n = sum(1 for p in projects.projects()
                    if p["family"] == fam)
            self.assertGreaterEqual(n, 3, fam)
        self.assertGreaterEqual(len(projects.projects()), 15)

    def test_duration_band_at_middle_option(self):
        fams = projects.families()
        for p in projects.projects():
            mid = sorted(p["hours_options"])[len(p["hours_options"]) // 2]
            pph = fams[p["family"]]["points_per_hour"]
            years = p["required"] / (mid * 52.0 / pph)
            self.assertTrue(0.5 <= years <= 6,
                            "%s: %.1fy" % (p["project_id"], years))

    def test_hours_options_subset(self):
        pool = {1, 2, 4, 6, 10, 15}
        for p in projects.projects():
            self.assertTrue(set(p["hours_options"]) <= pool)
            self.assertTrue(p["hours_options"])

    def test_price_bands(self):
        prices = [p["base_price"] for p in projects.projects()]
        self.assertGreaterEqual(sum(1 for x in prices if x == 0), 3)
        self.assertGreaterEqual(sum(1 for x in prices if 0 < x < 150), 2)

    def test_age_gates(self):
        for p in projects.projects():
            self.assertIsInstance(p["min_age"], int)
            self.assertGreaterEqual(p["min_age"], 0)
        self.assertTrue(any(p["min_age"] >= 16
                            for p in projects.projects()
                            if p["family"] == "training"))
        self.assertTrue(all(p["min_age"] >= 6
                            for p in projects.projects()))

    def test_outcome_ref_pin(self):
        for p in projects.projects():
            self.assertEqual(projects.outcome_ref(p),
                             "prj_out_%s" % p["project_id"])

    def test_abandon_hooks(self):
        hooked = [p for p in projects.projects()
                  if projects.abandon_hook(p)]
        self.assertGreaterEqual(len(hooked), 3)
        keys = set()
        for p in projects.projects():
            hook = projects.abandon_hook(p)
            if not hook:
                continue
            self.assertTrue(hook["source_key"].startswith("chain:prj:"))
            self.assertNotIn(hook["source_key"], keys)
            keys.add(hook["source_key"])
            self.assertTrue(1 <= hook["due_age_offset"] <= 10)
            self.assertGreaterEqual(len(hook["journal_text"].split()), 6)

    def test_lookup_miss_and_quote(self):
        self.assertIsNone(projects.project("no_such_project"))
        violin = projects.project("learn_violin")
        self.assertEqual(projects.quote_price(violin, "Australia"),
                         violin["base_price"])
        self.assertEqual(projects.quote_price(violin, "Nepal"),
                         max(1, round(violin["base_price"] * 0.22)))


if __name__ == "__main__":
    unittest.main()


class OutcomeRefValidatorTests(unittest.TestCase):
    def test_every_row_carries_the_pinned_outcome_ref(self):
        # R4: authored rows carry the pinned reference (D's release
        # validator requires it; the loader enforces the pattern)
        for p in projects.projects():
            self.assertEqual(p["outcome_ref"],
                             "prj_out_%s" % p["project_id"])
