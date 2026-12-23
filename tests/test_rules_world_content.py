"""M13 world content tests (Kimi C, Stage 2a). unittest only.

Covers src/game/content/world/ loaders and the DRAFT event file
docs/collab/M13/draft-m13_world.json (not yet auto-loaded).
"""

import json
import os
import tempfile
import unittest
from unittest import mock

from src.game.content import world
from src.game.content.world import WorldDataError

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The shipped file is the source of truth (c-wiring); the docs copy is
# a snapshot.
DRAFT = os.path.join(REPO, "src", "game", "content", "events",
                     "m13_world.json")

_GOOD_YEARS = {"schema_version": 1, "default": 2026,
               "years": [{"year": 2026, "label": "now"},
                         {"year": 1990, "label": "then"}]}


class _PatchedDataDir(unittest.TestCase):
    """Point the world loaders at a temp dir with crafted JSON files."""

    def _patch(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, doc in files.items():
            with open(os.path.join(tmp.name, "%s.json" % name),
                      "w") as f:
                json.dump(doc, f)
        patcher = mock.patch.object(world, "DATA_DIR", tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        world._clear_cache()
        self.addCleanup(world._clear_cache)


def _good_conditions():
    with open(os.path.join(os.path.dirname(world.__file__),
                           "conditions.json")) as f:
        return json.load(f)


class StartYearsTest(_PatchedDataDir):
    def test_loads(self):
        world._clear_cache()
        choices = world.start_year_choices()
        self.assertGreaterEqual(len(choices), 5)
        self.assertIn(world.default_start_year(),
                      [y["year"] for y in choices])
        for y in choices:
            self.assertTrue(isinstance(y["label"], str) and y["label"])

    def test_allowed(self):
        world._clear_cache()
        self.assertTrue(world.start_year_allowed(world.default_start_year()))
        self.assertFalse(world.start_year_allowed(1066))

    def _assert_invalid(self, doc):
        self._patch({"start_years": doc})
        with self.assertRaises(WorldDataError):
            world.load_start_years()

    def test_invalid_docs(self):
        no_version = dict(_GOOD_YEARS)
        no_version.pop("schema_version")
        self._assert_invalid(no_version)

        bad_default = dict(_GOOD_YEARS, default="soon")
        self._assert_invalid(bad_default)

        empty = dict(_GOOD_YEARS, years=[])
        self._assert_invalid(empty)

        dupe = dict(_GOOD_YEARS)
        dupe["years"] = _GOOD_YEARS["years"] + [
            {"year": 2026, "label": "dupe"}]
        self._assert_invalid(dupe)

        future = dict(_GOOD_YEARS)
        future["years"] = _GOOD_YEARS["years"] + [
            {"year": 2500, "label": "future"}]
        self._assert_invalid(future)

        no_label = dict(_GOOD_YEARS)
        no_label["years"] = _GOOD_YEARS["years"] + [{"year": 1995}]
        self._assert_invalid(no_label)

        missing_default = dict(_GOOD_YEARS, default=1066)
        self._assert_invalid(missing_default)


class ConditionsTest(_PatchedDataDir):
    PCT_KEYS = ("salary_pct", "home_price_pct", "rent_pct",
                "business_demand_pct", "market_drift_pct")

    def test_loads_and_bounds(self):
        world._clear_cache()
        states = world.conditions()
        self.assertEqual(set(states),
                         {"boom", "steady", "downturn", "recovery"})
        for name, s in states.items():
            for k in self.PCT_KEYS:
                self.assertIsInstance(s[k], int)
                self.assertTrue(80 <= s[k] <= 125, (name, k, s[k]))
            self.assertTrue(1 <= s["min_years"] <= s["max_years"])
            self.assertLessEqual(set(s["next"]), set(states))
            for w in s["next"].values():
                self.assertIsInstance(w, int)
                self.assertGreaterEqual(w, 1)
            self.assertTrue(s["label"])
            self.assertTrue(s["reason_line"])
            for note in s["notes"].values():
                self.assertTrue(note)
        for k in self.PCT_KEYS:
            self.assertEqual(states["steady"][k], 100)

    def test_price_pct_and_note(self):
        world._clear_cache()
        self.assertEqual(world.price_pct("steady", "home"), 100)
        self.assertIn(world.price_pct("downturn", "rent"), range(80, 126))
        self.assertIsNone(world.price_note("steady", "home"))
        for state in ("boom", "downturn", "recovery"):
            for kind in ("home", "rent", "salary"):
                note = world.price_note(state, kind)
                self.assertTrue(note)
                self.assertNotIn("{pct}", note)
                self.assertNotIn("{state}", note)
                self.assertIn(str(world.price_pct(state, kind)), note)
        with self.assertRaises(WorldDataError):
            world.price_pct("downturn", "loans")
        with self.assertRaises(WorldDataError):
            world.condition("depression")

    def _assert_invalid(self, doc):
        self._patch({"conditions": doc})
        with self.assertRaises(WorldDataError):
            world.load_conditions()

    def test_missing_state(self):
        doc = _good_conditions()
        doc["states"].pop("recovery")
        self._assert_invalid(doc)

    def test_pct_bounds(self):
        for key, value in [("salary_pct", 60), ("home_price_pct", 200),
                           ("rent_pct", "cheap"),
                           ("business_demand_pct", 0),
                           ("market_drift_pct", 99.5)]:
            doc = _good_conditions()
            doc["states"]["downturn"][key] = value
            self._assert_invalid(doc)

    def test_steady_must_be_100(self):
        doc = _good_conditions()
        doc["states"]["steady"]["rent_pct"] = 95
        self._assert_invalid(doc)

    def test_bad_next_weights(self):
        doc = _good_conditions()
        doc["states"]["steady"]["next"] = {"steady": 0}
        self._assert_invalid(doc)

    def test_unknown_next_state(self):
        doc = _good_conditions()
        doc["states"]["boom"]["next"] = {"suddenly": 3}
        self._assert_invalid(doc)

    def test_inverted_durations(self):
        doc = _good_conditions()
        doc["states"]["boom"]["min_years"] = 5
        doc["states"]["boom"]["max_years"] = 2
        self._assert_invalid(doc)


# ---------------------------------------------------------------- draft events

_ALLOWED_EFFECTS = {"happiness", "health", "smarts", "looks", "karma",
                    "stress", "stats", "money", "set_flag", "end_job"}
_STAT_KEYS = {"happiness", "health", "smarts", "looks", "karma",
              "stress"}


def _draft_events():
    with open(DRAFT) as f:
        doc = json.load(f)
    assert doc["schema_version"] == 3
    return doc["events"]


def _cond_nodes(node, out):
    if not isinstance(node, dict):
        return
    for key in ("all", "any"):
        for sub in node.get(key) or []:
            _cond_nodes(sub, out)
    if "not" in node:
        _cond_nodes(node["not"], out)
    if "kind" in node:
        out.append(node)


class DraftEventsTest(unittest.TestCase):
    def test_count_and_ids(self):
        events = _draft_events()
        self.assertGreaterEqual(len(events), 16)
        ids = [e["id"] for e in events]
        self.assertEqual(len(ids), len(set(ids)))
        for i in ids:
            self.assertTrue(i.startswith("m13_world_"), i)

    def test_age_and_once_flags(self):
        for ev in _draft_events():
            cond = ev["conditions"]
            self.assertIn("min_age", cond, ev["id"])
            self.assertIn("once_per_lifetime", cond, ev["id"])
            self.assertIsInstance(cond["min_age"], int)
            self.assertLessEqual(cond["min_age"],
                                 cond.get("max_age", 200))

    def test_gated_on_world_state(self):
        states = set(world.conditions())
        for ev in _draft_events():
            nodes = []
            _cond_nodes(ev["conditions"], nodes)
            leaves = [n for n in nodes if n["kind"] == "world_state"]
            self.assertTrue(leaves, "no world_state gate: %s" % ev["id"])
            for leaf in leaves:
                self.assertLessEqual(set(leaf["in"]), states, ev["id"])
            kinds = {n["kind"] for n in nodes}
            if ev["id"] == "m13_world_layoff_notice":
                self.assertIn("employed", kinds)

    def test_choices_free_and_effects(self):
        for ev in _draft_events():
            choices = ev["choices"]
            self.assertGreaterEqual(len(choices), 2, ev["id"])
            free = 0
            for c in choices:
                self.assertTrue(c["id"] and c["label"]
                                and c["outcome_text"], ev["id"])
                cost = c.get("cost") or {}
                self.assertGreaterEqual(cost.get("money", 0), 0, ev["id"])
                if cost.get("money", 0) == 0:
                    free += 1
                effects = c.get("effects") or {}
                for key, value in effects.items():
                    self.assertIn(key, _ALLOWED_EFFECTS, (ev["id"], key))
                    if key == "stats":
                        self.assertLessEqual(set(value), _STAT_KEYS,
                                             (ev["id"], c["id"]))
            self.assertGreaterEqual(free, 1,
                                    "%s: no free option" % ev["id"])

    def test_child_events_are_child_true(self):
        for ev in _draft_events():
            if "_child_" in ev["id"]:
                self.assertLessEqual(ev["conditions"]["max_age"], 12,
                                     ev["id"])
                self.assertGreaterEqual(ev["conditions"]["min_age"], 4,
                                        ev["id"])

    def test_landlord_events_gated_on_tenancy(self):
        # Codex M13 review finding 2
        for eid in ("m13_world_landlord_sympathy",
                    "m13_world_boom_landlord"):
            ev = next(e for e in _draft_events() if e["id"] == eid)
            nodes = []
            _cond_nodes(ev["conditions"], nodes)
            gates = [n for n in nodes if n["kind"] == "asset_state"]
            self.assertTrue(gates, "%s: no tenancy gate" % eid)
            self.assertTrue(all(g.get("state") == "renting"
                                for g in gates), eid)

    def test_teen_event_claims_no_employment_or_moved_money(self):
        # Codex M13 review finding 3: the teen event is an opportunity,
        # not an invented job — no payslip, no shifted money, and no
        # assumed living mother
        ev = next(e for e in _draft_events()
                  if e["id"] == "m13_world_teen_first_job")
        blob = json.dumps(ev).lower()
        for banned in ("payslip", "weekend job", "my mother",
                       "your first proper"):
            self.assertNotIn(banned, blob)
        for c in ev["choices"]:
            self.assertNotIn("money", (c.get("effects") or {}),
                             "%s:%s claims moved money"
                             % (ev["id"], c["id"]))
            self.assertNotIn("money", (c.get("cost") or {}),
                             "%s:%s claims a price" % (ev["id"], c["id"]))

    def test_no_event_assumes_unguaranteed_facts(self):
        # re-read pass (Codex M13 review): no text may assume a job,
        # tenancy or a specific living relative its conditions do not
        # guarantee
        import re
        def cond_kinds(ev):
            nodes = []
            _cond_nodes(ev["conditions"], nodes)
            return {n["kind"] for n in nodes}
        for ev in _draft_events():
            blob = json.dumps(ev).lower()
            kinds = cond_kinds(ev)
            if "employed" not in kinds:
                for banned in ("my boss", "my manager", "my job",
                               "my payslip", "my salary"):
                    self.assertNotIn(banned, blob,
                                     "%s assumes a job" % ev["id"])
            if "asset_state" not in kinds:
                self.assertNotIn("your landlord", blob,
                                 "%s assumes a tenancy" % ev["id"])
            for rel in ("my mother", "my father", "my wife", "my husband",
                        "my partner "):
                self.assertNotIn(rel, blob,
                                 "%s assumes a living relative"
                                 % ev["id"])


if __name__ == "__main__":
    unittest.main()
