"""M12 Batch 3 — Kimi C succession leaves/adapters, regency gates, exit/return.

Runs against A's live Batch 3 royalty engine and real GameService /
EventEngine production routes. No stubs or mocks in committed tests.
Disclosed initial-state fixtures only seat a birth member on sovereign
office / regency flag or age for cooldown, or set an arc-flag value where
A's flag writer is not needed; every command and eligibility decision is
real. No occurrence is ever placed in a client payload.

Run: python3 -m unittest tests.test_rules_royalty_b3
"""

import hashlib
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
from src.game.features import royalty as eng  # noqa: E402
from src.game.features.royalty.authority import _walk_family  # noqa: E402
from src.game.features.royalty.eligibility import (  # noqa: E402
    ADULT_DESIGNATE_REASON, INACTIVE_DUTY_REASON)
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 7,
           "royal_origin": {"kingdom_id": "aldenreach"}}
SIX_COMMANDS = {
    "royal_household_visit", "royal_duty", "royal_rest",
    "royal_abdicate", "royal_designate_heir", "royal_request_return",
}
ABDICATE_REGENCY_REASON = "a minor sovereign under a regency cannot abdicate"
SCRUTINY_INACTIVE_REASON = (
    "only active royal household members face official royal scrutiny")


class RoyaltyB3Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-b3-")
        self.svc = GameService(self.dir)
        short = hashlib.sha1(self.id().encode()).hexdigest()[:10]
        st = self.svc.new_game(dict(PROFILE), "b3create-" + short)
        self.gid = st["game_id"]
        self._n = 0
        # Disclosed fixture: adult birth member with known starting cash.
        env = self.svc._load(self.gid)
        env["player"].age = 25
        env["player"].money = 5000
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def env(self):
        return self.svc._load(self.gid)

    def req(self, tag):
        self._n += 1
        return "b3-%d-%s" % (self._n, tag)

    def cmd(self, action, payload, tag=None):
        env = self.env()
        return self.svc.command(self.gid, env["revision"],
                                self.req(tag or action), action, payload)

    def cmd_error(self, action, payload, tag=None):
        with self.assertRaises(GameError) as cm:
            self.cmd(action, payload, tag)
        return cm.exception

    def royal_specs(self):
        return [a for a in (self.svc.get_state(self.gid)
                            .get("available_actions") or [])
                if a.get("category") == "royalty"]

    def seat_sovereign(self, regency=False, age=30):
        # Disclosed office/age fixture only; appliers stay A's real ones.
        env = self.env()
        pid = env["player"].person_id
        st = eng.ensure_royalty(env)
        kid = eng.membership(env, pid)["kingdom_id"]
        st["kingdoms"][kid]["sovereign_id"] = pid
        st["kingdoms"][kid]["regency"] = bool(regency)
        st["kingdoms"][kid]["regency_cleared_generation"] = None
        env["player"].age = age
        self.svc._save(env)
        return kid

    def eval_leaf(self, node, actor_id=None, bindings=None):
        env = self.env()
        ctx = event_mod.GameContext(env, self.svc)
        tree = node if any(k in node for k in ("all", "any", "not")) \
            else {"all": [node]}
        return event_mod.evaluate_v3_conditions(
            tree, ctx, bindings=bindings or {}, actor_id=actor_id)


class B3CommandRegistrationAndSpecTests(RoyaltyB3Base):
    def test_exact_six_commands_registered_no_self_exile_or_revoke(self):
        self.assertEqual({a for a in ra.ACTION_IDS if a.startswith("royal_")},
                         SIX_COMMANDS)
        self.assertEqual(set(ra._ROYALTY_SELF_ACTIONS), SIX_COMMANDS)
        for forbidden in ("royal_exile", "royal_self_exile", "royal_revoke",
                          "royal_revoke_heir"):
            self.assertNotIn(forbidden, ra.ACTION_IDS)
            self.assertNotIn(forbidden, ra._ROYALTY_SELF_ACTIONS)

    def test_abdicate_and_return_strict_dialect_and_typed_codes(self):
        for action in ("royal_abdicate", "royal_request_return"):
            for bad in ({}, {"kingdom_id": "aldenreach"},
                        {"confirmed": True},
                        {"kingdom_id": "aldenreach", "confirmed": "yes"},
                        {"kingdom_id": "aldenreach", "confirmed": 1},
                        {"kingdom_id": "", "confirmed": True},
                        {"kingdom_id": None, "confirmed": True},
                        {"kingdom_id": "aldenreach", "confirmed": True,
                         "occurrence": "client-key"}):
                e = self.cmd_error(action, bad)
                self.assertEqual(e.status, 400, (action, bad, e.message))
                self.assertEqual(e.code, "invalid_input")
            # Explicit False -> typed 409 before any engine mutation.
            e = self.cmd_error(action, {"kingdom_id": "aldenreach",
                                        "confirmed": False})
            self.assertEqual((e.status, e.code), (409, "not_allowed"))
            # Well-formed from an ineligible caller -> 409 from A gate.
            e = self.cmd_error(action, {"kingdom_id": "aldenreach",
                                        "confirmed": True})
            self.assertEqual((e.status, e.code), (409, "not_allowed"))
            # Wrong kingdom for a non-member of that kingdom also refuses.
            e = self.cmd_error(action, {"kingdom_id": "norvale",
                                        "confirmed": True})
            self.assertEqual(e.status, 409)

    def test_abdicate_and_return_spec_payloads_and_eligibility_parity(self):
        base_specs = self.royal_specs()
        self.assertFalse(any(a["id"] == "royal_abdicate" for a in base_specs))
        self.assertFalse(any(a["id"] == "royal_request_return" for a in base_specs))
        self.assertFalse(any(a["id"] in ("royal_exile", "royal_self_exile")
                             for a in base_specs))

        kid = self.seat_sovereign(regency=False, age=30)
        env = self.env()
        p = env["player"]
        a_el = eng.eligibility(env, p, "royal_abdicate",
                               {"kingdom_id": kid, "confirmed": True})
        abd = [a for a in self.royal_specs() if a["id"] == "royal_abdicate"]
        self.assertEqual(len(abd), 1)
        self.assertEqual(abd[0]["kingdom_id"], kid)
        self.assertIs(abd[0]["confirmed"], True)
        self.assertEqual(abd[0]["inputs"], [])
        self.assertEqual(abd[0]["enabled"], bool(a_el["enabled"]))
        self.assertEqual(abd[0]["reason"], a_el["reason"])
        self.assertEqual(abd[0]["known_costs"], a_el["known_costs"])

        # Exiled flag via A's real exile applier -> return spec advertised.
        eng.set_exile(env, env["player"], kingdom_id=kid)
        self.svc._save(env)
        kid = eng.membership(self.env(), p.person_id)["kingdom_id"]
        r_el = eng.eligibility(self.env(), p, "royal_request_return",
                               {"kingdom_id": kid, "confirmed": True})
        ret = [a for a in self.royal_specs()
               if a["id"] == "royal_request_return"]
        self.assertEqual(len(ret), 1)
        self.assertEqual(ret[0]["kingdom_id"], kid)
        self.assertIs(ret[0]["confirmed"], True)
        self.assertEqual(ret[0]["inputs"], [])
        self.assertEqual(ret[0]["enabled"], bool(r_el["enabled"]))
        self.assertEqual(ret[0]["reason"], r_el["reason"])


class B3ExitAndReturnCommandTests(RoyaltyB3Base):
    def test_public_adult_abdicate_crown_once_private_life_and_zero_cost(self):
        kid = self.seat_sovereign(regency=False, age=32)
        before_env = self.env()
        money0 = before_env["player"].money
        # Real designation via A on self as outgoing reign: name a
        # designee if any, or rely on default; here verify plain default.
        t_count = len(eng.ensure_royalty(before_env)["transitions"])
        self.cmd("royal_abdicate", {"kingdom_id": kid, "confirmed": True})
        env = self.env()
        pid = env["player"].person_id
        m = eng.membership(env, pid)
        self.assertTrue(m["renounced"])
        self.assertIsNone(m["office"])
        self.assertFalse(m["is_sovereign"])
        st = eng.ensure_royalty(env)
        self.assertNotEqual(st["kingdoms"][kid]["sovereign_id"], pid)
        self.assertGreater(len(st["transitions"]), t_count)
        self.assertEqual(env["player"].money, money0)  # $0 free exit
        # Private economy country unchanged by crown abdication.
        self.assertEqual(env["country"], "Australia")
        # Non-sovereign afterwards: abdicate spec gone, command 409.
        self.assertFalse(any(a["id"] == "royal_abdicate"
                             for a in self.royal_specs()))
        # Permanent abdicator is never offered a misleading return tile.
        self.assertFalse(any(a["id"] == "royal_request_return"
                             for a in self.royal_specs()))
        e = self.cmd_error("royal_abdicate",
                           {"kingdom_id": kid, "confirmed": True})
        self.assertEqual((e.status, e.code), (409, "not_allowed"))

    def test_public_return_cooldown_then_never_unseats_incumbent_no_backpay(self):
        kid = self.seat_sovereign(regency=False, age=30)
        env = self.env()
        pid = env["player"].person_id
        eng.set_exile(env, env["player"], kingdom_id=kid)
        self.svc._save(env)
        env = self.env()
        incumbent = eng.ensure_royalty(env)["kingdoms"][kid]["sovereign_id"]
        self.assertNotEqual(incumbent, pid)  # exile advanced crown once

        ret_specs = [a for a in self.royal_specs()
                     if a["id"] == "royal_request_return"]
        self.assertEqual(len(ret_specs), 1)
        self.assertFalse(ret_specs[0]["enabled"])
        e = self.cmd_error("royal_request_return",
                           {"kingdom_id": kid, "confirmed": True})
        self.assertEqual((e.status, e.code), (409, "not_allowed"))

        # One elapsed age-year passes (A's cooldown clock is person.age).
        env["player"].age += 1
        money_before = env["player"].money
        self.svc._save(env)
        ret_specs2 = [a for a in self.royal_specs()
                      if a["id"] == "royal_request_return"]
        self.assertTrue(ret_specs2[0]["enabled"])
        self.assertIsNone(ret_specs2[0]["reason"])
        self.cmd("royal_request_return",
                 {"kingdom_id": kid, "confirmed": True})
        env = self.env()
        m = eng.membership(env, pid)
        self.assertFalse(m["exiled"])
        # Never unseated the incumbent or granted back-pay money.
        self.assertEqual(eng.ensure_royalty(env)["kingdoms"][kid][
            "sovereign_id"], incumbent)
        self.assertNotEqual(m["office"], "sovereign")
        self.assertEqual(env["player"].money, money_before)
        self.assertFalse(any(a["id"] == "royal_request_return"
                             for a in self.royal_specs()))
        e2 = self.cmd_error("royal_request_return",
                            {"kingdom_id": kid, "confirmed": True})
        self.assertEqual(e2.status, 409)


class B3ConditionLeavesTests(RoyaltyB3Base):
    def _ev_with_cond(self, cond, roles=None):
        ev = {
            "schema_version": 3, "id": "m12_b3_cond_test",
            "title": "Royal condition test", "text": "A royal branch.",
            "conditions": {"min_age": 0, "once_per_lifetime": False,
                           "all": [cond]},
            "choices": [
                {"id": "a", "label": "Continue", "effects": {},
                 "outcome_text": "Continued."},
                {"id": "b", "label": "Step back", "effects": {},
                 "outcome_text": "Stepped back."},
            ],
        }
        if roles is not None:
            ev["roles"] = roles
        return ev

    def test_all_eleven_leaves_registered_and_valid_examples_load(self):
        valid_nodes = [
            {"kind": "royal_member"},
            {"kind": "royal_office"},
            {"kind": "royal_office", "office": "sovereign"},
            {"kind": "royal_birthright"},
            {"kind": "royal_regency"},
            {"kind": "royal_approval_at_least", "value": 50},
            {"kind": "royal_duty_available", "duty_id": "open_community_kitchen"},
            {"kind": "royal_exiled"},
            {"kind": "royal_arc_flag", "flag": "f1"},
            {"kind": "royal_arc_flag", "flag": "f1", "scope": "house",
             "value": False},
            {"kind": "royal_sovereign"},
            {"kind": "royal_designation", "state": "valid"},
            {"kind": "royal_designation", "state": "stale"},
            {"kind": "royal_designation", "state": "none"},
            {"kind": "royal_is_designated_heir"},
        ]
        self.assertEqual(len(event_mod.ROYAL_CONDITION_KINDS), 11)
        self.assertTrue(event_mod.ROYAL_CONDITION_KINDS <=
                        event_mod.V3_CONDITION_KINDS)
        for n in valid_nodes:
            event_mod.validate_event3(self._ev_with_cond(n))
        # Role-scoped valid leaf with declared role.
        event_mod.validate_event3(self._ev_with_cond(
            {"kind": "royal_member", "role": "kin"},
            roles={"kin": {"kind": "person", "select": "player"}}))

        bad_nodes = [
            {"kind": "royal_approval_at_least", "value": -1},
            {"kind": "royal_approval_at_least", "value": 101},
            {"kind": "royal_approval_at_least", "value": True},
            {"kind": "royal_approval_at_least"},
            {"kind": "royal_duty_available", "duty_id": "not_a_duty"},
            {"kind": "royal_designation", "state": "active"},  # unpinned draft
            {"kind": "royal_designation", "state": "inactive"},
            {"kind": "royal_designation"},
            {"kind": "royal_arc_flag", "flag": ""},
            {"kind": "royal_arc_flag", "flag": "x", "scope": "kingdom"},
            {"kind": "royal_arc_flag", "flag": "x", "value": 1},
            {"kind": "royal_office", "office": "prince"},
            {"kind": "royal_member", "extra": 1},
            {"kind": "royal_member", "role": "undeclared_role"},
        ]
        for n in bad_nodes:
            with self.assertRaises(event_mod.EventValidationError, msg=n):
                event_mod.validate_event3(self._ev_with_cond(n))

    def test_ordinary_nonmember_all_leaves_fail_closed_including_none(self):
        ordinary = self.svc.new_game(
            {k: v for k, v in PROFILE.items() if k != "royal_origin"},
            self.req("ord-new"))["game_id"]
        env = self.svc._load(ordinary)
        env["player"].age = 30
        self.svc._save(env)
        fresh = GameService(self.dir)
        env = fresh._load(ordinary)
        ctx = event_mod.GameContext(env, fresh)
        pid = env["player"].person_id

        def ev(node):
            return event_mod.evaluate_v3_conditions(
                {"all": [node]}, ctx, actor_id=pid)

        for node in (
                {"kind": "royal_member"},
                {"kind": "royal_office"},
                {"kind": "royal_office", "office": "sovereign"},
                {"kind": "royal_birthright"},
                {"kind": "royal_regency"},
                {"kind": "royal_approval_at_least", "value": 0},
                {"kind": "royal_duty_available",
                 "duty_id": "open_community_kitchen"},
                {"kind": "royal_exiled"},
                {"kind": "royal_arc_flag", "flag": "anything"},
                {"kind": "royal_sovereign"},
                {"kind": "royal_designation", "state": "valid"},
                {"kind": "royal_designation", "state": "stale"},
                {"kind": "royal_designation", "state": "none"},
                {"kind": "royal_is_designated_heir"}):
            self.assertIs(ev(node), False, node)
        # No royalty memberships or kingdoms were granted/created.
        rst = env.get("royalty") or {}
        self.assertFalse(rst.get("kingdoms"))
        self.assertFalse(rst.get("members"))

    def test_member_birthright_approval_office_and_duty_available_budget(self):
        self.assertTrue(self.eval_leaf({"kind": "royal_member"}))
        self.assertTrue(self.eval_leaf({"kind": "royal_birthright"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_exiled"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_sovereign"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_office"}))
        self.assertTrue(self.eval_leaf(
            {"kind": "royal_approval_at_least", "value": eng.APPROVAL_START}))
        self.assertFalse(self.eval_leaf(
            {"kind": "royal_approval_at_least",
             "value": eng.APPROVAL_START + 1}))
        duty_node = {"kind": "royal_duty_available",
                     "duty_id": "open_community_kitchen"}
        self.assertTrue(self.eval_leaf(duty_node))
        for did in ("open_community_kitchen", "host_civic_reception",
                    "visit_harbour_hospital"):
            self.cmd("royal_duty", {"duty_id": did})
        # After 3 real public duties, A's budget disables the leaf too.
        self.assertFalse(self.eval_leaf(duty_node))
        fresh_env = GameService(self.dir)._load(self.gid)
        self.assertFalse(event_mod.evaluate_v3_conditions(
            {"all": [duty_node]}, event_mod.GameContext(fresh_env, self.svc)))

    def test_designation_valid_stale_none_and_is_designated_heir(self):
        env = self.env()
        kid = "aldenreach"
        sov_id = eng.ensure_royalty(env)["kingdoms"][kid]["sovereign_id"]
        cands = [c for c in eng.designation_candidates(env, kid)
                 if c["eligible"] and c["person_id"] != sov_id]
        self.assertTrue(cands)
        cand_pid = cands[0]["person_id"]
        sov_person = _walk_family(env)[sov_id]
        eng.designate_heir(env, sov_person, person_id=cand_pid, confirmed=True)
        self.svc._save(env)

        self.assertTrue(self.eval_leaf({"kind": "royal_designation",
                                       "state": "valid"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_designation",
                                        "state": "stale"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_designation",
                                        "state": "none"}))
        self.assertTrue(self.eval_leaf(
            {"kind": "royal_is_designated_heir"}, actor_id=cand_pid))
        self.assertFalse(self.eval_leaf(
            {"kind": "royal_is_designated_heir"}, actor_id=sov_id))

        # Disclosed member-flag fixture makes designee crown-ineligible
        # -> designation is 'stale', not 'none' (record still present).
        env = self.env()
        eng.ensure_royalty(env)["members"][cand_pid]["renounced"] = True
        self.svc._save(env)
        self.assertTrue(self.eval_leaf({"kind": "royal_designation",
                                       "state": "stale"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_designation",
                                        "state": "valid"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_designation",
                                        "state": "none"}))

        # Real A revoke -> state becomes 'none' for member (but still not
        # a non-member grant — covered by the non-member test above).
        env = self.env()
        sov_obj = _walk_family(env)[sov_id]
        eng.designate_heir(env, sov_obj, person_id=None, confirmed=True)
        self.svc._save(env)
        self.assertTrue(self.eval_leaf({"kind": "royal_designation",
                                       "state": "none"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_designation",
                                        "state": "stale"}))
        self.assertFalse(self.eval_leaf(
            {"kind": "royal_is_designated_heir"}, actor_id=cand_pid))

    def test_arc_flag_life_vs_house_scope_and_role_scoping_no_fallback(self):
        env = self.env()
        pid = env["player"].person_id
        st = eng.ensure_royalty(env)
        kid = eng.membership(env, pid)["kingdom_id"]
        st["lives"][pid]["arc_flags"]["met_mentor"] = True
        st["lives"][pid]["arc_flags"]["quiet_pact"] = False
        st["kingdoms"][kid]["arc_flags"]["house_pact"] = True
        # Pick a DIFFERENT birthright royal (the reigning sovereign).
        sov_id = st["kingdoms"][kid]["sovereign_id"]
        self.svc._save(env)

        self.assertTrue(self.eval_leaf({"kind": "royal_arc_flag",
                                       "flag": "met_mentor"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_arc_flag",
                                        "flag": "met_mentor",
                                        "scope": "house"}))
        self.assertTrue(self.eval_leaf({"kind": "royal_arc_flag",
                                       "flag": "house_pact",
                                       "scope": "house"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_arc_flag",
                                        "flag": "house_pact",
                                        "scope": "life"}))
        self.assertTrue(self.eval_leaf({"kind": "royal_arc_flag",
                                       "flag": "quiet_pact",
                                       "value": False}))

        # Role-scoped: actor is the NON-designated player; bound 'kin' is
        # designated person -> leaf checks target, not actor.
        env = self.env()
        st = eng.ensure_royalty(env)
        sov_id = st["kingdoms"][kid]["sovereign_id"]
        sov_person = _walk_family(env)[sov_id]
        cands = [c for c in eng.designation_candidates(env, kid)
                 if c["eligible"] and c["person_id"] != sov_id]
        cand_pid = cands[0]["person_id"]
        eng.designate_heir(env, sov_person, person_id=cand_pid,
                           confirmed=True)
        self.svc._save(env)
        self.assertTrue(self.eval_leaf(
            {"kind": "royal_is_designated_heir", "role": "kin"},
            actor_id=pid, bindings={"kin": cand_pid}))
        # Unbound role must NEVER fall back to actor pid (even though
        # actor IS the designated heir here).
        self.assertFalse(self.eval_leaf(
            {"kind": "royal_is_designated_heir", "role": "kin"},
            actor_id=cand_pid, bindings={}))

    def _arc_flag_ev(self, cond, eid, with_role=False):
        ev = {
            "schema_version": 3, "id": eid,
            "title": "Arc flag gate", "text": "An arc can start.",
            "conditions": {"min_age": 0, "once_per_lifetime": False,
                           "all": [cond]},
            "choices": [
                {"id": "start", "label": "Take it up", "effects": {},
                 "outcome_text": "Began."},
                {"id": "pass", "label": "Let it pass", "effects": {},
                 "outcome_text": "Passed."},
            ],
        }
        if with_role:
            ev["roles"] = {"kin": {"kind": "person", "select": "player"}}
        event_mod.validate_event3(ev)
        return ev

    def test_negative_arc_flag_ordinary_sampling_and_role_bound_nonmember(self):
        ordinary = self.svc.new_game(
            {"first_name": "Tom", "last_name": "Reed", "gender": "Male",
             "country": "Australia", "seed": 7}, self.req("ord-arc"))["game_id"]
        env = self.svc._load(ordinary)
        env["player"].age = 25
        self.svc._save(env)
        fresh = GameService(self.dir)
        env = fresh._load(ordinary)
        ctx = event_mod.GameContext(env, fresh)
        pid = env["player"].person_id

        # Codex's exact repro tree on an ordinary non-royal life.
        node = {"kind": "royal_arc_flag", "flag": "palace_arc_seen",
                "scope": "life", "value": False}
        self.assertIs(event_mod.evaluate_v3_conditions({"all": [node]}, ctx),
                      False)
        self.assertIs(event_mod.evaluate_v3_conditions(
            {"all": [{**node, "scope": "house"}]}, ctx), False)
        ev = self._arc_flag_ev(node, "m12_roy_neg_nonmember")
        got, _b = event_mod.EventEngine([ev]).sample_v3(
            random.Random(1), 25, set(), ctx, prefixes=("m12_roy_",))
        self.assertIsNone(got)  # NOT selected by production sampling

        # Role-bound nonmember target: real non-member pids from graph.
        nonroy = [p for p in ctx.people_by_id
                  if eng.membership(env, p) is None]
        self.assertTrue(nonroy)
        other = next((p for p in nonroy if p != pid), nonroy[0])
        rnode = {"kind": "royal_arc_flag", "role": "kin",
                 "flag": "palace_arc_seen", "scope": "life", "value": False}
        self._arc_flag_ev(rnode, "m12_roy_neg_role", with_role=True)
        self.assertIs(event_mod.evaluate_v3_conditions(
            {"all": [rnode]}, ctx, bindings={"kin": other}, actor_id=pid),
            False)
        # Even when the ACTOR is a royal member, a non-royal bound role
        # target still fails closed (checks target, never actor).
        royal_ctx = event_mod.GameContext(self.env(), self.svc)
        self.assertIs(event_mod.evaluate_v3_conditions(
            {"all": [rnode]}, royal_ctx, bindings={"kin": other},
            actor_id=self.env()["player"].person_id), False)

    def test_negative_arc_flag_member_absent_semantics_and_positive_sample(self):
        node = {"kind": "royal_arc_flag", "flag": "palace_arc_seen",
                "scope": "life", "value": False}
        # Legitimate royal member with ABSENT flag: value=False is True.
        self.assertIs(self.eval_leaf(node), True)
        ev = self._arc_flag_ev(node, "m12_roy_neg_member_pos")
        env = self.env()
        got, _b = event_mod.EventEngine([ev]).sample_v3(
            random.Random(1), env["player"].age, set(),
            event_mod.GameContext(env, self.svc), prefixes=("m12_roy_",))
        self.assertIsNotNone(got)  # positive royal-member sampling case
        self.assertEqual(got["id"], ev["id"])

        # Default value=True on absent member flag is False and unsampled.
        self.assertIs(self.eval_leaf({"kind": "royal_arc_flag",
                                     "flag": "palace_arc_seen"}), False)
        got2, _b2 = event_mod.EventEngine([
            self._arc_flag_ev({"kind": "royal_arc_flag",
                               "flag": "palace_arc_seen"},
                              "m12_roy_pos_absent")]).sample_v3(
            random.Random(1), env["player"].age, set(),
            event_mod.GameContext(env, self.svc), prefixes=("m12_roy_",))
        self.assertIsNone(got2)

        # Once flag explicitly set True, value=False member check is False.
        env = self.env()
        pid = env["player"].person_id
        eng.ensure_royalty(env)["lives"][pid]["arc_flags"][
            "palace_arc_seen"] = True
        self.svc._save(env)
        self.assertIs(self.eval_leaf(node), False)

    def test_sample_v3_production_sampling_respects_royal_leaves(self):
        ev = {
            "schema_version": 3, "id": "m12_roy_b3_gate_probe",
            "title": "Regency council", "text": "A supervised regency matter.",
            "conditions": {
                "min_age": 0, "once_per_lifetime": False,
                "all": [{"kind": "royal_member"}, {"kind": "royal_regency"}],
            },
            "choices": [
                {"id": "listen", "label": "Listen to advisers",
                 "effects": {}, "outcome_text": "Listened."},
                {"id": "later", "label": "Wait for later",
                 "effects": {}, "outcome_text": "Waited."},
            ],
        }
        event_mod.validate_event3(ev)
        engine = event_mod.EventEngine([ev])
        # Minor regency sovereign -> eligible in production sampling.
        self.seat_sovereign(regency=True, age=14)
        env = self.env()
        got, _b = engine.sample_v3(random.Random(3), env["player"].age,
                                   set(), event_mod.GameContext(env, self.svc),
                                   prefixes=("m12_roy_",))
        self.assertIsNotNone(got)
        self.assertEqual(got["id"], ev["id"])
        # Ordinary adult non-regency royal -> royal_regency False.
        self.seat_sovereign(regency=False, age=30)
        env2 = self.env()
        got2, _b2 = engine.sample_v3(random.Random(3), env2["player"].age,
                                     set(), event_mod.GameContext(env2, self.svc),
                                     prefixes=("m12_roy_",))
        self.assertIsNone(got2)


class B3RegencyGateTests(RoyaltyB3Base):
    def test_minor_and_regency_sovereign_official_gates_youth_duty_open(self):
        for reg_flag in (True, False):
            kid = self.seat_sovereign(regency=reg_flag, age=14)
            env = self.env()
            p = env["player"]
            m = eng.membership(env, p.person_id)
            self.assertTrue(m["is_sovereign"])
            self.assertEqual(m["office"], "sovereign")

            # Regency leaf reflects A's flag for reigning minor sovereign.
            self.assertEqual(self.eval_leaf({"kind": "royal_regency"}),
                             bool(reg_flag))
            self.assertTrue(self.eval_leaf({"kind": "royal_sovereign"}))

            # Designate/revoke official controls disabled and refuse 409.
            d_specs = [a for a in self.royal_specs()
                       if a["id"] == "royal_designate_heir"]
            for s in d_specs:
                self.assertFalse(s["enabled"])
                self.assertEqual(s["reason"], ADULT_DESIGNATE_REASON)
            e = self.cmd_error("royal_designate_heir",
                               {"person_id": None, "confirmed": True})
            self.assertEqual((e.status, e.code), (409, "not_allowed"))
            self.assertEqual(e.message, ADULT_DESIGNATE_REASON)
            cands = [c for c in eng.designation_candidates(env, kid)
                     if c["eligible"]]
            if cands:
                e2 = self.cmd_error("royal_designate_heir", {
                    "person_id": cands[0]["person_id"], "confirmed": True})
                self.assertEqual((e2.status, e2.code), (409, "not_allowed"))
                self.assertEqual(e2.message, ADULT_DESIGNATE_REASON)

            # Abdication disabled at spec and refused 409 at dispatch.
            abd = [a for a in self.royal_specs()
                   if a["id"] == "royal_abdicate"][0]
            self.assertFalse(abd["enabled"])
            self.assertEqual(abd["reason"], ABDICATE_REGENCY_REASON)
            ea = self.cmd_error("royal_abdicate",
                                {"kingdom_id": kid, "confirmed": True})
            self.assertEqual((ea.status, ea.code), (409, "not_allowed"))
            self.assertEqual(ea.message, ABDICATE_REGENCY_REASON)
            self.assertFalse(eng.membership(self.env(), p.person_id)["renounced"])

            # Supervised age-eligible youth duties remain available.
            youth_specs = {a["duty_id"]: a for a in self.royal_specs()
                           if a["id"] == "royal_duty"}
            self.assertTrue(youth_specs)
            self.assertTrue(all("cheer" in d or d in
                                ("greenhouse_charity_cuttings",
                                 "read_to_library_children",
                                 "cheer_school_sports_day")
                                for d in youth_specs))
            self.assertTrue(youth_specs["cheer_school_sports_day"]["enabled"])

    def test_regency_clears_once_via_A_hook_and_opens_abdicate_gate(self):
        kid = self.seat_sovereign(regency=True, age=17)
        env = self.env()
        pid = env["player"].person_id
        self.assertFalse(eng.clear_regency_on_adulthood(env, self.svc))
        self.assertTrue(eng.ensure_royalty(env)["kingdoms"][kid]["regency"])
        self.svc._save(env)

        env = self.env()
        env["player"].age = 18
        self.svc._save(env)
        ledger_before = len((env.get("finances") or {}).get("entries", []))
        env = self.env()
        cleared1 = eng.clear_regency_on_adulthood(env, self.svc)
        self.assertEqual(cleared1, [pid])
        self.assertFalse(eng.ensure_royalty(env)["kingdoms"][kid]["regency"])
        st = eng.ensure_royalty(env)
        self.assertEqual(st["kingdoms"][kid]["regency_cleared_generation"],
                         st["kingdoms"][kid]["office_generation"])
        self.svc._save(env)

        # Fresh reload + repeat hook: never re-clears or re-journals.
        fresh = GameService(self.dir)
        env2 = fresh._load(self.gid)
        j_before = len(env2["journal"])
        self.assertEqual(eng.clear_regency_on_adulthood(env2, fresh), [])
        self.assertEqual(len(env2["journal"]), j_before)
        self.assertFalse(eng.ensure_royalty(env2)["kingdoms"][kid]["regency"])

        # C's regency leaf and adult official spec eligibility follow.
        self.assertFalse(self.eval_leaf({"kind": "royal_regency"}))
        abd = [a for a in self.royal_specs()
               if a["id"] == "royal_abdicate"][0]
        self.assertTrue(abd["enabled"])
        self.assertIsNone(abd["reason"])
        _ = ledger_before

    def test_adult_nonregency_sovereign_regency_leaf_false(self):
        self.seat_sovereign(regency=False, age=30)
        self.assertFalse(self.eval_leaf({"kind": "royal_regency"}))
        self.assertTrue(self.eval_leaf({"kind": "royal_sovereign"}))
        self.assertTrue(self.eval_leaf({"kind": "royal_office",
                                       "office": "sovereign"}))
        self.assertFalse(self.eval_leaf({"kind": "royal_office",
                                        "office": "consort"}))


if __name__ == "__main__":
    unittest.main()
