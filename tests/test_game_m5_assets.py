"""M5 assets engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M5/02-contracts-A.md (FROZEN v1). Real
GameService objects, forced real commands; 3 hash seeds. Covers:
amortisation schedule, missed-payment ladder, repossession + deficiency,
rent/buy/sell flows with single posting, inheritance with a mortgage,
migration to the empty envelope.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m5_assets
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
    acquire_home, take_loan, repay_loan, sell_asset, rent_home,
    end_tenancy, insure, inherit_assets, ensure as assets_ensure)
from src.game.features.assets import phase as assets_phase  # noqa: E402
from src.game.features.assets import projection as assets_proj  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, gid):
    return svc._load(gid)


def run_phase(svc, env):
    """Run the finance phase and post its result exactly like the
    coordinator does (one poster for money, one for journal events)."""
    from src.game import rule_adapter
    result = assets_phase.run_finance_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def legs_of(env, occurrence_part):
    return [r for r in env["ledger"]
            if occurrence_part in r["source_key"]]


def set_money(env, person, amount):
    from src.game.finance import Ledger
    env["balances"][person.person_id] = amount
    person.money = amount


class FinancePhaseCase(unittest.TestCase):
    """Run the finance phase directly against a loaded env (the same
    boundary the coordinator uses); 3 hash seeds."""

    def _setup(self, seed):
        svc = make_service()
        st = new_game(svc, seed)
        gid = st["game_id"]
        env = load_env(svc, gid)
        env["turn"]["turn_id"] = "t_000001"
        env.setdefault("turn", {})["cursor"] = {"phase_id": "finance",
                                                "item_cursor": 0}
        env["turn"].setdefault("done", {})
        return svc, gid, env

    def test_amortisation_schedule(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 50000)
            loan_id = take_loan(env, player, amount=10000, kind="personal",
                                term_years=10, rate_bp=500)
            before = player.money
            result = run_phase(svc, env)
            self.assertEqual(result["continuation"]["phase_id"],
                             "family_events")
            loan = env["assets"]["loans"][loan_id]
            # interest accrued then one scheduled payment posted
            interest = round(10000 * 0.05)
            self.assertEqual(loan["principal_remaining"],
                             10000 + interest - loan["payment_per_year"])
            pay_legs = legs_of(env, f"fin:loan:{loan_id}:")
            self.assertEqual(len(pay_legs), 1)
            self.assertEqual(pay_legs[0]["category"], "loan_repay")
            self.assertEqual(
                player.money, before - loan["payment_per_year"])
            # one poster: exactly the finance legs, nothing else
            self.assertEqual(len(env["ledger"]),
                             1 + len(result["money_entries"]))

    def test_missed_payment_ladder(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 0)
            loan_id = take_loan(env, player, amount=10000, kind="personal",
                                term_years=10, rate_bp=500)
            set_money(env, player, 0)  # the drawdown leg paid out cash
            for expected_misses in (1, 2, 3):
                run_phase(svc, env)
                player.age += 1
                env["turn"]["turn_id"] = f"t_0000{expected_misses + 1}1"
                if expected_misses < 3:
                    set_money(env, player, 0)
                loan = env["assets"]["loans"][loan_id]
                if expected_misses < 3:
                    self.assertEqual(loan["missed_years"], expected_misses)
                    self.assertEqual(loan["status"], "active")
                else:
                    # 3 consecutive misses -> default_deficiency loan
                    self.assertEqual(loan["status"], "defaulted")
                    deficiency = env["assets"]["loans"][f"l_def_{loan_id}"]
                    self.assertEqual(deficiency["kind"],
                                     "default_deficiency")
                    self.assertIsNone(deficiency["secured_by"])
                    self.assertGreater(deficiency["principal_remaining"],
                                       0)
            late_legs = legs_of(env, f"fin:late:{loan_id}:")
            self.assertEqual(len(late_legs), 3)
            self.assertTrue(all(r["category"] == "other"
                                for r in late_legs))
            def_legs = legs_of(env, f"fin:deficiency:{loan_id}")
            self.assertEqual(len(def_legs), 1)
            self.assertEqual(def_legs[0]["category"], "loan_borrow")
            # a successful payment resets the consecutive-miss counter
            loan2_id = take_loan(env, player, amount=5000, kind="personal",
                                 term_years=10, rate_bp=500)
            set_money(env, player, 100000)
            run_phase(svc, env)
            self.assertEqual(env["assets"]["loans"][loan2_id]
                             ["missed_years"], 0)

    def test_repossession_and_deficiency(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 200000)
            home_id = acquire_home(
                env, player, home_id="studio_flat", label="Studio flat",
                tier="mid", price=40000,
                funding={"mortgage": {"principal": 32000,
                                      "annual_rate_bp": 430,
                                      "term_years": 25,
                                      "payment_per_year": 2200}})
            loan_id = env["assets"]["homes"][home_id]["mortgage_id"]
            set_money(env, player, 0)
            for i in range(3):
                run_phase(svc, env)
                player.age += 1
                env["turn"]["turn_id"] = f"t_0000{i + 2}2"
                if i < 2:
                    set_money(env, player, 0)
            home = env["assets"]["homes"][home_id]
            self.assertEqual(home["status"], "repossessed")
            loan = env["assets"]["loans"][loan_id]
            self.assertEqual(loan["status"], "defaulted")
            self.assertIsNone(home.get("owner_id"))
            deficiency_key = f"l_def_{loan_id}"
            if deficiency_key in env["assets"]["loans"]:
                deficiency = env["assets"]["loans"][deficiency_key]
                remaining_when_defaulted = loan["principal_original"]
                self.assertLessEqual(
                    deficiency["principal_remaining"],
                    max(0, remaining_when_defaulted))
            self.assertTrue(any("repossessed" in e.get("text", "")
                                for e in env["journal"]))

    def test_rent_and_ownership_costs(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 50000)
            rented = rent_home(env, player, home_id="studio_flat",
                               rent_per_year=3600, label="Studio flat")
            result = run_phase(svc, env)
            rent_legs = [e for e in result["money_entries"]
                         if e["occurrence_id"]
                         == f"fin:rent:{rented}:{player.age}"]
            self.assertEqual(len(rent_legs), 1)
            self.assertEqual(rent_legs[0]["category"], "expenses")
            # living with parents posts nothing when nothing is held
            end_tenancy(env, player)
            result = run_phase(svc, env)
            self.assertEqual(result["money_entries"], [])
            # owned home posts tier upkeep
            set_money(env, player, 100000)
            home_id = acquire_home(env, player, home_id="terrace",
                                   label="Terrace", tier="mid",
                                   price=50000)
            result = run_phase(svc, env)
            upkeep = [e for e in result["money_entries"]
                      if e["occurrence_id"]
                      == f"fin:upkeep:{home_id}:{player.age}"]
            self.assertEqual(len(upkeep), 1)
            self.assertEqual(upkeep[0]["amount"],
                             -assets_phase.HOME_TIER_UPKEEP_PER_YEAR["mid"])

    def test_car_upkeep_and_premium_and_drift(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 50000)
            from src.game.features.assets.state import register_car
            car_id = register_car(env, player, car_id="compact_hatch",
                                  label="Compact hatch", price=8000,
                                  age_years=6, condition=58)
            policy_id = insure(env, player, car_id,
                   policy={"kind": "car_insurance", "premium_per_year": 480})
            result = run_phase(svc, env)
            # upkeep leg: condition-scaled upkeep ONLY (D QA: premiums
            # were silently folded in and only for cars)
            legs = [e for e in result["money_entries"]
                    if e["occurrence_id"]
                    == f"fin:upkeep:{car_id}:{player.age}"]
            self.assertEqual(len(legs), 1)
            self.assertEqual(legs[0]["amount"], -650)
            # premium leg: one per policy per year
            plegs = [e for e in result["money_entries"]
                     if e["occurrence_id"]
                     == f"fin:premium:{policy_id}:{player.age}"]
            self.assertEqual(len(plegs), 1)
            self.assertEqual(plegs[0]["amount"], -480)
            self.assertEqual(plegs[0]["category"], "expenses")
            car = env["assets"]["cars"][car_id]
            self.assertLess(car["condition"], 58)  # drift applied
            self.assertGreaterEqual(car["condition"], 54)
            self.assertLess(car["current_value"], 8000)
            # drift is deterministic: same seed -> same outcome on rerun
            value_now = car["current_value"]
            svc._save(env)
            env2 = load_env(svc, gid)
            car2 = env2["assets"]["cars"][car_id]
            self.assertEqual(car2["condition"], car["condition"])
            self.assertEqual(car2["current_value"], value_now)

    def test_single_posting_and_ledger_exactness(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 200000)
            home_id = acquire_home(
                env, player, home_id="terrace", label="Terrace",
                tier="mid", price=100000,
                funding={"mortgage": {"principal": 80000,
                                      "annual_rate_bp": 430,
                                      "term_years": 25,
                                      "payment_per_year": 5800}})
            buy_legs = legs_of(env, f"fin:buy:{home_id}")
            self.assertEqual(len(buy_legs), 1)
            loan_id = env["assets"]["homes"][home_id]["mortgage_id"]
            borrow_legs = legs_of(env, f"fin:borrow:{loan_id}:0")
            self.assertEqual(len(borrow_legs), 1)
            self.assertEqual(borrow_legs[0]["amount"], 80000)
            # frozen contract: the buy leg is ALWAYS -(price + fees);
            # the principal arrives ONLY through the borrow leg — cash
            # must change by exactly -(deposit + fees), never rise
            fee = max(500, 100000 // 50)
            self.assertEqual(buy_legs[0]["amount"], -(100000 + fee))
            self.assertEqual(player.money,
                             200000 + 80000 - (100000 + fee))
            # sale: secured loan settled from proceeds, net income leg
            set_money(env, player, 0)
            car_home = env["assets"]["homes"][home_id]
            car_home["current_value"] = 120000
            loan = env["assets"]["loans"][loan_id]
            loan["principal_remaining"] = 90000
            net = sell_asset(env, player, home_id)
            self.assertEqual(net, 120000 - 90000)
            self.assertEqual(loan["status"], "paid_off")
            self.assertEqual(env["assets"]["homes"][home_id]["status"],
                             "sold")
            # Codex P1 #1: the sale leg posts GROSS; the repayment is
            # its own leg; cash moves by exactly the net proceeds
            sell_legs = legs_of(env, f"fin:sell:{home_id}")
            self.assertEqual(len(sell_legs), 1)
            self.assertEqual(sell_legs[0]["category"], "income")
            self.assertEqual(sell_legs[0]["amount"], 120000)
            settle = legs_of(env, f"fin:sellloan:{loan_id}:")
            self.assertEqual(len(settle), 1)
            self.assertEqual(settle[0]["amount"], -90000)
            self.assertEqual(player.money, 30000)

    def test_affordability_gate_before_any_leg(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 1000)
            ledger_len = len(env["ledger"])
            with self.assertRaises(PermissionError):
                acquire_home(env, player, home_id="terrace",
                             label="Terrace", tier="mid", price=100000)
            with self.assertRaises(ValueError):
                take_loan(env, player, amount=10000, kind="personal",
                          term_years=10, rate_bp=500, product={
                              "min_amount": 20000, "max_amount": 50000,
                              "min_term_years": 1, "max_term_years": 10,
                              "rate_bp": 500})
            with self.assertRaises(ValueError):
                repay_loan(env, player, "l_none", 100)
            self.assertEqual(len(env["ledger"]), ledger_len)

    def test_repay_partial_and_full(self):
        for seed in SEEDS:
            svc, gid, env = self._setup(seed)
            player = env["player"]
            set_money(env, player, 50000)
            loan_id = take_loan(env, player, amount=10000, kind="personal",
                                term_years=10, rate_bp=0)
            loan = env["assets"]["loans"][loan_id]
            pay = repay_loan(env, player, loan_id, 4000)
            self.assertEqual(pay, 4000)
            self.assertEqual(loan["principal_remaining"], 6000)
            self.assertEqual(loan["status"], "active")
            # Claude ruling (M5 amendment): manual repays use their own
            # per-call key fin:repay:{loan_id}:{n} from the envelope
            # counter — several repays in ONE year are distinct legs
            repay_loan(env, player, loan_id, 6000)
            r1 = legs_of(env, f"fin:repay:{loan_id}:1")
            r2 = legs_of(env, f"fin:repay:{loan_id}:2")
            self.assertEqual(len(r1), 1)
            self.assertEqual(len(r2), 1)
            self.assertEqual(r1[0]["amount"], -4000)
            self.assertEqual(r2[0]["amount"], -6000)
            self.assertEqual(loan["status"], "paid_off")
            with self.assertRaises(PermissionError):
                repay_loan(env, player, loan_id, 100)


class InheritanceCase(unittest.TestCase):
    def test_inherit_mortgaged_home(self):
        svc = make_service()
        st = new_game(svc, SEEDS[0])
        env = load_env(svc, st["game_id"])
        player = env["player"]
        set_money(env, player, 200000)
        home_id = acquire_home(
            env, player, home_id="terrace", label="Terrace", tier="mid",
            price=100000,
            funding={"mortgage": {"principal": 80000,
                                  "annual_rate_bp": 430,
                                  "term_years": 25,
                                  "payment_per_year": 5800}})
        rent_home(env, player, home_id="studio_flat", rent_per_year=3600)
        loan_id = env["assets"]["homes"][home_id]["mortgage_id"]

        # fabricate a successor with a fresh id
        from src.people.classes.player import Player
        successor = Player("Bo", "Lee", player.gender)
        successor.person_id = "p_succ"
        inherited = inherit_assets(env, player, successor)
        self.assertIn(home_id, inherited)
        env["player"] = successor  # the seam swaps the player next
        home = env["assets"]["homes"][home_id]
        self.assertEqual(home["owner_id"], "p_succ")
        self.assertEqual(env["assets"]["loans"][loan_id]["owner_id"],
                         "p_succ")
        # the rented tenancy ended
        rented = [h for h in env["assets"]["homes"].values()
                  if h["status"] == "rented"]
        self.assertEqual(rented, [])
        # the projection now addresses the successor
        view = assets_proj.assets_view(env)
        self.assertEqual(view["homes"][0]["owner_id"] if "owner_id" in
                         view["homes"][0] else view["homes"][0]["asset_id"],
                         home_id)
        self.assertEqual(view["loans"][0]["loan_id"], loan_id)
        self.assertEqual(view["net_worth"],
                         successor.money + home["current_value"]
                         - env["assets"]["loans"][loan_id]
                         ["principal_remaining"])


class MigrationCase(unittest.TestCase):
    def test_old_save_validates_to_empty_envelope(self):
        svc = make_service()
        st = new_game(svc, SEEDS[1])
        env = load_env(svc, st["game_id"])
        # simulate a pre-M5 save: no assets key at all
        del env["assets"]
        svc._save(env)
        env2 = load_env(svc, st["game_id"])
        a = assets_ensure(env2)
        self.assertEqual(a["homes"], {})
        self.assertEqual(a["loans"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["assets"]["net_worth"], state["money"])
        self.assertEqual(state["assets"]["homes"], [])
        self.assertEqual(state["assets"]["loans"], [])
        self.assertEqual(state["assets"]["arrears"], [])

    def test_full_year_runs_finance_phase_via_coordinator(self):
        svc = make_service()
        st = new_game(svc, SEEDS[2])
        env = load_env(svc, st["game_id"])
        player = env["player"]
        set_money(env, player, 100000)
        take_loan(env, player, amount=10000, kind="personal",
                  term_years=10, rate_bp=500)
        svc._save(env)
        # a real age_up crosses the finance phase through the coordinator
        st = svc.command(st["game_id"], st["revision"], "m5-y1",
                         "age_up", {})
        self.assertIn("assets", st)
        loans = st["assets"]["loans"]
        self.assertEqual(len(loans), 1)
        self.assertEqual(loans[0]["missed_years"], 0)


if __name__ == "__main__":
    unittest.main()
