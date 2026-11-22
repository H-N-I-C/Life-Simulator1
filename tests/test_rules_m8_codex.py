"""Codex M8 C-side fixes, pinned at the SERVICE level (Kimi C).

#1: a paid v3 choice debits EXACTLY once — cost-only charges the
declared cost, effect-only posts the negative money effect once, and
an exact-cash balance leaves $0 (never an overdraft pair). Retry and
undo after a paid resolve stay consistent.
#4: the real catalogue + A's real yearly evaluator unlock achievements
(homeowner) — one-shot across reload.
#5: buying an heirloom-flagged possession keeps the flag and projects.

Run: python3 -m unittest tests.test_rules_m8_codex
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
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}


class CostChargingTests(unittest.TestCase):
    """Codex #1: exactly one debit per paid choice."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-codex-cost-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _serve_and_resolve(self, event_id, choice_suffix):
        """Instantiate an event, store it as the pending, and resolve
        the chosen option through the REAL command boundary."""
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.svc._load(self.gid)
        env["player"].age = 30
        self.svc._save(env)
        env = self.svc._load(self.gid)
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % choice_suffix))
        env["pending"] = pending
        env["next_decision_num"] += 1
        self.svc._save(env)
        self._n += 1
        self.svc.command(self.gid, env["revision"],
                         "cost-%d" % self._n, "resolve_decision",
                         {"decision_id": pending["id"],
                          "option_id": option["id"]})
        return self.svc._load(self.gid)

    def test_effect_only_choice_debits_once(self):
        # prj_out_write_novel print: effects.money -40, NO cost
        env = self.svc._load(self.gid)
        env["player"].money = 40
        self.svc._save(env)
        env = self._serve_and_resolve("prj_out_write_novel", "print")
        self.assertEqual(env["player"].money, 0)
        debits = [r for r in env["ledger"] if r["amount"] == -40]
        self.assertEqual(len(debits), 1, env["ledger"][-4:])

    def test_cost_only_choice_charges_once(self):
        # m7_pet_chewed_shoes toys: cost 40, no money effect
        env = self.svc._load(self.gid)
        env["player"].money = 40
        self.svc._save(env)
        env = self._serve_and_resolve("m7_pet_chewed_shoes", "toys")
        self.assertEqual(env["player"].money, 0)
        charges = [r for r in env["ledger"] if r["amount"] == -40]
        self.assertEqual(len(charges), 1, env["ledger"][-4:])
        self.assertEqual(charges[0]["category"], "expenses")

    def test_exact_cash_never_overdraws(self):
        env = self.svc._load(self.gid)
        env["player"].money = 40
        self.svc._save(env)
        env = self._serve_and_resolve("prj_out_write_novel", "print")
        self.assertEqual(env["player"].money, 0)
        self.assertGreaterEqual(
            min((r["balance_after"] for r in env["ledger"]),
                default=0), 0)

    def test_retry_after_paid_resolve_and_undo(self):
        env = self.svc._load(self.gid)
        env["player"].money = 100
        self.svc._save(env)
        env = self._serve_and_resolve("m7_pet_chewed_shoes", "toys")
        self.assertEqual(env["player"].money, 60)
        # a second, different paid resolve works (no key collision)
        env = self._serve_and_resolve("m7_hol_sunburn", "aftercare")
        self.assertEqual(env["player"].money, 35)
        # a real aged year can be undone; the command-level resolve
        # legs (before the year) survive the snapshot restore
        state = self.svc.get_state(self.gid)
        for drain in range(12):
            pd = state.get("pending_decision")
            if not pd:
                break
            opt = next(o for o in pd["options"] if o["enabled"])
            self._n += 1
            state = self.svc.command(
                self.gid, state["revision"], "drain-%d" % self._n,
                "resolve_decision",
                {"decision_id": pd["id"], "option_id": opt["id"]})
        self._n += 1
        state = self.svc.command(self.gid, state["revision"],
                                 "age-%d" % self._n, "age_up", {})
        self._n += 1
        state = self.svc.command(self.gid, state["revision"],
                                 "undo-%d" % self._n, "undo_year", {})
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].age, 30)
        legs = [r for r in env["ledger"] if r["amount"] in (-40, -25)]
        self.assertEqual(len(legs), 2, legs)


class AchievementUnlockTests(unittest.TestCase):
    """Codex #4: the real catalogue exposes catalogue_id, so A's
    yearly evaluator unlocks from real play — once, across reload."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-codex-ach-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_homeowner_unlocks_via_the_real_hook_once(self):
        from src.game.features.assets import state as asset_state
        from src.game.features.legacy import evaluate as legacy_eval
        env = self.svc._load(self.gid)
        env["player"].age = 30
        env["player"].money = 10 ** 6
        self.svc._save(env)
        env = self.svc._load(self.gid)
        asset_state.ensure(env)
        asset_state.acquire_home(env, env["player"], home_id="studio",
                                 label="Studio", tier="high",
                                 price=42000)
        self.svc._save(env)
        env = self.svc._load(self.gid)
        legacy_eval.annual_hook(env, self.svc)
        self.svc._save(env)
        env = self.svc._load(self.gid)
        entries = (env.get("achievements") or {}).get("entries") or {}
        self.assertIn("homeowner",
                      {e.get("catalogue_id") for e in entries.values()})
        # one-shot: a second pass does not duplicate
        legacy_eval.annual_hook(env, self.svc)
        env = self.svc._load(self.gid)
        entries = (env.get("achievements") or {}).get("entries") or {}
        self.assertEqual(len(entries), 4)  # four one-shot unlocks


class HeirloomPurchaseFlagTests(unittest.TestCase):
    """Codex #5 C side: the catalogue heirloom flag rides the normal
    purchase seam."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-codex-heir-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 30
        env["player"].money = 10 ** 6
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_purchased_heirloom_keeps_the_flag(self):
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "buy-1",
                         "buy_possession",
                         {"possession_id": "fathers_toolbox"})
        env = self.svc._load(self.gid)
        hit = [p for p in
               (env.get("assets") or {}).get("possessions", {}).values()
               if p.get("catalogue_id") == "fathers_toolbox"]
        self.assertEqual(len(hit), 1)
        self.assertTrue(hit[0].get("heirloom"))
        # and A's own projection surfaces it
        from src.game.features.legacy import projection as legacy_proj
        view = legacy_proj.legacy_views(env)
        heirlooms = (view.get("legacy") or {}).get("heirlooms") or []
        self.assertTrue(any(h.get("catalogue_id") == "fathers_toolbox"
                            for h in heirlooms),
                        heirlooms)


if __name__ == "__main__":
    unittest.main()
