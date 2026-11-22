"""M7 place rule-action paths (Kimi C) — against A's real engine.

Commands run through the REAL command boundary; state assertions read
A's env["places"]/env["pets"]/env["licences"] after fresh reloads.
Gates are C-owned (single source with place_specs); mutations are A's
appliers.

Run: python3 -m unittest tests.test_rules_place_actions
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

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7}


def _engine_available():
    try:
        import src.game.features.places  # noqa: F401
    except ImportError:
        return False
    return True


@unittest.skipUnless(_engine_available(),
                     "A's places engine (features/places) not landed")
class PlaceActionTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-actions-")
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
        return self.svc.command(self.gid, env["revision"],
                                "req%d-%s" % (self._n, action),
                                action, payload)

    def cmd_error(self, action, payload):
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "req%d-%s" % (self._n, action),
                             action, payload)
        return cm.exception

    # ---- typed validation -------------------------------------------
    def test_validation_400s(self):
        e = self.cmd_error("move_city", {})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("move_city", {"city_id": "atlantis"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("adopt_pet", {"species_id": "dragon"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("adopt_pet",
                           {"species_id": "rabbit", "name": ""})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("licence_test",
                           {"licence_id": "flying", "stage": "theory"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("licence_test",
                           {"licence_id": "driving", "stage": "exam"})
        self.assertEqual(e.code, "invalid_input")
        e = self.cmd_error("pet_care", {"pet_id": "pet_9",
                                        "kind": "vet"})
        self.assertEqual(e.code, "not_found")
        e = self.cmd_error("rehome_pet", {"pet_id": "pet_9"})
        self.assertEqual(e.code, "not_found")

    # ---- moving -------------------------------------------------------
    def test_move_same_country_and_residence(self):
        before = self.env()["player"].money
        self.cmd("move_city", {"city_id": "old_town"})  # same tier,
        # different country -> abroad leg
        env = self.env()
        self.assertEqual(env["places"]["residence"]["city_id"],
                         "old_town")
        # the move leg is charged at the ORIGIN residence (still
        # Harbour City, x1.0 — Codex #3's accessor is residence-aware
        # and the move happens after the charge); solo household
        abroad_cost = 2500
        self.assertEqual(env["player"].money, before - abroad_cost)
        legs = [r for r in env["ledger"]
                if "m7:move:old_town" in r["source_key"]]
        self.assertEqual(len(legs), 1)
        e = self.cmd_error("move_city", {"city_id": "old_town"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("already your home", e.message)

    def test_move_min_cash_and_carry(self):
        env = self.env()
        env["player"].money = 100
        self.svc._save(env)
        e = self.cmd_error("move_city", {"city_id": "river_metropolis"})
        self.assertEqual(e.code, "not_allowed")

    # ---- pets ---------------------------------------------------------
    def test_adopt_free_pet_at_zero_money(self):
        self.cmd("rent_home", {"home_id": "studio_flat"})
        env = self.env()
        env["player"].money = 0
        self.svc._save(env)
        # free shelter senior, pet-friendly rental -> legal
        self.cmd("adopt_pet", {"species_id": "senior_dog",
                               "name": "Veteran"})
        env = self.env()
        pet = next(iter(env["pets"]["entries"].values()))
        self.assertEqual(pet["species_id"], "senior_dog")
        self.assertEqual(env["player"].money, 0)

    def test_adopt_housing_gate_and_price(self):
        # at the parents' home, gated species refuse (A's rule)
        e = self.cmd_error("adopt_pet",
                           {"species_id": "shelter_dog",
                            "name": "Biscuit"})
        self.assertEqual(e.code, "not_allowed")
        # ungated species are fine
        self.cmd("adopt_pet", {"species_id": "rabbit",
                               "name": "Clover"})
        # pet-friendly rental -> gated species legal, fee leg posts
        self.cmd("rent_home", {"home_id": "studio_flat"})
        before = self.env()["player"].money
        self.cmd("adopt_pet", {"species_id": "shelter_dog",
                               "name": "Biscuit"})
        env = self.env()
        self.assertEqual(env["player"].money, before - 120)
        pet = [p for p in env["pets"]["entries"].values()
               if p["species_id"] == "shelter_dog"][0]
        self.assertEqual(pet["care_cost_per_year"], 650)
        # pets-banned rental refuses gated species (command + spec)
        self.cmd("end_tenancy", {})
        self.cmd("rent_home", {"home_id": "bedsit_room"})
        e = self.cmd_error("adopt_pet",
                           {"species_id": "rescue_cat", "name": "Mog"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("does not allow pets", e.message)
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.place_specs(ctx)
                    if s["id"] == "adopt_pet"
                    and s.get("species_id") == "rescue_cat")
        self.assertFalse(spec["enabled"])
        self.assertIn("does not allow pets", spec["reason"])

    def test_pet_care_leg_and_rehome_always_legal(self):
        self.cmd("adopt_pet", {"species_id": "rabbit",
                               "name": "Clover"})
        env = self.env()
        pet_id = next(iter(env["pets"]["entries"]))
        before = env["player"].money
        self.cmd("pet_care", {"pet_id": pet_id, "kind": "vet"})
        env = self.env()
        self.assertEqual(env["player"].money, before - 120)
        legs = [r for r in env["ledger"]
                if "m7:pet:care:%s" % pet_id in r["source_key"]]
        self.assertEqual(len(legs), 1)
        self.cmd("rehome_pet", {"pet_id": pet_id})
        env = self.env()
        self.assertNotIn(pet_id, env["pets"]["entries"])

    # ---- licences ------------------------------------------------------
    def test_licence_two_step_and_attempts(self):
        e = self.cmd_error("licence_test",
                           {"licence_id": "driving",
                            "stage": "practical"})
        self.assertEqual(e.code, "not_allowed")
        # A enforces stage order before the age ladder
        self.assertIn("learner", e.message)
        env = self.env()
        env["player"].age = 16
        env["player"].smarts = 10
        self.svc._save(env)
        e = self.cmd_error("licence_test",
                           {"licence_id": "driving", "stage": "theory"})
        self.assertIn("study more", e.message)
        env = self.env()
        env["player"].smarts = 60
        self.svc._save(env)
        # force the draw via the command's rng (svc passes the global
        # stream; direct calls take an explicit seeded rng)
        env = self.env()
        ctx = RuleContext(env, self.svc)
        ra.cmd_licence_test(ctx, env["player"],
                            {"licence_id": "driving", "stage": "theory"},
                            _ForcedRng(0.0))
        self.svc._save(ctx._env)
        env = self.env()
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "learner")
        env = self.env()
        env["player"].age = 17
        self.svc._save(env)
        env = self.env()
        ctx = RuleContext(env, self.svc)
        ra.cmd_licence_test(ctx, env["player"],
                            {"licence_id": "driving",
                             "stage": "practical"}, _ForcedRng(0.0))
        self.svc._save(ctx._env)
        env = self.env()
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "full")
        e = self.cmd_error("licence_test",
                           {"licence_id": "driving",
                            "stage": "practical"})
        self.assertEqual(e.code, "not_allowed")
        # re-tests are refused before any charge (no downgrade path)

    # ---- nightlife (the fixed 18+ rule) --------------------------------
    def test_nightlife_age_gate_and_venue(self):
        env = self.env()
        env["player"].age = 17
        self.svc._save(env)
        e = self.cmd_error("nightlife_visit",
                           {"venue_id": "corner_pub"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("18", e.message)
        env = self.env()
        env["player"].age = 25
        self.svc._save(env)
        # free entry: no money moves, so no leg (only movements post)
        self.cmd("nightlife_visit", {"venue_id": "corner_pub"})
        env = self.env()
        legs = [r for r in env["ledger"]
                if "m7:night:corner_pub" in r["source_key"]]
        self.assertEqual(legs, [])
        # cover-charge venue posts its cover
        before = self.env()["player"].money
        self.cmd("nightlife_visit", {"venue_id": "neon_club"})
        self.assertEqual(self.env()["player"].money, before - 25)

    # ---- holidays -------------------------------------------------------
    def test_book_holiday_records_trip_and_posts_once(self):
        before = self.env()["player"].money
        self.cmd("book_holiday", {"package_id": "camping_weekend"})
        env = self.env()
        self.assertEqual(env.get("m7_trip", {}).get("package_id"),
                         "camping_weekend")
        self.assertEqual(env["player"].money, before - 260)
        legs = [r for r in env["ledger"]
                if "m7:holiday:camping_weekend" in r["source_key"]]
        self.assertEqual(len(legs), 1)
        env2 = self.env()
        env2["player"].age = 14
        self.svc._save(env2)
        e = self.cmd_error("book_holiday",
                           {"package_id": "backpacking_month"})
        self.assertEqual(e.code, "not_allowed")
        self.assertIn("too young", e.message)


if __name__ == "__main__":
    unittest.main()


class AdoptSpecParityTests(unittest.TestCase):
    """B findings: specs reuse the dispatch gate (advertised ==
    refused reason), name input advertised, human care labels."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-parity-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 50000
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def _adopt_specs(self):
        ctx = RuleContext(self.env(), self.svc)
        return [s for s in ra.place_specs(ctx) if s["id"] == "adopt_pet"]

    def test_housing_gate_parity_at_parents_home(self):
        # A refuses gated species while the player has no home of
        # their own; the spec must advertise the SAME refusal
        specs = {s["species_id"]: s for s in self._adopt_specs()}
        gated = specs["shelter_dog"]
        self.assertFalse(gated["enabled"])
        self.assertEqual(gated["reason"],
                         "your current home does not allow pets")
        # dispatch refuses with the identical reason
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "req%d" % self._n, "adopt_pet",
                             {"species_id": "shelter_dog",
                              "name": "Biscuit"})
        self.assertIn("does not allow pets", cm.exception.message)
        # ungated species: advertised enabled AND dispatch succeeds
        rabbit = specs["rabbit"]
        self.assertTrue(rabbit["enabled"], rabbit["reason"])
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"],
                         "req%d" % self._n, "adopt_pet",
                         {"species_id": "rabbit", "name": "Clover"})

    def test_pet_friendly_rental_flips_parity(self):
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"], "req%d" % self._n,
                         "rent_home", {"home_id": "studio_flat"})
        specs = {s["species_id"]: s for s in self._adopt_specs()}
        self.assertTrue(specs["shelter_dog"]["enabled"],
                        specs["shelter_dog"]["reason"])

    def test_name_input_advertised(self):
        for s in self._adopt_specs():
            self.assertIn("inputs", s)
            name_inputs = [i for i in s["inputs"] if i["id"] == "name"]
            self.assertEqual(len(name_inputs), 1, s["species_id"])
            self.assertTrue(name_inputs[0]["required"])
            self.assertEqual(name_inputs[0]["type"], "text")

    def test_care_labels_are_human(self):
        env = self.env()
        self._n += 1
        self.svc.command(self.gid, env["revision"], "req%d" % self._n,
                         "adopt_pet", {"species_id": "rabbit",
                                       "name": "Clover"})
        ctx = RuleContext(self.env(), self.svc)
        care = [s for s in ra.place_specs(ctx) if s["id"] == "pet_care"]
        self.assertTrue(care)
        for s in care:
            self.assertNotIn("_", s["label"].split(" for ")[0],
                             s["label"])
        self.assertIn("Better food", [s["label"].split(" for ")[0]
                                      for s in care])


class SpecLabelSweepTests(unittest.TestCase):
    """BACKLOG: no raw ids or odd casing in any M5-M7 spec label."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-labels-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 7
        env["player"].smarts = 80
        self.svc._save(env)
        # fabricate one of everything so every label template renders
        env = self._load_fabricated()
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _load_fabricated(self):
        env = self.svc._load(self.gid)
        from src.game.features.assets import state as asset_state
        asset_state.ensure(env)
        asset_state.register_car(env, env["player"], car_id="old_banger",
                                 label="Old banger", price=1710,
                                 age_years=6)
        asset_state.take_loan(env, env["player"], amount=5000,
                              kind="personal", term_years=3, rate_bp=800)
        pid = env["player"].person_id
        env["pets"] = {
            "schema_version": 1, "next_num": 2,
            "entries": {"pet_1": {
                "pet_id": "pet_1", "name": "Biscuit",
                "species_id": "shelter_dog", "label": "Shelter dog",
                "adopted_turn": "t", "owner_id": pid, "age_years": 4,
                "lifespan_years": 13, "status": "alive",
                "deceased_turn": None}}}
        env["licences"] = {
            "schema_version": 1,
            "entries": {"driving": {
                "licence_id": "driving", "stage": "learner",
                "country_issued": None, "since_turn": None,
                "attempts": {}}}}
        env["projects"] = {
            "schema_version": 1, "next_num": 3,
            "entries": {"pr_1": {
                "project_id": "pr_1", "catalogue_id": "learn_violin",
                "label": "Learning the violin", "status": "active",
                "progress": 10, "required": 156, "hours_per_week": 2,
                "started_turn": "t", "tradeoff": False,
                "outcome_ref": None}},
            "overcommit": {"active": False}}
        return env

    def test_labels_have_no_raw_ids_or_bad_casing(self):
        import re
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        specs = ra.action_specs(ctx)
        self.assertTrue(specs)
        for s in specs:
            cat = s.get("category")
            if cat not in ("assets", "projects", "places"):
                continue
            label = s.get("label", "")
            self.assertNotIn("_", label,
                             "%s: raw id in label %r" % (cat, label))
            self.assertIsNone(
                re.search(r"\b(book|sit|adopt|buy|rent|take|repay) "
                          r"(A|An|The) \w", label),
                "%s: mid-sentence article capitalised in %r"
                % (cat, label))

    def test_holiday_article_lowercased(self):
        ctx = RuleContext(self.svc._load(self.gid), self.svc)
        labels = [s["label"] for s in ra.place_specs(ctx)
                  if s["id"] == "book_holiday"]
        self.assertTrue(labels)
        for label in labels:
            self.assertFalse(label.startswith("Book A "),
                             "article not lowercased: %r" % label)
            self.assertRegex(label, r"^Book (a|an) ")


class NightlifeVisibilityTests(unittest.TestCase):
    """D finding 1: nightlife specs must be visible for adults (18+)
    once pendings are drained. The projection's frozen pending-pause
    hides ALL action specs while any decision is pending (A/B rule),
    so visibility is proven on a fully-drained year."""

    def test_nightlife_visible_at_19_when_fully_drained(self):
        for seed in (7207, 3):
            directory = tempfile.mkdtemp(
                prefix="lifesim-m7-nightvis-",
                dir=os.environ["TMPDIR"])
            svc = GameService(directory)
            st = svc.new_game(dict(PROFILE), "vis-%d" % seed)
            gid = st["game_id"]
            env = svc._load(gid)
            env["player"].money = 5000
            svc._save(env)
            state = svc.get_state(gid)
            drained_at_19 = None

            def _age():
                return svc._load(gid)["player"].age

            for i in range(60):
                for drain in range(12):
                    pd = state.get("pending_decision")
                    if not pd:
                        break
                    opt = next(o for o in pd["options"]
                               if o["enabled"])
                    state = svc.command(
                        gid, state["revision"], "v%d-%d" % (i, drain),
                        "resolve_decision",
                        {"decision_id": pd["id"],
                         "option_id": opt["id"]})
                if state.get("status") != "alive":
                    break
                if _age() >= 19:
                    # drain whatever the 19-year age_up served, then
                    # probe on the clean state
                    for drain in range(12):
                        pd = state.get("pending_decision")
                        if not pd:
                            break
                        opt = next(o for o in pd["options"]
                                   if o["enabled"])
                        state = svc.command(
                            gid, state["revision"],
                            "v19-%d" % drain, "resolve_decision",
                            {"decision_id": pd["id"],
                             "option_id": opt["id"]})
                    drained_at_19 = state
                    break
                state = svc.command(gid, state["revision"], "v-a%d" % i,
                                    "age_up", {})
            self.assertIsNotNone(drained_at_19,
                                 "never reached 19 (seed %d)" % seed)
            self.assertIsNone(drained_at_19.get("pending_decision"))
            acts = drained_at_19.get("available_actions") or []
            night = [a for a in acts if a.get("id")
                     == "nightlife_visit" and a.get("enabled")]
            self.assertTrue(night,
                            "no enabled nightlife specs at 19 (seed "
                            "%d); projected categories: %s" % (
                                seed, {a.get("category") for a in
                                       acts}))
            shutil.rmtree(directory, ignore_errors=True)


class HolidayEnablementTests(unittest.TestCase):
    """D finding (seed 7101): book_holiday 'never enables' — that life
    is simply poor ($0 until 18). The spec must enable exactly when
    money reaches the cheapest package cost, with the affordability
    reason below it."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-holiday-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _specs(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        return {s["package_id"]: s
                for s in ra.place_specs(ctx) if s["id"] == "book_holiday"}

    def _set_money(self, amount):
        env = self.svc._load(self.gid)
        env["player"].money = amount
        self.svc._save(env)

    def test_enables_at_exactly_the_cheapest_cost(self):
        from src.game.content import places as places_content
        specs = self._specs()
        cheapest = min(places_content.quote(p["base_price"],
                                            "Australia")
                       for p in places_content.packages())
        self.assertEqual(cheapest, 180)  # relatives_visit
        self._set_money(cheapest - 1)
        specs = self._specs()
        self.assertFalse(any(s["enabled"] for s in specs.values()),
                         "enabled $1 short of the cheapest package")
        self.assertEqual(specs["relatives_visit"]["reason"],
                         "cannot afford it")
        self._set_money(cheapest)
        specs = self._specs()
        self.assertTrue(specs["relatives_visit"]["enabled"])
        self.assertIsNone(specs["relatives_visit"]["reason"])
        # and dispatch accepts the exact-price booking
        env = self.svc._load(self.gid)
        self.svc.command(self.gid, env["revision"], "h1",
                         "book_holiday",
                         {"package_id": "relatives_visit"})
        env = self.svc._load(self.gid)
        self.assertEqual(env.get("m7_trip", {}).get("package_id"),
                         "relatives_visit")
        self.assertEqual(env["player"].money, 0)

    def test_poor_life_documented_behavior(self):
        # a life at $0 sees every holiday disabled with the
        # affordability reason — correct per the frozen rule (holidays
        # are luxuries; $0 liveness is guaranteed by free EXITS, not
        # free trips). Seed 7101 reached $390 at 23 and the spec
        # enabled then.
        self._set_money(0)
        specs = self._specs()
        for pid, s in specs.items():
            self.assertFalse(s["enabled"], pid)
            self.assertEqual(s["reason"], "cannot afford it")


def _stage_of(env, gid_person_id=None):
    """The stored driving stage scanning A's per-owner entries."""
    entries = (env.get("licences") or {}).get("entries") or {}
    for e in entries.values():
        if e.get("licence_id") == "driving" and (
                gid_person_id is None
                or e.get("owner_id") in (None, gid_person_id)):
            return e.get("stage")
    return "none"


class _ForcedRng:
    """Deterministic draw: random() returns the fixed value (0.0 =
    pass against any pass_chance; 0.99 = fail)."""

    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


class GateParityTests(unittest.TestCase):
    """Codex #4: enabled specs reuse the dispatch gates — the three
    executed examples plus exhausted attempts, all pinned."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-parity2-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 6
        env["player"].smarts = 80
        self.svc._save(env)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def _spec(self, action, **match):
        ctx = RuleContext(self.env(), self.svc)
        return next(s for s in ra.place_specs(ctx)
                    if s["id"] == action
                    and all(s.get(k) == v for k, v in match.items()))

    def _dispatch_error(self, action, payload):
        env = self.env()
        self._n += 1
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "req%d" % self._n, action, payload)
        return cm.exception

    def assert_parity(self, spec, payload, reason_part):
        self.assertFalse(spec["enabled"])
        self.assertIn(reason_part, spec["reason"])
        err = self._dispatch_error(spec["id"], payload)
        self.assertEqual(err.code, "not_allowed")
        self.assertIn(reason_part, err.message)

    def test_visa_gate_parity(self):
        # funded unemployed adult: alpine_town needs a job-offer visa
        spec = self._spec("move_city", city_id="alpine_town")
        self.assert_parity(spec, {"city_id": "alpine_town"},
                           "job offer")

    def test_move_adult_gate_parity(self):
        env = self.env()
        env["player"].age = 8
        self.svc._save(env)
        spec = self._spec("move_city", city_id="delta_town")
        self.assert_parity(spec, {"city_id": "delta_town"},
                           "18")

    def test_adopt_age_gate_parity(self):
        env = self.env()
        env["player"].age = 5
        self.svc._save(env)
        spec = self._spec("adopt_pet", species_id="rabbit")
        self.assert_parity(spec, {"species_id": "rabbit",
                                  "name": "Nibbles"}, "at least 8")

    def test_practical_stage_gate_parity(self):
        # funded adult without a licence: practical needs the learner
        spec = self._spec("licence_test", stage="practical")
        self.assert_parity(spec, {"licence_id": "driving",
                                  "stage": "practical"}, "learner")

    def test_theory_smarts_and_already_gate(self):
        env = self.env()
        env["player"].smarts = 5
        self.svc._save(env)
        spec = self._spec("licence_test", stage="theory")
        self.assert_parity(spec, {"licence_id": "driving",
                                  "stage": "theory"}, "study more")

    def test_exhausted_attempts_parity(self):
        env = self.env()
        env["player"].age = 17
        self.svc._save(env)
        ctx = RuleContext(self.env(), self.svc)
        p = self.env()["player"]
        for _ in range(2):
            ra.cmd_licence_test(ctx, p,
                                {"licence_id": "driving",
                                 "stage": "theory"}, _ForcedRng(0.99))
        self.svc._save(ctx._env)
        spec = self._spec("licence_test", stage="theory")
        self.assert_parity(spec, {"licence_id": "driving",
                                  "stage": "theory"}, "attempts left")


class LicenceDrawTests(unittest.TestCase):
    """Codex #6: pass/fail is a real draw on the command's seeded rng,
    stored through A, journaled truthfully, charged once either way,
    capped annually, reload-stable."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-draw-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 17
        env["player"].money = 10000
        env["player"].smarts = 80
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _sit(self, stage, value):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        result = ra.cmd_licence_test(
            ctx, env["player"],
            {"licence_id": "driving", "stage": stage},
            _ForcedRng(value))
        self.svc._save(ctx._env)
        return result, self.svc._load(self.gid)

    def test_forced_fail_charges_once_and_stays_learner(self):
        result, env = self._sit("theory", 0.99)  # 0.99 >= 0.9 -> fail
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "none")
        texts = [e["text"] for e in result["events"]]
        self.assertTrue(any("fail" in t.lower() or "did not" in t.lower()
                            for t in texts), texts)
        # exactly one leg, charged once either way (the command
        # returns it; the service posts it - post here to pin the key)
        self.assertEqual(len(result["money_entries"]), 1)
        self.assertEqual(result["money_entries"][0]["amount"], -40)
        from src.game import rule_adapter
        env2 = self.svc._load(self.gid)
        rule_adapter.post_money_entries(
            env2, self.svc, env2["turn"]["turn_id"], env2["player"].age,
            result["money_entries"])
        self.svc._save(env2)
        env = self.svc._load(self.gid)
        legs = [r for r in env["ledger"]
                if ":m7:licence:driving:theory:1:" in r["source_key"]]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -40)
        # retry allowed within the cap, second failure charges again
        result2, env = self._sit("theory", 0.99)
        self.assertEqual(len(result2["money_entries"]), 1)
        env = self.svc._load(self.gid)
        # third attempt in the same year refuses before any charge
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        with self.assertRaises(ra.RuleError) as cm:
            ra.cmd_licence_test(ctx, env["player"],
                                {"licence_id": "driving",
                                 "stage": "theory"}, _ForcedRng(0.0))
        self.assertIn("attempts left", str(cm.exception))
        env = self.svc._load(self.gid)
        legs3 = [r for r in env["ledger"]
                 if ":m7:licence:driving:theory:3:" in r["source_key"]]
        self.assertEqual(legs3, [])

    def test_forced_pass_full_path_and_reload(self):
        _, env = self._sit("theory", 0.0)
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "learner")
        result, env = self._sit("practical", 0.5)  # 0.5 < 0.65 -> pass
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "full")
        texts = [e["text"] for e in result["events"]]
        self.assertFalse(any("fail" in t.lower() for t in texts), texts)
        # the stored result survives a FRESH reload
        env = self.svc._load(self.gid)
        self.assertEqual(_stage_of(env, env["player"].person_id),
                         "full")
        entries = (env.get("licences") or {}).get("entries") or {}
        entry = next(e for e in entries.values()
                     if e.get("licence_id") == "driving")
        total = sum(a.get("practical", 0)
                    for a in (entry.get("attempts") or {}).values())
        self.assertEqual(total, 1)

    def test_draw_actually_uses_the_supplied_rng(self):
        # sentinel rng: any draw consults it; both extremes work
        class Sentinel:
            def __init__(self, value):
                self.value = value
                self.drawn = False

            def random(self):
                self.drawn = True
                return self.value

        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        rng = Sentinel(0.0)
        ra.cmd_licence_test(ctx, env["player"],
                            {"licence_id": "driving", "stage": "theory"},
                            rng)
        self.assertTrue(rng.drawn, "the command never drew an outcome")


class ResidenceAwareQuoteTests(unittest.TestCase):
    """Codex #3: quotes and dispatch use A's residence-aware cost
    multiplier (the CURRENT residence city), so prices change with
    the life, not the creator country."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-localq-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 6
        env["player"].smarts = 80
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
                         "lq%d-%s" % (self._n, action), action, payload)

    def test_quotes_follow_the_residence_after_a_move(self):
        # before the move: harbour_city multiplier 1.0 -> home prices
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.place_specs(ctx)
                    if s["id"] == "adopt_pet"
                    and s.get("species_id") == "rabbit")
        self.assertEqual(spec["known_costs"][0]["amount"], 40)
        licence = next(s for s in ra.place_specs(ctx)
                       if s["id"] == "licence_test"
                       and s.get("stage") == "theory")
        self.assertEqual(licence["known_costs"][0]["amount"], 40)
        # move to Delta Town: quote(40, 'Vietnam') = 9 x 0.5 -> 4
        # (Codex R2 pins exactly this)
        self.cmd("move_city", {"city_id": "delta_town"})
        ctx = RuleContext(self.env(), self.svc)
        spec = next(s for s in ra.place_specs(ctx)
                    if s["id"] == "adopt_pet"
                    and s.get("species_id") == "rabbit")
        self.assertEqual(spec["known_costs"][0]["amount"], 4)
        licence = next(s for s in ra.place_specs(ctx)
                       if s["id"] == "licence_test"
                       and s.get("stage") == "theory")
        self.assertEqual(licence["known_costs"][0]["amount"], 4)
        # and DISPATCH charges the composed amount (one leg, exact)
        before = self.env()["player"].money
        self.cmd("adopt_pet", {"species_id": "rabbit",
                               "name": "Clover"})
        env = self.env()
        self.assertEqual(env["player"].money, before - 4)
        legs = [r for r in env["ledger"]
                if "m7:pet:adopt:rabbit" in r["source_key"]]
        self.assertEqual(len(legs), 1)
        self.assertEqual(legs[0]["amount"], -4)


class LicenceRepeatTests(unittest.TestCase):
    """Codex #5: re-taking theory after full is refused by A's stage
    chain before any mutation — cash, stage, attempts untouched."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-repeat-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 17
        env["player"].money = 10000
        env["player"].smarts = 80
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_theory_repeat_after_full_refused_without_charge(self):
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_licence_test(ctx, env["player"],
                            {"licence_id": "driving", "stage": "theory"},
                            _ForcedRng(0.0))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        ra.cmd_licence_test(ctx, env["player"],
                            {"licence_id": "driving",
                             "stage": "practical"}, _ForcedRng(0.0))
        self.svc._save(ctx._env)
        env = self.svc._load(self.gid)
        cash_before = env["player"].money
        entries = dict((e.get("licence_id"), e) for e in
                       (env.get("licences") or {}).get("entries",
                                                       {}).values())
        entry = entries.get("driving") or next(
            iter((env.get("licences") or {}).get("entries", {}).values()))
        attempts_before = {k: dict(v) for k, v in
                           (entry.get("attempts") or {}).items()}
        # the forbidden repeat: C's gate fires first (spec parity) and
        # even a direct A call refuses before mutation
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        with self.assertRaises(ra.RuleError) as cm:
            ra.cmd_licence_test(ctx, env["player"],
                                {"licence_id": "driving",
                                 "stage": "theory"}, _ForcedRng(0.0))
        self.assertIn("already", str(cm.exception))
        from src.game.features.places import licences as a_lic
        env = self.svc._load(self.gid)
        with self.assertRaises(PermissionError):
            a_lic.record_licence_attempt(env, env["player"], "driving",
                                         "theory", True)
        env = self.svc._load(self.gid)
        self.assertEqual(env["player"].money, cash_before)
        entry = next(iter((env.get("licences") or {})
                          .get("entries", {}).values()))
        self.assertEqual(entry["stage"], "full")
        self.assertEqual({k: dict(v) for k, v in
                          (entry.get("attempts") or {}).items()},
                         attempts_before)


class LocalQuoteDelegationTests(unittest.TestCase):
    """Codex R3: _local_quote delegates to A's local_price with the
    CURRENT person — no swallowed NameError, no silent fallback — and
    a base at the home city (multiplier 1.0) prices at base."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m7-delegate-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 10 ** 6
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_patched_accessor_called_once_with_the_current_person(self):
        import src.game.features.places as places_engine
        from src.game.features.places import residence as res_mod
        calls = []
        original = res_mod.local_price

        def spy(env, person, base):
            calls.append((person.person_id, base))
            return original(env, person, base)

        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        try:
            places_engine.local_price = spy
            specs = ra.place_specs(ctx)
        finally:
            places_engine.local_price = original
        # the accessor ran for every priced spec, always with the
        # current player, never with an undefined name
        self.assertTrue(calls)
        self.assertEqual({c[0] for c in calls},
                         {env["player"].person_id})
        # a dispatch path also delegates (adoption with a fee)
        calls.clear()
        env = self.svc._load(self.gid)
        env["player"].money = 10 ** 6
        self.svc._save(env)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        try:
            places_engine.local_price = spy
            ra.cmd_nightlife_visit(ctx, env["player"],
                                   {"venue_id": "neon_club"}, None)
        finally:
            places_engine.local_price = original
        self.assertIn((env["player"].person_id, 25), calls)

    def test_accessor_errors_propagate(self):
        import src.game.features.places as places_engine
        original = places_engine.local_price
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)

        def boom(env, person, base):
            raise RuntimeError("accessor exploded")

        try:
            places_engine.local_price = boom
            with self.assertRaises(RuntimeError):
                ra.place_specs(ctx)
        finally:
            places_engine.local_price = original

    def test_base_one_parity_at_the_home_city(self):
        # Harbour City: tier x1.0 and living multiplier 1.0 -> the
        # price equals the base (Amendment-1 composition at identity)
        env = self.svc._load(self.gid)
        ctx = RuleContext(env, self.svc)
        spec = next(s for s in ra.place_specs(ctx)
                    if s["id"] == "licence_test"
                    and s.get("stage") == "theory")
        self.assertEqual(spec["known_costs"][0]["amount"], 40)
        venue = next(s for s in ra.place_specs(ctx)
                     if s["id"] == "nightlife_visit"
                     and s.get("venue_id") == "neon_club")
        self.assertEqual(venue["known_costs"][0]["amount"], 25)
