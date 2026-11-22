"""M6 chain/outcome event paths (Kimi C).

record_consequence chains resolve through the REAL resolve boundary
(A's registered domain applier records the consequence at resolve
time); completion outcomes gate on the project_done leaf and serve
once through m6_outcomes_phase (env['m6_outcomes_served'], ruling 7).

Run: python3 -m unittest tests.test_rules_m6_events
"""

import os
import random
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game import events as event_mod  # noqa: E402
from src.game.service import GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Alex", "last_name": "Rivers",
           "gender": "Male", "country": "Australia", "seed": 11}


def _engine():
    return event_mod.EventEngine(event_mod.load_event_files())


def _m6_events():
    return [e for e in _engine().events
            if e["id"].startswith(("m6_", "prj_out_"))]


class ChainInvariantTests(unittest.TestCase):
    def test_source_keys_unique_per_choice(self):
        keys = set()
        for ev in _m6_events():
            if not ev["id"].startswith("m6_"):
                continue
            for c in ev["choices"]:
                rc = (c.get("effects") or {}).get("record_consequence")
                if not rc:
                    continue
                self.assertEqual(
                    rc["source_key"],
                    "chain:%s:%s" % (ev["id"], c["id"]))
                self.assertNotIn(rc["source_key"], keys)
                keys.add(rc["source_key"])
                self.assertTrue(1 <= rc["due_age_offset"] <= 10)
                self.assertGreaterEqual(
                    len(rc["journal_text"].split()), 6)
        self.assertGreaterEqual(len(keys), 8)  # >=8 planting choices

    def test_every_chain_has_a_free_exit(self):
        for ev in _m6_events():
            if not ev["id"].startswith("m6_"):
                continue
            free = [c for c in ev["choices"]
                    if (c.get("cost") or {}).get("money", 0) == 0]
            self.assertTrue(free, ev["id"])
            for c in ev["choices"]:
                self.assertGreaterEqual(
                    len(c["outcome_text"].split()), 6,
                    "%s:%s" % (ev["id"], c["id"]))

    def test_outcomes_free_and_actor_only(self):
        outcomes = [e for e in _m6_events()
                    if e["id"].startswith("prj_out_")]
        self.assertEqual(len(outcomes), 15)
        for ev in outcomes:
            self.assertEqual(set(ev.get("roles") or {}), {"actor"})
            for c in ev["choices"]:
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0,
                                 "%s:%s must be free" % (ev["id"],
                                                         c["id"]))
            leaf = (ev.get("conditions") or {}).get("all")
            self.assertTrue(any(n.get("kind") == "project_done"
                                and n.get("catalogue_id")
                                for n in leaf or []), ev["id"])


@unittest.skipUnless(
    bool(shutil.which("python3")), "python available")
class ChainResolveTests(unittest.TestCase):
    """The real resolve boundary records the consequence (A's seam)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-chains-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _resolve_event(self, event_id, choice_id):
        ev = next(e for e in _engine().events if e["id"] == event_id)
        env = self.svc._load(self.gid)
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        v3ctx = event_mod.GameContext(env, self.svc)
        pending = event_mod.EventEngine.instantiate3(
            ev, 1, random.Random(1), v3ctx)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % choice_id))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   random.Random(2))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_keep_letter_records_due_consequence(self):
        result, env = self._resolve_event("m6_mem_buried_letter", "keep")
        csn = (env.get("consequences") or {}).get("entries") or {}
        hit = [c for c in csn.values()
               if c.get("source_key")
               == "chain:m6_mem_buried_letter:keep"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["due_age"], 28)  # 20 + 8
        self.assertEqual(hit[0]["status"], "pending")
        # the present-tense beat journaled too
        texts = [e["text"] for e in result["events"]]
        self.assertTrue(any("drawer" in t or "letter" in t for t in texts))

    def test_non_planting_choice_records_nothing(self):
        _, env = self._resolve_event("m6_mem_buried_letter", "burn")
        csn = (env.get("consequences") or {}).get("entries") or {}
        self.assertFalse(csn)

    def test_replay_same_key_identical_is_idempotent(self):
        self._resolve_event("m6_mem_kept_diaries", "keep")
        # undo + replay path: recording the same key again (identical)
        # must not duplicate the reward
        env = self.svc._load(self.gid)
        from src.game.features.projects import consequences as csn_mod
        before = len((env.get("consequences") or {}).get("entries") or {})
        csn_mod.record_consequence(
            env, env["player"],
            source_key="chain:m6_mem_kept_diaries:keep",
            due_age_offset=4, effects={"happiness": 3},
            journal_text="I finally reread the diaries I kept, and the "
                         "person who wrote them sent a message forward "
                         "in time that arrived on schedule.")
        after = len((env.get("consequences") or {}).get("entries") or {})
        self.assertEqual(before, after)


@unittest.skipUnless(
    bool(shutil.which("python3")), "python available")
class OutcomePhaseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-outcomes-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _complete_violin(self):
        env = self.svc._load(self.gid)
        env.setdefault("projects", {"schema_version": 1, "next_num": 2,
                                    "entries": {}, "overcommit":
                                    {"active": False}})
        env["projects"]["entries"]["pr_1"] = {
            "project_id": "pr_1", "catalogue_id": "learn_violin",
            "label": "Learning the violin", "status": "completed",
            "progress": 156, "required": 156, "hours_per_week": 4,
            "started_turn": "t_000001", "due_turn": None,
            "tradeoff": False, "outcome_ref": "prj_out_learn_violin"}
        self.svc._save(env)

    def test_outcome_serves_once(self):
        self._complete_violin()
        env = self.svc._load(self.gid)
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        result = ra.m6_outcomes_phase(ctx, random.Random(1))
        self.svc._save(env)
        pending = result.get("pending_decision")
        self.assertIsNotNone(pending)
        self.assertEqual(pending["event_id"], "prj_out_learn_violin")
        env = self.svc._load(self.gid)
        served = env.get("m6_outcomes_served") or {}
        self.assertIn("prj_out_learn_violin",
                      served.get(env["player"].person_id) or [])
        # second call: nothing left to serve
        ctx = RuleContext(env, self.svc)
        result = ra.m6_outcomes_phase(ctx, random.Random(1))
        self.assertIsNone(result.get("pending_decision"))

    def test_outcome_resolves_with_free_reward(self):
        self._complete_violin()
        env = self.svc._load(self.gid)
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        result = ra.m6_outcomes_phase(ctx, random.Random(1))
        self.svc._save(env)
        pending = result["pending_decision"]
        env = self.svc._load(self.gid)
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        money_before = env["player"].money
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_busk"))
        resolve_result = ra.resolve_choice(ctx, pending, option["id"],
                                           {}, random.Random(3))
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        rule_adapter.post_money_entries(env, self.svc,
                                        env["turn"]["turn_id"],
                                        env["player"].age,
                                        resolve_result.get(
                                            "money_entries"))
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].money, money_before + 90)


if __name__ == "__main__":
    unittest.main()
