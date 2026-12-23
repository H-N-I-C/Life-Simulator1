"""M10 business action + event paths (Kimi C) — against A's real
engine. A posts every business leg (founding transfer, stock, P&L);
C validates, gates, journals, prices, and posts only the broker fee.

Run: python3 -m unittest tests.test_rules_business_actions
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
    def __init__(self, value=0.0):
        self.value = value

    def random(self):
        return self.value

    def randrange(self, n):
        return 0

    def randint(self, lo, hi):
        return lo


def _engine_available():
    try:
        import src.game.features.business  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class BusinessLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-biz-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 100000
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload, rng=None):
        from src.game import rule_adapter
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, action, payload, rng)
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        return result, self.env()

    def cmd_error(self, action, payload, rng=None):
        env = self.env()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "e-%s" % action, action, payload)
        return cm.exception

    def test_start_validation_and_one_business(self):
        e = self.cmd_error("start_business", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("start_business",
                           {"business_id": "no_such_thing"})
        self.assertEqual(e.code, "invalid_input")
        # not enough set-aside cash
        env = self.env()
        env["player"].money = 5000
        self.svc._save(env)
        e = self.cmd_error("start_business",
                           {"business_id": "corner_bakery"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("set aside", e.message)

    def test_found_posts_capital_transfer_once(self):
        before = self.env()["player"].money
        _, env = self.cmd("start_business",
                          {"business_id": "bike_repair_shop"})
        capital = 5000  # tier quote at the default residence
        self.assertEqual(env["player"].money, before - capital)
        found = [r for r in env["ledger"]
                 if "m10:found:" in (r.get("source_key") or "")]
        biz_side = [r for r in env["ledger"]
                    if "m10:capital:" in (r.get("source_key") or "")]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["amount"], -capital)
        self.assertEqual(len(biz_side), 1)
        self.assertEqual(biz_side[0]["amount"], capital)
        # second business refused (ruling 9)
        e = self.cmd_error("start_business",
                           {"business_id": "corner_bakery"})
        self.assertIn("already run a business", e.message)

    def test_hire_and_fire_named_staff(self):
        self.cmd("start_business",
                 {"business_id": "bike_repair_shop"})
        _, env = self.cmd("hire_staff", {"n": 1}, _ForcedRng(0.0))
        rec = None
        for r in (env.get("businesses") or {}).get("entries",
                                                   {}).values():
            if r.get("status") == "active":
                rec = r
        self.assertIsNotNone(rec)
        self.assertEqual(len(rec.get("staff") or []), 1)
        name = rec["staff"][0].get("name")
        self.assertTrue(name)
        _, env = self.cmd("lay_off_staff", {"n": 1})
        rec = next(r for r in
                   (env.get("businesses") or {})
                   .get("entries", {}).values()
                   if r.get("status") == "active")
        self.assertEqual(len(rec.get("staff") or []), 0)

    def test_sell_and_fold(self):
        self.cmd("start_business",
                 {"business_id": "bike_repair_shop"})
        before = self.env()["player"].money
        _, env = self.cmd("close_business",
                          {"reason": "sell"}, _ForcedRng(0.0))
        rec = next(iter((env.get("businesses") or {})
                        .get("entries", {}).values()))
        self.assertIn(rec.get("status"), ("sold", "closed"))
        sale = [r for r in env["ledger"]
                if "m10:sale:" in (r.get("source_key") or "")]
        self.assertTrue(sale)
        # a new business is legal again after selling
        _, env = self.cmd("start_business",
                          {"business_id": "bookkeeping_service"})
        self.assertTrue(any(r.get("status") == "active"
                            for r in (env.get("businesses") or {})
                            .get("entries", {}).values()))
        self.cmd("close_business", {"reason": "fold"})
        env = self.env()
        self.assertTrue(any(r.get("status") in ("closed", "folded")
                            for r in (env.get("businesses") or {})
                            .get("entries", {}).values()))


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class InvestAndRentTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-inv-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 200000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload, rng=None):
        from src.game import rule_adapter
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, action, payload, rng)
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        return result, self.env()

    def test_invest_posts_purchase_and_fee(self):
        engine = None
        import src.game.features.business as engine
        env = self.env()
        price = engine.market_price(env, "broad_index_fund")
        self.assertGreater(price, 0)
        before = env["player"].money
        result, env = self.cmd("invest",
                               {"instrument_id": "broad_index_fund",
                                "amount": price * 10})
        units = 10
        self.assertEqual(env["player"].money,
                         before - units * price - 10)
        holding = ((env.get("portfolio") or {})
                   .get("holdings", {})
                   .get(env["player"].person_id, {})
                   .get("broad_index_fund"))
        self.assertEqual(holding.get("units"), units)
        # A's M10 Amendment: the fee rides INSIDE A's single buy leg
        # — C posts no money entry for a trade anymore
        self.assertEqual(result.get("money_entries") or [], [])
        legs = [r for r in env["ledger"]
                if "m10:stock:buy:" in (r.get("source_key") or "")]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -(units * price + 10))

    def test_divest_sells_units(self):
        import src.game.features.business as engine
        self.cmd("invest", {"instrument_id": "broad_index_fund",
                            "amount": 5000})
        env = self.env()
        holding = ((env.get("portfolio") or {})
                   .get("holdings", {})
                   .get(env["player"].person_id, {})
                   .get("broad_index_fund"))
        before = env["player"].money
        _, env = self.cmd("divest",
                          {"instrument_id": "broad_index_fund",
                           "amount": 5000})
        self.assertGreater(env["player"].money, before)
        holding2 = ((env.get("portfolio") or {})
                    .get("holdings", {})
                    .get(env["player"].person_id, {})
                    .get("broad_index_fund"))
        self.assertEqual((holding2 or {}).get("units", 0), 0)

    def test_rent_out_home_let_and_end(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "buy-1",
                         "buy_home", {"home_id": "studio_flat"})
        env = self.env()
        asset_id = next(a for a, h in
                        (env.get("assets") or {}).get("homes", {})
                        .items() if h.get("status") == "owned")
        _, env = self.cmd("rent_out_home", {"asset_id": asset_id},
                          _ForcedRng(0.0))
        home = (env.get("assets") or {})["homes"][asset_id]
        rental = home.get("rental") or {}
        self.assertEqual(rental.get("status"), "let")
        self.assertTrue(rental.get("tenant_label"))
        _, env = self.cmd("end_rental", {"asset_id": asset_id})
        home = (env.get("assets") or {})["homes"][asset_id]
        self.assertNotEqual((home.get("rental") or {}).get("status"),
                            "let")

    def test_sold_home_offers_no_tenancy_to_end(self):
        env = self.env()
        self.svc.command(self.gid, env["revision"], "buy-1",
                         "buy_home", {"home_id": "studio_flat"})
        env = self.env()
        asset_id = next(a for a, h in env["assets"]["homes"].items()
                        if h.get("status") == "owned")
        self.cmd("rent_out_home", {"asset_id": asset_id}, _ForcedRng(0.0))

        def offered():
            env = self.env()
            return [s["asset_id"] for s in
                    ra.action_specs(RuleContext(env, self.svc))
                    if s["id"] == "end_rental"]

        self.assertEqual(offered(), [asset_id])
        self.svc.command(self.gid, self.env()["revision"], "sell-1",
                         "sell_home", {"asset_id": asset_id})
        self.assertEqual(self.env()["assets"]["homes"][asset_id]["status"],
                         "sold")
        self.assertEqual(offered(), [])


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class M10EventGateTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-gates-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _serve(self, fixture):
        svc = self.svc
        env = svc._load(self.gid)
        env["player"].age = 30
        svc._save(env)
        fixture()
        env = svc._load(self.gid)
        ctx = RuleContext(env, svc)
        out = set()
        for e in event_mod.EventEngine(
                event_mod.load_event_files()).events:
            if not e["id"].startswith("m10_"):
                continue
            b = event_mod.v3_bindable(e, env["player"].person_id, ctx)
            if b is None:
                continue
            if event_mod.evaluate_v3_conditions(
                    e.get("conditions") or {}, ctx, b,
                    env["player"].person_id):
                out.add(e["id"])
        return out

    def _fund(self, money):
        env = self.svc._load(self.gid)
        env["player"].money = money
        self.svc._save(env)

    def test_empty_envelope_serves_only_the_scam_tip(self):
        self._fund(100)
        served = self._serve(lambda: None)
        self.assertEqual(served, {"m10_mkt_scam_tip"})

    def test_business_fixture_serves_business_events(self):
        def fixture():
            self._fund(100000)
            env = self.svc._load(self.gid)
            ctx = RuleContext(env, self.svc)
            ra.cmd_start_business(
                ctx, env["player"],
                {"business_id": "bike_repair_shop"}, _ForcedRng())
            self.svc._save(ctx._env)
        served = self._serve(fixture)
        self.assertIn("m10_biz_inspector", served)
        self.assertIn("m10_biz_supplier", served)
        self.assertNotIn("m10_ten_late_rent", served)
        self.assertNotIn("m10_ten_boiler", served)
        self.assertNotIn("m10_mkt_dip", served)
        self.assertNotIn("m10_mkt_dividend", served)

    def test_holding_fixture_serves_market_events(self):
        def fixture():
            self._fund(200000)
            env = self.svc._load(self.gid)
            ctx = RuleContext(env, self.svc)
            import src.game.features.business as engine
            price = engine.market_price(env, "broad_index_fund")
            ra.cmd_invest(ctx, env["player"],
                          {"instrument_id": "broad_index_fund",
                           "amount": price * 5}, _ForcedRng())
            self.svc._save(ctx._env)
        served = self._serve(fixture)
        self.assertIn("m10_mkt_dip", served)
        self.assertIn("m10_mkt_fee_letter", served)
        self.assertFalse(any(i.startswith("m10_biz_") for i in served))


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class BusinessProjectionTests(unittest.TestCase):
    """BLOCKER fix: business specs must reach get_state()
    ['available_actions'] through the REAL service path (the adult
    branch wiring, same failure mode as M8/M9)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-proj-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 28
        env["player"].money = 60000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _business(self):
        state = self.svc.get_state(self.gid)
        return [a for a in (state.get("available_actions") or [])
                if a.get("category") == "business"]

    def test_specs_reach_available_actions(self):
        specs = self._business()
        starts = [s for s in specs if s["id"] == "start_business"]
        invests = [s for s in specs if s["id"] == "invest"]
        self.assertEqual(len(starts), 6, specs[:3])
        self.assertEqual(len(invests), 3)
        for s in starts:
            self.assertTrue(s["enabled"], s["reason"])
        # a home can be rented out once owned (a job satisfies the
        # mortgage income rule)
        env = self.svc._load(self.gid)
        env["player"].has_job = True
        env["player"].salary = 50000
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "proj-buy",
                         "buy_home", {"home_id": "studio_flat"})
        state = self.svc.get_state(self.gid)
        rents = [a for a in (state.get("available_actions") or [])
                 if a.get("id") == "rent_out_home"]
        self.assertEqual(len(rents), 1)
        self.assertTrue(rents[0]["enabled"])

    def test_state_business_projection_shape(self):
        state = self.svc.get_state(self.gid)
        biz = state.get("business") or {}
        # the projection exists (guarded, additive); the market list
        # content is A-owned — assert the key shape only
        self.assertIn("market", biz)


class AmountInputAdvertisedTests(unittest.TestCase):
    """B finding: invest/divest require a numeric 'amount' — the spec
    must advertise the input (M2.5 dialect) so B needs no interim
    field; enabled/reason parity with dispatch."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-inputs-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 28
        env["player"].money = 60000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _specs(self):
        env = self.svc._load(self.gid)
        return ra.business_specs(RuleContext(env, self.svc))

    def test_invest_advertises_amount_input(self):
        invests = [s for s in self._specs() if s["id"] == "invest"]
        self.assertEqual(len(invests), 3)
        for s in invests:
            inputs = s.get("inputs") or []
            amount = [i for i in inputs if i["id"] == "amount"]
            self.assertEqual(len(amount), 1, s["instrument_id"])
            field = amount[0]
            self.assertEqual(field["type"], "number")
            self.assertTrue(field["required"])
            self.assertTrue(field["integer"])
            self.assertEqual(field["min"], 100)
            self.assertEqual(field["max"], 60000)
        # parity: the projected spec carries the same input
        state = self.svc.get_state(self.gid)
        proj = [a for a in (state.get("available_actions") or [])
                if a.get("id") == "invest"]
        self.assertTrue(all(
            any(i.get("id") == "amount" for i in (a.get("inputs") or []))
            for a in proj))

    def test_divest_advertises_bounded_amount(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        import src.game.features.business as engine
        price = engine.market_price(env, "broad_index_fund")
        ra.cmd_invest(ctx, env["player"],
                      {"instrument_id": "broad_index_fund",
                       "amount": price * 5}, None)
        self.svc._save(ctx._env)
        divests = [s for s in self._specs() if s["id"] == "divest"]
        self.assertTrue(divests)
        for s in divests:
            amount = [i for i in (s.get("inputs") or [])
                      if i["id"] == "amount"]
            self.assertEqual(len(amount), 1, s)
            self.assertEqual(amount[0]["min"], price)
            self.assertEqual(amount[0]["max"], price * 5)


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class CodexM10FixTests(unittest.TestCase):
    """codex-m10-review #1 (invest must gate on amount + broker fee)
    and #4 (an owned active business is bequestable through the public
    write_will command)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-codex-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 100000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd_error(self, action, payload):
        env = self.env()
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "e-%s" % action, action, payload)
        return cm.exception

    def cmd(self, action, payload, rng=None):
        from src.game import rule_adapter
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, action, payload, rng)
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        return result, self.env()

    def _price(self):
        import src.game.features.business as engine
        return engine.market_price(self.env(), "broad_index_fund")

    def test_invest_edge_amount_alone_passes_but_fee_overdraws_refuses(self):
        price = self._price()
        env = self.env()
        env["player"].money = price  # exactly the trade, no room for fee
        self.svc._save(env)
        e = self.cmd_error("invest",
                           {"instrument_id": "broad_index_fund",
                            "amount": price})
        self.assertEqual(e.code, "not_allowed")
        env = self.env()
        self.assertEqual(env["player"].money, price)
        self.assertFalse(((env.get("portfolio") or {})
                          .get("holdings", {})
                          .get(env["player"].person_id, {})))

    def test_invest_exact_trade_plus_fee_succeeds_and_never_below_zero(self):
        price = self._price()
        env = self.env()
        env["player"].money = price + 10
        self.svc._save(env)
        result, env = self.cmd("invest",
                               {"instrument_id": "broad_index_fund",
                                "amount": price})
        self.assertEqual(env["player"].money, 0)
        holding = ((env.get("portfolio") or {})
                   .get("holdings", {})
                   .get(env["player"].person_id, {})
                   .get("broad_index_fund"))
        self.assertEqual(holding["units"], 1)

    def _found_bakery(self):
        result, env = self.cmd("start_business",
                               {"business_id": "corner_bakery"})
        biz = (env.get("businesses") or {}).get("entries") or {}
        active = [b for b in biz.values()
                  if b.get("status") == "active"]
        self.assertEqual(len(active), 1)
        return active[0]["business_id"], env

    def _add_child(self, env):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        player = env["player"]
        child = Child("Sam", player.lastname, Gender.Male, 50, 50,
                      player.parents.get("Mother"),
                      player.parents.get("Father"))
        child.age = 20
        player.children = list(getattr(player, "children", []) or [])
        player.children.append(child)
        self.svc._save(env)
        return child.person_id

    def test_business_bequest_writable_through_public_will(self):
        bid, env = self._found_bakery()
        child_id = self._add_child(env)
        result, env = self.cmd("write_will",
                               {"heir_id": child_id,
                                "bequests": [{"asset_id": bid,
                                              "heir_id": child_id}]})
        wills = (env.get("wills") or {}).get("entries") or {}
        rec = wills.get(env["player"].person_id)
        self.assertIsNotNone(rec)
        bequests = rec.get("bequests") or []
        self.assertEqual(len(bequests), 1)
        self.assertEqual(bequests[0]["asset_id"], bid)
        self.assertEqual(bequests[0]["heir_id"], child_id)

    def test_bequest_of_unowned_business_refused(self):
        child_id = self._add_child(self.env())
        e = self.cmd_error("write_will",
                           {"heir_id": child_id,
                            "bequests": [{"asset_id": "biz_999",
                                          "heir_id": child_id}]})
        self.assertEqual(e.code, "invalid_input")


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class BizAccountCostTests(unittest.TestCase):
    """Codex M10 #3: business repair/expense options spend from the
    BUSINESS account via A's debit_business (frozen ruling 10) —
    never the household. Both accounts' deltas are asserted."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-bizcost-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 30
        env["player"].money = 100000
        self.svc._save(env)
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_start_business(ctx, env["player"],
                              {"business_id": "corner_bakery"},
                              _ForcedRng())
        # pin the business cash at Codex's repro figure
        for b in ctx._env.get("businesses", {}).get("entries",
                                                    {}).values():
            b["cash"] = 8000
        self.svc._save(ctx._env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _biz(self, env):
        return next(b for b in
                    (env.get("businesses") or {})
                    .get("entries", {}).values()
                    if b.get("status") == "active")

    def _serve(self, event_id):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.svc._load(self.gid)
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))
        return pending

    def _option(self, pending, suffix):
        return next(o for o in pending["options"]
                    if o["id"].endswith("_%s" % suffix))

    def _resolve(self, pending, suffix):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        option = self._option(pending, suffix)
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   _ForcedRng(0.0))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_repair_debits_business_account_only(self):
        pending = self._serve("m10_biz_breakdown")
        env = self.svc._load(self.gid)
        money_before = env["player"].money
        biz = self._biz(env)
        option = self._option(pending, "repair")
        self.assertTrue(option["enabled"], option.get("reason"))
        self.assertTrue(option.get("_biz_cost"))
        result, env = self._resolve(pending, "repair")
        # business account paid; household untouched
        self.assertEqual(self._biz(env)["cash"], 8000 - 350)
        self.assertEqual(env["player"].money, money_before)
        # the leg is owned by the BUSINESS, expenses, exactly once
        legs = [r for r in env["ledger"]
                if "ev:bizcost:" in (r.get("source_key") or "")]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["person_id"], biz["business_id"])
        self.assertEqual(legs[0]["amount"], -350)
        household = [r for r in env["ledger"]
                     if r.get("person_id") == env["player"].person_id
                     and "ev:bizcost:" in (r.get("source_key") or "")]
        self.assertEqual(household, [])

    def test_free_option_untouched_and_both_options_listed(self):
        pending = self._serve("m10_biz_inspector")
        repair = self._option(pending, "fix")
        free = self._option(pending, "argue")
        self.assertTrue(repair["enabled"], repair.get("reason"))
        self.assertIsNone(free.get("_biz_cost"))
        self.assertTrue(free["enabled"])

    def test_insufficient_business_cash_disables_with_reason(self):
        env = self.svc._load(self.gid)
        self._biz(env)["cash"] = 100
        self.svc._save(env)
        pending = self._serve("m10_biz_breakdown")
        option = self._option(pending, "repair")
        self.assertFalse(option["enabled"])
        self.assertIn("business account", option["reason"])
        # free exit stays enabled (soft-lock rule)
        self.assertTrue(self._option(pending, "improvise")["enabled"])

    def test_resolve_time_shortfall_refuses_before_any_mutation(self):
        pending = self._serve("m10_biz_breakdown")
        env = self.svc._load(self.gid)
        money_before = env["player"].money
        self._biz(env)["cash"] = 100
        self.svc._save(env)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        option = self._option(pending, "repair")
        with self.assertRaises(ra.RuleError) as cm:
            ra.resolve_choice(ctx, pending, option["id"], {},
                              _ForcedRng(0.0))
        self.assertEqual(cm.exception.code, "not_allowed")
        env = self.svc._load(self.gid)
        self.assertEqual(self._biz(env)["cash"], 100)
        self.assertEqual(env["player"].money, money_before)


@unittest.skipUnless(_engine_available(),
                     "A's business engine (features/business) not landed")
class RentalTransitionTests(unittest.TestCase):
    """Codex M10 #9: vacancy events drive A's tenancy transitions —
    the record and the RENT follow real occupancy (vacate stops the
    rent leg; re-let resumes it)."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m10-vacancy-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 30
        env["player"].money = 200000
        env["player"].has_job = True
        env["player"].salary = 50000
        self.svc._save(env)
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "rt-buy",
                         "buy_home", {"home_id": "studio_flat"})
        env = self.svc._load(self.gid)
        asset_id = next(h for h, home in
                        (env.get("assets") or {})
                        .get("homes", {}).items()
                        if home.get("status") == "owned")
        self.asset_id = asset_id
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_rent_out_home(ctx, env["player"],
                             {"asset_id": asset_id}, _ForcedRng(0.0))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, None)
        self.svc._save(ctx._env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _rental(self):
        env = self.svc._load(self.gid)
        return env["assets"]["homes"][self.asset_id].get("rental") or {}

    def _rent_legs(self):
        import src.game.features.business as engine
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        out = engine.run_m10_pl_phase(env, ctx, self.svc,
                                      _ForcedRng(0.0))
        return [e for e in out.get("money_entries") or []
                if "m10:rent:" in (e.get("occurrence_id") or "")]

    def _serve(self, event_id):
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if e["id"] == event_id)
        env = self.svc._load(self.gid)
        return event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(1),
            event_mod.GameContext(env, self.svc))

    def _resolve(self, pending, suffix):
        from src.game import rule_adapter
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_%s" % suffix))
        result = ra.resolve_choice(ctx, pending, option["id"], {},
                                   _ForcedRng(0.0))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(env)
        return result, self.svc._load(self.gid)

    def test_vacancy_stops_rent_and_relet_resumes_it(self):
        rental = self._rental()
        self.assertEqual(rental.get("status"), "let")
        rent = rental["rent_per_year"]
        # BEFORE: the let tenancy pays its rent leg
        legs = self._rent_legs()
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], rent)
        # the tenant gives notice; accepting vacates the home
        pending = self._serve("m10_ten_vacancy")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_accept"))
        self.assertTrue(option["enabled"], option.get("reason"))
        self.assertEqual(option.get("_rental_transition"), "vacate")
        _, env = self._resolve(pending, "accept")
        rental = self._rental()
        self.assertEqual(rental.get("status"), "advertised")
        self.assertIsNone(rental.get("tenant_label"))
        # DURING vacancy: no rent leg at all
        self.assertEqual(self._rent_legs(), [])
        # a new tenant moves in; the rent resumes
        pending = self._serve("m10_ten_new_tenant")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_screen"))
        self.assertEqual(option.get("_rental_transition"), "let")
        _, env = self._resolve(pending, "screen")
        rental = self._rental()
        self.assertEqual(rental.get("status"), "let")
        self.assertTrue(rental.get("tenant_label"))
        legs = self._rent_legs()
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], rent)

    def test_discount_option_keeps_the_tenancy(self):
        pending = self._serve("m10_ten_vacancy")
        option = next(o for o in pending["options"]
                      if o["id"].endswith("_discount"))
        self.assertNotIn(option.get("_rental_transition"), ("vacate", "let"))
        money_before = self.svc._load(self.gid)["player"].money
        _, env = self._resolve(pending, "discount")
        # household paid the sweetener; tenancy untouched, rent continues
        self.assertEqual(env["player"].money, money_before - 200)
        self.assertEqual(self._rental().get("status"), "let")
        self.assertEqual(len(self._rent_legs()), 1)

    def test_vacated_home_keeps_a_free_path_codex_r4(self):
        # every pending has a free option (vacancy + new-tenant events)
        for event_id, free_suffix in (("m10_ten_vacancy", "accept"),
                                      ("m10_ten_new_tenant", "screen")):
            pending = self._serve(event_id)
            enabled = [o for o in pending["options"] if o["enabled"]]
            self.assertTrue(any(o["id"].endswith("_%s" % free_suffix)
                                for o in enabled), event_id)
            self.assertTrue(enabled, event_id)
        # vacate, then the home still offers a FREE action: re-let via
        # the event OR take it off the market via end_rental
        pending = self._serve("m10_ten_vacancy")
        self._resolve(pending, "accept")
        self.assertEqual(self._rental().get("status"), "advertised")
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        specs = ra.business_specs(ctx)
        ends = [s for s in specs if s["id"] == "end_rental"
                and s.get("asset_id") == self.asset_id]
        self.assertEqual(len(ends), 1)
        self.assertTrue(ends[0]["enabled"])
        self.assertIn("off the rental market", ends[0]["label"])
        # dispatch parity: the advertised vacancy ends for free
        from src.game import rule_adapter
        money_before = self.svc._load(self.gid)["player"].money
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.apply_action(ctx, "end_rental",
                                 {"asset_id": self.asset_id},
                                 _ForcedRng(0.0))
        rule_adapter.post_money_entries(
            ctx._env, self.svc, ctx._env["turn"]["turn_id"],
            env["player"].age, result.get("money_entries"))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        self.assertNotIn("rental", env["assets"]["homes"][self.asset_id])
        self.assertEqual(env["player"].money, money_before)
