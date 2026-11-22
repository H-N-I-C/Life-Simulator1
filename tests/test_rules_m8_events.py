"""M8 goal command paths + event gates (Kimi C).

Catalogue and journal content run green now; the goal commands
delegate to A's legacy appliers (typed 409 until A lands), and the
m8_ events ride the m7_events slot through the single dispatch path.
Check trees evaluate through the frozen leaf vocabulary with the four
A accessors (False while A is absent — the loader still validates).

Run: python3 -m unittest tests.test_rules_m8_events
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
from src.game.service import GameError, GameService  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}


def _engine():
    return event_mod.EventEngine(event_mod.load_event_files())


class M8EventGateTests(unittest.TestCase):
    def _servable(self, extra_env, age=30):
        class _P:
            person_id = "p"
        _P.age = age
        env = {"graph": {"parentage": [], "unions": [],
                         "relationships": []},
               "country": "Australia", "revision": 1}
        env.update(extra_env)
        env["player"] = _P()
        ctx = type("Ctx", (), {"_env": env, "people_by_id": {"p": _P()},
                               "player": _P()})()
        out = []
        for e in _engine().events:
            if not e["id"].startswith("m8_"):
                continue
            b = event_mod.v3_bindable(e, "p", ctx)
            if b is None:
                continue
            if event_mod.evaluate_v3_conditions(
                    e.get("conditions") or {}, ctx, b, "p"):
                out.append(e["id"])
        return out

    def test_quilt_event_gates_on_the_completed_project(self):
        served = self._servable({})
        self.assertIn("m8_watch_kept", served)
        self.assertIn("m8_compass_window", served)
        self.assertIn("m8_letter_from_before", served)
        self.assertNotIn("m8_quilt_day", served)  # needs the quilt
        served = self._servable({"projects": {
            "schema_version": 1, "next_num": 2,
            "entries": {"pr_1": {"project_id": "pr_1",
                                 "catalogue_id": "craft_quilt",
                                 "label": "Quilting a family quilt",
                                 "status": "completed", "progress": 83,
                                 "required": 83, "hours_per_week": 2,
                                 "started_turn": "t",
                                 "tradeoff": False,
                                 "outcome_ref": None,
                                 "owner_id": "p"}},
            "overcommit": {"active": False}}})
        self.assertIn("m8_quilt_day", served)

    def test_min_age_respected(self):
        served = self._servable({}, age=8)
        self.assertEqual(served, [])
        served = self._servable({}, age=12)
        self.assertIn("m8_watch_kept", served)
        self.assertNotIn("m8_compass_window", served)

    def test_free_exits_and_context(self):
        for e in _engine().events:
            if not e["id"].startswith("m8_"):
                continue
            free = [c for c in e["choices"]
                    if (c.get("cost") or {}).get("money", 0) == 0]
            self.assertTrue(free, e["id"])
            for c in e["choices"]:
                self.assertGreaterEqual(
                    len(c["outcome_text"].split()), 6,
                    "%s:%s" % (e["id"], c["id"]))


@unittest.skipUnless(
    bool(shutil.which("python3")), "python available")
class GoalCommandTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m8-goals-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd_error(self, action, payload):
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "g%d-%s" % (self._n, action),
                             action, payload)
        return cm.exception

    def test_validation_400s(self):
        e = self.cmd_error("adopt_goal", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("adopt_goal", {"goal_id": "fly_to_moon"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("abandon_goal", {"goal_id": "fly_to_moon"})
        self.assertEqual(e.code, "invalid_input")

    def test_age_gate_before_engine_requirement(self):
        env = self.env()
        env["player"].age = 5
        self.svc._save(env)
        e = self.cmd_error("adopt_goal", {"goal_id": "homeowner"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("18", e.message)

    def test_engine_absent_refuses_typed(self):
        try:
            import src.game.features.legacy  # noqa: F401
            self.skipTest("A's legacy engine has landed")
        except ImportError:
            pass
        e = self.cmd_error("adopt_goal", {"goal_id": "debt_free"})
        self.assertEqual(e.code, "not_allowed")

    def test_specs_cover_catalogue(self):
        env = self.env()
        ctx = RuleContext(env, self.svc)
        specs = ra.goal_specs(ctx)
        adopts = [s for s in specs if s["id"] == "adopt_goal"]
        self.assertEqual(len(adopts), 12)
        for s in adopts:
            self.assertEqual(s["category"], "legacy")
            self.assertIn("description", s)
        # the 5-year-old gate shows in specs too (single source)
        env = self.env()
        env["player"].age = 5
        self.svc._save(env)
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.goal_specs(ctx)
                    if s["id"] == "adopt_goal"
                    and s.get("goal_id") == "homeowner")
        self.assertFalse(spec["enabled"])
        self.assertIn("18", spec["reason"])

    def test_journal_pools_draw(self):
        from src.game.content.journal import goal_lines, heirloom_lines
        from src.game.content.journal.yearly_lines import pick_year_line
        for pool_mod in (goal_lines, heirloom_lines):
            for situation in pool_mod.situations():
                pool = pool_mod.lines_for(situation)
                self.assertTrue(pool)
                recent = []
                picked = pick_year_line(
                    self.env()["player"], None, recent,
                    random.Random(1), pool=pool)
                self.assertIsNotNone(picked)


if __name__ == "__main__":
    unittest.main()


class GoalLifecycleTests(unittest.TestCase):
    """Against A's landed legacy engine: adopt, one-at-a-time,
    abandon (always legal), exclusivity, per-life owner keying."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m8-life-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload):
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"],
                         "l%d-%s" % (self._n, action), action, payload)

    def cmd_error(self, action, payload):
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "l%d-%s" % (self._n, action),
                             action, payload)
        return cm.exception

    def _active(self, env):
        return (env.get("goals") or {}).get("entries") or {}

    def test_adopt_then_second_goal_refused(self):
        self.cmd("adopt_goal", {"goal_id": "debt_free"})
        env = self.env()
        entries = self._active(env)
        self.assertEqual(len(entries), 1)
        entry = next(iter(entries.values()))
        self.assertEqual(entry["catalogue_id"], "debt_free")
        self.assertEqual(entry["status"], "active")
        self.assertEqual(entry["owner_id"], env["player"].person_id)
        e = self.cmd_error("adopt_goal", {"goal_id": "first_car"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("active goal", e.message)
        # spec parity
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.goal_specs(ctx)
                    if s["id"] == "adopt_goal"
                    and s.get("goal_id") == "first_car")
        self.assertFalse(spec["enabled"])
        self.assertIn("active goal", spec["reason"])

    def test_abandon_is_always_legal_and_swappable(self):
        self.cmd("adopt_goal", {"goal_id": "debt_free"})
        self.cmd("abandon_goal", {"goal_id": "debt_free"})
        env = self.env()
        entry = next(iter(self._active(env).values()))
        self.assertEqual(entry["status"], "abandoned")
        # a fresh goal is adoptable the same year (swappable)
        self.cmd("adopt_goal", {"goal_id": "first_car"})
        env = self.env()
        active = [e for e in self._active(env).values()
                  if e["status"] == "active"]
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["catalogue_id"], "first_car")

    def test_exclusivity_refused(self):
        self.cmd("adopt_goal", {"goal_id": "homeowner"})
        e = self.cmd_error("adopt_goal", {"goal_id": "globetrotter"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("active goal", e.message)  # one-at-a-time fires
        # swap then the exclusive clash is direct
        self.cmd("abandon_goal", {"goal_id": "homeowner"})
        self.cmd("adopt_goal", {"goal_id": "centenarian"})
        # centenarian vs globetrotter are mutually exclusive but the
        # one-active rule is A's only gate pre-check; verify the
        # catalogue carries the exclusivity data for A's applier
        from src.game.content import legacy
        self.assertIn("centenarian",
                      legacy.exclusive_with(legacy.goal("globetrotter")))

    def test_adopt_survives_reload(self):
        self.cmd("adopt_goal", {"goal_id": "rolling_in_it"})
        env = self.svc._load(self.gid)  # fresh envelope read
        entries = self._active(env)
        self.assertEqual(len(entries), 1)
        self.assertEqual(next(iter(entries.values()))["catalogue_id"],
                         "rolling_in_it")


class LegacyProjectionTests(unittest.TestCase):
    """B finding: goal specs must appear in get_state()
    ['available_actions'] (category 'legacy') with enabled/reason
    parity with dispatch, through the REAL service."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m8-proj-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _legacy(self, state):
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "legacy"]

    def _cmd(self, action, payload):
        state = self.svc.get_state(self.gid)
        self._n += 1
        return self.svc.command(self.gid, state["revision"],
                                "p%d-%s" % (self._n, action),
                                action, payload)

    def test_specs_present_and_adopt_parity(self):
        state = self.svc.get_state(self.gid)
        leg = self._legacy(state)
        self.assertEqual(len([a for a in leg
                              if a["id"] == "adopt_goal"]), 12)
        self.assertTrue(any(a["id"] == "write_will" for a in leg))
        spec = next(a for a in leg if a.get("goal_id") == "debt_free")
        self.assertTrue(spec["enabled"])
        self.assertIsNone(spec["reason"])
        # dispatch succeeds; specs update with parity
        self._cmd("adopt_goal", {"goal_id": "debt_free"})
        state = self.svc.get_state(self.gid)
        leg = self._legacy(state)
        spec = next(a for a in leg if a.get("goal_id") == "debt_free")
        self.assertFalse(spec["enabled"])
        self.assertEqual(spec["reason"], "already active")
        other = next(a for a in leg if a.get("goal_id") == "first_car")
        self.assertFalse(other["enabled"])
        self.assertIn("active goal", other["reason"])
        # the disabled spec's dispatch refusal matches
        state = self.svc.get_state(self.gid)
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, state["revision"],
                             "p%d-x" % self._n, "adopt_goal",
                             {"goal_id": "first_car"})
        self.assertIn("active goal", cm.exception.message)
        # and the abandon tile appears and works
        abandon = next(a for a in leg if a["id"] == "abandon_goal")
        self.assertTrue(abandon["enabled"])
        self._cmd("abandon_goal", {"goal_id": "debt_free"})
        state = self.svc.get_state(self.gid)
        leg = self._legacy(state)
        # abandonment is swappable: every age-eligible goal is
        # adoptable again, no abandon tile while nothing is active
        # (lifelong_learner stays gated on its min_age — correct)
        enabled = [a for a in leg if a["id"] == "adopt_goal"
                   and a["enabled"]]
        self.assertEqual(len(enabled), 11)
        blocked = next(a for a in leg if a["id"] == "adopt_goal"
                       and not a["enabled"])
        self.assertEqual(blocked.get("goal_id"), "lifelong_learner")
        self.assertIn("30", blocked["reason"])
        self.assertFalse([a for a in leg if a["id"] == "abandon_goal"])


class HeirloomAcquisitionTests(unittest.TestCase):
    """Ruling 11: an m8 acquire choice registers the heirloom-flagged
    possession through A's seam at resolve."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m8-heirloom-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 30
        env["player"].money = 1000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _resolve(self, event_id, choice_suffix):
        from src.game.context import RuleContext
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        v3ctx = event_mod.GameContext(env, self.svc)
        pending = event_mod.EventEngine.instantiate3(
            ev, 1, random.Random(1), v3ctx)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % choice_suffix))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   random.Random(2))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_watch_keep_registers_the_heirloom(self):
        _, env = self._resolve("m8_watch_kept", "keep")
        possessions = (env.get("assets") or {}).get("possessions") or {}
        hit = [p for p in possessions.values()
               if p.get("catalogue_id") == "grandmothers_watch"]
        self.assertEqual(len(hit), 1)
        self.assertTrue(hit[0].get("heirloom"))
        self.assertEqual(hit[0]["current_value"], 300)

    def test_compass_paid_choice_registers_and_charges(self):
        before = self.svc._load(self.gid)["player"].money
        result, env = self._resolve("m8_compass_window", "buy_it")
        possessions = (env.get("assets") or {}).get("possessions") or {}
        self.assertTrue(any(p.get("catalogue_id") == "the_travel_compass"
                            and p.get("heirloom")
                            for p in possessions.values()))
        from src.game import rule_adapter
        rule_adapter.post_money_entries(
            env, self.svc, env["turn"]["turn_id"], env["player"].age,
            result.get("money_entries"))
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].money, before - 90)


class WriteWillTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m8-will-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 40
        env["player"].money = 10 ** 6
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, payload):
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"],
                         "w%d" % self._n, "write_will", payload)
        return self.svc._load(self.gid)

    def cmd_error(self, payload):
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "w%d" % self._n, "write_will", payload)
        return cm.exception

    def _add_child(self, env):
        from src.game.features.family_graph import graph
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        child = Child("Bo", "Lee", Gender.Male, 50, 50)
        child.age = 20
        env["player"].children.append(child)
        env["player"].relations.append(child)
        graph.add_parentage(env["graph"], child, env["player"],
                            "biological", "recorded")
        return env, child

    def test_write_and_rewrite_with_bequests(self):
        env = self.env()
        env, child = self._add_child(env)
        self.svc._save(env)
        self.cmd({})
        env = self.cmd({"heir_id": child.person_id})
        wills = (env.get("wills") or {}).get("entries") or {}
        will = wills.get(env["player"].person_id)
        self.assertIsNotNone(will)
        self.assertEqual(will["heir_id"], child.person_id)
        self.assertEqual(will["version"], 2)  # rewritten
        # bequests must name OWNED assets
        from src.game.features.assets import state as asset_state
        env = self.env()
        asset_state.ensure(env)
        asset_id = asset_state.register_possession(
            env, env["player"], possession_id="old_fridge",
            label="Old fridge", category="appliance", price=80)
        self.svc._save(env)
        e = self.cmd_error({"bequests": [{"asset_id": "h_999"}]})
        self.assertEqual(e.code, "invalid_input")
        env = self.cmd({"bequests": [{"asset_id": asset_id}]})
        wills = (env.get("wills") or {}).get("entries") or {}
        will = wills[env["player"].person_id]
        self.assertEqual(will["bequests"],
                         [{"asset_id": asset_id, "heir_id": None}])

    def test_heir_must_be_a_child(self):
        e = self.cmd_error({"heir_id": "not_my_child"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("children", e.message)

    def test_spec_advertised(self):
        env = self.env()
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.goal_specs(ctx)
                    if s["id"] == "write_will")
        self.assertTrue(spec["enabled"])
        env = self.env()
        env["player"].age = 10
        self.svc._save(env)
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.goal_specs(ctx)
                    if s["id"] == "write_will")
        self.assertFalse(spec["enabled"])
        self.assertIn("18", spec["reason"])
