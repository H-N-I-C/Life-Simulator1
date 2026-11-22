"""Codex M5+M6 review — P1 money fixes (Kimi A, 2026-11-22).

Source: docs/collab/M5/codex-m5-m6-review.md findings #1-#3, using
Codex's repro snippets as tests. Every test asserts CASH and NET WORTH
(delta-equals-sum alone accepts a bad pair of legs). Real GameService
objects, 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m5_codex_p1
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
from src.game.features.assets import (  # noqa: E402
    acquire_home, take_loan, sell_asset)
from src.game.features.assets import ensure as assets_ensure  # noqa: E402
from src.game.features.assets import phase as assets_phase  # noqa: E402
from src.game.features.assets import projection as assets_proj  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def fresh(seed, money):
    """Codex's `fresh(money)`: a real service, game, env and adult
    player holding exactly `money`."""
    svc = make_service()
    st = svc.new_game({"first_name": "Ada", "last_name": "Lee",
                       "gender": "female", "country": "Australia",
                       "seed": seed}, "c")
    env = svc._load(st["game_id"])
    env["player"].age = 25
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return svc, env, env["player"]


def finance_year(svc, env):
    """Run the finance phase and post through the one poster, like the
    coordinator does."""
    from src.game import rule_adapter
    result = assets_phase.run_finance_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def net_worth(env):
    return assets_proj.assets_view(env)["net_worth"]


class FinancedSaleCase(unittest.TestCase):
    """Codex P1 #1: a financed sale must not deduct the principal
    twice. Repro: sell a $100k home settling $80k debt -> cash delta
    +$20k (net proceeds), sale leg posted GROSS."""

    def test_repro_cash_and_net_worth(self):
        for seed in SEEDS:
            svc, env, p = fresh(seed, 100000)
            hid = acquire_home(
                env, p, label="Home", price=100000,
                funding={"mortgage": dict(
                    principal=80000, annual_rate_bp=0, term_years=10,
                    payment_per_year=8000)})
            before = p.money
            self.assertEqual(before, 78000, seed)
            nw_before = net_worth(env)
            proceeds = sell_asset(env, p, hid)
            self.assertEqual(proceeds, 20000, seed)
            # Codex repro: actual was 18000 (-60000); expected 98000
            self.assertEqual(p.money, 98000, seed)
            self.assertEqual(p.money - before, 20000, seed)
            # net worth unchanged by the sale itself: cash +98000,
            # asset gone, debt gone
            self.assertEqual(net_worth(env), nw_before, seed)
            self.assertEqual(net_worth(env), 98000, seed)
            # legs: gross income + value, repayment - principal
            legs = {r["source_key"].split(":")[2]: r
                    for r in env["ledger"]}
            sell_row = next(r for r in env["ledger"]
                            if f"fin:sell:{hid}:" in r["source_key"])
            self.assertEqual(sell_row["amount"], 100000, seed)
            repay_row = next(r for r in env["ledger"]
                             if "fin:sellloan:" in r["source_key"])
            self.assertEqual(repay_row["amount"], -80000, seed)


class DefaultNoCashCase(unittest.TestCase):
    """Codex P1 #2: a default/deficiency is a debt TRANSFER — the
    borrow leg pairs with an equal settlement leg (net cash 0). A
    second default of the replacement loan repeats cleanly."""

    def test_repro_cash_and_net_worth(self):
        for seed in SEEDS:
            svc, env, p = fresh(seed, 10000)
            lid = take_loan(env, p, amount=10000, kind="personal",
                            term_years=10, rate_bp=0)
            p.money = 0
            env["balances"][p.person_id] = 0
            assets_ensure(env)["loans"][lid]["missed_years"] = 2
            nw_before = net_worth(env)  # 0 cash - 10000 debt
            result = finance_year(svc, env)
            # Codex repro: actual was 9750 (borrow manufactured cash);
            # expected: only the late fee changes cash
            self.assertEqual(p.money, -250, seed)
            amounts = sorted(
                (e["category"], e["amount"])
                for e in result["money_entries"])
            self.assertIn(("loan_borrow", 10000), amounts, seed)
            self.assertIn(("loan_repay", -10000), amounts, seed)
            self.assertIn(("other", -250), amounts, seed)
            # net worth moved by exactly the late fee: -250 cash, the
            # same 10000 debt now carried by the deficiency loan
            deficiency = assets_ensure(env)["loans"][f"l_def_{lid}"]
            self.assertEqual(deficiency["kind"], "default_deficiency",
                             seed)
            self.assertEqual(deficiency["principal_remaining"], 10000,
                             seed)
            self.assertEqual(net_worth(env), nw_before - 250, seed)
            # second default of the replacement loan: no cash gain
            assets_ensure(env)["loans"][f"l_def_{lid}"][
                "missed_years"] = 2
            result2 = finance_year(svc, env)
            self.assertEqual(p.money, -500, seed)
            amounts2 = [e["amount"] for e in result2["money_entries"]]
            self.assertEqual(sum(amounts2), -250, seed)
            self.assertIn(f"l_def_l_def_{lid}",
                          assets_ensure(env)["loans"], seed)


class RunningCashCase(unittest.TestCase):
    """Codex P1 #3: scheduled loans share ONE running available-cash
    budget — two individually affordable but jointly unaffordable
    loans put the SECOND into arrears instead of overdrafting."""

    def test_repro_cash_and_net_worth(self):
        for seed in SEEDS:
            svc, env, p = fresh(seed, 1000)
            ids = [take_loan(env, p, amount=1000, kind="personal",
                             term_years=1, rate_bp=0)
                   for _ in range(2)]
            p.money = 1000
            env["balances"][p.person_id] = 1000
            nw_before = net_worth(env)  # 1000 cash - 2000 debt
            finance_year(svc, env)
            # Codex repro: actual was -1000 with BOTH paid off;
            # expected: first pays, second misses (fee only)
            self.assertEqual(p.money, -250, seed)
            first, second = (assets_ensure(env)["loans"][i]
                             for i in ids)
            self.assertEqual(first["status"], "paid_off", seed)
            self.assertEqual(second["status"], "active", seed)
            self.assertEqual(second["missed_years"], 1, seed)
            # net worth: -250 cash, 1000 debt still outstanding ->
            # moved by exactly the late fee
            self.assertEqual(net_worth(env), nw_before - 250, seed)


if __name__ == "__main__":
    unittest.main()
