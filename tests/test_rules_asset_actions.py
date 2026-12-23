"""M5 assets rule-action paths (Kimi C) — against A's real engine.

Every command runs through the REAL command boundary (svc.command);
money entries returned by the commands post through the one ledger on
the service side, so balances and env["assets"] are asserted after
fresh reloads. Gates are C-owned; state mutations are A's appliers
(src/game/features/assets) reached through the frozen call contract.

Run: python3 -m unittest tests.test_rules_asset_actions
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
        import src.game.features.assets  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's assets engine (features/assets) not landed yet")
class AssetActionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m5-actions-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 60000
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

    def assets(self, env):
        return env.get("assets") or {}

    # ---- typed validation (400 before any mutation) -------------------
    def test_rent_home_validation(self):
        e = self.cmd_error("rent_home", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("rent_home", {"home_id": "nope"})
        self.assertEqual(e.code, "invalid_input")
        self.assertIn("unknown home", e.message)

    def test_buy_car_validation(self):
        e = self.cmd_error("buy_car", {"car_id": "compact_hatch",
                                       "condition": "shiny"})
        self.assertEqual(e.code, "invalid_input")

    def test_take_loan_validation(self):
        e = self.cmd_error("take_loan", {"product_id": "nope",
                                         "amount": 1000})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("take_loan", {"product_id": "personal_loan",
                                         "amount": 5})
        self.assertEqual(e.code, "invalid_input")
        self.assertIn("between", e.message)

    def test_repay_loan_validation(self):
        e = self.cmd_error("repay_loan", {"loan_id": "l_9",
                                          "amount": 100})
        self.assertEqual(e.code, "not_found")
        self.cmd("take_loan", {"product_id": "personal_loan",
                               "amount": 1000})
        env = self.env()
        loan_id = next(iter(self.assets(env)["loans"]))
        e = self.cmd_error("repay_loan", {"loan_id": loan_id,
                                          "amount": 0})
        self.assertEqual(e.code, "invalid_input")

    def test_sell_unknown_asset_404(self):
        e = self.cmd_error("sell_car", {"asset_id": "c_99"})
        self.assertEqual(e.code, "not_found")
        e = self.cmd_error("sell_possession", {"asset_id": "p_99"})
        self.assertEqual(e.code, "not_found")

    # ---- gates (409 with precise reasons) ------------------------------
    def test_mortgage_only_via_buy_home(self):
        e = self.cmd_error("take_loan", {"product_id": "home_mortgage",
                                         "amount": 100000})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("buy a home", e.message)

    def test_rent_home_full_path_and_once(self):
        self.cmd("rent_home", {"home_id": "studio_flat"})
        env = self.env()
        self.assertTrue(any(h.get("tenancy")
                            for h in self.assets(env).get("homes",
                                                          {}).values()))
        e = self.cmd_error("rent_home", {"home_id": "one_bed_flat"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already renting", e.message)

    def test_rent_home_posts_deposit_leg_exactly_once(self):
        # the command's returned leg: exactly one deposit, frozen key
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, "rent_home",
                                 {"home_id": "studio_flat"}, None)
        legs = result["money_entries"]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["category"], "expenses")
        self.assertEqual(legs[0]["amount"], -300)  # 1 month of 3600/yr
        self.assertIn("fin:rent:deposit:studio_flat",
                      legs[0]["occurrence_id"])
        texts = [ev["text"] for ev in result["events"]]
        self.assertTrue(any("Studio flat" in t for t in texts))
        # through the command boundary each tenancy posts its own leg
        before = self.env()["player"].money
        self.cmd("rent_home", {"home_id": "studio_flat"})
        self.cmd("end_tenancy", {})
        self.cmd("rent_home", {"home_id": "studio_flat"})
        after = self.env()["player"].money
        self.assertEqual(after, before - 600)
        env = self.env()
        deposits = [row for row in env["ledger"]
                    if "fin:rent:deposit:studio_flat"
                    in row["source_key"]]
        self.assertEqual(len(deposits), 2)

    def test_rent_home_unaffordable_409(self):
        env = self.env()
        env["player"].money = 100
        self.svc._save(env)
        e = self.cmd_error("rent_home", {"home_id": "studio_flat"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("cannot afford", e.message)

    def test_buy_home_creates_mortgage(self):
        # buyer who can cover the deposit but not the price, with the
        # steady income the mortgage affordability rule requires
        env = self.env()
        env["player"].money = 8000
        env["balances"][env["player"].person_id] = 8000
        env["player"].has_job = True
        env["player"].salary = 50000
        self.svc._save(env)
        self.cmd("buy_home", {"home_id": "studio_flat"})
        env = self.env()
        loan = next(l for l in self.assets(env)["loans"].values())
        self.assertEqual(loan["kind"], "mortgage")
        self.assertEqual(loan["principal_remaining"], 37800)
        self.assertTrue(any(h.get("status") == "owned"
                            for h in self.assets(env)["homes"].values()))
        e = self.cmd_error("buy_home", {"home_id": "one_bed_flat"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already own", e.message)
        # the mortgage loan is active; only one direct loan of each
        # product is allowed, but a personal loan is a different kind
        self.cmd("take_loan", {"product_id": "personal_loan",
                               "amount": 3000})

    def test_buy_home_cash_buyer_pays_price_no_loan(self):
        # M13 spec/dispatch parity (freeze 3): a cash buyer pays exactly
        # the advertised price + fees and takes no mortgage — the same
        # number the spec showed for "Price + fees"
        self.cmd("buy_home", {"home_id": "studio_flat"})
        env = self.env()
        self.assertEqual(self.assets(env)["loans"], {})
        home = next(h for h in self.assets(env)["homes"].values()
                    if h.get("status") == "owned")
        self.assertEqual(home["mortgage_id"], None)

    def test_take_and_repay_loan(self):
        self.cmd("take_loan", {"product_id": "personal_loan",
                               "amount": 5000})
        env = self.env()
        loan = next(l for l in self.assets(env)["loans"].values())
        self.assertEqual(loan["kind"], "personal")
        self.assertEqual(loan["annual_rate_bp"], 800)  # good band
        e = self.cmd_error("take_loan", {"product_id": "personal_loan",
                                         "amount": 2000})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already have an active loan", e.message)
        self.cmd("repay_loan", {"loan_id": loan["loan_id"],
                                "amount": 2000})
        env = self.env()
        loan = self.assets(env)["loans"][loan["loan_id"]]
        self.assertEqual(loan["principal_remaining"], 3000)
        e = self.cmd_error("repay_loan",
                           {"loan_id": loan["loan_id"], "amount": 99999})
        self.assertEqual(e.code, "not_allowed")
        # A's M5 amendment (Claude ruling, re-issued): manual repays
        # post the per-call key fin:repay:{loan_id}:{n}, so a SECOND
        # repayment in the same year is legal and a distinct leg
        self.cmd("repay_loan", {"loan_id": loan["loan_id"],
                                "amount": 1000})
        env = self.env()
        legs = [row for row in env["ledger"]
                if "fin:repay:%s" % loan["loan_id"] in row["source_key"]]
        self.assertEqual(len(legs), 2)
        self.assertEqual({row["amount"] for row in legs}, {-2000, -1000})
        loan = self.assets(env)["loans"][loan["loan_id"]]
        self.assertEqual(loan["principal_remaining"], 2000)
        # and the next year works too
        env = self.env()
        env["player"].age = 21
        self.svc._save(env)
        self.cmd("repay_loan", {"loan_id": loan["loan_id"],
                                "amount": 2000})
        self.cmd("take_loan", {"product_id": "personal_loan",
                               "amount": 1000})

    def test_buy_car_used_and_insure(self):
        money_before = self.env()["player"].money
        self.cmd("buy_car", {"car_id": "compact_hatch",
                             "condition": "used"})
        env = self.env()
        car = next(iter(self.assets(env)["cars"].values()))
        self.assertEqual(car["current_value"], 8250)  # 15000 * 0.55
        self.assertEqual(self.env()["player"].money,
                         money_before - 8250)
        self.cmd("insure_car", {"asset_id": car["asset_id"],
                                "product_id": "third_party"})
        env = self.env()
        self.assertTrue(any(pol.get("asset_id") == car["asset_id"]
                            for pol in
                            self.assets(env)["policies"].values()))
        e = self.cmd_error("insure_car",
                           {"asset_id": car["asset_id"],
                            "product_id": "fully_comprehensive"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already insured", e.message)

    def test_sell_car_posts_income_leg(self):
        self.cmd("buy_car", {"car_id": "old_banger", "condition": "used"})
        env = self.env()
        car = next(iter(self.assets(env)["cars"].values()))
        before = self.env()["player"].money
        self.cmd("sell_car", {"asset_id": car["asset_id"]})
        env = self.env()
        self.assertEqual(env["player"].money,
                         before + car["current_value"])
        self.assertEqual(self.assets(env)["cars"][car["asset_id"]]
                         ["status"], "sold")

    def test_buy_car_underage_and_poor(self):
        env = self.env()
        env["player"].age = 17
        self.svc._save(env)
        e = self.cmd_error("buy_car", {"car_id": "compact_hatch",
                                       "condition": "used"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("too young", e.message)
        env = self.env()
        env["player"].age = 20
        env["player"].money = 100
        self.svc._save(env)
        e = self.cmd_error("buy_car", {"car_id": "compact_hatch",
                                       "condition": "used"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("cannot afford", e.message)

    def test_possession_buy_sell_roundtrip(self):
        before = self.env()["player"].money
        self.cmd("buy_possession", {"possession_id": "secondhand_guitar"})
        env = self.env()
        self.assertEqual(env["player"].money, before - 220)
        pid = next(iter(self.assets(env)["possessions"]))
        self.cmd("sell_possession", {"asset_id": pid})
        env = self.env()
        self.assertEqual(self.assets(env)["possessions"][pid]["status"],
                         "sold")

    def test_sell_home_not_owned(self):
        e = self.cmd_error("sell_home", {})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("do not own", e.message)

    # ---- Amendment 1: mortgage affordability (income rule) ------------
    def _mortgage_fixture(self, money, has_job, salary):
        env = self.env()
        env["player"].money = money
        env["player"].has_job = has_job
        env["player"].salary = salary
        self.svc._save(env)

    def test_unemployed_with_deposit_cannot_get_mortgage(self):
        # the reported hole: deposit money but no income
        self._mortgage_fixture(10000, False, 0)
        e = self.cmd_error("buy_home", {"home_id": "studio_flat"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("steady income", e.message)

    def test_income_must_cover_repayment_multiple(self):
        # studio_flat: payment ~= 3137/yr at the good band; 2.5x is
        # ~7843 — a salary just under refuses, just over passes
        self._mortgage_fixture(10000, True, 7000)
        e = self.cmd_error("buy_home", {"home_id": "studio_flat"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("steady income", e.message)
        self._mortgage_fixture(10000, True, 9000)
        self.cmd("buy_home", {"home_id": "studio_flat"})
        env = self.env()
        self.assertTrue(any(h.get("status") == "owned"
                            for h in self.assets(env).get("homes",
                                                          {}).values()))

    def test_cash_buyer_skips_income_rule(self):
        # cash for the full price needs no job
        self._mortgage_fixture(50000, False, 0)
        self.cmd("buy_home", {"home_id": "studio_flat"})
        env = self.env()
        loan = next(iter(self.assets(env)["loans"].values()), None)
        # cash path still funds through the mortgage product but the
        # gate passed purely on cash; what matters: no refusal
        self.assertTrue(any(h.get("status") == "owned"
                            for h in self.assets(env).get("homes",
                                                          {}).values()))

    def test_income_rule_advertised_in_specs(self):
        self._mortgage_fixture(10000, False, 0)
        env = self.env()
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "buy_home"
                    and s["home_id"] == "studio_flat")
        self.assertFalse(spec["enabled"])
        self.assertIn("steady income", spec["reason"])

    def test_buy_home_known_costs_include_fees(self):
        # D finding: the preview showed 4200 but 5040 was charged
        # (deposit + A's purchase fee). known_costs must match the leg.
        self._mortgage_fixture(10000, True, 9000)
        env = self.env()
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "buy_home"
                    and s["home_id"] == "studio_flat")
        self.assertTrue(spec["enabled"])
        total = sum(k["amount"] for k in spec["known_costs"])
        self.assertEqual(total, 5040)  # 4200 deposit + 840 fee
        # and the actual net charge matches the preview: A posts the
        # full price+fees purchase leg and the mortgage drawdown in
        # one group (net cash out = deposit + fees)
        self.cmd("buy_home", {"home_id": "studio_flat"})
        env = self.env()
        group = [row for row in env["ledger"]
                 if row.get("group_id", "").startswith("buy:h_")]
        self.assertEqual(sum(row["amount"] for row in group), -5040)


class AssetSpecTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m5-specs-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 60000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_specs_cover_catalogues_and_state(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        specs = ra.asset_specs(ctx)
        ids = {s["id"] for s in specs}
        self.assertTrue({"rent_home", "buy_home", "buy_car",
                         "buy_possession", "take_loan"} <= ids)
        for s in specs:
            self.assertEqual(s["category"], "assets")
            for key in ("label", "enabled", "reason", "limits",
                        "known_costs"):
                self.assertIn(key, s)
        rentable = [s for s in specs if s["id"] == "rent_home"]
        self.assertTrue(any(s["enabled"] for s in rentable))

    def test_spec_gate_matches_dispatch(self):
        # an enabled spec dispatches cleanly; a disabled one refuses
        # with the advertised reason (single-source gate proof)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "rent_home" and s["enabled"])
        self.svc.command(self.gid, env["revision"], "req-parity",
                         "rent_home", {"home_id": spec["home_id"]})
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "rent_home")
        self.assertFalse(spec["enabled"])
        self.assertIn("already renting", spec["reason"])
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"], "req-parity-2",
                             "rent_home", {"home_id": spec["home_id"]})
        self.assertEqual(cm.exception.code, "not_allowed")

    def test_specs_disabled_reason_matches_gate(self):
        env = self.svc._load(self.gid)
        env["player"].money = 10
        self.svc._save(env)
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        specs = ra.asset_specs(ctx)
        for s in specs:
            if s["id"] in ("rent_home", "buy_home", "buy_car",
                           "buy_possession"):
                self.assertFalse(s["enabled"])
                self.assertTrue(s["reason"])

    def test_school_player_gets_no_asset_specs(self):
        env = self.svc._load(self.gid)
        env["player"].age = 12
        env["player"].grades = []
        self.svc._save(env)
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        self.assertEqual(ra.asset_specs(ctx), [])
        env = self.svc._load(self.gid)
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"], "req-school",
                             "rent_home", {"home_id": "studio_flat"})
        self.assertEqual(cm.exception.code, "not_allowed")


if __name__ == "__main__":
    unittest.main()
