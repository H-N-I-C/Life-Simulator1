"""M12 Content 6 of 6 — succession & exits family, exile road-home arc.

Serve via production v3 offer seam (v3_bindable + evaluate_v3_conditions +
EventEngine.instantiate3 / sample_v3); resolve via public
GameService.command('resolve_decision'). Exile is ONLY an authored event
consequence through A's live set_exile; return stays the deliberate public
royal_request_return command. Zero mocks.

Run: python3 -m unittest tests.test_rules_royalty_content_6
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
from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

FAMILY = "succession_exits"
ARC_ID = "exile_road_home"
EXPECTED_IDS = {
    "m12_roy_heir_quiet_doubts",
    "m12_roy_weighing_an_heir",
    "m12_roy_regents_council",
    "m12_roy_first_audience",
    "m12_roy_reconsidering_the_heir",
    "m12_roy_withdrawing_the_name",
    "m12_roy_line_falls_back",
    "m12_roy_court_rift",
    "m12_roy_life_in_exile",
    "m12_roy_letter_inviting_return",
    "m12_roy_coronation_eve_vigil",
}
ALLOWED_OPS = ("approval", "arc_flag", "decline_duty", "exile", "designate")
# Codex M12 final #4: designation/change/revoke + stale fallback scenes.
DESIGNATION_IDS = ("m12_roy_reconsidering_the_heir",
                   "m12_roy_withdrawing_the_name",
                   "m12_roy_line_falls_back")


class SuccessionContentBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_loaded = event_mod.load_event_files()
        cls.family = [e for e in cls.all_loaded if e.get("family") == FAMILY]
        cls.by_id = {e["id"]: e for e in cls.family}

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-c6-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "c6-%d-%s" % (self._n, tag)

    def new_life(self, royal=True, age=28, money=4000, kingdom="aldenreach"):
        prof = {"first_name": "Ada", "last_name": "Lee", "gender": "Female",
                "country": "Australia", "seed": 7}
        if royal:
            prof["royal_origin"] = {"kingdom_id": kingdom}
        gid = self.svc.new_game(prof, self.req("ng"))["game_id"]
        env = self.svc._load(gid)
        env["player"].age = age
        env["player"].money = money
        self.svc._save(env)
        return gid

    def kid(self, env):
        return eng.membership(env, env["player"].person_id)["kingdom_id"]

    def seat(self, gid, regency, age):
        # Disclosed office/age fixture (same as B3 suite); appliers stay A's.
        env = self.svc._load(gid)
        st = eng.ensure_royalty(env)
        k = self.kid(env)
        st["kingdoms"][k]["sovereign_id"] = env["player"].person_id
        st["kingdoms"][k]["regency"] = bool(regency)
        st["kingdoms"][k]["regency_cleared_generation"] = None
        env["player"].age = age
        self.svc._save(env)

    def add_child(self, gid, first, age):
        from src.game.features.family_graph.graph import add_parentage
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        env = self.svc._load(gid)
        player = env["player"]
        kid = Child(first, player.lastname, Gender.Female, 50, 50)
        kid.age = age
        kid.mother = player
        player.relations.append(kid)
        player.children.append(kid)
        add_parentage(env["graph"], kid, player, "biological", "birth",
                      turn=0, birth_order=len(player.children) - 1)
        mem = eng.membership(env, player.person_id)
        eng.ensure_royalty(env)["members"][kid.person_id] = {
            "person_id": kid.person_id, "kingdom_id": mem["kingdom_id"],
            "house_id": mem["house_id"], "entry_route": "birth",
            "birthright": True, "renounced": False, "exiled": False,
            "exiled_at_age": None, "courtesy_style": False,
            "joined_age": kid.age, "departed_age": None,
            "former_marriages": []}
        self.svc._save(env)
        return kid.person_id

    def set_flags(self, gid, **flags):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        life = eng.ensure_royalty(env)["lives"].setdefault(pid, {})
        life.setdefault("arc_flags", {}).update(flags)
        self.svc._save(env)

    def exile_now(self, gid):
        env = self.svc._load(gid)
        eng.set_exile(env, env["player"], kingdom_id=self.kid(env))
        self.svc._save(env)

    def designate_player(self, gid):
        env = self.svc._load(gid)
        k = self.kid(env)
        sov_id = eng.ensure_royalty(env)["kingdoms"][k]["sovereign_id"]
        pid = env["player"].person_id
        self.assertNotEqual(sov_id, pid)
        from src.game.features.royalty.authority import _walk_family
        eng.designate_heir(env, _walk_family(env)[sov_id], person_id=pid,
                           confirmed=True)
        self.svc._save(env)

    def fixture_for(self, ev):
        eid = ev["id"]
        gid = self.new_life()
        if eid == "m12_roy_weighing_an_heir":
            self.seat(gid, False, 40)
        elif eid in ("m12_roy_regents_council", "m12_roy_first_audience"):
            self.seat(gid, True, 13)
        elif eid == "m12_roy_life_in_exile":
            self.exile_now(gid)
        elif eid == "m12_roy_letter_inviting_return":
            self.exile_now(gid)
            self.set_flags(gid, c6_exile_kept_ties=True)
        elif eid == "m12_roy_coronation_eve_vigil":
            self.designate_player(gid)
        elif eid in DESIGNATION_IDS:
            self.seat(gid, False, 40)
            self.add_child(gid, "Kid", 20)
            env = self.svc._load(gid)
            target = next(r["person_id"] for r in eng.designation_candidates(
                env, self.kid(env)) if r["eligible"])
            eng.designate_heir(env, env["player"], person_id=target,
                               confirmed=True)
            if eid == "m12_roy_line_falls_back":
                from src.game.features.royalty.authority import _walk_family
                eng.set_exile(env, _walk_family(env)[target],
                              kingdom_id=self.kid(env))
            self.svc._save(env)
        return gid

    def eligible(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        b = event_mod.v3_bindable(ev, pid, ctx)
        if b is None:
            return False
        c = ev["conditions"]
        if not (c["min_age"] <= env["player"].age <= c["max_age"]):
            return False
        return bool(event_mod.evaluate_v3_conditions(
            c, ctx, b, pid))

    def offer(self, ev, gid):
        env = self.svc._load(gid)
        pid = env["player"].person_id
        ctx = event_mod.GameContext(env, self.svc)
        b = event_mod.v3_bindable(ev, pid, ctx)
        self.assertIsNotNone(b)
        self.assertTrue(event_mod.evaluate_v3_conditions(
            ev["conditions"], ctx, b, pid), ev["id"])
        pending = event_mod.EventEngine.instantiate3(
            ev, env["next_decision_num"], random.Random(31), ctx,
            prebound=b)
        env["next_decision_num"] += 1
        env["pending"] = pending
        self.svc._save(env)
        return pending

    def resolve(self, gid, pending, ev, cid):
        idx = next(i for i, c in enumerate(ev["choices"]) if c["id"] == cid)
        payload = {"decision_id": pending["id"],
                   "option_id": pending["options"][idx]["id"]}
        if ev["choices"][idx].get("inputs"):
            payload["inputs"] = {"confirmed": True}
        self.svc.command(gid, self.svc._load(gid)["revision"],
                         self.req("res"), "resolve_decision", payload)
        return self.svc._load(gid)


class SuccessionInventoryTests(SuccessionContentBase):
    def test_ten_distinct_events_and_free_alternative_invariants(self):
        self.assertEqual(len(self.family), 11)
        self.assertEqual(set(self.by_id), EXPECTED_IDS)
        exile_events = []
        for e in self.family:
            self.assertTrue(e["id"].startswith("m12_roy_"))
            self.assertTrue(e["conditions"]["once_per_lifetime"])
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
                self.assertEqual((c.get("cost") or {}).get("money", 0), 0)
                roy = c["effects"]["royalty"]
                self.assertIn(roy["op"], ALLOWED_OPS)
                if roy["op"] == "arc_flag":
                    self.assertTrue(roy["flag"].startswith("c6_"))
                if roy["op"] == "exile":
                    exile_events.append(e)
                    self.assertIn({"not": {"kind": "royal_exiled"}},
                                  e["conditions"]["all"])
                    self.assertGreaterEqual(e["conditions"]["min_age"], 18)
                texts.extend([c["label"], c["outcome_text"]])
            for t in texts:
                for bad in ("c6_", "m12_", "fictional", "abdicat"):
                    self.assertNotIn(bad, t.lower())
                for bad in rc.REAL_HOUSE_BLOCKLIST:
                    self.assertNotIn(bad, t.lower())
        self.assertEqual([e["id"] for e in exile_events],
                         ["m12_roy_court_rift"])

    def test_nonmembers_fail_closed_for_every_event(self):
        gid = self.new_life(royal=False)
        for ev in self.family:
            self.assertFalse(self.eligible(ev, gid), ev["id"])

    def test_exile_op_gate_fails_closed(self):
        gid = self.new_life(royal=False)
        env = self.svc._load(gid)
        ok, _ = ra.royalty_op_eligibility(env, env["player"], {"op": "exile"})
        self.assertFalse(ok)
        gid = self.new_life()
        self.exile_now(gid)
        env = self.svc._load(gid)
        ok, why = ra.royalty_op_eligibility(env, env["player"], {"op": "exile"})
        self.assertFalse(ok)
        self.assertIn("exile", why)


class SuccessionApplierTests(SuccessionContentBase):
    def test_all_ten_sampleable_and_free_exit_zero_delta(self):
        for ev in sorted(self.family, key=lambda x: x["id"]):
            gid = self.fixture_for(ev)
            env = self.svc._load(gid)
            got, _ = event_mod.EventEngine([ev]).sample_v3(
                random.Random(7), env["player"].age, set(),
                event_mod.GameContext(env, self.svc))
            self.assertIsNotNone(got, ev["id"])
            pending = self.offer(ev, gid)
            fid = ev["free_alternative"]
            fidx = next(i for i, c in enumerate(ev["choices"])
                        if c["id"] == fid)
            self.assertTrue(pending["options"][fidx]["enabled"], ev["id"])
            before = self.svc._load(gid)
            pid = before["player"].person_id
            m0, s0 = before["player"].money, before["player"].stress
            a0 = eng.royalty_view(before)["approval"]["value"]
            ex0 = eng.membership(before, pid)["exiled"]
            led0 = len(Ledger(before).entries_for(owner_id=pid))
            after = self.resolve(gid, pending, ev, fid)
            self.assertIsNone(after["pending"])
            self.assertEqual(after["player"].money, m0)
            self.assertEqual(after["player"].stress, s0)
            self.assertEqual(eng.royalty_view(after)["approval"]["value"], a0)
            self.assertEqual(eng.membership(after, pid)["exiled"], ex0)
            self.assertEqual(len(Ledger(after).entries_for(owner_id=pid)),
                             led0)

    def test_every_substantive_choice_resolves(self):
        for ev in self.family:
            for c in ev["choices"]:
                if c["id"] == ev["free_alternative"]:
                    continue
                gid = self.fixture_for(ev)
                pending = self.offer(ev, gid)
                after = self.resolve(gid, pending, ev, c["id"])
                self.assertIsNone(after["pending"], (ev["id"], c["id"]))
                roy = c["effects"]["royalty"]
                pid = after["player"].person_id
                if roy["op"] == "arc_flag":
                    life = eng.ensure_royalty(after)["lives"][pid]
                    self.assertIs(life["arc_flags"][roy["flag"]], True)

    def test_succession_gates(self):
        gid = self.new_life(age=28)
        for eid in ("m12_roy_weighing_an_heir", "m12_roy_regents_council",
                    "m12_roy_first_audience", "m12_roy_life_in_exile",
                    "m12_roy_letter_inviting_return",
                    "m12_roy_coronation_eve_vigil"):
            self.assertFalse(self.eligible(self.by_id[eid], gid), eid)
        # Adult sovereign without regency does not get regency events.
        self.seat(gid, False, 30)
        self.assertTrue(self.eligible(self.by_id["m12_roy_weighing_an_heir"], gid))
        self.assertFalse(self.eligible(self.by_id["m12_roy_regents_council"], gid))


class ExileRoadHomeTests(SuccessionContentBase):
    def test_event_exile_then_public_return_after_cooldown_at_zero_cash(self):
        ev = self.by_id["m12_roy_court_rift"]
        gid = self.new_life(age=30, money=0)
        self.seat(gid, False, 30)
        env = self.svc._load(gid)
        pid = env["player"].person_id
        k = self.kid(env)
        pending = self.offer(ev, gid)
        after = self.resolve(gid, pending, ev, "refuse_to_retract")
        mem = eng.membership(after, pid)
        self.assertTrue(mem["exiled"])
        self.assertNotEqual(mem["office"], "sovereign")
        self.assertNotEqual(eng.ensure_royalty(after)["kingdoms"][k]
                            ["sovereign_id"], pid)
        self.assertEqual(after["player"].money, 0)
        res = (after.get("places") or {}).get("residence")
        self.assertTrue(res and res.get("city_id"))
        # Exiled members are no longer served the rift; exile life opens.
        self.assertFalse(self.eligible(ev, gid))
        self.assertTrue(self.eligible(self.by_id["m12_roy_life_in_exile"], gid))
        # Return is the deliberate public command, refused in cooldown.
        with self.assertRaises(GameError):
            self.svc.command(gid, after["revision"], self.req("ret"),
                             "royal_request_return",
                             {"kingdom_id": k, "confirmed": True})
        env = self.svc._load(gid)
        env["player"].age += 1
        self.svc._save(env)
        env = self.svc._load(gid)
        self.svc.command(gid, env["revision"], self.req("ret"),
                         "royal_request_return",
                         {"kingdom_id": k, "confirmed": True})
        env = self.svc._load(gid)
        self.assertFalse(eng.membership(env, pid)["exiled"])
        self.assertEqual(env["player"].money, 0)
        self.assertTrue(env["places"]["residence"].get("city_id"))

    def test_arc_branches_open_letter_follow_up(self):
        start = self.by_id["m12_roy_life_in_exile"]
        letter = self.by_id["m12_roy_letter_inviting_return"]
        self.assertEqual(start["arc"], ARC_ID)
        self.assertEqual(letter["arc"], ARC_ID)
        for cid, flag in (("write_letters_home", "c6_exile_kept_ties"),
                          ("settle_into_new_town", "c6_exile_new_roots")):
            gid = self.new_life()
            self.exile_now(gid)
            self.assertFalse(self.eligible(letter, gid))
            pending = self.offer(start, gid)
            self.resolve(gid, pending, start, cid)
            self.assertTrue(self.eligible(letter, gid), flag)
            self.assertFalse(self.eligible(start, gid))
        gid = self.new_life()
        self.exile_now(gid)
        pending = self.offer(start, gid)
        self.resolve(gid, pending, start, start["free_alternative"])
        self.assertFalse(self.eligible(letter, gid))


if __name__ == "__main__":
    unittest.main()
