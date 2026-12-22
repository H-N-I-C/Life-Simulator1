"""M12 Content 4 — crown estates family, hall-restoration arc.

Serve via production v3 offer seam; resolve via public
GameService.command('resolve_decision'). No mocks.
Crown estates are office-held: no choice costs or mints money.

The arc-manifest test (test_arc_manifest_matches_events) passes only once
the lead merges the 'estate_hall_restoration' entry into
src/game/content/royalty/arcs.json; until then it is skipped.

Run: python3 -m unittest tests.test_rules_royalty_content_4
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
from src.game.finance import Ledger  # noqa: E402
from src.game.service import GameService  # noqa: E402

FAMILY = "crown_estates"
ARC_ID = "estate_hall_restoration"
START = "m12_roy_estate_leaking_hall"
APPRENTICE = "m12_roy_hall_apprentice_graduation"
OPEN_DAY = "m12_roy_hall_open_day_crowds"
EXPECTED_IDS = {
    START, APPRENTICE, OPEN_DAY,
    "m12_roy_tenant_farmers_drainage",
    "m12_roy_heritage_gardener_retires",
    "m12_roy_estate_village_school",
    "m12_roy_estate_staff_pay_dispute",
    "m12_roy_estate_harvest_festival",
}
FLAG_FOR = {APPRENTICE: "c4_hall_apprentices", OPEN_DAY: "c4_hall_open_days"}


class EstatesBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.family = [e for e in event_mod.load_event_files()
                      if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c4-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c4-%d-%s" % (self._n, tag)

    def make_life(self, age=30, kingdom="aldenreach", arc_flags=None,
                  royal=True):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7}
        if royal:
            prof["royal_origin"] = {"kingdom_id": kingdom}
        gid = self.svc.new_game(prof, self.req("ng"))["game_id"]
        env = self.svc._load(gid)
        env["player"].age = age
        env["player"].stress = 20
        env["player"].money = 4000
        if arc_flags:
            rst = eng.ensure_royalty(env)
            life = rst["lives"].setdefault(env["player"].person_id,
                                           {"arc_flags": {}})
            life.setdefault("arc_flags", {}).update(arc_flags)
        self.svc._save(env)
        return gid

    def fixture(self, ev, kingdom="aldenreach"):
        flag = FLAG_FOR.get(ev["id"])
        return self.make_life(kingdom=kingdom,
                              arc_flags={flag: True} if flag else None)

    def offer(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        b = event_mod.v3_bindable(ev, pid, ctx)
        self.assertIsNotNone(b)
        self.assertTrue(event_mod.evaluate_v3_conditions(
            ev["conditions"], ctx, b, pid), ev["id"])
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(31), ctx, prebound=b)
        env["next_decision_num"] += 1
        env["pending"] = pending
        self.svc._save(env)
        return pending

    def resolve(self, gid, pending, ev, cid):
        idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
        self.assertTrue(pending["options"][idx]["enabled"], (ev["id"], cid))
        self.svc.command(gid, self.svc._load(gid)["revision"],
                         self.req("res"), "resolve_decision",
                         {"decision_id": pending["id"],
                          "option_id": pending["options"][idx]["id"]})
        return self.svc._load(gid)

    def sample(self, events, gid):
        env = self.svc._load(gid)
        return event_mod.EventEngine(events).sample_v3(
            random.Random(4), env["player"].age, set(),
            event_mod.GameContext(env, self.svc))[0]


class EstatesInventoryTests(EstatesBase):
    def test_eight_distinct_events_and_invariants(self):
        self.assertEqual(len(self.family), 8)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        for e in self.family:
            self.assertEqual(e["conditions"]["once_per_lifetime"], True)
            self.assertIn({"kind": "royal_member"}, e["conditions"]["all"])
            fid = e["free_alternative"]
            fch = next(c for c in e["choices"] if c["id"] == fid)
            self.assertEqual(fch["effects"], {"royalty": {"op": "decline_duty"}})
            subs = [c for c in e["choices"] if c["id"] != fid]
            self.assertGreaterEqual(len(subs), 2)
            sigs = {json.dumps(c["effects"], sort_keys=True) for c in subs}
            self.assertEqual(len(sigs), len(subs))
            texts = [e["title"], e["text"]]
            for c in e["choices"]:
                self.assertEqual(c.get("cost") or {}, {})
                self.assertEqual(set(c["effects"]), {"royalty"})
                roy = c["effects"]["royalty"]
                self.assertIn(roy["op"], ("duty", "approval", "arc_flag",
                                          "decline_duty"))
                if roy["op"] == "duty":
                    row = rc.duty(roy["duty_id"])
                    self.assertEqual(row["money_cost"], 0)
                    self.assertGreaterEqual(row["min_age"], 18)
                if roy["op"] == "arc_flag":
                    self.assertTrue(roy["flag"].startswith("c4_"))
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                for bad in ("c4_", "m12_", "fictional"):
                    self.assertNotIn(bad, t.lower())
                for bad in rc.REAL_HOUSE_BLOCKLIST:
                    self.assertNotIn(bad, t.lower())

    def test_arc_manifest_matches_events(self):
        arc = next((a for a in rc.arcs() if a["arc_id"] == ARC_ID), None)
        if arc is None:
            self.skipTest("estate_hall_restoration not yet merged into arcs.json")
        self.assertEqual(arc["family"], FAMILY)
        self.assertEqual(set(arc["nodes"]), {START, APPRENTICE, OPEN_DAY})
        start = self.by_id[arc["start_event_id"]]
        for b in arc["branches"]:
            ch = next(c for c in start["choices"] if c["id"] == b["from_choice_id"])
            self.assertEqual(ch["effects"]["royalty"]["flag"], b["sets_flag"])
            follow = self.by_id[b["opens_event_id"]]
            self.assertIn({"kind": "royal_arc_flag", "flag": b["sets_flag"],
                           "value": True}, follow["conditions"]["all"])
            for cid in b["later_choices"]:
                self.assertIn(cid, [c["id"] for c in follow["choices"]])
        self.assertEqual(
            next(c for c in start["choices"]
                 if c["id"] == arc["decline_choice_id"])["effects"],
            {"royalty": {"op": "decline_duty"}})


class EstatesApplierTests(EstatesBase):
    def test_all_sampleable_and_free_exit_zero_delta(self):
        kingdoms = ["aldenreach", "norvale", "caelmere"]
        for i, ev in enumerate(sorted(self.family, key=lambda x: x["id"])):
            gid = self.fixture(ev, kingdoms[i % 3])
            self.assertIsNotNone(self.sample([ev], gid), ev["id"])
            pending = self.offer(ev, gid)
            before = self.svc._load(gid)
            pid = before["player"].person_id
            a0 = eng.royalty_view(before)["approval"]["value"]
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            after = self.resolve(gid, pending, ev, ev["free_alternative"])
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, 4000)
            self.assertEqual(after["player"].stress, 20)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
            self.assertEqual(eng.duty_used_this_year(after, after["player"]), 0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)), led0)

    def test_every_substantive_choice_applies_without_money(self):
        for ev in self.family:
            for c in ev["choices"]:
                if c["id"] == ev["free_alternative"]:
                    continue
                gid = self.fixture(ev)
                pending = self.offer(ev, gid)
                after = self.resolve(gid, pending, ev, c["id"])
                self.assertIsNone(after["pending"])
                self.assertEqual(after["player"].money, 4000, c["id"])
                roy = c["effects"]["royalty"]
                appr = eng.royalty_view(after)["approval"]["value"]
                if roy["op"] == "duty":
                    row = rc.duty(roy["duty_id"])
                    self.assertEqual(after["player"].stress,
                                     20 + row["stress_delta"])
                    self.assertEqual(appr, eng.APPROVAL_START + row["approval_delta"])
                    self.assertEqual(eng.duty_used_this_year(after, after["player"]), 1)
                elif roy["op"] == "approval":
                    self.assertEqual(appr, eng.APPROVAL_START + roy["delta"])
                    self.assertEqual(after["player"].stress, 20)
                elif roy["op"] == "arc_flag":
                    flags = eng.ensure_royalty(after)["lives"][
                        after["player"].person_id]["arc_flags"]
                    self.assertIs(flags[roy["flag"]], True)

    def test_nonmember_never_offered(self):
        for age in (20, 45):
            gid = self.make_life(age=age, royal=False)
            env = self.svc._load(gid)
            ctx = event_mod.GameContext(env, self.svc)
            pid = env["player"].person_id
            for ev in self.family:
                self.assertFalse(event_mod.evaluate_v3_conditions(
                    ev["conditions"], ctx, {}, pid), ev["id"])
            self.assertIsNone(self.sample(self.family, gid))

    def test_minor_royal_never_offered(self):
        gid = self.make_life(age=14)
        self.assertIsNone(self.sample(self.family, gid))


class EstatesArcTests(EstatesBase):
    def test_apprentice_branch_opens_only_its_followup(self):
        ev1, ev2, ev3 = (self.by_id[i] for i in (START, APPRENTICE, OPEN_DAY))
        gid = self.make_life()
        self.assertIsNone(self.sample([ev2, ev3], gid))
        self.resolve(gid, self.offer(ev1, gid), ev1, "commit_craft_apprentices")
        fresh = GameService(self.dir)
        env = fresh._load(gid)
        self.assertIs(eng.ensure_royalty(env)["lives"][
            env["player"].person_id]["arc_flags"]["c4_hall_apprentices"], True)
        self.assertEqual(self.sample([ev2, ev3], gid)["id"], APPRENTICE)
        self.assertIsNone(self.sample([ev1], gid))
        after = self.resolve(gid, self.offer(ev2, gid), ev2,
                             "host_apprentice_reception")
        self.assertEqual(eng.duty_used_this_year(after, after["player"]), 1)

    def test_open_day_branch_and_decline_opens_neither(self):
        ev1, ev2, ev3 = (self.by_id[i] for i in (START, APPRENTICE, OPEN_DAY))
        ga = self.make_life(kingdom="norvale")
        self.resolve(ga, self.offer(ev1, ga), ev1, "commit_open_restoration_days")
        self.assertEqual(self.sample([ev2, ev3], ga)["id"], OPEN_DAY)
        gb = self.make_life(kingdom="caelmere")
        self.resolve(gb, self.offer(ev1, gb), ev1, "leave_hall_to_trustees")
        self.assertIsNone(self.sample([ev2, ev3], gb))


if __name__ == "__main__":
    unittest.main()
