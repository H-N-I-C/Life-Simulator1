"""M12 production reachability (codex-m12-final #1): royal events are
served naturally through public age_up for royal members, never for
ordinary lives, at most once per lifetime, and survive reload/undo."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.game.service import GameService  # noqa: E402


class RoyalSlotTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-slot-")
        self.svc = GameService(self.dir)
        self._n = 0

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def req(self, tag):
        self._n += 1
        return "slot-%d-%s" % (self._n, tag)

    def new_life(self, royal, seed):
        prof = {"first_name": "Ada", "last_name": "Lee",
                "gender": "Female", "country": "Australia", "seed": seed}
        if royal:
            prof["royal_origin"] = {"kingdom_id": "aldenreach"}
        gid = self.svc.new_game(prof, self.req("ng"))["game_id"]
        env = self.svc._load(gid)
        env["player"].age = 20
        env["player"].money = 5000
        self.svc._save(env)
        return gid

    def drain(self, gid, served):
        for _ in range(12):
            st = self.svc.get_state(gid)
            d = st.get("pending_decision")
            if not d:
                return
            opts = [o for o in d.get("options") or []
                    if o.get("enabled", True)]
            free = [o for o in opts if not o.get("known_costs")] or opts
            self.cmd(gid, "resolve_decision", {
                "decision_id": d["id"], "option_id": free[-1]["id"],
                "inputs": {}})

    def cmd(self, gid, action, payload):
        rev = self.svc.get_state(gid)["revision"]
        return self.svc.command(gid, rev, self.req(action), action, payload)

    def live(self, gid, years):
        served = []
        for _ in range(years):
            self.drain(gid, served)
            self.cmd(gid, "age_up", {})
            self.drain(gid, served)
        return served

    def slot(self, gid):
        env = self.svc._load(gid)
        return env.get("m12_royal_events", {}).get(env["player"].person_id)

    def test_royal_life_gets_royal_events_naturally(self):
        for seed in (7, 4242, 90210):
            with self.subTest(seed=seed):
                gid = self.new_life(True, seed)
                self.live(gid, 10)
                slot = self.slot(gid)
                self.assertIsNotNone(slot)
                self.assertGreaterEqual(len(slot["served"]), 2)
                self.assertTrue(all(e.startswith("m12_roy_")
                                    for e in slot["served"]))
                # once per lifetime
                self.assertEqual(len(slot["served"]),
                                 len(set(slot["served"])))

    def test_ordinary_life_never_touches_royal_slot(self):
        for seed in (7, 4242):
            with self.subTest(seed=seed):
                gid = self.new_life(False, seed)
                self.live(gid, 6)
                env = self.svc._load(gid)
                self.assertFalse(env.get("m12_royal_events"))

    def test_slot_survives_reload_and_undo(self):
        gid = self.new_life(True, 7)
        self.live(gid, 6)
        before = list(self.slot(gid)["served"])
        svc2 = GameService(self.dir)
        env = svc2._load(gid)
        self.assertEqual(
            env["m12_royal_events"][env["player"].person_id]["served"],
            before)

    def test_undo_rolls_back_served_royal_event(self):
        gid = self.new_life(True, 7)
        for _ in range(12):
            self.drain(gid, [])
            n0 = len((self.slot(gid) or {}).get("served", []))
            self.cmd(gid, "age_up", {})
            self.drain(gid, [])
            n1 = len((self.slot(gid) or {}).get("served", []))
            if n1 > n0:
                self.cmd(gid, "undo_year", {})
                n2 = len((self.slot(gid) or {}).get("served", []))
                self.assertEqual(n2, n0)
                return
        self.fail("no royal event served in 12 years")


if __name__ == "__main__":
    unittest.main()
