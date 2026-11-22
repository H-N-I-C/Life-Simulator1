"""M11 fame content (Kimi C) — catalogues, journal pools, event schema.

Run: python3 -m unittest tests.test_fame_content
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.game.content import fame as content  # noqa: E402
from src.game.content.journal import fame_lines  # noqa: E402
from src.game.events import (  # noqa: E402
    EventEngine, load_event_files)


class PlatformCatalogueTests(unittest.TestCase):
    def test_three_original_platforms(self):
        ps = content.platforms()
        self.assertEqual(len(ps), 3)
        ids = {p["platform_id"] for p in ps}
        self.assertEqual(ids, {"chatterbox", "lenswall",
                               "longform_ledger"})
        for p in ps:
            self.assertGreaterEqual(p["min_age"], 13)
            self.assertLess(p["reach_band"][0], p["reach_band"][1])
            self.assertGreaterEqual(p["stress_per_post"], 0)
            self.assertTrue(p["post_types"])

    def test_no_real_world_names(self):
        banned = ("facebook", "instagram", "twitter", "tiktok",
                  "youtube", "spotify")
        for p in content.platforms():
            low = p["label"].lower()
            for b in banned:
                self.assertNotIn(b, low)


class PostTypeCatalogueTests(unittest.TestCase):
    def test_all_frozen_kinds_present(self):
        pts = content.post_types()
        self.assertEqual(len(pts), 8)
        ids = {p["post_type_id"] for p in pts}
        self.assertEqual(ids, set(content.POST_KINDS))

    def test_platform_fit_is_valid(self):
        ids = {p["platform_id"] for p in content.platforms()}
        for p in content.post_types():
            self.assertTrue(p["platform_fit"])
            for fit in p["platform_fit"]:
                self.assertIn(fit, ids)
            self.assertLessEqual(
                p["effects_hint"]["fame_delta_band"][0],
                p["effects_hint"]["fame_delta_band"][1])


class MusicTrackCatalogueTests(unittest.TestCase):
    def test_roles_progress_by_real_prerequisites(self):
        roles = content.music_roles()
        self.assertEqual(len(roles), 5)
        gigs = [(r.get("requires") or {}).get("gigs_played", 0)
                for r in roles]
        self.assertEqual(gigs, sorted(gigs))
        self.assertEqual(len(set(gigs)), len(gigs))
        skills = [(r.get("requires") or {}).get("instrument_skill", 0)
                  for r in roles]
        self.assertEqual(skills, sorted(skills))
        for r in roles:
            self.assertLess(r["wage_band_per_year"][0],
                            r["wage_band_per_year"][1])
            self.assertGreaterEqual(r["min_age"], 13)

    def test_under_18_gigs_are_small_sums(self):
        for g in content.gigs():
            if g["min_age"] < 18:
                self.assertLessEqual(g["pay_band"][1], 100,
                                     g["gig_id"])
            self.assertGreaterEqual(g["min_age"], 13)

    def test_festival_needs_a_real_audience(self):
        fest = content.gig("festival_stage")
        self.assertGreaterEqual(fest["requires"]["followers"], 1000)


class FameJournalPoolTests(unittest.TestCase):
    def test_pools_cover_the_beats(self):
        self.assertGreaterEqual(len(fame_lines.situations()), 10)
        for name in fame_lines.situations():
            pool = fame_lines.lines_for(name)
            self.assertTrue(pool)
            bands = {l["band"] for l in pool}
            self.assertEqual(bands, {"adult", "elder"})
            for line in pool:
                self.assertNotIn("  ", line["text"])


class FameEventSchemaTests(unittest.TestCase):
    def _events(self):
        return [e for e in EventEngine(load_event_files()).events
                if e["id"].startswith("m11_")]

    def test_count_and_free_exits(self):
        evs = self._events()
        self.assertGreaterEqual(len(evs), 24)
        for ev in evs:
            free = 0
            for c in ev["choices"]:
                cost = c.get("cost") or {}
                fx = (c.get("effects") or {}).get("money", 0)
                if not cost.get("money") and fx >= 0:
                    free += 1
            self.assertGreaterEqual(free, 1, ev["id"])

    def test_age_gates(self):
        for ev in self._events():
            deals = [c for c in ev["choices"]
                     if (c.get("deal")) is not None]
            if deals:
                # ruling 4: contracts are 18+ flat
                self.assertGreaterEqual(ev["conditions"]["min_age"],
                                        18, ev["id"])
            if ev["id"].startswith("m11_sca_"):
                self.assertGreaterEqual(ev["conditions"]["min_age"],
                                        16, ev["id"])

    def test_fame_ops_are_valid(self):
        for ev in self._events():
            for c in ev["choices"]:
                ops = [k for k in ("scandal", "good_press",
                                   "resolve_scandal", "deal", "gig")
                       if c.get(k) is not None]
                self.assertLessEqual(len(ops), 1,
                                     "%s:%s" % (ev["id"], c["id"]))
                for op in ops:
                    data = c[op]
                    if op == "scandal":
                        self.assertIn(data["severity"], (1, 2, 3))
                        self.assertTrue(data["label"])
                    if op == "deal":
                        self.assertGreater(data["payout"], 0)
                    if op == "gig":
                        self.assertIsNotNone(
                            content.gig(data["gig_id"]))

    def test_public_audience(self):
        for ev in self._events():
            self.assertEqual((ev.get("audience") or {}).get("scope"),
                             "public", ev["id"])


if __name__ == "__main__":
    unittest.main()
