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


class Ruling8ExtensionCase(unittest.TestCase):
    """M8 Amendment (ruling 8 extension): C's save-wide achievements
    as frozen-vocabulary check trees — the six probes that replaced
    the opaque a:* eval ids, read-only and absent-safe."""

    def _leaf(self, env, svc, person, tree):
        from src.game import events as event_mod
        ctx = event_mod.GameContext(env, svc)
        return event_mod.evaluate_v3_conditions(
            {"all": [tree]}, ctx, {}, actor_id=person.person_id)

    def test_holiday_ever_booked_reads_the_ledger(self):
        from src.game.features.legacy import holiday_ever_booked
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            self.assertFalse(holiday_ever_booked(env, player), seed)
            env["ledger"].append({
                "id": "le_1", "source_key": "t_x:places:m7:holiday:"
                "beach_week:acct:main",
                "turn_id": "t_x", "age": 30, "person_id":
                player.person_id, "category": "expenses",
                "amount": -900, "balance_after": 0,
                "description": "holiday"})
            self.assertTrue(holiday_ever_booked(env, player), seed)
            self.assertTrue(self._leaf(env, svc, player,
                                       {"kind": "holiday_ever_booked"}),
                            seed)

    def test_friend_made_reads_social_state(self):
        from src.game.features.legacy import friend_made
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            self.assertFalse(friend_made(env, player), seed)
            env.setdefault("social_state", {"schema_version": 1,
                                            "next_num": 1, "people": {},
                                            "best_friend": None,
                                            "popularity": {}})[
                "people"]["p_x"] = {"kind": "friend", "closeness": 50,
                                    "status": "active"}
            self.assertTrue(friend_made(env, player), seed)

    def test_homeowning_generations_and_dynasty_probe(self):
        from src.game.features.legacy import (
            homeowning_generations_at_least)
        from src.game.features.assets import acquire_home
        # noqa: F401  (module-level name for the shared helper below)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            player = env["player"]
            self.assertFalse(
                homeowning_generations_at_least(env, player, 1), seed)
            acquire_home(env, player, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding="cash")
            self.assertTrue(
                homeowning_generations_at_least(env, player, 1), seed)
            # finalize stamps owned_home_at_death for the dynasty
            finalize_life(env, player)
            svc._save(env)
            env2 = load_env(svc, st)
            env2["assets"]["homes"] = {}   # next generation, no home
            self.assertTrue(
                homeowning_generations_at_least(env2, env2["player"],
                                                1), seed)
            self.assertFalse(
                homeowning_generations_at_least(env2, env2["player"],
                                                2), seed)

    def test_pet_inherited_stamp_at_succession(self):
        from src.game.features.legacy import pet_inherited
        from src.game.features.assets import acquire_home
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40)
            parent = env["player"]
            acquire_home(env, parent, home_id="terrace",
                         label="Terrace", tier="mid", price=40000,
                         funding="cash")
            pet = _adopt(env, parent, "Biscuit")
            heir = make_child(env, parent, f"dog{seed}", age=20)
            self.assertFalse(pet_inherited(env, heir), seed)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            svc.command(st["game_id"], st["revision"], f"pd-{seed}",
                        "continue_as", {"target_id": heir.person_id})
            env2 = load_env(svc, st)
            self.assertEqual(
                env2["pets"]["entries"][pet]["inherited_from"],
                parent.person_id, seed)
            self.assertTrue(pet_inherited(env2, env2["player"]), seed)
            self.assertTrue(self._leaf(env2, svc, env2["player"],
                                       {"kind": "pet_inherited"}), seed)

    def test_save_net_worth_and_pets_remembered(self):
        from src.game.features.legacy import (
            save_net_worth_at_least, pets_remembered_count_at_least)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            self.assertTrue(
                save_net_worth_at_least(env, player, 60000), seed)
            self.assertFalse(
                save_net_worth_at_least(env, player, 60001), seed)
            # a completed life contributes its stamped net worth
            finalize_life(env, player)
            svc._save(env)
            env2 = load_env(svc, st)
            env2["player"].money = 0
            env2["balances"][env2["player"].person_id] = 0
            self.assertTrue(
                save_net_worth_at_least(env2, env2["player"], 60000),
                seed)
            # rainbow road counts deceased pets across the save
            self.assertFalse(
                pets_remembered_count_at_least(env2, env2["player"], 1),
                seed)
            env2["pets"]["entries"]["pet_9"] = {
                "pet_id": "pet_9", "name": "Rex", "species_id": "x",
                "label": "Rex", "adopted_turn": "t_0",
                "owner_id": "someone", "age_years": 3,
                "lifespan_years": 3, "status": "deceased",
                "deceased_turn": "t_5"}
            self.assertTrue(
                pets_remembered_count_at_least(env2, env2["player"], 1),
                seed)


def _adopt(env, person, name):
    from src.game.features.places import adopt_pet
    return adopt_pet(env, person, species_id="shelter_dog", name=name)


class EvaluatorCase(unittest.TestCase):
    """Codex M8 #4/#6: the yearly evaluator consumes the REAL
    catalogue's frozen achievement_id (one-shot, save-wide, stable
    across reload AND succession); per-life travel goals read only
    the actor's OWN residence history, with a SEPARATE save-wide
    aggregation for travel achievements."""

    def _employ(self, env, person):
        from src.game.features.careers import core as careers_core
        st = careers_core.ensure(env)
        asn_id = f"ca_{st['next_num']}"
        st["next_num"] += 1
        st["assignments"][person.person_id] = {
            "assignment_id": asn_id, "role_id": "app_electrician",
            "employer_id": "voltworks", "salary": 42000, "hours": 38,
            "accepted_turn": "t_000000", "accepted_age": person.age,
            "role_tenure": 0, "status": "active"}
        careers_core.apply_adapter(env, person)

    def test_real_catalogue_and_evaluator_one_shot(self):
        from src.game.content import legacy as content
        rows = content.achievements()
        job_row = next(r for r in rows
                       if r.get("check", {}).get("kind")
                       == "active_assignment")
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            self._employ(env, player)
            self.assertFalse(
                achievement_unlocked(env, job_row["achievement_id"]),
                seed)
            events, money = annual_hook(env, svc)
            self.assertEqual(money, [], seed)
            self.assertTrue(
                achievement_unlocked(env, job_row["achievement_id"]),
                seed)
            # the unlocked set may include other satisfied starter
            # checks — every entry must key a REAL achievement_id,
            # and the job one must be there
            entries = ensure_achievements(env)["entries"]
            real_ids = {r["achievement_id"] for r in rows}
            for e in entries.values():
                self.assertIn(e["catalogue_id"], real_ids, seed)
            self.assertIn(job_row["achievement_id"],
                          {e["catalogue_id"] for e in
                           entries.values()}, seed)
            n_after_first = len(entries)
            # re-running the hook does NOT duplicate
            annual_hook(env, svc)
            self.assertEqual(len(ensure_achievements(env)
                                 ["entries"]), n_after_first, seed)
            # reload: same set, still one entry per id
            svc._save(env)
            env2 = load_env(svc, st)
            self.assertTrue(achievement_unlocked(
                env2, job_row["achievement_id"]), seed)
            self.assertEqual(
                len(ensure_achievements(env2)["entries"]),
                n_after_first, seed)
            # succession: save-wide — the new life sees the unlock,
            # still exactly one entry per id
            heir = make_child(env2, env2["player"], f"ev{seed}",
                              age=20)
            env2["status"] = "dead"
            env2["dead_ids"].append(player.person_id)
            svc._save(env2)
            st2 = svc.command(st["game_id"], st["revision"],
                              f"ev-{seed}", "continue_as",
                              {"target_id": heir.person_id})
            env3 = load_env(svc, st2)
            self.assertTrue(achievement_unlocked(
                env3, job_row["achievement_id"]), seed)
            self.assertEqual(
                len(ensure_achievements(env3)["entries"]),
                n_after_first, seed)

    def test_travel_goal_per_life_vs_save_wide_aggregation(self):
        from src.game.features.places import (
            move_residence, resolve_residence)
        from src.game.features.legacy import (
            countries_lived_at_least, save_countries_lived_at_least)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=40, money=90000)
            parent = env["player"]
            resolve_residence(env)
            # parent: Australia -> Poland (own history, 2 countries)
            move_residence(env, parent, city_id="old_town")
            self.assertTrue(
                countries_lived_at_least(env, parent, 2), seed)
            self.assertFalse(
                countries_lived_at_least(env, parent, 3), seed)
            svc._save(env)
            # succession; the heir has NOT travelled
            heir = make_child(env, parent, f"tv{seed}", age=20)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"tv-{seed}", "continue_as",
                             {"target_id": heir.person_id})
            env2 = load_env(svc, st)
            heir_now = env2["player"]
            # per-life (Codex #6): the heir counts ONLY their own
            # history + current residence — the parent's Poland move
            # is not theirs yet the residence carries over, so 1
            self.assertTrue(
                countries_lived_at_least(env2, heir_now, 1), seed)
            self.assertFalse(
                countries_lived_at_least(env2, heir_now, 2), seed)
            # save-wide: parent's Australia+Poland plus the heir's
            # current residence (Poland) = 2; one more move -> 3
            self.assertTrue(
                save_countries_lived_at_least(env2, heir_now, 2), seed)
            self.assertFalse(
                save_countries_lived_at_least(env2, heir_now, 3), seed)
            move_residence(env2, heir_now, city_id="samba_bay")
            self.assertTrue(
                save_countries_lived_at_least(env2, heir_now, 3), seed)
            # ...while the heir's own per-life count is 2
            self.assertTrue(
                countries_lived_at_least(env2, heir_now, 2), seed)
            self.assertFalse(
                countries_lived_at_least(env2, heir_now, 3), seed)
            # move_history entries are owner-stamped
            owners = {row.get("owner_id")
                      for row in env2["places"]["move_history"]}
            self.assertIn(parent.person_id, owners, seed)
            self.assertIn(heir_now.person_id, owners, seed)


class ProvenanceAndTreeCase(unittest.TestCase):
    """Codex M8 #5/#7: heirloom provenance (origin life/name/
    generation) is stamped ONCE at acquisition, preserved across
    holders and projected; the family tree keeps archived ancestors
    with generations derived from recorded life generations along
    parentage edges — never traversal order."""

    def test_provenance_across_two_real_successions(self):
        from src.game.features.assets.state import (
            register_possession, set_heirloom)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45, money=60000)
            gen1 = env["player"]
            watch = register_possession(
                env, gen1, possession_id="watch", label="Watch",
                category="collection", price=500, heirloom=True)
            prov = env["assets"]["possessions"][watch][
                "heirloom_provenance"]
            self.assertEqual(prov["origin_life_id"], gen1.person_id,
                             seed)
            self.assertEqual(prov["origin_name"], gen1.name, seed)
            self.assertEqual(prov["origin_generation"], 1, seed)
            # projected provenance fields
            views = legacy_proj.legacy_views(env)
            row = views["legacy"]["heirlooms"][0]
            self.assertEqual(row["origin_name"], gen1.name, seed)
            self.assertEqual(row["origin_generation"], 1, seed)
            # first succession
            heir = make_child(env, gen1, f"pv{seed}", age=20)
            env["status"] = "dead"
            env["dead_ids"].append(gen1.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"pv-{seed}", "continue_as",
                             {"target_id": heir.person_id})
            env2 = load_env(svc, st)
            gen2 = env2["player"]
            rec = env2["assets"]["possessions"][watch]
            self.assertEqual(rec["owner_id"], gen2.person_id, seed)
            self.assertEqual(rec["heirloom_provenance"], prov, seed)
            # gen2 flags their OWN keepsake: provenance is THEIRS
            keep = register_possession(
                env2, gen2, possession_id="quilt", label="Quilt",
                category="collection", price=120)
            set_heirloom(env2, gen2, keep, True)
            prov2 = env2["assets"]["possessions"][keep][
                "heirloom_provenance"]
            self.assertEqual(prov2["origin_life_id"], gen2.person_id,
                             seed)
            self.assertEqual(prov2["origin_generation"], 2, seed)
            svc._save(env2)
            # second succession
            heir2 = make_child(env2, gen2, f"pv2{seed}", age=18)
            env2["status"] = "dead"
            env2["dead_ids"].append(gen2.person_id)
            svc._save(env2)
            st2 = svc.command(st["game_id"], st["revision"],
                              f"pv2-{seed}", "continue_as",
                              {"target_id": heir2.person_id})
            env3 = load_env(svc, st2)
            for aid, want_prov in ((watch, prov), (keep, prov2)):
                rec = env3["assets"]["possessions"][aid]
                self.assertEqual(rec["heirloom_provenance"],
                                 want_prov, (seed, aid))
            # projection under the gen-3 holder shows both origins
            state = svc.get_state(st2["game_id"])
            rows = {r["asset_id"]: r for r in
                    state["legacy"]["heirlooms"]}
            self.assertEqual(rows[watch]["origin_name"], gen1.name,
                             seed)
            self.assertEqual(rows[watch]["origin_generation"], 1,
                             seed)
            self.assertEqual(rows[keep]["origin_generation"], 2,
                             seed)

    def test_tree_keeps_archived_ancestors_with_recorded_generations(
            self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45)
            gen1 = env["player"]
            bio = make_child(env, gen1, f"t1{seed}", age=20)
            adopted = make_child(env, gen1, f"t2{seed}", age=15,
                                 kind="adoptive")
            env["status"] = "dead"
            env["dead_ids"].append(gen1.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"tr-{seed}", "continue_as",
                             {"target_id": bio.person_id})
            env2 = load_env(svc, st)
            gen2 = env2["player"]
            gen3_child = make_child(env2, gen2, f"t3{seed}", age=18)
            env2["status"] = "dead"
            env2["dead_ids"].append(gen2.person_id)
            svc._save(env2)
            st2 = svc.command(st["game_id"], st["revision"],
                              f"tr2-{seed}", "continue_as",
                              {"target_id": gen3_child.person_id})
            env3 = load_env(svc, st2)
            tree = family_tree(env3)
            by_id = {n["person_id"]: n for n in tree["nodes"]}
            # both archived ancestors are still in the tree...
            self.assertIn(gen1.person_id, by_id, seed)
            self.assertIn(gen2.person_id, by_id, seed)
            self.assertFalse(by_id[gen1.person_id]["alive"], seed)
            # ...with RECORDED generations (1, 2) even though the
            # traversal starts at generation 3
            self.assertEqual(by_id[gen1.person_id]["generation"], 1,
                             seed)
            self.assertEqual(by_id[gen2.person_id]["generation"], 2,
                             seed)
            self.assertEqual(
                by_id[gen3_child.person_id]["generation"], 3, seed)
            # parentage edges, biological and adoptive
            pedges = {(e["parent_id"], e["child_id"]): e["kind"]
                      for e in tree["edges"] if isinstance(e, dict)}
            self.assertEqual(
                pedges[(gen1.person_id, bio.person_id)],
                "biological", seed)
            self.assertEqual(
                pedges[(gen1.person_id, adopted.person_id)],
                "adoptive", seed)
            self.assertEqual(
                pedges[(gen2.person_id, gen3_child.person_id)],
                "biological", seed)
            # no duplicate nodes
            self.assertEqual(len(by_id), len(tree["nodes"]), seed)


class ReReviewCase(unittest.TestCase):
    """Codex M8 re-review: R1 tree generations propagate across
    MULTIPLE edges (reversed order, adoptive edges, living chains);
    R2 owner-less legacy travel history is owner-stamped at LOAD so it
    never wildcards across succession."""

    def test_tree_propagates_across_three_living_generations(self):
        from src.game.features.family_graph import graph
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=50)
            gen1 = env["player"]
            child = make_child(env, gen1, f"r1a{seed}", age=30)
            # Child carries no children/relations lists of its own
            child.children = []
            child.relations = []
            grand = make_child(env, child, f"r1b{seed}", age=10)
            adopted = make_child(env, gen1, f"r1c{seed}", age=8,
                                 kind="adoptive")
            # REVERSED parentage order in the canonical graph: move
            # the grandchild edge first so a single-pass propagation
            # would stop after one edge
            parentage = env["graph"]["parentage"]
            edge = next(e for e in parentage
                        if e["child_id"] == grand.person_id)
            parentage.remove(edge)
            parentage.insert(0, edge)
            tree = family_tree(env)
            by_id = {n["person_id"]: n for n in tree["nodes"]}
            self.assertEqual(by_id[gen1.person_id]["generation"],
                             1, seed)
            self.assertEqual(by_id[child.person_id]["generation"],
                             2, seed)
            # the fixpoint crosses TWO edges from the anchor
            self.assertEqual(by_id[grand.person_id]["generation"],
                             3, seed)
            # adoptive edges propagate the same way
            self.assertEqual(by_id[adopted.person_id]["generation"],
                             2, seed)
            pedges = {(e["parent_id"], e["child_id"]): e["kind"]
                      for e in tree["edges"] if isinstance(e, dict)}
            self.assertEqual(
                pedges[(gen1.person_id, adopted.person_id)],
                "adoptive", seed)

    def test_recorded_anchors_are_never_rederived(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=50)
            gen1 = env["player"]
            child = make_child(env, gen1, f"ra{seed}", age=30)
            finalize_life(env, child)   # child "recorded" at gen 1?
            # stamp the RECORD the tree must protect: child at
            # generation 2 regardless of edge direction tricks
            ensure_life_records(env)["entries"][child.person_id][
                "generation"] = 2
            tree = family_tree(env)
            by_id = {n["person_id"]: n for n in tree["nodes"]}
            self.assertEqual(by_id[child.person_id]["generation"],
                             2, seed)
            self.assertEqual(by_id[gen1.person_id]["generation"],
                             1, seed)

    def test_ownerless_travel_history_stamped_at_load(self):
        from src.game.features.places import move_residence
        from src.game.features.legacy import (
            countries_lived_at_least)
        from src.game.features.places.state import ensure_places
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45, money=90000)
            parent = env["player"]
            # craft the pre-fix shape: owner-less history rows (the
            # parent travelled: Australia -> Poland)
            ensure_places(env)["move_history"] = [{
                "city_id": "old_town", "from_turn": "t_000001",
                "to_turn": "t_000002"}]
            svc._save(env)
            # LOAD normalizes: the rows belong to the CURRENT player
            # (the parent), not a wildcard
            env = load_env(svc, st)
            parent = env["player"]  # re-capture after the reload
            rows = ensure_places(env)["move_history"]
            self.assertEqual(rows[0]["owner_id"], parent.person_id,
                             seed)
            svc._save(env)
            env = load_env(svc, st)
            parent = env["player"]
            self.assertEqual(ensure_places(env)["move_history"][0]
                             ["owner_id"], parent.person_id, seed)
            # succession, then the HEIR's first move
            heir = make_child(env, parent, f"r2{seed}", age=20)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"r2-{seed}", "continue_as",
                             {"target_id": heir.person_id})
            env2 = load_env(svc, st)
            heir_now = env2["player"]
            # per-life (Codex #6): the heir counts ONLY their own
            # history — the normalized parent rows are not theirs
            self.assertTrue(
                countries_lived_at_least(env2, heir_now, 1), seed)
            self.assertFalse(
                countries_lived_at_least(env2, heir_now, 2), seed)
            move_residence(env2, heir_now, city_id="samba_bay")
            self.assertTrue(
                countries_lived_at_least(env2, heir_now, 2), seed)
            self.assertFalse(
                countries_lived_at_least(env2, heir_now, 3), seed)


class SuccessionOrderingCase(unittest.TestCase):
    """Codex M8 #2/#3: the life record is stamped at EVERY terminal
    death seam BEFORE the estate transfer (pre-transfer figures, and
    a life with no heir still gets a record); at succession only the
    successor link is added. A VALID will chooses the successor — the
    will heir is validated against M2 eligibility BEFORE selection;
    a payload naming someone else refuses typed 409; an invalid will
    heir falls back with a journal line. Bequests route from the
    PRE-TRANSFER ownership snapshot."""

    def _family(self, svc, seed, money=50000):
        st, env = setup(svc, seed, age=45, money=money)
        parent = env["player"]
        heir_a = make_child(env, parent, f"sa{seed}", age=22)
        heir_b = make_child(env, parent, f"sb{seed}", age=20)
        return st, env, parent, heir_a, heir_b

    def test_record_stamped_at_death_before_any_transfer(self):
        # Codex #3: a real terminal seam (surrender double-confirm)
        # stamps the record with the DECEASED's own figures
        from src.menus import rule_actions
        if "surrender" not in getattr(rule_actions, "_SELF_ACTIONS", {}):
            self.skipTest("surrender action unavailable")
        for seed in SEEDS:
            svc = make_service()
            st, env, parent, heir_a, heir_b = self._family(
                svc, seed, money=50000)
            env["turn"]["turn_id"] = "t_000001"
            svc._save(env)
            st = svc.get_state(st["game_id"])
            self.assertIn("surrender",
                          {a["id"] for a in st["available_actions"]})
            st = svc.command(st["game_id"], st["revision"],
                             f"sd-{seed}", "surrender", {})
            while st["status"] != "dead":
                d = st["pending_decision"]
                opt = next(
                    (o for o in d["options"]
                     if o["id"] in ("ask_final", "surrender")),
                    d["options"][-1])
                st = svc.command(st["game_id"], st["revision"],
                                 f"sd-{seed}-{d['id']}",
                                 "resolve_decision",
                                 {"decision_id": d["id"],
                                  "option_id": opt["id"]})
            env = load_env(svc, st)
            records = env["life_records"]["entries"]
            self.assertIn(parent.person_id, records, seed)
            rec = records[parent.person_id]
            # pre-transfer figures: the estate legs have NOT posted
            # yet (no continue_as happened), and the record exists
            # even though nobody continued
            self.assertEqual(rec["money_at_death"], 50000, seed)
            self.assertEqual(rec["age_at_death"], 45, seed)
            self.assertIsNone(rec["successor_id"], seed)
            # reload: still there, no heir needed
            env = load_env(svc, st)
            self.assertIn(parent.person_id,
                          env["life_records"]["entries"], seed)

    def test_record_figures_survive_the_estate_transfer(self):
        # Codex #3: money_at_death stays the deceased's own even
        # after continue_as posts the estate share
        for seed in SEEDS:
            svc = make_service()
            st, env, parent, heir_a, heir_b = self._family(
                svc, seed, money=50000)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.get_state(st["game_id"])
            st = svc.command(st["game_id"], st["revision"],
                             f"se-{seed}", "continue_as",
                             {"target_id": heir_a.person_id})
            env = load_env(svc, st)
            rec = env["life_records"]["entries"][parent.person_id]
            self.assertEqual(rec["money_at_death"], 50000, seed)
            self.assertEqual(rec["successor_id"], heir_a.person_id,
                             seed)
            # the heir's share was posted; the deceased's record was
            # not rewritten by it
            self.assertNotEqual(env["player"].money, 50000, seed)

    def test_valid_will_overrides_successor_selection(self):
        # Codex #2: the will heir is chosen even when the payload
        # names the other child — and a conflicting payload refuses
        for seed in SEEDS:
            svc = make_service()
            st, env, parent, heir_a, heir_b = self._family(svc, seed)
            write_will(env, parent, heir_id=heir_b.person_id)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            # payload names the OTHER child: typed 409
            from src.game.service import GameError
            st0 = svc.get_state(st["game_id"])
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], st0["revision"],
                            f"sw-{seed}", "continue_as",
                            {"target_id": heir_a.person_id})
            self.assertEqual(ctx.exception.status, 409, seed)
            # env unchanged by the refused command
            env1 = load_env(svc, st)
            self.assertNotIn(parent.person_id,
                             env1["life_records"]["entries"], seed)
            # payload names the will heir: succession proceeds
            st = svc.command(st["game_id"], st0["revision"],
                             f"sw2-{seed}", "continue_as",
                             {"target_id": heir_b.person_id})
            self.assertEqual(st["status"], "alive", seed)
            env2 = load_env(svc, st)
            self.assertEqual(st["player_id"], heir_b.person_id, seed)
            self.assertEqual(
                env2["life_records"]["entries"][parent.person_id]
                ["successor_id"], heir_b.person_id, seed)

    def test_invalid_will_heir_falls_back_with_journal(self):
        # the will names a VALID heir who dies before the parent —
        # at succession the will heir is ineligible, the payload
        # choice stands, and a journal line records the fallback
        for seed in SEEDS:
            svc = make_service()
            st, env, parent, heir_a, heir_b = self._family(svc, seed)
            write_will(env, parent, heir_id=heir_b.person_id)
            env["player"].children.remove(heir_b)
            env["dead_ids"].append(heir_b.person_id)
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"sf-{seed}", "continue_as",
                             {"target_id": heir_a.person_id})
            self.assertEqual(st["player_id"], heir_a.person_id, seed)
            env2 = load_env(svc, st)
            self.assertTrue(any("could not inherit" in e["text"]
                                for e in env2["journal"]), seed)

    def test_bequests_route_from_the_pre_transfer_snapshot(self):
        from src.game.features.assets.state import register_possession
        for seed in SEEDS:
            svc = make_service()
            st, env, parent, heir_a, heir_b = self._family(svc, seed)
            watch = register_possession(
                env, parent, possession_id="watch", label="Watch",
                category="collection", price=500, heirloom=True)
            # a possession the deceased already GAVE AWAY pre-death
            gone = register_possession(
                env, parent, possession_id="console",
                label="Console", category="electronics", price=200)
            env["assets"]["possessions"][gone]["owner_id"] = \
                heir_a.person_id
            write_will(env, parent,
                       bequests=[{"asset_id": watch,
                                  "heir_id": heir_b.person_id},
                                 {"asset_id": gone,
                                  "heir_id": heir_b.person_id}])
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"sb2-{seed}", "continue_as",
                             {"target_id": heir_a.person_id})
            env2 = load_env(svc, st)
            possessions = env2["assets"]["possessions"]
            # the deceased's watch routes to heir_b...
            self.assertEqual(possessions[watch]["owner_id"],
                             heir_b.person_id, seed)
            # ...but the pre-given console stays with heir_a
            self.assertEqual(possessions[gone]["owner_id"],
                             heir_a.person_id, seed)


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
