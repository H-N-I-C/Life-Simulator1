"""M12 Batch 3 succession & exit tests (Kimi A, 2026-12-19).

Two consecutive crown transitions, designated vs primogeniture vs vacant
crown, player death vs playable continuation, minor regency clearing once
at 18, $0 public abdication, and authored exile + 1-year return. Real
GameService commands, graph objects and fresh-service reloads.

Run: TMPDIR=~/.lifesim-tmp .venv/bin/python -m pytest tests/test_game_m12_succession.py
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.test_game_m12_royalty import (  # noqa: E402
    SEEDS, build_dynasty, make_person, make_service, new_royal)
from tests.test_game_m12_yearly import _adult_sovereign, _drain_year  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.child import Child  # noqa: E402
from src.people.classes.parent import Parent  # noqa: E402
from src.game.features.royalty import (  # noqa: E402
    abdicate, assert_title_uniqueness, designation_candidates, eligibility,
    effective_successor, ensure_crown_estate, ensure_royalty,
    membership, reconcile_membership, request_return, set_exile,
    succession_order)
from src.game.features.royalty.appliers import designate_heir  # noqa: E402
from src.game.features.royalty.transition import clear_regency_on_adulthood  # noqa: E402


def _register_member(env, person, kid="aldenreach", house="vaelen",
                     birth=True):
    ensure_royalty(env)["members"][person.person_id] = {
        "person_id": person.person_id, "kingdom_id": kid, "house_id": house,
        "entry_route": "birth" if birth else "marriage", "birthright": birth,
        "renounced": False, "exiled": False, "exiled_at_age": None,
        "courtesy_style": False, "joined_age": person.age,
        "departed_age": None, "former_marriages": []}


class CrownTransitionTests(unittest.TestCase):
    def test_two_transitions_designated_then_primogeniture_and_vacant(self):
        for seed in SEEDS:
            svc = make_service()
            st, env, p = build_dynasty(svc, seed)
            kid = "aldenreach"
            estate = ensure_crown_estate(
                env, kid, asset_ref="lantern_palace",
                label="Lantern Palace", tier="high", base_value=600000)
            designate_heir(env, p["k0"], person_id=p["b"].person_id,
                           confirmed=True)
            svc._save(env)

            # Transition 1: K0 event-death -> designated younger child B
            svc._apply_event_death(env, {"person_id": p["k0"].person_id})
            svc._save(env)
            r1 = GameService(svc.save_dir)._load(st["game_id"])
            k1 = ensure_royalty(r1)["kingdoms"][kid]
            self.assertEqual((k1["sovereign_id"], k1["office_generation"]),
                             (p["b"].person_id, 2))
            self.assertIsNone(k1["designation"])
            self.assertFalse(k1["regency"])
            self.assertTrue(assert_title_uniqueness(r1))
            self.assertEqual(succession_order(r1, kid), [
                p["a"].person_id, p["a1"].person_id, p["player"].person_id,
                p["c"].person_id])
            est1 = r1["assets"]["homes"][estate["asset_id"]]
            self.assertEqual((est1["owner_id"], est1["office_held"]),
                             (None, True))

            # Transition 2: B dies with NO designation -> default primogeniture A
            svc._apply_event_death(r1, {"person_id": p["b"].person_id})
            svc._save(r1)
            r2 = GameService(svc.save_dir)._load(st["game_id"])
            k2 = ensure_royalty(r2)["kingdoms"][kid]
            self.assertEqual((k2["sovereign_id"], k2["office_generation"]),
                             (p["a"].person_id, 3))
            self.assertTrue(assert_title_uniqueness(r2))
            trans = ensure_royalty(r2)["transitions"]
            self.assertEqual([t["basis"] for t in trans[-2:]],
                             ["designated", "default"])

            # Transition 3: every claimant renounced/exiled -> vacant crown
            for row in ensure_royalty(r2)["members"].values():
                if row["birthright"]:
                    row["renounced"] = True
            svc._apply_event_death(r2, {"person_id": p["a"].person_id})
            svc._save(r2)
            r3 = GameService(svc.save_dir)._load(st["game_id"])
            k3 = ensure_royalty(r3)["kingdoms"][kid]
            self.assertIsNone(k3["sovereign_id"])
            self.assertTrue(assert_title_uniqueness(r3))
            eff = effective_successor(r3, kid)
            self.assertEqual((eff["basis"], eff["person_id"], eff["eligible"]),
                             ("none", None, False))

    def test_ineligible_designee_fallback_and_archived_choice_not_revived(self):
        svc = make_service()
        st, env, p = build_dynasty(svc, SEEDS[0])
        kid = "aldenreach"
        designate_heir(env, p["k0"], person_id=p["b"].person_id, confirmed=True)
        set_exile(env, p["b"], kingdom_id=kid)
        self.assertEqual(effective_successor(env, kid)["fallback_reason"],
                         "is currently in exile")
        svc._apply_event_death(env, {"person_id": p["k0"].person_id})
        svc._save(env)
        env1 = GameService(svc.save_dir)._load(st["game_id"])
        self.assertEqual(ensure_royalty(env1)["kingdoms"][kid]["sovereign_id"],
                         p["a"].person_id)
        hist = GameService(svc.save_dir).get_state(st["game_id"])["royalty"]["history"]
        self.assertTrue(any("exile" in h["text"] for h in hist))
        # B returns after 1 year: incumbent A stays; archived designation dead
        p_b1 = next(x for x in env1["player"].relations
                    if x.person_id == p["b"].person_id)
        p_b1.age = 33
        request_return(env1, p_b1, kingdom_id=kid, confirmed=True)
        self.assertFalse(ensure_royalty(env1)["members"][p["b"].person_id]["exiled"])
        self.assertEqual(ensure_royalty(env1)["kingdoms"][kid]["sovereign_id"],
                         p["a"].person_id)
        self.assertIsNone(ensure_royalty(env1)["kingdoms"][kid]["designation"])

    def test_public_surrender_crown_vs_playable_child_and_undo(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"surr-{seed}")
            player = env["player"]
            player.age = 35
            player.money = 40000
            env["balances"][player.person_id] = 40000
            sibling = make_person(Parent, "Sib", player.lastname, 31, Gender.Male)
            child = make_person(Child, "Kid", player.lastname, 20, Gender.Female,
                                mother=player)
            player.relations.extend([sibling, child])
            player.children.append(child)
            founder = next(x for x in (player.parents.get("Mother"),
                                       player.parents.get("Father"))
                           if x.person_id == ensure_royalty(env)
                           ["kingdoms"]["aldenreach"]["founder_id"])
            founder.age = max(founder.age, 62)
            from src.game.features.family_graph.graph import add_parentage
            add_parentage(env["graph"], sibling, founder, "biological", "birth",
                          turn=0, birth_order=1)
            add_parentage(env["graph"], child, player, "biological", "birth",
                          turn=0, birth_order=0)
            _register_member(env, sibling)
            _register_member(env, child)
            from src.game.features.legacy.wills import write_will
            write_will(env, player, heir_id=child.person_id)
            designate_heir(env, player, person_id=sibling.person_id, confirmed=True)
            svc._save(env)

            s1 = svc.command(st["game_id"], env["revision"], "s1", "surrender", {})
            s2 = svc.command(st["game_id"], s1["revision"], "s2",
                             "resolve_decision",
                             {"decision_id": s1["pending_decision"]["id"],
                              "option_id": "ask_final"})
            dead = svc.command(st["game_id"], s2["revision"], "s3",
                               "resolve_decision",
                               {"decision_id": s2["pending_decision"]["id"],
                                "option_id": "surrender"})
            self.assertEqual(dead["status"], "dead")
            kid = "aldenreach"
            self.assertEqual(ensure_royalty(svc._load(st["game_id"]))[
                "kingdoms"][kid]["sovereign_id"], sibling.person_id)
            # playable picker still lists ONLY the deceased's child, never S
            self.assertEqual([c["person_id"] for c in dead["succession"]["eligible"]],
                             [child.person_id])
            cont = svc.command(st["game_id"], dead["revision"], "cont",
                               "continue_as", {"target_id": child.person_id})
            self.assertEqual(cont["player_id"], child.person_id)
            self.assertEqual(ensure_royalty(svc._load(st["game_id"]))[
                "kingdoms"][kid]["sovereign_id"], sibling.person_id)
            self.assertTrue(assert_title_uniqueness(svc._load(st["game_id"])))

    def test_age_up_npc_sovereign_death_undo_and_redo_byte_parity(self):
        from unittest import mock
        svc = make_service()
        st, env, p = build_dynasty(svc, SEEDS[0])
        kid = "aldenreach"
        env["player"].age = 20
        designate_heir(env, p["k0"], person_id=p["b"].person_id, confirmed=True)
        svc._save(env)
        pre = svc.get_state(st["game_id"])
        orig_check = Parent.death_check
        with mock.patch.object(
                Parent, "death_check",
                autospec=True,
                side_effect=lambda self: True if self.person_id == p["k0"].person_id
                else orig_check(self)):
            svc.command(st["game_id"], pre["revision"], "m-age", "age_up", {})
            after = _drain_year(svc, st["game_id"], "m-drain")
        self.assertEqual(ensure_royalty(svc._load(st["game_id"]))[
            "kingdoms"][kid]["sovereign_id"], p["b"].person_id)
        fresh_svc = GameService(svc.save_dir)
        self.assertEqual(fresh_svc.get_state(st["game_id"])["royalty"],
                         after["royalty"])
        undone = fresh_svc.command(st["game_id"], after["revision"], "m-undo",
                                   "undo_year", {})
        env_u = svc._load(st["game_id"])
        k_u = ensure_royalty(env_u)["kingdoms"][kid]
        self.assertEqual((k_u["sovereign_id"], k_u["office_generation"]),
                         (p["k0"].person_id, 1))
        self.assertIsNotNone(k_u["designation"])
        with mock.patch.object(
                Parent, "death_check",
                autospec=True,
                side_effect=lambda self: True if self.person_id == p["k0"].person_id
                else orig_check(self)):
            fresh_svc.command(st["game_id"], undone["revision"], "m-redo", "age_up", {})
            redone = _drain_year(fresh_svc, st["game_id"], "m-redrain")
        self.assertEqual(redone["royalty"], after["royalty"])
        self.assertTrue(assert_title_uniqueness(svc._load(st["game_id"])))

    def test_b3_fix1_vacant_reconcile_idempotent_reload_and_explicit_refill(self):
        from src.game.features.royalty import perform_duty, reconcile_crown
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"vac-{seed}")
            player = env["player"]
            estate = ensure_crown_estate(
                env, "aldenreach", asset_ref="lantern_palace",
                label="Lantern Palace", tier="high", base_value=500000)
            # founding parent permanently renounces; sibling S is in exile
            founder = next(x for x in (player.parents.get("Mother"),
                                       player.parents.get("Father"))
                           if x.person_id == ensure_royalty(env)
                           ["kingdoms"]["aldenreach"]["founder_id"])
            ensure_royalty(env)["members"][founder.person_id]["renounced"] = True
            sibling = make_person(Parent, "Sib", player.lastname, 26, Gender.Male)
            player.relations.append(sibling)
            from src.game.features.family_graph.graph import add_parentage
            add_parentage(env["graph"], sibling, founder, "biological", "birth",
                          turn=0, birth_order=1)
            _register_member(env, sibling)
            set_exile(env, sibling, kingdom_id="aldenreach")
            perform_duty(env, player, duty_id="open_community_kitchen",
                         occurrence="duty-key-1")
            svc._save(env)
            # public abdication creates a GENUINE vacant crown (gen 1->2, 2 rows)
            abd = svc.command(st["game_id"], env["revision"], "vac-abd",
                              "royal_abdicate",
                              {"kingdom_id": "aldenreach", "confirmed": True})
            env_v = svc._load(st["game_id"])
            self.assertIsNone(ensure_royalty(env_v)["kingdoms"]["aldenreach"]["sovereign_id"])
            self.assertEqual(ensure_royalty(env_v)["kingdoms"]["aldenreach"][
                "office_generation"], 2)
            self.assertEqual(len(ensure_royalty(env_v)["transitions"]), 2)
            # unchanged vacancy: reconcile twice + fresh-reload repeat are no-ops
            self.assertIsNone(reconcile_crown(env_v, "aldenreach", cause="death",
                                              occurrence="repeat-empty"))
            self.assertIsNone(reconcile_crown(env_v, "aldenreach", cause="death",
                                              occurrence="repeat-empty"))
            with self.assertRaises(ValueError):
                reconcile_crown(env_v, "aldenreach", cause="death",
                                occurrence="duty-key-1")
            svc._save(env_v)
            env_r = GameService(svc.save_dir)._load(st["game_id"])
            self.assertIsNone(reconcile_crown(env_r, "aldenreach", cause="death",
                                              occurrence="repeat-empty"))
            self.assertIsNone(reconcile_crown(env_r, "aldenreach", cause="death"))
            svc._save(env_r)
            env_check = GameService(svc.save_dir)._load(st["game_id"])
            kc = ensure_royalty(env_check)["kingdoms"]["aldenreach"]
            self.assertEqual((kc["office_generation"],
                              len(ensure_royalty(env_check)["transitions"])), (2, 2))
            est = env_check["assets"]["homes"][estate["asset_id"]]
            self.assertEqual((est["owner_id"], est["office_held"]), (None, True))
            # eligibility changes: S returns after 1 year -> explicit refill works
            s_obj = next(x for x in env_check["player"].relations
                         if x.person_id == sibling.person_id)
            s_obj.age = 27
            env_check["player"].age = 30
            request_return(env_check, s_obj, kingdom_id="aldenreach", confirmed=True)
            row = reconcile_crown(env_check, "aldenreach", cause="reconcile",
                                  occurrence="refill-1")
            self.assertEqual((row["new_sovereign_id"], row["basis"],
                              row["previous_sovereign_id"]),
                             (sibling.person_id, "default", None))
            svc._save(env_check)
            env_f = GameService(svc.save_dir)._load(st["game_id"])
            self.assertEqual(ensure_royalty(env_f)["kingdoms"]["aldenreach"][
                "sovereign_id"], sibling.person_id)
            self.assertEqual(ensure_royalty(env_f)["kingdoms"]["aldenreach"][
                "office_generation"], 3)
            # replaying the refill occurrence never double-advances
            again = reconcile_crown(env_f, "aldenreach", cause="reconcile",
                                    occurrence="refill-1")
            self.assertEqual(again, row)
            self.assertEqual((ensure_royalty(env_f)["kingdoms"]["aldenreach"][
                "office_generation"], len(ensure_royalty(env_f)["transitions"])), (3, 3))
            self.assertIsNotNone(abd["royalty"])


class RegencyTests(unittest.TestCase):
    def test_minor_regency_blocks_exits_and_clears_once_at_18(self):
        for seed in SEEDS:
            svc = make_service()
            st, env, p = build_dynasty(svc, seed)
            # minor A1 (16) succeeds K0 -> regency active
            env["dead_ids"].append(p["a"].person_id)
            svc._apply_event_death(env, {"person_id": p["k0"].person_id})
            svc._save(env)
            state = GameService(svc.save_dir).get_state(st["game_id"])
            # minor sovereign A1 turns 17->18 in the same real age_up as the player
            env = svc._load(st["game_id"])
            minor = next(x for x in env["player"].relations
                         if x.person_id == p["a1"].person_id)
            minor.age = 17
            env["player"].age = 17
            env["player"].is_pregnant = False
            svc._save(env)
            gate = eligibility(env, minor, "royal_abdicate",
                               {"kingdom_id": "aldenreach", "confirmed": True})
            self.assertFalse(gate["enabled"])
            self.assertIn("regency", gate["reason"])
            rev0 = svc.get_state(st["game_id"])["revision"]
            svc.command(st["game_id"], rev0, "r17", "age_up", {})
            final = _drain_year(svc, st["game_id"], f"reg-{seed}")
            env_after = svc._load(st["game_id"])
            self.assertEqual(env_after["player"].age, 18)
            k = ensure_royalty(env_after)["kingdoms"]["aldenreach"]
            self.assertFalse(k["regency"])
            self.assertEqual(k["regency_cleared_generation"],
                             k["office_generation"])
            came_of_age = [j for j in final["journal"]
                           if "came of age at 18" in j["text"]]
            self.assertEqual(len(came_of_age), 1)
            allow = [r for r in final["finances"]["ledger"]
                     if "m12:allowance:aldenreach:" in r["source_key"]]
            self.assertLessEqual(len(allow), 1)
            # re-running the clear seam never re-journals or re-awards
            self.assertEqual(clear_regency_on_adulthood(env_after, svc), [])


class AbdicationExileReturnTests(unittest.TestCase):
    def test_public_abdication_at_zero_keeps_property_and_children(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"abd-{seed}")
            player = env["player"]
            player.money = 0
            env["balances"][player.person_id] = 0
            player.has_job = True
            player.salary = 25000
            child = make_person(Child, "Heir", player.lastname, 8, Gender.Male,
                                mother=player)
            player.children.append(child)
            player.relations.append(child)
            _register_member(env, child)
            svc._save(env)
            rev0 = svc.get_state(st["game_id"])["revision"]
            with self.assertRaises(GameError) as c1:
                svc.command(st["game_id"], rev0, "a-bad", "royal_abdicate",
                            {"kingdom_id": "aldenreach", "confirmed": False})
            self.assertEqual(c1.exception.status, 409)
            abd = svc.command(st["game_id"], rev0, "a-ok", "royal_abdicate",
                              {"kingdom_id": "aldenreach", "confirmed": True})
            self.assertEqual(abd["finances"]["ledger"], [])
            env_a = GameService(svc.save_dir)._load(st["game_id"])
            mem = membership(env_a, player.person_id)
            self.assertTrue(mem["renounced"])
            self.assertIsNone(mem["office"])
            # child inherits the crown by default primogeniture
            self.assertEqual(ensure_royalty(env_a)["kingdoms"]["aldenreach"][
                "sovereign_id"], child.person_id)
            self.assertTrue(membership(env_a, child.person_id)["birthright"])
            self.assertEqual(env_a["player"].salary, 25000)
            self.assertIsNotNone(abd["royalty"])
            self.assertEqual(abd["royalty"]["exit_status"]["state_label"],
                             "Abdicated — ordinary life")
            # permanent renunciation is NOT undone by request_return
            with self.assertRaises(GameError) as c2:
                svc.command(st["game_id"], abd["revision"], "a-ret",
                            "royal_request_return",
                            {"kingdom_id": "aldenreach", "confirmed": True})
            self.assertEqual(c2.exception.status, 409)

    def test_authored_exile_return_cooldown_and_no_unseating(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"ex-{seed}")
            player = env["player"]
            player.money = 0
            env["balances"][player.person_id] = 0
            set_exile(env, player, kingdom_id="aldenreach")
            svc._save(env)
            state = GameService(svc.save_dir).get_state(st["game_id"])
            ret_spec = next(s for s in state["available_actions"]
                            if s["id"] == "royal_request_return")
            self.assertFalse(ret_spec["enabled"])
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], state["revision"], "ret-early",
                            "royal_request_return",
                            {"kingdom_id": "aldenreach", "confirmed": True})
            self.assertEqual(ctx.exception.status, 409)
            self.assertIn("one full year", ctx.exception.message)
            env_x = svc._load(st["game_id"])
            env_x["player"].age = 30  # 1 full year after exile at 29
            svc._save(env_x)
            incumbent = ensure_royalty(env_x)["kingdoms"]["aldenreach"]["sovereign_id"]
            ret = svc.command(st["game_id"], env_x["revision"], "ret-ok",
                              "royal_request_return",
                              {"kingdom_id": "aldenreach", "confirmed": True})
            env_r = GameService(svc.save_dir)._load(st["game_id"])
            self.assertFalse(membership(env_r, player.person_id)["exiled"])
            self.assertTrue(membership(env_r, player.person_id)["birthright"])
            self.assertEqual(ensure_royalty(env_r)["kingdoms"]["aldenreach"][
                "sovereign_id"], incumbent)
            self.assertNotEqual(incumbent, player.person_id)
            self.assertEqual(ret["finances"]["ledger"], [])
            self.assertIsNotNone(ret["royalty"])


class RoyalBirthJournalTests(unittest.TestCase):
    def test_single_clean_c_authored_birth_line_and_snapshot_consistency(self):
        expected = {
            "aldenreach": "I was born into House Vaelen, the royal family of Aldenreach.",
            "norvale": "I was born into House Orveth, the royal family of Norvale.",
            "caelmere": "I was born into House Sorelle, the royal family of Caelmere.",
        }
        for idx, (kid, line) in enumerate(expected.items()):
            svc = make_service()
            st = svc.new_game({
                "first_name": "Mira", "last_name": "Vaelen", "gender": "female",
                "country": "Australia", "seed": SEEDS[idx],
                "royal_origin": {"kingdom_id": kid}}, f"bj-{kid}")
            births = [e["text"] for e in st["journal"] if e["kind"] == "birth"]
            self.assertEqual(births, [line])
            self.assertNotIn("House House", births[0])
            self.assertNotIn("of Kingdom of", births[0])
            self.assertNotIn("Australia", births[0])
            self.assertEqual(st["country"], "Australia")
            env = svc._load(st["game_id"])
            snap_births = [e["text"] for e in env["creation"]["response"]["journal"]
                           if e["kind"] == "birth"]
            self.assertEqual(snap_births, [line])
            self.assertEqual(env["country"], "Australia")
            self.assertEqual(
                [e["text"] for e in GameService(svc.save_dir)
                 .get_state(st["game_id"])["journal"] if e["kind"] == "birth"],
                [line])
            retry = svc.new_game({
                "first_name": "Mira", "last_name": "Vaelen", "gender": "female",
                "country": "Australia", "seed": SEEDS[idx],
                "royal_origin": {"kingdom_id": kid}}, f"bj-{kid}")
            self.assertEqual(retry, st)
        # ordinary non-royal lives keep their single country birth line
        svc_o = make_service()
        st_o = svc_o.new_game({
            "first_name": "Ada", "last_name": "Lee", "gender": "female",
            "country": "Australia", "seed": 7}, "bj-ord")
        self.assertEqual([e["text"] for e in st_o["journal"]
                          if e["kind"] == "birth"],
                         ["Ada Lee was born in Australia."])


if __name__ == "__main__":
    unittest.main()
