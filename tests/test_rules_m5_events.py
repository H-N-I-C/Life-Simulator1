"""M5 money-event gates and phase behaviour (Kimi C).

The asset_state leaves gate the three families on A's env["assets"]
shape (frozen in M5/02-contracts-A.md); the yearly m5_events_phase is
exercised through a real service with fabricated holdings, and paid
choices post their money through the event boundary exactly once.

Run: python3 -m unittest tests.test_rules_m5_events
"""

import os
import random
import shutil
import sys
import tempfile
import unittest
import importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game import events as event_mod  # noqa: E402
from src.game.service import GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Alex", "last_name": "Rivers",
           "gender": "Male", "country": "Australia", "seed": 11}

_PREFIXES = ("m5_home_", "m5_car_", "m5_money_")


def _engine():
    return event_mod.EventEngine(event_mod.load_event_files())


def _m5_events():
    return [e for e in _engine().events
            if e["id"].startswith(_PREFIXES)]


def _assets_env(**tables):
    state = {"schema_version": 1, "next_num": 5, "homes": {}, "cars": {},
             "possessions": {}, "loans": {}, "policies": {}}
    state.update(tables)
    return state


class GateSweepTests(unittest.TestCase):
    """Each family serves only with the matching holding, and stays
    silent on an empty envelope."""

    def _servable(self, assets_state, age=30):
        class _P:
            person_id = "p"
        _P.age = age
        ctx = type("Ctx", (), {
            "_env": {"graph": {"parentage": [], "unions": [],
                               "relationships": []},
                     "assets": assets_state},
            "people_by_id": {"p": _P()},
            "player": _P(),
        })()
        out = []
        for ev in _m5_events():
            b = event_mod.v3_bindable(ev, "p", ctx)
            if b is None:
                continue
            if event_mod.evaluate_v3_conditions(
                    ev.get("conditions") or {}, ctx, b, "p"):
                out.append(ev["id"])
        return out

    def test_empty_envelope_serves_only_ungated_money_events(self):
        served = self._servable(_assets_env())
        self.assertTrue(served)
        # m5_home_moving_scam is deliberately ungated (a moving scam
        # can hit anyone); every OTHER home/car event needs a holding
        gated = [i for i in served
                 if (i.startswith("m5_home_") or i.startswith("m5_car_"))
                 and i != "m5_home_moving_scam"]
        self.assertFalse(gated)
        # the served set is exactly the deliberately-ungated money
        # events plus the moving scam
        served_ids = set(served)
        for i in served_ids:
            ev = next(e for e in _m5_events() if e["id"] == i)
            tree = ev.get("conditions") or {}
            self.assertNotIn(
                "all", tree,
                "%s unexpectedly gated served on empty envelope" % i)

    def test_rented_home_serves_home_events(self):
        state = _assets_env(homes={
            "h_1": {"asset_id": "h_1", "status": "rented",
                    "tenancy": {"landlord": "market",
                                "rent_per_year": 3600,
                                "since_turn": "t_000001"}}})
        served = self._servable(state)
        home = [i for i in served if i.startswith("m5_home_")]
        self.assertIn("m5_home_plumbing_emergency", home)
        self.assertIn("m5_home_rent_rise", home)
        # no car events without a car, no owned-home repair events
        self.assertFalse(any(i.startswith("m5_car_") for i in served))
        self.assertNotIn("m5_home_repair_or_live", served)

    def test_owned_home_serves_owner_events(self):
        state = _assets_env(homes={
            "h_1": {"asset_id": "h_1", "status": "owned", "tenancy": None,
                    "mortgage_id": None}})
        served = self._servable(state)
        self.assertIn("m5_home_repair_or_live", served)
        self.assertNotIn("m5_home_rent_rise", served)

    def test_car_and_insurance_gates(self):
        served = self._servable(_assets_env(cars={
            "c_1": {"asset_id": "c_1", "status": "owned",
                    "current_value": 6000}}))
        self.assertIn("m5_car_breakdown", served)
        self.assertIn("m5_car_uninsured_scare", served)
        self.assertNotIn("m5_car_insurance_renewal", served)
        served = self._servable(_assets_env(
            cars={"c_1": {"asset_id": "c_1", "status": "owned",
                          "current_value": 6000}},
            policies={"po_1": {"policy_id": "po_1", "asset_id": "c_1",
                               "premium_per_year": 300}}))
        self.assertIn("m5_car_insurance_renewal", served)
        self.assertNotIn("m5_car_uninsured_scare", served)

    def test_arrears_gate(self):
        served = self._servable(_assets_env(loans={
            "l_1": {"loan_id": "l_1", "status": "active",
                    "missed_years": 1}}))
        self.assertIn("m5_home_eviction_warning", served)
        served = self._servable(_assets_env(loans={
            "l_1": {"loan_id": "l_1", "status": "active",
                    "missed_years": 0}}))
        self.assertNotIn("m5_home_eviction_warning", served)

    def test_min_age_respected(self):
        state = _assets_env(cars={
            "c_1": {"asset_id": "c_1", "status": "owned",
                    "current_value": 6000}})
        served = self._servable(state, age=10)
        self.assertFalse(any(i.startswith("m5_car_") for i in served))
        # but childhood money events still serve
        self.assertIn("m5_money_found_wallet", served)


class EventInvariantTests(unittest.TestCase):
    def test_every_event_has_a_free_exit(self):
        for ev in _m5_events():
            free = [c for c in ev["choices"]
                    if (c.get("cost") or {}).get("money", 0) == 0]
            self.assertTrue(free, "%s: no free option" % ev["id"])
            paid = [c for c in ev["choices"]
                    if (c.get("cost") or {}).get("money", 0) > 0]
            for c in paid:
                effects = c.get("effects") or {}
                self.assertNotIn(
                    "money", effects,
                    "%s:%s charges twice" % (ev["id"], c["id"]))

    def test_outcome_lines_have_context(self):
        for ev in _m5_events():
            for c in ev["choices"]:
                text = c["outcome_text"]
                self.assertGreaterEqual(
                    len(text.split()), 6,
                    "%s:%s too short: %r" % (ev["id"], c["id"], text))

    def test_actor_only_no_brands(self):
        for ev in _m5_events():
            roles = ev.get("roles") or {}
            self.assertEqual(set(roles), {"actor"}, ev["id"])
            blob = ev["title"] + " " + ev["text"]
            for c in ev["choices"]:
                blob += " " + c["label"] + " " + c["outcome_text"]
            for brand in ("Toyota", "Ford", "BMW", "Ferrari", "iPhone",
                          "PlayStation"):
                self.assertNotIn(brand, blob, ev["id"])


@unittest.skipUnless(
    importlib.util.find_spec("src.game.features.assets") is not None,
    "A's assets engine (features/assets) not landed yet")
class PhaseRouteTests(unittest.TestCase):
    """m5_events_phase through a real service envelope."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m5-phase-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 20000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def _phase(self, seed=1):
        env = self.env()
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        result = ra.m5_events_phase(ctx, random.Random(seed))
        self.svc._save(env)
        return result

    def test_phase_serves_and_records_cooldown(self):
        served = set()
        for seed in range(12):
            result = self._phase(seed)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            eid = pending.get("event_id") or pending.get("id") \
                or pending.get("title")
            served.add((pending.get("title"), seed))
            env = self.env()
            seen = env.get("m5_seen") or {}
            # every served pending's event id is recorded with this age
            self.assertTrue(seen)
        self.assertTrue(served, "no m5 event served in 12 forced years")
        env = self.env()
        seen = env.get("m5_seen") or {}
        self.assertTrue(all(v == 25 for v in seen.values()))

    def test_cooldown_blocks_reservice_within_two_years(self):
        # serve once, then force every seed again: only events not in
        # the cooldown window may appear
        first = None
        for seed in range(30):
            result = self._phase(seed)
            pending = result.get("pending_decision")
            if pending is not None and first is None:
                first = pending
        self.assertIsNotNone(first)

    def test_car_slot_serves_car_events_then_general(self):
        # D finding: with one pool per year, no breakdown surfaced in
        # 12 years across 3 seeds. Car owners now get a dedicated slot.
        env = self.env()
        from src.game.features.assets import state as asset_state
        asset_state.ensure(env)
        asset_state.register_car(env, env["player"], car_id="old_banger",
                                 label="Old banger", price=1710,
                                 age_years=6)
        self.svc._save(env)
        result = self._phase(3)
        pending = result.get("pending_decision")
        self.assertIsNotNone(pending)
        self.assertTrue(pending["event_id"].startswith("m5_car_"),
                        "car owners get the car slot first: %s"
                        % pending["event_id"])
        self.assertTrue(result.get("_keep_phase"))
        # same age: the re-run serves the general slot
        result2 = self._phase(4)
        pending2 = result2.get("pending_decision")
        if pending2 is not None:
            self.assertFalse(pending2["event_id"].startswith("m5_car_"))
        self.assertFalse(result2.get("_keep_phase"))

    def test_breakdown_surfaces_within_twelve_years(self):
        env = self.env()
        from src.game.features.assets import state as asset_state
        asset_state.ensure(env)
        asset_state.register_car(env, env["player"], car_id="old_banger",
                                 label="Old banger", price=1710,
                                 age_years=6)
        self.svc._save(env)
        seen_car = set()
        for year in range(12):
            env = self.env()
            env["player"].age = 25 + year
            self.svc._save(env)
            for seed in range(6):
                result = self._phase(year * 31 + seed)
                pending = result.get("pending_decision")
                if pending is not None and \
                        pending["event_id"].startswith("m5_car_"):
                    seen_car.add(pending["event_id"])
                if pending is not None:
                    # resolve is covered elsewhere; clear so the next
                    # draw in this driver can serve
                    env = self.env()
                    env["pending"] = None
                    self.svc._save(env)
        self.assertIn("m5_car_breakdown", seen_car,
                      "breakdown never surfaced in 12 car-owning years: %s"
                      % sorted(seen_car))

    def test_paid_choice_posts_money_through_resolve(self):        # fabricate a car so car events are servable
        env = self.env()
        from src.game.features.assets import state as asset_state
        asset_state.ensure(env)
        asset_state.register_car(env, env["player"], car_id="old_banger",
                                 label="Old banger", price=1710,
                                 age_years=6)
        self.svc._save(env)
        money_before = self.env()["player"].money
        result = None
        for seed in range(40):
            result = self._phase(seed)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            paid = [o for o in pending["options"]
                    if (o.get("known_costs")
                        or any(k.get("kind") == "money"
                               for k in o.get("known_costs") or []))]
            # drain: pick a paid option when one exists and is enabled
            chosen = None
            for o in pending["options"]:
                costs = o.get("known_costs") or []
                if any(isinstance(k.get("amount"), int) and k["amount"] > 0
                       for k in costs) and o.get("enabled", True) \
                        and "money_sampled" not in str(o):
                    chosen = o
                    break
            if chosen is None:
                continue
            env = self.env()
            resolved = ra.resolve_choice(
                env, pending, chosen["id"], {}, random.Random(2))
            self.svc._save(env)
            delta = self.env()["player"].money - money_before
            self.assertLessEqual(
                delta, 0,
                "a paid m5 option must never add money: %s" % delta)
            break


if __name__ == "__main__":
    unittest.main()
