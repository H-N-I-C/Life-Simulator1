"""M7 places engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M7/02-contracts-A.md (FROZEN v1) + kickoff
rulings + Codex M7 findings #1/#2/#8. Real GameService objects against
C's REAL content catalogue (src/game/content/places — Codex #8: no
module replacement, no fake). 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m7_places
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameService  # noqa: E402
from src.game.features.places import (  # noqa: E402
    move_residence, move_eligibility, adopt_pet, rehome_pet, owns_pet,
    has_pet_housing, record_licence_attempt, licence_stage,
    ensure_places, ensure_pets, ensure_licences, resolve_residence)
from src.game.features.places import projection as places_proj  # noqa: E402
from src.game.features.assets import phase as assets_phase  # noqa: E402
from src.game.features.assets import (  # noqa: E402
    acquire_home, rent_home)

# Real-catalogue fixtures (C's content):
#   home city  = harbour_city (Australia, min_cash 2000, visa none)
#   cheap move = old_town (Poland, min_cash 1200, visa none)
#   job_offer  = alpine_town (Switzerland, tags healthcare/office)
#   family     = maple_city (Canada, visa family)
HOME_CITY = "harbour_city"
MOVE_CITY = "old_town"
VISA_CITY = "alpine_town"
FAMILY_CITY = "maple_city"


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c", country="Australia"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": country,
                         "seed": seed}, request)


def load_env(svc, st):
    return svc._load(st["game_id"])


def setup(svc, seed, money=50000, age=25):
    st = new_game(svc, seed)
    env = load_env(svc, st)
    env["player"].age = age
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return st, env


def run_finance(svc, env):
    from src.game import rule_adapter
    result = assets_phase.run_finance_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def employ(env, person, role_id, hours=38, salary=42000):
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    asn_id = f"ca_{st['next_num']}"
    st["next_num"] += 1
    st["assignments"][person.person_id] = {
        "assignment_id": asn_id, "role_id": role_id,
        "employer_id": "voltworks", "salary": salary, "hours": hours,
        "accepted_turn": "t_000000", "accepted_age": person.age,
        "role_tenure": 0, "status": "active"}
    careers_core.apply_adapter(env, person)


def player_money(env):
    return env["balances"].get(env["player"].person_id,
                               env["player"].money)


def _healthcare_role():
    import json
    roles = json.load(open(os.path.join(
        ROOT, "src/game/content/careers/careers.json")))["roles"]
    return next(r["id"] for r in roles if r.get("path") == "healthcare")


class MigrationCase(unittest.TestCase):
    def test_pre_m7_save_validates_and_resolves_residence(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed)
            env = load_env(svc, st)
            for key in ("places", "pets", "licences"):
                del env[key]
            svc._save(env)
            env2 = load_env(svc, st)
            self.assertEqual(ensure_pets(env2)["entries"], {})
            self.assertEqual(ensure_licences(env2)["entries"], {})
            # lazy resolution: the creator country's first city
            res = resolve_residence(env2)
            self.assertEqual(res["city_id"], HOME_CITY, seed)
            state = svc.get_state(st["game_id"])
            self.assertEqual(state["places"]["residence"]["city_id"],
                             HOME_CITY, seed)
            self.assertEqual(state["places"]["residence"]["country"],
                             "Australia", seed)
            self.assertEqual(state["pets"], [], seed)
            self.assertEqual(state["licences"], [], seed)
            # ruling 6: no trip key anywhere
            self.assertNotIn("trip", state, seed)


class MoveCase(unittest.TestCase):
    def test_move_eligibility_and_carry_over(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            resolve_residence(env)
            # already resident
            with self.assertRaises(PermissionError):
                move_residence(env, player, city_id=HOME_CITY)
            # min_cash: below the requirement, no mutation
            player.money = 100
            env["balances"][player.person_id] = 100
            with self.assertRaises(PermissionError):
                move_residence(env, player, city_id=MOVE_CITY)
            self.assertEqual(ensure_places(env)["residence"]["city_id"],
                             HOME_CITY, seed)
            # job_offer visa without a matching job
            player.money = 50000
            env["balances"][player.person_id] = 50000
            with self.assertRaises(PermissionError):
                move_residence(env, player, city_id=VISA_CITY)
            # give the player a job + a rental + an owned home + a pet
            employ(env, player, "app_electrician")
            owned = acquire_home(env, player, home_id="terrace",
                                 label="Terrace", tier="mid",
                                 price=40000, funding="cash")
            rented = rent_home(env, player, home_id="studio_flat",
                               rent_per_year=3600)
            pet = adopt_pet(env, player, species_id="shelter_dog",
                            name="Biscuit")
            res = move_residence(env, player, city_id=MOVE_CITY)
            self.assertEqual(res["city_id"], MOVE_CITY, seed)
            # frozen carry-over (ruling 8): job closed, tenancy ended,
            # owned home/pet stay, history appended
            self.assertFalse(player.has_job, seed)
            assets = env["assets"]
            self.assertEqual(assets["homes"][owned]["status"], "owned",
                             seed)
            self.assertNotIn(rented, assets["homes"], seed)
            self.assertEqual(ensure_pets(env)["entries"][pet]["status"],
                             "alive", seed)
            history = ensure_places(env)["move_history"]
            self.assertEqual(history[-1]["city_id"], HOME_CITY, seed)

    def test_job_offer_visa_with_matching_job(self):
        role = _healthcare_role()
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            employ(env, player, role)
            # a healthcare-path role satisfies the alpine_town
            # job_offer visa (its job_tags are healthcare/office)
            res = move_residence(env, player, city_id=VISA_CITY)
            self.assertEqual(res["city_id"], VISA_CITY, seed)


class PetCase(unittest.TestCase):
    def test_adopt_gates_and_lifespan_determinism(self):
        import random as _random
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            with self.assertRaises(ValueError):
                adopt_pet(env, player, species_id="shelter_dog",
                          name="   ")
            with self.assertRaises(ValueError):
                adopt_pet(env, player, species_id="shelter_dog",
                          name="x" * 25)
            # under-age WITHOUT a household parent (a fresh player has
            # parents in the graph — clear them; rabbit min_age is 8)
            player.age = 5
            player.relations = []
            with self.assertRaises(PermissionError):
                adopt_pet(env, player, species_id="rabbit",
                          name="Thumper")
            player.age = 25
            # housing gate: shelter_dog is no_rental_ban and the
            # player rents nothing/owns nothing yet
            with self.assertRaises(PermissionError):
                adopt_pet(env, player, species_id="shelter_dog",
                          name="Biscuit")
            acquire_home(env, player, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding="cash")
            # lifespan drawn once, stored, reproducible under a seed
            pet1 = adopt_pet(env, player, species_id="shelter_dog",
                             name="Biscuit", rng=_random.Random(seed))
            span1 = ensure_pets(env)["entries"][pet1]["lifespan_years"]
            pet2 = adopt_pet(env, player, species_id="shelter_dog",
                             name="Rex", rng=_random.Random(seed))
            span2 = ensure_pets(env)["entries"][pet2]["lifespan_years"]
            self.assertEqual(span1, span2, seed)
            self.assertTrue(10 <= span1 <= 15, seed)
            # reload: the stored lifespan survives (never re-drawn)
            svc._save(env)
            env2 = load_env(svc, st)
            self.assertEqual(
                ensure_pets(env2)["entries"][pet1]["lifespan_years"],
                span1, seed)
            # rehome is always legal
            rehome_pet(env2, env2["player"], pet2)
            self.assertNotIn(pet2, ensure_pets(env2)["entries"], seed)

    def test_yearly_care_leg_ageing_and_rainbow_day(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=50000)
            player = env["player"]
            acquire_home(env, player, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding="cash")
            player.money = 5000
            env["balances"][player.person_id] = 5000
            pet = adopt_pet(env, player, species_id="shelter_dog",
                            name="Biscuit")
            entry = ensure_pets(env)["entries"][pet]
            entry["lifespan_years"] = 2  # force a quick rainbow day
            result = run_finance(svc, env)
            leg = next(e for e in result["money_entries"]
                       if e["occurrence_id"] == f"fin:pet:{pet}:t_000001")
            self.assertEqual(leg["amount"], -650, seed)  # x1.0 city
            self.assertEqual(entry["age_years"], 1, seed)
            self.assertEqual(entry["status"], "alive", seed)
            env["turn"]["turn_id"] = "t_000002"
            result = run_finance(svc, env)
            self.assertEqual(entry["status"], "deceased", seed)
            self.assertEqual(entry["age_years"], 2, seed)
            # ruling 10: a quiet journal moment, never a popup — the
            # phase returns events (journal lines), no pendings
            self.assertIsNone(result["pending_decision"], seed)
            self.assertTrue(any("Biscuit" in e.get("text", "")
                                for e in result["events"]), seed)
            # the deceased record stays visible in the projection with
            # the frozen 'deceased' status (D pet_end); care legs stop
            result = run_finance(svc, env)
            self.assertEqual([e for e in result["money_entries"]
                              if f"fin:pet:{pet}:" in
                              e["occurrence_id"]], [], seed)
            svc._save(env)
            env3 = load_env(svc, st)
            views = places_proj.places_views(env3)
            self.assertEqual(len(views["pets"]), 1, seed)
            self.assertEqual(views["pets"][0]["pet_id"], pet, seed)
            self.assertEqual(views["pets"][0]["status"], "deceased",
                             seed)

    def test_pet_survives_succession(self):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            parent = env["player"]
            acquire_home(env, parent, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding="cash")
            pet = adopt_pet(env, parent, species_id="shelter_dog",
                            name="Biscuit")
            child = Child("Bo", "Lee", Gender.Male, 50, 50)
            child.age = 12
            child.person_id = f"p_heir_m7_{seed}"
            parent.children.append(child)
            parent.relations.append(child)
            graph.add_parentage(env["graph"], child, parent,
                                "biological", "recorded")
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            svc.command(st["game_id"], st["revision"], f"m7s-{seed}",
                        "continue_as", {"target_id": child.person_id})
            env2 = load_env(svc, st)
            self.assertEqual(
                ensure_pets(env2)["entries"][pet]["owner_id"],
                child.person_id, seed)


class LicenceCase(unittest.TestCase):
    def test_stage_order_attempt_caps_and_projection(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=16)
            player = env["player"]
            # practical before learner: typed 409
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "practical", passed=True)
            # theory below min age (15): 409
            player.age = 15
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "theory", passed=False)
            player.age = 16
            record_licence_attempt(env, player, "driving", "theory",
                                   passed=True)
            self.assertTrue(licence_stage(env, player, "driving",
                                          level="learner"), seed)
            # full test below full_min_age
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "practical", passed=True)
            player.age = 17
            record_licence_attempt(env, player, "driving", "practical",
                                   passed=False)
            record_licence_attempt(env, player, "driving", "practical",
                                   passed=False)
            # attempts_per_year (2) exhausted: typed 409, next year's
            # key is fresh
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "practical", passed=False)
            env["turn"]["turn_id"] = "t_000002"
            record_licence_attempt(env, player, "driving", "practical",
                                   passed=True)
            self.assertTrue(licence_stage(env, player, "driving",
                                          level="full"), seed)
            entry = next(e for e in
                         ensure_licences(env)["entries"].values()
                         if e.get("owner_id") == player.person_id)
            self.assertEqual(entry["country_issued"], "Australia",
                             seed)
            views = places_proj.places_views(env)
            row = next(l for l in views["licences"]
                       if l["licence_id"] == "driving")
            self.assertEqual(row["stage"], "full", seed)
            self.assertEqual(row["attempts_used_this_year"],
                             {"theory": 0, "practical": 1}, seed)
            self.assertEqual(row["country_issued"], "Australia", seed)


class CodexM7Case(unittest.TestCase):
    """Codex M7 review: #1 licences are PER PERSON (a successor never
    inherits the deceased's licence — each life earns their own); #2
    the adult (18+) move gate lives INSIDE the applier with a pure
    eligibility probe C can reuse."""

    def _succeed(self, svc, env, st, heir_age):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        parent = env["player"]
        child = Child("Bo", "Lee", Gender.Male, 50, 50)
        child.age = heir_age
        child.person_id = f"p_heir_cx_{heir_age}_{heir_age}"
        parent.children.append(child)
        parent.relations.append(child)
        kind = "biological" if parent.age > heir_age else "adoptive"
        graph.add_parentage(env["graph"], child, parent, kind,
                            "recorded")
        env["status"] = "dead"
        env["dead_ids"].append(parent.person_id)
        svc._save(env)
        st = svc.command(env["game_id"], st["revision"],
                         f"cx-{heir_age}", "continue_as",
                         {"target_id": child.person_id})
        return st, svc._load(env["game_id"]), child.person_id

    def test_licences_are_per_person_across_succession(self):
        """Codex #1: parent's full licence must NOT become the heir's;
        an adult heir earns their own, and it survives reload."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            parent = env["player"]
            record_licence_attempt(env, parent, "driving", "theory",
                                   passed=True)
            record_licence_attempt(env, parent, "driving", "practical",
                                   passed=True)
            self.assertTrue(licence_stage(env, parent, "driving",
                                          level="full"), seed)
            st, env, heir_id = self._succeed(svc, env, st, 18)
            # the heir has NO licence: the projection is scoped by owner
            views = places_proj.places_views(env)
            self.assertEqual(views["licences"], [], seed)
            self.assertFalse(licence_stage(env, env["player"],
                                           "driving", level="full"),
                             seed)
            # the parent's record still exists, owned by the parent
            owners = {e["owner_id"] for e in
                      ensure_licences(env)["entries"].values()}
            self.assertIn(parent.person_id, owners, seed)
            # the adult heir earns their OWN licence after reload
            svc._save(env)
            env = load_env(svc, st)
            heir = env["player"]
            heir.age = 18
            record_licence_attempt(env, heir, "driving", "theory",
                                   passed=True)
            self.assertTrue(licence_stage(env, heir, "driving",
                                          level="learner"), seed)
            entry = next(e for e in
                         ensure_licences(env)["entries"].values()
                         if e.get("owner_id") == heir_id)
            self.assertEqual(entry["licence_id"], "driving", seed)
            svc._save(env)
            env = load_env(svc, st)
            self.assertTrue(licence_stage(env, env["player"],
                                          "driving", level="learner"),
                            seed)
            views = places_proj.places_views(env)
            self.assertEqual(len(views["licences"]), 1, seed)
            self.assertEqual(views["licences"][0]["stage"], "learner",
                             seed)

    def test_move_gate_17_vs_18_and_pure_probe(self):
        """Codex #2: minors cannot self-move (typed 409 inside the
        applier), adults can; move_eligibility is pure (no mutation)
        with the verbatim reason C advertises."""
        from src.game.service import GameError
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=50000, age=17)
            player = env["player"]
            resolve_residence(env)
            ok, reason = move_eligibility(env, player, MOVE_CITY)
            self.assertFalse(ok, seed)
            self.assertIn("18", reason, seed)
            with self.assertRaises(PermissionError):
                move_residence(env, player, city_id=MOVE_CITY)
            self.assertEqual(ensure_places(env)["residence"]["city_id"],
                             HOME_CITY, seed)  # no mutation
            # the real command agrees
            svc._save(env)
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], st["revision"],
                            f"cxm-{seed}", "move_city",
                            {"city_id": MOVE_CITY})
            self.assertEqual(ctx.exception.status, 409, seed)
            # at 18 the probe passes and the move goes through
            env = load_env(svc, st)
            env["player"].age = 18
            ok, reason = move_eligibility(env, env["player"],
                                          MOVE_CITY)
            self.assertTrue(ok, seed)
            self.assertIsNone(reason, seed)
            res = move_residence(env, env["player"], city_id=MOVE_CITY)
            self.assertEqual(res["city_id"], MOVE_CITY, seed)


class RealCommandCase(unittest.TestCase):
    """D's journey FAILs, probe-verified through the REAL commands."""

    def test_real_move_city_closes_the_job(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            employ(env, player, "app_electrician")
            self.assertTrue(player.has_job, seed)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"mv-{seed}", "move_city",
                             {"city_id": MOVE_CITY})
            self.assertFalse(st["work"]["employed"], seed)
            self.assertEqual(st["work"]["salary"], 0, seed)
            env = load_env(svc, st)
            self.assertFalse(env["player"].has_job, seed)
            self.assertNotIn(player.person_id,
                             env["careers"]["assignments"], seed)
            past = env["careers"]["past_assignments"][player.person_id]
            self.assertEqual(past[-1]["status"], "moved", seed)
            self.assertEqual(env["places"]["residence"]["city_id"],
                             MOVE_CITY, seed)

    def test_real_adopt_pet_stores_lifespan_on_entity(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=20000)
            player = env["player"]
            acquire_home(env, player, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding={"mortgage": {
                             "principal": 32000, "annual_rate_bp": 430,
                             "term_years": 25, "payment_per_year": 2200}})
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"ad-{seed}", "adopt_pet",
                             {"species_id": "shelter_dog",
                              "name": "Biscuit"})
            self.assertEqual(len(st["pets"]), 1, seed)
            env = load_env(svc, st)
            pet = next(iter(ensure_pets(env)["entries"].values()))
            self.assertIn("lifespan_years", pet, seed)
            self.assertTrue(10 <= pet["lifespan_years"] <= 15, seed)
            # reload changes nothing
            self.assertEqual(
                ensure_pets(load_env(svc, st))["entries"][
                    pet["pet_id"]]["lifespan_years"],
                pet["lifespan_years"], seed)


class LegacyEmploymentCase(unittest.TestCase):
    """D move_gate: LEGACY employment (has_job/salary with no M3
    assignment) must not survive a move either (ruling 8)."""

    def test_legacy_employment_does_not_survive_a_move(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            # legacy/scenario employment: flags set, NO assignment
            player.has_job = True
            player.salary = 38000
            player.job_hours = 38
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"lg-{seed}", "move_city",
                             {"city_id": MOVE_CITY})
            self.assertFalse(st["work"]["employed"], seed)
            self.assertEqual(st["work"]["salary"], 0, seed)
            env = load_env(svc, st)
            self.assertFalse(env["player"].has_job, seed)
            self.assertEqual(env["player"].salary, 0, seed)
            self.assertNotIn(player.person_id,
                             env["careers"]["assignments"], seed)

    def test_retiree_pension_survives_a_move(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=70)
            player = env["player"]
            player.has_job = False
            player.salary = 12000   # pension
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"rt-{seed}", "move_city",
                             {"city_id": MOVE_CITY})
            self.assertFalse(st["work"]["employed"], seed)
            self.assertTrue(st["work"]["retired"], seed)
            self.assertEqual(st["work"]["pension"], 12000, seed)
            self.assertEqual(st["work"]["salary"], 12000, seed)
            env = load_env(svc, st)
            self.assertEqual(env["player"].salary, 12000, seed)


class CodexM7bCase(unittest.TestCase):
    """Codex M7 #3/#5: #3 recurring costs scale with the CURRENT
    residence city's multiplier (origin country kept separate), via
    one accessor C reuses; #5 the none->learner->full chain is
    enforced before any mutation (a refused repeat is byte-identical
    state)."""

    def test_local_cost_multiplier_tracks_residence(self):
        from src.game.features.places import local_cost_multiplier
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            # creator-country city: multiplier 1.0 (harbour_city)
            self.assertEqual(local_cost_multiplier(env), 1.0, seed)
            move_residence(env, player, city_id=MOVE_CITY)
            mult = local_cost_multiplier(env)
            self.assertAlmostEqual(mult, 0.7, seed)  # old_town
            # origin country is untouched and never consulted
            self.assertEqual(env["country"], "Australia", seed)
            view = places_proj.places_views(env)
            self.assertEqual(view["places"]["residence"]["country"],
                             "Poland", seed)

    def test_finance_recurring_costs_use_residence_multiplier(self):
        from src.game.features.places import (
            local_cost_multiplier, local_price)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=80000)
            player = env["player"]
            home = acquire_home(env, player, home_id="terrace",
                                label="Terrace", tier="mid",
                                price=40000, funding="cash")
            rent_home(env, player, home_id="studio_flat",
                      rent_per_year=3600)
            move_residence(env, player, city_id=MOVE_CITY)
            env["turn"]["turn_id"] = "t_000002"
            result = run_finance(svc, env)
            mult = local_cost_multiplier(env)
            self.assertAlmostEqual(mult, 0.7, seed)
            # NOTE: a rented tenancy ENDS on the move (ruling 8), so
            # rent never recurs abroad by design — the owned-home
            # upkeep leg carries the multiplier (key is age-based)
            upkeep = next(e for e in result["money_entries"]
                          if e["occurrence_id"]
                          == f"fin:upkeep:{home}:{player.age}")
            # kickoff Amendment 1: the ONE authority composes the tier
            # quote (Poland 0.55) with the city multiplier (0.7)
            self.assertEqual(upkeep["amount"],
                             -local_price(env, player, 3600), seed)
            self.assertEqual(upkeep["amount"], -1386, seed)

    def test_licence_stage_chain_refuses_repeats_without_mutation(self):
        """Codex #5: after the theory passes, a repeat theory attempt
        is refused BEFORE any mutation; after the practical passes,
        repeats are refused; a refused call leaves cash/stage/attempts
        byte-identical."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=17)
            player = env["player"]
            record_licence_attempt(env, player, "driving", "theory",
                                   passed=True)
            entry = next(e for e in
                         ensure_licences(env)["entries"].values())
            snapshot = (player.money, entry["stage"],
                        dict(entry["attempts"]))
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "theory", passed=False)
            self.assertEqual((player.money, entry["stage"],
                              dict(entry["attempts"])), snapshot, seed)
            # a FAILED practical consumes the attempt but leaves the
            # stage; repeats of a passed stage are refused
            record_licence_attempt(env, player, "driving", "practical",
                                   passed=False)
            self.assertEqual(entry["stage"], "learner", seed)
            record_licence_attempt(env, player, "driving", "practical",
                                   passed=True)
            self.assertEqual(entry["stage"], "full", seed)
            snapshot = (player.money, entry["stage"],
                        dict(entry["attempts"]))
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "practical", passed=False)
            with self.assertRaises(PermissionError):
                record_licence_attempt(env, player, "driving",
                                       "theory", passed=False)
            self.assertEqual((player.money, entry["stage"],
                              dict(entry["attempts"])), snapshot, seed)


class CodexR1R2Case(unittest.TestCase):
    """Codex re-review: R1 owner-less legacy licence records are
    normalized at LOAD (assigned to the current player, re-keyed,
    stage/counters kept) — never a wildcard, so an underage heir can
    never 'inherit' a licence nobody re-scoped; R2 local_price is the
    single pricing authority (tier quote on the RESIDENCE country x
    city multiplier, origin preserved)."""

    def test_legacy_licence_normalized_at_load_and_succession(self):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        from src.game.features.family_graph import graph
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            parent = env["player"]
            pid = parent.person_id
            # craft the pre-fix shape: keyed by licence id, NO owner
            ensure_licences(env)["entries"] = {"driving": {
                "licence_id": "driving", "stage": "full",
                "country_issued": "Australia", "since_turn": "t_000001",
                "attempts": {"t_000001": {"theory": 1, "practical": 1}}}}
            svc._save(env)
            # LOAD normalizes: re-keyed to owner:licence, owner set,
            # stage/counters kept
            env = load_env(svc, st)
            entries = ensure_licences(env)["entries"]
            self.assertIn(f"{pid}:driving", entries, seed)
            self.assertNotIn("driving", entries, seed)
            self.assertEqual(entries[f"{pid}:driving"]["owner_id"],
                             pid, seed)
            self.assertEqual(entries[f"{pid}:driving"]["stage"], "full",
                             seed)
            self.assertEqual(
                entries[f"{pid}:driving"]["attempts"],
                {"t_000001": {"theory": 1, "practical": 1}}, seed)
            self.assertTrue(licence_stage(env, parent, "driving",
                                          level="full"), seed)
            # reload: stable
            env = load_env(svc, st)
            self.assertTrue(licence_stage(env, env["player"],
                                          "driving", level="full"), seed)
            # succession with NO intermediate attempt: the underage
            # heir must NOT see the licence (no wildcard anywhere)
            child = Child("Bo", "Lee", Gender.Male, 50, 50)
            child.age = 12
            child.person_id = f"p_heir_r1_{seed}"
            env["player"].children.append(child)
            env["player"].relations.append(child)
            graph.add_parentage(env["graph"], child, env["player"],
                                "biological", "recorded")
            env["status"] = "dead"
            env["dead_ids"].append(pid)
            svc._save(env)
            svc.command(st["game_id"], st["revision"], f"r1-{seed}",
                        "continue_as", {"target_id": child.person_id})
            env = load_env(svc, st)
            self.assertFalse(licence_stage(env, env["player"],
                                           "driving", level="full"),
                             seed)
            self.assertFalse(licence_stage(env, env["player"],
                                           "driving"), seed)
            views = places_proj.places_views(env)
            self.assertEqual(views["licences"], [], seed)
            # the deceased's record is intact under their own id
            owners = {e["owner_id"] for e in
                      ensure_licences(env)["entries"].values()}
            self.assertEqual(owners, {pid}, seed)

    def test_full_stage_refusal_is_honest_and_mutation_free(self):
        """D practical_full (seed 7101): once the practical PASSES,
        further practical attempts must refuse with the TRUE reason
        ('you already hold a full licence') — not 'must hold a learner
        first' — before any mutation, mid-loop."""
        from src.game.service import GameError
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=18, money=5000)
            gid = st["game_id"]
            svc._save(env)
            st = svc.command(gid, st["revision"], f"pf-t{seed}",
                             "licence_test",
                             {"licence_id": "driving",
                              "stage": "theory"})
            self.assertNotIn("_status", st, seed)
            rev = st["revision"]
            # practical attempt 1: real seeded draw (may pass or fail)
            st = svc.command(gid, st["revision"], f"pf-p1-{seed}",
                             "licence_test",
                             {"licence_id": "driving",
                              "stage": "practical"})
            self.assertNotIn("_status", st, seed)
            # whatever happened, a repeat is either an honest
            # full-stage refusal (no mutation) or consumes an attempt;
            # force the full state to pin the exact 7101 shape
            env = load_env(svc, st)
            entry = next(iter(ensure_licences(env)["entries"].values()))
            entry["stage"] = "full"
            svc._save(env)
            st = svc.get_state(gid)
            with self.assertRaises(GameError) as ctx:
                svc.command(gid, st["revision"], f"pf-p2-{seed}",
                            "licence_test",
                            {"licence_id": "driving",
                             "stage": "practical"})
            self.assertEqual(ctx.exception.status, 409, seed)
            self.assertIn("full licence", ctx.exception.message, seed)
            # byte-identical state after the refusal
            env = load_env(svc, st)
            entry = next(iter(ensure_licences(env)["entries"].values()))
            self.assertEqual(entry["stage"], "full", seed)
            self.assertEqual(player_money(env), 5000 - 40 - 80,
                             seed)

    def test_local_price_single_authority(self):
        from src.game.features.places import local_price
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            # home city (Australia, high tier x1.0, city x1.0): base
            self.assertEqual(local_price(env, player, 1000), 1000,
                             seed)
            # move to old_town (Poland, medium tier 0.55, city x0.7):
            # round(round(1000*0.55)*0.7) = 385
            move_residence(env, player, city_id=MOVE_CITY)
            self.assertEqual(local_price(env, player, 1000), 385,
                             seed)
            # the ORIGIN country is preserved and never consulted
            self.assertEqual(env["country"], "Australia", seed)
            with self.assertRaises(ValueError):
                local_price(env, player, -5)


class PhaseOrderCase(unittest.TestCase):
    def test_m7_events_slot_and_full_year(self):
        from src.game import coordinator
        order = coordinator.PHASE_ORDER
        self.assertEqual(order.index("m7_events"),
                         order.index("m6_outcomes") + 1)
        self.assertLess(order.index("m7_events"),
                        order.index("family_events"))
        svc = make_service()
        st = new_game(svc, SEEDS[0])
        env = load_env(svc, st)
        env["player"].age = 20
        env["player"].money = 20000
        env["balances"][env["player"].person_id] = 20000
        acquire_home(env, env["player"], home_id="terrace",
                     label="Terrace", tier="mid", price=40000,
                     funding={"mortgage": {
                         "principal": 32000, "annual_rate_bp": 430,
                         "term_years": 25, "payment_per_year": 2200}})
        adopt_pet(env, env["player"], species_id="shelter_dog",
                  name="Biscuit")
        svc._save(env)
        st = svc.command(st["game_id"], st["revision"], "m7-y1",
                         "age_up", {})
        guard = 0
        while st.get("pending_decision") and guard < 25:
            d = st["pending_decision"]
            opt = next(o for o in d["options"] if o.get("enabled", True))
            st = svc.command(st["game_id"], st["revision"],
                             f"m7-d{guard}", "resolve_decision",
                             {"decision_id": d["id"],
                              "option_id": opt["id"]})
            guard += 1
        self.assertEqual(len(st["pets"]), 1, SEEDS[0])
        self.assertEqual(st["pets"][0]["name"], "Biscuit", SEEDS[0])
        self.assertIn(st["pets"][0]["status"],
                      ("healthy", "getting_on", "newly_adopted"),
                      SEEDS[0])


if __name__ == "__main__":
    unittest.main()
