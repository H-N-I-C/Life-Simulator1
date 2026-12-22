"""M12 Batch 4 consolidation audits (Kimi A, 2026-12-19).

1. End-to-end dynasty lifecycle: born royal -> public duties/rest ->
   accession -> public designation -> public surrender death -> designee
   reigns -> abdication -> authored exile -> 1-year public return.
2. Twin-run / ambient-RNG / undo-redo / non-royal zero-RNG audit.
3. Projection schema + server-authored copy audit across every royal state.

Run: TMPDIR=~/.lifesim-tmp .venv/bin/python -m pytest tests/test_game_m12_consolidation.py
"""

import copy
import os
import random
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.test_game_m12_royalty import (  # noqa: E402
    SEEDS, make_person, make_service, new_royal)
from tests.test_game_m12_yearly import _drain_year  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.child import Child  # noqa: E402
from src.people.classes.parent import Parent  # noqa: E402
from src.game.features.family_graph.graph import add_parentage  # noqa: E402
from src.game.features.royalty import (  # noqa: E402
    abdicate, annual_hook as royalty_annual_hook, assert_title_uniqueness,
    ensure_royalty, is_active_household_member, membership,
    reconcile_household_memberships, reconcile_membership, royalty_view,
    set_exile, succession_order)
from src.game.features.royalty.authority import _walk_family  # noqa: E402

EXPECTED_TOP = {
    "identity", "office", "regency", "approval", "duties", "allowance",
    "estates", "succession", "designation", "effective_successor",
    "history", "scrutiny_summary", "exit_status",
}
EXPECTED_NESTED = {
    "identity": {"kingdom_id", "kingdom_label", "house_label",
                 "membership_label", "title_label", "style_label", "line",
                 "is_sovereign"},
    "office": {"holder_person_id", "holder_label", "vacant"},
    "regency": {"active", "line"},
    "approval": {"value", "band_label", "line"},
    "duties": {"remaining", "budget", "line", "conflict_line"},
    "allowance": {"entitled", "amount", "line", "last_payment_line",
                  "next_year_line"},
    "estates": {"rows", "service_label", "private_note_line"},
    "succession": {"order", "excluded"},
    "designation": {"active", "person_id", "label", "valid", "reason_line",
                    "reign_label"},
    "effective_successor": {"person_id", "label", "basis", "basis_label",
                            "fallback_reason"},
    "scrutiny_summary": {"lines", "active_count", "fame_reputation"},
    "exit_status": {"state_label", "line", "return_line", "housing_line"},
}
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}")


def run_dynasty_lifecycle(seed):
    """Full multi-transition royal story on real GameService commands."""
    svc = make_service()
    st = new_royal(svc, seed, f"b4-life-{seed}", "aldenreach")
    env = svc._load(st["game_id"])
    player = env["player"]
    pid = player.person_id
    player.age = 25
    player.money = 50000
    env["balances"][pid] = 50000
    player.grades = None
    # Disclosed family fixture: younger adult sibling + adult child via
    # canonical biological parentage (reconciled through A's lifecycle)
    founder = next(p for p in (player.parents.get("Mother"),
                               player.parents.get("Father"))
                   if p.person_id == ensure_royalty(env)
                   ["kingdoms"]["aldenreach"]["founder_id"])
    founder.age = max(founder.age, 60)
    sibling = make_person(Parent, "Soren", player.lastname, 24, Gender.Male)
    child = make_person(Child, "Mira", player.lastname, 20, Gender.Female,
                        mother=player)
    player.relations.extend([sibling, child])
    player.children.append(child)
    add_parentage(env["graph"], sibling, founder, "biological", "birth",
                  turn=0, birth_order=1)
    add_parentage(env["graph"], child, player, "biological", "birth",
                  turn=0, birth_order=0)
    reconcile_membership(env, sibling.person_id)
    reconcile_membership(env, child.person_id)
    svc._save(env)
    # Fixture constructors above intentionally draw on ambient random outside
    # _GameRNG; from here on every engine command/applier must leave it intact.
    ambient_after_setup = random.getstate()

    # 1. Public duties (3/year) + exhaustion parity + free once-year rest
    for i, did in enumerate(("open_community_kitchen", "host_civic_reception",
                             "visit_harbour_hospital")):
        cur = svc.get_state(st["game_id"])
        svc.command(st["game_id"], cur["revision"], f"b4-duty-{seed}-{i}",
                    "royal_duty", {"duty_id": did})
    cur = svc.get_state(st["game_id"])
    kitchen = next(a for a in cur["available_actions"]
                   if a.get("id") == "royal_duty"
                   and a.get("duty_id") == "open_community_kitchen")
    assert not kitchen["enabled"]
    try:
        svc.command(st["game_id"], cur["revision"], f"b4-duty4-{seed}",
                    "royal_duty", {"duty_id": "open_community_kitchen"})
        raise AssertionError("4th duty should refuse")
    except GameError as exc:
        assert exc.status == 409 and exc.message == kitchen["reason"]
    svc.command(st["game_id"], cur["revision"], f"b4-rest-{seed}", "royal_rest", {})

    # 2. Founding parent dies -> born-royal player accedes (Transition 1)
    env = svc._load(st["game_id"])
    svc._apply_event_death(env, {"person_id": founder.person_id})
    svc._save(env)
    assert membership(env, pid)["office"] == "sovereign"

    # 3. Reigning player designates younger sibling S (public command)
    cur = svc.get_state(st["game_id"])
    des = svc.command(st["game_id"], cur["revision"], f"b4-des-{seed}",
                      "royal_designate_heir",
                      {"person_id": sibling.person_id, "confirmed": True})
    assert des["royalty"]["effective_successor"]["basis"] == "designated"

    # 4. Public surrender death -> S reigns (Transition 2: designated);
    #    player continues as their child C (playable != crown heir)
    s1 = svc.command(st["game_id"], des["revision"], f"b4-s1-{seed}", "surrender", {})
    s2 = svc.command(st["game_id"], s1["revision"], f"b4-s2-{seed}",
                     "resolve_decision",
                     {"decision_id": s1["pending_decision"]["id"],
                      "option_id": "ask_final"})
    dead = svc.command(st["game_id"], s2["revision"], f"b4-s3-{seed}",
                       "resolve_decision",
                       {"decision_id": s2["pending_decision"]["id"],
                        "option_id": "surrender"})
    assert dead["royalty"]["office"]["holder_person_id"] == sibling.person_id
    cont = svc.command(st["game_id"], dead["revision"], f"b4-cont-{seed}",
                       "continue_as", {"target_id": child.person_id})
    assert cont["player_id"] == child.person_id

    # 5. Designee S (reigning) abdicates -> C inherits (Transition 3)
    env = svc._load(st["game_id"])
    s_person = next(p for p in _walk_family(env).values()
                    if p.person_id == sibling.person_id)
    abd_row = abdicate(env, s_person, kingdom_id="aldenreach", confirmed=True)
    assert abd_row["new_sovereign_id"] == child.person_id
    assert abd_row["basis"] == "default"
    svc._save(env)

    # 6. Authored exile on the reigning player at $0 (Transition 4)
    env = svc._load(st["game_id"])
    env["player"].money = 0
    env["balances"][child.person_id] = 0
    set_exile(env, env["player"], kingdom_id="aldenreach")
    svc._save(env)
    pre_age_env = svc._load(st["game_id"])
    pre_age_royalty = copy.deepcopy(pre_age_env["royalty"])
    pre_age_rng = copy.deepcopy(pre_age_env["rng_state"])

    # 7. Real 1-year advance for the exile return cooldown
    cur = svc.get_state(st["game_id"])
    svc.command(st["game_id"], cur["revision"], f"b4-cool-{seed}", "age_up", {})
    aged = _drain_year(svc, st["game_id"], f"b4-cooldrain-{seed}")
    post_age_env = svc._load(st["game_id"])
    post_age_royalty = copy.deepcopy(post_age_env["royalty"])
    post_age_rng = copy.deepcopy(post_age_env["rng_state"])

    # 8. Public return after 1 full year: restores eligibility only
    ret = svc.command(st["game_id"], aged["revision"], f"b4-ret-{seed}",
                      "royal_request_return",
                      {"kingdom_id": "aldenreach", "confirmed": True})
    return {
        "svc": svc, "gid": st["game_id"], "final": ret,
        "pre_age_royalty": pre_age_royalty, "pre_age_rng": pre_age_rng,
        "post_age_royalty": post_age_royalty, "post_age_rng": post_age_rng,
        "ambient_after_setup": ambient_after_setup,
        "cool_request": f"b4-cool-{seed}",
        "first_player": pid, "sibling": sibling.person_id, "child": child.person_id,
    }


def _normalize_uuids(node, mapping=None):
    """Map canonical uuid4 person_ids (the documented os.urandom identity
    exception) to stable person_1/person_2 tokens for twin comparison."""
    if mapping is None:
        mapping = {}
    if isinstance(node, dict):
        return {k: (f"person_{mapping.setdefault(v, len(mapping) + 1)}"
                    if k in ("person_id", "holder_person_id")
                    and isinstance(v, str) and UUID_RE.match(v)
                    else _normalize_uuids(v, mapping))
                for k, v in node.items()}
    if isinstance(node, list):
        return [_normalize_uuids(v, mapping) for v in node]
    return node


class DynastyLifecycleAuditTests(unittest.TestCase):
    def test_end_to_end_born_royal_to_return_across_three_seeds(self):
        for seed in SEEDS:
            run = run_dynasty_lifecycle(seed)
            self.assertEqual(random.getstate(), run["ambient_after_setup"])
            env = run["svc"]._load(run["gid"])
            roy = ensure_royalty(env)
            kid = "aldenreach"
            self.assertTrue(assert_title_uniqueness(env))
            # 5 real transitions: founding, parent death -> P1, surrender ->
            # designated S, S abdication -> C, authored exile of C
            causes = [t["cause"] for t in roy["transitions"]]
            self.assertEqual(causes, ["founding", "death", "death",
                                      "abdication", "exile"])
            bases = [t["basis"] for t in roy["transitions"][1:]]
            self.assertEqual(bases, ["default", "designated", "default", "none"])
            self.assertEqual(roy["kingdoms"][kid]["office_generation"], 5)
            self.assertIsNone(roy["kingdoms"][kid]["designation"])
            final_roy = run["final"]["royalty"]
            self.assertEqual(final_roy["exit_status"]["state_label"],
                             "Royal family member")
            self.assertTrue(is_active_household_member(env, env["player"].person_id))
            self.assertIn(env["player"].person_id, succession_order(env, kid))
            # exile never auto-unseated a holder nor minted back-pay
            self.assertFalse(any("m12:allowance" in r["source_key"]
                                 for r in run["final"]["finances"]["ledger"]
                                 if r["amount"] < 0))

    def test_twin_determinism_and_final_year_undo_redo_parity(self):
        for seed in SEEDS:
            a = run_dynasty_lifecycle(seed)
            b = run_dynasty_lifecycle(seed)

            def timeline(run):
                env = run["svc"]._load(run["gid"])
                return [(t["cause"], t["basis"], t["office_generation"],
                         t.get("new_holder_label"))
                        for t in ensure_royalty(env)["transitions"]]
            self.assertEqual(timeline(a), timeline(b))
            self.assertEqual(_normalize_uuids(a["final"]["royalty"]),
                             _normalize_uuids(b["final"]["royalty"]))

            # undo the cooldown year: exact pre-age royalty + RNG restored
            svc = a["svc"]
            undone = svc.command(a["gid"], a["final"]["revision"],
                                 f"b4-undo-{seed}", "undo_year", {})
            env_u = svc._load(a["gid"])
            self.assertEqual(env_u["royalty"], a["pre_age_royalty"])
            self.assertEqual(env_u["rng_state"], a["pre_age_rng"])
            svc.command(a["gid"], undone["revision"], f"b4-redo-{seed}", "age_up", {})
            redone = _drain_year(svc, a["gid"], f"b4-redrain-{seed}")
            env_redone = svc._load(a["gid"])
            self.assertEqual(env_redone["royalty"], a["post_age_royalty"])
            self.assertEqual(env_redone["rng_state"], a["post_age_rng"])
            self.assertIsNone(redone["pending_decision"])

    def test_non_royal_saves_draw_zero_royalty_rng(self):
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Ord", "last_name": "Common", "gender": "male",
                "country": "Australia", "seed": seed}, f"b4-ord-{seed}")
            env = svc._load(st["game_id"])
            before = random.getstate()
            svc._reconcile_royalty_lifecycle(env)
            reconcile_household_memberships(env)
            self.assertIsNone(royalty_view(env))
            events, money = royalty_annual_hook(env, svc, None)
            self.assertEqual((events, money), ([], []))
            self.assertEqual(random.getstate(), before)
            self.assertEqual(env["royalty"]["kingdoms"], {})


class RoyaltyProjectionSchemaAuditTests(unittest.TestCase):
    def _assert_clean_copy(self, node, path="royalty"):
        if isinstance(node, dict):
            for k, v in node.items():
                if k.endswith("_id") or k == "asset_id":
                    continue  # canonical identifier fields, not display copy
                self._assert_clean_copy(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                self._assert_clean_copy(v, f"{path}[{i}]")
        elif isinstance(node, str):
            self.assertIsNone(UUID_RE.search(node), f"raw uuid in {path}: {node}")
            for bad in ("House House", "of Kingdom of", ". is ", "None"):
                self.assertNotIn(bad, node, f"bad copy in {path}: {node}")

    def test_exact_frozen_keys_no_stale_fields_and_clean_copy(self):
        for seed in SEEDS:
            run = run_dynasty_lifecycle(seed)
            view = run["final"]["royalty"]
            self.assertEqual(set(view), EXPECTED_TOP)
            self.assertNotIn("candidates", view)
            for block, keys in EXPECTED_NESTED.items():
                self.assertEqual(set(view[block]), keys, block)
            for row in view["succession"]["order"]:
                self.assertEqual(set(row), {
                    "person_id", "name", "style_label", "relation_label",
                    "minor", "status_label"})
            for row in view["succession"]["excluded"]:
                self.assertEqual(set(row), {
                    "person_id", "name", "exclusion_reason"})
            for row in view["history"]:
                self.assertEqual(set(row), {"text"})
            self._assert_clean_copy(view)
            # also audit designation-invalid + former-consort variants
            svc = run["svc"]
            env = svc._load(run["gid"])
            ensure_royalty(env)["kingdoms"]["aldenreach"]["designation"] = {
                "sovereign_id": env["player"].person_id,
                "office_generation": 5, "person_id": "missing-person",
                "set_occurrence": "audit-x", "set_age": 21, "audit": []}
            variant = royalty_view(env)
            self.assertFalse(variant["designation"]["valid"])
            self._assert_clean_copy(variant)


class RoyalArcFlagSeamTests(unittest.TestCase):
    def test_life_house_scope_replay_conflict_and_fail_closed_nonmember(self):
        from src.game.features.royalty import arc_flag, set_arc_flag
        for seed in SEEDS:
            svc = make_service()
            st = new_royal(svc, seed, f"arc-{seed}")
            env = svc._load(st["game_id"])
            pid = env["player"].person_id
            r1 = set_arc_flag(env, env["player"], "c1_walk_grounded",
                              occurrence="arc-occ-1")
            self.assertEqual(r1, {"flag": "c1_walk_grounded", "value": True,
                                  "scope": "life", "changed": True})
            self.assertTrue(arc_flag(env, env["player"], "c1_walk_grounded"))
            set_arc_flag(env, env["player"], "house_prepared", value=False,
                         scope="house", occurrence="arc-occ-2")
            self.assertFalse(arc_flag(env, env["player"], "house_prepared",
                                      scope="house"))
            set_arc_flag(env, env["player"], "house_prepared", value=True,
                         scope="house")
            self.assertTrue(arc_flag(env, env["player"], "house_prepared",
                                     scope="house"))
            # replay + conflict after fresh-service reload
            svc._save(env)
            env_r = GameService(svc.save_dir)._load(st["game_id"])
            self.assertEqual(set_arc_flag(env_r, env_r["player"],
                                          "c1_walk_grounded",
                                          occurrence="arc-occ-1"), r1)
            with self.assertRaises(ValueError):
                set_arc_flag(env_r, env_r["player"], "c1_walk_ceremonial",
                             occurrence="arc-occ-1")
            with self.assertRaises(ValueError):
                set_arc_flag(env_r, env_r["player"], "c1_walk_grounded",
                             value=1)
            with self.assertRaises(ValueError):
                set_arc_flag(env_r, env_r["player"], "c1_walk_grounded",
                             scope="global")
            # life scope stays owner-scoped (founding parent lacks the flag)
            other = next(p for p in env_r["player"].relations
                         if p.person_id != pid)
            self.assertFalse(arc_flag(env_r, other, "c1_walk_grounded"))
            self.assertTrue(arc_flag(env_r, other, "house_prepared",
                                     scope="house"))
            # nonmember fails closed on write AND read never mutates env
            svc_o = make_service()
            st_o = svc_o.new_game({
                "first_name": "Ord", "last_name": "Common", "gender": "male",
                "country": "Australia", "seed": seed}, f"arc-ord-{seed}")
            env_o = svc_o._load(st_o["game_id"])
            with self.assertRaises(PermissionError):
                set_arc_flag(env_o, env_o["player"], "c1_walk_grounded")
            self.assertFalse(arc_flag(env_o, env_o["player"], "c1_walk_grounded"))
            self.assertEqual(env_o["royalty"]["lives"], {})

    def test_arc_flag_undo_redo_rolls_back_cleanly(self):
        from src.game.features.royalty import arc_flag, set_arc_flag
        svc = make_service()
        st = new_royal(svc, SEEDS[0], "arc-undo")
        env = svc._load(st["game_id"])
        # (a) flag written AFTER the pre-age snapshot rolls back on undo
        self.assertFalse(arc_flag(env, env["player"], "c2_privacy_close"))
        svc._snapshot_for_undo(env)
        set_arc_flag(env, env["player"], "c2_privacy_close", occurrence="ev-1")
        self.assertTrue(arc_flag(env, env["player"], "c2_privacy_close"))
        svc._cmd_undo_year(env)
        self.assertFalse(arc_flag(env, env["player"], "c2_privacy_close"))
        # (b) committed flag survives a real age_up + public undo/redo intact
        set_arc_flag(env, env["player"], "c2_privacy_close", occurrence="ev-1")
        svc._save(env)
        aged = svc.command(st["game_id"], env["revision"], "arc-age", "age_up", {})
        undone = svc.command(st["game_id"], aged["revision"], "arc-undo-1",
                             "undo_year", {})
        env_u = svc._load(st["game_id"])
        self.assertTrue(arc_flag(env_u, env_u["player"], "c2_privacy_close"))
        redone = svc.command(st["game_id"], undone["revision"], "arc-redo",
                             "age_up", {})
        _drain_year(svc, st["game_id"], "arc-redrain")
        env_r = svc._load(st["game_id"])
        self.assertTrue(arc_flag(env_r, env_r["player"], "c2_privacy_close"))
        self.assertIsNotNone(redone)


if __name__ == "__main__":
    unittest.main()
