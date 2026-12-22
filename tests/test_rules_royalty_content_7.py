"""M12 Codex final #2/#4 — designated-heir event templates and exile replay.

Serve through the production v3 offer seam (v3_bindable +
evaluate_v3_conditions + EventEngine.instantiate3) and resolve through the
public GameService 'resolve_decision' command with the player's submitted
`inputs` (explicit boolean confirmation). Exile replay re-enters the
registered royalty domain with the SAME trusted occurrence (disclosed
replay probe), including after a public return and a fresh-service reload.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_rules_royalty_content_7
"""

import copy
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tests.test_rules_royalty_content_6 import (  # noqa: E402
    SuccessionContentBase)
from src.game import events as event_mod  # noqa: E402
from src.game.context import RuleContext  # noqa: E402
from src.game.features import royalty as eng  # noqa: E402
from src.game.features.legacy.wills import write_will  # noqa: E402
from src.game.features.royalty.authority import _walk_family  # noqa: E402
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

NAME = "m12_roy_weighing_an_heir"
CHANGE = "m12_roy_reconsidering_the_heir"
REVOKE = "m12_roy_withdrawing_the_name"
FALLBACK = "m12_roy_line_falls_back"
YES = {"confirmed": True}


class DesignationBase(SuccessionContentBase):
    def sovereign_with_children(self, n=2):
        gid = self.new_life(age=40)
        self.seat(gid, False, 40)
        kids = [self.add_child(gid, "Kid%d" % i, 20 - i) for i in range(n)]
        return gid, kids

    def first_eligible(self, gid, exclude=()):
        """A's canonical-preorder first eligible candidate (what the
        royal_designation_candidate predicate binds)."""
        env = self.svc._load(gid)
        return next(r["person_id"] for r in eng.designation_candidates(
            env, self.kid(env)) if r["eligible"]
            and r["person_id"] not in exclude)

    def designation(self, env):
        return eng.ensure_royalty(env)["kingdoms"][self.kid(env)][
            "designation"]

    def designate(self, gid, pid):
        env = self.svc._load(gid)
        eng.designate_heir(env, env["player"], person_id=pid, confirmed=True)
        self.svc._save(env)

    def exile_person(self, gid, pid):
        env = self.svc._load(gid)
        person = _walk_family(env)[pid]
        eng.set_exile(env, person, kingdom_id=self.kid(env))
        self.svc._save(env)

    def resolve_in(self, gid, pending, ev, cid, inputs=None):
        idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
        payload = {"decision_id": pending["id"],
                   "option_id": pending["options"][idx]["id"]}
        if inputs is not None:
            payload["inputs"] = inputs
        self.svc.command(gid, self.svc._load(gid)["revision"],
                         self.req("res"), "resolve_decision", payload)
        return self.svc._load(gid)

    def option(self, pending, ev, cid):
        idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
        return pending["options"][idx]


class DesignationInventoryTests(DesignationBase):
    def test_three_designation_templates_plus_fallback(self):
        designating = {}
        for ev in self.family:
            for c in ev["choices"]:
                roy = c["effects"]["royalty"]
                if roy["op"] != "designate":
                    continue
                designating.setdefault(ev["id"], []).append(roy)
                self.assertEqual(c["inputs"], [{
                    "id": "confirmed", "type": "boolean", "required": True,
                    "label": "I confirm changing the crown heir designation"}])
            if ev["id"] in designating:
                cond = ev["conditions"]
                self.assertGreaterEqual(cond["min_age"], 18)
                self.assertIn({"kind": "royal_sovereign"}, cond["all"])
                self.assertIn({"not": {"kind": "royal_regency"}}, cond["all"])
                free = next(c for c in ev["choices"]
                            if c["id"] == ev["free_alternative"])
                self.assertNotIn("inputs", free)
        self.assertEqual(set(designating), {NAME, CHANGE, REVOKE, FALLBACK})
        self.assertEqual(designating[NAME], [{"op": "designate",
                                              "role": "heir"}])
        self.assertEqual(designating[CHANGE], [{"op": "designate",
                                                "role": "heir"}])
        self.assertEqual(designating[REVOKE], [{"op": "designate",
                                                "revoke": True}])
        self.assertIn({"kind": "royal_designation", "state": "stale"},
                      self.by_id[FALLBACK]["conditions"]["all"])
        self.assertGreaterEqual(
            len([e for e in self.all_loaded if e["id"].startswith("m12_")]),
            50)


class DesignationEventTests(DesignationBase):
    def test_name_heir_with_confirmation_keeps_private_will(self):
        gid, (_a, b) = self.sovereign_with_children()
        env = self.svc._load(gid)
        write_will(env, env["player"], heir_id=b)
        self.svc._save(env)
        before = self.svc._load(gid)
        will0 = copy.deepcopy(before.get("legacy"))
        ev = self.by_id[NAME]
        self.assertTrue(self.eligible(ev, gid))
        a = self.first_eligible(gid)
        pending = self.offer(ev, gid)
        self.assertEqual(pending["bindings"]["heir"], a)
        self.assertTrue(self.option(pending, ev, "name_heir_now")["enabled"])
        after = self.resolve_in(gid, pending, ev, "name_heir_now", YES)
        self.assertIsNone(after["pending"])
        self.assertEqual(self.designation(after)["person_id"], a)
        self.assertEqual(after.get("legacy"), will0)
        self.assertEqual(after["player"].money, before["player"].money)
        pid = after["player"].person_id
        self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)),
                         len(Ledger(before).entries_for(owner_id=pid)))
        self.assertEqual(eng.effective_successor(
            after, self.kid(after))["basis"], "designated")
        # Reload keeps the designation; the scene is not served again.
        env = GameService(self.svc.save_dir)._load(gid)
        self.assertEqual(self.designation(env)["person_id"], a)
        self.assertFalse(self.eligible(ev, gid))

    def test_confirmation_missing_nonbool_false_refused_before_mutation(self):
        gid, _kids = self.sovereign_with_children()
        a = self.first_eligible(gid)
        ev = self.by_id[NAME]
        pending = self.offer(ev, gid)
        rev = self.svc._load(gid)["revision"]
        for inputs, status in ((None, 400), ({}, 400),
                               ({"confirmed": "yes"}, 400),
                               ({"confirmed": False}, 409)):
            with self.assertRaises(GameError) as cm:
                self.resolve_in(gid, pending, ev, "name_heir_now", inputs)
            self.assertEqual(cm.exception.status, status, inputs)
            env = self.svc._load(gid)
            self.assertIsNone(self.designation(env))
            self.assertEqual(env["pending"]["id"], pending["id"])
            self.assertEqual(env["revision"], rev)
        after = self.resolve_in(gid, pending, ev, "name_heir_now", YES)
        self.assertEqual(self.designation(after)["person_id"], a)

    def test_minor_and_regency_sovereign_refused(self):
        gid = self.new_life(age=15)
        self.seat(gid, True, 15)
        a = self.add_child(gid, "Kid", 1)
        env = self.svc._load(gid)
        for eid in (NAME, CHANGE, REVOKE, FALLBACK):
            self.assertFalse(self.eligible(self.by_id[eid], gid), eid)
        ok, why = ra.royalty_op_eligibility(
            env, env["player"], {"op": "designate", "person_id": a})
        self.assertFalse(ok)
        self.assertTrue(why)
        ok, _ = ra.royalty_op_eligibility(
            env, env["player"], {"op": "designate", "person_id": None})
        self.assertFalse(ok)
        # An adult sovereign still under a regency flag is refused too.
        gid2, (a2, _b2) = self.sovereign_with_children()
        self.seat(gid2, True, 40)
        env = self.svc._load(gid2)
        ok, _ = ra.royalty_op_eligibility(
            env, env["player"], {"op": "designate", "person_id": a2})
        self.assertFalse(ok)
        self.assertFalse(self.eligible(self.by_id[NAME], gid2))

    def test_ineligible_and_stale_targets_refused(self):
        gid, (a, _b) = self.sovereign_with_children()
        env = self.svc._load(gid)
        spouse = next(r["person_id"] for r in eng.designation_candidates(
            env, self.kid(env)) if not r["eligible"]) \
            if any(not r["eligible"] for r in eng.designation_candidates(
                env, self.kid(env))) else None
        if spouse is not None:
            ok, _ = ra.royalty_op_eligibility(
                env, env["player"], {"op": "designate", "person_id": spouse})
            self.assertFalse(ok)
        ok, why = ra.royalty_op_eligibility(
            env, env["player"], {"op": "designate", "role": "heir"})
        self.assertFalse(ok)
        self.assertIn("eligible", why)
        # Stale: the bound candidate is exiled after the offer was served.
        ev = self.by_id[NAME]
        pending = self.offer(ev, gid)
        a = pending["bindings"]["heir"]
        self.assertEqual(a, self.first_eligible(gid))
        self.exile_person(gid, a)
        with self.assertRaises(GameError) as cm:
            self.resolve_in(gid, pending, ev, "name_heir_now", YES)
        self.assertEqual(cm.exception.status, 409)
        self.assertIsNone(self.designation(self.svc._load(gid)))
        # Free keep-current exit still resolves.
        after = self.resolve_in(gid, pending, ev, ev["free_alternative"])
        self.assertIsNone(after["pending"])

    def test_change_then_explicit_null_revoke(self):
        gid, (a, b) = self.sovereign_with_children()
        self.designate(gid, a)
        ev = self.by_id[CHANGE]
        self.assertTrue(self.eligible(ev, gid))
        self.assertFalse(self.eligible(self.by_id[NAME], gid))
        pending = self.offer(ev, gid)
        b = self.first_eligible(gid, exclude=(a,))
        self.assertEqual(pending["bindings"]["heir"], b)
        after = self.resolve_in(gid, pending, ev, "name_new_heir", YES)
        des = self.designation(after)
        self.assertEqual(des["person_id"], b)
        self.assertEqual(des["audit"][-1]["action"], "changed")
        ev = self.by_id[REVOKE]
        pending = self.offer(ev, gid)
        opt = self.option(pending, ev, "revoke_designation")
        self.assertEqual(opt["_domain"]["royalty"],
                         {"op": "designate", "person_id": None})
        after = self.resolve_in(gid, pending, ev, "revoke_designation", YES)
        self.assertIsNone(self.designation(after))
        self.assertEqual(eng.effective_successor(
            after, self.kid(after))["basis"], "default")

    def test_fallback_scene_when_designee_becomes_ineligible(self):
        gid, (a, b) = self.sovereign_with_children()
        self.designate(gid, a)
        self.assertFalse(self.eligible(self.by_id[FALLBACK], gid))
        self.exile_person(gid, a)
        env = self.svc._load(gid)
        eff = eng.effective_successor(env, self.kid(env))
        self.assertEqual(eff["basis"], "default")
        self.assertIsNotNone(eff["fallback_reason"])
        b = self.first_eligible(gid)
        ev = self.by_id[FALLBACK]
        self.assertTrue(self.eligible(ev, gid))
        self.assertFalse(self.eligible(self.by_id[CHANGE], gid))
        self.assertFalse(self.eligible(self.by_id[REVOKE], gid))
        pending = self.offer(ev, gid)
        self.assertEqual(pending["bindings"]["heir"], b)
        after = self.resolve_in(gid, pending, ev, "clear_old_name", YES)
        self.assertIsNone(self.designation(after))
        # A second life names the eligible relative instead.
        gid2, (a2, b2) = self.sovereign_with_children()
        self.designate(gid2, a2)
        self.exile_person(gid2, a2)
        b2 = self.first_eligible(gid2)
        pending = self.offer(ev, gid2)
        after = self.resolve_in(gid2, pending, ev, "name_someone_new", YES)
        self.assertEqual(self.designation(after)["person_id"], b2)

    def test_free_exits_zero_delta(self):
        for eid in (NAME, CHANGE, REVOKE, FALLBACK):
            gid, (a, _b) = self.sovereign_with_children()
            if eid in (CHANGE, REVOKE, FALLBACK):
                self.designate(gid, a)
            if eid == FALLBACK:
                self.exile_person(gid, a)
            ev = self.by_id[eid]
            pending = self.offer(ev, gid)
            before = self.svc._load(gid)
            des0 = copy.deepcopy(self.designation(before))
            pid = before["player"].person_id
            a0 = eng.royalty_view(before)["approval"]["value"]
            after = self.resolve_in(gid, pending, ev, ev["free_alternative"])
            self.assertIsNone(after["pending"], eid)
            self.assertEqual(self.designation(after), des0, eid)
            self.assertEqual(after["player"].money, before["player"].money)
            self.assertEqual(after["player"].stress, before["player"].stress)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)),
                             len(Ledger(before).entries_for(owner_id=pid)))


class DesignationLabelTests(DesignationBase):
    """codex-m12-final-rereview-r1 #4: public pending labels name the
    bound heir and never leak {person:...} tokens."""

    def test_public_labels_render_bound_heir_name(self):
        gid, (a, _b) = self.sovereign_with_children()
        for eid, prep in ((NAME, None), (CHANGE, a)):
            if prep:
                self.designate(gid, prep)
            pending = self.offer(self.by_id[eid], gid)
            heir = pending["bindings"]["heir"]
            env = self.svc._load(gid)
            name = event_mod.GameContext(env, self.svc).person_name(heir)
            public = self.svc.get_state(gid)["pending_decision"]
            labels = [o["label"] for o in public["options"]]
            self.assertTrue(labels)
            for lab in labels:
                self.assertNotIn("{person:", lab)
            self.assertTrue(any(name in lab for lab in labels), labels)
            env = self.svc._load(gid)
            env["pending"] = None
            self.svc._save(env)


class ExileReplayTests(DesignationBase):
    def exile_via_event(self, gid):
        ev = self.by_id["m12_roy_court_rift"]
        pending = self.offer(ev, gid)
        self.resolve_in(gid, pending, ev, "refuse_to_retract")
        return "%s:royalty" % pending["id"]

    def replay(self, gid, occ, value=None):
        env = self.svc._load(gid)
        ctx = RuleContext(env, self.svc)
        ok, why = ra.royalty_op_eligibility(env, env["player"],
                                            value or {"op": "exile"},
                                            occurrence=occ)
        evs, money = ra._royalty_domain(ctx, env["player"], {},
                                        value or {"op": "exile"}, None,
                                        occurrence_id=occ)
        self.svc._save(env)
        return ok, evs, money

    def snapshot(self, gid):
        env = GameService(self.svc.save_dir)._load(gid)
        st = eng.ensure_royalty(env)
        k = self.kid(env)
        pid = env["player"].person_id
        return {
            "exiled": st["members"][pid]["exiled"],
            "exiled_at_age": st["members"][pid].get("exiled_at_age"),
            "sovereign": st["kingdoms"][k]["sovereign_id"],
            "generation": st["kingdoms"][k]["office_generation"],
            "transitions": len(st["transitions"]),
            "residence": copy.deepcopy((env.get("places") or {})
                                       .get("residence")),
        }

    def check_replay_after_return(self, gid):
        occ = self.exile_via_event(gid)
        s1 = self.snapshot(gid)
        self.assertTrue(s1["exiled"])
        ok, evs, money = self.replay(gid, occ)
        self.assertTrue(ok)
        self.assertEqual(money, [])
        self.assertEqual(self.snapshot(gid), s1)
        # Public return after the 1-year cooldown, then fresh reload.
        env = self.svc._load(gid)
        env["player"].age += 1
        self.svc._save(env)
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("ret"),
                         "royal_request_return",
                         {"kingdom_id": self.kid(env), "confirmed": True})
        s2 = self.snapshot(gid)
        self.assertFalse(s2["exiled"])
        self.svc = GameService(self.svc.save_dir)
        ok, _evs, _m = self.replay(gid, occ)
        self.assertTrue(ok)
        s3 = self.snapshot(gid)
        self.assertEqual(s3, s2)
        self.assertFalse(s3["exiled"])
        self.assertEqual(s3["exiled_at_age"], s1["exiled_at_age"])
        return s1, s3

    def test_non_sovereign_exile_replays_without_effects(self):
        gid = self.new_life(age=30)
        s1, s3 = self.check_replay_after_return(gid)
        self.assertEqual(s1["transitions"], s3["transitions"])
        self.assertEqual(s1["sovereign"], s3["sovereign"])

    def test_sovereign_exile_replays_without_second_transition(self):
        gid = self.new_life(age=30)
        self.seat(gid, False, 30)
        env = self.svc._load(gid)
        pid = env["player"].person_id
        t0 = len(eng.ensure_royalty(env)["transitions"])
        s1, s3 = self.check_replay_after_return(gid)
        self.assertEqual(s1["transitions"], t0 + 1)
        self.assertNotEqual(s1["sovereign"], pid)
        self.assertEqual(s3["transitions"], s1["transitions"])
        self.assertEqual(s3["generation"], s1["generation"])
        self.assertEqual(s3["sovereign"], s1["sovereign"])

    def test_conflicting_occurrence_reuse_rejected_before_mutation(self):
        gid = self.new_life(age=30)
        env = self.svc._load(gid)
        eng.rest(env, env["player"], occurrence="occ-shared")
        self.svc._save(env)
        env = self.svc._load(gid)
        ok, why = ra.royalty_op_eligibility(env, env["player"],
                                            {"op": "exile"},
                                            occurrence="occ-shared")
        self.assertFalse(ok)
        self.assertIn("different", why)
        with self.assertRaises(ra.RuleError):
            ra._royalty_domain(RuleContext(env, self.svc), env["player"], {},
                               {"op": "exile"}, None,
                               occurrence_id="occ-shared")
        self.assertFalse(eng.membership(env, env["player"].person_id)
                         ["exiled"])
        with self.assertRaises(ValueError):
            eng.set_exile(env, env["player"], kingdom_id=self.kid(env),
                          occurrence="occ-shared")
        self.assertFalse(eng.membership(env, env["player"].person_id)
                         ["exiled"])


if __name__ == "__main__":
    unittest.main()
