"""M12 Batch-1 royalty identity/title/entry tests (Kimi A, 2026-12-19).

Contract: docs/collab/M12/01-contracts-A.md (FROZEN v1) +
claude-stage1-rulings.md (items 1-15). Real GameService, Person/Parent/
Child objects, canonical graph edges and public marriage/divorce
commands; no mocks of the authority under test.

Run: TMPDIR=~/.lifesim-tmp .venv/bin/python -m pytest tests/test_game_m12_royalty.py
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameError, GameService  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.child import Child  # noqa: E402
from src.people.classes.parent import Parent  # noqa: E402
from src.people.classes.partner import Partner  # noqa: E402
from src.game.features.family_graph import graph as graph_mod  # noqa: E402
from src.game.features.family_graph import transitions  # noqa: E402
from src.game.features.royalty import (  # noqa: E402
    APPROVAL_START, ALLOWANCE_BY_OFFICE, assert_title_uniqueness,
    designation_candidates, effective_successor, ensure_royalty,
    membership, new_royalty_state, next_occurrence, reconcile_membership,
    succession_order)
from src.game.features.royalty import authority as auth  # noqa: E402


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_royal(svc, seed, request="royal-1", kingdom="aldenreach"):
    return svc.new_game({
        "first_name": "Mira", "last_name": "Vaelen", "gender": "female",
        "country": "Norway", "seed": seed,
        "royal_origin": {"kingdom_id": kingdom}}, request)


def recognition():
    return {"status": "recognized", "jurisdiction_id": "jur-neutral-default",
            "law_version": 1, "basis": "ceremony"}


def make_person(cls, first, last, age, gender=Gender.Female, **kw):
    if cls is Parent:
        p = Parent(last, age, gender)
    elif cls is Child:
        p = Child(first, last, gender, 50, 50)
        p.age = age
        p.mother = kw.get("mother")
        p.father = kw.get("father")
        if kw.get("adopted"):
            p.adopted = True
    elif cls is Partner:
        p = Partner(age, gender, 50, 50, 50, 0)
    else:
        p = cls(first, last, age, gender)
    p.firstname = first
    p.lastname = last
    p.update_name()
    return p


def build_dynasty(svc, seed):
    """Fixture F0 on real Person objects: sovereign founder K0 + consort P;
    children A (order 0), B (order 1), adopted C (order 2); A's child A1;
    A1's child A1a (age 10)."""
    st = svc.new_game({"first_name": "A1a", "last_name": "Vaelen",
                       "gender": "female", "country": "Norway", "seed": seed},
                      f"dyn-{seed}")
    env = svc._load(st["game_id"])
    player = env["player"]
    player.age = 10
    k0 = make_person(Parent, "K0", "Vaelen", 58, Gender.Male)
    p_spouse = make_person(Parent, "P", "Vaelen", 55, Gender.Female)
    a = make_person(Child, "A", "Vaelen", 34, Gender.Female,
                    mother=p_spouse, father=k0)
    b = make_person(Child, "B", "Vaelen", 31, Gender.Male,
                    mother=p_spouse, father=k0)
    c = make_person(Child, "C", "Vaelen", 24, Gender.Female,
                    mother=p_spouse, father=k0, adopted=True)
    a1 = make_person(Child, "A1", "Vaelen", 16, Gender.Female,
                     mother=p_spouse, father=a)
    player.mother = a1
    player.father = None
    player.relations = [k0, p_spouse, a, b, c, a1]
    player.parents = {"Father": k0, "Mother": p_spouse}
    env["graph"]["parentage"] = []
    env["graph"]["unions"] = []
    graph_mod.form_union(env["graph"], k0, p_spouse, "marriage",
                         recognition(), turn=0)
    for child, par, role, order in (
            (a, k0, "biological", 0), (a, p_spouse, "biological", 0),
            (b, k0, "biological", 1), (b, p_spouse, "biological", 1),
            (c, k0, "adoptive", 2), (c, p_spouse, "adoptive", 2),
            (a1, a, "biological", 0), (a1, p_spouse, "biological", 0),
            (player, a1, "biological", 0)):
        graph_mod.add_parentage(env["graph"], child, par, role, "birth",
                                confidence="certain", turn=0,
                                birth_order=order)
    st_roy = ensure_royalty(env)
    st_roy["kingdoms"]["aldenreach"] = {
        "kingdom_id": "aldenreach", "house_id": "vaelen",
        "founder_id": k0.person_id, "sovereign_id": k0.person_id,
        "office_generation": 1, "regency": False,
        "regency_cleared_generation": 1, "estate_service": "full",
        "arc_flags": {}, "designation": None,
    }
    for person, route, birthright in (
            (k0, "birth", True), (p_spouse, "marriage", False),
            (a, "birth", True), (b, "birth", True), (c, "birth", True),
            (a1, "birth", True), (player, "birth", True)):
        st_roy["members"][person.person_id] = {
            "person_id": person.person_id, "kingdom_id": "aldenreach",
            "house_id": "vaelen", "entry_route": route,
            "birthright": birthright, "renounced": False, "exiled": False,
            "exiled_at_age": None, "courtesy_style": False,
            "joined_age": person.age, "departed_age": None,
        }
    return st, env, {"k0": k0, "p": p_spouse, "a": a, "b": b, "c": c,
                     "a1": a1, "player": player}


class MigrationAndStateTests(unittest.TestCase):
    def test_ordinary_save_migration_is_empty_without_grants(self):
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({"first_name": "Ord", "last_name": "Common",
                               "gender": "male", "country": "Australia",
                               "seed": seed}, f"ord-{seed}")
            self.assertIsNone(st["royalty"])
            env = svc._load(st["game_id"])
            env.pop("royalty", None)
            svc._save(env)
            reloaded = GameService(svc.save_dir).get_state(st["game_id"])
            self.assertIsNone(reloaded["royalty"])
            env2 = svc._load(st["game_id"])
            self.assertEqual(env2["royalty"], new_royalty_state())
            self.assertEqual(env2["ledger"], [])
            self.assertEqual(succession_order(env2, "aldenreach"), [])
            self.assertIsNone(membership(env2, env2["player"].person_id))
            self.assertEqual(effective_successor(env2, "aldenreach")["basis"],
                             "none")

    def test_undo_safe_occurrence_counter_and_validation(self):
        svc = make_service()
        st, env, _ = build_dynasty(svc, SEEDS[0])
        self.assertEqual(ensure_royalty(env)["next_num"], 1)
        svc._snapshot_for_undo(env)
        self.assertEqual(next_occurrence(env), "m12:op:1")
        self.assertEqual(next_occurrence(env), "m12:op:2")
        self.assertEqual(ensure_royalty(env)["next_num"], 3)
        svc._cmd_undo_year(env)
        self.assertEqual(ensure_royalty(env)["next_num"], 1)
        self.assertEqual(next_occurrence(env), "m12:op:1")
        svc._save(env)
        reloaded = svc._load(st["game_id"])
        self.assertEqual(reloaded["royalty"]["next_num"], 2)
        bad = new_royalty_state()
        bad["next_num"] = 0
        from src.game.features.royalty.state import _validate
        with self.assertRaises(ValueError):
            _validate(bad)
        corrupt = new_royalty_state()
        corrupt["kingdoms"]["aldenreach"] = {
            "kingdom_id": "aldenreach", "house_id": "vaelen",
            "founder_id": "p1", "sovereign_id": "p1", "office_generation": 0,
            "regency": False, "regency_cleared_generation": None,
            "estate_service": "full", "arc_flags": {}, "designation": None,
        }
        with self.assertRaises(ValueError):
            _validate(corrupt)


class FamilyTitleAuthorityTests(unittest.TestCase):
    def test_primogeniture_adoption_and_deceased_branches(self):
        for seed in SEEDS:
            svc = make_service()
            _st, env, p = build_dynasty(svc, seed)
            kid = "aldenreach"
            self.assertEqual(succession_order(env, kid), [
                p["a"].person_id, p["a1"].person_id, p["player"].person_id,
                p["b"].person_id, p["c"].person_id])
            self.assertNotIn(p["p"].person_id, succession_order(env, kid))
            self.assertTrue(assert_title_uniqueness(env))
            # changing current ages never reorders recorded birth_order
            p["c"].age = 45
            p["b"].age = 12
            self.assertEqual(succession_order(env, kid), [
                p["a"].person_id, p["a1"].person_id, p["player"].person_id,
                p["b"].person_id, p["c"].person_id])
            env["dead_ids"].append(p["a"].person_id)
            self.assertEqual(succession_order(env, kid), [
                p["a1"].person_id, p["player"].person_id,
                p["b"].person_id, p["c"].person_id])
            st_roy = ensure_royalty(env)
            st_roy["members"][p["a1"].person_id]["renounced"] = True
            self.assertEqual(succession_order(env, kid), [
                p["player"].person_id, p["b"].person_id, p["c"].person_id])
            st_roy["members"][p["b"].person_id]["exiled"] = True
            self.assertEqual(succession_order(env, kid), [
                p["player"].person_id, p["c"].person_id])

    def test_candidates_and_effective_successor_override_and_fallback(self):
        svc = make_service()
        _st, env, p = build_dynasty(svc, SEEDS[1])
        kid = "aldenreach"
        cands = {c["person_id"]: c for c in designation_candidates(env, kid)}
        self.assertNotIn(p["k0"].person_id, cands)
        self.assertFalse(cands[p["p"].person_id]["eligible"])
        self.assertIn("marriage", cands[p["p"].person_id]["reason"])
        self.assertTrue(cands[p["player"].person_id]["minor"])
        self.assertEqual(cands[p["a"].person_id]["relationship_label"],
                         "Daughter")
        self.assertEqual(cands[p["a1"].person_id]["relationship_label"],
                         "Granddaughter")
        self.assertEqual(cands[p["player"].person_id]["relationship_label"],
                         "Great-granddaughter")

        eff = effective_successor(env, kid)
        self.assertEqual((eff["basis"], eff["person_id"]),
                         ("default", p["a"].person_id))
        kingdom = ensure_royalty(env)["kingdoms"][kid]
        kingdom["designation"] = {
            "sovereign_id": p["k0"].person_id, "office_generation": 1,
            "person_id": p["b"].person_id, "set_occurrence": "m12:op:9",
            "set_age": 58, "audit": [],
        }
        eff = effective_successor(env, kid)
        self.assertEqual((eff["basis"], eff["person_id"]),
                         ("designated", p["b"].person_id))
        # default order stays pure primogeniture alongside the override
        self.assertEqual(succession_order(env, kid)[0], p["a"].person_id)
        # designee becomes ineligible BEFORE succession -> fallback, and
        # the read never archives the designation itself
        env["dead_ids"].append(p["b"].person_id)
        eff = effective_successor(env, kid)
        self.assertEqual((eff["basis"], eff["person_id"]),
                         ("default", p["a"].person_id))
        self.assertEqual(eff["fallback_reason"], "has died")
        self.assertIsNotNone(kingdom["designation"])
        # vacant crown: every claimant dead/renounced/exiled
        for row in ensure_royalty(env)["members"].values():
            if row["birthright"]:
                row["exiled"] = True
        eff = effective_successor(env, kid)
        self.assertEqual(eff["basis"], "none")
        self.assertIsNone(eff["person_id"])
        self.assertFalse(eff["eligible"])
        self.assertIsNone(eff["label"])

    def test_title_uniqueness_rejects_corrupt_or_duplicate_holders(self):
        svc = make_service()
        _st, env, p = build_dynasty(svc, SEEDS[2])
        st_roy = ensure_royalty(env)
        env["dead_ids"].append(p["k0"].person_id)
        with self.assertRaises(ValueError):
            assert_title_uniqueness(env)
        env["dead_ids"].remove(p["k0"].person_id)
        st_roy["kingdoms"]["norvale"] = dict(
            st_roy["kingdoms"]["aldenreach"], kingdom_id="norvale",
            house_id="orveth")
        with self.assertRaises(ValueError):
            assert_title_uniqueness(env)

    def test_birth_order_backfill_is_once_and_deterministic(self):
        svc = make_service()
        st = svc.new_game({"first_name": "B", "last_name": "Kid",
                           "gender": "male", "country": "Australia",
                           "seed": SEEDS[0]}, "backfill-1")
        env = svc._load(st["game_id"])
        env["player"].age = 20
        c1 = make_person(Child, "First", "Kid", 4, Gender.Male)
        c2 = make_person(Child, "Second", "Kid", 2, Gender.Female)
        c1.mother = c2.mother = env["player"].partner
        for c in (c1, c2):
            graph_mod.add_parentage(env["graph"], c, env["player"],
                                    "biological", "birth", turn=0)
        env["graph"]["parentage"].append({
            "child_id": c1.person_id, "parent_id": env["player"].person_id,
            "role": "biological", "source": "birth", "confidence": "assumed"})
        self.assertTrue(graph_mod.backfill_birth_orders(env["graph"]))
        orders = {e["child_id"]: e["birth_order"]
                  for e in env["graph"]["parentage"]
                  if e["parent_id"] == env["player"].person_id}
        self.assertEqual(orders, {c1.person_id: 0, c2.person_id: 1})
        self.assertFalse(graph_mod.backfill_birth_orders(env["graph"]))


class OriginAndRelationshipLifecycleTests(unittest.TestCase):
    def test_creator_origin_retry_and_three_catalogue_kingdoms(self):
        for idx, (kid, city) in enumerate((
                ("aldenreach", "northern_capital"),
                ("norvale", "alpine_town"),
                ("caelmere", "harbour_city"))):
            svc = make_service()
            st = new_royal(svc, SEEDS[idx], f"origin-{kid}", kid)
            roy = st["royalty"]
            self.assertEqual(roy["identity"]["kingdom_id"], kid)
            self.assertFalse(roy["identity"]["is_sovereign"])
            holder = next(p for p in st["people"]
                          if p["id"] == roy["office"]["holder_person_id"])
            self.assertIn(holder["role"], ("mother", "father"))
            self.assertFalse(roy["office"]["vacant"])
            self.assertEqual(roy["effective_successor"]["person_id"],
                             st["player_id"])
            self.assertEqual(roy["succession"]["order"][0]["person_id"],
                             st["player_id"])
            self.assertEqual(roy["allowance"]["amount"], 0)
            self.assertEqual(st["finances"]["ledger"], [])
            self.assertEqual(st["places"]["residence"]["city_id"], city)
            env = svc._load(st["game_id"])
            people_count = len(st["people"])
            retry = new_royal(svc, SEEDS[idx], f"origin-{kid}", kid)
            self.assertEqual(retry, st)
            self.assertEqual(len(retry["people"]), people_count)
            self.assertEqual(len(env["graph"]["unions"]), 1)
            self.assertEqual(len(env["graph"]["parentage"]), 2)
            self.assertTrue(assert_title_uniqueness(env))
            # sovereign + consort + player start at the ratified approval
            from src.game.features.royalty import APPROVAL_START
            for pid in env["royalty"]["members"]:
                self.assertEqual(env["royalty"]["lives"][pid]["approval"],
                                 APPROVAL_START)

    def test_invalid_origin_payloads_are_typed_400(self):
        svc = make_service()
        for i, bad in enumerate((
                {"kingdom_id": "atlantis"},
                {"kingdom_id": ""},
                {"kingdom_id": 7},
                {"kingdom_id": "aldenreach", "sovereign": True},
                "aldenreach")):
            with self.assertRaises(GameError) as ctx:
                svc.new_game({
                    "first_name": "Bad", "last_name": "Origin",
                    "gender": "male", "country": "Norway", "seed": 5,
                    "royal_origin": bad}, f"bad-{i}")
            self.assertEqual(ctx.exception.code, "invalid_input")

    def test_public_marriage_consent_and_divorce_revoke_consort_only(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_royal(svc, seed, f"mar-{seed}")
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 24
            player.money = 50000
            env["balances"][player.person_id] = 50000
            # sovereign parent ages with the fixture so adult checks hold
            commoner = make_person(Partner, "Alex", "Common", 26, Gender.Male)
            commoner.status = 1  # engaged
            commoner.relationship = 90
            commoner.years_together = 5
            player.partner = commoner
            player.relations.append(commoner)
            svc._save(env)

            planned = svc.command(st["game_id"], env["revision"], "plan-1",
                                  "plan_wedding", {})
            pending = planned["pending_decision"]
            self.assertEqual(pending["kind"], "wedding_plan")
            venue_opt = next(o for o in pending["options"]
                             if o["id"].startswith("venue:") and o["enabled"])
            married = svc.command(
                st["game_id"], planned["revision"], "wed-1",
                "resolve_decision",
                {"decision_id": pending["id"], "option_id": venue_opt["id"]})
            env = svc._load(st["game_id"])
            cm = membership(env, commoner.person_id)
            self.assertEqual(cm["office"], "consort")
            self.assertFalse(cm["birthright"])
            self.assertNotIn(commoner.person_id,
                             succession_order(env, "aldenreach"))
            self.assertIn(commoner.person_id,
                          [r["person_id"] for r in
                           married["royalty"]["succession"]["excluded"]])

            divorced = svc.command(st["game_id"], married["revision"],
                                   "div-1", "divorce", {})
            env = svc._load(st["game_id"])
            cm = membership(env, commoner.person_id)
            self.assertIsNone(cm["office"])
            self.assertTrue(cm["courtesy_style"])
            self.assertEqual(cm["membership_label"],
                             "Former consort (no active office)")
            self.assertEqual(succession_order(env, "aldenreach"),
                             [player.person_id])
            self.assertTrue(assert_title_uniqueness(env))
            self.assertIsNotNone(divorced["royalty"])

    def test_union_op_marriage_in_widowhood_and_cross_house_birthright(self):
        svc = make_service()
        st = new_royal(svc, SEEDS[0], "widow-1")
        env = svc._load(st["game_id"])
        player = env["player"]
        player.age = 25
        # independent royal birthright in a second kingdom is never
        # overwritten by marrying the Aldenreach heir
        st_roy = ensure_royalty(env)
        npc_royal = make_person(Parent, "Soren", "Orveth", 28, Gender.Male)
        player.relations.append(npc_royal)
        st_roy["kingdoms"]["norvale"] = {
            "kingdom_id": "norvale", "house_id": "orveth",
            "founder_id": npc_royal.person_id,
            "sovereign_id": npc_royal.person_id, "office_generation": 1,
            "regency": False, "regency_cleared_generation": 1,
            "estate_service": "full", "arc_flags": {}, "designation": None,
        }
        st_roy["members"][npc_royal.person_id] = {
            "person_id": npc_royal.person_id, "kingdom_id": "norvale",
            "house_id": "orveth", "entry_route": "birth", "birthright": True,
            "renounced": False, "exiled": False, "exiled_at_age": None,
            "courtesy_style": False, "joined_age": 28, "departed_age": None,
        }
        transitions.form_union_op(env, player.person_id,
                                  npc_royal.person_id, "marriage",
                                  recognition(), turn=1)
        self.assertTrue(auth._is_active_consort(env, player.person_id,
                                               "norvale"))
        self.assertEqual(membership(env, player.person_id)["kingdom_id"],
                         "aldenreach")
        self.assertTrue(membership(env, player.person_id)["birthright"])
        self.assertEqual(membership(env, npc_royal.person_id)["kingdom_id"],
                         "norvale")
        self.assertNotIn(npc_royal.person_id,
                         succession_order(env, "aldenreach"))
        # royal NPC dies -> surviving spouse loses active consort office
        svc._apply_event_death(env, {"person_id": npc_royal.person_id})
        self.assertFalse(auth._is_active_consort(env, player.person_id,
                                                "norvale"))
        nm = membership(env, npc_royal.person_id)
        self.assertIsNone(nm["office"])
        self.assertEqual(membership(env, player.person_id)["kingdom_id"],
                         "aldenreach")

    def test_newborn_and_adopted_children_stamp_parentage_ordinals(self):
        svc = make_service()
        st = new_royal(svc, SEEDS[0], "kids-1")
        env = svc._load(st["game_id"])
        player = env["player"]
        player.age = 22
        mother = (player if player.gender == Gender.Female
                  else player.parents["Mother"])
        c1 = make_person(Child, "Elder", player.lastname, 0, Gender.Female,
                         mother=mother)
        c2 = make_person(Child, "Younger", player.lastname, 0, Gender.Male,
                         mother=mother)
        c3 = make_person(Child, "Adopted", player.lastname, 3, Gender.Female,
                         mother=mother, adopted=True)
        for child in (c1, c2, c3):
            graph_mod.ensure_child_parentage(env, child, turn=1)
            self.assertTrue(graph_mod.ensure_child_parentage(env, child)
                            is False)
        orders = [e["birth_order"] for e in env["graph"]["parentage"]
                  if e["parent_id"] == player.person_id]
        self.assertEqual(orders, [0, 1, 2])
        roles = [e["role"] for e in env["graph"]["parentage"]
                 if e["child_id"] == c3.person_id]
        self.assertEqual(roles, ["adoptive"])


class Batch1FollowUpTests(unittest.TestCase):
    def test_encounter_to_public_marriage_in_and_undo_cooldown(self):
        from src.game.features.royalty import (
            designate_heir, eligibility, visit_household)
        from src.game.features.royalty.eligibility import (
            ADULT_VISIT_REASON, VISIT_COOLDOWN_REASON)
        self.assertIsNotNone(designate_heir)
        self.assertIsNotNone(visit_household)
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Ada", "last_name": "Lee", "gender": "female",
                "country": "Australia", "seed": seed}, f"enc-{seed}")
            env0 = svc._load(st["game_id"])
            env0["player"].age = 22
            svc._save(env0)
            st = svc.get_state(st["game_id"])
            visit_specs = [a for a in st["available_actions"]
                           if a.get("id") == "royal_household_visit"]
            self.assertEqual(len(visit_specs), 3)
            self.assertTrue(all(s["enabled"] for s in visit_specs))
            self.assertEqual(eligibility(
                env0, env0["player"], "royal_household_visit",
                {"kingdom_id": "unknown-k"})["enabled"], False)
            with self.assertRaises(ValueError):
                eligibility(env0, env0["player"], "royal_unknown", {})

            svc._snapshot_for_undo(env0)
            svc._save(env0)
            visited = svc.command(st["game_id"], env0["revision"],
                                  "visit-a", "royal_household_visit",
                                  {"kingdom_id": "aldenreach"})
            env1 = svc._load(st["game_id"])
            life = env1["royalty"]["lives"][env1["player"].person_id]
            npc_pid = life["introduced_npc_ids"][0]
            self.assertEqual(life["encounter_age"], 22)
            self.assertEqual(env1["ledger"], [])
            self.assertEqual(len(visited["finances"]["ledger"]), 0)
            self.assertIsNone(visited["royalty"])
            detail = svc.get_person_view(st["game_id"], npc_pid)
            self.assertEqual(detail["id"], npc_pid)
            # undo restores the pre-visit cooldown + introduced list
            undone = svc.command(st["game_id"], visited["revision"],
                                 "undo-enc", "undo_year", {})
            env_u = svc._load(st["game_id"])
            restored_life = env_u["royalty"]["lives"].get(
                env_u["player"].person_id) or {}
            self.assertEqual(restored_life.get("introduced_npc_ids", []), [])
            self.assertIsNone(restored_life.get("encounter_age"))
            self.assertIsNotNone(undone)

            # minor gate: spec reason == dispatch reason, zero mutation
            env_m = svc._load(st["game_id"])
            env_m["player"].age = 17
            svc._save(env_m)
            minor_st = svc.get_state(st["game_id"])
            m_spec = next(a for a in minor_st["available_actions"]
                          if a.get("id") == "royal_household_visit")
            self.assertFalse(m_spec["enabled"])
            self.assertEqual(m_spec["reason"], ADULT_VISIT_REASON)
            with self.assertRaises(GameError) as mctx:
                svc.command(st["game_id"], minor_st["revision"], "visit-min",
                            "royal_household_visit", {"kingdom_id": "norvale"})
            self.assertEqual((mctx.exception.code, mctx.exception.status),
                             ("not_allowed", 409))
            self.assertEqual(mctx.exception.message, ADULT_VISIT_REASON)
            env_m["player"].age = 22
            svc._save(env_m)

            # marry the encountered adult royal through public wedding
            env2 = svc._load(st["game_id"])
            visited = svc.command(st["game_id"], env2["revision"],
                                  "visit-b", "royal_household_visit",
                                  {"kingdom_id": "aldenreach"})
            env2 = svc._load(st["game_id"])
            # undo restored the gameplay RNG stream (same seeded NPC
            # traits); person_id is the documented uuid4 identity exception
            npc_pid = env2["royalty"]["lives"][env2["player"]
                       .person_id]["introduced_npc_ids"][0]
            rev_after_visit = visited["revision"]
            with self.assertRaises(GameError) as cctx:
                svc.command(st["game_id"], rev_after_visit, "visit-c",
                            "royal_household_visit", {"kingdom_id": "norvale"})
            self.assertEqual(cctx.exception.status, 409)
            self.assertEqual(cctx.exception.message, VISIT_COOLDOWN_REASON)

            npc = next(p for p in env2["social_people"]
                       if p.person_id == npc_pid)
            self.assertGreaterEqual(npc.age, 18)
            env2["player"].money = 60000
            env2["balances"][env2["player"].person_id] = 60000
            npc.status = 1
            npc.relationship = 92
            env2["player"].partner = npc
            env2["player"].relations.append(npc)
            svc._save(env2)
            planned = svc.command(st["game_id"], env2["revision"],
                                  "plan-enc", "plan_wedding", {})
            pend = planned["pending_decision"]
            opt = next(o for o in pend["options"]
                       if o["id"].startswith("venue:") and o["enabled"])
            married = svc.command(
                st["game_id"], planned["revision"], "wed-enc",
                "resolve_decision",
                {"decision_id": pend["id"], "option_id": opt["id"]})
            env3 = svc._load(st["game_id"])
            mm = membership(env3, env3["player"].person_id)
            self.assertEqual((mm["office"], mm["entry_route"]),
                             ("consort", "marriage"))
            self.assertEqual(mm["kingdom_id"], "aldenreach")
            self.assertFalse(mm["birthright"])
            self.assertIsNotNone(married["royalty"])

    def test_designation_command_matrix_and_stale_office_recheck(self):
        from src.game.features.royalty import (
            designate_heir, eligibility)
        from src.game.features.royalty.eligibility import ADULT_DESIGNATE_REASON
        for seed in SEEDS:
            svc = make_service()
            st = new_royal(svc, seed, f"cmd-des-{seed}")
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 30
            founder = next(p for p in (player.parents.get("Mother"),
                                       player.parents.get("Father"))
                           if p.person_id == ensure_royalty(env)
                           ["kingdoms"]["aldenreach"]["founder_id"])
            sibling = make_person(Parent, "Rian", player.lastname, 27,
                                  Gender.Male)
            niece = make_person(Child, "Lio", player.lastname, 10,
                                Gender.Male, father=sibling)
            player.relations.extend([sibling, niece])
            graph_mod.add_parentage(env["graph"], sibling, founder,
                                    "biological", "birth", turn=0,
                                    birth_order=1)
            graph_mod.add_parentage(env["graph"], niece, sibling,
                                    "biological", "birth", turn=0,
                                    birth_order=0)
            ensure_royalty(env)["kingdoms"]["aldenreach"]["sovereign_id"] = \
                player.person_id
            for kin in (sibling, niece):
                ensure_royalty(env)["members"][kin.person_id] = {
                    "person_id": kin.person_id, "kingdom_id": "aldenreach",
                    "house_id": "vaelen", "entry_route": "birth",
                    "birthright": True, "renounced": False, "exiled": False,
                    "exiled_at_age": None, "courtesy_style": False,
                    "joined_age": kin.age, "departed_age": None,
                }
            svc._save(env)
            consort_pid = next(
                pid for pid, row in ensure_royalty(env)["members"].items()
                if not row["birthright"])

            def call_des(req, payload, rev):
                return svc.command(st["game_id"], rev, req,
                                   "royal_designate_heir", payload)

            rev0 = svc.get_state(st["game_id"])["revision"]
            for i, bad_payload, expected in (
                    ("m1", {"person_id": sibling.person_id}, 400),
                    ("m2", {"person_id": sibling.person_id, "confirmed": 1}, 400),
                    ("m3", {"person_id": sibling.person_id, "confirmed": False}, 409),
                    ("m4", {"person_id": "p_missing", "confirmed": True}, 404),
                    ("m5", {"person_id": consort_pid, "confirmed": True}, 409)):
                with self.assertRaises(GameError) as ctx:
                    call_des(f"{bad_payload and i}-{seed}", bad_payload, rev0)
                self.assertEqual(ctx.exception.status, expected)
            self.assertEqual(svc.get_state(st["game_id"])["revision"], rev0)
            with self.assertRaises(ValueError):
                designate_heir(env, player, person_id=sibling.person_id,
                               confirmed=1)
            with self.assertRaises(PermissionError):
                designate_heir(env, player, person_id=sibling.person_id,
                               confirmed=False)
            self.assertIsNone(effective_successor(env, "aldenreach")[
                "fallback_reason"])

            # set -> idempotent re-set -> change to minor niece
            set_res = call_des(f"set-{seed}", {
                "person_id": sibling.person_id, "confirmed": True}, rev0)
            env = svc._load(st["game_id"])
            eff = effective_successor(env, "aldenreach")
            self.assertEqual((eff["basis"], eff["person_id"]),
                             ("designated", sibling.person_id))
            self.assertEqual(set_res["finances"]["ledger"], [])
            again = designate_heir(env, player, person_id=sibling.person_id,
                                   confirmed=True, occurrence="ev-des-1")
            self.assertFalse(again["changed"])
            changed = designate_heir(env, player, person_id=niece.person_id,
                                     confirmed=True, occurrence="ev-des-2")
            self.assertTrue(changed["changed"])
            self.assertEqual(len(changed["designation"]["audit"]), 2)
            self.assertEqual(effective_successor(env, "aldenreach")[
                "person_id"], niece.person_id)
            # eligibility on unconfirmed dispatch vs capability probe
            self.assertFalse(eligibility(env, player, "royal_designate_heir",
                                         {"person_id": sibling.person_id,
                                          "confirmed": False})["enabled"])
            self.assertTrue(eligibility(env, player, "royal_designate_heir",
                                        {"person_id": sibling.person_id,
                                         "confirmed": True})["enabled"])

            # stale former sovereign recheck refuses before mutation
            env["royalty"]["kingdoms"]["aldenreach"]["sovereign_id"] = \
                sibling.person_id
            svc._save(env)
            rev_stale = svc.get_state(st["game_id"])["revision"]
            with self.assertRaises(GameError) as sctx:
                call_des(f"stale-{seed}", {
                    "person_id": sibling.person_id, "confirmed": True},
                    rev_stale)
            self.assertEqual(sctx.exception.status, 409)
            # restore reign + revoke via explicit null -> default order
            env["royalty"]["kingdoms"]["aldenreach"]["sovereign_id"] = \
                player.person_id
            svc._save(env)
            rev_r = svc.get_state(st["game_id"])["revision"]
            revoked = call_des(f"rev-{seed}", {
                "person_id": None, "confirmed": True}, rev_r)
            self.assertIsNone(revoked["royalty"]["designation"]["person_id"])
            self.assertEqual(revoked["royalty"]["effective_successor"]["basis"],
                             "default")
            # minor/regency sovereign refused with the shared reason
            env = svc._load(st["game_id"])
            player.age = 15
            env["royalty"]["kingdoms"]["aldenreach"]["regency"] = True
            svc._save(env)
            minor_specs = [a for a in svc.get_state(st["game_id"])
                           ["available_actions"]
                           if a.get("id") == "royal_designate_heir"]
            self.assertFalse(any(s["enabled"] for s in minor_specs))
            with self.assertRaises(GameError) as rctx:
                call_des(f"regency-{seed}", {
                    "person_id": sibling.person_id, "confirmed": True},
                    svc.get_state(st["game_id"])["revision"])
            self.assertEqual(rctx.exception.status, 409)
            self.assertEqual(rctx.exception.message, ADULT_DESIGNATE_REASON)


class CodexFixRound1Tests(unittest.TestCase):
    """Public repros from docs/collab/M12/codex-b1-review.md (#1-#3)."""

    def test_p1_public_adoption_and_real_birth_gain_birthright(self):
        from src.game.features.royalty import APPROVAL_START
        for seed in SEEDS:
            svc = make_service()
            st = new_royal(svc, seed, f"p1-adopt-{seed}")
            env = svc._load(st["game_id"])
            player = env["player"]
            player.age = 25
            player.money = 100000
            env["balances"][player.person_id] = 100000
            player.grades = None  # school cleared
            svc._save(env)

            offered = svc.command(st["game_id"], env["revision"], "adopt-1",
                                  "adoption", {})
            pend = offered["pending_decision"]
            self.assertEqual(pend["kind"], "adoption_offer")
            adopted = svc.command(
                st["game_id"], offered["revision"], "adopt-2",
                "resolve_decision",
                {"decision_id": pend["id"], "option_id": "adopt"})
            rename = adopted["pending_decision"]
            self.assertEqual(rename["kind"], "adoption_rename")
            final = svc.command(
                st["game_id"], adopted["revision"], "adopt-3",
                "resolve_decision",
                {"decision_id": rename["id"], "option_id": "keep_name"})
            child_id = final["family"]["children"][0]

            reloaded_svc = GameService(svc.save_dir)
            env_r = reloaded_svc._load(st["game_id"])
            cm = membership(env_r, child_id)
            self.assertIsNotNone(cm)
            self.assertTrue(cm["birthright"])
            self.assertEqual(cm["entry_route"], "birth")
            self.assertEqual(cm["kingdom_id"], "aldenreach")
            self.assertEqual(env_r["royalty"]["lives"][child_id]["approval"],
                             APPROVAL_START)
            adoptive_edges = [e for e in env_r["graph"]["parentage"]
                              if e["child_id"] == child_id]
            self.assertEqual([e["role"] for e in adoptive_edges],
                             ["adoptive"])
            self.assertEqual(adoptive_edges[0]["birth_order"], 0)
            self.assertEqual(succession_order(env_r, "aldenreach"),
                             [player.person_id, child_id])
            cands = {c["person_id"]: c for c in designation_candidates(
                env_r, "aldenreach")}
            self.assertTrue(cands[child_id]["eligible"])
            consort_pid = next(pid for pid, row in env_r["royalty"]
                               ["members"].items() if not row["birthright"])
            self.assertNotIn(consort_pid,
                             succession_order(env_r, "aldenreach"))

            # Real birth path through coordinator family_events_phase
            svc_b = make_service()
            st_b = new_royal(svc_b, seed, f"p1-birth-{seed}")
            env_b = svc_b._load(st_b["game_id"])
            pb = env_b["player"]
            pb.age = 25
            partner = make_person(Partner, "Sam", "Lee", 27, Gender.Male)
            partner.status = 2
            pb.partner = partner
            pb.relations.append(partner)
            pb.is_pregnant = True
            pb.fertility = 150  # guaranteed conception, no miscarriage
            env_b["turn"] = {"cursor": {"phase_id": "family_events",
                                        "item_cursor": 0},
                             "done": {}, "turn_id": "t_birth_1"}
            svc_b._save(env_b)
            bstate = svc_b.command(st_b["game_id"], env_b["revision"],
                                   "birth-age", "age_up", {})
            self.assertEqual(bstate["pending_decision"]["kind"],
                             "baby_naming")
            baby_id = bstate["pending_decision"]["person_ids"][0]
            env_b_r = GameService(svc_b.save_dir)._load(st_b["game_id"])
            bm = membership(env_b_r, baby_id)
            self.assertIsNotNone(bm)
            self.assertTrue(bm["birthright"])
            self.assertEqual(succession_order(env_b_r, "aldenreach"),
                             [pb.person_id, baby_id])

    def test_p2_remarriage_different_kingdom_moves_consort_keeps_history(self):
        from src.game.features.royalty import reconcile_membership  # noqa: F401
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Ada", "last_name": "Lee", "gender": "female",
                "country": "Australia", "seed": seed}, f"p2-rem-{seed}")
            env = svc._load(st["game_id"])
            env["player"].age = 22
            env["player"].money = 200000
            env["balances"][env["player"].person_id] = 200000
            svc._save(env)

            def visit_and_marry(req, kingdom, expected_prev_age):
                cur = svc.get_state(st["game_id"])["revision"]
                svc.command(st["game_id"], cur, f"{req}-v", "royal_household_visit",
                            {"kingdom_id": kingdom})
                e = svc._load(st["game_id"])
                npc_id = e["royalty"]["lives"][e["player"].person_id][
                    "introduced_npc_ids"][-1]
                npc = next(p for p in e["social_people"]
                           if p.person_id == npc_id)
                npc.status = 1
                npc.relationship = 92
                e["player"].partner = npc
                e["player"].relations.append(npc)
                svc._save(e)
                plan = svc.command(st["game_id"], e["revision"], f"{req}-p",
                                   "plan_wedding", {})
                pend = plan["pending_decision"]
                opt = next(o for o in pend["options"]
                           if o["id"].startswith("venue:") and o["enabled"])
                wed = svc.command(
                    st["game_id"], plan["revision"], f"{req}-w",
                    "resolve_decision",
                    {"decision_id": pend["id"], "option_id": opt["id"]})
                return wed, npc_id

            wed1, npc1 = visit_and_marry("alden", "aldenreach", None)
            env = svc._load(st["game_id"])
            self.assertEqual(membership(env, env["player"].person_id)[
                "kingdom_id"], "aldenreach")
            divorced = svc.command(st["game_id"], wed1["revision"], "div-1",
                                   "divorce", {})
            env = svc._load(st["game_id"])
            env["player"].age = 23  # disclosed age advance for cooldown
            svc._save(env)
            wed2, npc2 = visit_and_marry("norv", "norvale", 22)
            self.assertNotEqual(npc1, npc2)

            env_r = GameService(svc.save_dir)._load(st["game_id"])
            cm = membership(env_r, env_r["player"].person_id)
            self.assertEqual((cm["kingdom_id"], cm["house_id"]),
                             ("norvale", "orveth"))
            self.assertEqual(cm["office"], "consort")
            self.assertFalse(cm["courtesy_style"])
            self.assertFalse(cm["birthright"])
            row = env_r["royalty"]["members"][env_r["player"].person_id]
            self.assertEqual(row["former_marriages"], [{
                "kingdom_id": "aldenreach", "house_id": "vaelen",
                "entry_route": "marriage", "joined_age": 22,
                "departed_age": 22}])
            view = GameService(svc.save_dir).get_state(st["game_id"])["royalty"]
            self.assertEqual(view["identity"]["kingdom_id"], "norvale")
            self.assertIn("Aldenreach", view["exit_status"]["line"])
            self.assertIsNotNone(divorced["royalty"])

    def test_p2_royal_origin_has_one_coherent_parental_household(self):
        for seed in SEEDS:
            svc = make_service()
            st = new_royal(svc, seed, f"p2-origin-{seed}")
            roles = sorted(p["role"] for p in st["people"])
            self.assertEqual(len(st["people"]), 3)
            self.assertEqual(roles, ["father", "mother", "player"])
            env = svc._load(st["game_id"])
            player = env["player"]
            self.assertEqual(len(player.relations), 2)
            parent_ids = {p.person_id for p in player.parents.values()}
            self.assertEqual({p.person_id for p in player.relations},
                             parent_ids)
            self.assertEqual(len(env["graph"]["parentage"]), 2)
            self.assertEqual({e["parent_id"] for e in env["graph"]
                              ["parentage"]}, parent_ids)
            self.assertEqual(len(env["graph"]["unions"]), 1)
            nodes = st["family_tree"]["nodes"]
            self.assertEqual(len(nodes), 3)
            self.assertEqual(sorted(n["relation_role"] for n in nodes),
                             ["parent", "parent", "self"])
            self.assertEqual(set(st["family"]["parents"]), parent_ids)

            reloaded = GameService(svc.save_dir).get_state(st["game_id"])
            self.assertEqual(reloaded["people"], st["people"])
            self.assertEqual(reloaded["family_tree"], st["family_tree"])
            self.assertEqual(reloaded["royalty"], st["royalty"])
            retry = new_royal(svc, seed, f"p2-origin-{seed}")
            self.assertEqual(retry, st)


if __name__ == "__main__":
    unittest.main()
