"""M12 Batch 1 — Kimi C catalogue, origin/visit adapters, Option A specs.

Run: python3 -m unittest tests.test_rules_royalty_b1
Tests use real GameService / content loaders. Integration checks against A's
royalty engine skip (never stub) until src.game.features.royalty exports the
frozen seams. Disclosed state fixtures are marked where used for office shape.
"""

import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))
os.makedirs(os.environ["TMPDIR"], exist_ok=True)

from src.game.service import GameError, GameService  # noqa: E402
from src.menus import rule_actions as ra  # noqa: E402

PROFILE = {"first_name": "Ada", "last_name": "Lee",
           "gender": "Female", "country": "Australia", "seed": 11}


def _royalty_ready():
    try:
        from src.game.features import royalty as eng
    except ImportError:
        return False
    return all(callable(getattr(eng, name, None)) for name in (
        "membership", "eligibility", "designation_candidates",
        "royalty_view", "visit_household", "designate_heir"))


class RoyaltyCatalogueTests(unittest.TestCase):
    def setUp(self):
        from src.game.content import royalty as rc
        self.rc = rc

    def test_three_original_kingdoms_and_houses_load(self):
        rows = self.rc.kingdoms()
        self.assertGreaterEqual(len(rows), 3)
        self.assertEqual(
            {r["kingdom_id"] for r in rows},
            {"aldenreach", "norvale", "caelmere"})
        houses = {h["house_id"]: h for h in self.rc.houses()}
        self.assertEqual(len(houses), 3)
        for row in rows:
            self.assertIn(row["house_id"], houses)
            self.assertTrue(row["custom"] and row["scrutiny_pressure"])
        opts = self.rc.creator_kingdom_options()
        self.assertEqual(len(opts), len(rows))
        for o in opts:
            self.assertEqual(set(o.keys()), {
                "kingdom_id", "label", "house_label", "summary"})
            self.assertNotIn("_", o["label"])
            self.assertTrue(o["summary"].strip())

    def test_ruling15_country_and_default_capital_city_mapping(self):
        from src.game.content import places
        cities = places.cities()
        first_city = {}
        for c in cities:
            first_city.setdefault(c["country"], c["city_id"])
        seen_countries = set()
        for k in self.rc.kingdoms():
            self.assertNotIn(k["label"], k["country"])
            self.assertEqual(k["country"], places.city(k["capital_city_id"])["country"])
            self.assertEqual(k["capital_city_id"],
                             first_city.get(k["country"]))
            self.assertNotIn(k["country"], seen_countries)
            seen_countries.add(k["country"])

    def test_origin_blueprint_and_payload_validation(self):
        bp = self.rc.origin_blueprint("aldenreach")
        self.assertEqual(bp["country"], "Norway")
        self.assertEqual(bp["capital_city_id"], "northern_capital")
        self.assertEqual(bp["surname"], "Vaelen")
        bp["name_pool"].append("MUTATED")
        self.assertNotIn("MUTATED", self.rc.house("vaelen")["name_pool"])
        self.assertEqual(self.rc.validate_origin_payload(
            {"kingdom_id": "caelmere"}), "caelmere")
        for bad in (None, {}, {"kingdom_id": "aldenreach", "x": 1},
                    {"kingdom_id": "unknown_kingdom"},
                    {"kingdom_id": 123}, "aldenreach"):
            with self.assertRaises(ValueError):
                self.rc.validate_origin_payload(bad)


class RoyaltyCommandBoundaryTests(unittest.TestCase):
    """Pure C payload guards through the real GameService command route."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-b1-boundary-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 25
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def cmd_error(self, action, payload, tag="x"):
        env = self.svc._load(self.gid)
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, env["revision"],
                             "%s-%s" % (tag, action), action, payload)
        return cm.exception

    def test_designate_strict_payload_and_confirmation_codes(self):
        # Unknown extra keys / missing confirmed -> 400 invalid_input
        for payload in (
            {"person_id": None},
            {"person_id": None, "confirmed": True, "mode": "revoke"},
            {},
        ):
            e = self.cmd_error("royal_designate_heir", payload, "shape")
            self.assertEqual((e.code, e.status), ("invalid_input", 400),
                             (payload, e.code))
        # Missing person_id is 400, never a revoke (even with confirmed True)
        e = self.cmd_error("royal_designate_heir", {"confirmed": True}, "misspid")
        self.assertEqual((e.code, e.status), ("invalid_input", 400))
        # Non-boolean confirmation -> 400
        for bad in ("true", 1, None, 0):
            e = self.cmd_error(
                "royal_designate_heir",
                {"person_id": None, "confirmed": bad}, "bool")
            self.assertEqual((e.code, e.status), ("invalid_input", 400))
        # Explicit confirmed False -> 409 not_allowed
        e = self.cmd_error(
            "royal_designate_heir",
            {"person_id": None, "confirmed": False}, "false")
        self.assertEqual((e.code, e.status), ("not_allowed", 409))
        # Bad person_id type -> 400; unknown non-empty person id -> 404 not_found
        e = self.cmd_error("royal_designate_heir",
                           {"person_id": 42, "confirmed": True}, "intpid")
        self.assertEqual((e.code, e.status), ("invalid_input", 400))
        e = self.cmd_error(
            "royal_designate_heir",
            {"person_id": "p_does_not_exist_999", "confirmed": True}, "ghost")
        self.assertEqual((e.code, e.status), ("not_found", 404))
        # Known non-member person with confirmed True passes pure validation
        # (A engine then decides: 409 from A, or not_available before A lands)
        env = self.svc._load(self.gid)
        self_pid = env["player"].person_id
        # self_pid is the player himself — a real canonical person id
        e = self.cmd_error(
            "royal_designate_heir",
            {"person_id": self_pid, "confirmed": True}, "selfpid")
        self.assertNotEqual(e.status, 404)

    def test_visit_strict_payload_rejects_unknown_keys_and_bad_kingdom(self):
        e = self.cmd_error("royal_household_visit", {}, "v0")
        self.assertEqual((e.code, e.status), ("invalid_input", 400))
        e = self.cmd_error("royal_household_visit",
                           {"kingdom_id": "aldenreach", "free": True}, "v1")
        self.assertEqual((e.code, e.status), ("invalid_input", 400))
        e = self.cmd_error("royal_household_visit",
                           {"kingdom_id": "atlantis_real"}, "v2")
        self.assertEqual((e.code, e.status), ("invalid_input", 400))


@unittest.skipUnless(_royalty_ready(), "A's features/royalty frozen seams not landed")
class RoyaltyLiveEngineTests(unittest.TestCase):
    """Real A engine + C adapters via GameService (runs once A lands seams)."""

    def setUp(self):
        from src.game.features import royalty as eng
        self.eng = eng
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-b1-live-")
        self.svc = GameService(self.dir)
        st = self.svc.new_game(dict(PROFILE), self.id() + "-c")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        env["player"].age = 22
        self.svc._save(env)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def _state(self):
        return self.svc.get_state(self.gid)

    def _royalty_specs(self):
        return [a for a in self._state()["available_actions"]
                if a.get("category") == "royalty"]

    def test_visit_specs_and_command_residence_agnostic_and_cooldown(self):
        from src.game.content import royalty as rc
        env = self.svc._load(self.gid)
        # Residence differs from kingdom mapped country — visit still open
        # because ruling 15 makes encounters residence-agnostic.
        specs = [s for s in self._royalty_specs()
                 if s["id"] == "royal_household_visit"]
        self.assertEqual({s["kingdom_id"] for s in specs},
                         {k["kingdom_id"] for k in rc.kingdoms()})
        for s in specs:
            el = self.eng.eligibility(
                env, env["player"], "royal_household_visit",
                {"kingdom_id": s["kingdom_id"]})
            self.assertEqual(s["enabled"], el["enabled"])
            self.assertEqual(s["reason"], el["reason"])
        first = specs[0]
        self.assertTrue(first["enabled"], first["reason"])
        before_cash = env["player"].money
        self.svc.command(self.gid, self._state()["revision"], "visit-1",
                         "royal_household_visit",
                         {"kingdom_id": first["kingdom_id"]})
        env2 = self.svc._load(self.gid)
        self.assertEqual(env2["player"].money, before_cash)
        # Reload with a fresh service: annual cooldown now disables spec & command
        self.svc = GameService(self.dir)
        el2 = self.eng.eligibility(
            self.svc._load(self.gid), env2["player"],
            "royal_household_visit", {"kingdom_id": first["kingdom_id"]})
        self.assertFalse(el2["enabled"])
        spec2 = next(s for s in self._royalty_specs()
                     if s.get("kingdom_id") == first["kingdom_id"])
        self.assertFalse(spec2["enabled"])
        self.assertEqual(spec2["reason"], el2["reason"])
        with self.assertRaises(GameError) as cm:
            self.svc.command(self.gid, self._state()["revision"], "visit-2",
                             "royal_household_visit",
                             {"kingdom_id": first["kingdom_id"]})
        self.assertEqual(cm.exception.status, 409)

    def test_ordinary_life_gets_visit_specs_not_member_controls(self):
        specs = self._royalty_specs()
        self.assertTrue(specs)
        self.assertTrue(all(s["id"] == "royal_household_visit"
                            for s in specs))

    def test_option_a_designate_specs_and_revoke_flow(self):
        # Disclosed fixture: royal-born life (birthright member row from real
        # creator origin), then place that member on the kingdom's sovereign_id
        # office pointer; A's own membership/eligibility/designate run for real.
        from src.game.features import royalty as eng
        prof = dict(PROFILE)
        prof["royal_origin"] = {"kingdom_id": "aldenreach"}
        st = self.svc.new_game(prof, self.id() + "-royal")
        self.gid = st["game_id"]
        env = self.svc._load(self.gid)
        kid = "aldenreach"
        pid = env["player"].person_id
        env["royalty"]["kingdoms"][kid]["sovereign_id"] = pid
        env["royalty"]["kingdoms"][kid]["regency"] = False
        env["player"].age = 30
        self.svc._save(env)
        self.assertTrue(eng.membership(env, pid)["is_sovereign"])

        specs = [s for s in self._royalty_specs()
                 if s["id"] == "royal_designate_heir"]
        cands = [c for c in eng.designation_candidates(env, kid)
                 if c["eligible"]]
        self.assertEqual(
            [s["person_id"] for s in specs if s["person_id"] is not None],
            [c["person_id"] for c in cands if c["person_id"] != pid])
        for s in specs:
            self.assertEqual(s["inputs"], [])
            self.assertEqual(s["known_costs"], [])
            self.assertEqual(s["confirmed"], True)
            self.assertIn("person_id", s)
            self.assertTrue(s["description"].strip())
        # Revoke spec absent before any designation exists
        self.assertFalse(any(s["person_id"] is None for s in specs))
        if not cands:
            self.skipTest("origin household has no eligible designee candidate")
        target = cands[0]
        target_spec = next(s for s in specs if s["person_id"] == target["person_id"])
        self.assertTrue(target_spec["enabled"], target_spec["reason"])
        self.svc.command(self.gid, self._state()["revision"], "des-1",
                         "royal_designate_heir",
                         {"person_id": target["person_id"], "confirmed": True})
        specs_after = [s for s in self._royalty_specs()
                       if s["id"] == "royal_designate_heir"]
        # Current designee omitted; one revoke spec now present
        self.assertFalse(any(s["person_id"] == target["person_id"]
                             for s in specs_after))
        rev = [s for s in specs_after if s["person_id"] is None]
        self.assertEqual(len(rev), 1)
        self.assertIn("confirmed", rev[0])
        # Command revoke via explicit null restores candidate spec
        self.svc.command(self.gid, self._state()["revision"], "rev-1",
                         "royal_designate_heir",
                         {"person_id": None, "confirmed": True})
        specs_back = [s for s in self._royalty_specs()
                      if s["id"] == "royal_designate_heir"]
        self.assertTrue(any(s["person_id"] == target["person_id"]
                            for s in specs_back))


class RoyaltyOriginCreatorTests(unittest.TestCase):
    """Real new-game creator origin against A's landed _new_game hook."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="lifesim-m12-b1-origin-")
        self.svc = GameService(self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_royal_origin_birth_membership_and_idempotent_retry(self):
        prof = dict(PROFILE)
        prof["royal_origin"] = {"kingdom_id": "norvale"}
        st = self.svc.new_game(prof, "origin-req-1")
        gid = st["game_id"]
        from src.game.features import royalty as eng
        env = self.svc._load(gid)
        m = eng.membership(env, env["player"].person_id)
        self.assertIsNotNone(m)
        self.assertEqual(m["entry_route"], "birth")
        self.assertTrue(m["birthright"])
        self.assertEqual(m["kingdom_id"], "norvale")
        self.assertFalse(m["is_sovereign"])
        self.assertIsNotNone(self.svc.get_state(gid).get("royalty"))

        n_rel = len(env["player"].relations)
        st2 = self.svc.new_game(dict(prof), "origin-req-1")
        env2 = self.svc._load(st2["game_id"])
        self.assertEqual(st2["game_id"], gid)
        self.assertEqual(len(env2["player"].relations), n_rel)
        self.assertEqual(len(env2["royalty"]["members"]),
                         len(env["royalty"]["members"]))

    def test_ordinary_origin_stays_ordinary_and_bad_origin_400(self):
        st = self.svc.new_game(dict(PROFILE), "origin-ord")
        from src.game.features import royalty as eng
        env = self.svc._load(st["game_id"])
        self.assertIsNone(eng.membership(env, env["player"].person_id))
        self.assertIsNone(self.svc.get_state(st["game_id"]).get("royalty"))
        bad = dict(PROFILE)
        bad["royal_origin"] = {"kingdom_id": "not_a_kingdom"}
        with self.assertRaises(GameError) as cm:
            self.svc.new_game(bad, "origin-bad")
        self.assertEqual((cm.exception.code, cm.exception.status),
                         ("invalid_input", 400))


if __name__ == "__main__":
    unittest.main()
