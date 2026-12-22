"""M12 Content 5 — royal scrutiny/recovery family + cropped-photo arc.

Serve via production v3 offer seam (v3_bindable + evaluate_v3_conditions +
EventEngine.instantiate3 / sample_v3); resolve via public
GameService.command('resolve_decision'). Scrutiny reuses the M11 scandal
record through A's start_royal_scrutiny bridge and M11 resolve_scandal
(ruling 9): no second scandal list, no auto-created social accounts.

Run: python3 -m unittest tests.test_rules_royalty_content_5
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
from src.game.features import fame as fame_mod  # noqa: E402
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

FAMILY = "scrutiny_recovery"
ARC_ID = "cropped_photo_response"
EXPECTED_IDS = {
    "m12_roy_scandal_guest_list_leak",
    "m12_roy_scandal_sibling_late_outing",
    "m12_roy_scandal_overheard_remark",
    "m12_roy_scandal_engagement_rumour",
    "m12_roy_cropped_candid_photo",
    "m12_roy_photo_sympathetic_profile",
    "m12_roy_photo_hospital_paparazzi",
    "m12_roy_charity_accounts_question",
}
# Arc record for src/game/content/royalty/arcs.json (lead merges it).
ARC = {
    "arc_id": ARC_ID,
    "family": FAMILY,
    "start_event_id": "m12_roy_cropped_candid_photo",
    "nodes": ["m12_roy_cropped_candid_photo",
              "m12_roy_photo_sympathetic_profile",
              "m12_roy_photo_hospital_paparazzi"],
    "branches": [
        {"branch_id": "open_context", "from_choice_id": "share_full_frame",
         "sets_flag": "c5_photo_shared_openly", "scope": "life",
         "opens_event_id": "m12_roy_photo_sympathetic_profile",
         "later_choices": ["accept_profile_to_recover",
                           "offer_short_quote_only"]},
        {"branch_id": "formal_route",
         "from_choice_id": "request_formal_correction",
         "sets_flag": "c5_photo_formal_route", "scope": "life",
         "opens_event_id": "m12_roy_photo_hospital_paparazzi",
         "later_choices": ["ask_press_to_step_back",
                           "walk_in_past_cameras"]},
    ],
    "decline_event_id": "m12_roy_cropped_candid_photo",
    "decline_choice_id": "let_photo_pass",
}


def _scandals(env):
    return (env.get("fame") or {}).get("scandals") or []


def _active(env):
    return [s for s in _scandals(env) if s.get("status") == "active"]


class ScrutinyBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_loaded = event_mod.load_event_files()
        cls.family = [e for e in cls.all_loaded
                      if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}
        cls.engine = event_mod.EventEngine(cls.family)

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c5-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c5-%d-%s" % (self._n, tag)

    def make_royal_life(self, age=28, kingdom="aldenreach", arc_flags=None,
                        stress=20, money=4000):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7,
                "royal_origin": {"kingdom_id": kingdom}}
        gid = self.svc.new_game(prof, self.req("ng"))["game_id"]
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

    def seed_scrutiny(self, gid):
        env = self.svc._load(gid)
        eng.start_royal_scrutiny(env, env["player"], kind="royal_test",
                                 label="a fixture story", severity=1)
        self.svc._save(env)

    def fixture_for_event(self, ev, kingdom="aldenreach"):
        flags = {}
        for node in ev["conditions"]["all"]:
            if node.get("kind") == "royal_arc_flag" and node["value"]:
                flags[node["flag"]] = True
        gid = self.make_royal_life(28, kingdom=kingdom, arc_flags=flags)
        if {"kind": "has_active_scandal"} in ev["conditions"]["all"]:
            self.seed_scrutiny(gid)
        return gid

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

    def idx(self, ev, cid):
        return next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)

    def resolve_choice(self, gid, pending, ev, cid):
        opt_id = pending["options"][self.idx(ev, cid)]["id"]
        self.svc.command(
            gid, self.svc._load(gid)["revision"], self.req("res"),
            "resolve_decision",
            {"decision_id": pending["id"], "option_id": opt_id})
        return self.svc._load(gid)


class ScrutinyInventoryTests(ScrutinyBase):
    def test_eight_distinct_events_and_free_alternative_invariants(self):
        self.assertEqual(len(self.family), 8)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        n_start = n_recover = 0
        for e in self.family:
            self.assertTrue(e["id"].startswith("m12_roy_"))
            self.assertEqual(e["conditions"]["once_per_lifetime"], True)
            self.assertIn({"kind": "royal_member"}, e["conditions"]["all"])
            fid = e["free_alternative"]
            fch = next(c for c in e["choices"] if c["id"] == fid)
            self.assertEqual(fch["effects"],
                             {"royalty": {"op": "decline_duty"}})
            subs = [c for c in e["choices"] if c["id"] != fid]
            self.assertGreaterEqual(len(subs), 2)
            sigs = {json.dumps(c["effects"], sort_keys=True) for c in subs}
            self.assertEqual(len(sigs), len(subs))
            texts = [e["title"], e["text"]]
            for c in e["choices"]:
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0)
                roy = c["effects"]["royalty"]
                self.assertIn(roy["op"], ("scrutiny_start", "scrutiny_recover",
                                          "approval", "arc_flag",
                                          "decline_duty"))
                n_start += roy["op"] == "scrutiny_start"
                n_recover += roy["op"] == "scrutiny_recover"
                if roy["op"] == "arc_flag":
                    self.assertTrue(roy["flag"].startswith("c5_"))
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                self.assertNotIn("c5_", t)
                self.assertNotIn("m12_", t)
                self.assertNotIn("fictional", t.lower())
                for bad in rc.REAL_HOUSE_BLOCKLIST:
                    self.assertNotIn(bad, t.lower())
        self.assertGreaterEqual(n_start, 4)
        self.assertGreaterEqual(n_recover, 2)

    def test_arc_record_matches_content(self):
        merged = [a for a in rc.arcs() if a["arc_id"] == ARC_ID]
        arc = merged[0] if merged else ARC
        self.assertEqual(arc["family"], FAMILY)
        self.assertTrue(set(arc["nodes"]) <= EXPECTED_IDS)
        start = self.by_id[arc["start_event_id"]]
        for b in arc["branches"]:
            ch = next(c for c in start["choices"]
                      if c["id"] == b["from_choice_id"])
            roy = ch["effects"]["royalty"]
            self.assertEqual((roy["op"], roy["flag"]),
                             ("arc_flag", b["sets_flag"]))
            follow = self.by_id[b["opens_event_id"]]
            self.assertIn({"kind": "royal_arc_flag", "flag": b["sets_flag"],
                           "value": True}, follow["conditions"]["all"])
            for cid in b["later_choices"]:
                self.assertIn(cid, [c["id"] for c in follow["choices"]])
        dch = next(c for c in start["choices"]
                   if c["id"] == arc["decline_choice_id"])
        self.assertEqual(dch["effects"], {"royalty": {"op": "decline_duty"}})

    def test_j5_probe_picks_a_scrutiny_start_event(self):
        # tests/browser/m12_journeys.py m12_j5 picks the first m12_ id
        # containing "sca"; it must be a scrutiny-start event.
        ev = next(e for e in event_mod.EventEngine(
            event_mod.load_event_files()).events
            if str(e.get("id", "")).startswith("m12_")
            and "sca" in str(e.get("id", "")))
        ops = [c["effects"]["royalty"]["op"] for c in ev["choices"]]
        self.assertIn("scrutiny_start", ops)


class ScrutinyProductionTests(ScrutinyBase):
    def test_all_eight_sampleable_and_free_exit_zero_delta(self):
        kingdoms = ["aldenreach", "norvale", "caelmere"]
        for i, ev in enumerate(sorted(self.family, key=lambda x: x["id"])):
            gid = self.fixture_for_event(ev, kingdoms[i % 3])
            env = self.svc._load(gid)
            got, _ = event_mod.EventEngine([ev]).sample_v3(
                random.Random(7), env["player"].age, set(),
                event_mod.GameContext(env, self.svc))
            self.assertIsNotNone(got, ev["id"])
            pending = self.offer(ev, gid)
            fidx = self.idx(ev, ev["free_alternative"])
            self.assertTrue(pending["options"][fidx]["enabled"])
            self.assertIsNone(pending["options"][fidx]["reason"])
            before = self.svc._load(gid)
            pid = before["player"].person_id
            m0, s0 = before["player"].money, before["player"].stress
            a0 = eng.royalty_view(before)["approval"]["value"]
            sc0 = json.dumps(_scandals(before), sort_keys=True)
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            after = self.resolve_choice(gid, pending, ev,
                                        ev["free_alternative"])
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, m0)
            self.assertEqual(after["player"].stress, s0)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
            self.assertEqual(json.dumps(_scandals(after), sort_keys=True), sc0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)),
                             led0)

    def test_every_scrutiny_start_creates_one_m11_scandal_no_accounts(self):
        cases = [(ev, c) for ev in self.family for c in ev["choices"]
                 if c["effects"]["royalty"]["op"] == "scrutiny_start"]
        for ev, c in cases:
            gid = self.fixture_for_event(ev)
            pending = self.offer(ev, gid)
            self.assertTrue(pending["options"][self.idx(ev, c["id"])]
                            ["enabled"])
            after = self.resolve_choice(gid, pending, ev, c["id"])
            act = _active(after)
            self.assertEqual(len(act), 1, (ev["id"], c["id"]))
            self.assertEqual(act[0]["label"],
                             c["effects"]["royalty"]["label"])
            self.assertEqual((after.get("fame") or {}).get("accounts") or {},
                             {})
            self.assertNotIn("scandals", eng.ensure_royalty(after))
            self.assertTrue(fame_mod.has_active_scandal(after,
                                                        after["player"]))

    def test_trigger_then_recover_same_scandal_identity(self):
        start = self.by_id["m12_roy_scandal_guest_list_leak"]
        rec = self.by_id["m12_roy_charity_accounts_question"]
        gid = self.make_royal_life(30)
        env = self.svc._load(gid)
        ctx = event_mod.GameContext(env, self.svc)
        pid = env["player"].person_id
        self.assertFalse(event_mod.evaluate_v3_conditions(
            rec["conditions"], ctx, {}, pid))
        p1 = self.offer(start, gid)
        mid = self.resolve_choice(gid, p1, start, "explain_guest_list_openly")
        sid = _active(mid)[0]["scandal_id"]
        # Fresh service reload: recovery event is now served.
        fresh = GameService(self.dir)
        env = fresh._load(gid)
        got, _ = event_mod.EventEngine([rec]).sample_v3(
            random.Random(3), env["player"].age, set(),
            event_mod.GameContext(env, fresh))
        self.assertIsNotNone(got)
        p2 = self.offer(rec, gid)
        after = self.resolve_choice(gid, p2, rec,
                                    "publish_accounts_and_recover")
        self.assertEqual(_active(after), [])
        self.assertEqual([s["scandal_id"] for s in _scandals(after)], [sid])
        self.assertEqual(after["player"].money, 4000)

    def test_recover_option_disabled_without_active_scandal(self):
        ev = self.by_id["m12_roy_photo_sympathetic_profile"]
        gid = self.fixture_for_event(ev)
        pending = self.offer(ev, gid)
        opt = pending["options"][self.idx(ev, "accept_profile_to_recover")]
        self.assertFalse(opt["enabled"])
        self.assertTrue(opt["reason"])
        self.assertTrue(pending["options"][self.idx(
            ev, "offer_short_quote_only")]["enabled"])
        # With an active story, the profile recovers it.
        gid2 = self.fixture_for_event(ev)
        self.seed_scrutiny(gid2)
        p2 = self.offer(ev, gid2)
        after = self.resolve_choice(gid2, p2, ev, "accept_profile_to_recover")
        self.assertEqual(_active(after), [])

    def test_approval_options_apply_once(self):
        for ev in self.family:
            for c in ev["choices"]:
                roy = c["effects"]["royalty"]
                if roy["op"] != "approval":
                    continue
                gid = self.fixture_for_event(ev)
                pending = self.offer(ev, gid)
                after = self.resolve_choice(gid, pending, ev, c["id"])
                self.assertEqual(eng.royalty_view(after)["approval"]["value"],
                                 eng.APPROVAL_START + roy["delta"],
                                 (ev["id"], c["id"]))


class ScrutinyArcAndNonmemberTests(ScrutinyBase):
    def test_nonmember_fail_closed(self):
        vals = {}
        for ev in self.family:
            for c in ev["choices"]:
                roy = c["effects"]["royalty"]
                vals.setdefault(roy["op"], roy)
        for age in (12, 20, 35):
            gid = self.svc.new_game(
                {"first_name": "Tom", "last_name": "Reed", "gender": "Male",
                 "country": "Australia", "seed": 7}, self.req("ord"))["game_id"]
            env = self.svc._load(gid)
            env["player"].age = age
            fame_mod.start_scandal(env, env["player"], kind="x",
                                   label="an ordinary story", severity=1)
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
            for op, val in vals.items():
                ok, _ = ra.royalty_op_eligibility(env, env["player"], val)
                if op in ("decline_duty", "scrutiny_recover"):
                    continue  # free exit / M11 recovery of own story
                self.assertFalse(ok, (age, op))

    def test_arc_branches_and_decline(self):
        start = self.by_id[ARC["start_event_id"]]
        for b in ARC["branches"]:
            gid = self.make_royal_life(27)
            p = self.offer(start, gid)
            self.resolve_choice(gid, p, start, b["from_choice_id"])
            env = GameService(self.dir)._load(gid)
            pid = env["player"].person_id
            self.assertIs(eng.ensure_royalty(env)["lives"][pid]["arc_flags"]
                          [b["sets_flag"]], True)
            ctx = event_mod.GameContext(env, self.svc)
            follows = [self.by_id[x] for x in ARC["nodes"][1:]]
            got, _ = event_mod.EventEngine(follows).sample_v3(
                random.Random(4), 27, set(), ctx)
            self.assertEqual(got["id"], b["opens_event_id"])
            self.assertIsNone(event_mod.EventEngine([start]).sample_v3(
                random.Random(4), 27, set(), ctx)[0])
        gid = self.make_royal_life(27)
        p = self.offer(start, gid)
        after = self.resolve_choice(gid, p, start, ARC["decline_choice_id"])
        ctx = event_mod.GameContext(after, self.svc)
        follows = [self.by_id[x] for x in ARC["nodes"][1:]]
        self.assertIsNone(event_mod.EventEngine(follows).sample_v3(
            random.Random(4), 27, set(), ctx)[0])


if __name__ == "__main__":
    unittest.main()
