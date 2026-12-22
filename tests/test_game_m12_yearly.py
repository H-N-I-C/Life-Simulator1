"""M12 Batch 2 yearly-life tests (Kimi A, 2026-12-19).

Duties/approval/rest, annual allowance + reset + undo/reload, crown-estate
isolation from M5/M8 sinks, and the M11 royal-scrutiny bridge. C's
duties.json loader is still landing; duty rows use a disclosed minimal
catalogue fixture patched at the A adapter boundary while all state,
ledger, RNG and command flows run on real GameService objects.

Run: TMPDIR=~/.lifesim-tmp .venv/bin/python -m pytest tests/test_game_m12_yearly.py
"""

import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.test_game_m12_royalty import (  # noqa: E402
    SEEDS, make_person, make_service, new_royal)
from src.game.service import GameError, GameService  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.partner import Partner  # noqa: E402
from src.game.features.royalty import (  # noqa: E402
    APPROVAL_START, DUTY_BUDGET_ADULT, DUTY_BUDGET_YOUTH,
    REST_STRESS_RELIEF, apply_event_approval, crown_estate_rows,
    decline_duty, duty_used_this_year, eligibility, ensure_crown_estate,
    membership, perform_duty, rest, royal_scrutiny_scandal_id,
    start_royal_scrutiny)
from src.game.features.royalty.eligibility import (  # noqa: E402
    DUTY_EXHAUSTED_REASON, REST_EXHAUSTED_REASON)
from src.game.features.royalty.yearly import allowance_occurrence  # noqa: E402
from src.game.features.royalty.scrutiny import scrutiny_summary  # noqa: E402
from src.game.features.assets import projection as assets_proj  # noqa: E402
from src.game.features.assets import state as assets_state  # noqa: E402
from src.game.features.fame import resolve_scandal, start_scandal  # noqa: E402

FIXTURE_DUTIES = {
    "comm_service": {"duty_id": "comm_service", "label": "Community kitchen",
                     "min_age": 13, "supervised": True,
                     "approval_delta": 4, "stress_delta": 5, "money_cost": 0},
    "gala_opening": {"duty_id": "gala_opening", "label": "Museum opening",
                     "min_age": 18, "supervised": False,
                     "approval_delta": 8, "stress_delta": 10, "money_cost": 0},
    "clinic_visit": {"duty_id": "clinic_visit", "label": "Clinic visit",
                     "min_age": 18, "supervised": False,
                     "approval_delta": 6, "stress_delta": 4, "money_cost": 0},
    "charity_gala": {"duty_id": "charity_gala", "label": "Charity gala",
                     "min_age": 18, "supervised": False,
                     "approval_delta": 3, "stress_delta": 2, "money_cost": 500},
}


def _adult_sovereign(svc, seed, req):
    """Royal-born life placed on the reigning office (disclosed office
    fixture; membership/household come from the real creator origin)."""
    st = new_royal(svc, seed, req)
    env = svc._load(st["game_id"])
    player = env["player"]
    player.age = 29
    player.has_job = False
    player.stress = 20
    env["royalty"]["kingdoms"]["aldenreach"]["sovereign_id"] = player.person_id
    env["royalty"]["kingdoms"]["aldenreach"]["regency"] = False
    svc._save(env)
    return st, env


def _drain_year(svc, gid, tag):
    st = svc.get_state(gid)
    guard = 0
    while st.get("pending_decision") and guard < 25:
        pend = st["pending_decision"]
        opt = next(o for o in pend["options"] if o.get("enabled", True))
        st = svc.command(gid, st["revision"], f"{tag}-{guard}",
                         "resolve_decision",
                         {"decision_id": pend["id"], "option_id": opt["id"]})
        guard += 1
    return st


class DutyApprovalRestTests(unittest.TestCase):
    def setUp(self):
        self._patches = [
            mock.patch("src.game.features.royalty.eligibility.duty_row",
                       side_effect=lambda did: FIXTURE_DUTIES.get(did)),
            mock.patch("src.game.features.royalty.duties.duty_row",
                       side_effect=lambda did: FIXTURE_DUTIES.get(did)),
        ]
        for p in self._patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self._patches])

    def test_duty_budget_clamps_unemployed_stress_and_exhaustion(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"duty-{seed}")
            player = env["player"]
            player.money = 5000
            env["balances"][player.person_id] = 5000
            r1 = perform_duty(env, player, duty_id="comm_service")
            r2 = perform_duty(env, player, duty_id="gala_opening")
            r3 = perform_duty(env, player, duty_id="charity_gala")
            self.assertEqual((r1["approval_delta"], r2["approval_delta"],
                              r3["approval_delta"]), (4, 8, 3))
            self.assertEqual(player.stress, 20 + 5 + 10 + 2)
            self.assertEqual((r3["budget_used"], r3["budget_remaining"]),
                             (DUTY_BUDGET_ADULT, 0))
            # one paid-duty expense leg posted by A (never double-posted)
            legs = [r for r in env["ledger"] if r["category"] == "expenses"]
            self.assertEqual([(r["amount"], r["source_key"].split(":")[2])
                              for r in legs], [(-500, "m12")])
            gate = eligibility(env, player, "royal_duty",
                               {"duty_id": "clinic_visit"})
            self.assertEqual((gate["enabled"], gate["reason"]),
                             (False, DUTY_EXHAUSTED_REASON))
            with self.assertRaises(PermissionError) as ctx:
                perform_duty(env, player, duty_id="clinic_visit")
            self.assertEqual(str(ctx.exception), DUTY_EXHAUSTED_REASON)
            # free decline still works after exhaustion, zero deltas
            dec = decline_duty(env, player)
            self.assertEqual((dec["approval_delta"], dec["stress_delta"],
                              dec["budget_used"]), (0, 0, 3))

    def test_rest_once_per_year_and_minor_supervised_gates(self):
        svc = make_service()
        st, env = _adult_sovereign(svc, SEEDS[0], "rest-1")
        player = env["player"]
        player.stress = 5
        res = rest(env, player)
        self.assertEqual((res["stress_delta"], player.stress), (-5, 0))
        gate = eligibility(env, player, "royal_rest", {})
        self.assertEqual((gate["enabled"], gate["reason"]),
                         (False, REST_EXHAUSTED_REASON))
        with self.assertRaises(PermissionError):
            rest(env, player)
        player.age = 15
        env["royalty"]["kingdoms"]["aldenreach"]["regency"] = True
        self.assertEqual(eligibility(env, player, "royal_duty",
                                     {"duty_id": "gala_opening"})["enabled"],
                         False)
        self.assertTrue(eligibility(env, player, "royal_duty",
                                    {"duty_id": "comm_service"})["enabled"])
        perform_duty(env, player, duty_id="comm_service")
        self.assertEqual(duty_used_this_year(env, player), 1)
        perform_duty(env, player, duty_id="comm_service")
        self.assertEqual(duty_used_this_year(env, player),
                         DUTY_BUDGET_YOUTH)
        self.assertFalse(eligibility(env, player, "royal_duty",
                                     {"duty_id": "comm_service"})["enabled"])

    def test_approval_bands_and_estate_service_threshold(self):
        svc = make_service()
        st, env = _adult_sovereign(svc, SEEDS[1], "appr-1")
        player = env["player"]
        self.assertEqual(apply_event_approval(env, player, 100), 50)
        self.assertEqual(env["royalty"]["kingdoms"]["aldenreach"][
            "estate_service"], "full")
        self.assertEqual(apply_event_approval(env, player, -80), -80)
        self.assertEqual(env["royalty"]["lives"][player.person_id][
            "approval"], 20)
        self.assertEqual(env["royalty"]["kingdoms"]["aldenreach"][
            "estate_service"], "reduced")


class AnnualAllowanceAndResetTests(unittest.TestCase):
    def test_sovereign_allowance_once_per_year_reset_undo_and_reload(self):
        for seed in SEEDS:
            with mock.patch(
                    "src.game.features.royalty.eligibility.duty_row",
                    side_effect=lambda did: FIXTURE_DUTIES.get(did)), \
                    mock.patch(
                    "src.game.features.royalty.duties.duty_row",
                    side_effect=lambda did: FIXTURE_DUTIES.get(did)):
                svc = make_service()
                st, env = _adult_sovereign(svc, seed, f"allow-{seed}")
                for did in ("comm_service", "gala_opening", "clinic_visit"):
                    perform_duty(env, env["player"], duty_id=did)
                svc._save(env)
                before_cash = env["player"].money
                aged = svc.command(st["game_id"], env["revision"], "yr-1",
                                   "age_up", {})
                final = _drain_year(svc, st["game_id"], f"drain-{seed}")
                self.assertIsNone(final["pending_decision"])
                self.assertEqual(final["royalty"]["duties"]["remaining"],
                                 DUTY_BUDGET_ADULT)
                occ = allowance_occurrence("aldenreach",
                                           final["player_id"], 30)
                allow_legs = [r for r in final["finances"]["ledger"]
                              if r["source_key"].endswith(f":{occ}:"
                                                          f"{final['player_id']}:main")]
                self.assertEqual([(r["amount"], r["category"])
                                  for r in allow_legs], [(30000, "income")])
                self.assertIn("$30,000",
                              final["royalty"]["allowance"]["last_payment_line"])

                # fresh-service reload + undo restores pre-age ledger/occurrence
                fresh = GameService(svc.save_dir)
                reloaded = fresh.get_state(st["game_id"])
                self.assertEqual(reloaded["finances"]["ledger"],
                                 final["finances"]["ledger"])
                undone = fresh.command(st["game_id"], final["revision"],
                                       "undo-1", "undo_year", {})
                self.assertFalse(any(
                    occ in r["source_key"]
                    for r in undone["finances"]["ledger"]))
                fresh.command(st["game_id"], undone["revision"], "yr-2",
                              "age_up", {})
                redone = _drain_year(fresh, st["game_id"], f"redrain-{seed}")
                redo_legs = [r for r in redone["finances"]["ledger"]
                             if occ in r["source_key"]]
                self.assertEqual(len(redo_legs), 1)
                self.assertEqual(redone["royalty"]["allowance"],
                                 final["royalty"]["allowance"])

    def test_consort_allowance_via_public_marriage_and_zero_after_divorce(self):
        from src.game.features.royalty import yearly as yr
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Bea", "last_name": "Common", "gender": "female",
                "country": "Norway", "seed": seed}, f"cons-{seed}")
            env = svc._load(st["game_id"])
            env["player"].age = 25
            env["player"].money = 100000
            env["balances"][env["player"].person_id] = 100000
            svc._save(env)
            # midyear marriage pays NOTHING until the annual seam
            svc.command(st["game_id"], env["revision"], "cv", "royal_household_visit",
                        {"kingdom_id": "aldenreach"})
            e = svc._load(st["game_id"])
            npc_id = e["royalty"]["lives"][e["player"].person_id][
                "introduced_npc_ids"][0]
            npc = next(p for p in e["social_people"] if p.person_id == npc_id)
            npc.status = 1
            npc.relationship = 92
            e["player"].partner = npc
            e["player"].relations.append(npc)
            svc._save(e)
            self.assertEqual(e["ledger"], [])
            plan = svc.command(st["game_id"], e["revision"], "cp",
                               "plan_wedding", {})
            pend = plan["pending_decision"]
            opt = next(o for o in pend["options"]
                       if o["id"].startswith("venue:") and o["enabled"])
            wed = svc.command(st["game_id"], plan["revision"], "cw",
                              "resolve_decision",
                              {"decision_id": pend["id"], "option_id": opt["id"]})
            self.assertFalse(any("m12:allowance" in r["source_key"]
                                 for r in wed["finances"]["ledger"]))
            e = svc._load(st["game_id"])
            self.assertEqual(membership(e, e["player"].person_id)["office"],
                             "consort")
            _ev, money = yr.annual_hook(e, svc, None)
            self.assertEqual([(m["amount"], m["category"]) for m in money],
                             [(8000, "income")])
            from src.game.finance import Ledger
            Ledger(e).post_many("t_1", 25, money)
            _ev_again, money_again = yr.annual_hook(e, svc, None)
            self.assertEqual(money_again, [])
            svc._save(e)
            svc.command(st["game_id"], e["revision"], "cdiv", "divorce", {})
            e2 = svc._load(st["game_id"])
            self.assertIsNone(membership(e2, e2["player"].person_id)["office"])
            _ev2, money2 = yr.annual_hook(e2, svc, None)
            self.assertEqual(money2, [])


class CrownEstateIsolationTests(unittest.TestCase):
    def test_crown_estate_excluded_from_all_private_m5_m8_sinks(self):
        from src.game.features.assets.state import acquire_home, sell_asset, \
            take_loan, insure
        from src.game.features.business.rentals import advertise_rental
        from src.game.features.legacy.wills import write_will
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"est-{seed}")
            player = env["player"]
            player.money = 200000
            env["balances"][player.person_id] = 200000
            crown = ensure_crown_estate(
                env, "aldenreach", asset_ref="royal_palace",
                label="Vaelen Lantern Palace", tier="high", base_value=500000)
            private_id = acquire_home(env, player, label="Private cottage",
                                      tier="low", price=80000)
            nw_before = assets_proj.assets_view(env)["net_worth"]
            self.assertEqual(
                nw_before,
                player.money + 80000)
            self.assertEqual([h["asset_id"] for h in
                              assets_proj.assets_view(env)["homes"]],
                             [private_id])
            self.assertEqual(len(crown_estate_rows(env, "aldenreach")), 1)
            # finance phase: zero crown upkeep / zero crown value drift
            val_before = crown["current_value"]
            from src.game.features.assets.phase import run_finance_phase
            fin_res = run_finance_phase(env, None, svc, None)
            entries = fin_res["money_entries"]
            crown_legs = [e for e in entries if crown["asset_id"]
                          in e["occurrence_id"]]
            self.assertEqual(crown_legs, [])
            self.assertEqual(crown["current_value"], val_before)
            self.assertTrue(any(private_id in e["occurrence_id"]
                                for e in entries))
            # sale / collateral / insurance / rental / will all refuse
            for fn in (lambda: sell_asset(env, player, crown["asset_id"]),
                       lambda: take_loan(env, player, amount=10000,
                                         kind="personal", term_years=5,
                                         rate_bp=500,
                                         secured_by=crown["asset_id"]),
                       lambda: insure(env, player, crown["asset_id"],
                                      policy={"kind": "home",
                                              "premium_per_year": 500}),
                       lambda: advertise_rental(env, player,
                                                crown["asset_id"], 5000)):
                with self.assertRaises((PermissionError, ValueError)):
                    fn()
            from src.people.classes.child import Child
            child = make_person(Child, "Kid", "Vaelen", 5)
            player.children.append(child)
            player.relations.append(child)
            with self.assertRaises(PermissionError):
                write_will(env, player, heir_id=child.person_id,
                           bequests=[{"asset_id": crown["asset_id"],
                                      "heir_id": child.person_id}])
            # private inheritance never sweeps the crown estate
            from src.game.features.assets.inheritance import inherit_assets
            moved = inherit_assets(env, player, child)
            self.assertIn(private_id, moved)
            self.assertNotIn(crown["asset_id"], moved)
            self.assertIsNone(crown["owner_id"])
            self.assertEqual(crown["status"], "owned")


class RoyalScrutinyBridgeTests(unittest.TestCase):
    def test_occurrence_dedupe_free_recovery_and_game_year_duration(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"scrut-{seed}")
            player = env["player"]
            rep0 = env["fame"]["reputation"]
            sid = start_royal_scrutiny(
                env, player, kind="press", label="Lantern assembly critique",
                severity=2, occurrence="m12:event:e1:scandal")
            again = start_royal_scrutiny(
                env, player, kind="press", label="Lantern assembly critique",
                severity=2, occurrence="m12:event:e1:scandal")
            self.assertEqual(sid, again)
            self.assertEqual(len(env["fame"]["scandals"]), 1)
            self.assertEqual(env["fame"]["reputation"], max(0, rep0 - 24))
            self.assertEqual(env["fame"]["accounts"], {})
            self.assertEqual(royal_scrutiny_scandal_id(
                env, "m12:event:e1:scandal"), sid)
            summary = scrutiny_summary(env, player)
            self.assertEqual(summary["active_count"], 1)
            self.assertIn("Active scrutiny", summary["lines"][0])

            # free recovery at $0 with zero accounts
            player.money = 0
            resolve_scandal(env, player, sid)
            self.assertEqual(scrutiny_summary(env, player)["active_count"], 0)
            self.assertEqual(env["player"].money, 0)

            # game-year duration: exact 1/2/3 elapsed-age boundary via the
            # production M11 year-seam hook (zero rng, no revision math)
            from src.game.features.fame import growth as fame_growth
            sid2 = start_royal_scrutiny(
                env, player, kind="press", label="Second critique",
                severity=1, occurrence="m12:event:e2:scandal")
            start_age = env["fame"]["scandals"][-1]["age_at_start"]
            for elapsed in (1, 2):
                player.age = start_age + elapsed
                _ev, _m = fame_growth.annual_hook(env, svc, None)
                self.assertEqual(env["fame"]["scandals"][-1]["status"],
                                 "active")
            player.age = start_age + 3
            ev3, _m = fame_growth.annual_hook(env, svc, None)
            self.assertEqual(env["fame"]["scandals"][-1]["status"], "faded")
            self.assertIn("ran out of steam", ev3[-1]["text"])

            # public age_up path: natural fade never fires before start+3
            # (an organic M11 apology event may legitimately recover early)
            svc_n = make_service()
            st_n, env_n = _adult_sovereign(svc_n, seed, f"scrut-pub-{seed}")
            start_royal_scrutiny(
                env_n, env_n["player"], kind="press", label="Public critique",
                severity=1, occurrence="m12:event:pub:scandal")
            base_age = env_n["player"].age
            svc_n._save(env_n)
            for yr_idx in (1, 2):
                cur = svc_n.get_state(st_n["game_id"])
                svc_n.command(st_n["game_id"], cur["revision"],
                              f"pub-{seed}-{yr_idx}", "age_up", {})
                after = _drain_year(svc_n, st_n["game_id"], f"pd-{seed}-{yr_idx}")
                for entry in after["journal"]:
                    if "Public critique" in entry["text"] \
                            and "ran out of steam" in entry["text"]:
                        self.assertGreaterEqual(after["stats"] and
                                                base_age + yr_idx,
                                                base_age + 3)


class CodexBatch2FixTests(unittest.TestCase):
    """Public/applier repros from codex-b2-review.md findings #2 and #3,
    using C's REAL catalogue (`open_community_kitchen`)."""

    @staticmethod
    def _visit_and_marry(svc, st, req, kingdom):
        from src.menus import rule_actions as ra
        cur = svc.get_state(st["game_id"])["revision"]
        svc.command(st["game_id"], cur, f"{req}-v", "royal_household_visit",
                    {"kingdom_id": kingdom})
        e = svc._load(st["game_id"])
        npc_id = e["royalty"]["lives"][e["player"].person_id][
            "introduced_npc_ids"][-1]
        npc = next(p for p in e["social_people"] if p.person_id == npc_id)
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
        return svc.command(st["game_id"], plan["revision"], f"{req}-w",
                           "resolve_decision",
                           {"decision_id": pend["id"], "option_id": opt["id"]})

    def test_fix2_former_consort_duty_rest_blocked_until_remarriage(self):
        from src.game.events import GameContext
        from src.menus import rule_actions as ra
        from src.game.features.royalty import (
            eligibility, is_active_household_member)
        from src.game.features.royalty.eligibility import (
            INACTIVE_DUTY_REASON, INACTIVE_REST_REASON)
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Ada", "last_name": "Lee", "gender": "female",
                "country": "Australia", "seed": seed}, f"f2-{seed}")
            env = svc._load(st["game_id"])
            env["player"].age = 25
            env["player"].money = 150000
            env["balances"][env["player"].person_id] = 150000
            svc._save(env)
            wed = self._visit_and_marry(svc, st, "alden", "aldenreach")
            env = svc._load(st["game_id"])
            pid = env["player"].person_id
            self.assertTrue(is_active_household_member(env, pid))
            self.assertTrue(eligibility(env, env["player"], "royal_duty",
                                        {"duty_id": "open_community_kitchen"})[
                                            "enabled"])
            divorced = svc.command(st["game_id"], wed["revision"], "f2-div",
                                   "divorce", {})
            env_r = GameService(svc.save_dir)._load(st["game_id"])
            mem = membership(env_r, pid)
            self.assertIsNone(mem["office"])
            self.assertTrue(mem["courtesy_style"])
            self.assertFalse(is_active_household_member(env_r, pid))

            view = GameService(svc.save_dir).get_state(st["game_id"])
            specs = {s["id"]: s for s in view["available_actions"]
                     if s.get("id") in ("royal_duty", "royal_rest")}
            self.assertFalse(specs["royal_duty"]["enabled"])
            self.assertEqual(specs["royal_duty"]["reason"], INACTIVE_DUTY_REASON)
            self.assertFalse(specs["royal_rest"]["enabled"])
            self.assertEqual(specs["royal_rest"]["reason"], INACTIVE_REST_REASON)
            self.assertEqual(view["royalty"]["duties"]["remaining"], 0)
            self.assertIsNotNone(view["royalty"])

            rev0 = view["revision"]
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], rev0, "f2-duty", "royal_duty",
                            {"duty_id": "open_community_kitchen"})
            self.assertEqual((ctx.exception.code, ctx.exception.status),
                             ("not_allowed", 409))
            self.assertEqual(ctx.exception.message, INACTIVE_DUTY_REASON)
            self.assertEqual(svc.get_state(st["game_id"])["revision"], rev0)
            for fn in (lambda: perform_duty(
                    env_r, env_r["player"], duty_id="open_community_kitchen"),
                    lambda: rest(env_r, env_r["player"])):
                with self.assertRaises(PermissionError):
                    fn()
            ctx_rule = GameContext(env_r, svc)
            self.assertEqual(ra.royalty_op_eligibility(
                env_r, env_r["player"],
                {"op": "duty", "duty_id": "open_community_kitchen"}),
                (False, INACTIVE_DUTY_REASON))
            self.assertEqual(ra.royalty_op_eligibility(
                env_r, env_r["player"], {"op": "rest"}),
                (False, INACTIVE_REST_REASON))

            # royal-born divorced person KEEPS birthright participation
            svc_b = make_service()
            st_b = new_royal(svc_b, seed, f"f2-born-{seed}")
            eb = svc_b._load(st_b["game_id"])
            eb["player"].age = 25
            from src.people.classes.partner import Partner as _P
            spouse = make_person(_P, "Jo", "Common", 26, Gender.Male)
            spouse.status = 2
            eb["player"].partner = spouse
            eb["player"].relations.append(spouse)
            from src.game.features.royalty import reconcile_membership
            reconcile_membership(eb, spouse.person_id)
            svc_b._save(eb)
            svc_b.command(st_b["game_id"], eb["revision"], "cb-div", "divorce", {})
            eb_r = svc_b._load(st_b["game_id"])
            self.assertTrue(membership(eb_r, eb_r["player"].person_id)[
                "birthright"])
            self.assertTrue(is_active_household_member(
                eb_r, eb_r["player"].person_id))

            # legitimate remarriage into Norvale restores active duties
            env_r["player"].age = 26
            svc._save(env_r)
            self._visit_and_marry(svc, st, "norv", "norvale")
            env_r2 = GameService(svc.save_dir)._load(st["game_id"])
            self.assertTrue(is_active_household_member(
                env_r2, env_r2["player"].person_id))
            self.assertTrue(eligibility(
                env_r2, env_r2["player"], "royal_duty",
                {"duty_id": "open_community_kitchen"})["enabled"])

    def test_fix3_perform_duty_occurrence_replay_reload_exhaustion_conflict(self):
        from src.menus import rule_actions as ra
        for seed in SEEDS:
            svc = make_service()
            st, env = _adult_sovereign(svc, seed, f"f3-{seed}")
            player = env["player"]
            player.stress = 30
            first = perform_duty(env, player, duty_id="open_community_kitchen",
                                 occurrence="same-server-event")
            self.assertEqual(first, {
                "duty_id": "open_community_kitchen", "approval_delta": 5,
                "stress_delta": 4, "budget_used": 1, "budget_remaining": 2})
            self.assertEqual((env["royalty"]["lives"][player.person_id][
                "approval"], player.stress,
                duty_used_this_year(env, player)), (55, 34, 1))
            dup = perform_duty(env, player, duty_id="open_community_kitchen",
                               occurrence="same-server-event")
            self.assertEqual(dup, first)
            self.assertEqual((env["royalty"]["lives"][player.person_id][
                "approval"], player.stress,
                duty_used_this_year(env, player)), (55, 34, 1))
            svc._save(env)

            # replay after fresh-service reload AND after budget exhaustion
            reloaded_svc = GameService(svc.save_dir)
            env_r = reloaded_svc._load(st["game_id"])
            perform_duty(env_r, env_r["player"], duty_id="host_civic_reception")
            perform_duty(env_r, env_r["player"], duty_id="visit_harbour_hospital")
            self.assertEqual(duty_used_this_year(env_r, env_r["player"]), 3)
            reloaded_svc._save(env_r)
            env_r2 = GameService(svc.save_dir)._load(st["game_id"])
            replayed = perform_duty(
                env_r2, env_r2["player"], duty_id="open_community_kitchen",
                occurrence="same-server-event")
            self.assertEqual(replayed, first)
            self.assertEqual(duty_used_this_year(env_r2, env_r2["player"]), 3)
            with self.assertRaises(PermissionError):
                perform_duty(env_r2, env_r2["player"],
                             duty_id="open_community_kitchen",
                             occurrence="fresh-after-cap")
            # conflicting reuse of the occurrence key is rejected (ValueError)
            with self.assertRaises(ValueError):
                perform_duty(env_r2, env_r2["player"],
                             duty_id="host_civic_reception",
                             occurrence="same-server-event")
            rest(env_r2, env_r2["player"], occurrence="rest-key")
            with self.assertRaises(ValueError):
                perform_duty(env_r2, env_r2["player"],
                             duty_id="open_community_kitchen",
                             occurrence="rest-key")
            # A's shared gate ALSO accepts the replayed occurrence even
            # after exhaustion once the caller passes the occurrence key
            self.assertTrue(eligibility(
                env_r2, env_r2["player"], "royal_duty",
                {"duty_id": "open_community_kitchen",
                 "occurrence": "same-server-event"})["enabled"])
            # domain boundary on a fresh save: same occurrence_id replays
            from src.game.context import RuleContext
            svc_d = make_service()
            st_d, env_d = _adult_sovereign(svc_d, seed, f"f3-dom-{seed}")
            env_d["player"].stress = 30
            ctx = RuleContext(env_d, svc_d)
            v = {"op": "duty", "duty_id": "open_community_kitchen"}
            ra._royalty_domain(ctx, env_d["player"], {}, v, None,
                               occurrence_id="dom-dup-1")
            ra._royalty_domain(ctx, env_d["player"], {}, v, None,
                               occurrence_id="dom-dup-1")
            self.assertEqual(duty_used_this_year(env_d, env_d["player"]), 1)
            self.assertEqual(env_d["player"].stress, 34)

    def test_b2_fix_r2_former_consort_free_event_exit_and_occurrence_gate(self):
        import random as _rnd
        from src.game import events as event_mod
        from src.game.features.royalty.eligibility import INACTIVE_DUTY_REASON
        for seed in SEEDS:
            svc = make_service()
            st = svc.new_game({
                "first_name": "Ada", "last_name": "Lee", "gender": "female",
                "country": "Australia", "seed": seed}, f"r2-{seed}")
            env = svc._load(st["game_id"])
            env["player"].age = 25
            env["player"].money = 150000
            env["balances"][env["player"].person_id] = 150000
            svc._save(env)
            wed = self._visit_and_marry(svc, st, "r2alden", "aldenreach")
            svc.command(st["game_id"], wed["revision"], "r2-div", "divorce", {})
            # serve a real v3 duty event as a former marriage-only consort:
            # official duty disabled, free walk-away resolves cleanly
            ev = {
                "schema_version": 3, "id": "m12_r2_former_consort",
                "title": "Kitchen opening", "text": "Join the opening?",
                "conditions": {"min_age": 18, "once_per_lifetime": True},
                "choices": [
                    {"id": "act", "label": "Open the kitchen",
                     "effects": {"royalty": {"op": "duty",
                                             "duty_id": "open_community_kitchen"}},
                     "outcome_text": "Opened."},
                    {"id": "walk", "label": "Step away for now",
                     "effects": {"royalty": {"op": "decline_duty"}},
                     "outcome_text": "I stepped away quietly."}]}
            event_mod.validate_event3(ev)
            env = svc._load(st["game_id"])
            pend = event_mod.EventEngine.instantiate3(
                ev, env["next_decision_num"], _rnd.Random(11),
                event_mod.GameContext(env, svc))
            env["pending"] = pend
            svc._save(env)
            after_div = GameService(svc.save_dir).get_state(st["game_id"])
            opts = {o["id"].rsplit("_", 1)[-1]: o
                    for o in after_div["pending_decision"]["options"]}
            self.assertFalse(opts["act"]["enabled"])
            self.assertEqual(opts["act"]["reason"], INACTIVE_DUTY_REASON)
            self.assertTrue(opts["walk"]["enabled"])
            appr0 = after_div["royalty"]["approval"]["value"]
            resolved = svc.command(
                st["game_id"], after_div["revision"], "r2-walk",
                "resolve_decision",
                {"decision_id": after_div["pending_decision"]["id"],
                 "option_id": opts["walk"]["id"]})
            self.assertIsNone(resolved["pending_decision"])
            self.assertEqual(resolved["royalty"]["approval"]["value"], appr0)
            env_r = GameService(svc.save_dir)._load(st["game_id"])
            self.assertEqual(duty_used_this_year(env_r, env_r["player"]), 0)
            # direct no-op decline is also legal with no active membership
            res = decline_duty(env_r, env_r["player"], duty_id="open_community_kitchen")
            self.assertEqual((res["approval_delta"], res["stress_delta"]), (0, 0))

            # replay-aware occurrence gate parity (the exact payload C now
            # forwards from _royalty_domain) on an active royal save
            svc_x = make_service()
            st_x, env_x = _adult_sovereign(svc_x, seed, f"r2-x-{seed}")
            px = env_x["player"]
            perform_duty(env_x, px, duty_id="open_community_kitchen",
                         occurrence="same-server-event")
            perform_duty(env_x, px, duty_id="host_civic_reception")
            perform_duty(env_x, px, duty_id="visit_harbour_hospital")
            svc_x._save(env_x)
            env_x = GameService(svc_x.save_dir)._load(st_x["game_id"])
            replay_gate = eligibility(env_x, px, "royal_duty", {
                "duty_id": "open_community_kitchen",
                "occurrence": "same-server-event"})
            self.assertTrue(replay_gate["enabled"])
            conflict_gate = eligibility(env_x, px, "royal_duty", {
                "duty_id": "host_civic_reception",
                "occurrence": "same-server-event"})
            self.assertFalse(conflict_gate["enabled"])


if __name__ == "__main__":
    unittest.main()
