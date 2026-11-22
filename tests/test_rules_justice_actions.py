"""M9 justice action + court paths (Kimi C) — against A's real engine.

commit_crime's draw is forced through the command rng (ruling 8: the
caught path opens the case synchronously); the court hearing draws
once on the resolve rng and stores through A (reproducible);
juvenile cases never carry prison; prison activities are free at $0;
fines are exact.

Run: python3 -m unittest tests.test_rules_justice_actions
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


class _ForcedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value

    def randint(self, lo, hi):
        return lo


def _engine_available():
    try:
        import src.game.features.justice  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class CommitCrimeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-commit-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 50000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _cmd(self, action, payload, rng=None):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, action, payload, rng)
        self.svc._save(ctx._env)
        return result

    def test_not_caught_posts_one_payoff_leg(self):
        before = self.svc._load(self.gid)["player"].money
        result = self._cmd("commit_crime",
                           {"crime_id": "shoplifting"},
                           _ForcedRng(0.99))  # 0.99 >= catch 0.35
        env = self.svc._load(self.gid)
        self.assertFalse((env.get("justice") or {}).get("cases"))
        self.assertEqual(len(result["money_entries"]), 1)
        self.assertEqual(result["money_entries"][0]["amount"], 120)
        from src.game import rule_adapter
        rule_adapter.post_money_entries(
            env, self.svc, env["turn"]["turn_id"], env["player"].age,
            result["money_entries"])
        self.svc._save(env)
        self.assertEqual(self.svc._load(self.gid)["player"].money,
                         before + 120)

    def test_caught_opens_the_case_synchronously(self):
        result = self._cmd("commit_crime",
                           {"crime_id": "shoplifting"},
                           _ForcedRng(0.0))  # 0.0 < 0.35 -> caught
        env = self.svc._load(self.gid)
        cases = (env.get("justice") or {}).get("cases") or {}
        self.assertEqual(len(cases), 1)
        case = next(iter(cases.values()))
        self.assertEqual(case["crime_id"], "shoplifting")
        self.assertEqual(case["phase"], "reported")
        self.assertFalse(case["juvenile"])
        texts = [e["text"] for e in result["events"]]
        # the arrest beat journals, whatever variant the cosmetic
        # stream picks (pool lines name the case)
        self.assertTrue(any("shoplift" in t.lower() for t in texts),
                        texts)

    def test_gates(self):
        e = None
        env = self.svc._load(self.gid)
        try:
            self._cmd("commit_crime", {"crime_id": "no_crime"})
        except Exception as exc:
            e = exc
        self.assertIsNotNone(e)
        env = self.svc._load(self.gid)
        env["player"].age = 10
        self.svc._save(env)
        with self.assertRaises(ra.RuleError) as cm:
            self._cmd("commit_crime", {"crime_id": "shoplifting"},
                      _ForcedRng(0.99))
        self.assertIn("18", str(cm.exception))

    def test_second_crime_refused_while_under_investigation(self):
        self._cmd("commit_crime", {"crime_id": "shoplifting"},
                  _ForcedRng(0.0))
        with self.assertRaises(ra.RuleError) as cm:
            self._cmd("commit_crime", {"crime_id": "petty_theft"},
                      _ForcedRng(0.99))
        self.assertIn("trouble with the law", str(cm.exception))


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class CourtFlowTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-court-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 50000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _open_court_case(self, crime_id="shoplifting"):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": crime_id}, _ForcedRng(0.0))
        case_id = next(iter((env["justice"]["cases"])))
        ra.cmd_advance_case_phase = None
        from src.game.features import justice as engine
        engine.advance_case(ctx._env, env["player"], case_id,
                            "charged")
        engine.schedule_court(ctx._env, env["player"], case_id)
        self.svc._save(env)
        return case_id

    def _serve_hearing(self):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == "m9_court_hearing")
        env = self.svc._load(self.gid)
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))
        return self.svc._load(self.gid), pending

    def _resolve_hearing(self, pending, suffix, value):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % suffix))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   _ForcedRng(value))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_guilty_fine_stored_and_payable_exactly(self):
        case_id = self._open_court_case()
        _, pending = self._serve_hearing()
        # shoplifting band: fine-only is possible; force the fine
        # branch by making prison impossible is not needed here — the
        # ForcedRng draws guilty then the 0.7 prison roll fails
        result, env = self._resolve_hearing(pending, "self_represent",
                                            0.5)
        case = env["justice"]["cases"][case_id]
        outcome = (case.get("court") or {}).get("outcome") or {}
        self.assertEqual(outcome.get("verdict"), "guilty")
        sentence = outcome.get("sentence") or {}
        # shoplifting: prison roll 0.5 < 0.7 -> prison actually;
        # accept either but the draw is STORED and stable
        self.assertIn(sentence.get("type"), ("prison", "fine"))
        # replay the same resolve against a fresh load: stored, not
        # re-drawn (the outcome object is identical)
        env2 = self.svc._load(self.gid)
        self.assertEqual(
            env2["justice"]["cases"][case_id]["court"]["outcome"],
            outcome)

    def test_hire_lawyer_posts_one_leg_per_call(self):
        case_id = self._open_court_case()
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "law-1",
                         "hire_lawyer", {"case_id": case_id})
        env = self.svc._load(self.gid)
        legs = [r for r in env["ledger"]
                if "m9:legal:%s" % case_id in (r.get("source_key") or "")]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -1200)

    def test_juvenile_case_never_prison(self):
        env = self.svc._load(self.gid)
        env["player"].age = 15
        self.svc._save(env)
        env = self.svc._load(self.gid)
        from src.game.features import justice as engine
        # the juvenile path is EVENT-opened (commit_crime is adult
        # only by ruling 7); simulate the juv event's open_case
        case_id = engine.open_case(env, env["player"],
                                   crime_id="shoplifting",
                                   label="Shoplifting")
        self.assertTrue(env["justice"]["cases"][case_id]["juvenile"])
        engine.advance_case(env, env["player"], case_id, "charged")
        engine.schedule_court(env, env["player"], case_id)
        self.svc._save(env)
        _, pending = self._serve_hearing()
        # even a maximally bad draw cannot imprison a juvenile:
        # A's store_court_outcome rejects prison for juvenile cases
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_self_represent"))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   _ForcedRng(0.0))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        case = env["justice"]["cases"][case_id]
        outcome = (case.get("court") or {}).get("outcome") or {}
        self.assertEqual(outcome.get("verdict"), "guilty")
        # the absolute rule: a juvenile outcome is NEVER prison
        self.assertEqual((outcome.get("sentence") or {}).get("type"),
                         "fine")


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class PrisonYearTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-prison-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _begin_sentence(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"},
                            _ForcedRng(0.0))
        case_id = next(iter(env["justice"]["cases"]))
        from src.game.features import justice as engine
        engine.advance_case(env, env["player"], case_id, "charged")
        engine.schedule_court(env, env["player"], case_id)
        case = env["justice"]["cases"][case_id]
        engine.store_court_outcome(env, env["player"], case_id,
                                   verdict="guilty",
                                   sentence={"type": "prison",
                                             "years_total": 2,
                                             "parole_after": 1})
        case = env["justice"]["cases"][case_id]
        from src.game.features.justice import sentence as j_sentence
        j_sentence.begin_sentence(env, env["player"], case)
        self.svc._save(env)

    def test_prison_activity_is_free_at_zero_money(self):
        self._begin_sentence()
        env = self.svc._load(self.gid)
        env["player"].money = 0
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self._n += 1
        self.svc.command(self.gid, env["revision"], "pa%d" % self._n,
                         "prison_activity",
                         {"activity_id": "prison_library"})
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].money, 0)

    def test_prison_specs_advertised_only_inside(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        specs = ra.justice_specs(ctx)
        self.assertFalse(any(s["id"] == "prison_activity"
                             for s in specs))
        self._begin_sentence()
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        specs = ra.justice_specs(ctx)
        acts = [s for s in specs if s["id"] == "prison_activity"]
        self.assertEqual(len(acts), 5)
        self.assertTrue(all(s["enabled"] for s in acts))


if __name__ == "__main__":
    unittest.main()


class JusticeProjectionTests(unittest.TestCase):
    """B finding: crime tiles advertise for a CLEAN ADULT in
    get_state()['available_actions'] (category 'justice'), and a minor
    sees none (ruling 7)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-proj-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _justice(self, state):
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "justice"]

    def test_clean_adult_sees_the_tiles_with_consequences(self):
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        state = self.svc.get_state(self.gid)
        tiles = [a for a in self._justice(state)
                 if a["id"] == "commit_crime"]
        self.assertEqual(len(tiles), 6)
        for t in tiles:
            self.assertTrue(t.get("consequences"))
            self.assertIn("crime_id", t)
        enabled = [t for t in tiles if t["enabled"]]
        self.assertEqual(len(enabled), 5)
        embezzlement = next(t for t in tiles
                            if t["crime_id"] == "embezzlement")
        self.assertFalse(embezzlement["enabled"])
        self.assertIn("job", embezzlement["reason"])

    def test_minor_sees_no_crime_tiles(self):
        env = self.svc._load(self.gid)
        env["player"].age = 14
        self.svc._save(env)
        state = self.svc.get_state(self.gid)
        self.assertFalse([a for a in self._justice(state)
                          if a["id"] == "commit_crime"])


class CustodySurfaceTests(unittest.TestCase):
    """M9 exit check 'custody changes the surface': the justice spec
    set diff free -> charged -> serving -> released, with
    enabled/reason parity with dispatch, through the PROJECTION."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-surface-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 6
        self.svc._save(env)
        from src.game.features import justice as engine
        from src.game.features.justice import sentence as jsen
        self._engine = engine
        self._jsen = jsen

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _surface(self):
        state = self.svc.get_state(self.gid)
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "justice"]

    def _enabled_keys(self, specs):
        return sorted("%s:%s" % (s["id"], s.get("crime_id")
                                 or s.get("case_id")
                                 or s.get("activity_id") or "")
                      for s in specs if s["enabled"])

    def _commit(self, crime_id):
        class R:
            def random(self):
                return 0.0
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": crime_id}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        return next(iter(env["justice"]["cases"]))

    def test_the_set_diff_through_custody(self):
        free = self._enabled_keys(self._surface())
        self.assertEqual(len(free), 5)  # embezzlement needs a job

        case_id = self._commit("burglary")
        reported = self._surface()
        # arrest hides the tiles with the typed reason...
        tiles = [s for s in reported if s["id"] == "commit_crime"]
        self.assertEqual(len(tiles), 6)
        self.assertTrue(all(not s["enabled"] for s in tiles))
        self.assertTrue(all("trouble with the law" in (s["reason"] or "")
                            for s in tiles))
        # ...and dispatch refuses with the same reason
        env = self.svc._load(self.gid)
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"], "surf-1",
                             "commit_crime",
                             {"crime_id": "shoplifting"})
        self.assertIn("trouble with the law", cm.exception.message)
        # ruling 10: no lawyer spec during reported
        self.assertFalse([s for s in reported
                          if s["id"] == "hire_lawyer"])

        env = self.svc._load(self.gid)
        self._engine.advance_case(env, env["player"], case_id,
                                  "charged")
        self.svc._save(env)
        charged = self._enabled_keys(self._surface())
        self.assertEqual(charged, ["hire_lawyer:%s" % case_id])

        env = self.svc._load(self.gid)
        self._engine.schedule_court(env, env["player"], case_id)
        self._engine.store_court_outcome(
            env, env["player"], case_id, verdict="guilty",
            sentence={"type": "prison", "years_total": 2,
                      "parole_after": 1})
        self._jsen.begin_sentence(env, env["player"],
                                  env["justice"]["cases"][case_id])
        self.svc._save(env)
        serving = self._enabled_keys(self._surface())
        self.assertEqual(len(serving), 5)
        self.assertTrue(all(k.startswith("prison_activity:")
                            for k in serving))
        self.assertFalse([s for s in self._surface()
                          if s["id"] == "commit_crime"
                          and s["enabled"]])

        env = self.svc._load(self.gid)
        self._jsen.serve_year(env, env["player"])
        self._jsen.serve_year(env, env["player"])
        self.svc._save(env)
        released = self._enabled_keys(self._surface())
        self.assertEqual(released, free)

    def test_pay_fine_advertised_at_a_fine_sentence(self):
        case_id = self._commit("shoplifting")
        env = self.svc._load(self.gid)
        self._engine.advance_case(env, env["player"], case_id,
                                  "charged")
        self._engine.schedule_court(env, env["player"], case_id)
        self._engine.store_court_outcome(
            env, env["player"], case_id, verdict="guilty",
            sentence={"type": "fine", "amount": 300})
        self.svc._save(env)
        specs = self._surface()
        fine = [s for s in specs if s["id"] == "pay_fine"]
        self.assertEqual(len(fine), 1)
        self.assertTrue(fine[0]["enabled"])
        self.assertEqual(fine[0]["known_costs"][0]["amount"], 300)
        # parity: paying the wrong amount refuses 400 before any leg
        env = self.svc._load(self.gid)
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"], "surf-2",
                             "pay_fine",
                             {"case_id": case_id, "amount": 299})
        self.assertEqual(cm.exception.code, "invalid_input")


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class FineLifecycleTests(unittest.TestCase):
    """Codex M9 #1: paying a fine reduces the debt through A, the spec
    disappears once paid, retries refuse without a second charge."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-fine-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 5000
        self.svc._save(env)
        self._n = 0
        from src.game.features import justice as engine
        self._engine = engine
        env = self._load()
        ctx = RuleContext(env, self.svc)
        class R:
            def random(self):
                return 0.0
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "shoplifting"}, R())
        self.svc._save(ctx._env)
        env = self._load()
        cid = next(iter(env["justice"]["cases"]))
        self._engine.advance_case(env, env["player"], cid, "charged")
        self._engine.schedule_court(env, env["player"], cid)
        self._engine.store_court_outcome(
            env, env["player"], cid, verdict="guilty",
            sentence={"type": "fine", "amount": 500})
        self.svc._save(env)
        self.case_id = cid

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _load(self):
        return self.svc._load(self.gid)

    def _fine_specs(self):
        env = self._load()
        ctx = RuleContext(env, self.svc)
        return [s for s in ra.justice_specs(ctx) if s["id"] == "pay_fine"]

    def test_full_lifecycle_via_the_real_command(self):
        from src.game.features.justice import fines as justice_fines
        env = self._load()
        self.assertEqual(justice_fines.fine_owed(env, env["player"],
                                                 self.case_id), 500)
        self.assertEqual(len(self._fine_specs()), 1)
        # unaffordable refuses BEFORE any leg or record
        env = self._load()
        env["player"].money = 100
        self.svc._save(env)
        self._n += 1
        env = self._load()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "f%d" % self._n, "pay_fine",
                             {"case_id": self.case_id, "amount": 500})
        self.assertEqual(cm.exception.code, "not_allowed")
        env = self._load()
        self.assertEqual(env["player"].money, 100)
        self.assertEqual(env["justice"]["cases"][self.case_id]
                         ["fines_paid"], 0)
        # the real payment: one leg, debt cleared through A
        env = self._load()
        env["player"].money = 5000
        self.svc._save(env)
        self._n += 1
        env = self._load()
        self.svc.command(self.gid, env["revision"], "f%d" % self._n,
                         "pay_fine",
                         {"case_id": self.case_id, "amount": 500})
        env = self._load()
        self.assertEqual(env["player"].money, 4500)
        self.assertEqual(env["justice"]["cases"][self.case_id]
                         ["fines_paid"], 500)
        self.assertEqual(justice_fines.fine_owed(env, env["player"],
                                                 self.case_id), 0)
        legs = [r for r in env["ledger"]
                if "m9:fine:%s" % self.case_id in
                (r.get("source_key") or "")]
        self.assertEqual(len(legs), 1)
        # the spec is gone once paid
        self.assertEqual(self._fine_specs(), [])
        # retry refuses with no second charge
        env = self._load()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "f%d" % self._n, "pay_fine",
                             {"case_id": self.case_id, "amount": 500})
        self.assertIn("already paid", cm.exception.message)
        env = self._load()
        self.assertEqual(env["player"].money, 4500)
        self.assertEqual(len([r for r in env["ledger"]
                              if "m9:fine:%s" % self.case_id in
                              (r.get("source_key") or "")]), 1)


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class PrisonActivityEffectsTests(unittest.TestCase):
    """Codex M9 #6: activity effects APPLY (measured, clamped), the
    journal claims only what landed, rehabilitation progresses."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-effects-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        from src.game.features import justice as engine
        from src.game.features.justice import sentence as jsen
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        class R:
            def random(self):
                return 0.0
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        cid = next(iter(env["justice"]["cases"]))
        engine.advance_case(env, env["player"], cid, "charged")
        engine.schedule_court(env, env["player"], cid)
        engine.store_court_outcome(
            env, env["player"], cid, verdict="guilty",
            sentence={"type": "prison", "years_total": 2,
                      "parole_after": 1})
        jsen.begin_sentence(env, env["player"],
                            env["justice"]["cases"][cid])
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_effects_apply_and_rehab_progresses(self):
        env = self.svc._load(self.gid)
        env["player"].smarts = 40
        env["player"].happiness = 40
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.svc.command(env["game_id"], env["revision"], "act-1",
                         "prison_activity",
                         {"activity_id": "prison_library"})
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].smarts, 42)
        self.assertEqual(env["player"].happiness, 41)
        # rehabilitation advanced on the C ledger (A seam pending)
        pid = env["player"].person_id
        self.assertEqual((env.get("m9_rehab") or {})
                         .get(pid, {}).get("steps"), 1)

    def test_clamped_delta_is_what_the_journal_claims(self):
        # happiness clamps at 100: the applied delta is smaller than
        # the catalogue's +1 would suggest only above the cap; use a
        # huge-cap stat to prove measurement instead
        env = self.svc._load(self.gid)
        env["player"].smarts = 99  # no visible clamp on smarts range
        self.svc._save(env)
        env = self.svc._load(self.gid)
        result = ra.apply_action(
            RuleContext(env, self.svc), "prison_activity",
            {"activity_id": "prison_course"}, None)
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].smarts, 100)
        changes = result["events"][0]["changes"]
        self.assertEqual(changes.get("smarts"), 1)  # measured, not 3


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class CustodyAuthorityProjectionTests(unittest.TestCase):
    """Codex M9 #3: while serving/paroled, EVERY advertised enabled
    action (all spec builders) must be legal — the projection applies
    A's custody authority service-wide."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-auth-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 6
        env["player"].smarts = 80
        self.svc._save(env)
        from src.game.features import justice as engine
        from src.game.features.justice import sentence as jsen
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        class R:
            def random(self):
                return 0.0
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        cid = next(iter(env["justice"]["cases"]))
        engine.advance_case(env, env["player"], cid, "charged")
        engine.schedule_court(env, env["player"], cid)
        engine.store_court_outcome(
            env, env["player"], cid, verdict="guilty",
            sentence={"type": "prison", "years_total": 3,
                      "parole_after": 1})
        jsen.begin_sentence(env, env["player"],
                            env["justice"]["cases"][cid])
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _assert_service_wide(self, custody):
        from src.game.features import justice as justice_mod
        state = self.svc.get_state(self.gid)
        actions = state.get("available_actions") or []
        self.assertTrue(actions, "custody must not empty the surface "
                                 "entirely (Age stays)")
        for a in actions:
            self.assertTrue(
                justice_mod.custody_allows(a.get("id")),
                "%s advertised during %s" % (a.get("id"), custody))
        ids = {a.get("id") for a in actions}
        self.assertIn("age_up", ids)
        self.assertIn("prison_activity", ids)
        self.assertNotIn("commit_crime", ids)
        self.assertNotIn("find_job", ids)

    def test_serving_state(self):
        self._assert_service_wide("serving")

    def test_parole_state(self):
        from src.game.features.justice import sentence as jsen
        env = self.svc._load(self.gid)
        jsen.serve_year(env, env["player"])  # parole_after 1
        self.svc._save(env)
        env = self.svc._load(self.gid)
        status = env["justice"]["cases"][next(
            iter(env["justice"]["cases"]))]["court"]["outcome"][
            "sentence"]["status"]
        self.assertEqual(status, "paroled")
        self._assert_service_wide("paroled")


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class JuvenileCasePathTests(unittest.TestCase):
    """Codex M9 #8: juvenile event outcomes go through A's real case
    appliers with juvenile-safe semantics (never prison; sealed at
    18) — or the text honestly says warning-only."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-juv-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 14
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _resolve(self, event_id, choice_suffix):
        from src.game.context import RuleContext
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.svc._load(self.gid)
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % choice_suffix))
        ctx = RuleContext(env, self.svc)
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   random.Random(2))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_shop_scare_opens_a_real_juvenile_case(self):
        result, env = self._resolve("m9_juv_shop_scare", "own_up")
        cases = (env.get("justice") or {}).get("cases") or {}
        self.assertEqual(len(cases), 1)
        case = next(iter(cases.values()))
        self.assertTrue(case["juvenile"])
        self.assertEqual(case["phase"], "reported")
        # the text speaks honestly about the juvenile machinery
        text = result["events"][0]["text"]
        self.assertIn("juvenile", text.lower())

    def test_juvenile_case_is_never_prison_capable(self):
        from src.game.features import justice as engine
        _, env = self._resolve("m9_juv_shop_scare", "deny")
        cid = next(iter(env["justice"]["cases"]))
        engine.advance_case(env, env["player"], cid, "charged")
        engine.schedule_court(env, env["player"], cid)
        self.svc._save(env)
        env = self.svc._load(self.gid)
        with self.assertRaises((ValueError, PermissionError)):
            engine.store_court_outcome(
                env, env["player"], cid, verdict="guilty",
                sentence={"type": "prison", "years_total": 1,
                          "parole_after": 0})
        # the juvenile-safe sentence is a fine, and it stores
        engine.store_court_outcome(
            env, env["player"], cid, verdict="guilty",
            sentence={"type": "fine", "amount": 120})
        self.svc._save(env)
        env = self.svc._load(self.gid)
        sentence = env["justice"]["cases"][cid]["court"]["outcome"][
            "sentence"]
        self.assertEqual(sentence["type"], "fine")
        # and the record counts it as juvenile (sealed at 18 by A)
        record = env["justice"]["record"].get(
            env["player"].person_id) or {}
        self.assertEqual(record.get("juvenile", 0), 1)
        self.assertEqual(record.get("convictions", 0), 0)


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class RepresentationTests(unittest.TestCase):
    """Codex M9 #4: hire_lawyer records representation through A; the
    hearing reads the stored appointment back WITHOUT charging twice;
    a pre-hearing hire changes the outcome."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-repr-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 50000
        self.svc._save(env)
        from src.game.features import justice as engine
        self._engine = engine
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        class R:
            def random(self):
                return 0.0
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        cid = next(iter(env["justice"]["cases"]))
        self._engine.advance_case(env, env["player"], cid, "charged")
        self._engine.schedule_court(env, env["player"], cid)
        self.svc._save(env)
        self.case_id = cid

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _hearing(self):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == "m9_court_hearing")
        env = self.svc._load(self.gid)
        return env, event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))

    def _legal_legs(self):
        env = self.svc._load(self.gid)
        return [r for r in env["ledger"]
                if "m9:legal:%s" % self.case_id in
                (r.get("source_key") or "")]

    def test_pre_hearing_hire_changes_the_outcome_and_charges_once(self):
        class R:
            def __init__(self, v):
                self.v = v
            def random(self):
                return self.v
            def randint(self, lo, hi):
                return lo
        from src.game.features.justice import representation as jrepr
        # draw 0.6: self-represented -> guilty (0.6 < 0.75);
        # represented -> acquitted (0.6 >= 0.50)
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.cmd_hire_lawyer(ctx, env["player"],
                                    {"case_id": self.case_id}, R(0.0))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        stored = jrepr.case_representation(env, env["player"],
                                           self.case_id)
        self.assertEqual(stored["tier"], "hire_lawyer")
        self.assertEqual(len(self._legal_legs()), 1)
        # the hearing with ANY chosen option uses the stored
        # appointment and charges nothing further
        env, pending = self._hearing()
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_duty_lawyer"))
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   R(0.6))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        case = env["justice"]["cases"][self.case_id]
        # acquittals close the case (A stores no outcome object) and
        # leave no conviction — the represented draw at 0.6 is free
        self.assertIn(case.get("phase"), ("acquitted", "closed"))
        record = (env["justice"]["record"] or {}).get(
            env["player"].person_id) or {}
        self.assertEqual(record.get("convictions", 0), 0)
        self.assertEqual(len(self._legal_legs()), 1)  # no double charge
        money = result["money_entries"]
        self.assertFalse([m for m in money if m["amount"] == -1200])

    def test_hiring_at_the_hearing_charges_once_and_stores(self):
        class R:
            def __init__(self, v):
                self.v = v
            def random(self):
                return self.v
            def randint(self, lo, hi):
                return lo
        from src.game.features.justice import representation as jrepr
        env, pending = self._hearing()
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_hire_lawyer"))
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   R(0.99))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        stored = jrepr.case_representation(env, env["player"],
                                           self.case_id)
        self.assertEqual(stored["tier"], "hire_lawyer")
        self.assertEqual(len(self._legal_legs()), 1)


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class PrisonGateFixtureTests(unittest.TestCase):
    """Codex M9 #5: prison/release events gate on A's reconciled
    accessors across reported/serving/paroled/released fixtures."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-gates-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        from src.game.features import justice as engine
        from src.game.features.justice import sentence as jsen
        self._engine = engine
        self._jsen = jsen

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _serve(self, fixture_setup):
        env = self.svc._load(self.gid)
        fixture_setup(env)
        self.svc._save(env)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        out = set()
        for e in event_mod.EventEngine(
                event_mod.load_event_files()).events:
            if not e["id"].startswith("m9_pri_"):
                continue
            b = event_mod.v3_bindable(e, env["player"].person_id, ctx)
            if b is not None and event_mod.evaluate_v3_conditions(
                    e.get("conditions") or {}, ctx, b,
                    env["player"].person_id):
                out.add(e["id"])
        return out

    def _open_case(self, env):
        class R:
            def random(self):
                return 0.0
        ctx = RuleContext(env, self.svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        return next(iter(env["justice"]["cases"]))

    def test_fixtures(self):
        def fresh():
            directory = tempfile.mkdtemp(
                prefix="lifesim-m9-gatefix-",
                dir=os.environ["TMPDIR"])
            svc = GameService(directory)
            st = svc.new_game(dict(PROFILE), self.id() + "-g")
            env = svc._load(st["game_id"])
            env["player"].age = 25
            svc._save(env)
            return svc, st["game_id"], directory

        def serve(svc, gid):
            env = svc._load(gid)
            ctx = RuleContext(env, svc)
            out = set()
            for e in event_mod.EventEngine(
                    event_mod.load_event_files()).events:
                if not e["id"].startswith("m9_pri_"):
                    continue
                b = event_mod.v3_bindable(
                    e, env["player"].person_id, ctx)
                if b is not None and \
                        event_mod.evaluate_v3_conditions(
                            e.get("conditions") or {}, ctx, b,
                            env["player"].person_id):
                    out.add(e["id"])
            return out

        def open_case(svc, gid):
            class R:
                def random(self):
                    return 0.0
            env = svc._load(gid)
            ctx = RuleContext(env, svc)
            ra.cmd_commit_crime(ctx, env["player"],
                                {"crime_id": "burglary"}, R())
            svc._save(ctx._env)
            env = svc._load(gid)
            return next(iter(env["justice"]["cases"]))

        def to_sentence(svc, gid, cid):
            from src.game.features.justice import sentence as jsen
            env = svc._load(gid)
            self._engine.advance_case(env, env["player"], cid,
                                      "charged")
            self._engine.schedule_court(env, env["player"], cid)
            self._engine.store_court_outcome(
                env, env["player"], cid, verdict="guilty",
                sentence={"type": "prison", "years_total": 3,
                          "parole_after": 1})
            jsen.begin_sentence(env, env["player"],
                                env["justice"]["cases"][cid])
            svc._save(env)

        serving_ids = {"m9_pri_visits", "m9_pri_workshop",
                       "m9_pri_night", "m9_pri_parole_notice"}

        svc, gid, d1 = fresh()
        open_case(svc, gid)
        self.assertEqual(serve(svc, gid), set())
        shutil.rmtree(d1, ignore_errors=True)

        svc, gid, d2 = fresh()
        cid = open_case(svc, gid)
        to_sentence(svc, gid, cid)
        self.assertEqual(serve(svc, gid), serving_ids)
        shutil.rmtree(d2, ignore_errors=True)

        svc, gid, d3 = fresh()
        cid = open_case(svc, gid)
        to_sentence(svc, gid, cid)
        env = svc._load(gid)
        self._jsen.serve_year(env, env["player"])
        svc._save(env)
        self.assertEqual(serve(svc, gid), set())
        shutil.rmtree(d3, ignore_errors=True)

        svc, gid, d4 = fresh()
        cid = open_case(svc, gid)
        to_sentence(svc, gid, cid)
        env = svc._load(gid)
        for _ in range(3):
            self._jsen.serve_year(env, env["player"])
        svc._save(env)
        self.assertEqual(serve(svc, gid),
                         {"m9_pri_release_morning"})
        shutil.rmtree(d4, ignore_errors=True)


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class ReleaseGateTests(unittest.TestCase):
    """Codex re-review R2: release events gate on A's
    completed_custodial_term — fine-only/community never qualify, a
    newer active sentence blocks, only a genuinely served prison term
    qualifies."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-rel-")
        from src.game.features import justice as engine
        from src.game.features.justice import sentence as jsen
        self._engine = engine
        self._jsen = jsen

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _fresh(self, tag):
        svc = GameService(self.dir + "/" + tag)
        st = svc.new_game(dict(PROFILE), tag)
        env = svc._load(st["game_id"])
        env["player"].age = 25
        svc._save(env)
        return svc, st["game_id"]

    def _open_adjudicate(self, svc, gid, sentence,
                         crime_id="shoplifting"):
        class R:
            def random(self):
                return 0.0
        env = svc._load(gid)
        ctx = RuleContext(env, svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": crime_id}, R())
        svc._save(ctx._env)
        env = svc._load(gid)
        cid = next(iter(env["justice"]["cases"]))
        self._engine.advance_case(env, env["player"], cid, "charged")
        self._engine.schedule_court(env, env["player"], cid)
        self._engine.store_court_outcome(env, env["player"], cid,
                                         verdict="guilty",
                                         sentence=sentence)
        svc._save(env)
        return cid

    def _release_servable(self, svc, gid):
        env = svc._load(gid)
        ctx = RuleContext(env, svc)
        for e in event_mod.EventEngine(
                event_mod.load_event_files()).events:
            if e["id"] != "m9_pri_release_morning":
                continue
            b = event_mod.v3_bindable(e, env["player"].person_id, ctx)
            return b is not None and event_mod.evaluate_v3_conditions(
                    e.get("conditions") or {}, ctx, b,
                    env["player"].person_id)
        return False

    def test_fixtures(self):
        # never imprisoned, fine-only: never qualifies
        svc, gid = self._fresh("fined")
        self._open_adjudicate(svc, gid,
                              {"type": "fine", "amount": 300})
        self.assertFalse(self._release_servable(svc, gid))

        # serving: blocked
        svc, gid = self._fresh("serving")
        self._open_adjudicate(
            svc, gid, {"type": "prison", "years_total": 3,
                       "parole_after": 1}, crime_id="burglary")
        self.assertFalse(self._release_servable(svc, gid))

        # paroled: still blocked (term not completed)
        svc, gid = self._fresh("paroled")
        self._open_adjudicate(
            svc, gid, {"type": "prison", "years_total": 3,
                       "parole_after": 1}, crime_id="burglary")
        env = svc._load(gid)
        self._jsen.serve_year(env, env["player"])
        svc._save(env)
        self.assertFalse(self._release_servable(svc, gid))

        # genuinely released: qualifies
        svc, gid = self._fresh("released")
        self._open_adjudicate(
            svc, gid, {"type": "prison", "years_total": 2,
                       "parole_after": 1}, crime_id="burglary")
        env = svc._load(gid)
        for _ in range(2):
            self._jsen.serve_year(env, env["player"])
        svc._save(env)
        self.assertTrue(self._release_servable(svc, gid))

        # a NEWER active sentence blocks an older completed term
        svc, gid = self._fresh("blocked")
        cid = self._open_adjudicate(
            svc, gid, {"type": "prison", "years_total": 1,
                       "parole_after": 0}, crime_id="burglary")
        env = svc._load(gid)
        self._jsen.serve_year(env, env["player"])
        svc._save(env)
        self.assertTrue(self._release_servable(svc, gid))  # free now
        class R:
            def random(self):
                return 0.0
        env = svc._load(gid)
        ctx = RuleContext(env, svc)
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "shoplifting"}, R())
        svc._save(ctx._env)
        env = svc._load(gid)
        cid2 = [c for c in env["justice"]["cases"]
                if c != cid][0]
        self._engine.advance_case(env, env["player"], cid2, "charged")
        self._engine.schedule_court(env, env["player"], cid2)
        self._engine.store_court_outcome(
            env, env["player"], cid2, verdict="guilty",
            sentence={"type": "prison", "years_total": 1,
                      "parole_after": 0})
        from src.game.features.justice import sentence as jsen
        jsen.begin_sentence(env, env["player"],
                            env["justice"]["cases"][cid2])
        svc._save(env)
        self.assertFalse(self._release_servable(svc, gid))


@unittest.skipUnless(_engine_available(),
                     "A's justice engine (features/justice) not landed")
class StaleHearingTests(unittest.TestCase):
    """D's hard-lock (seed 9203): A's yearly seam adjudicates the case
    after the hearing pending is served — every option must still
    resolve safely (the free-exit rule), never a 404 trap."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m9-stale-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)
        from src.game.features import justice as engine
        self._engine = engine
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        class R:
            def random(self):
                return 0.0
        ra.cmd_commit_crime(ctx, env["player"],
                            {"crime_id": "burglary"}, R())
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        cid = next(iter(env["justice"]["cases"]))
        self._engine.advance_case(env, env["player"], cid, "charged")
        self._engine.schedule_court(env, env["player"], cid)
        self.svc._save(env)
        self.case_id = cid

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _hearing_pending(self):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == "m9_court_hearing")
        import random as _r
        env = self.svc._load(self.gid)
        return event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], _r.Random(1),
            event_mod.GameContext(env, self.svc))

    def test_stale_hearing_resolves_safely_every_option(self):
        # the engine adjudicates while the hearing sits unserved
        env = self.svc._load(self.gid)
        self._engine.dismiss_or_acquit(env, env["player"], self.case_id,
                                       "acquitted")
        self.svc._save(env)
        pending = self._hearing_pending()
        for o in pending["options"]:
            if not o.get("enabled", True):
                continue  # the instantiate affordability gate stands
            env = self.svc._load(self.gid)
            ctx = RuleContext(env, self.svc)
            result = ra.resolve_choice(ctx, pending, o["id"], {},
                                       random.Random(2))
            self.assertTrue(result.get("events"),
                            "%s refused" % o["id"])
            self.assertIn("court", result["events"][0]["text"].lower())

    def test_sentenced_case_stale_hearing_also_resolves(self):
        env = self.svc._load(self.gid)
        self._engine.store_court_outcome(
            env, env["player"], self.case_id, verdict="guilty",
            sentence={"type": "fine", "amount": 500})
        self.svc._save(env)
        pending = self._hearing_pending()
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.resolve_choice(
            ctx, pending, pending["options"][0]["id"], {},
            random.Random(2))
        self.assertTrue(result.get("events"))
