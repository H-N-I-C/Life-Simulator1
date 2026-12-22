"""M12 Content 2 of 6 — relationships family, privacy arc and journal copy.

Serve via production v3 offer seam (v3_bindable + evaluate_v3_conditions +
EventEngine.instantiate3 / sample_v3); resolve via public
GameService.command('resolve_decision'). Real A appliers and real public
wedding flow for married-agency checks. No mocks/stubs in committed tests;
2 flag-write chain tests SKIP (PENDING A's exported set_arc_flag).

Run: python3 -m unittest tests.test_rules_royalty_content_2
"""

import copy
import hashlib
import json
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
from src.game.content import royalty as rc  # noqa: E402
from src.game.features import royalty as eng  # noqa: E402
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402
from src.appearance.integration import (  # noqa: E402
    ensure_appearance, ensure_person_id)
from src.game.features.family_graph import graph as fg  # noqa: E402
from src.lifesim_lib.lifesim_lib import Gender  # noqa: E402
from src.people.classes.partner import Partner  # noqa: E402

FAMILY = "relationships"
# Scenes that bind the actor's EXISTING adult partner/union (Codex M12
# final #3); the other two never assert a partner.
PARTNER_SCENES = {
    "m12_roy_commoner_privacy_terms",
    "m12_roy_household_invitation_quiet",
    "m12_roy_household_invitation_warm",
    "m12_roy_commoner_career_choice",
    "m12_roy_family_duty_vs_love",
    "m12_roy_divorce_pressure",
}
UNION_SCENES = {"m12_roy_divorce_pressure"}
ARC_ID = "commoner_privacy_hospitality"
EXPECTED_IDS = {
    "m12_roy_commoner_privacy_terms",
    "m12_roy_household_invitation_quiet",
    "m12_roy_household_invitation_warm",
    "m12_roy_courtship_with_a_royal",
    "m12_roy_commoner_career_choice",
    "m12_roy_family_duty_vs_love",
    "m12_roy_divorce_pressure",
    "m12_roy_sibling_rivalry_spotlight",
}


def _set_arc_flag_ready():
    return callable(getattr(eng, "set_arc_flag", None))


def _free_choices(ev):
    return [c for c in ev["choices"]
            if (c.get("cost") or {}).get("money", 0) == 0
            and "money_sampled" not in (c.get("cost") or {})
            and (c.get("effects") or {}).get("royalty") is None]


class RelationshipContentBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_loaded = event_mod.load_event_files()
        cls.family = [e for e in cls.all_loaded
                      if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}
        cls.engine = event_mod.EventEngine(cls.family)

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c2-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c2-%d-%s" % (self._n, tag)

    def make_royal_adult(self, age=26, kingdom="aldenreach", arc_flags=None):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7,
                "royal_origin": {"kingdom_id": kingdom}}
        st = self.svc.new_game(prof, self.req("ng"))
        gid = st["game_id"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        env["player"].age = age
        env["player"].money = 4000
        if arc_flags:
            rst = eng.ensure_royalty(env)
            life = rst["lives"].setdefault(pid, {"arc_flags": {}})
            life.setdefault("arc_flags", {}).update(arc_flags)
        self.svc._save(env)
        return gid

    def make_married_consenting_marriage(self):
        # Commoner adult marries in via real public visit + plan_wedding +
        # public resolve_decision; only engagement chemistry is a disclosed
        # fixture (same as A/C Batch 3 married tests) — never royalty state.
        prof = {"first_name": "Nora", "last_name": "Bell", "gender": "female",
                "country": "Australia", "seed": 7}
        st = self.svc.new_game(prof, self.req("ord-marry"))
        gid = st["game_id"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        env["player"].age = 26
        env["player"].money = 150000
        env["balances"][pid] = 150000
        self.svc._save(env)
        self.svc.command(gid, env["revision"], self.req("vis"),
                         "royal_household_visit",
                         {"kingdom_id": "aldenreach"})
        env = self.svc._load(gid)
        npc_id = env["royalty"]["lives"][pid]["introduced_npc_ids"][-1]
        npc = next(p for p in env["social_people"] if p.person_id == npc_id)
        npc.status = 1
        npc.relationship = 92
        env["player"].partner = npc
        env["player"].relations.append(npc)
        self.svc._save(env)
        plan = self.svc.command(gid, env["revision"], self.req("plan"),
                                "plan_wedding", {})
        pend = plan["pending_decision"]
        opt = next(o for o in pend["options"]
                   if o["id"].startswith("venue:") and o["enabled"])
        self.svc.command(gid, plan["revision"], self.req("wed"),
                         "resolve_decision",
                         {"decision_id": pend["id"], "option_id": opt["id"]})
        env = self.svc._load(gid)
        self.assertEqual(eng.membership(env, pid)["office"], "consort")
        return gid

    def add_commoner_partner(self, gid, married=False):
        """Disclosed fixture: one adult commoner (non-royal) partner with
        a real graph relationship edge (+ an active marriage union when
        married) — never royalty state."""
        env = self.svc._load(gid)
        p = env["player"]
        npc = Partner(29, Gender.Male, 50, 50, 80, 0)
        npc.status = 2 if married else 0
        ensure_person_id(npc)
        ensure_appearance(npc)
        env.setdefault("social_people", []).append(npc)
        p.partner = npc
        p.relations.append(npc)
        fg.start_relationship(env["graph"], p, npc, "committed",
                              {"satisfaction": 70, "trust": 70,
                               "chemistry": 60}, 0)
        if married:
            fg.form_union(env["graph"], p, npc, "marriage",
                          {"status": "recognized", "basis": "registration",
                           "jurisdiction_id": "jur-neutral-default",
                           "law_version": 1}, 0)
        self.svc._save(env)
        self.assertIsNone(eng.membership(env, npc.person_id))
        return npc.person_id

    def set_partner_flag(self, gid, flag, partner_id, value=True):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        life = eng.ensure_royalty(env)["lives"].setdefault(
            pid, {"arc_flags": {}})
        life.setdefault("arc_flags", {})[
            event_mod.royal_partner_flag(flag, partner_id)] = value
        self.svc._save(env)

    def admitted(self, gid):
        env = self.svc._load(gid)
        ctx = event_mod.GameContext(env, self.svc)
        pid = env["player"].person_id
        out = set()
        for ev in self.family:
            b = event_mod.v3_bindable(ev, pid, ctx)
            if b is not None and event_mod.evaluate_v3_conditions(
                    ev["conditions"], ctx, b, pid):
                out.add(ev["id"])
        return out

    def offer(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        bindings = event_mod.v3_bindable(ev, pid, ctx)
        self.assertIsNotNone(bindings)
        self.assertTrue(event_mod.evaluate_v3_conditions(
            ev.get("conditions") or {}, ctx, bindings, pid), ev["id"])
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(23), ctx,
            prebound=bindings)
        env["next_decision_num"] += 1
        env["pending"] = pending
        self.svc._save(env)
        return pending

    def resolve_choice(self, gid, pending, ev, choice_id):
        idx = next(i for i, c in enumerate(ev["choices"])
                   if c["id"] == choice_id)
        opt_id = pending["options"][idx]["id"]
        self.svc.command(
            gid, self.svc._load(gid)["revision"], self.req("res"),
            "resolve_decision",
            {"decision_id": pending["id"], "option_id": opt_id})
        return self.svc._load(gid)


class RelationshipInventoryAndArcTests(RelationshipContentBase):
    def test_eight_distinct_templates_copy_and_partner_agency_invariants(self):
        self.assertEqual(len(self.family), 8)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        blocklist = rc.REAL_HOUSE_BLOCKLIST
        forbidden_effects = {
            "divorce", "lose_partner", "gain_partner", "end_relationship",
            "end_union", "offer", "respond", "chemistry",
        }
        for e in self.family:
            self.assertTrue(e["id"].startswith("m12_roy_"))
            self.assertEqual(e["family"], FAMILY)
            self.assertEqual(e["conditions"]["min_age"], 18)
            self.assertEqual(e["conditions"]["once_per_lifetime"], True)
            # Positive membership leaf, never outer not-exile alone.
            self.assertIn({"kind": "royal_member"}, e["conditions"]["all"])
            self.assertNotIn("requires", e["conditions"])
            self.assertGreaterEqual(len(e["choices"]), 3)
            pure_free = [c for c in _free_choices(e)
                         if not (c.get("effects") or {})]
            self.assertTrue(pure_free, e["id"])
            substantive = [c for c in e["choices"] if c not in pure_free]
            self.assertGreaterEqual(len(substantive), 2)
            sigs = {json.dumps(c.get("effects"), sort_keys=True)
                    for c in substantive}
            self.assertEqual(len(sigs), len(substantive))
            for c in e["choices"]:
                eff = c.get("effects") or {}
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0)
                self.assertFalse(forbidden_effects & set(eff.keys()),
                                 (e["id"], c["id"]))
                roy = eff.get("royalty")
                if roy is not None:
                    self.assertIn(roy["op"], ("arc_flag", "approval"))
            texts = [e["title"], e["text"]]
            for c in e["choices"]:
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                self.assertNotIn("c2_", t)
                self.assertNotIn("m12_", t)
                self.assertNotIn("House House", t)
                self.assertNotIn("fictional", t.lower())
                for bad in blocklist:
                    self.assertNotIn(bad, t.lower())

    def test_domain_ops_reject_client_occurrence_and_bad_deltas(self):
        base = self.by_id["m12_roy_courtship_with_a_royal"]
        for bad in ({"op": "approval", "delta": 4, "occurrence": "client"},
                    {"op": "arc_flag", "flag": "x", "occurrence": "client"},
                    {"op": "arc_flag", "flag": "x", "value": 0}):
            ev = copy.deepcopy(base)
            ev["id"] = "m12_roy_c2_bad_op"
            ev["choices"][0]["effects"] = {"royalty": bad}
            with self.assertRaises(event_mod.EventValidationError):
                event_mod.validate_event3(ev)

    def test_arcs_json_holds_both_arcs_and_relationship_parity(self):
        all_arcs = rc.arcs()
        ids = [a["arc_id"] for a in all_arcs]
        self.assertIn("first_walk_to_mentor", ids)
        self.assertIn(ARC_ID, ids)
        arc = next(a for a in all_arcs if a["arc_id"] == ARC_ID)
        self.assertEqual(arc["family"], FAMILY)
        self.assertEqual(set(arc["nodes"]), {
            "m12_roy_commoner_privacy_terms",
            "m12_roy_household_invitation_quiet",
            "m12_roy_household_invitation_warm"})
        start = self.by_id[arc["start_event_id"]]
        for b in arc["branches"]:
            ch = next(c for c in start["choices"]
                      if c["id"] == b["from_choice_id"])
            roy = ch["effects"]["royalty"]
            self.assertEqual(roy["op"], "arc_flag")
            self.assertEqual(roy["flag"], b["sets_flag"])
            self.assertTrue(roy["value"])
            # Agreement is keyed to the bound partner, not the life.
            self.assertEqual(roy["partner_role"], "partner")
            follow = self.by_id[b["opens_event_id"]]
            self.assertIn({"kind": "royal_arc_flag",
                           "flag": b["sets_flag"], "value": True,
                           "partner_role": "partner"},
                          follow["conditions"]["all"])
            fids = [c["id"] for c in follow["choices"]]
            for cid in b["later_choices"]:
                self.assertIn(cid, fids)
        dch = next(c for c in start["choices"]
                   if c["id"] == arc["decline_choice_id"])
        self.assertEqual(dch["effects"], {})


class RelationshipProductionTests(RelationshipContentBase):
    def _fixture_for(self, eid, kingdom="aldenreach"):
        gid = self.make_royal_adult(27, kingdom=kingdom)
        if eid in PARTNER_SCENES:
            partner_id = self.add_commoner_partner(
                gid, married=eid in UNION_SCENES)
            flag = {
                "m12_roy_household_invitation_quiet": "c2_privacy_close",
                "m12_roy_household_invitation_warm": "c2_privacy_open",
            }.get(eid)
            if flag:
                self.set_partner_flag(gid, flag, partner_id)
        return gid

    def test_all_eight_sampleable_free_exit_public_no_marriage_change(self):
        kingdoms = ["aldenreach", "norvale", "caelmere"]
        for i, ev in enumerate(sorted(self.family, key=lambda x: x["id"])):
            gid = self._fixture_for(ev["id"], kingdoms[i % 3])
            env = self.svc._load(gid)
            got, _ = event_mod.EventEngine([ev]).sample_v3(
                random.Random(7), env["player"].age, set(),
                event_mod.GameContext(env, self.svc))
            self.assertIsNotNone(got, ev["id"])
            pending = self.offer(ev, gid)
            self.assertEqual(len(pending["options"]), 3)
            free_id = next(c["id"] for c in _free_choices(ev)
                           if not (c.get("effects") or {}))
            free_idx = next(i for i, c in enumerate(ev["choices"])
                            if c["id"] == free_id)
            self.assertTrue(pending["options"][free_idx]["enabled"])
            self.assertIsNone(pending["options"][free_idx]["reason"])
            before = self.svc._load(gid)
            pid = before["player"].person_id
            m0, s0 = before["player"].money, before["player"].stress
            ms0 = getattr(before["player"], "marital_status", None)
            partner0 = (before["player"].partner.person_id
                        if before["player"].partner is not None else None)
            a0 = (eng.ensure_royalty(before)["lives"].get(pid) or {}).get(
                "approval", eng.APPROVAL_START)
            after = self.resolve_choice(gid, pending, ev, free_id)
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, m0)
            self.assertEqual(after["player"].stress, s0)
            self.assertEqual(getattr(after["player"], "marital_status", None), ms0)
            self.assertEqual(
                after["player"].partner.person_id
                if after["player"].partner is not None else None, partner0)
            life = eng.ensure_royalty(after)["lives"].get(pid) or {}
            self.assertEqual(life.get("approval", eng.APPROVAL_START), a0)
            self.assertEqual(after["last_decision_outcome"]["text"],
                             next(c["outcome_text"] for c in ev["choices"]
                                  if c["id"] == free_id))

    def test_five_live_approval_choices_once_and_repeat_refused(self):
        cases = [
            ("m12_roy_household_invitation_quiet", "offer_tiny_tea_for_two", 2),
            ("m12_roy_courtship_with_a_royal", "ask_for_formal_introductions", 2),
            ("m12_roy_commoner_career_choice", "talk_travel_without_pressuring", 2),
            ("m12_roy_family_duty_vs_love", "ask_elders_for_patience", 2),
            ("m12_roy_sibling_rivalry_spotlight", "refuse_the_contest_publicly", 3),
        ]
        for eid, cid, delta in cases:
            gid = self._fixture_for(eid)
            ev = self.by_id[eid]
            before = self.svc._load(gid)
            pid = before["player"].person_id
            a0 = (eng.ensure_royalty(before)["lives"].get(pid) or {}).get(
                "approval", eng.APPROVAL_START)
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            ms0 = getattr(before["player"], "marital_status", None)
            pending = self.offer(ev, gid)
            idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
            self.assertTrue(pending["options"][idx]["enabled"])
            after = self.resolve_choice(gid, pending, ev, cid)
            self.assertIsNone(after["pending"])
            self.assertEqual(eng.ensure_royalty(after)["lives"][pid]["approval"],
                             a0 + delta)
            self.assertEqual(after["player"].money, 4000)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)), led0)
            self.assertEqual(getattr(after["player"], "marital_status", None), ms0)
            with self.assertRaises(GameError):
                self.svc.command(
                    gid, after["revision"], self.req("dup"),
                    "resolve_decision",
                    {"decision_id": pending["id"],
                     "option_id": pending["options"][idx]["id"]})
            self.assertEqual(
                eng.ensure_royalty(self.svc._load(gid))["lives"][pid]["approval"],
                a0 + delta)

    def test_real_married_commoner_consent_and_relationship_never_forced(self):
        gid = self.make_married_consenting_marriage()
        pid = self.svc._load(gid)["player"].person_id

        def check_ev(ev):
            env0 = self.svc._load(gid)
            partner0 = env0["player"].partner.person_id if env0["player"].partner else None
            ms0 = getattr(env0["player"], "marital_status", None)
            rel0 = getattr(env0["player"].partner, "relationship", None) \
                if env0["player"].partner else None
            pending = self.offer(ev, gid)
            # Resolve a live approval choice where present, else pure free.
            appr = next((c["id"] for c in ev["choices"]
                         if (c.get("effects") or {}).get("royalty", {}).get("op") == "approval"),
                        None)
            chosen = appr or next(c["id"] for c in _free_choices(ev))
            after = self.resolve_choice(gid, pending, ev, chosen)
            partner = after["player"].partner
            self.assertIsNotNone(partner)
            self.assertEqual(partner.person_id, partner0)
            self.assertEqual(getattr(after["player"], "marital_status", None), ms0)
            if rel0 is not None:
                self.assertEqual(getattr(partner, "relationship", None), rel0)
            m = eng.membership(after, pid)
            self.assertEqual(m["entry_route"], "marriage")
            self.assertFalse(m["renounced"])

        # The player is the commoner who married in; the spouse is
        # royal-born, so "your commoner partner" scenes never serve —
        # only the real-marriage scene does.
        admitted = self.admitted(gid)
        self.assertIn("m12_roy_divorce_pressure", admitted)
        for eid in ("m12_roy_commoner_privacy_terms",
                    "m12_roy_commoner_career_choice",
                    "m12_roy_family_duty_vs_love"):
            self.assertNotIn(eid, admitted)
        check_ev(self.by_id["m12_roy_divorce_pressure"])
        env = self.svc._load(gid)
        spouse = env["player"].partner.person_id
        self.set_partner_flag(gid, "c2_privacy_close", spouse)
        self.assertNotIn("m12_roy_household_invitation_quiet",
                         self.admitted(gid))

        final_env = self.svc._load(gid)
        self.assertIsNotNone(final_env["player"].partner)
        # Neither forced nor blocked: ordinary public divorce authority
        # still works normally after our relationship events resolve.
        self.svc.command(gid, final_env["revision"], self.req("real-div"),
                         "divorce", {})
        post_div = self.svc._load(gid)
        self.assertIsNone(eng.membership(post_div, pid)["office"])
        self.assertTrue(eng.membership(post_div, pid)["courtesy_style"])

    def test_nonmembers_fail_closed_across_adult_ages_and_ops(self):
        for age in (18, 25, 40):
            st = self.svc.new_game(
                {"first_name": "Tom", "last_name": "Reed", "gender": "Male",
                 "country": "Australia", "seed": 7}, self.req("ord"))
            gid = st["game_id"]
            env = self.svc._load(gid)
            env["player"].age = age
            self.svc._save(env)
            env = self.svc._load(gid)
            ctx = event_mod.GameContext(env, self.svc)
            pid = env["player"].person_id
            for ev in self.family:
                self.assertFalse(event_mod.evaluate_v3_conditions(
                    ev["conditions"], ctx, {}, pid), (age, ev["id"]))
            got, _ = self.engine.sample_v3(
                random.Random(9), age, set(), ctx, prefixes=("m12_roy_",))
            self.assertIsNone(got)
            vals = list({__import__("json").dumps(
                c["effects"]["royalty"], sort_keys=True): c["effects"]["royalty"]
                for e2 in self.family for c in e2["choices"]
                if (c.get("effects") or {}).get("royalty")}.values())
            for val in vals:
                ok, _why = ra.royalty_op_eligibility(env, env["player"], val)
                self.assertFalse(ok, (age, val))

    def test_arc_flag_serve_fail_closed_and_free_always_enabled(self):
        ev = self.by_id["m12_roy_commoner_privacy_terms"]
        gid = self.make_royal_adult(28)
        self.add_commoner_partner(gid)
        pending = self.offer(ev, gid)
        arc_opts = [pending["options"][i] for i, c in enumerate(ev["choices"])
                    if (c.get("effects") or {}).get("royalty", {}).get("op") == "arc_flag"]
        self.assertEqual(len(arc_opts), 2)
        if _set_arc_flag_ready():
            self.assertTrue(all(o["enabled"] for o in arc_opts))
        else:
            self.assertTrue(all(not o["enabled"] and o["reason"] for o in arc_opts))
        free_idx = next(i for i, c in enumerate(ev["choices"])
                        if c["id"] == "take_time_before_deciding")
        self.assertTrue(pending["options"][free_idx]["enabled"])

    def test_privacy_flags_life_scoped_never_leak_to_heir_or_successor(self):
        gid = self.make_royal_adult(26)
        partner_id = self.add_commoner_partner(gid)
        self.set_partner_flag(gid, "c2_privacy_close", partner_id)
        ev2 = self.by_id["m12_roy_household_invitation_quiet"]
        env = self.svc._load(gid)
        ctx = event_mod.GameContext(env, self.svc)
        pid = env["player"].person_id
        b = {"actor": pid, "partner": partner_id}
        self.assertTrue(event_mod.evaluate_v3_conditions(ev2["conditions"], ctx, b, pid))
        other_pid = eng.ensure_royalty(env)["kingdoms"]["aldenreach"]["sovereign_id"]
        self.assertNotEqual(other_pid, pid)
        self.assertFalse(event_mod.evaluate_v3_conditions(
            ev2["conditions"], ctx, {"actor": other_pid, "partner": partner_id},
            other_pid))
        # once_per_lifetime seen id prevents replaying privacy start.
        got, _ = event_mod.EventEngine([
            self.by_id["m12_roy_commoner_privacy_terms"]]).sample_v3(
            random.Random(1), 26, {"m12_roy_commoner_privacy_terms"}, ctx)
        self.assertIsNone(got)


@unittest.skipUnless(_set_arc_flag_ready(),
                     "A's frozen set_arc_flag seam is not exported yet (PENDING A)")
class RelationshipSetArcFlagChainTests(RelationshipContentBase):
    def test_quiet_and_open_branches_open_only_their_own_invitation(self):
        ev1 = self.by_id["m12_roy_commoner_privacy_terms"]
        ev2 = self.by_id["m12_roy_household_invitation_quiet"]
        ev3 = self.by_id["m12_roy_household_invitation_warm"]
        ga = self.make_royal_adult(26)
        partner_a = self.add_commoner_partner(ga)
        pa = self.offer(ev1, ga)
        self.assertEqual(pa["bindings"]["partner"], partner_a)
        self.resolve_choice(ga, pa, ev1, "choose_quiet_boundaries")
        env_a = GameService(self.dir)._load(ga)
        flags_a = eng.ensure_royalty(env_a)["lives"][env_a["player"].person_id]["arc_flags"]
        self.assertIs(flags_a["c2_privacy_close@" + partner_a], True)
        self.assertNotIn("c2_privacy_close", flags_a)
        got_a, _ = event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(env_a, GameService(self.dir)))
        self.assertIsNotNone(got_a)
        self.assertEqual(got_a["id"], ev2["id"])
        self.assertIsNone(event_mod.EventEngine([ev1]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(env_a, GameService(self.dir)))[0])

        gb = self.make_royal_adult(26, kingdom="norvale")
        self.add_commoner_partner(gb)
        pb = self.offer(ev1, gb)
        self.resolve_choice(gb, pb, ev1, "choose_warm_open_dinners")
        env_b = self.svc._load(gb)
        got_b, _ = event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(env_b, self.svc))
        self.assertIsNotNone(got_b)
        self.assertEqual(got_b["id"], ev3["id"])

    def test_free_decline_sets_no_boundary_and_opens_neither_invitation(self):
        ev1 = self.by_id["m12_roy_commoner_privacy_terms"]
        ev2 = self.by_id["m12_roy_household_invitation_quiet"]
        ev3 = self.by_id["m12_roy_household_invitation_warm"]
        gid = self.make_royal_adult(26, kingdom="caelmere")
        self.add_commoner_partner(gid)
        p = self.offer(ev1, gid)
        self.resolve_choice(gid, p, ev1, "take_time_before_deciding")
        env = self.svc._load(gid)
        flags = (eng.ensure_royalty(env)["lives"].get(env["player"].person_id) or {}).get("arc_flags", {})
        self.assertFalse(any(k.startswith("c2_privacy_") for k in flags))
        self.assertIsNone(event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(env, self.svc))[0])


class RelationshipStateTests(RelationshipContentBase):
    """Codex M12 final #3: scenes follow REAL relationship state."""
    NEUTRAL = {"m12_roy_courtship_with_a_royal",
               "m12_roy_sibling_rivalry_spotlight"}

    def test_single_royal_gets_no_partner_scene(self):
        gid = self.make_royal_adult(27)
        self.assertEqual(self.admitted(gid), self.NEUTRAL)
        env = self.svc._load(gid)
        ctx = event_mod.GameContext(env, self.svc)
        for eid in PARTNER_SCENES:
            self.assertIsNone(event_mod.v3_bindable(
                self.by_id[eid], env["player"].person_id, ctx), eid)
        got, _ = event_mod.EventEngine(
            [self.by_id[e] for e in PARTNER_SCENES]).sample_v3(
            random.Random(3), 27, set(), ctx)
        self.assertIsNone(got)

    def test_dating_binds_partner_but_never_marriage_scene(self):
        gid = self.make_royal_adult(27)
        partner_id = self.add_commoner_partner(gid)
        self.assertEqual(self.admitted(gid), self.NEUTRAL | {
            "m12_roy_commoner_privacy_terms",
            "m12_roy_commoner_career_choice",
            "m12_roy_family_duty_vs_love"})
        pending = self.offer(self.by_id["m12_roy_commoner_career_choice"], gid)
        self.assertEqual(pending["bindings"]["partner"], partner_id)
        name = self.svc._load(gid)["player"].partner.name
        self.assertIn(name, pending["text"])
        self.assertNotIn("{person:", pending["text"])

    def test_married_commoner_partner_admits_marriage_scene(self):
        gid = self.make_royal_adult(27)
        spouse = self.add_commoner_partner(gid, married=True)
        self.assertEqual(self.admitted(gid), self.NEUTRAL | {
            "m12_roy_commoner_privacy_terms",
            "m12_roy_commoner_career_choice",
            "m12_roy_family_duty_vs_love",
            "m12_roy_divorce_pressure"})
        pending = self.offer(self.by_id["m12_roy_divorce_pressure"], gid)
        self.assertEqual(pending["bindings"]["partner"], spouse)

    def test_divorced_and_broken_up_close_every_partner_scene(self):
        gid = self.make_royal_adult(27)
        spouse = self.add_commoner_partner(gid, married=True)
        self.set_partner_flag(gid, "c2_privacy_close", spouse)
        self.assertIn("m12_roy_household_invitation_quiet", self.admitted(gid))
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("div"), "divorce", {})
        self.assertEqual(self.admitted(gid), self.NEUTRAL)

        gid2 = self.make_royal_adult(27, kingdom="norvale")
        partner_id = self.add_commoner_partner(gid2)
        self.set_partner_flag(gid2, "c2_privacy_open", partner_id)
        self.assertIn("m12_roy_household_invitation_warm", self.admitted(gid2))
        env = self.svc._load(gid2)
        self.svc.command(gid2, env["revision"], self.req("bu"), "break_up", {})
        self.assertEqual(self.admitted(gid2), self.NEUTRAL)

    def test_replacement_partner_never_inherits_prior_agreement(self):
        ev1 = self.by_id["m12_roy_commoner_privacy_terms"]
        ev2 = self.by_id["m12_roy_household_invitation_quiet"]
        gid = self.make_royal_adult(27)
        first = self.add_commoner_partner(gid)
        p = self.offer(ev1, gid)
        if not _set_arc_flag_ready():
            self.skipTest("set_arc_flag PENDING A")
        self.resolve_choice(gid, p, ev1, "choose_quiet_boundaries")
        self.assertIn(ev2["id"], self.admitted(gid))
        self.assertNotIn(ev1["id"], self.admitted(gid))
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("bu"), "break_up", {})
        second = self.add_commoner_partner(gid)
        self.assertNotEqual(first, second)
        admitted = self.admitted(gid)
        self.assertNotIn(ev2["id"], admitted)
        self.assertNotIn("m12_roy_household_invitation_warm", admitted)
        # The new partner starts from a clean slate (own terms).
        self.assertIn(ev1["id"], admitted)
        flags = eng.ensure_royalty(self.svc._load(gid))["lives"][
            self.svc._load(gid)["player"].person_id]["arc_flags"]
        self.assertIs(flags.get("c2_privacy_close@" + first), True)
        self.assertNotIn("c2_privacy_close@" + second, flags)

    def test_partner_role_validation_fails_closed(self):
        base = copy.deepcopy(self.by_id["m12_roy_household_invitation_quiet"])
        base["id"] = "m12_roy_c2_bad_partner_role"
        for bad_role in ("actor", "ghost"):
            ev = copy.deepcopy(base)
            ev["conditions"]["all"][-1]["partner_role"] = bad_role
            with self.assertRaises(event_mod.EventValidationError):
                event_mod.validate_event3(ev)
        ev = copy.deepcopy(base)
        ev["choices"][0]["effects"]["royalty"]["partner_role"] = "ghost"
        with self.assertRaises(event_mod.EventValidationError):
            event_mod.validate_event3(ev)


class CommonerMarriesInTests(RelationshipContentBase):
    """codex-m12-final-rereview-r1 #3: a commoner who marries in through
    the REAL wedding path becomes a consort (royal member) but is still a
    commoner by birth, so the commoner-partner scenes keep serving."""

    def test_real_wedding_keeps_commoner_scenes(self):
        gid = self.make_royal_adult(28)
        partner_id = self.add_commoner_partner(gid)
        env = self.svc._load(gid)
        env["player"].partner.status = 1  # engaged (disclosed fixture)
        env["player"].partner.relationship = 90
        env["player"].money = 50000
        env["balances"][env["player"].person_id] = 50000
        self.svc._save(env)
        self.set_partner_flag(gid, "c2_privacy_close", partner_id)
        before = self.admitted(gid)
        self.assertIn("m12_roy_household_invitation_quiet", before)
        env = self.svc._load(gid)
        plan = self.svc.command(gid, env["revision"], self.req("plan"),
                                "plan_wedding", {})
        pend = plan["pending_decision"]
        opt = next(o for o in pend["options"]
                   if o["id"].startswith("venue:") and o["enabled"])
        self.svc.command(gid, plan["revision"], self.req("wed"),
                         "resolve_decision",
                         {"decision_id": pend["id"], "option_id": opt["id"]})
        env = self.svc._load(gid)
        mem = eng.membership(env, partner_id)
        self.assertEqual(mem["office"], "consort")
        self.assertFalse(mem["birthright"])
        after = self.admitted(gid)
        self.assertIn("m12_roy_household_invitation_quiet", after)
        self.assertIn("m12_roy_divorce_pressure", after)


if __name__ == "__main__":
    unittest.main()
