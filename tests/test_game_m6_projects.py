"""M6 projects/consequences engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M6/02-contracts-A.md (FROZEN v1) + rulings in
00-kickoff.md. Real GameService objects; 3 hash seeds where it matters.
Covers: budget cap + tradeoff, progress accrual & single completion,
overcommit cost/clearing, due-consequence firing exactly once across
reload, expiry across generations, no-duplicated-rewards, migration to
empty, and the record_consequence v3 domain registration.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m6_projects
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from src.game.service import GameError, GameService  # noqa: E402
from src.game.features.projects import (  # noqa: E402
    start_project, add_hours, abandon_project, committed_hours,
    free_hours, record_consequence, apply_due, ensure,
    ensure_consequences, TIME_BUDGET_HOURS_PER_WEEK as BUDGET)
from src.game.features.projects import phase as projects_phase  # noqa: E402
from src.game.features.projects import projection as projects_proj  # noqa: E402

SEEDS = [7, 4242, 90210]

os.makedirs(os.path.expanduser("~/.lifesim-tmp"), exist_ok=True)


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, gid):
    return svc._load(gid)


def run_phase(svc, env):
    """Run the projects phase and post its result exactly like the
    coordinator does (one poster for money, one for journal events)."""
    from src.game import rule_adapter
    result = projects_phase.run_projects_phase(env, None, svc, None)
    rule_adapter.post_money_entries(
        env, svc, env["turn"]["turn_id"], env["player"].age,
        result["money_entries"])
    rule_adapter.journal_events(env, result["events"])
    return result


def legs_of(env, occurrence_part):
    return [r for r in env["ledger"]
            if occurrence_part in r["source_key"]]


def setup_env(svc, seed, turn="t_000001"):
    st = new_game(svc, seed)
    env = load_env(svc, st["game_id"])
    env["player"].age = 20
    env["turn"]["turn_id"] = turn
    return st, env


def _catalogue_hours():
    """C's advertised hours options per project id, straight from the
    live catalogue (the engine validates against these — the test must
    never hardcode hours)."""
    from src.game.content import projects as content
    return {p["project_id"]: sorted(content.hours_options(p))
            for p in content.projects()}


class BudgetCase(unittest.TestCase):
    def test_budget_cap_and_tradeoff(self):
        hours_by_id = _catalogue_hours()
        self.assertTrue(hours_by_id)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            # greedy fill to the cap using each catalogue entry's own
            # advertised options — legal, no tradeoff needed
            fill_committed = 0
            started = []  # (engine project_id, hours, catalogue_id)
            for cid, options in hours_by_id.items():
                h_big = options[-1]
                if committed_hours(env, player) + h_big > BUDGET:
                    break
                pid = start_project(env, player, catalogue_id=cid,
                                    label=cid, required=10000,
                                    hours_per_week=h_big)
                started.append((pid, h_big, cid))
                fill_committed += h_big
            self.assertTrue(started, seed)
            self.assertEqual(committed_hours(env, player), fill_committed,
                             seed)
            # the next start crosses the cap: typed 409 BEFORE any
            # mutation (entries byte-identical afterwards)
            over_cid, over_options = next(
                (cid, o) for cid, o in hours_by_id.items()
                if all(s[2] != cid for s in started))
            entries_before = dict(ensure(env)["entries"])
            with self.assertRaises(PermissionError):
                start_project(env, player, catalogue_id=over_cid,
                              label=over_cid, required=200,
                              hours_per_week=over_options[-1])
            self.assertEqual(ensure(env)["entries"], entries_before, seed)
            # the ONLY over-budget path is the explicit tradeoff
            p_over = start_project(env, player, catalogue_id=over_cid,
                                   label=over_cid, required=200,
                                   hours_per_week=over_options[-1],
                                   tradeoff=True)
            self.assertTrue(ensure(env)["overcommit"]["active"], seed)
            self.assertEqual(committed_hours(env, player),
                             fill_committed + over_options[-1], seed)
            # add_hours re-budgets inside the applier too: any change
            # while over the cap without tradeoff is refused
            with self.assertRaises(PermissionError):
                add_hours(env, player, started[0][0], started[0][1])
            # abandonment is always legal and brings the household back
            # within budget, which clears overcommit at the phase
            abandon_project(env, player, p_over)
            run_phase(svc, env)
            self.assertFalse(ensure(env)["overcommit"]["active"], seed)
            self.assertEqual(committed_hours(env, player), fill_committed,
                             seed)


class FreeHoursCase(unittest.TestCase):
    """Amendment 1 (BACKLOG): the budget is FREE time — the base pool
    minus fixed obligations (school/university by stage, job hours from
    careers state). Targets: child ~12 h, student ~15, full-time worker
    ~18, unemployed adult/retiree 40."""

    def test_free_hours_by_obligations(self):
        from src.game.features.careers import core as careers_core
        from src.game.features.education import core as education_core
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            pid = player.person_id
            # unemployed adult / retiree: the full pool
            player.age = 25
            player.grades = None
            self.assertEqual(free_hours(env, player), 40, seed)
            # child in school
            player.age = 10
            player.grades = 60
            self.assertEqual(free_hours(env, player), 12, seed)
            # university student (active enrolment, no school grades)
            player.age = 20
            player.grades = None
            edu = education_core.ensure(env)
            edu["enrollments"]["e_test"] = {
                "enrollment_id": "e_test", "person_id": pid,
                "program_id": "prog_test", "status": "active"}
            self.assertEqual(free_hours(env, player), 15, seed)
            del edu["enrollments"]["e_test"]
            # full-time job (assignment hours >= 30)
            car = careers_core.ensure(env)
            car["assignments"][pid] = {
                "assignment_id": "ca_test", "role_id": "r",
                "employer_id": "e", "salary": 1, "hours": 38,
                "status": "active"}
            self.assertEqual(free_hours(env, player), 18, seed)
            # part-time job (hours < 30)
            car["assignments"][pid]["hours"] = 20
            self.assertEqual(free_hours(env, player), 20, seed)

    def test_budget_gate_uses_free_hours(self):
        hours_by_id = _catalogue_hours()
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            player.age = 10
            player.grades = 60
            budget = free_hours(env, player)
            self.assertEqual(budget, 12, seed)
            cid1, cid2 = list(hours_by_id)[:2]
            # pick options that FIT the child's budget for the first
            # project; the second uses its max and must cross it
            fits = [o for o in hours_by_id[cid1] if o <= budget]
            self.assertTrue(fits, seed)
            h1 = fits[-1]
            h2 = hours_by_id[cid2][-1]
            if h1 + h2 <= budget:
                self.skipTest("catalogue options cannot cross the "
                              "child budget")
            start_project(env, player, catalogue_id=cid1,
                          label=cid1, required=9000,
                          hours_per_week=h1)
            self.assertEqual(committed_hours(env, player), h1, seed)
            # a second hobby crossing the child's 12 h: typed 409
            with self.assertRaises(PermissionError):
                start_project(env, player, catalogue_id=cid2,
                              label=cid2, required=9000,
                              hours_per_week=h2)
            # the tradeoff toggle remains the only over-budget path
            start_project(env, player, catalogue_id=cid2,
                          label=cid2, required=9000,
                          hours_per_week=h2, tradeoff=True)
            self.assertTrue(ensure(env)["overcommit"]["active"], seed)
            view = projects_proj.projects_view(env)
            self.assertEqual(view["budget_hours_per_week"], 12, seed)
            self.assertEqual(view["committed_hours_per_week"], h1 + h2,
                             seed)


class ProgressCase(unittest.TestCase):
    def test_accrual_and_single_completion(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            # pph fallback 6: 10 h/wk -> 10*52//6 = 86 pts/yr
            pid = start_project(env, player, catalogue_id="learn_guitar",
                                label="Learning the guitar",
                                required=200, hours_per_week=10)
            run_phase(svc, env)
            entry = ensure(env)["entries"][pid]
            self.assertEqual(entry["progress"], 86, seed)
            self.assertEqual(entry["status"], "active", seed)
            run_phase(svc, env)
            entry = ensure(env)["entries"][pid]
            self.assertEqual(entry["status"], "active", seed)
            run_phase(svc, env)
            entry = ensure(env)["entries"][pid]
            self.assertEqual(entry["status"], "completed", seed)
            self.assertEqual(entry["progress"], entry["required"], seed)
            # completion fires exactly once: a third run changes nothing
            n_journal = len(env["journal"])
            result = run_phase(svc, env)
            self.assertEqual(len(env["journal"]), n_journal, seed)
            self.assertEqual(ensure(env)["entries"][pid]["status"],
                             "completed", seed)
            self.assertEqual(result["money_entries"], [], seed)

    def test_abandon_keeps_progress_and_is_always_legal(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            pid = start_project(env, player, catalogue_id="write_poems",
                                label="Writing poems",
                                required=500, hours_per_week=4)
            run_phase(svc, env)
            progress = ensure(env)["entries"][pid]["progress"]
            abandon_project(env, player, pid)
            entry = ensure(env)["entries"][pid]
            self.assertEqual(entry["status"], "abandoned", seed)
            self.assertEqual(entry["progress"], progress, seed)

    def test_overcommit_costs_health_and_stress(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            start_project(env, player, catalogue_id="a", label="A",
                          required=9000, hours_per_week=40)
            start_project(env, player, catalogue_id="b", label="B",
                          required=9000, hours_per_week=2, tradeoff=True)
            self.assertTrue(ensure(env)["overcommit"]["active"], seed)
            h0, s0 = player.health, player.stress
            run_phase(svc, env)
            self.assertEqual(player.health, h0 - 4, seed)
            self.assertEqual(player.stress, s0 + 6, seed)
            self.assertTrue(any("wearing me down" in e["text"]
                                for e in env["journal"]), seed)


class ConsequenceCase(unittest.TestCase):
    def test_due_fires_exactly_once_across_reload(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            gid = st["game_id"]
            player = env["player"]
            player.money = 5000
            env["balances"][player.person_id] = 5000
            cid = record_consequence(
                env, player, source_key="chain:test:kept",
                due_age_offset=3, effects={"money": -500,
                                           "happiness": -3},
                journal_text="The old letter finally surfaced.")
            env["player"].age = 22  # due at 23
            svc._save(env)
            env = load_env(svc, gid)
            env["player"].age = 23
            env["turn"]["turn_id"] = "t_000002"
            money0 = env["player"].money
            run_phase(svc, env)
            csn = ensure_consequences(env)["entries"][cid]
            self.assertEqual(csn["status"], "applied", seed)
            self.assertEqual(env["player"].money, money0 - 500, seed)
            legs = legs_of(env, "proj:csn:chain:test:kept:23")
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["category"], "other", seed)
            self.assertTrue(any("old letter" in e["text"]
                                for e in env["journal"]), seed)
            # reload + re-run the year: no duplicate reward
            svc._save(env)
            ledger_len = len(env["ledger"])
            env = load_env(svc, gid)
            env["player"].age = 23
            env["turn"]["turn_id"] = "t_000002"
            result = run_phase(svc, env)
            self.assertEqual(result["money_entries"], [], seed)
            self.assertEqual(len(env["ledger"]), ledger_len, seed)
            self.assertEqual(ensure_consequences(env)["entries"][cid]
                             ["status"], "applied", seed)

    def test_expiry_across_generations_never_applies(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            player.money = 5000
            env["balances"][player.person_id] = 5000
            cid = record_consequence(
                env, player, source_key="chain:dead:letter",
                due_age_offset=2, effects={"money": -500},
                journal_text="A debt came back.")
            # the player dies before the due year; the successor's phase
            # must expire it, never apply it
            env["player"].age = 30
            run_phase(svc, env)
            csn = ensure_consequences(env)["entries"][cid]
            self.assertEqual(csn["status"], "expired", seed)
            self.assertEqual(env["player"].money, 5000, seed)
            self.assertEqual(legs_of(env, "proj:csn:chain:dead"), [], seed)

    def test_no_duplicated_rewards_at_the_store(self):
        svc = make_service()
        st, env = setup_env(svc, SEEDS[0])
        player = env["player"]
        cid1 = record_consequence(env, player,
                                  source_key="chain:dup:test",
                                  due_age_offset=4,
                                  effects={"money": 100},
                                  journal_text="Same key, same data.")
        cid2 = record_consequence(env, player,
                                  source_key="chain:dup:test",
                                  due_age_offset=4,
                                  effects={"money": 100},
                                  journal_text="Same key, same data.")
        self.assertEqual(cid1, cid2)  # idempotent replay
        with self.assertRaises(ValueError):
            record_consequence(env, player,
                               source_key="chain:dup:test",
                               due_age_offset=5,
                               effects={"money": 100},
                               journal_text="Different data now.")
        # invalid offsets and effect vocab are typed 400s
        with self.assertRaises(ValueError):
            record_consequence(env, player, source_key="chain:x",
                               due_age_offset=0, effects={"money": 1},
                               journal_text="too soon")
        with self.assertRaises(ValueError):
            record_consequence(env, player, source_key="chain:y",
                               due_age_offset=2,
                               effects={"pet": 1}, journal_text="bad vocab")

    def test_preview_label_and_projection_order(self):
        svc = make_service()
        st, env = setup_env(svc, SEEDS[1])
        player = env["player"]
        record_consequence(env, player, source_key="chain:prev:one",
                           due_age_offset=8, effects={"happiness": -2},
                           journal_text="The promise remembers.",
                           preview_label="A promise I made.")
        p_old = start_project(env, player, catalogue_id="p_old",
                              label="Old project", required=900,
                              hours_per_week=2)
        p_new = start_project(env, player, catalogue_id="p_new",
                              label="New project", required=900,
                              hours_per_week=2)
        p_done = start_project(env, player, catalogue_id="p_done",
                               label="Done project", required=52,
                               hours_per_week=1)
        ensure(env)["entries"][p_old]["started_turn"] = "t_000010"
        ensure(env)["entries"][p_new]["started_turn"] = "t_000020"
        run_phase(svc, env)  # completes p_done (52//6*... >= 52? no)
        ensure(env)["entries"][p_done]["status"] = "completed"
        view = projects_proj.projects_view(env)
        order = [e["project_id"] for e in view["entries"]]
        self.assertEqual(order, [p_old, p_new, p_done], order)
        self.assertTrue(all(isinstance(e["pct"], int)
                            for e in view["entries"]))
        self.assertEqual(view["pending_consequences"][0]["preview_label"],
                         "A promise I made.")
        self.assertEqual(view["pending_consequences"][0]["age_in"], 8)
        self.assertEqual(view["committed_hours_per_week"], 4)  # completed projects do not commit hours
        self.assertEqual(view["budget_hours_per_week"], BUDGET)


    def test_stat_only_consequence_posts_findable_marker_leg(self):
        """D fires_once (seeds 7213/8329): a consequence whose effects
        are stats-only (no money) still fires a FINDABLE ledger row
        under the frozen occurrence key — a $0 marker, so money
        conservation stays exact."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            player.money = 5000
            env["balances"][player.person_id] = 5000
            cid = record_consequence(
                env, player, source_key="chain:statsonly",
                due_age_offset=2, effects={"happiness": 5},
                journal_text="A quiet promise kept.")
            env["player"].age = 22
            env["turn"]["turn_id"] = "t_000002"
            money0 = player.money
            run_phase(svc, env)
            csn = ensure_consequences(env)["entries"][cid]
            self.assertEqual(csn["status"], "applied", seed)
            legs = [r for r in env["ledger"]
                    if "proj:csn:chain:statsonly:22" in r["source_key"]]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], 0, seed)
            self.assertEqual(legs[0]["category"], "other", seed)
            # conservation: the marker moved no cash
            self.assertEqual(player.money, money0, seed)

    def test_overcommit_year_posts_findable_marker_leg(self):
        """D conservation/overcommit: the served overcommitted year
        posts a findable proj:overcommit:{turn} row (a $0 marker — the
        cost is health/stress, money conservation exact)."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup_env(svc, seed)
            player = env["player"]
            start_project(env, player, catalogue_id="a", label="A",
                          required=9000, hours_per_week=40)
            start_project(env, player, catalogue_id="b", label="B",
                          required=9000, hours_per_week=2, tradeoff=True)
            money0 = player.money
            env["turn"]["turn_id"] = "t_000042"
            result = run_phase(svc, env)
            legs = [e for e in result["money_entries"]
                    if e["occurrence_id"] == "proj:overcommit:t_000042"]
            self.assertEqual(len(legs), 1, seed)
            self.assertEqual(legs[0]["amount"], 0, seed)
            self.assertEqual(legs[0]["category"], "other", seed)
            self.assertEqual(player.money, money0, seed)


class MigrationCase(unittest.TestCase):
    def test_old_save_validates_to_empty_envelopes(self):
        svc = make_service()
        st = new_game(svc, SEEDS[2])
        env = load_env(svc, st["game_id"])
        # simulate a pre-M6 save: neither envelope exists
        del env["projects"]
        del env["consequences"]
        svc._save(env)
        env2 = load_env(svc, st["game_id"])
        self.assertEqual(ensure(env2)["entries"], {})
        self.assertEqual(ensure_consequences(env2)["entries"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["projects"]["entries"], [])
        self.assertEqual(state["projects"]["pending_consequences"], [])
        self.assertEqual(state["projects"]["committed_hours_per_week"], 0)
        self.assertFalse(state["projects"]["overcommit"])

    def test_full_year_runs_projects_phase_via_coordinator(self):
        svc = make_service()
        st = new_game(svc, SEEDS[0])
        env = load_env(svc, st["game_id"])
        env["player"].age = 20
        start_project(env, env["player"], catalogue_id="language_french",
                      label="Learning French", required=9000,
                      hours_per_week=4)
        svc._save(env)
        st = svc.command(st["game_id"], st["revision"], "m6-y1",
                         "age_up", {})
        guard = 0
        while st.get("pending_decision") and guard < 25:
            d = st["pending_decision"]
            opt = next(o for o in d["options"] if o.get("enabled", True))
            st = svc.command(st["game_id"], st["revision"],
                             f"m6-d{guard}", "resolve_decision",
                             {"decision_id": d["id"],
                              "option_id": opt["id"]})
            guard += 1
        self.assertIn("projects", st)
        self.assertEqual(len(st["projects"]["entries"]), 1)
        self.assertGreater(st["projects"]["entries"][0]["progress"], 0)

    def test_record_consequence_domain_registered(self):
        from src.menus import rule_actions
        self.assertIn("record_consequence",
                      rule_actions._DOMAIN_EFFECTS)

    def test_phase_order_backlog_slots(self):
        """M5 Amendment 2: m5_events runs directly after finance; the
        M6 pair follows; every C slot delegates once registered."""
        from src.game import coordinator
        from src.menus import rule_actions
        order = coordinator.PHASE_ORDER
        self.assertLess(order.index("debt_service"),
                        order.index("finance"))
        # M10 ruling 8: finance < m10_pl < m5_events
        self.assertEqual(order.index("m10_pl"),
                         order.index("finance") + 1)
        self.assertEqual(order.index("m5_events"),
                         order.index("m10_pl") + 1)
        self.assertEqual(order.index("projects"),
                         order.index("m5_events") + 1)
        self.assertEqual(order.index("m6_outcomes"),
                         order.index("projects") + 1)
        self.assertLess(order.index("m6_outcomes"),
                        order.index("family_events"))
        # C's phase is registered: the coordinator delegator must route
        # to it (not the pass-through noop)
        self.assertIn("m6_outcomes", rule_actions._PHASES)
        self.assertIn("m6_outcomes", coordinator._DEFAULT_IMPLS)


class OutcomeServedCase(unittest.TestCase):
    """Real play: a project completes in the yearly projects phase and
    C's m6_outcomes phase serves its prj_out_* v3 event ONCE (ruling 7,
    env["m6_outcomes_served"]). 3 seeds."""

    def test_outcome_served_through_real_age_up(self):
        from src.game.content import projects as content
        for seed in SEEDS:
            svc = make_service()
            st = new_game(svc, seed, "out")
            gid = st["game_id"]
            env = load_env(svc, gid)
            player = env["player"]
            player.age = 20
            player.grades = None
            cat = content.projects()[0]
            cid = cat["project_id"]
            expected_ref = f"prj_out_{cid}"
            # tiny required so the project completes in its first year
            start_project(env, player, catalogue_id=cid,
                          label=cat["label"], required=8,
                          hours_per_week=cat["hours_options"][-1])
            parent_pid = env["player"].person_id
            svc._save(env)
            # the real year: projects phase completes, m6_outcomes
            # serves the outcome event through the v3 pipeline
            st = svc.command(gid, st["revision"], f"out-y{seed}",
                             "age_up", {})
            guard = 0
            while st.get("pending_decision") and guard < 25:
                pending = st["pending_decision"]
                if pending.get("event_id") == expected_ref:
                    break
                resolved = False
                for opt in [o for o in pending["options"]
                            if o.get("enabled", True)]:
                    try:
                        st = svc.command(
                            gid, st["revision"],
                            f"out-w{seed}-{guard}",
                            "resolve_decision",
                            {"decision_id": pending["id"],
                             "option_id": opt["id"]})
                        resolved = True
                        break
                    except GameError as e:
                        if e.code != "not_allowed":
                            raise
                if not resolved:
                    break
                guard += 1
            pending = st.get("pending_decision")
            self.assertIsNotNone(pending, seed)
            self.assertEqual(pending.get("event_id"), expected_ref,
                             seed)
            # resolve the outcome offer through the real boundary
            opt = next(o for o in pending["options"]
                       if o.get("enabled", True))
            st = svc.command(gid, st["revision"], f"out-r{seed}",
                             "resolve_decision",
                             {"decision_id": pending["id"],
                              "option_id": opt["id"]})
            env = load_env(svc, gid)
            entry = next(e for e in ensure(env)["entries"].values()
                         if e["catalogue_id"] == cid)
            self.assertEqual(entry["status"], "completed", seed)
            self.assertEqual(entry["outcome_ref"], expected_ref, seed)
            served = env.get("m6_outcomes_served") or {}
            if isinstance(served, dict):  # C's per-owner namespacing
                served = served.get(parent_pid, [])
            self.assertEqual(list(served), [expected_ref], seed)
            # served exactly once: drain whatever the rest of the year
            # offers, then a second full year must never re-offer it
            def drain_all(st, tag):
                guard = 0
                while st.get("pending_decision") and guard < 25:
                    d = st["pending_decision"]
                    self.assertNotEqual(d.get("event_id"),
                                        expected_ref, seed)
                    resolved = False
                    for opt in [o for o in d["options"]
                                if o.get("enabled", True)]:
                        try:
                            st = svc.command(
                                gid, st["revision"],
                                f"{tag}-{guard}", "resolve_decision",
                                {"decision_id": d["id"],
                                 "option_id": opt["id"]})
                            resolved = True
                            break
                        except GameError as e:
                            if e.code != "not_allowed":
                                raise
                    if not resolved:
                        break
                    guard += 1
                return st

            st = drain_all(st, f"out-d{seed}")
            st = svc.command(gid, st["revision"], f"out-y2-{seed}",
                             "age_up", {})
            st = drain_all(st, f"out-d2-{seed}")
            env = load_env(svc, gid)
            served = env.get("m6_outcomes_served") or {}
            if isinstance(served, dict):
                served = served.get(parent_pid, [])
            self.assertEqual(list(served), [expected_ref], seed)


if __name__ == "__main__":
    unittest.main()
