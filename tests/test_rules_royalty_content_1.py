"""M12 Content 1 of 6 — childhood/regency family, linked arc and journal copy.

Serve path is the production v3 offer seam used by feature event routes:
v3_bindable -> evaluate_v3_conditions -> EventEngine.instantiate3, with
real resolve via public GameService.command('resolve_decision').
No mocks/stubs in committed tests. Disclosed initial fixtures set player
age, a regency office seat, or a precondition arc flag (for serving the
follow-up before A's set_arc_flag export lands); they never fake A's
appliers. Arc-write tests skip (PENDING A's exported set_arc_flag) rather
than patching state.

Run: python3 -m unittest tests.test_rules_royalty_content_1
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
from src.game.content import royalty as rc  # noqa: E402
from src.game.features import royalty as eng  # noqa: E402
from src.game.features.royalty.eligibility import DUTY_EXHAUSTED_REASON  # noqa: E402
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

FAMILY = "childhood_regency"
ARC_ID = "first_walk_to_mentor"
EXPECTED_IDS = {
    "m12_roy_garden_gate_walk",
    "m12_roy_regency_granary_table",
    "m12_roy_glasshouse_mentor",
    "m12_roy_harbour_stage_mentor",
    "m12_roy_kite_festival_friend",
    "m12_roy_eve_of_majority",
}


def _set_arc_flag_ready():
    return callable(getattr(eng, "set_arc_flag", None))


def _free_choices(ev):
    out = []
    for c in ev["choices"]:
        cost = c.get("cost") or {}
        roy = (c.get("effects") or {}).get("royalty")
        if cost.get("money", 0) == 0 and "money_sampled" not in cost and roy is None:
            out.append(c)
    return out


class ChildhoodContentBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_loaded = event_mod.load_event_files()
        cls.family = [e for e in cls.all_loaded
                      if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}
        cls.engine = event_mod.EventEngine(cls.family)

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c1-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c1-%d-%s" % (self._n, tag)

    def make_royal_child(self, age, kingdom="aldenreach", regency=False,
                         arc_flags=None):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7,
                "royal_origin": {"kingdom_id": kingdom}}
        st = self.svc.new_game(prof, self.req("ng"))
        gid = st["game_id"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        env["player"].age = age
        env["player"].stress = 20
        env["player"].money = 3000
        rst = eng.ensure_royalty(env)
        rkid = eng.membership(env, pid)["kingdom_id"]
        if regency:
            rst["kingdoms"][rkid]["sovereign_id"] = pid
            rst["kingdoms"][rkid]["regency"] = True
        if arc_flags:
            life = rst["lives"].setdefault(pid, {"arc_flags": {}})
            life.setdefault("arc_flags", {}).update(arc_flags)
        self.svc._save(env)
        return gid

    def offer(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        bindings = event_mod.v3_bindable(ev, pid, ctx)
        self.assertIsNotNone(bindings, "roles must bind for %s" % ev["id"])
        self.assertTrue(event_mod.evaluate_v3_conditions(
            ev.get("conditions") or {}, ctx, bindings, pid),
            "conditions must pass for %s" % ev["id"])
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(19), ctx,
            prebound=bindings)
        env["next_decision_num"] += 1
        env["pending"] = pending
        self.svc._save(env)
        return pending, ev

    def resolve_choice(self, gid, pending, ev, choice_id):
        idx = next(i for i, c in enumerate(ev["choices"])
                   if c["id"] == choice_id)
        opt_id = pending["options"][idx]["id"]
        self.assertEqual(pending["options"][idx]["id"], opt_id)
        self.svc.command(
            gid, self.svc._load(gid)["revision"], self.req("resolve"),
            "resolve_decision",
            {"decision_id": pending["id"], "option_id": opt_id})
        return self.svc._load(gid)


class ChildhoodInventoryAndArcTests(ChildhoodContentBase):
    def test_six_distinct_templates_in_one_family_all_invariants(self):
        self.assertEqual(len(self.family), 6)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        blocklist = rc.REAL_HOUSE_BLOCKLIST
        for e in self.family:
            self.assertTrue(e["id"].startswith("m12_roy_"))
            self.assertEqual(e.get("schema_version"), 3)
            self.assertEqual(e["conditions"].get("once_per_lifetime"), True)
            self.assertGreaterEqual(len(e["choices"]), 3)
            free = _free_choices(e)
            self.assertTrue(free, e["id"])
            # At least one pure zero-effect free alternative (always enabled).
            pure_free = [c for c in free if not (c.get("effects") or {})]
            self.assertTrue(pure_free, e["id"])
            substantive = [c for c in e["choices"] if c not in pure_free]
            self.assertGreaterEqual(len(substantive), 2)
            # Substantive options are substantively distinct (not renamed clones).
            sigs = {__import__("json").dumps(c.get("effects"), sort_keys=True)
                    for c in substantive}
            self.assertEqual(len(sigs), len(substantive))
            # Copy hygiene: no raw ids, no doubled phrases, no real houses.
            texts = [e["title"], e["text"]]
            for c in e["choices"]:
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                low = t.lower()
                self.assertNotIn("c1_", t)
                self.assertNotIn("m12_", t)
                self.assertNotIn("House House", t)
                self.assertNotIn("of Kingdom of", t)
                for bad in blocklist:
                    self.assertNotIn(bad, low)
            # Supervised youth content only (never adult exits/contracts).
            self.assertLessEqual(e["conditions"]["max_age"], 17)
            self.assertGreaterEqual(e["conditions"]["min_age"], 8)
            self.assertIsNone(e.get("interaction"))
            # Explicit free cost dialect and no ambient money posting.
            for c in e["choices"]:
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0)

    def test_domain_arc_and_approval_ops_validate_strictly(self):
        base = self.by_id["m12_roy_glasshouse_mentor"]
        for bad in (
                {"op": "approval", "delta": 0},
                {"op": "approval", "delta": 20},
                {"op": "approval", "delta": True},
                {"op": "arc_flag", "flag": ""},
                {"op": "arc_flag", "flag": "x", "value": 1},
                {"op": "arc_flag", "flag": "x", "scope": "realm"},
                {"op": "arc_flag", "flag": "x", "occurrence": "client"}):
            import copy
            ev = copy.deepcopy(base)
            ev["id"] = "m12_roy_bad_op_test"
            ev["choices"][0]["effects"] = {"royalty": bad}
            with self.assertRaises(event_mod.EventValidationError, msg=bad):
                event_mod.validate_event3(ev)

    def test_arc_manifest_references_and_graph_parity(self):
        arcs = [a for a in rc.arcs() if a["arc_id"] == ARC_ID]
        self.assertEqual(len(arcs), 1)
        arc = arcs[0]
        self.assertEqual(arc["family"], FAMILY)
        self.assertEqual(set(arc["nodes"]), {
            "m12_roy_garden_gate_walk", "m12_roy_glasshouse_mentor",
            "m12_roy_harbour_stage_mentor"})
        start = self.by_id[arc["start_event_id"]]
        branch_choice_ids = set()
        for b in arc["branches"]:
            ch = next(c for c in start["choices"]
                      if c["id"] == b["from_choice_id"])
            branch_choice_ids.add(ch["id"])
            roy = ch["effects"]["royalty"]
            self.assertEqual(roy["op"], "arc_flag")
            self.assertEqual(roy["flag"], b["sets_flag"])
            self.assertEqual(roy["value"], True)
            follow = self.by_id[b["opens_event_id"]]
            self.assertIn({"kind": "royal_arc_flag",
                           "flag": b["sets_flag"], "value": True},
                          follow["conditions"]["all"])
            follow_ids = [c["id"] for c in follow["choices"]]
            for cid in b["later_choices"]:
                self.assertIn(cid, follow_ids)
        self.assertEqual(len(branch_choice_ids), 2)
        # Decline route sets NO branch flag.
        dch = next(c for c in start["choices"]
                   if c["id"] == arc["decline_choice_id"])
        self.assertEqual(dch.get("effects") or {}, {})
        self.assertIn(arc["decline_choice_id"],
                      [c["id"] for c in _free_choices(start)])


class ChildhoodProductionServeResolveTests(ChildhoodContentBase):
    def _fixture_for(self, eid, kingdom="aldenreach"):
        mapping = {
            "m12_roy_garden_gate_walk": (12, False, None),
            "m12_roy_regency_granary_table": (14, True, None),
            "m12_roy_glasshouse_mentor": (13, False,
                                         {"c1_walk_grounded": True}),
            "m12_roy_harbour_stage_mentor": (13, False,
                                            {"c1_walk_ceremonial": True}),
            "m12_roy_kite_festival_friend": (11, False, None),
            "m12_roy_eve_of_majority": (17, True, None),
        }
        age, reg, flags = mapping[eid]
        return self.make_royal_child(age, kingdom=kingdom, regency=reg,
                                     arc_flags=flags)

    def test_all_six_sampleable_then_free_exit_via_public_resolve(self):
        kingdoms = ["aldenreach", "norvale", "caelmere"]
        for i, ev in enumerate(sorted(self.family, key=lambda x: x["id"])):
            eid = ev["id"]
            gid = self._fixture_for(eid, kingdom=kingdoms[i % 3])
            # Verify each event is individually in the eligible sample pool.
            env = self.svc._load(gid)
            solo_got, _sb = event_mod.EventEngine([ev]).sample_v3(
                random.Random(7), env["player"].age, set(),
                event_mod.GameContext(env, self.svc))
            self.assertIsNotNone(solo_got, eid)

            pending, _ = self.offer(ev, gid)
            self.assertEqual(len(pending["options"]), len(ev["choices"]))
            free_ids = {c["id"] for c in _free_choices(ev)}
            for idx, c in enumerate(ev["choices"]):
                if c["id"] in free_ids:
                    self.assertTrue(pending["options"][idx]["enabled"], eid)
                    self.assertIsNone(pending["options"][idx]["reason"])
            free_id = next(c["id"] for c in _free_choices(ev)
                           if not (c.get("effects") or {}))
            before = self.svc._load(gid)
            money0 = before["player"].money
            stress0 = before["player"].stress
            appr0 = (eng.ensure_royalty(before)["lives"].get(
                before["player"].person_id) or {}).get("approval", eng.APPROVAL_START)
            after = self.resolve_choice(gid, pending, ev, free_id)
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, money0)
            self.assertEqual(after["player"].stress, stress0)
            self.assertEqual(after["player"].money, money0)
            life = eng.ensure_royalty(after)["lives"].get(after["player"].person_id) or {}
            self.assertEqual(life.get("approval", eng.APPROVAL_START), appr0)
            self.assertEqual(after.get("last_decision_outcome", {}).get("text"),
                             next(c["outcome_text"] for c in ev["choices"]
                                  if c["id"] == free_id))
            self.assertFalse((after.get("fame") or {}).get("scandals"))

    def test_live_approval_options_apply_once_via_A_and_no_double_on_repeat(self):
        cases = [
            ("m12_roy_regency_granary_table", "ask_for_plain_numbers", 3),
            ("m12_roy_glasshouse_mentor", "plan_orchard_sharing", 4),
            ("m12_roy_harbour_stage_mentor", "welcome_ferry_families", 3),
            ("m12_roy_eve_of_majority", "quiet_family_supper", 2),
        ]
        for eid, cid, delta in cases:
            gid = self._fixture_for(eid)
            ev = self.by_id[eid]
            before = self.svc._load(gid)
            pid = before["player"].person_id
            a0 = (eng.ensure_royalty(before)["lives"].get(pid) or {}).get(
                "approval", eng.APPROVAL_START)
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            pending, _ = self.offer(ev, gid)
            idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
            self.assertTrue(pending["options"][idx]["enabled"], (eid, pending["options"][idx]))
            after = self.resolve_choice(gid, pending, ev, cid)
            self.assertEqual(
                eng.ensure_royalty(after)["lives"][pid]["approval"],
                a0 + delta)
            self.assertEqual(after["player"].money, 3000)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)), led0)
            # Public replay of the consumed decision is refused, no 2nd apply.
            with self.assertRaises(GameError):
                self.svc.command(
                    gid, after["revision"], self.req("replay"),
                    "resolve_decision",
                    {"decision_id": pending["id"],
                     "option_id": pending["options"][idx]["id"]})
            after2 = self.svc._load(gid)
            self.assertEqual(
                eng.ensure_royalty(after2)["lives"][pid]["approval"],
                a0 + delta)

    def test_arc_flag_options_serve_matches_A_seam_availability(self):
        ev = self.by_id["m12_roy_garden_gate_walk"]
        gid = self.make_royal_child(12)
        pending, _ = self.offer(ev, gid)
        arc_opts = [pending["options"][i] for i, c in enumerate(ev["choices"])
                    if (c.get("effects") or {}).get("royalty", {}).get("op") == "arc_flag"]
        self.assertEqual(len(arc_opts), 2)
        if _set_arc_flag_ready():
            self.assertTrue(all(o["enabled"] for o in arc_opts))
        else:
            # Missing A seam NEVER silently enables options (fail closed).
            self.assertTrue(all(not o["enabled"] and o["reason"] for o in arc_opts))
        free_idx = next(i for i, c in enumerate(ev["choices"])
                        if c["id"] == "stay_back_gate")
        self.assertTrue(pending["options"][free_idx]["enabled"])

    def test_regency_duty_option_serve_resolve_and_budget_gate_free_exit(self):
        ev = self.by_id["m12_roy_regency_granary_table"]
        gid = self.make_royal_child(14, regency=True)
        row = rc.duty("read_to_library_children")
        pending, _ = self.offer(ev, gid)
        didx = next(i for i, c in enumerate(ev["choices"])
                    if c["id"] == "offer_story_reading")
        self.assertTrue(pending["options"][didx]["enabled"])
        before = self.svc._load(gid)
        s0, m0 = before["player"].stress, before["player"].money
        a0 = eng.royalty_view(before)["approval"]["value"]
        after = self.resolve_choice(gid, pending, ev, "offer_story_reading")
        self.assertIsNone(after["pending"])
        self.assertEqual(after["player"].stress - s0, row["stress_delta"])
        self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0 + row["approval_delta"])
        self.assertEqual(after["player"].money, m0)
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 1)

        # Exhaust youth budget (2 duties) through public commands -> duty
        # option disabled at serve with A's reason while free exit stays live.
        self.cmd_royal(gid, "cheer_school_sports_day")
        env2 = self.svc._load(gid)
        self.assertEqual(eng.duty_used_this_year(env2, env2["player"]), 2)
        pending2, _ = self.offer(ev, gid)
        self.assertFalse(pending2["options"][didx]["enabled"])
        self.assertEqual(pending2["options"][didx]["reason"], DUTY_EXHAUSTED_REASON)
        fidx = next(i for i, c in enumerate(ev["choices"])
                    if c["id"] == "listen_from_side")
        self.assertTrue(pending2["options"][fidx]["enabled"])
        after2 = self.resolve_choice(gid, pending2, ev, "listen_from_side")
        self.assertIsNone(after2["pending"])
        self.assertEqual(eng.duty_used_this_year(after2, after2["player"]), 2)

    def cmd_royal(self, gid, did):
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("duty"),
                         "royal_duty", {"duty_id": did})

    def test_nonmembers_fail_closed_conditions_sampling_and_ops(self):
        for age in (8, 12, 16, 17):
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
            got, _b = self.engine.sample_v3(
                random.Random(3), age, set(), ctx, prefixes=("m12_roy_",))
            self.assertIsNone(got)  # never drawn by production sampler
            # Every domain.royalty op used in the family also fails closed.
            ops = set()
            for ev in self.family:
                for c in ev["choices"]:
                    r = (c.get("effects") or {}).get("royalty")
                    if r is not None:
                        ops.add(r["op"])
            for op in ops:
                sample_val = next(
                    c["effects"]["royalty"] for e2 in self.family
                    for c in e2["choices"]
                    if (c.get("effects") or {}).get("royalty", {}).get("op") == op)
                ok, _why = ra.royalty_op_eligibility(env, env["player"], sample_val)
                self.assertFalse(ok, (age, op))

    def test_life_scope_flags_never_leak_to_another_heir(self):
        gid = self.make_royal_child(12, arc_flags={"c1_walk_grounded": True})
        ev3 = self.by_id["m12_roy_glasshouse_mentor"]
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        self.assertTrue(event_mod.evaluate_v3_conditions(ev3["conditions"], ctx, {}, pid))
        # Another royal member (the reigning sovereign NPC) has NO copy of
        # the child's private life flag -> cannot inherit their branch.
        st = eng.ensure_royalty(env)
        other_pid = st["kingdoms"]["aldenreach"]["sovereign_id"]
        self.assertNotEqual(other_pid, pid)
        self.assertFalse(event_mod.evaluate_v3_conditions(
            ev3["conditions"], ctx, {}, other_pid))
        # once_per_lifetime seen id blocks repeat sampling/rewards.
        got, _ = event_mod.EventEngine([self.by_id["m12_roy_garden_gate_walk"]]).sample_v3(
            random.Random(1), 12, {"m12_roy_garden_gate_walk"}, ctx)
        self.assertIsNone(got)


@unittest.skipUnless(_set_arc_flag_ready(),
                     "A's frozen set_arc_flag seam is not exported yet (PENDING A)")
class ChildhoodSetArcFlagChainTests(ChildhoodContentBase):
    def test_grounded_branch_public_write_then_mentoring_availability(self):
        gid = self.make_royal_child(12)
        ev1 = self.by_id["m12_roy_garden_gate_walk"]
        pending, _ = self.offer(ev1, gid)
        self.resolve_choice(gid, pending, ev1, "walk_with_growers")
        # Fresh-service reload proves A persisted the flag.
        fresh = GameService(self.dir)
        env = fresh._load(gid)
        pid = env["player"].person_id
        self.assertIs(eng.ensure_royalty(env)["lives"][pid]["arc_flags"][
            "c1_walk_grounded"], True)
        ev3 = self.by_id["m12_roy_glasshouse_mentor"]
        ev4 = self.by_id["m12_roy_harbour_stage_mentor"]
        ctx = event_mod.GameContext(env, fresh)
        got, _ = event_mod.EventEngine([ev3, ev4]).sample_v3(
            random.Random(5), env["player"].age, set(), ctx)
        self.assertIsNotNone(got)
        self.assertEqual(got["id"], ev3["id"])
        # Re-offer of start event blocked once branch flag is set.
        self.assertIsNone(event_mod.EventEngine([ev1]).sample_v3(
            random.Random(5), 12, set(), ctx)[0])

    def test_ceremonial_branch_and_free_decline_route(self):
        ga = self.make_royal_child(12, kingdom="norvale")
        ev1 = self.by_id["m12_roy_garden_gate_walk"]
        ev3 = self.by_id["m12_roy_glasshouse_mentor"]
        ev4 = self.by_id["m12_roy_harbour_stage_mentor"]
        pa, _ = self.offer(ev1, ga)
        self.resolve_choice(ga, pa, ev1, "wave_from_steps")
        env_a = self.svc._load(ga)
        ctx_a = event_mod.GameContext(env_a, self.svc)
        got_a, _ = event_mod.EventEngine([ev3, ev4]).sample_v3(
            random.Random(5), env_a["player"].age, set(), ctx_a)
        self.assertEqual(got_a["id"], ev4["id"])

        gb = self.make_royal_child(12, kingdom="caelmere")
        pb, _ = self.offer(ev1, gb)
        self.resolve_choice(gb, pb, ev1, "stay_back_gate")
        env_b = self.svc._load(gb)
        flags_b = (eng.ensure_royalty(env_b)["lives"].get(
            env_b["player"].person_id) or {}).get("arc_flags", {})
        self.assertFalse(flags_b.get("c1_walk_grounded"))
        self.assertFalse(flags_b.get("c1_walk_ceremonial"))
        ctx_b = event_mod.GameContext(env_b, self.svc)
        self.assertIsNone(event_mod.EventEngine([ev3, ev4]).sample_v3(
            random.Random(5), env_b["player"].age, set(), ctx_b)[0])


if __name__ == "__main__":
    unittest.main()
