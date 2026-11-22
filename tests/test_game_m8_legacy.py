"""M8 legacy engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M8/02-contracts-A.md (FROZEN v1) + kickoff
rulings 3/5/6/8/9/11/12. Real GameService objects; 3 hash seeds.
C's content/legacy catalogue is consumed defensively (absent -> the
evaluator skips the catalogue-driven achievement poll).

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m8_legacy
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)

from src.game.service import GameService  # noqa: E402
from src.game.features.legacy import (  # noqa: E402
    adopt_goal, abandon_goal, active_goal, goal_completed,
    unlock_achievement, achievement_unlocked,
    write_will, resolve_will, has_will,
    finalize_life, record_family_memory,
    money_at_least, children_count_at_least, age_at_least,
    countries_lived_at_least, owns_heirloom,
    family_tree, annual_hook,
    ensure_goals, ensure_achievements, ensure_wills,
    ensure_life_records, ensure_family_memory)
from src.game.features.legacy import projection as legacy_proj  # noqa: E402

AGE_TREE = {"kind": "age_at_least", "value": 30}


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, st):
    return svc._load(st["game_id"])


def setup(svc, seed, age=30, money=50000):
    st = new_game(svc, seed)
    env = load_env(svc, st)
    env["player"].age = age
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return st, env


def make_child(env, parent, tag, age=18, kind=None):
    from src.lifesim_lib.lifesim_lib import Gender
    from src.people.classes.child import Child
    from src.game.features.family_graph import graph
    child = Child("Bo", "Lee", Gender.Male, 50, 50)
    child.age = age
    child.person_id = f"p_child_{tag}"
    parent.children.append(child)
    parent.relations.append(child)
    if kind is None:
        kind = "biological" if parent.age > age else "adoptive"
    graph.add_parentage(env["graph"], child, parent, kind, "recorded")
    return child


class GoalCase(unittest.TestCase):
    def test_goal_lifecycle_one_active_exclusive_and_completion(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            gid = adopt_goal(env, player, goal_id="see_the_world",
                             label="See the world", check=AGE_TREE)
            self.assertIsNotNone(active_goal(env, player), seed)
            # one active at a time: typed 409 before any mutation
            before = dict(ensure_goals(env)["entries"])
            with self.assertRaises(PermissionError):
                adopt_goal(env, player, goal_id="other",
                           label="Other", check=AGE_TREE)
            self.assertEqual(ensure_goals(env)["entries"], before, seed)
            # exclusive group clash (ruling 5): a non-abandoned rival
            # blocks for LIFE (abandoning opts out; the one-active
            # rule is checked first)
            abandon_goal(env, player, gid)
            ensure_goals(env)["entries"].clear()
            a = adopt_goal(env, player, goal_id="modest_life",
                           label="A modest life", check=AGE_TREE,
                           exclusive_with=("fortune",))
            entry = ensure_goals(env)["entries"][a]
            entry["status"] = "completed"     # simulate a completed run
            with self.assertRaises(PermissionError):
                adopt_goal(env, player, goal_id="fortune",
                           label="A fortune", check=AGE_TREE,
                           exclusive_with=("modest_life",))
            # abandoning the completed rival's GROUP is impossible
            # (already completed) — but the OTHER direction works:
            # abandon opts out
            ensure_goals(env)["entries"].pop(a, None)
            b = adopt_goal(env, player, goal_id="modest_life",
                           label="A modest life", check=AGE_TREE,
                           exclusive_with=("fortune",))
            self.assertIsNotNone(b, seed)
            abandon_goal(env, player, b)
            # evaluator completes the goal at the age check
            adopt_goal(env, player, goal_id="age_goal",
                       label="Grow", check=AGE_TREE)
            player.age = 30
            env["turn"]["turn_id"] = "t_000002"
            events, money = annual_hook(env, svc)
            self.assertEqual(money, [], seed)
            self.assertTrue(any("Grow" in e["text"] for e in events),
                            seed)
            self.assertTrue(goal_completed(env, player, "age_goal"),
                            seed)
            self.assertIsNone(active_goal(env, player), seed)

    def test_goal_completion_via_real_year(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=29)
            env["turn"]["turn_id"] = "t_000001"
            adopt_goal(env, env["player"], goal_id="age_goal",
                       label="Grow", check={"kind": "age_at_least",
                                            "value": 30})
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"g-{seed}", "age_up", {})
            guard = 0
            while st.get("pending_decision") and guard < 25:
                d = st["pending_decision"]
                opt = next(o for o in d["options"]
                           if o.get("enabled", True))
                st = svc.command(st["game_id"], st["revision"],
                                 f"g-{seed}-{guard}", "resolve_decision",
                                 {"decision_id": d["id"],
                                  "option_id": opt["id"]})
                guard += 1
            env = load_env(svc, st)
            self.assertTrue(goal_completed(env, env["player"],
                                           "age_goal"), seed)


class AccessorCase(unittest.TestCase):
    def test_ruling_8_accessors(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=30, money=5000)
            player = env["player"]
            self.assertTrue(money_at_least(env, player, 5000), seed)
            self.assertFalse(money_at_least(env, player, 5001), seed)
            self.assertTrue(age_at_least(env, player, 30), seed)
            self.assertFalse(age_at_least(env, player, 31), seed)
            child = make_child(env, player, f"ac{seed}", age=10)
            self.assertTrue(
                children_count_at_least(env, player, 1), seed)
            self.assertFalse(
                children_count_at_least(env, player, 2), seed)
            # countries lived: creator country city only -> 1
            self.assertTrue(
                countries_lived_at_least(env, player, 1), seed)
            self.assertFalse(
                countries_lived_at_least(env, player, 2), seed)
            # the same probes work as v3 condition leaves (C's trees)
            from src.game import events as event_mod
            ctx = event_mod.GameContext(env, svc)
            for tree, want in (
                    ({"kind": "money_at_least", "value": 5000}, True),
                    ({"kind": "money_at_least", "value": 5001}, False),
                    ({"kind": "children_count_at_least", "value": 1},
                     True),
                    ({"kind": "countries_lived_at_least", "value": 2},
                     False)):
                got = event_mod.evaluate_v3_conditions(
                    {"all": [tree]}, ctx, {},
                    actor_id=player.person_id)
                self.assertEqual(got, want, (seed, tree))


class AchievementCase(unittest.TestCase):
    def test_unlock_is_save_wide_and_idempotent(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            a1 = unlock_achievement(env, player, "first_steps",
                                    label="It begins")
            a2 = unlock_achievement(env, player, "first_steps")
            self.assertEqual(a1, a2, seed)
            self.assertEqual(len(ensure_achievements(env)["entries"]),
                             1, seed)
            # per life ids recorded; projection lists it
            views = legacy_proj.legacy_views(env)
            self.assertEqual(len(views["legacy"]["achievements"]), 1,
                             seed)
            # life_completed leaf flips after a finalized record
            from src.game import events as event_mod
            ctx = event_mod.GameContext(env, svc)
            leaf = {"kind": "life_completed"}
            self.assertFalse(event_mod.evaluate_v3_conditions(
                {"all": [leaf]}, ctx, {}, actor_id=player.person_id),
                seed)
            finalize_life(env, player)
            self.assertTrue(event_mod.evaluate_v3_conditions(
                {"all": [leaf]}, ctx, {}, actor_id=player.person_id),
                seed)


class HeirloomWillCase(unittest.TestCase):
    def test_heirloom_flag_rides_inheritance_and_will_bequests(self):
        from src.game.features.assets.state import (
            register_possession, set_heirloom)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            parent = env["player"]
            plain = register_possession(env, parent,
                                        possession_id="console",
                                        label="Console",
                                        category="electronics",
                                        price=200)
            watch = register_possession(env, parent,
                                        possession_id="watch",
                                        label="Watch",
                                        category="collection",
                                        price=500, heirloom=True)
            self.assertTrue(owns_heirloom(env, parent), seed)
            set_heirloom(env, parent, plain, True)
            self.assertTrue(owns_heirloom(env, parent), seed)
            # two children; the will routes the watch to the younger
            heir_a = make_child(env, parent, f"a{seed}", age=20)
            heir_b = make_child(env, parent, f"b{seed}", age=18)
            will = write_will(env, parent, heir_id=heir_a.person_id,
                              bequests=[{"asset_id": watch,
                                         "heir_id": heir_b.person_id}])
            self.assertEqual(will["version"], 1, seed)
            with self.assertRaises(PermissionError):
                write_will(env, parent, heir_id="p_stranger")
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"hw-{seed}", "continue_as",
                             {"target_id": heir_a.person_id})
            self.assertEqual(st["status"], "alive", seed)
            env2 = load_env(svc, st)
            possessions = env2["assets"]["possessions"]
            # bequest routed to heir_b; other heirlooms follow the
            # will heir; the flag survives (ruling 11)
            self.assertEqual(possessions[watch]["owner_id"],
                             heir_b.person_id, seed)
            self.assertTrue(possessions[watch]["heirloom"], seed)
            self.assertEqual(possessions[plain]["owner_id"],
                             heir_a.person_id, seed)
            # the life record is stamped and accessible after
            # succession + reload
            records = ensure_life_records(env2)["entries"]
            self.assertIn(parent.person_id, records, seed)
            self.assertEqual(records[parent.person_id]
                             ["successor_id"], heir_a.person_id, seed)
            state = svc.get_state(st["game_id"])
            self.assertTrue(
                any(r["person_id"] == parent.person_id
                    for r in state["life_records"]), seed)

    def test_finalize_life_is_idempotent(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=50)
            player = env["player"]
            r1 = finalize_life(env, player)
            player.money = 12345
            r2 = finalize_life(env, player)
            self.assertIs(r1, r2, seed)
            self.assertNotEqual(r2["money_at_death"], 12345, seed)


class FamilyCase(unittest.TestCase):
    def test_family_memory_cap_and_uncover_count(self):
        from src.game.features.legacy.state import (
            FAMILY_MEMORY_CAP, FAMILY_MEMORY_PER_SUCCESSION)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            for i in range(FAMILY_MEMORY_CAP + 4):
                record_family_memory(env, player,
                                     f"memory number {i}")
            mem = ensure_family_memory(env)["entries"]
            self.assertEqual(len(mem), FAMILY_MEMORY_CAP, seed)
            self.assertEqual(mem[0]["text"], "memory number 4", seed)
            views = legacy_proj.legacy_views(env)
            visible = views["legacy"]["family_memory"]
            self.assertEqual(len(visible),
                             FAMILY_MEMORY_PER_SUCCESSION, seed)
            self.assertEqual(views["legacy"]["uncover_count"],
                             FAMILY_MEMORY_CAP -
                             FAMILY_MEMORY_PER_SUCCESSION, seed)

    def test_finalize_life_projects_a_cause_label(self):
        """The projection keeps `cause` as the snake_case logic value
        and adds a human `cause_label` for B."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=90)
            player = env["player"]
            finalize_life(env, player)
            records = ensure_life_records(env)["entries"]
            rec = records[player.person_id]
            rec["cause"] = "old_age"   # as C's content will stamp it
            views = legacy_proj.legacy_views(env)
            row = next(r for r in views["life_records"]
                       if r["person_id"] == player.person_id)
            self.assertEqual(row["cause"], "old_age", seed)
            self.assertEqual(row["cause_label"], "Old age", seed)
            # unknown vocab still title-cases honestly; absent stays
            # null (never invented)
            rec["cause"] = "freak_golf_accident"
            views = legacy_proj.legacy_views(env)
            row = next(r for r in views["life_records"]
                       if r["person_id"] == player.person_id)
            self.assertEqual(row["cause_label"], "Freak Golf Accident",
                             seed)
            rec["cause"] = None
            views = legacy_proj.legacy_views(env)
            row = next(r for r in views["life_records"]
                       if r["person_id"] == player.person_id)
            self.assertIsNone(row["cause_label"], seed)

    def test_family_tree_derivation_with_adoption(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            parent = env["player"]
            bio = make_child(env, parent, f"bio{seed}", age=18)
            adopted = make_child(env, parent, f"ad{seed}", age=15,
                             kind="adoptive")
            tree = family_tree(env)
            ids = {n["person_id"] for n in tree["nodes"]}
            self.assertIn(parent.person_id, ids, seed)
            self.assertIn(bio.person_id, ids, seed)
            self.assertIn(adopted.person_id, ids, seed)
            kinds = {(e["parent_id"], e["child_id"]): e["kind"]
                     for e in tree["edges"] if isinstance(e, dict)}
            self.assertEqual(
                kinds[(parent.person_id, adopted.person_id)],
                "adoptive", seed)
            # no self-siblings: a person never appears twice
            self.assertEqual(len(ids), len(tree["nodes"]), seed)


class MigrationCase(unittest.TestCase):
    def test_pre_m8_save_validates_to_empty_envelopes(self):
        svc = make_service()
        st = new_game(svc, SEEDS[1])
        env = load_env(svc, st)
        for key in ("goals", "achievements", "wills", "life_records",
                    "family_memory"):
            del env[key]
        svc._save(env)
        env2 = load_env(svc, st)
        self.assertEqual(ensure_goals(env2)["entries"], {})
        self.assertEqual(ensure_achievements(env2)["entries"], {})
        self.assertEqual(ensure_wills(env2)["entries"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["legacy"]["goals"], [])
        self.assertEqual(state["legacy"]["achievements"], [])
        self.assertEqual(state["legacy"]["heirlooms"], [])
        self.assertEqual(state["legacy"]["family_memory"], [])
        self.assertEqual(state["legacy"]["uncover_count"], 0)
        self.assertEqual(state["life_records"], [])
        self.assertIsNotNone(state["family_tree"])


if __name__ == "__main__":
    unittest.main()
