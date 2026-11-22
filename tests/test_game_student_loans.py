"""Income-contingent student loans (Kimi A, 2026-11-22).

BACKLOG: the legacy flat repayment posted every year regardless of
income, driving unemployed graduates below zero. Frozen rule
(src/game/features/education/repayment.py): repay only when yearly
income is above the threshold, as a % of the income above it; no
payment otherwise (debt remains + configured interest); a scheduled
repayment never drives cash negative. Real GameService objects, 3
hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest \
    tests.test_game_student_loans
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from src.game.service import GameService  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.menus import rule_actions  # noqa: E402
from src.game.features.education import repayment as slr  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def debt_service(svc, env):
    """Run C's debt_service phase through the real rule boundary and
    post its money entries through the one poster."""
    from src.game import rule_adapter
    ctx = RuleContext(env, svc)
    result = rule_actions.advance_phase(
        ctx, "debt_service", __import__("random").Random(1), "t_sl")
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def employ(env, person, hours=38, salary=42000):
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    asn_id = f"ca_{st['next_num']}"
    st["next_num"] += 1
    st["assignments"][person.person_id] = {
        "assignment_id": asn_id, "role_id": "app_electrician",
        "employer_id": "voltworks", "salary": salary, "hours": hours,
        "accepted_turn": "t_000000", "accepted_age": person.age,
        "role_tenure": 0, "status": "active"}
    careers_core.apply_adapter(env, person)


class IncomeContingentCase(unittest.TestCase):
    def test_unemployed_grad_no_repayment(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 22
            player.grades = None
            player.has_job = False
            player.student_loan = 20000
            player.money = 300
            env["balances"][player.person_id] = 300
            env["turn"]["turn_id"] = "t_000001"
            result = debt_service(svc, env)
            # no repayment leg, cash untouched
            self.assertEqual(result["money_entries"], [], seed)
            self.assertEqual(player.money, 300, seed)
            self.assertEqual(
                [r for r in env["ledger"]
                 if r["category"] == "loan_repay"], [], seed)
            # the debt remains and accrues the configured interest
            interest = round(20000 * slr.STUDENT_LOAN_INTEREST_BP
                             / 10000)
            self.assertEqual(player.student_loan, 20000 + interest,
                             seed)

    def test_employed_grad_repays_from_income(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 22
            player.grades = None
            player.student_loan = 20000
            player.money = 5000
            env["balances"][player.person_id] = 5000
            env["turn"]["turn_id"] = "t_000001"
            employ(env, player, salary=42000)
            result = debt_service(svc, env)
            expected = round(
                (42000 - slr.STUDENT_LOAN_INCOME_THRESHOLD)
                * slr.STUDENT_LOAN_REPAYMENT_RATE)
            legs = [e for e in result["money_entries"]
                    if e["category"] == "loan_repay"]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], -expected, seed)
            self.assertEqual(legs[0]["occurrence_id"],
                             "student_loan", seed)
            self.assertEqual(legs[0].get("leg"), "repay", seed)
            self.assertEqual(player.money, 5000 - expected, seed)
            self.assertEqual(player.student_loan, 20000 - expected,
                             seed)
            self.assertGreaterEqual(player.money, 0, seed)

    def test_repayment_never_drives_cash_negative(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 22
            player.grades = None
            player.student_loan = 20000
            player.money = 100  # employed but broke after bills
            env["balances"][player.person_id] = 100
            env["turn"]["turn_id"] = "t_000001"
            employ(env, player, salary=42000)
            result = debt_service(svc, env)
            # capped at the cash on hand: the scheduled payment takes
            # the last $100, never below zero
            legs = [e for e in result["money_entries"]
                    if e["category"] == "loan_repay"]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], -100, seed)
            self.assertEqual(player.money, 0, seed)
            self.assertEqual(player.student_loan, 19900, seed)

    def test_full_repayment_ends_the_loan(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 30
            player.grades = None
            player.student_loan = 1000
            player.money = 5000
            env["balances"][player.person_id] = 5000
            env["turn"]["turn_id"] = "t_000001"
            employ(env, player, salary=80000)
            debt_service(svc, env)
            self.assertEqual(player.student_loan, 0, seed)
            self.assertTrue(any("fully paid off" in e["text"]
                                for e in env["journal"]), seed)

    def test_real_age_up_unemployed_grad_cash_unchanged(self):
        """The browser-play regression end to end: an unemployed
        graduate aging a real year loses nothing to the student loan."""
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            gid = st["game_id"]
            env = svc._load(gid)
            player = env["player"]
            player.age = 21
            player.grades = None
            player.has_job = False
            player.student_loan = 20000
            player.money = 800
            env["balances"][player.person_id] = 800
            svc._save(env)
            st = svc.command(gid, st["revision"], f"sl-{seed}",
                             "age_up", {})
            guard = 0
            while st.get("pending_decision") and guard < 25:
                d = st["pending_decision"]
                opt = next(o for o in d["options"]
                           if o.get("enabled", True))
                st = svc.command(gid, st["revision"],
                                 f"sl-{seed}-{guard}",
                                 "resolve_decision",
                                 {"decision_id": d["id"],
                                  "option_id": opt["id"]})
                guard += 1
            env = svc._load(gid)
            # cash moved only by the year's OTHER legs; the student
            # loan posted nothing (debt_service had no income). The
            # completed year's turn id is reset, so compare against the
            # whole (single-year) ledger
            sl_legs = [r for r in env["ledger"]
                       if r["category"] == "loan_repay"]
            self.assertEqual(sl_legs, [], seed)
            moved = sum(r["amount"] for r in env["ledger"]
                        if r["person_id"] == player.person_id)
            self.assertEqual(env["player"].money, 800 + moved, seed)
            self.assertEqual(env["player"].student_loan,
                             20000 + round(20000
                                           * slr.STUDENT_LOAN_INTEREST_BP
                                           / 10000), seed)


if __name__ == "__main__":
    unittest.main()
