"""M12 Content 3 of 6 — duties/service family, commitment arc and journal.

Serve via production v3 offer seam (v3_bindable + evaluate_v3_conditions +
EventEngine.instantiate3 / sample_v3); resolve via public
GameService.command('resolve_decision'). All appliers are A's live ones
(perform_duty applies approval+stress once inside A; rest applies A's
once-year -8 stress; decline_duty is A's free no-op; set_arc_flag is A's
live exported seam). Zero skips, zero mocks/stubs in this suite.

Run: python3 -m unittest tests.test_rules_royalty_content_3
"""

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
from src.game.features.royalty.eligibility import (  # noqa: E402
    DUTY_EXHAUSTED_REASON, REST_EXHAUSTED_REASON)
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

FAMILY = "duties_service"
ARC_ID = "community_commitment_followthrough"
EXPECTED_IDS = {
    "m12_roy_shelter_roof_pledge",
    "m12_roy_kitchen_followthrough_conflict",
    "m12_roy_appeal_followthrough_conflict",
    "m12_roy_harbour_storm_visit",
    "m12_roy_harbour_speech_night",
    "m12_roy_career_shift_clash",
    "m12_roy_family_care_clash",
    "m12_roy_river_lantern_ceremony",
    "m12_roy_veterans_day_commemoration",
    "m12_roy_supervised_school_service_day",
}


class DutiesContentBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_loaded = event_mod.load_event_files()
        cls.family = [e for e in cls.all_loaded
                      if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}
        cls.engine = event_mod.EventEngine(cls.family)

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c3-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c3-%d-%s" % (self._n, tag)

    def make_royal_life(self, age=28, kingdom="aldenreach", arc_flags=None,
                        stress=20, money=4000):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7,
                "royal_origin": {"kingdom_id": kingdom}}
        st = self.svc.new_game(prof, self.req("ng"))
        gid = st["game_id"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        env["player"].age = age
        env["player"].stress = stress
        env["player"].money = money
        if arc_flags:
            rst = eng.ensure_royalty(env)
            life = rst["lives"].setdefault(pid, {"arc_flags": {}})
            life.setdefault("arc_flags", {}).update(arc_flags)
        self.svc._save(env)
        return gid

    def fixture_for_event(self, ev, kingdom="aldenreach", age_override=None):
        flags = None
        if ev["id"] == "m12_roy_kitchen_followthrough_conflict":
            flags = {"c3_committed_kitchen_shift": True}
        elif ev["id"] == "m12_roy_appeal_followthrough_conflict":
            flags = {"c3_committed_public_appeal": True}
        age = age_override or (13 if ev["conditions"]["max_age"] <= 17
                               else 28)
        return self.make_royal_life(age, kingdom=kingdom, arc_flags=flags)

    def offer(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        bindings = event_mod.v3_bindable(ev, pid, ctx)
        self.assertIsNotNone(bindings)
        self.assertTrue(event_mod.evaluate_v3_conditions(
            ev.get("conditions") or {}, ctx, bindings, pid), ev["id"])
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(31), ctx,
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

    def cmd_duty(self, gid, did):
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("d"),
                         "royal_duty", {"duty_id": did})


class DutiesInventoryAndArcTests(DutiesContentBase):
    def test_ten_distinct_duty_events_and_free_alternative_invariants(self):
        self.assertEqual(len(self.family), 10)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        blocklist = rc.REAL_HOUSE_BLOCKLIST
        for e in self.family:
            self.assertTrue(e["id"].startswith("m12_roy_"))
            self.assertEqual(e["family"], FAMILY)
            self.assertEqual(e["conditions"]["once_per_lifetime"], True)
            self.assertIn({"kind": "royal_member"}, e["conditions"]["all"])
            self.assertNotIn("requires", e["conditions"])
            fid = e.get("free_alternative")
            self.assertIsInstance(fid, str)
            fch = next(c for c in e["choices"] if c["id"] == fid)
            self.assertEqual(fch["effects"], {"royalty": {"op": "decline_duty"}})
            self.assertEqual((fch.get("cost") or {}).get("money", 0), 0)
            substantive = [c for c in e["choices"] if c["id"] != fid]
            self.assertGreaterEqual(len(substantive), 2)
            sigs = {json.dumps(c.get("effects"), sort_keys=True)
                    for c in substantive}
            self.assertEqual(len(sigs), len(substantive))
            is_youth = e["conditions"]["max_age"] <= 17
            for c in e["choices"]:
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0)
                roy = (c.get("effects") or {}).get("royalty")
                if roy is None:
                    continue
                self.assertIn(roy["op"], ("duty", "approval", "arc_flag",
                                          "rest", "decline_duty"))
                if roy["op"] == "duty":
                    row = rc.duty(roy["duty_id"])
                    self.assertIsNotNone(row)
                    self.assertEqual(row["money_cost"], 0)
                    if is_youth:
                        self.assertTrue(row["supervised"])
                        self.assertTrue(row["min_age"] <= e["conditions"]["max_age"])
                    else:
                        self.assertGreaterEqual(row["min_age"], 18)
            texts = [e["title"], e["text"]]
            for c in e["choices"]:
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                self.assertNotIn("c3_", t)
                self.assertNotIn("m12_", t)
                self.assertNotIn("House House", t)
                self.assertNotIn("fictional", t.lower())
                for bad in blocklist:
                    self.assertNotIn(bad, t.lower())

    def test_arcs_json_three_arcs_and_duties_manifest_parity(self):
        all_arcs = rc.arcs()
        ids = [a["arc_id"] for a in all_arcs]
        self.assertGreaterEqual(len(ids), 3)
        self.assertEqual(len(set(ids)), len(ids))
        for prior in ("first_walk_to_mentor", "commoner_privacy_hospitality"):
            self.assertIn(prior, ids)
        arc = next(a for a in all_arcs if a["arc_id"] == ARC_ID)
        self.assertEqual(arc["family"], FAMILY)
        self.assertEqual(set(arc["nodes"]), {
            "m12_roy_shelter_roof_pledge",
            "m12_roy_kitchen_followthrough_conflict",
            "m12_roy_appeal_followthrough_conflict"})
        start = self.by_id[arc["start_event_id"]]
        for b in arc["branches"]:
            ch = next(c for c in start["choices"]
                      if c["id"] == b["from_choice_id"])
            roy = ch["effects"]["royalty"]
            self.assertEqual(roy["op"], "arc_flag")
            self.assertEqual(roy["flag"], b["sets_flag"])
            follow = self.by_id[b["opens_event_id"]]
            self.assertIn({"kind": "royal_arc_flag",
                           "flag": b["sets_flag"], "value": True},
                          follow["conditions"]["all"])
            fids = [c["id"] for c in follow["choices"]]
            for cid in b["later_choices"]:
                self.assertIn(cid, fids)
        dch = next(c for c in start["choices"]
                   if c["id"] == arc["decline_choice_id"])
        self.assertEqual(dch["effects"], {"royalty": {"op": "decline_duty"}})


class DutiesProductionApplierTests(DutiesContentBase):
    def test_all_ten_sampleable_and_free_decline_zero_delta_public_resolve(self):
        kingdoms = ["aldenreach", "norvale", "caelmere"]
        for i, ev in enumerate(sorted(self.family, key=lambda x: x["id"])):
            gid = self.fixture_for_event(ev, kingdoms[i % 3])
            env = self.svc._load(gid)
            got, _ = event_mod.EventEngine([ev]).sample_v3(
                random.Random(7), env["player"].age, set(),
                event_mod.GameContext(env, self.svc))
            self.assertIsNotNone(got, ev["id"])
            pending = self.offer(ev, gid)
            fid = ev["free_alternative"]
            fidx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == fid)
            self.assertTrue(pending["options"][fidx]["enabled"], (ev["id"], pending["options"][fidx]))
            self.assertIsNone(pending["options"][fidx]["reason"])
            before = self.svc._load(gid)
            pid = before["player"].person_id
            m0, s0 = before["player"].money, before["player"].stress
            u0 = eng.duty_used_this_year(before, before["player"])
            a0 = eng.royalty_view(before)["approval"]["value"]
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            after = self.resolve_choice(gid, pending, ev, fid)
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, m0)
            self.assertEqual(after["player"].stress, s0)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
            self.assertEqual(eng.duty_used_this_year(after, after["player"]), u0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)), led0)
            self.assertEqual(after["last_decision_outcome"]["text"],
                             next(c["outcome_text"] for c in ev["choices"]
                                  if c["id"] == fid))

    def test_every_duty_choice_applies_A_approval_stress_once(self):
        pairs = [(ev, c["id"], c["effects"]["royalty"]["duty_id"])
                 for ev in self.family for c in ev["choices"]
                 if (c.get("effects") or {}).get("royalty", {}).get("op") == "duty"]
        self.assertGreaterEqual(len(pairs), 8)
        for ev, cid, did in pairs:
            row = rc.duty(did)
            age = 13 if ev["conditions"]["max_age"] <= 17 else 28
            self.assertGreaterEqual(age, row["min_age"])
            gid = self.fixture_for_event(ev, age_override=age)
            pending = self.offer(ev, gid)
            idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
            self.assertTrue(pending["options"][idx]["enabled"], (ev["id"], did, pending["options"][idx]))
            before = self.svc._load(gid)
            pid = before["player"].person_id
            m0 = before["player"].money
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            after = self.resolve_choice(gid, pending, ev, cid)
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].stress - 20, row["stress_delta"],
                             (ev["id"], did))
            self.assertEqual(eng.royalty_view(after)["approval"]["value"],
                             eng.APPROVAL_START + row["approval_delta"])
            self.assertEqual(eng.duty_used_this_year(after, after["player"]), 1)
            self.assertEqual(after["player"].money, m0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)), led0)
            # Exactly ONE domain delta journal line + the decision outcome line.
            domain_lines = [j for j in after["journal"]
                            if isinstance(j.get("text"), str)
                            and j["text"].startswith("I carried out the royal duty")]
            self.assertEqual(len(domain_lines), 1, (ev["id"], did))

    def test_rest_option_uses_A_rest_stress_applier_once(self):
        ev = self.by_id["m12_roy_kitchen_followthrough_conflict"]
        gid = self.fixture_for_event(ev, age_override=30)
        before = self.svc._load(gid)
        before = self._set_stress(before, 40)
        self.svc._save(before)
        pending = self.offer(ev, gid)
        idx = next(i for i, c in enumerate(ev["choices"])
                   if c["id"] == "take_once_year_rest_instead")
        self.assertTrue(pending["options"][idx]["enabled"])
        after = self.resolve_choice(gid, pending, ev, "take_once_year_rest_instead")
        self.assertEqual(after["player"].stress, 40 - eng.REST_STRESS_RELIEF)
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 0)
        self.assertEqual(after["player"].money, 4000)
        # Re-serve gate check: rest option now disabled with A's reason.
        pending2 = self.offer(ev, gid)
        self.assertFalse(pending2["options"][idx]["enabled"])
        self.assertEqual(pending2["options"][idx]["reason"], REST_EXHAUSTED_REASON)

    def _set_stress(self, env, value):
        env["player"].stress = value
        return env

    def test_exhausted_budget_and_used_rest_keep_free_decline_live(self):
        ev = self.by_id["m12_roy_kitchen_followthrough_conflict"]
        gid = self.fixture_for_event(ev, age_override=30)
        for did in ("open_community_kitchen", "host_civic_reception",
                    "visit_harbour_hospital"):
            self.cmd_duty(gid, did)
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("r-cmd"),
                         "royal_rest", {})
        after_setup = self.svc._load(gid)
        pid = after_setup["player"].person_id
        m0 = after_setup["player"].money
        s0 = after_setup["player"].stress
        a0 = eng.royalty_view(after_setup)["approval"]["value"]
        pending = self.offer(ev, gid)
        states = {}
        for i, c in enumerate(ev["choices"]):
            states[c["id"]] = (pending["options"][i]["enabled"],
                               pending["options"][i]["reason"])
        self.assertEqual(states["keep_kitchen_opening_promise"],
                         (False, DUTY_EXHAUSTED_REASON))
        self.assertEqual(states["take_once_year_rest_instead"],
                         (False, REST_EXHAUSTED_REASON))
        self.assertEqual(states[ev["free_alternative"]], (True, None))
        after = self.resolve_choice(gid, pending, ev, ev["free_alternative"])
        self.assertIsNone(after["pending"])
        self.assertEqual(after["player"].money, m0)
        self.assertEqual(after["player"].stress, s0)
        self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 3)
        _ = pid

    def test_live_approval_options_touch_neither_stress_nor_budget(self):
        cases = []
        for ev in self.family:
            for c in ev["choices"]:
                roy = (c.get("effects") or {}).get("royalty") or {}
                if roy.get("op") == "approval":
                    cases.append((ev, c["id"], roy["delta"]))
        self.assertGreaterEqual(len(cases), 4)
        for ev, cid, delta in cases:
            gid = self.fixture_for_event(ev, age_override=28)
            pending = self.offer(ev, gid)
            idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
            self.assertTrue(pending["options"][idx]["enabled"])
            after = self.resolve_choice(gid, pending, ev, cid)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"],
                             eng.APPROVAL_START + delta)
            self.assertEqual(after["player"].stress, 20)
            self.assertEqual(eng.duty_used_this_year(after, after["player"]), 0)
            with self.assertRaises(GameError):
                self.svc.command(
                    gid, after["revision"], self.req("dup"),
                    "resolve_decision",
                    {"decision_id": pending["id"],
                     "option_id": pending["options"][idx]["id"]})
            self.assertEqual(
                eng.royalty_view(self.svc._load(gid))["approval"]["value"],
                eng.APPROVAL_START + delta)

    def test_career_clash_never_mutates_job_or_salary(self):
        ev = self.by_id["m12_roy_career_shift_clash"]
        for cid in ("protect_ordinary_work_shift",
                    "take_civic_reception_for_career_clash",
                    "decline_reception_for_work"):
            gid = self.make_royal_life(30)
            env = self.svc._load(gid)
            # Disclosed ordinary employment fixture; C never writes career.
            env["player"].has_job = True
            env["player"].salary = 45000
            self.svc._save(env)
            pending = self.offer(ev, gid)
            after = self.resolve_choice(gid, pending, ev, cid)
            self.assertTrue(after["player"].has_job, cid)
            self.assertEqual(after["player"].salary, 45000, cid)


class DutiesArcAndNonmemberTests(DutiesContentBase):
    def test_nonmember_fail_closed_and_free_decline_noop_rule(self):
        vals_by_op = {}
        for ev in self.family:
            for c in ev["choices"]:
                roy = (c.get("effects") or {}).get("royalty")
                if roy:
                    vals_by_op.setdefault(roy["op"], roy)
        for age in (12, 20, 35):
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
                random.Random(11), age, set(), ctx, prefixes=("m12_roy_",))
            self.assertIsNone(got)
            for op, val in vals_by_op.items():
                ok, _why = ra.royalty_op_eligibility(env, env["player"], val)
                if op == "decline_duty":
                    self.assertTrue(ok)  # universal zero-effect no-op exit
                else:
                    self.assertFalse(ok, (age, op))

    def test_arc_kitchen_chain_public_set_arc_flag_and_followthrough_duty(self):
        self.assertTrue(callable(getattr(eng, "set_arc_flag", None)))
        ev1 = self.by_id["m12_roy_shelter_roof_pledge"]
        ev2 = self.by_id["m12_roy_kitchen_followthrough_conflict"]
        ev3 = self.by_id["m12_roy_appeal_followthrough_conflict"]
        gid = self.make_royal_life(26)
        p1 = self.offer(ev1, gid)
        self.resolve_choice(gid, p1, ev1, "commit_kitchen_opening")
        # Fresh-service reload confirms A persisted commitment flag.
        fresh = GameService(self.dir)
        env = fresh._load(gid)
        pid = env["player"].person_id
        self.assertIs(eng.ensure_royalty(env)["lives"][pid]["arc_flags"][
            "c3_committed_kitchen_shift"], True)
        ctx = event_mod.GameContext(env, fresh)
        got, _ = event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), env["player"].age, set(), ctx)
        self.assertIsNotNone(got)
        self.assertEqual(got["id"], ev2["id"])
        # Start event closed once branch flag set.
        self.assertIsNone(event_mod.EventEngine([ev1]).sample_v3(
            random.Random(4), 26, set(), ctx)[0])
        # Commitment follow-through performs A's duty once through public resolve.
        p2 = self.offer(ev2, gid)
        after = self.resolve_choice(gid, p2, ev2, "keep_kitchen_opening_promise")
        self.assertIsNone(after["pending"])
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 1)
        self.assertEqual(after["player"].stress, 20 + rc.duty("open_community_kitchen")["stress_delta"])

    def test_arc_appeal_branch_and_free_decline_opens_neither_followup(self):
        ev1 = self.by_id["m12_roy_shelter_roof_pledge"]
        ev2 = self.by_id["m12_roy_kitchen_followthrough_conflict"]
        ev3 = self.by_id["m12_roy_appeal_followthrough_conflict"]
        ga = self.make_royal_life(26, kingdom="norvale")
        pa = self.offer(ev1, ga)
        self.resolve_choice(ga, pa, ev1, "commit_civic_appeal")
        env_a = self.svc._load(ga)
        got_a, _ = event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(env_a, self.svc))
        self.assertIsNotNone(got_a)
        self.assertEqual(got_a["id"], ev3["id"])
        # Life-scope commitment flag never applies to a different royal person.
        ctx_a = event_mod.GameContext(env_a, self.svc)
        other_pid = eng.ensure_royalty(env_a)["kingdoms"]["norvale"]["sovereign_id"]
        self.assertFalse(event_mod.evaluate_v3_conditions(
            ev3["conditions"], ctx_a, {}, other_pid))

        gb = self.make_royal_life(26, kingdom="caelmere")
        pb = self.offer(ev1, gb)
        after_b = self.resolve_choice(gb, pb, ev1, "decline_roof_pledge")
        flags_b = (eng.ensure_royalty(after_b)["lives"].get(
            after_b["player"].person_id) or {}).get("arc_flags", {})
        self.assertFalse(flags_b.get("c3_committed_kitchen_shift"))
        self.assertFalse(flags_b.get("c3_committed_public_appeal"))
        self.assertIsNone(event_mod.EventEngine([ev2, ev3]).sample_v3(
            random.Random(4), 26, set(), event_mod.GameContext(after_b, self.svc))[0])


if __name__ == "__main__":
    unittest.main()
