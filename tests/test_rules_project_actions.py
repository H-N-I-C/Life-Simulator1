"""M6 project rule-action paths (Kimi C) — against A's real engine.

Commands run through the REAL command boundary; state assertions read
A's env["projects"]/env["consequences"] after fresh reloads. Gates are
C-owned; mutations are A's appliers (features/projects).

Run: python3 -m unittest tests.test_rules_project_actions
"""

import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game.service import GameError, GameService  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Alex", "last_name": "Rivers",
           "gender": "Male", "country": "Australia", "seed": 11}


def _engine_available():
    try:
        from src.game.features.projects import state  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's projects engine (features/projects) not landed")
class ProjectActionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-actions-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 20000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload):
        env = self.env()
        return self.svc.command(self.gid, env["revision"],
                                "req-%s-%d" % (action, env["revision"]),
                                action, payload)

    def cmd_error(self, action, payload):
        env = self.env()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "req-%s-%d" % (action, env["revision"]),
                             action, payload)
        return cm.exception

    def entries(self, env):
        return (env.get("projects") or {}).get("entries") or {}

    # ---- typed validation --------------------------------------------
    def test_start_validation(self):
        e = self.cmd_error("start_project", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("start_project",
                           {"catalogue_id": "nope", "hours_per_week": 4})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("start_project",
                           {"catalogue_id": "learn_violin",
                            "hours_per_week": 7})
        self.assertEqual(e.code, "invalid_input")
        self.assertIn("not an option", e.message)

    def test_add_hours_and_abandon_validation(self):
        e = self.cmd_error("add_hours", {"project_id": "pr_9",
                                         "hours_per_week": 4})
        self.assertEqual(e.code, "not_found")
        e = self.cmd_error("abandon_project", {"project_id": "pr_9"})
        self.assertEqual(e.code, "not_found")

    # ---- gates ---------------------------------------------------------
    def test_age_gate(self):
        env = self.env()
        env["player"].age = 8
        self.svc._save(env)
        e = self.cmd_error("start_project",
                           {"catalogue_id": "write_novel",
                            "hours_per_week": 4})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("older", e.message)
        # but an age-true project is fine for an 8-year-old
        self.cmd("start_project", {"catalogue_id": "craft_pottery",
                                   "hours_per_week": 2})

    def test_duplicate_active_refused(self):
        self.cmd("start_project", {"catalogue_id": "learn_violin",
                                   "hours_per_week": 4})
        e = self.cmd_error("start_project",
                           {"catalogue_id": "learn_violin",
                            "hours_per_week": 2})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already active", e.message)

    def test_price_leg_posts_once(self):
        before = self.env()["player"].money
        self.cmd("start_project", {"catalogue_id": "learn_violin",
                                   "hours_per_week": 4})
        self.assertEqual(self.env()["player"].money, before - 220)
        env = self.env()
        legs = [r for r in env["ledger"]
                if "proj:start:learn_violin" in r["source_key"]]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -220)

    # ---- budget + tradeoff ---------------------------------------------
    def test_budget_tradeoff_is_explicit(self):
        self.cmd("start_project", {"catalogue_id": "learn_violin",
                                   "hours_per_week": 15})
        self.cmd("start_project", {"catalogue_id": "train_marathon",
                                   "hours_per_week": 15})
        e = self.cmd_error("start_project",
                           {"catalogue_id": "train_strength",
                            "hours_per_week": 15})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("time budget", e.message)
        # the tradeoff toggle is the only over-budget path
        self.cmd("start_project", {"catalogue_id": "train_strength",
                                   "hours_per_week": 15,
                                   "tradeoff": True})
        env = self.env()
        self.assertTrue(any(e2.get("status") == "active"
                            for e2 in self.entries(env).values()))
        self.assertTrue((env.get("projects") or {}).get("overcommit",
                                                        {}).get("active"))

    def test_add_hours_rebudget(self):
        pid = self.cmd("start_project",
                       {"catalogue_id": "train_strength",
                        "hours_per_week": 4}) or None
        env = self.env()
        entry = next(iter(self.entries(env).values()))
        e = self.cmd_error("add_hours",
                           {"project_id": entry["project_id"],
                            "hours_per_week": 33})
        self.assertEqual(e.code, "invalid_input")
        self.cmd("add_hours", {"project_id": entry["project_id"],
                               "hours_per_week": 15})
        env = self.env()
        entry = self.entries(env)[entry["project_id"]]
        self.assertEqual(entry["hours_per_week"], 15)

    # ---- abandon + hook -------------------------------------------------
    def test_abandon_keeps_progress_and_records_hook(self):
        self.cmd("start_project", {"catalogue_id": "learn_violin",
                                   "hours_per_week": 4})
        env = self.env()
        entry = next(iter(self.entries(env).values()))
        self.cmd("abandon_project", {"project_id": entry["project_id"]})
        env = self.env()
        entry = self.entries(env)[entry["project_id"]]
        self.assertEqual(entry["status"], "abandoned")
        # the catalogue hook is recorded in A's consequence store
        csn = (env.get("consequences") or {}).get("entries") or {}
        self.assertTrue(any(c.get("source_key")
                            == "chain:prj:learn_violin:abandoned"
                            for c in csn.values()),
                        "abandon hook missing: %s" % list(csn))
        # abandonment stays legal and a restart is allowed
        self.cmd("start_project", {"catalogue_id": "learn_violin",
                                   "hours_per_week": 2})


class ProjectSpecTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-specs-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 20000
        self.svc._save(env)

    def env(self):
        return self.svc._load(self.gid)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_specs_cover_catalogue_and_active(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        specs = ra.project_specs(ctx)
        starts = [s for s in specs if s["id"] == "start_project"]
        self.assertEqual(len(starts), 15)
        for s in starts:
            self.assertEqual(s["category"], "projects")
            self.assertIn("hours_options", s)
            self.assertTrue(s["hours_options"])
            self.assertIn("known_costs", s)
        self.assertTrue(all(s["enabled"] for s in starts
                            if s["catalogue_id"] != "write_memoir"))
        memoir = next(s for s in starts
                      if s["catalogue_id"] == "write_memoir")
        self.assertFalse(memoir["enabled"])
        self.assertIn("older", memoir["reason"])
        # start one, specs update (add_hours/abandon appear, start
        # duplicates disable)
        self.svc.command(self.gid, env["revision"], "req-s",
                         "start_project",
                         {"catalogue_id": "learn_violin",
                          "hours_per_week": 4})
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        specs = ra.project_specs(ctx)
        dup = next(s for s in specs if s["id"] == "start_project"
                   and s["catalogue_id"] == "learn_violin")
        self.assertFalse(dup["enabled"])
        self.assertIn("already active", dup["reason"])
        self.assertTrue(any(s["id"] == "add_hours" for s in specs))
        self.assertTrue(any(s["id"] == "abandon_project" for s in specs))

    def test_tradeoff_notice_advertised_when_crossing(self):
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "req-t",
                         "start_project",
                         {"catalogue_id": "learn_violin",
                          "hours_per_week": 15})
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        specs = ra.project_specs(ctx)
        # 15 h committed; marathon at 15 would reach 30 (fine), so
        # commit a second 15 first — then strength at 15 crosses 40
        self.svc.command(self.gid, self.env()["revision"], "req-t2",
                         "start_project",
                         {"catalogue_id": "train_marathon",
                          "hours_per_week": 15})
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        specs = ra.project_specs(ctx)
        strength = next(s for s in specs if s["id"] == "start_project"
                        and s["catalogue_id"] == "train_strength")
        self.assertIn("tradeoff_notice", strength)
        self.assertIn("health and stress", strength["tradeoff_notice"])


class CodexReviewTests(unittest.TestCase):
    """Codex M5+M6 review #6/#7 snippets, pinned."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-codex-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 20000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _ctx(self, money=None, age=None, school=False):
        env = self.svc._load(self.gid)
        if money is not None:
            env["player"].money = money
        if age is not None:
            env["player"].age = age
        if school:
            env["player"].grades = []
        self.svc._save(env)
        env = self.svc._load(self.gid)
        return env, RuleContext(env, self.svc), env["player"]

    def test_codex6_reducing_hours_needs_no_tradeoff(self):
        env, ctx, p = self._ctx()
        for cid, hours in [("learn_violin", 15), ("learn_guitar", 10),
                           ("learn_piano", 10)]:
            ra.cmd_start_project(ctx, p,
                                 {"catalogue_id": cid,
                                  "hours_per_week": hours}, None)
        from src.game.features.projects import state as projects_state
        self.assertEqual(projects_state.committed_hours(env, p), 35)
        first = next(iter(env["projects"]["entries"].values()))
        # 35 committed, reduce 15 -> 10: delta -5, result 30 — legal
        ra.cmd_add_hours(ctx, p,
                         {"project_id": first["project_id"],
                          "hours_per_week": 10}, None)
        self.assertEqual(projects_state.committed_hours(env, p), 30)

    def test_codex6_tradeoff_uses_free_hours_accessor(self):
        # a school player's free-time budget is below the base 40;
        # the crossing must read A's free_hours, not the constant
        env, ctx, p = self._ctx(age=12, school=True)
        from src.game.features.projects import state as projects_state
        free = projects_state.free_hours(env, p)
        self.assertLess(free, 40)
        committed = projects_state.committed_hours(env, p)
        self.assertFalse(ra._tradeoff_needed(env, p, free - committed))
        self.assertTrue(ra._tradeoff_needed(env, p,
                                            free - committed + 1))

    def test_codex7_spec_command_parity(self):
        violin = None
        # $0: disabled with the command's reason
        env, ctx, p = self._ctx(money=0)
        spec = next(s for s in ra.project_specs(ctx)
                    if s.get("catalogue_id") == "learn_violin")
        self.assertFalse(spec["enabled"])
        self.assertIn("afford", spec["reason"])
        with self.assertRaises(ra.RuleError) as cm:
            ra.cmd_start_project(ctx, p,
                                 {"catalogue_id": "learn_violin",
                                  "hours_per_week": 2}, None)
        self.assertIn("afford", str(cm.exception))
        # $1 short: still disabled
        env, ctx, p = self._ctx(money=219)
        spec = next(s for s in ra.project_specs(ctx)
                    if s.get("catalogue_id") == "learn_violin")
        self.assertFalse(spec["enabled"])
        # exact price: enabled AND dispatch succeeds
        env, ctx, p = self._ctx(money=220)
        spec = next(s for s in ra.project_specs(ctx)
                    if s.get("catalogue_id") == "learn_violin")
        self.assertTrue(spec["enabled"])
        self.assertIsNone(spec["reason"])
        ra.cmd_start_project(ctx, p,
                             {"catalogue_id": "learn_violin",
                              "hours_per_week": 2}, None)


if __name__ == "__main__":
    unittest.main()


class ResumeTests(unittest.TestCase):
    """Codex #5 C side: restarting an abandoned project (A Amendment
    3/h) — no second charge, 'Resume' spec, hook recorded once."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m6-resume-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 20000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def _start_abandon(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "req-1",
                         "start_project",
                         {"catalogue_id": "learn_violin",
                          "hours_per_week": 4})
        env = self.env()
        entry = next(iter(env["projects"]["entries"].values()))
        # simulate a year of progress, then abandon
        entry["progress"] = 60
        self.svc._save(env)
        env = self.env()
        self.svc.command(self.gid, env["revision"], "req-2",
                         "abandon_project",
                         {"project_id": entry["project_id"]})

    def test_restart_after_reload_is_free_and_keeps_record(self):
        self._start_abandon()
        money_before = self.env()["player"].money
        # resume through a FRESH reload (the service boundary persists
        # and reloads the envelope before the command)
        env = self.env()
        self.svc.command(self.gid, env["revision"], "req-3",
                         "start_project",
                         {"catalogue_id": "learn_violin",
                          "hours_per_week": 2})
        env = self.env()
        self.assertEqual(env["player"].money, money_before)  # no charge
        entries = env["projects"]["entries"]
        self.assertEqual(len(entries), 1)  # same record reactivated
        entry = next(iter(entries.values()))
        self.assertEqual(entry["status"], "active")
        self.assertEqual(entry["progress"], 60)  # progress kept
        self.assertEqual(entry["hours_per_week"], 2)

    def test_resume_spec_is_free_and_labelled(self):
        self._start_abandon()
        env = self.env()
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.project_specs(ctx)
                    if s.get("catalogue_id") == "learn_violin")
        self.assertEqual(spec["label"], "Resume Learning the violin")
        self.assertTrue(spec["resume"])
        self.assertEqual(spec["known_costs"], [])
        self.assertTrue(spec["enabled"])
        # and a broke player can still resume
        env = self.env()
        env["player"].money = 0
        self.svc._save(env)
        env = self.env()
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.project_specs(ctx)
                    if s.get("catalogue_id") == "learn_violin")
        self.assertTrue(spec["enabled"])
        self.assertIsNone(spec["reason"])

    def test_second_abandonment_later_year_records_hook_once(self):
        self._start_abandon()
        env = self.env()
        self.svc.command(self.gid, env["revision"], "req-3",
                         "start_project",
                         {"catalogue_id": "learn_violin",
                          "hours_per_week": 2})
        # a later year: age up, abandon again
        env = self.env()
        env["player"].age = 24
        self.svc._save(env)
        env = self.env()
        entry = next(iter(env["projects"]["entries"].values()))
        self.svc.command(self.gid, env["revision"], "req-4",
                         "abandon_project",
                         {"project_id": entry["project_id"]})
        env = self.env()
        csn = (env.get("consequences") or {}).get("entries") or {}
        hits = [c for c in csn.values()
                if c.get("source_key")
                == "chain:prj:learn_violin:abandoned"]
        self.assertEqual(len(hits), 1)  # remembered once, no error
        self.assertEqual(hits[0]["status"], "pending")
