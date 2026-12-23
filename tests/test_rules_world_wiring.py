"""M13 C-wiring tests (Kimi C) — against A's real engine in the scratch tree.

Pins, through the REAL command boundary (svc.command) and A's real
phases:
  * spec price == charged price for rent/buy in all four world states,
    with condition_note attached to specs and the legacy job_offer;
  * every M13 world event's free options resolve at exactly $0;
  * the layoff severance choice (end_job) really ends BOTH job types —
    the legacy job and a careers assignment — through the existing
    job-ending code;
  * an existing tenancy and an existing salary are billed identically
    across a downturn (new quotes move, existing terms do not);
  * the world_state / employed v3 leaves gate on the real env.

Run: python3 -m unittest tests.test_rules_world_wiring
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

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp/t15"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game import events as event_mod  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Alex", "last_name": "Rivers",
           "gender": "Male", "country": "Australia", "seed": 11}

STATES = ("steady", "boom", "downturn", "recovery")
M13_IDS = [
    "m13_world_layoff_notice", "m13_world_cut_hours",
    "m13_world_family_worries", "m13_world_cheap_listing",
    "m13_world_landlord_sympathy", "m13_world_recovery_hiring",
    "m13_world_first_raise", "m13_world_family_breathes",
    "m13_world_rival_offer", "m13_world_overpriced_home",
    "m13_world_boom_landlord", "m13_world_side_hustle",
    "m13_world_business_queue", "m13_world_teen_first_job",
    "m13_world_child_layoff_worry", "m13_world_child_moving_talk",
    "m13_world_child_boom_toys",
]
STATE_FOR = {
    "m13_world_layoff_notice": "downturn",
    "m13_world_cut_hours": "downturn",
    "m13_world_family_worries": "downturn",
    "m13_world_cheap_listing": "downturn",
    "m13_world_landlord_sympathy": "downturn",
    "m13_world_recovery_hiring": "recovery",
    "m13_world_first_raise": "recovery",
    "m13_world_family_breathes": "recovery",
    "m13_world_rival_offer": "boom",
    "m13_world_overpriced_home": "boom",
    "m13_world_boom_landlord": "boom",
    "m13_world_side_hustle": "boom",
    "m13_world_business_queue": "boom",
    "m13_world_teen_first_job": "boom",
    "m13_world_child_layoff_worry": "downturn",
    "m13_world_child_moving_talk": "downturn",
    "m13_world_child_boom_toys": "boom",
}
AGE_FOR = {
    "m13_world_teen_first_job": 15,
    "m13_world_child_layoff_worry": 8,
    "m13_world_child_moving_talk": 8,
    "m13_world_child_boom_toys": 8,
}
EMPLOYED_IDS = {
    "m13_world_layoff_notice", "m13_world_cut_hours",
    "m13_world_first_raise", "m13_world_rival_offer",
}
BUSINESS_IDS = {"m13_world_business_queue"}


def _force_state(env, state_name):
    """Pin the saved snapshot (the shape advance_year persists)."""
    from src.game.content.world import load_conditions
    from src.game.features.world import state as wstate
    row = load_conditions()["states"][state_name]
    w = env["world"]
    w["state"] = state_name
    w["state_since"] = w["year"]
    w["snapshot"] = wstate._row_snapshot(w["year"], state_name, row)
    return w



def _option_id(pending, choice_id):
    """instantiate3 namespaces option ids (d_<n>_<choice>)."""
    option = next((o for o in pending["options"]
                   if o["id"] == choice_id), None)
    if option is not None:
        return choice_id
    option = next(o for o in pending["options"]
                  if o["id"].endswith("_" + choice_id))
    return option["id"]

def _engine():
    return event_mod.EventEngine(event_mod.load_event_files())


class WiringCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m13-cwire-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 20
        env["player"].money = 5 * 10 ** 6
        env["balances"][env["player"].person_id] = 5 * 10 ** 6
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def save(self, env):
        self.svc._save(env)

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

    def set_state(self, state):
        env = self.env()
        _force_state(env, state)
        self.save(env)

    def specs(self):
        env = self.env()
        ctx = RuleContext(env, self.svc)
        return ra.asset_specs(ctx)

    @staticmethod
    def _costs(spec):
        return {c["label"]: c["amount"] for c in spec["known_costs"]}


class SpecDispatchParityTests(WiringCase):
    """Advertised numbers == charged numbers, in all four states."""

    def _rent_spec(self):
        specs = self.specs()
        spec = next(s for s in specs if s["id"] == "rent_home"
                    and s["enabled"])
        return spec

    def test_rent_parity_all_states(self):
        for state in STATES:
            with self.subTest(state=state):
                self.set_state(state)
                spec = self._rent_spec()
                costs = self._costs(spec)
                money_before = self.env()["player"].money
                self.cmd("rent_home", {"home_id": spec["home_id"]})
                env = self.env()
                money_after = env["player"].money
                # charged: deposit at sign-up
                self.assertEqual(money_before - money_after,
                                 costs["Deposit"])
                # stored terms == advertised terms
                home = next(h for h in env["assets"]["homes"].values()
                            if h.get("status") == "rented")
                rent = home["tenancy"]["rent_per_year"]
                if "Rent per year" in costs:
                    self.assertEqual(rent, costs["Rent per year"])
                else:  # deposit_months == 1: the deposit IS one year
                    self.assertEqual(rent, costs["Deposit"])
                # the snapshot scaling is applied exactly
                from src.game.content import world as wc
                from src.game.content import assets as ac
                cat = ac.home(spec["home_id"])
                base = ac.home_rent(cat, env.get("country") or "")
                pct = wc.condition(state)["rent_pct"]
                self.assertEqual(rent, round(base * pct / 100))
                # reason note: None in steady, verbatim text otherwise
                if state == "steady":
                    self.assertIsNone(spec["condition_note"])
                else:
                    self.assertTrue(spec["condition_note"])
                    self.assertNotIn("{pct}", spec["condition_note"])
                # clean the tenancy for the next state
                self.cmd("end_tenancy", {})

    def test_buy_parity_all_states(self):
        for state in STATES:
            with self.subTest(state=state):
                # a fresh game per state: one owned home at a time
                st = self.svc.new_game(dict(PROFILE),
                                       self.id() + "-b-" + state)
                gid = st["game_id"]
                env = self.svc._load(gid)
                env["player"].age = 20
                env["player"].money = 5 * 10 ** 6
                env["balances"][env["player"].person_id] = 5 * 10 ** 6
                _force_state(env, state)
                self.svc._save(env)
                ctx = RuleContext(self.svc._load(gid), self.svc)
                spec = next(s for s in ra.asset_specs(ctx)
                            if s["id"] == "buy_home" and s["enabled"])
                costs = self._costs(spec)
                self.assertEqual(list(costs), ["Price + fees"])
                money_before = self.svc._load(gid)["player"].money
                env = self.svc._load(gid)
                self.svc.command(gid, env["revision"], "req-buy",
                                 "buy_home", {"home_id": spec["home_id"]})
                env = self.svc._load(gid)
                money_after = env["player"].money
                # charged exactly what was advertised (cash buyer)
                self.assertEqual(money_before - money_after,
                                 costs["Price + fees"])
                home = next(h for h in env["assets"]["homes"].values()
                            if h.get("status") == "owned")
                from src.game.content import world as wc
                from src.game.content import assets as ac
                cat = ac.home(spec["home_id"])
                base = ac.home_price(cat, env.get("country") or "")
                pct = wc.condition(state)["home_price_pct"]
                self.assertEqual(home["current_value"],
                                 round(base * pct / 100))
                if state == "steady":
                    self.assertIsNone(spec["condition_note"])
                else:
                    self.assertTrue(spec["condition_note"])

    def test_steady_changes_nothing(self):
        self.set_state("steady")
        from src.game.content import assets as ac
        env = self.env()
        country = env.get("country") or ""
        spec = self._rent_spec()
        costs = self._costs(spec)
        cat = ac.home(spec["home_id"])
        self.assertEqual(costs["Deposit"],
                         ac.home_deposit(cat, country))


class BuyCashThresholdTests(WiringCase):
    """The cash/mortgage switch is price + purchase fees, tested exactly
    at the boundary: price, price + fee - 1 (mortgage) and price + fee
    (cash)."""

    HOME = "studio_flat"

    def _game(self, money):
        st = self.svc.new_game(dict(PROFILE),
                               self.id() + "-m%d" % money)
        gid = st["game_id"]
        env = self.svc._load(gid)
        env["player"].age = 20
        env["player"].money = money
        env["balances"][env["player"].person_id] = money
        # steady income for the mortgage affordability rule
        env["player"].has_job = True
        env["player"].salary = 50000
        self.svc._save(env)
        return gid

    def _figures(self, gid):
        from src.game.content import assets as ac
        env = self.svc._load(gid)
        home = ac.home(self.HOME)
        price = ra._offer_price(env, ac.home_price(
            home, env.get("country") or ""), "home")
        return price, ra._purchase_fees(price)

    def test_at_price_mortgage(self):
        gid = self._game(0)
        price, fee = self._figures(gid)
        gid = self._game(price)
        price, fee = self._figures(gid)
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "buy_home"
                    and s["home_id"] == self.HOME)
        self.assertEqual(spec["known_costs"][0]["label"],
                         "Deposit + fees")
        self.svc.command(gid, env["revision"], "req-b",
                         "buy_home", {"home_id": self.HOME})
        env = self.svc._load(gid)
        self.assertTrue(env["assets"]["loans"],
                        "at price: expected a mortgage")
        self.assertEqual(env["player"].money,
                         price - spec["known_costs"][0]["amount"])

    def test_at_price_plus_fee_minus_one_mortgage(self):
        gid = self._game(0)
        price, fee = self._figures(gid)
        gid = self._game(price + fee - 1)
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "buy_home"
                    and s["home_id"] == self.HOME)
        self.assertEqual(spec["known_costs"][0]["label"],
                         "Deposit + fees")
        self.svc.command(gid, env["revision"], "req-b",
                         "buy_home", {"home_id": self.HOME})
        env = self.svc._load(gid)
        self.assertTrue(env["assets"]["loans"],
                        "at price + fee - 1: expected a mortgage")
        self.assertEqual(env["player"].money,
                         (price + fee - 1)
                         - spec["known_costs"][0]["amount"])

    def test_at_price_plus_fee_cash(self):
        gid = self._game(0)
        price, fee = self._figures(gid)
        gid = self._game(price + fee)
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "buy_home"
                    and s["home_id"] == self.HOME)
        self.assertEqual(spec["known_costs"][0]["label"],
                         "Price + fees")
        self.svc.command(gid, env["revision"], "req-b",
                         "buy_home", {"home_id": self.HOME})
        env = self.svc._load(gid)
        self.assertFalse(env["assets"]["loans"],
                         "at price + fee: expected cash purchase")
        self.assertEqual(env["player"].money, 0)


class JobOfferNoteTests(WiringCase):
    def test_offer_salary_scaled_and_noted(self):
        from src.game.content import world as wc
        base_seen = {}
        for state in ("steady", "downturn"):
            self.set_state(state)
            env = self.env()
            result = ra.apply_action(RuleContext(env, self.svc),
                                     "find_job", {}, random.Random(99))
            pending = result.get("pending_decision") or {}
            self.assertEqual(pending.get("kind"), "job_offer")
            salary = (pending.get("sampled") or {})["salary"]
            note = pending.get("condition_note")
            if state == "steady":
                self.assertIsNone(note)
            else:
                self.assertTrue(note)
                self.assertNotIn("{pct}", note)
                self.assertIn(str(wc.condition(state)["salary_pct"]),
                              note)
            base_seen[state] = salary
        self.assertEqual(
            base_seen["downturn"],
            round(base_seen["steady"]
                  * wc.condition("downturn")["salary_pct"] / 100))


class LeafGateTests(WiringCase):
    def _gate(self, ev_id, employed=False):
        from src.game.features.careers import core as careers_core
        env = self.env()
        env["player"].age = 30
        env["player"].has_job = employed
        env["player"].salary = 40000 if employed else 0
        self.save(env)
        ctx = event_mod.GameContext(env, self.svc)
        ev = next(e for e in _engine().events if e["id"] == ev_id)
        bindings = event_mod.v3_bindable(
            ev, env["player"].person_id, ctx)
        return event_mod.evaluate_v3_conditions(
            ev["conditions"], ctx, bindings, env["player"].person_id)

    def test_world_state_leaf(self):
        self.set_state("downturn")
        self.assertTrue(self._gate("m13_world_layoff_notice",
                                   employed=True))
        self.set_state("boom")
        self.assertFalse(self._gate("m13_world_layoff_notice",
                                    employed=True))
        self.set_state("steady")
        self.assertFalse(self._gate("m13_world_family_worries"))

    def test_world_state_leaf_absent_world_is_false(self):
        env = self.env()
        env.pop("world", None)
        self.save(env)
        self.assertFalse(self._gate("m13_world_family_worries"))

    def test_employed_leaf_covers_both_job_types(self):
        self.set_state("downturn")
        # legacy job
        self.assertTrue(self._gate("m13_world_layoff_notice",
                                   employed=True))
        # careers assignment only (no legacy has_job)
        from src.game.features.careers import core as careers_core
        env = self.env()
        env["player"].has_job = False
        env["player"].salary = 0
        roles, employers = careers_core.data()
        role_id = sorted(roles)[0]
        employer_id = next(eid for eid, e in employers.items()
                           if role_id in e["role_ids"])
        careers_core.create_apprenticeship_assignment(
            env, env["player"], role_id, employer_id)
        self.save(env)
        self.assertTrue(self._gate("m13_world_layoff_notice"))
        # unemployed: no layoff offer
        env = self.env()
        from src.game.features.careers import core as cc
        cc.dismiss(env, env["player"], reason="test_cleanup")
        env["player"].has_job = False
        env["player"].salary = 0
        self.save(env)
        self.assertFalse(self._gate("m13_world_layoff_notice"))

    def test_tenancy_leaf_gates_landlord_events(self):
        # Codex M13 review finding 2: both landlord events need a real
        # tenancy — refused without one, offered with one
        self.set_state("downturn")
        self.assertFalse(self._gate("m13_world_landlord_sympathy"))
        self.set_state("boom")
        self.assertFalse(self._gate("m13_world_boom_landlord"))
        # rent a home through the real command boundary
        env = self.env()
        env["player"].money = 5 * 10 ** 6
        env["balances"][env["player"].person_id] = 5 * 10 ** 6
        self.save(env)
        spec = next(s for s in self.specs()
                    if s["id"] == "rent_home" and s["enabled"])
        self.cmd("rent_home", {"home_id": spec["home_id"]})
        self.set_state("downturn")
        self.assertTrue(self._gate("m13_world_landlord_sympathy"))
        self.set_state("boom")
        self.assertTrue(self._gate("m13_world_boom_landlord"))


class FreeResolveTests(WiringCase):
    """Every free option of every m13 event resolves at exactly $0."""

    def _serve(self, env, ev_id, rng):
        engine = _engine()
        ev = next(e for e in engine.events if e["id"] == ev_id)
        ctx = event_mod.GameContext(env, self.svc)
        bindings = event_mod.v3_bindable(
            ev, env["player"].person_id, ctx)
        self.assertIsNotNone(bindings, ev_id)
        seq = env["next_decision_num"]
        env["next_decision_num"] += 1
        return event_mod.EventEngine.instantiate3(
            ev, seq, rng, ctx, prebound=bindings)

    def _setup_for(self, env, ev_id):
        pid = env["player"].person_id
        env["player"].age = AGE_FOR.get(ev_id, 30)
        env["player"].money = 5 * 10 ** 6
        env["balances"][pid] = 5 * 10 ** 6
        if ev_id in EMPLOYED_IDS:
            env["player"].has_job = True
            env["player"].salary = 30000
        if ev_id in BUSINESS_IDS:
            import src.game.features.business as biz
            active = biz.active_business(env, env["player"])
            if active is not None:
                biz.close_business(env, env["player"],
                                   active["business_id"])
            biz.found_business(env, env["player"],
                               catalogue_id="cafe", label="Cafe",
                               capital=1000)
        env["player"].money = 0
        env["balances"][pid] = 0
        _force_state(env, STATE_FOR[ev_id])
        return env

    def test_every_free_option_resolves_at_zero(self):
        self.assertEqual(set(STATE_FOR), set(M13_IDS))
        for ev_id in M13_IDS:
            with self.subTest(event=ev_id):
                env = self.env()
                self._setup_for(env, ev_id)
                ev = next(e for e in _engine().events if e["id"] == ev_id)
                free = [c for c in ev["choices"]
                        if (c.get("cost") or {}).get("money", 0) == 0]
                self.assertTrue(free, "%s: no free choice" % ev_id)
                for choice in free:
                    env = self.env()
                    self._setup_for(env, ev_id)
                    pending = self._serve(env, ev_id,
                                          random.Random(1))
                    env["pending"] = pending
                    self.save(env)
                    self.assertTrue(
                        all(o.get("enabled", True)
                            for o in pending["options"]
                            if (o.get("_cost") or 0) == 0),
                        "%s:%s free option disabled at $0"
                        % (ev_id, choice["id"]))
                    result = self.cmd(
                        "resolve_decision",
                        {"option_id": _option_id(pending, choice["id"]),
                         "decision_id": pending["id"]})
                    self.assertIsNotNone(result)
                    env = self.env()
                    self.assertGreaterEqual(env["player"].money, 0)


class LayoffEndJobTests(WiringCase):
    def _serve_layoff(self, env, rng):
        engine = _engine()
        ev = next(e for e in engine.events
                  if e["id"] == "m13_world_layoff_notice")
        ctx = event_mod.GameContext(env, self.svc)
        bindings = event_mod.v3_bindable(
            ev, env["player"].person_id, ctx)
        seq = env["next_decision_num"]
        env["next_decision_num"] += 1
        return event_mod.EventEngine.instantiate3(
            ev, seq, rng, ctx, prebound=bindings)

    def test_severance_ends_legacy_job(self):
        from src.game.features.careers import core as careers_core
        self.set_state("downturn")
        env = self.env()
        env["player"].has_job = True
        env["player"].salary = 30000
        money_before = env["player"].money
        pending = self._serve_layoff(env, random.Random(3))
        env["pending"] = pending
        self.save(env)
        result = self.cmd("resolve_decision",
                          {"option_id": _option_id(pending, "take_package"),
                           "decision_id": pending["id"]})
        self.assertIsNotNone(result)
        env = self.env()
        self.assertFalse(env["player"].has_job)
        self.assertEqual(env["player"].salary, 0)
        self.assertIsNone(careers_core.active_assignment(
            env, env["player"].person_id))
        self.assertEqual(env["player"].money, money_before + 1200)
        self.assertIsNone(env.get("pending"))
        # the pop-up tells the chosen option's story, not a bare notice
        self.assertIn("signed the papers",
                      env["last_decision_outcome"]["text"])

    def test_severance_ends_careers_assignment(self):
        from src.game.features.careers import core as careers_core
        self.set_state("downturn")
        env = self.env()
        env["player"].has_job = False
        roles, employers = careers_core.data()
        role_id = sorted(roles)[0]
        employer_id = next(eid for eid, e in employers.items()
                           if role_id in e["role_ids"])
        careers_core.create_apprenticeship_assignment(
            env, env["player"], role_id, employer_id)
        self.assertIsNotNone(careers_core.active_assignment(
            env, env["player"].person_id))
        pending = self._serve_layoff(env, random.Random(3))
        env["pending"] = pending
        self.save(env)
        self.cmd("resolve_decision",
                 {"option_id": _option_id(pending, "take_package"),
                  "decision_id": pending["id"]})
        env = self.env()
        self.assertIsNone(careers_core.active_assignment(
            env, env["player"].person_id))
        self.assertFalse(env["player"].has_job)

    def test_other_options_keep_the_job(self):
        from src.game.features.careers import core as careers_core
        self.set_state("downturn")
        env = self.env()
        env["player"].has_job = True
        env["player"].salary = 30000
        careers_core.apply_adapter(env, env["player"])
        for option_id in ("negotiate", "ride_it_out"):
            env = self.env()
            env["player"].has_job = True
            env["player"].salary = 30000
            pending = self._serve_layoff(env, random.Random(3))
            env["pending"] = pending
            self.save(env)
            self.cmd("resolve_decision",
                     {"option_id": _option_id(pending, option_id),
                      "decision_id": pending["id"]})
            env = self.env()
            self.assertTrue(env["player"].has_job,
                            "%s must not end the job" % option_id)


class ExistingTermsTests(WiringCase):
    """Existing rent and salary are untouched by a downturn."""

    def _game_with_tenancy_and_job(self, state):
        st = self.svc.new_game(dict(PROFILE), self.id() + state)
        gid = st["game_id"]
        env = self.svc._load(gid)
        env["player"].age = 30
        env["player"].money = 5 * 10 ** 6
        env["balances"][env["player"].person_id] = 5 * 10 ** 6
        env["player"].has_job = True
        env["player"].salary = 42000
        self.svc._save(env)
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.asset_specs(ctx)
                    if s["id"] == "rent_home" and s["enabled"])
        self.svc.command(gid, env["revision"], "req-rent", "rent_home",
                         {"home_id": spec["home_id"]})
        env = self.svc._load(gid)
        _force_state(env, state)
        self.svc._save(env)
        return gid

    def _run_phases(self, gid):
        from src.game.features.assets.phase import run_finance_phase
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        rng = random.Random(5)
        env["turn"].setdefault("turn_id", "t_%06d" % env["revision"])
        ra.yearly_work_phase(env["player"], env["turn"]["turn_id"], rng)
        run_finance_phase(env, ctx, self.svc, rng)
        self.svc._save(env)
        env = self.svc._load(gid)
        return env

    def test_existing_rent_and_salary_unchanged_in_downturn(self):
        gid_s = self._game_with_tenancy_and_job("steady")
        gid_d = self._game_with_tenancy_and_job("downturn")
        env_s = self._run_phases(gid_s)
        env_d = self._run_phases(gid_d)
        rent_s = next(h for h in env_s["assets"]["homes"].values()
                      if h.get("status") == "rented")
        rent_d = next(h for h in env_d["assets"]["homes"].values()
                      if h.get("status") == "rented")
        self.assertEqual(rent_s["tenancy"]["rent_per_year"],
                         rent_d["tenancy"]["rent_per_year"])
        # the money moved by the two phases is IDENTICAL
        delta_s = env_s["player"].money
        delta_d = env_d["player"].money
        self.assertEqual(delta_s, delta_d)
        # salary unchanged
        self.assertEqual(env_d["player"].salary, 42000)
        self.assertTrue(env_d["player"].has_job)


class PhaseServingTests(WiringCase):
    """The yearly general pool actually serves m13 world events."""

    def test_layoff_serves_in_downturn_via_real_phase(self):
        from src.game.features.careers import core as careers_core
        self.set_state("downturn")
        env = self.env()
        env["player"].has_job = True
        env["player"].salary = 30000
        self.save(env)
        served = set()
        for seed in range(60):
            env = self.env()
            env["pending"] = None
            self.save(env)
            ctx = RuleContext(env, self.svc)
            result = ra.m7_events_phase(ctx, random.Random(seed))
            self.svc._save(env)
            pending = result.get("pending_decision")
            if pending is not None:
                served.add(pending["event_id"])
        self.assertIn("m13_world_layoff_notice", served)

    def test_no_world_events_without_world_gates(self):
        self.set_state("steady")
        served = set()
        for seed in range(30):
            env = self.env()
            env["pending"] = None
            self.save(env)
            ctx = RuleContext(env, self.svc)
            result = ra.m7_events_phase(ctx, random.Random(seed))
            self.svc._save(env)
            pending = result.get("pending_decision")
            if pending is not None:
                served.add(pending["event_id"])
        self.assertFalse([i for i in served
                          if i.startswith("m13_world_")],
                         "steady state must not serve downturn/boom "
                         "events: %s" % served)


if __name__ == "__main__":
    unittest.main()
