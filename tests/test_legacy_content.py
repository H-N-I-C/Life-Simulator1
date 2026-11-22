"""M8 legacy catalogue validity (Kimi C).

Pins the loader rules from the frozen M8 contract + rulings: goal
check trees validate against the live v3 condition vocabulary
(ruling 8), exclusive_with resolves, achievements carry a tier and an
eval-or-check, heirlooms pin zero depreciation and >=6-word stories.

Run: python3 -m unittest tests.test_legacy_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

from src.game.content import legacy  # noqa: E402
from src.game import events as event_mod  # noqa: E402


class GoalCatalogueTests(unittest.TestCase):
    def test_counts_and_shape(self):
        goals = legacy.goals()
        self.assertGreaterEqual(len(goals), 12)
        ids = [g["goal_id"] for g in goals]
        self.assertEqual(len(ids), len(set(ids)))
        for g in goals:
            self.assertTrue(g["label"] and g["description"])
            self.assertIsInstance(g["min_age"], int)
            self.assertIsInstance(g["exclusive_with"], list)
            self.assertEqual(g["journal"], "goal_lines")

    def test_check_trees_use_only_frozen_leaves(self):
        kinds = set()
        for g in legacy.goals():
            self._walk(g["check"], kinds)
        # ruling 8: the four A accessors are leaves in the registry
        for kind in kinds:
            self.assertIn(kind, event_mod.V3_CONDITION_KINDS, kind)

    def _walk(self, node, kinds):
        if "all" in node or "any" in node:
            for sub in node.get("all") or node.get("any"):
                self._walk(sub, kinds)
            return
        if "not" in node:
            self._walk(node["not"], kinds)
            return
        kinds.add(node.get("kind"))

    def test_exclusive_with_resolves(self):
        ids = {g["goal_id"] for g in legacy.goals()}
        for g in legacy.goals():
            for other in g["exclusive_with"]:
                self.assertIn(other, ids)

    def test_lookup_and_exclusivity_accessor(self):
        self.assertIsNone(legacy.goal("no_such_goal"))
        self.assertIn("globetrotter",
                      legacy.exclusive_with(legacy.goal("homeowner")))


class AchievementCatalogueTests(unittest.TestCase):
    def test_counts_tiers_and_shape(self):
        items = legacy.achievements()
        self.assertGreaterEqual(len(items), 18)
        tiers = {a["tier"] for a in items}
        self.assertEqual(tiers, {"bronze", "silver", "gold"})
        for a in items:
            self.assertTrue(a["label"] and a["description"])
            self.assertIsNotNone(a["achievement_id"])
            self.assertTrue(a.get("eval") or a.get("check"),
                            a["achievement_id"])
            if a.get("eval"):
                self.assertTrue(a["eval"].startswith("a:"),
                                a["achievement_id"])
            self.assertIsNone(a["journal"], "achievements are "
                                           "toast-only")

    def test_eval_and_check_are_distinct_achievements(self):
        both = [a["achievement_id"] for a in legacy.achievements()
                if a.get("eval") and a.get("check")]
        self.assertFalse(both)


class HeirloomCatalogueTests(unittest.TestCase):
    def test_shape_and_origins(self):
        items = legacy.heirlooms()
        self.assertGreaterEqual(len(items), 6)
        event_ids = {e["id"] for e in
                     event_mod.EventEngine(
                         event_mod.load_event_files()).events}
        for h in items:
            self.assertGreater(h["base_price"], 0)
            self.assertEqual(h["value_depreciation_per_year"], 0.0)
            self.assertGreaterEqual(len(h["story"].split()), 6)
            origin = h["origin"]
            if origin.startswith("event:"):
                self.assertIn(origin[len("event:"):], event_ids,
                              "%s names a missing event" % h["heirloom_id"])

    def test_lookup(self):
        self.assertIsNone(legacy.heirloom("no_such_heirloom"))
        self.assertIsNotNone(legacy.heirloom("grandmothers_watch"))


if __name__ == "__main__":
    unittest.main()
