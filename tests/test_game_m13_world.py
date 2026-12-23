"""M13a/M13b engine tests (A-owned): world state on a plain env dict,
then the Stage 2b service wiring tests (real GameService).

Content is injected with the frozen shapes from docs/collab/M13/03-freeze.md
for the unit part; the service part runs on C's REAL content tree.

Run exactly:
    TMPDIR=~/.lifesim-tmp/t11 python3 -m unittest tests.test_game_m13_world
"""

import os
import pickle
import re
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.features.world import (  # noqa: E402
    WorldDataError, advance_year, birth_year, clone_world, ensure_world,
    matches_state, offer_price, price_note, world_snapshot, world_view)
from src.game.service import GameError, GameService  # noqa: E402


# ------------------------------------------------------------- fixtures

def _state(label, reason, salary=100, home=100, rent=100, demand=100,
           drift=100, min_years=1, max_years=99, next_=None, notes=None):
    return {
        "label": label,
        "salary_pct": salary, "home_price_pct": home, "rent_pct": rent,
        "business_demand_pct": demand, "market_drift_pct": drift,
        "reason_line": reason,
        "notes": notes or {"home": f"{label} home note",
                           "rent": f"{label} rent note",
                           "salary": f"{label} salary note"},
        "min_years": min_years, "max_years": max_years,
        "next": next_ or {"steady": 1},
    }


def fixture_conditions():
    return {
        "schema_version": 1,
        "states": {
            "steady": _state("Steady", "The economy is steady.",
                             min_years=1, max_years=3,
                             next_={"steady": 6, "boom": 2, "downturn": 2}),
            "boom": _state("Boom", "Times are good.",
                           salary=112, home=118, rent=110, demand=120,
                           drift=108, min_years=1, max_years=4,
                           next_={"boom": 3, "steady": 5, "downturn": 2}),
            "downturn": _state("Downturn", "Times are tough.",
                               salary=88, home=84, rent=90, demand=80,
                               drift=85, min_years=1, max_years=3,
                               next_={"downturn": 3, "recovery": 6,
                                      "steady": 1}),
            "recovery": _state("Recovery", "Things are looking up.",
                               salary=104, home=100, rent=102, demand=108,
                               drift=102, min_years=1, max_years=3,
                               next_={"recovery": 2, "steady": 6,
                                      "boom": 2}),
        },
    }


def fixture_start_years():
    return {"schema_version": 1, "default": 2041,
            "years": [{"year": 1985, "label": "1985"},
                      {"year": 2041, "label": "2041 (present day)"}]}


def make_env(**kwargs):
    env = {"game_id": "g_test"}
    ensure_world(env, **kwargs)
    return env


# ------------------------------------------------------------- unit

class TestEnsureWorld(unittest.TestCase):
    def setUp(self):
        self.conditions = fixture_conditions()
        self.start_years = fixture_start_years()

    def test_creates_default_shape(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=17)
        w = env["world"]
        self.assertEqual(w["schema_version"], 1)
        self.assertEqual(w["start_year"], 2041)
        self.assertEqual(w["year"], 2058)      # default start + age
        self.assertEqual(w["state"], "steady")
        self.assertEqual(w["history"], [])
        self.assertEqual(w["snapshot"]["year"], 2058)
        self.assertEqual(w["snapshot"]["salary_pct"], 100)

    def test_explicit_start_year_from_list(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0, start_year=1985)
        self.assertEqual(env["world"]["year"], 1985)

    def test_rejects_start_year_off_list(self):
        with self.assertRaises(WorldDataError):
            make_env(conditions=self.conditions,
                     start_years=self.start_years, start_year=1999)

    def test_migration_twice_is_idempotent(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=9)
        first = pickle.dumps(env["world"])
        ensure_world(env, conditions=self.conditions,
                     start_years=self.start_years)
        self.assertEqual(pickle.dumps(env["world"]), first)
        # and a third time, simulating the every-load migration seam
        ensure_world(env, conditions=self.conditions)
        self.assertEqual(pickle.dumps(env["world"]), first)

    def test_rejects_corrupt_state(self):
        env = {"world": {"schema_version": 1, "start_year": 2041,
                         "year": 2041, "basis": "x", "state": "unknown",
                         "state_since": 2041, "history": [],
                         "snapshot": {"year": 2041, "state": "unknown"}}}
        with self.assertRaises(WorldDataError):
            ensure_world(env, conditions=self.conditions)

    def test_rejects_bad_content(self):
        bad = dict(self.conditions)
        bad["states"] = dict(self.conditions["states"])
        row = dict(bad["states"]["downturn"])
        row["salary_pct"] = 60                   # below the 80 bound
        bad["states"]["downturn"] = row
        with self.assertRaises(WorldDataError):
            make_env(conditions=bad, start_years=self.start_years)

    def test_steady_must_be_neutral(self):
        bad = dict(self.conditions)
        bad["states"] = dict(self.conditions["states"])
        row = dict(bad["states"]["steady"])
        row["rent_pct"] = 90
        bad["states"]["steady"] = row
        with self.assertRaises(WorldDataError):
            make_env(conditions=bad, start_years=self.start_years)


class TestAdvanceYear(unittest.TestCase):
    def setUp(self):
        self.conditions = fixture_conditions()
        self.start_years = fixture_start_years()

    def test_advances_once_per_occurrence(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        s1 = advance_year(env, "t_000002", conditions=self.conditions)
        self.assertEqual(s1["year"], 2042)
        # the SAME turn resuming (pending decision, reload) must not
        # advance again
        s2 = advance_year(env, "t_000002", conditions=self.conditions)
        self.assertEqual(s2["year"], 2042)
        self.assertEqual(env["world"]["year"], 2042)
        # the next completed year advances once more
        s3 = advance_year(env, "t_000003", conditions=self.conditions)
        self.assertEqual(s3["year"], 2043)

    def test_deterministic_transitions_without_gameplay_rng(self):
        import random
        seen = set()
        for _ in range(6):
            env = make_env(conditions=self.conditions,
                           start_years=self.start_years, age=0)
            path = []
            for i in range(10):
                # any gameplay-RNG touch inside the clock is a failure
                rng = random.Random()
                state = rng.getstate()
                snap = advance_year(env, f"t_{i:06d}",
                                    conditions=self.conditions)
                self.assertEqual(rng.getstate(), state)
                path.append(snap["state"])
            seen.add(tuple(path))
        self.assertEqual(len(seen), 1)   # same basis -> same world history

    def test_same_seed_same_history_via_creation_fingerprint(self):
        # spec check 5: two saves with the SAME creation fingerprint
        # and the same salt must replay the same economy history
        fp = "samefingerprint"
        paths = []
        for gid in ("g_one", "g_two"):
            env = {"game_id": gid,
                   "creation": {"fingerprint": fp}}
            ensure_world(env, conditions=self.conditions,
                         start_years=self.start_years, age=0)
            path = []
            for i in range(12):
                path.append(advance_year(env, f"t_{i:06d}",
                                         conditions=self.conditions)["state"])
            paths.append(tuple(path))
        self.assertEqual(paths[0], paths[1])
        import hashlib
        self.assertEqual(env["world"]["basis"], hashlib.sha256(
            f"world:{fp}:".encode()).hexdigest())

    def test_basis_salt_separates_unseeded_games(self):
        # unseeded games share the profile-only fingerprint, so the
        # caller's per-game salt must differentiate their economies
        import hashlib
        env_a = {"game_id": "g_a", "creation": {"fingerprint": "samefp"}}
        env_b = {"game_id": "g_b", "creation": {"fingerprint": "samefp"}}
        ensure_world(env_a, conditions=self.conditions,
                     start_years=self.start_years, age=0, basis_salt="g_a")
        ensure_world(env_b, conditions=self.conditions,
                     start_years=self.start_years, age=0, basis_salt="g_b")
        self.assertNotEqual(env_a["world"]["basis"],
                            env_b["world"]["basis"])
        self.assertEqual(env_a["world"]["basis"], hashlib.sha256(
            "world:samefp:g_a".encode()).hexdigest())

    def test_basis_differs_per_save(self):
        env_a = {"game_id": "g_a"}
        env_b = {"game_id": "g_b"}
        ensure_world(env_a, conditions=self.conditions,
                     start_years=self.start_years)
        ensure_world(env_b, conditions=self.conditions,
                     start_years=self.start_years)
        self.assertNotEqual(env_a["world"]["basis"],
                            env_b["world"]["basis"])

    def test_min_years_holds_state(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        stuck = dict(self.conditions)
        stuck["states"] = dict(stuck["states"])
        row = dict(stuck["states"]["steady"])
        row["min_years"] = 3
        row["max_years"] = 3
        row["next"] = {"boom": 1}
        stuck["states"]["steady"] = row
        states = []
        for i in range(4):
            states.append(advance_year(env, f"t_{i:06d}",
                                       conditions=stuck)["state"])
        # forced out exactly after max_years (3); year 4 draws from
        # boom's frozen transition table (hash-independent assertion)
        self.assertEqual(states[:3], ["steady", "steady", "boom"])
        self.assertIn(states[3], self.conditions["states"]["boom"]["next"])

    def test_history_row_only_on_change(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        for i in range(10):
            advance_year(env, f"t_{i:06d}", conditions=self.conditions)
        w = env["world"]
        self.assertEqual(len(w["history"]),
                         len({r["year"] for r in w["history"]}))
        for row in w["history"]:
            self.assertEqual(row["kind"], "economy")
            self.assertTrue(row["title"] and row["line"])
            self.assertTrue({"salary_pct", "rent_pct"}
                            <= set(row["effects"]))


class TestReads(unittest.TestCase):
    def setUp(self):
        self.conditions = fixture_conditions()
        self.start_years = fixture_start_years()

    def _env(self, years=0):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        for i in range(years):
            advance_year(env, f"t_{i:06d}", conditions=self.conditions)
        return env

    def test_snapshot_neutral_steady(self):
        env = self._env()
        snap = world_snapshot(env)
        self.assertEqual((snap["year"], snap["state"]), (2041, "steady"))
        for key in ("salary_pct", "home_price_pct", "rent_pct",
                    "business_demand_pct", "market_drift_pct"):
            self.assertEqual(snap[key], 100)

    def test_reads_never_write(self):
        env = self._env(6)
        before = pickle.dumps(env)
        world_snapshot(env)
        world_view(env)
        birth_year(env, {"age": 12})
        offer_price(env, 1000, "home")
        price_note(env, "rent", conditions=self.conditions)
        matches_state(env, ["boom"])
        self.assertEqual(pickle.dumps(env), before)

    def test_view_history_newest_first_capped(self):
        env = self._env(50)
        view = world_view(env)
        years = [r["year"] for r in view["history"]]
        self.assertEqual(years, sorted(years, reverse=True))
        self.assertLessEqual(len(view["history"]), 40)
        self.assertEqual(view["year"], env["world"]["year"])
        self.assertTrue(view["label"] and view["reason_line"])

    def test_birth_year_derived(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=25)
        self.assertEqual(birth_year(env, {"age": 10}),
                         env["world"]["year"] - 10)

    def test_matches_state_absent_world(self):
        self.assertFalse(matches_state({}, ["downturn"]))
        self.assertFalse(matches_state({"world": None}, ["downturn"]))


class TestPrices(unittest.TestCase):
    def setUp(self):
        self.conditions = fixture_conditions()
        self.start_years = fixture_start_years()

    def test_steady_changes_nothing(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        self.assertEqual(offer_price(env, 100000, "home"), 100000)
        self.assertEqual(offer_price(env, 12000, "rent"), 12000)
        self.assertEqual(offer_price(env, 55000, "salary"), 55000)
        self.assertIsNone(price_note(env, "home",
                                     conditions=self.conditions))
        self.assertIsNone(price_note(env, "salary",
                                     conditions=self.conditions))

    def _force(self, env, state_name):
        row = self.conditions["states"][state_name]
        w = env["world"]
        w["state"] = state_name
        w["snapshot"] = {
            "year": w["year"], "state": state_name,
            "label": row["label"], "reason_line": row["reason_line"],
            **{k: row[k] for k in
               ("salary_pct", "home_price_pct", "rent_pct",
                "business_demand_pct", "market_drift_pct")}}

    def test_downturn_scales_new_quotes(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        self._force(env, "downturn")
        self.assertEqual(offer_price(env, 100000, "home"), 84000)
        self.assertEqual(offer_price(env, 12000, "rent"), 10800)
        self.assertEqual(offer_price(env, 55000, "salary"),
                         round(55000 * 0.88))
        note = price_note(env, "salary", conditions=self.conditions)
        self.assertEqual(note, "Downturn salary note")

    def test_unknown_kind_rejected(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        with self.assertRaises(WorldDataError):
            offer_price(env, 100, "loan")
        with self.assertRaises(WorldDataError):
            price_note(env, "loan", conditions=self.conditions)

    def test_quoted_validation(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        for bad in (-1, True, 1.5, "100"):
            with self.assertRaises(WorldDataError):
                offer_price(env, bad, "home")


class TestRealContentHistoryEffects(unittest.TestCase):
    """Amendment 1: the VIEW sends history effects as finished
    sentences (100 skipped, drift reads 'Investment growth ...'), while
    the stored rows keep the raw ints."""

    def test_view_effects_are_sentences_on_real_content(self):
        from src.game.content.world import load_conditions
        from src.game.features.world import state as wstate
        conds = load_conditions()
        steady = conds["states"]["steady"]
        for state, row in conds["states"].items():
            effects = {k: row[k] for k in
                       ("salary_pct", "home_price_pct", "rent_pct",
                        "business_demand_pct", "market_drift_pct")}
            stored = {"year": 2001, "kind": "economy",
                      "title": row["label"],
                      "line": row["reason_line"], "effects": effects}
            env = {"world": {
                "year": 2001, "state": state, "start_year": 2000,
                "basis": "b", "state_since": 2001,
                "snapshot": wstate._row_snapshot(2001, state, row),
                "history": [dict(stored)], "last_advance": None}}
            view = world_view(env)
            got = view["history"][0]
            self.assertEqual(got["kind"], "Economy")
            self.assertIsInstance(got["effects"], list)
            for sentence in got["effects"]:
                self.assertIsInstance(sentence, str)
                self.assertNotIn("{", sentence)
                self.assertNotIn("_pct", sentence)
            self.assertTrue(all("% " in s for s in got["effects"]))
            if state == "steady":
                self.assertEqual(got["effects"], [])
            else:
                # every non-100 int becomes one sentence; drift uses
                # the 'Investment growth' wording
                non_neutral = [v for v in effects.values() if v != 100]
                self.assertEqual(len(got["effects"]), len(non_neutral))
                if effects["market_drift_pct"] != 100:
                    self.assertTrue(any(
                        s.startswith("Investment growth")
                        for s in got["effects"]))
            # the STORED row still carries the raw ints
            self.assertEqual(env["world"]["history"][0]["effects"],
                             effects)
            self.assertIsInstance(
                env["world"]["history"][0]["effects"], dict)


class TestMarketDriftShift(unittest.TestCase):
    """Amendment 3: market_drift_pct SHIFTS the yearly change
    (pct += round((drift_pct - 100)/2)), never multiplies it."""

    def setUp(self):
        if not _world_wiring_applied():
            self.skipTest("M13 wiring patch not applied yet")

    def _env(self, drift_pct, state="downturn"):
        from src.game.features.business import market as market_mod
        from src.game.features.world import state as wstate
        env = {"creation": {"fingerprint": "fp-drift"},
               "market": {"schema_version": 1, "basis": "b",
                          "year_index": 0,
                          "prices": {"ix1": [10000]}}}
        row = {"label": "S", "reason_line": "r", "salary_pct": 100,
               "home_price_pct": 100, "rent_pct": 100,
               "business_demand_pct": 100,
               "market_drift_pct": drift_pct}
        env["world"] = {
            "year": 2000, "state": state, "start_year": 2000,
            "basis": "b", "state_since": 2000,
            "snapshot": wstate._row_snapshot(2000, state, row),
            "history": [], "last_advance": None}
        return env, market_mod

    def test_shift_not_multiply(self):
        steady, market_mod = self._env(100, "steady")
        shifted, _ = self._env(90)          # shift = -5
        market_mod.market_step(steady)
        market_mod.market_step(shifted)
        from src.game.features.business.state import det_hash
        lo, hi = market_mod._drift_band(steady, "ix1")
        pct0 = lo + det_hash("b", "mkt", "ix1", 1) % max(1, hi - lo + 1)
        self.assertEqual(steady["market"]["prices"]["ix1"][-1],
                         max(1, round(10000 * (100 + pct0) / 100)))
        self.assertEqual(shifted["market"]["prices"]["ix1"][-1],
                         max(1, round(10000 * (100 + pct0 - 5) / 100)))
        # a multiply would have scaled pct0 itself; the shift is exact
        self.assertEqual(shifted["market"]["prices"]["ix1"][-1]
                         - steady["market"]["prices"]["ix1"][-1],
                         round(10000 * (-5) / 100))

    def test_negative_base_drift_in_both_states(self):
        # review point (4): pct can be negative. A multiply would shrink
        # a downturn's losses and grow a boom's; the shift moves the
        # whole change by the same amount in both states.
        from unittest import mock
        steady, market_mod = self._env(100, "steady")
        down, _ = self._env(90)             # shift -5
        boom, _ = self._env(110)            # shift +5
        # force a NEGATIVE base drift: fallback band is [-10, 10], so
        # det_hash % 21 == 4 gives pct0 = -6
        with mock.patch.object(market_mod, "det_hash",
                               lambda *a: 4):
            market_mod.market_step(steady)
            market_mod.market_step(down)
            market_mod.market_step(boom)
        base = max(1, round(10000 * (100 - 6) / 100))        # 9400
        self.assertEqual(steady["market"]["prices"]["ix1"][-1], base)
        self.assertEqual(down["market"]["prices"]["ix1"][-1],
                         max(1, round(10000 * (100 - 6 - 5) / 100)))
        self.assertEqual(boom["market"]["prices"]["ix1"][-1],
                         max(1, round(10000 * (100 - 6 + 5) / 100)))
        # the downturn made the loss LARGER (-11% vs -6%), the boom
        # made it SMALLER (-1% vs -6%) — never the multiply behaviour
        self.assertLess(down["market"]["prices"]["ix1"][-1], base)
        self.assertGreater(boom["market"]["prices"]["ix1"][-1],
                           down["market"]["prices"]["ix1"][-1])

    def test_steady_is_identity(self):
        steady, market_mod = self._env(100, "steady")
        market_mod.market_step(steady)
        from src.game.features.business.state import det_hash
        lo, hi = market_mod._drift_band(steady, "ix1")
        pct0 = lo + det_hash("b", "mkt", "ix1", 1) % max(1, hi - lo + 1)
        self.assertEqual(steady["market"]["prices"]["ix1"][-1],
                         max(1, round(10000 * (100 + pct0) / 100)))


class TestRealContentNotes(unittest.TestCase):
    """Defect fix 1: notes must be FORMATTED — no raw '{' template may
    ever reach a player, on every state and kind of the real content."""

    def test_no_unformatted_brace_in_any_note(self):
        from src.game.content.world import load_conditions
        for state, row in load_conditions()["states"].items():
            if state == "steady":
                continue
            for kind in ("home", "rent", "salary"):
                env = {"world": {"snapshot": {
                    "year": 2000, "state": state,
                    "label": row["label"],
                    "reason_line": row["reason_line"],
                    **{k: row[k] for k in
                       ("salary_pct", "home_price_pct", "rent_pct",
                        "business_demand_pct", "market_drift_pct")}}}}
                note = price_note(env, kind)
                self.assertIsInstance(note, str)
                self.assertNotIn("{", note, f"{state}.{kind}: {note!r}")
                self.assertNotIn("}", note, f"{state}.{kind}: {note!r}")
                self.assertIn(str(row[_pct_of(kind)]), note)


def _pct_of(kind):
    return {"salary": "salary_pct", "home": "home_price_pct",
            "rent": "rent_pct"}[kind]


def _world_wiring_applied():
    """True once the Stage 2b wiring patch is applied (market_step
    reads the snapshot). The 2a unit tests run without it; the wiring
    tests skip instead of failing."""
    import inspect
    from src.game.features.business import market as _market_mod
    try:
        return "world_snapshot" in inspect.getsource(
            _market_mod.market_step)
    except (TypeError, OSError):
        return False


class TestUndoParity(unittest.TestCase):
    def setUp(self):
        self.conditions = fixture_conditions()
        self.start_years = fixture_start_years()

    def test_world_survives_pickle_round_trip(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        for i in range(8):
            advance_year(env, f"t_{i:06d}", conditions=self.conditions)
        # mirror _snapshot_for_undo: pickle the env minus the undo slot
        snap = pickle.dumps({k: v for k, v in env.items()
                             if k != "_undo_snapshot"})
        restored = pickle.loads(snap)
        self.assertEqual(restored["world"], env["world"])
        self.assertEqual(world_view(restored), world_view(env))

    def test_clone_world_is_disconnected(self):
        env = make_env(conditions=self.conditions,
                       start_years=self.start_years, age=0)
        copy = clone_world(env)
        copy["year"] += 99
        self.assertNotEqual(env["world"]["year"], copy["year"])


# ------------------------------------------------------------- service
# Stage 2b wiring tests: real GameService, real content, forced states.

_SEEDS = [7, 4242, 90210]


def _make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def _new_game(svc, seed, request="m13", **profile):
    base = {"first_name": "Ada", "last_name": "Lee",
            "gender": "female", "country": "Australia", "seed": seed}
    base.update(profile)
    return svc.new_game(base, f"{request}-{seed}")


def _auto_age_up(svc, gid, rid):
    """age_up, draining any pending decision with the first enabled
    option; returns the final state."""
    st = svc.get_state(gid)
    st = svc.command(gid, st["revision"], rid, "age_up", {})
    n = 0
    while st.get("pending_decision"):
        d = st["pending_decision"]
        opt = next(o for o in d["options"] if o.get("enabled", True))
        st = svc.command(gid, st["revision"], f"{rid}-r{n}",
                         "resolve_decision",
                         {"decision_id": d["id"], "option_id": opt["id"]})
        n += 1
    return st


def _force_state(env, state_name):
    """Pin the saved snapshot (the shape advance_year persists)."""
    from src.game.content.world import load_conditions
    from src.game.features.world import state as wstate
    row = load_conditions()["states"][state_name]
    w = env["world"]
    w["state"] = state_name
    w["state_since"] = w["year"]
    w["snapshot"] = wstate._row_snapshot(w["year"], state_name, row)
    return w


class TestListingParity(unittest.TestCase):
    """Codex m13-review finding 1: the advertised opening pay range must
    be the catalogue range through the SAME snapshot adjustment as the
    sampled offer, with the salary condition_note — so a sampled offer
    can never fall outside the listed bounds, in every world state."""

    def setUp(self):
        if not _world_wiring_applied():
            self.skipTest("M13 wiring patch not applied yet")

    def test_listing_bounds_match_sampled_offers_in_all_states(self):
        from src.game.content.world import load_conditions
        from src.game.features.careers import core as careers_core
        conds = load_conditions()
        for state in ("steady", "boom", "downturn", "recovery"):
            svc = _make_service()
            st = _new_game(svc, 90210, request=f"m13-list-{state}")
            env = svc._load(st["game_id"])
            env["player"].age = 30
            env["player"].grades = None
            env["player"].money = 250000
            env["balances"][env["player"].person_id] = 250000
            _force_state(env, state)
            roles, employers = careers_core.data()
            role_id = next(rid for rid in sorted(roles)
                           if careers_core.check_requirements(
                               env, env["player"], roles[rid])[1])
            employer_id = next(
                e for e, row_ in employers.items()
                if role_id in row_["role_ids"])
            raw = roles[role_id]
            pct = conds["states"][state]["salary_pct"]

            row = next(r for r in careers_core.openings_view(
                env, env["player"]) if r["role_id"] == role_id)
            # the listing IS the adjusted range
            self.assertEqual(row["pay_min"],
                             round(raw["pay_min"] * pct / 100),
                             f"{state}: pay_min")
            self.assertEqual(row["pay_max"],
                             round(raw["pay_max"] * pct / 100),
                             f"{state}: pay_max")
            # min never exceeds max after the monotonic scaling
            self.assertLessEqual(row["pay_min"], row["pay_max"])
            # the reason note (None only in a neutral world)
            if pct == 100:
                self.assertIsNone(row["condition_note"], state)
            else:
                self.assertIsInstance(row["condition_note"], str)
                self.assertNotIn("{", row["condition_note"])
                self.assertIn(str(pct), row["condition_note"])

            # sampled offers AT the raw bounds land exactly on the
            # LISTED (adjusted) bounds
            class _Stub:
                def __init__(self, v):
                    self.v = v

                def randint(self, a, b):
                    return self.v

            for bound, want in ((raw["pay_min"], row["pay_min"]),
                                (raw["pay_max"], row["pay_max"])):
                res = careers_core.cmd_apply(
                    env, env["player"],
                    {"role_id": role_id, "employer_id": employer_id},
                    _Stub(bound), None)
                offer = [o for o in careers_core.ensure(env)["offers"]
                         .values() if o["status"] == "open"][-1]
                self.assertEqual(
                    offer["salary"], want,
                    f"{state}: sampled offer at raw {bound} must equal "
                    f"the listed bound {want}, got {offer['salary']}")


class TestServiceWiring(unittest.TestCase):
    def setUp(self):
        if not _world_wiring_applied():
            self.skipTest("M13 wiring patch not applied yet")

    def test_new_game_start_year_choice_and_default(self):
        from src.game.content.world import load_start_years
        years = load_start_years()
        svc = _make_service()
        st = _new_game(svc, 7)
        self.assertEqual(st["world"]["year"], years["default"])
        self.assertEqual(st["world"]["state"], "steady")
        picked = years["years"][-1]["year"]
        st2 = _new_game(svc, 7, request="m13b", world_start_year=picked)
        self.assertEqual(st2["world"]["year"], picked)
        with self.assertRaises(GameError) as bad:
            _new_game(svc, 7, request="m13c", world_start_year=1848)
        self.assertEqual(bad.exception.code, "invalid_input")
        with self.assertRaises(GameError) as bad2:
            _new_game(svc, 7, request="m13d", world_start_year="2041")
        self.assertEqual(bad2.exception.code, "invalid_input")

    def test_old_save_migrates_once_with_age(self):
        from src.game.content.world import load_start_years
        svc = _make_service()
        st = _new_game(svc, 7)
        env = svc._load(st["game_id"])
        env["player"].age = 23
        default = load_start_years()["default"]
        del env["world"]                    # an old save: no calendar
        svc._save(env)
        env2 = svc._load(st["game_id"])     # migration seam runs here
        w = env2["world"]
        self.assertEqual(w["start_year"], default)
        self.assertEqual(w["year"], default + 23)  # default start + age
        self.assertEqual(w["state"], "steady")
        self.assertEqual(w["history"], [])
        first = pickle.dumps(w)
        env3 = svc._load(st["game_id"])     # second load: no drift
        self.assertEqual(pickle.dumps(env3["world"]), first)

    def test_resume_after_pending_advances_once(self):
        svc = _make_service()
        st = _new_game(svc, 11, request="m13-resume")
        y0 = svc.get_state(st["game_id"])["world"]["year"]
        # age until a year interrupts with a pending decision
        y_before = y0
        for i in range(40):
            y_before = svc.get_state(st["game_id"])["world"]["year"]
            st2 = svc.command(st["game_id"],
                              svc.get_state(st["game_id"])["revision"],
                              f"probe-{i}", "age_up", {})
            if st2.get("pending_decision"):
                break
        else:
            self.skipTest("no pending decision surfaced in 40 years")
        self.assertEqual(st2["world"]["year"], y_before + 1)
        d = st2["pending_decision"]
        opt = next(o for o in d["options"] if o.get("enabled", True))
        # a RELOADED service resolves the pending year: the resumed
        # year must not advance the clock a second time
        svc2 = GameService(os.path.dirname(svc._path(st["game_id"])))
        st3 = svc2.command(st["game_id"], st2["revision"], "resolve",
                           "resolve_decision",
                           {"decision_id": d["id"], "option_id": opt["id"]})
        self.assertEqual(st3["world"]["year"], y_before + 1)
        st4 = _auto_age_up(svc2, st["game_id"], "next")
        self.assertEqual(st4["world"]["year"], y_before + 2)

    def test_undo_restores_world_fully(self):
        svc = _make_service()
        st = _new_game(svc, 7, request="m13-undo")
        gid = st["game_id"]
        before = pickle.dumps(svc._load(gid)["world"])
        y0 = svc.get_state(gid)["world"]["year"]
        _auto_age_up(svc, gid, "y1")
        self.assertEqual(svc.get_state(gid)["world"]["year"], y0 + 1)
        st = svc.command(gid, svc.get_state(gid)["revision"], "u1",
                         "undo_year", {})
        self.assertEqual(st["world"]["year"], y0)
        self.assertEqual(pickle.dumps(svc._load(gid)["world"]), before)
        self.assertFalse(st["can_undo"]["enabled"])

    def test_continue_as_keeps_year_and_history(self):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        svc = _make_service()
        st = _new_game(svc, 7, request="m13-succ")
        gid = st["game_id"]
        _auto_age_up(svc, gid, "grow")
        env = svc._load(gid)
        w_before = pickle.dumps(env["world"])
        player = env["player"]
        kid = Child("Kid", player.lastname, Gender.Female, 50, 50)
        kid.age = 20
        kid.mother = player
        player.children.append(kid)
        player.relations.append(kid)
        env["dead_ids"].append(player.person_id)
        env["status"] = "dead"
        svc.stamp_death_record(env)
        svc._save(env)
        st2 = svc.command(gid, env["revision"], "cont", "continue_as",
                          {"target_id": kid.person_id})
        self.assertEqual(st2["status"], "alive")
        env2 = svc._load(gid)
        self.assertEqual(pickle.dumps(env2["world"]), w_before)
        self.assertEqual(st2["world"]["year"], env2["world"]["year"])

    def test_unseeded_service_games_differ(self):
        # review point (5): identical name/profile WITHOUT a seed must
        # NOT replay one economy — the per-game basis salt separates them
        svc = _make_service()
        st_a = svc.new_game({"first_name": "Bo", "last_name": "Peep",
                             "gender": "male", "country": "Australia"},
                            "m13-unseed-a")
        st_b = svc.new_game({"first_name": "Bo", "last_name": "Peep",
                             "gender": "male", "country": "Australia"},
                            "m13-unseed-b")
        env_a, env_b = (svc._load(st_a["game_id"]),
                        svc._load(st_b["game_id"]))
        self.assertEqual(env_a["creation"]["fingerprint"],
                         env_b["creation"]["fingerprint"])
        self.assertNotEqual(env_a["world"]["basis"],
                            env_b["world"]["basis"])
        for i in range(10):
            _auto_age_up(svc, st_a["game_id"], f"a{i}")
            _auto_age_up(svc, st_b["game_id"], f"b{i}")
        hist_a = [(r["year"], r["title"])
                  for r in svc._load(st_a["game_id"])["world"]["history"]]
        hist_b = [(r["year"], r["title"])
                  for r in svc._load(st_b["game_id"])["world"]["history"]]
        self.assertNotEqual(hist_a, hist_b)

    def test_condition_note_reaches_get_state_pending(self):
        # review point (6): the reason line must survive all the way
        # into the serialized pending decision
        from unittest import mock
        from src.game.features.careers import core as careers_core
        from src.game.features.world import state as wstate
        svc = _make_service()
        for state_name, expect_note in (("steady", False),
                                        ("downturn", True)):
            st = _new_game(svc, 90210,
                           request=f"m13-note-{state_name}")
            gid = st["game_id"]
            env = svc._load(gid)
            env["player"].age = 30
            env["player"].grades = None
            env["player"].money = 250000
            env["balances"][env["player"].person_id] = 250000
            _force_state(env, state_name)
            with mock.patch.object(wstate, "_pick_next",
                                   lambda *a, **k: state_name):
                svc._save(env)
            roles, employers = careers_core.data()
            role_id = sorted(roles)[0]
            employer_id = next(eid for eid, e in employers.items()
                               if role_id in e["role_ids"])
            st2 = svc.command(gid, env["revision"], "apply",
                              "careers_apply",
                              {"role_id": role_id,
                               "employer_id": employer_id})
            note = st2["pending_decision"]["condition_note"]
            if expect_note:
                self.assertIsInstance(note, str)
                self.assertNotIn("{", note)
            else:
                self.assertIsNone(note)

    def test_same_seed_service_games_share_history(self):
        # defect fix 2 at the service level: two games created from the
        # SAME profile+seed carry the same creation fingerprint, so the
        # economy must replay identically (spec check 5)
        svc = _make_service()
        paths = []
        for tag in ("a", "b"):
            st = _new_game(svc, 4242, request=f"m13-seed-{tag}")
            gid = st["game_id"]
            for i in range(8):
                _auto_age_up(svc, gid, f"y{i}")
            env = svc._load(gid)
            paths.append([(r["year"], r["title"])
                          for r in env["world"]["history"]])
        self.assertEqual(paths[0], paths[1])

    def test_steady_world_leaves_rng_money_and_billing_untouched(self):
        from unittest import mock
        import src.game.features.world as world_pkg
        svc = _make_service()
        # game A: the real clock, pinned steady; game B: no clock move
        # at all. Everything downstream must stay byte-identical.
        # (coordinator binds advance_year off the PACKAGE at call time,
        # so the patch target is the package attribute.)
        results = []
        for patched in (False, True):
            st = _new_game(svc, 4242, request=f"m13-par-{patched}")
            gid = st["game_id"]
            if patched:
                cm = mock.patch.object(
                    world_pkg, "advance_year",
                    lambda env, occ, **kw: dict(env["world"]["snapshot"]))
            else:
                cm = mock.patch.object(world_pkg, "advance_year",
                                       world_pkg.advance_year)
            with cm:
                for i in range(3):
                    _auto_age_up(svc, gid, f"y{i}")
            env = svc._load(gid)
            results.append((env["rng_state"], env["player"].money,
                            len(env["journal"]),
                            [r["source_key"] for r in env["ledger"]]))
        self.assertEqual(results[0], results[1])

    def test_downturn_changes_only_new_quotes(self):
        from unittest import mock
        from src.game.features.careers import core as careers_core
        from src.game.features.world import state as wstate
        svc = _make_service()
        setups = []
        for state_name in ("steady", "downturn"):
            st = _new_game(svc, 90210, request=f"m13-{state_name}")
            gid = st["game_id"]
            env = svc._load(gid)
            env["player"].age = 25
            env["player"].grades = None
            env["player"].money = 250000
            env["balances"][env["player"].person_id] = 250000
            svc._save(env)
            _force_state(svc._load(gid), state_name)
            env = svc._load(gid)
            with mock.patch.object(wstate, "_pick_next",
                                   lambda *a, **k: state_name):
                svc._save(env)
                # a year with no new offers: ledgers must be identical
                for i in range(2):
                    _auto_age_up(svc, gid, f"y{i}")
            env = svc._load(gid)
            setups.append(env)
        uuid_re = re.compile(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}"
            r"-[0-9a-f]{12}")
        ledgers = [[(uuid_re.sub("<id>", r["source_key"]), r["amount"])
                    for r in e["ledger"]] for e in setups]
        self.assertEqual(ledgers[0], ledgers[1])

        # new offers DO change: same seed + role -> downturn salary is
        # scaled and carries the reason note; steady is identity
        offers = []
        for state_name in ("steady", "downturn"):
            st = _new_game(svc, 90210, request=f"m13-offer-{state_name}")
            env = svc._load(st["game_id"])
            env["player"].age = 30
            env["player"].grades = None
            env["player"].money = 250000
            env["balances"][env["player"].person_id] = 250000
            _force_state(env, state_name)
            roles, employers = careers_core.data()
            role_id = sorted(roles)[0]
            employer_id = next(eid for eid, e in employers.items()
                               if role_id in e["role_ids"])
            import random as _r
            res = careers_core.cmd_apply(
                env, env["player"],
                {"role_id": role_id, "employer_id": employer_id},
                _r.Random(1), None)
            offers.append((env, res["pending_decision"]))
        (env_s, pend_s), (env_d, pend_d) = offers
        offer_s = [o for o in careers_core.ensure(env_s)["offers"].values()
                   if o["status"] == "open"][-1]
        offer_d = [o for o in careers_core.ensure(env_d)["offers"].values()
                   if o["status"] == "open"][-1]
        self.assertNotEqual(offer_s["salary"], offer_d["salary"])
        self.assertEqual(offer_d["salary"], round(
            offer_s["salary"]
            * env_d["world"]["snapshot"]["salary_pct"] / 100))
        self.assertIsNone(pend_s["condition_note"])
        self.assertTrue(pend_d["condition_note"])
        self.assertNotIn("{", pend_d["condition_note"])


if __name__ == "__main__":
    unittest.main()
