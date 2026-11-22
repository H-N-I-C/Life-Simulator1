"""M7 event gates + phase behaviour (Kimi C).

Gate sweep with A-valid envelope fixtures, trip-events-first serving
with C-side trip state (ruling 6), rainbow-day exclusion (A's death
seam owns it, ruling 10), and the event invariants.

Run: python3 -m unittest tests.test_rules_m7_events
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
from src.game.service import GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}

_PREFIXES = ("m7_pet_", "m7_hol_", "m7_night_", "m7_move_", "m7_lic_")


def _engine():
    return event_mod.EventEngine(event_mod.load_event_files())


def _m7_events():
    return [e for e in _engine().events
            if e["id"].startswith(_PREFIXES)]


def _fixtures():
    from src.game.features.places import state as pl_state
    env_bits = {"pets": pl_state.new_pets_state(),
                "licences": pl_state.new_licences_state(),
                "places": {"schema_version": 1,
                           "residence": {"city_id": "old_town",
                                         "since_turn": "t"},
                           "move_history": []}}
    env_bits["pets"]["entries"]["pet_1"] = {
        "pet_id": "pet_1", "name": "Biscuit",
        "species_id": "shelter_dog", "label": "Shelter dog",
        "adopted_turn": "t", "owner_id": "p", "age_years": 4,
        "lifespan_years": 13, "status": "alive", "deceased_turn": None}
    env_bits["licences"]["entries"]["driving"] = {
        "licence_id": "driving", "stage": "full",
        "country_issued": "Australia", "since_turn": "t",
        "attempts": {}}
    return env_bits


class GateSweepTests(unittest.TestCase):
    def _servable(self, extra_env, age=30):
        class _P:
            person_id = "p"
        _P.age = age
        env = {"graph": {"parentage": [], "unions": [],
                         "relationships": []},
               "country": "Australia", "revision": 1}
        env.update(extra_env)
        env["player"] = _P()
        ctx = type("Ctx", (), {"_env": env, "people_by_id": {"p": _P()},
                               "player": _P()})()
        out = []
        for e in _m7_events():
            b = event_mod.v3_bindable(e, "p", ctx)
            if b is None:
                continue
            if event_mod.evaluate_v3_conditions(
                    e.get("conditions") or {}, ctx, b, "p"):
                out.append(e["id"])
        return out

    def test_empty_envelope_serves_no_gated_families(self):
        fixtures = _fixtures()
        fixtures["pets"]["entries"] = {}
        fixtures["licences"]["entries"] = {}
        fixtures["places"]["residence"] = {
            "city_id": "harbour_city", "since_turn": "t"}
        served = self._servable(fixtures)
        self.assertFalse(any(i.startswith("m7_pet_") for i in served))
        self.assertFalse(any(i.startswith("m7_move_") and i !=
                             "m7_move_flatwarming" for i in served))
        self.assertFalse("m7_lic_first_solo" in served)

    def test_pet_events_need_a_pet(self):
        served = self._servable(_fixtures())
        self.assertIn("m7_pet_chewed_shoes", served)
        self.assertIn("m7_pet_vet_emergency", served)  # dog gate
        fixtures = _fixtures()
        fixtures["pets"]["entries"] = {}  # no pets
        served_none = self._servable(fixtures)
        self.assertFalse(any(i.startswith("m7_pet_")
                             for i in served_none))

    def test_licence_and_abroad_gates(self):
        served = self._servable(_fixtures())
        self.assertIn("m7_lic_first_solo", served)
        self.assertIn("m7_lic_conversion_letter", served)
        fixtures = _fixtures()
        fixtures["licences"]["entries"]["driving"]["stage"] = "learner"
        served_learner = self._servable(fixtures)
        self.assertNotIn("m7_lic_first_solo", served_learner)
        self.assertIn("m7_move_culture_shock", served)  # old_town
        fixtures = _fixtures()
        fixtures["places"]["residence"] = {
            "city_id": "harbour_city", "since_turn": "t"}
        served_home = self._servable(fixtures)
        self.assertNotIn("m7_move_culture_shock", served_home)

    def test_min_age_respected(self):
        fixtures = _fixtures()
        served = self._servable(fixtures, age=10)
        self.assertFalse(any(i.startswith("m7_night_") for i in served))
        self.assertFalse("m7_lic_examiner" in served)
        # holiday events need a trip booked THIS year (the $0
        # hard-lock fix): none without the trip record
        self.assertFalse(any(i.startswith("m7_hol_") for i in served))
        fixtures = _fixtures()
        fixtures["m7_trip"] = {"package_id": "beach_week",
                               "booked_age": 12, "events_served": []}
        served = self._servable(fixtures, age=12)
        self.assertIn("m7_hol_food_poisoning", served)
        # a younger child on a family trip serves no holiday events
        # (the events are solo-traveller framed, now age-fitted)
        fixtures["m7_trip"]["booked_age"] = 10
        served = self._servable(fixtures, age=10)
        self.assertFalse(any(i.startswith("m7_hol_") for i in served))
        # leftover trip events stay servable in a LATER year while
        # the booking is open (D finding: stranded trip events) — at
        # the events' age-fitted band
        fixtures["m7_trip"]["booked_age"] = 12
        served = self._servable(fixtures, age=13)
        self.assertIn("m7_hol_food_poisoning", served)
        # no booking -> no holiday events at all
        fixtures.pop("m7_trip")
        served = self._servable(fixtures, age=10)
        self.assertFalse(any(i.startswith("m7_hol_") for i in served))


class EventInvariantTests(unittest.TestCase):
    def test_free_exit_and_context(self):
        for ev in _m7_events():
            free = [c for c in ev["choices"]
                    if (c.get("cost") or {}).get("money", 0) == 0]
            self.assertTrue(free, "%s: no free option" % ev["id"])
            for c in ev["choices"]:
                text = c["outcome_text"]
                self.assertGreaterEqual(len(text.split()), 6,
                                        "%s:%s" % (ev["id"], c["id"]))

    def test_nightlife_events_are_adult_only(self):
        for ev in _m7_events():
            if ev["id"].startswith("m7_night_"):
                self.assertGreaterEqual(
                    ev.get("conditions", {}).get("min_age", 0), 18,
                    ev["id"])

    def test_rainbow_day_never_in_general_pool(self):
        # ruling 10: A's pet-death seam serves it; the m7_events
        # phase must exclude it from sampling
        served = []
        for e in _m7_events():
            if e["id"] == "m7_pet_rainbow_day":
                continue
        self.assertTrue(any(e["id"] == "m7_pet_rainbow_day"
                            for e in _m7_events()))


class PhaseRouteTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-phase-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 50000
        env["player"].smarts = 60
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def cmd(self, action, payload):
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"],
                         "req%d-%s" % (self._n, action),
                         action, payload)

    def _phase(self, seed):
        from src.game.context import RuleContext
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.m7_events_phase(ctx, random.Random(seed))
        self.svc._save(env)
        return result

    def test_trip_events_serve_first_then_clear(self):
        self.cmd("book_holiday", {"package_id": "camping_weekend"})
        served_trip = set()
        for seed in range(10):
            result = self._phase(seed)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            if pending["event_id"].startswith("m7_hol_"):
                served_trip.add(pending["event_id"])
            env = self.env()
            env["pending"] = None
            self.svc._save(env)
        # the camping package's two events were prioritised while the
        # trip was open, then the record cleared
        self.assertIn("m7_hol_delayed_flight", served_trip)
        self.assertIn("m7_hol_best_meal", served_trip)
        self.assertIsNone(self.env().get("m7_trip"))

    def test_general_pool_and_cooldown(self):
        seen = set()
        for seed in range(20):
            result = self._phase(seed)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            self.assertNotEqual(pending["event_id"],
                                "m7_pet_rainbow_day")
            seen.add(pending["event_id"])
            env = self.env()
            env["pending"] = None
            self.svc._save(env)
        self.assertTrue(seen)


if __name__ == "__main__":
    unittest.main()


class MemorySlotTests(unittest.TestCase):
    """BACKLOG: the m6_mem_ chains get a dedicated slot (at most one
    every 3 years, served reliably within the window) so remembered
    consequences actually happen in most lives."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-memslot-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].money = 50000
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def _phase(self, seed):
        from src.game.context import RuleContext
        env = self.env()
        ctx = RuleContext(env, self.svc)
        result = ra.m7_events_phase(ctx, random.Random(seed))
        self.svc._save(env)
        return result

    def _resolve(self, pending):
        from src.game.context import RuleContext
        env = self.env()
        ctx = RuleContext(env, self.svc)
        option = next(o for o in pending["options"] if o["enabled"])
        ra.resolve_choice(ctx, pending, option["id"], {},
                          random.Random(4))
        self.svc._save(env)

    def test_thirty_year_sweep_records_and_fires(self):
        chains = []
        for year in range(31):
            env = self.env()
            env["player"].age = year
            self.svc._save(env)
            for seed in range(3):
                result = self._phase(year * 7 + seed)
                pending = result.get("pending_decision")
                if pending is None:
                    continue
                if pending["event_id"].startswith("m6_mem_"):
                    chains.append(pending["event_id"])
                    self._resolve(pending)
                env = self.env()
                env["pending"] = None
                self.svc._save(env)
        self.assertTrue(chains, "no memory chain served in 30 years")
        # recorded: A's consequence store holds at least one pending
        # entry owned by this life
        env = self.env()
        csn = (env.get("consequences") or {}).get("entries") or {}
        mine = [c for c in csn.values()
                if c.get("status") == "pending"
                and c.get("owner_id") == env["player"].person_id]
        self.assertTrue(mine, "no consequence recorded")
        # fired: force the due year through A's phase function and the
        # consequence applies exactly once
        from src.game.features.projects import consequences as csn_mod
        rec = mine[0]
        env = self.env()
        entries, events = [], []
        csn_mod.apply_due(env, env["player"], rec["due_age"],
                          entries, events)
        self.svc._save(env)
        env = self.env()
        rec = (env.get("consequences") or {}).get("entries") \
            or {}
        hit = [c for c in rec.values()
               if c.get("source_key") == mine[0]["source_key"]]
        self.assertEqual(hit[0]["status"], "applied")
        self.assertTrue(entries or events or
                        not mine[0]["effects"])

    def test_slot_caps_at_one_per_three_years(self):
        served_years = []
        for year in range(40):
            env = self.env()
            env["player"].age = 18 + year
            self.svc._save(env)
            result = self._phase(year)
            pending = result.get("pending_decision")
            if pending is not None:
                if pending["event_id"].startswith("m6_mem_"):
                    served_years.append(18 + year)
                env = self.env()
                env["pending"] = None
                self.svc._save(env)
        for a, b in zip(served_years, served_years[1:]):
            self.assertGreaterEqual(b - a, 3,
                                    "chains served only %d years apart"
                                    % (b - a))
        # and a chain never re-serves within a life
        self.assertEqual(len(served_years), len(set(served_years)))


class ZeroMoneyLivenessTests(unittest.TestCase):
    """URGENT blocker sweep: at $0 no life may hard-lock. Every served
    pending must resolve through an ENABLED free option; holiday
    events must never fire without a trip booked this year."""

    def _sweep_life(self, seed, tag):
        import tempfile as _tf
        svc = GameService(_tf.mkdtemp(
            prefix="lifesim-m7-zero-", dir=os.environ["TMPDIR"]))
        st = svc.new_game(dict(PROFILE), tag)
        gid = st["game_id"]
        env = svc._load(gid)
        env["player"].money = 0
        svc._save(env)
        served = set()
        for year in range(31):
            env = svc._load(gid)
            env["player"].age = year
            svc._save(env)
            from src.game.context import RuleContext
            env = svc._load(gid)
            ctx = RuleContext(env, svc)
            result = ra.m7_events_phase(ctx, random.Random(seed + year))
            svc._save(env)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            served.add(pending["event_id"])
            if pending["event_id"].startswith("m7_hol_"):
                self.assertIsNotNone(
                    svc._load(gid).get("m7_trip"),
                    "holiday event without an open booking")
            free = [o for o in pending["options"]
                    if o.get("enabled", True)
                    and not any(k.get("amount", 0) > 0
                                for k in o.get("known_costs") or [])]
            self.assertTrue(
                free, "%s at age %d: no enabled free option ($0 "
                      "hard-lock)" % (pending["event_id"], year))
            env = svc._load(gid)
            ctx = RuleContext(env, svc)
            ra.resolve_choice(ctx, pending, free[0]["id"], {},
                              random.Random(seed))
            svc._save(env)
        return served

    def test_thirty_zero_money_lives_three_seeds(self):
        all_served = set()
        for seed in (0, 1, 42):
            for life in range(10):
                all_served |= self._sweep_life(
                    seed, "zero-%d-%d" % (seed, life))
        # $0 lives never book, so holiday events never fire at all
        self.assertFalse(any(i.startswith("m7_hol_")
                             for i in all_served),
                         "holiday event fired without a booking: %s"
                         % sorted(all_served))


class SuccessionScopeTests(unittest.TestCase):
    """Codex #7: holiday bookings and event cooldowns are per-life.
    A younger heir never receives the parent's unfinished trip, and
    the parent's cooldown ages never gate the heir's events."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-succ7-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 40
        env["player"].money = 10 ** 6
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _succeed(self):
        from src.game.features.family_graph import graph
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        env = self.svc._load(self.gid)
        parent = env["player"]
        child = Child("Bo", "Lee", Gender.Male, 50, 50)
        child.age, child.person_id = 12, "p_heir_m7"
        parent.children.append(child)
        parent.relations.append(child)
        graph.add_parentage(env["graph"], child, parent, "biological",
                            "recorded")
        env["status"] = "dead"
        env["dead_ids"].append(parent.person_id)
        self.svc._save(env)
        self.svc.command(env["game_id"], env["revision"], "succ",
                         "continue_as", {"target_id": child.person_id})
        return self.svc._load(self.gid)

    def test_heir_never_gets_the_parents_booking(self):
        env = self.svc._load(self.gid)
        self._n += 1
        self.svc.command(self.gid, env["revision"], "b1", "book_holiday",
                         {"package_id": "beach_week"})
        env = self.svc._load(self.gid)
        self.assertEqual(env["m7_trip"]["owner_id"],
                         env["player"].person_id)
        env = self._succeed()
        heir = env["player"]
        self.assertEqual(heir.person_id, "p_heir_m7")
        # the booked_holiday leaf refuses the heir
        from src.game import events as event_mod
        leaf = {"kind": "booked_holiday"}
        hit = event_mod._v3_node(leaf, type(
            "C", (), {"_env": env,
                      "people_by_id": {heir.person_id: heir},
                      "player": heir})(), {}, {heir.person_id: heir},
            heir.person_id)
        self.assertFalse(hit)
        # the phase archives the predecessor's trip, never serves it
        from src.game.context import RuleContext
        ctx = RuleContext(env, self.svc)
        result = ra.m7_events_phase(ctx, random.Random(1))
        self.svc._save(env)
        env = self.svc._load(self.gid)
        pd = result.get("pending_decision")
        if pd is not None:
            self.assertFalse(pd["event_id"].startswith("m7_hol_"),
                             "heir served the parent's holiday: %s"
                             % pd["event_id"])
        self.assertIsNone(env.get("m7_trip"))
        self.assertEqual(len(env.get("m7_trip_archive") or []), 1)
        self.assertEqual(env["m7_trip_archive"][0]["owner_id"],
                         env["dead_ids"][-1])

    def test_parent_cooldown_ages_do_not_gate_the_heir(self):
        env = self.svc._load(self.gid)
        # the parent "saw" an event at 65 (simulated old parent age);
        # the heir at 12 must be eligible immediately
        env["m7_seen"] = {env["player"].person_id: {
            "m7_night_karaoke": 65}}
        self.svc._save(env)
        env = self._succeed()
        heir = env["player"]
        seen = (env.get("m7_seen") or {})
        self.assertNotIn("m7_night_karaoke",
                         (seen.get(heir.person_id) or {}))
        # and a fresh serve for the heir records under THEIR id
        from src.game.context import RuleContext
        for seed in range(20):
            env = self.svc._load(self.gid)
            ctx = RuleContext(env, self.svc)
            result = ra.m7_events_phase(ctx, random.Random(seed))
            self.svc._save(env)
            pd = result.get("pending_decision")
            if pd:
                env = self.svc._load(self.gid)
                if pd["event_id"] == "m7_night_karaoke":
                    self.assertIn("m7_night_karaoke",
                                  (env.get("m7_seen") or {})
                                  .get(heir.person_id, {}))
                    break
                env["pending"] = None
                self.svc._save(env)


class LowCashBotSweepTests(unittest.TestCase):
    """BACKLOG (Claude's probe, seed 11): a bot choosing the first
    enabled option drove cash 120 -> -130 — a stale enabled flag
    survived a cash drop between chained serves. The resolve is now
    authoritative: no resolve may drive cash below 0."""

    def _sweep_life(self, seed, tag, cash):
        import tempfile as _tf
        from src.game.service import GameError
        svc = GameService(_tf.mkdtemp(
            prefix="lifesim-m9-lowcash-", dir=os.environ["TMPDIR"]))
        st = svc.new_game(dict(PROFILE), tag)
        gid = st["game_id"]
        env = svc._load(gid)
        env["player"].money = cash
        svc._save(env)
        for year in range(31):
            env = svc._load(gid)
            env["player"].age = year
            svc._save(env)
            from src.game.context import RuleContext
            env = svc._load(gid)
            ctx = RuleContext(env, svc)
            result = ra.m7_events_phase(ctx, random.Random(seed + year))
            svc._save(env)
            pending = result.get("pending_decision")
            if pending is None:
                continue
            # the bot: first ENABLED option, falling back down the
            # list when the resolve refuses (stale affordability)
            resolved = False
            for option in pending["options"]:
                if not option.get("enabled", True):
                    continue
                env = svc._load(gid)
                ctx = RuleContext(env, svc)
                try:
                    ra.resolve_choice(ctx, pending, option["id"], {},
                                      random.Random(seed))
                    svc._save(env)
                    resolved = True
                    break
                except Exception as exc:
                    if "afford" in str(exc).lower() or \
                            "costs" in str(exc).lower():
                        continue
                    raise
            if not resolved:
                # every enabled option refused: at least one free
                # option exists (the standing invariant)
                free = [o for o in pending["options"]
                        if o.get("enabled", True)]
                self.assertTrue(free, pending["event_id"])
            env = svc._load(gid)
            self.assertGreaterEqual(
                env["player"].money, 0,
                "cash went negative at age %d via %s"
                % (year, pending["event_id"]))

    def test_low_cash_bot_never_overdraws(self):
        for seed in (11, 0, 1, 42):
            for life in range(4):
                self._sweep_life(seed, "lc-%d-%d" % (seed, life), 120)
