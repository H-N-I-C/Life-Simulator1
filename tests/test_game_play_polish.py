"""Regressions found by playing the game in a browser (2026-12-22)."""

import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.game.service import GameService  # noqa: E402

SEEDS = range(12)


class PlayPolishTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.svc = GameService(self._tmp.name)

    def _royal(self, seed):
        state = self.svc.new_game({
            "first_name": "Mira", "last_name": "Vaelen", "gender": "female",
            "country": "Norway", "seed": seed,
            "royal_origin": {"kingdom_id": "aldenreach"}}, "r-%d" % seed)
        return state["game_id"]

    def test_school_shop_scare_needs_a_school_aged_child(self):
        path = os.path.join(ROOT, "src/game/content/events/m9_juv.json")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        rows = data if isinstance(data, list) else data["events"]
        event = next(e for e in rows if e["id"] == "m9_juv_shop_scare")
        self.assertEqual(event["conditions"]["min_age"], 10)

    def test_royal_parents_never_share_a_first_name(self):
        for seed in SEEDS:
            env = self.svc._load(self._royal(seed))
            names = [p.firstname for p in env["player"].parents.values()]
            self.assertEqual(len(names), 2)
            self.assertEqual(len(set(names)), 2, names)

    def _with_partner(self, status):
        from src.game.features.family_graph import transitions
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.partner import Partner
        gid = self.svc.new_game({
            "first_name": "Ada", "last_name": "Lee", "gender": "female",
            "country": "Norway", "seed": 11}, "p-%d" % status)["game_id"]
        env = self.svc._load(gid)
        player = env["player"]
        player.age = 30
        ex = Partner(31, Gender.Male, 50, 50, 80, 0)
        ex.status = status
        player.partner = ex
        player.relations.append(ex)
        self.svc._ensure_ids(env)
        env["balances"][ex.person_id] = 0
        transitions.start_relationship_op(
            env, player.person_id, ex.person_id, "courtship",
            {"satisfaction": 60, "trust": 60, "chemistry": 60}, 0)
        if status == 2:
            transitions.form_union_op(
                env, player.person_id, ex.person_id, "marriage",
                {"status": "recognized", "basis": "ceremony",
                 "jurisdiction_id": "jur-neutral-default",
                 "law_version": 1}, 0)
        self.svc._save(env)
        return gid, ex.person_id

    def test_breaking_up_or_divorcing_ends_every_graph_edge(self):
        for status, action in ((0, "break_up"), (2, "divorce")):
            with self.subTest(action=action):
                gid, ex_id = self._with_partner(status)
                state = self.svc.get_state(gid)
                self.svc.command(gid, state["revision"], "go-" + action,
                                 action, {"target_id": ex_id})
                env = self.svc._load(gid)
                graph = env["graph"]
                edges = [e for e in graph["relationships"] + graph["unions"]
                         if ex_id in e["person_ids"]]
                self.assertTrue(edges)
                self.assertNotIn("active", [e["status"] for e in edges])

    def test_automatic_charges_never_push_cash_below_zero(self):
        from src.game.features.projects.consequences import (
            apply_due, record_consequence)
        env = self.svc._load(self._royal(5))
        player = env["player"]
        for cash, paid in ((0, 0), (40, -40), (900, -500)):
            with self.subTest(cash=cash):
                env.pop("consequences", None)
                player.money = cash
                for n in (1, 2):
                    record_consequence(
                        env, player, source_key="bet:%d" % n,
                        due_age_offset=1, effects={"money": -250},
                        journal_text="The bet came due.")
                entries, _ = apply_due(env, player, player.age + 1, [], [])
                self.assertEqual(len(entries), 2)
                self.assertEqual(sum(e["amount"] for e in entries), paid)

    def test_replaying_a_capped_charge_posts_nothing_new(self):
        from src.game import rule_adapter
        env = self.svc._load(self._royal(5))
        player = env["player"]
        for cash, left in ((0, 0), (40, 0), (400, 150)):
            with self.subTest(cash=cash):
                player.money = env["balances"][player.person_id] = cash
                for bonus in (0, 300):  # second pass: richer, same event
                    player.money += bonus
                    env["balances"][player.person_id] += bonus
                    rule_adapter.apply_effects_bundle(
                        env, self.svc, player, {"money": -250},
                        "replay-%d" % cash)
                    self.assertEqual(player.money, left + bonus)
                rows = [r for r in env["ledger"]
                        if "replay-%d:" % cash in r["source_key"]]
                self.assertEqual(len(rows), 1)

    def test_replay_after_reload_and_conflicts(self):
        from src.game import rule_adapter
        from src.game.finance import LedgerConflict
        gid = self._royal(5)
        env = self.svc._load(gid)
        pid = env["player"].person_id

        def charge(env, amount):
            rule_adapter.apply_effects_bundle(
                env, self.svc, env["player"], {"money": amount}, "same")

        env["player"].money = env["balances"][pid] = 100
        env["turn"]["turn_id"] = "t_fixed"
        charge(env, -60)
        self.svc._save(env)
        env = self.svc._load(gid)
        rows = len(env["ledger"])
        charge(env, -60)  # cash is now below the original debit
        self.assertEqual((env["player"].money, len(env["ledger"])),
                         (40, rows))
        with self.assertRaises(LedgerConflict):
            charge(env, -90)
        self.assertEqual(env["player"].money, 40)

    def test_capped_charge_rejects_a_changed_request_after_reload(self):
        from src.game import rule_adapter
        from src.game.finance import LedgerConflict
        for cash in (0, 40):
            with self.subTest(cash=cash):
                gid = self._royal(5 + cash)
                env = self.svc._load(gid)
                pid = env["player"].person_id
                env["player"].money = env["balances"][pid] = cash
                env["turn"]["turn_id"] = "t_fixed"

                def charge(env, amount):
                    rule_adapter.apply_effects_bundle(
                        env, self.svc, env["player"],
                        {"money": amount}, "same")
                charge(env, -250)
                rows = len(env["ledger"])
                self.svc._save(env)
                for reload in (False, True):
                    env = self.svc._load(gid) if reload else env
                    charge(env, -250)
                    for other in (-900, -100, -40):
                        with self.assertRaises(LedgerConflict):
                            charge(env, other)
                    self.assertEqual(env["player"].money, 0)
                    self.assertEqual(len(env["ledger"]), rows)

    def test_loans_need_an_adult(self):
        from src.game.service import GameError
        gid = self._royal(5)
        for age, ok in ((0, False), (17, False), (18, True)):
            with self.subTest(age=age):
                env = self.svc._load(gid)
                env["player"].age = age
                self.svc._save(env)
                state = self.svc.get_state(gid)
                spec = next(a for a in state["available_actions"]
                            if a["id"] == "take_loan")
                self.assertEqual(spec["enabled"], ok)
                command = (gid, state["revision"], "loan-%d" % age,
                           "take_loan", {"product_id": "personal_loan",
                                         "amount": 5000})
                if ok:
                    self.assertGreaterEqual(
                        self.svc.command(*command)["money"], 5000)
                else:
                    with self.assertRaises(GameError):
                        self.svc.command(*command)


if __name__ == "__main__":
    unittest.main()
