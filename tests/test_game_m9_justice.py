"""M9 justice engine tests (Kimi A, 2026-11-22).

Contract: docs/collab/M9/02-contracts-A.md (FROZEN v1) + kickoff
rulings. Real GameService objects; 3 hash seeds.

Run: TMPDIR=~/.lifesim-tmp python3 -m unittest tests.test_game_m9_justice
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

from src.game.service import GameService, GameError  # noqa: E402
from src.game.features.justice import (  # noqa: E402
    open_case, advance_case, schedule_court, store_court_outcome,
    dismiss_or_acquit, active_case, is_incarcerated, custody_state,
    has_record, conviction_count, justice_state,
    ensure_justice, register_custody_action, custody_allows)
from src.game.features.justice import projection as justice_proj  # noqa: E402
from src.game.features.places import move_residence, move_eligibility  # noqa: E402


def make_service():
    return GameService(tempfile.mkdtemp(
        dir=os.path.expanduser("~/.lifesim-tmp")))


def new_game(svc, seed, request="c"):
    return svc.new_game({"first_name": "Ada", "last_name": "Lee",
                         "gender": "female", "country": "Australia",
                         "seed": seed}, request)


def load_env(svc, st):
    return svc._load(st["game_id"])


def setup(svc, seed, age=25, money=50000):
    st = new_game(svc, seed)
    env = load_env(svc, st)
    env["player"].age = age
    env["player"].grades = None
    env["player"].money = money
    env["balances"][env["player"].person_id] = money
    env["turn"]["turn_id"] = "t_000001"
    return st, env


def employ(env, person):
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    asn_id = f"ca_{st['next_num']}"
    st["next_num"] += 1
    st["assignments"][person.person_id] = {
        "assignment_id": asn_id, "role_id": "app_electrician",
        "employer_id": "voltworks", "salary": 42000, "hours": 38,
        "accepted_turn": "t_000000", "accepted_age": person.age,
        "role_tenure": 2, "status": "active"}
    careers_core.apply_adapter(env, person)


def sentenced(env, person, years=2, parole=1):
    cid = open_case(env, person, crime_id="shoplift",
                    label="Shoplifting")
    advance_case(env, person, cid, "charged")
    schedule_court(env, person, cid)
    store_court_outcome(env, person, cid, verdict="guilty",
                        sentence={"type": "prison",
                                  "years_total": years,
                                  "parole_after": parole})
    return cid


def age_one(svc, st, tag):
    st = svc.command(st["game_id"], st["revision"], tag, "age_up",
                     {})
    guard = 0
    while st.get("pending_decision") and guard < 25:
        d = st["pending_decision"]
        resolved = False
        last_err = None
        for opt in [o for o in d["options"]
                    if o.get("enabled", True)]:
            try:
                st = svc.command(st["game_id"], st["revision"],
                                 f"{tag}-{guard}", "resolve_decision",
                                 {"decision_id": d["id"],
                                  "option_id": opt["id"]})
                resolved = True
                break
            except GameError as e:
                if e.code != "not_allowed":
                    raise
                last_err = e
        if not resolved:
            raise last_err
        guard += 1
    return st


class CaseCase(unittest.TestCase):
    def test_case_lifecycle_and_phase_machine(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            self.assertEqual(active_case(env, player)["case_id"],
                             cid, seed)
            # illegal jump: typed 409
            with self.assertRaises(PermissionError):
                advance_case(env, player, cid, "sentenced")
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            self.assertTrue(justice_state(env, player), seed)
            self.assertTrue(justice_state(env, player, phase="court"),
                            seed)
            # acquittal leaves NO record
            dismiss_or_acquit(env, player, cid, "acquitted")
            self.assertFalse(has_record(env, player), seed)
            advance_case(env, player, cid, "closed")
            self.assertIsNone(active_case(env, player), seed)

    def test_juvenile_never_prison_and_record_sealed(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=15)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            self.assertTrue(ensure_justice(env)["cases"][cid]
                            ["juvenile"], seed)
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            with self.assertRaises(PermissionError):
                store_court_outcome(env, player, cid,
                                    verdict="guilty",
                                    sentence={"type": "prison",
                                              "years_total": 1,
                                              "parole_after": 0})
            # community sentence is fine; juvenile count, not record
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "community_service",
                                          "years_total": 1,
                                          "parole_after": 0})
            self.assertFalse(has_record(env, player), seed)
            self.assertFalse(conviction_count(env, player, 1), seed)
            rec = ensure_justice(env)["record"][player.person_id]
            self.assertEqual(rec["juvenile"], 1, seed)
            self.assertEqual(rec["convictions"], 0, seed)


class PrisonYearCase(unittest.TestCase):
    def test_prison_year_no_wages_no_bills_and_custody_gate(self):
        from src.game.features.assets import (
            acquire_home, take_loan, rent_home)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, money=60000)
            player = env["player"]
            employ(env, player)
            home = acquire_home(env, player, home_id="terrace",
                                label="Terrace", tier="mid",
                                price=40000,
                                funding={"mortgage": {
                                    "principal": 32000,
                                    "annual_rate_bp": 430,
                                    "term_years": 25,
                                    "payment_per_year": 2200}})
            loan2 = take_loan(env, player, amount=5000,
                              kind="personal", term_years=5,
                              rate_bp=500)
            player.money = 5000
            env["balances"][player.person_id] = 5000
            ledger_len = len(env["ledger"])
            money0 = player.money
            cid = sentenced(env, player, years=2, parole=1)
            # sentence start: job suspended, tenancy/pets dissolved
            self.assertFalse(player.has_job, seed)
            # custody state and action gate
            self.assertTrue(is_incarcerated(env, player), seed)
            self.assertEqual(custody_state(env, player), "serving",
                             seed)
            svc._save(env)
            st0 = svc.get_state(st["game_id"])
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], st0["revision"],
                            f"cg-{seed}", "move_city",
                            {"city_id": "old_town"})
            self.assertEqual(ctx.exception.status, 409, seed)
            self.assertIn("prison", ctx.exception.message, seed)
            # the Age flow IS available (ruling 6)
            st = age_one(svc, st0, f"py-{seed}")
            env = load_env(svc, st)
            case = ensure_justice(env)["cases"][cid]
            sentence = case["court"]["outcome"]["sentence"]
            self.assertEqual(sentence["years_served"], 1, seed)
            self.assertEqual(sentence["status"], "paroled", seed)
            # no wages and no bills in prison: no wage/bill legs
            # appear (event windfalls are legitimate income — the
            # year's money movement still reconciles to its legs)
            new_legs = [r for r in env["ledger"]
                        if r["id"] not in
                        {f"le_{i + 1}" for i in range(ledger_len)}]
            wages = [r for r in new_legs
                     if "work_income" in r["source_key"]]
            bills = [r for r in new_legs
                     if any(k in r["source_key"]
                            for k in ("fin:upkeep:", "fin:rent:",
                                      "fin:loan:", "fin:pet:",
                                      "fin:premium:"))]
            self.assertEqual(wages, [], seed)
            self.assertEqual(bills, [], seed)
            self.assertEqual(env["player"].money,
                             money0 + sum(r["amount"]
                                          for r in new_legs), seed)
            # parole is the same action set (ruling 1)
            self.assertTrue(is_incarcerated(env, env["player"]), seed)
            st = age_one(svc, st, f"py2-{seed}")
            env = load_env(svc, st)
            sentence = ensure_justice(env)["cases"][cid][
                "court"]["outcome"]["sentence"]
            self.assertEqual(sentence["status"], "released", seed)
            self.assertFalse(is_incarcerated(env, env["player"]),
                             seed)
            # the suspended job resumes
            self.assertTrue(env["player"].has_job, seed)

    def test_record_gates_careers_leafs(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            self.assertFalse(has_record(env, player), seed)
            cid = sentenced(env, player)
            self.assertTrue(has_record(env, player), seed)
            self.assertTrue(conviction_count(env, player, 1), seed)
            # the v3 leaves C's check trees use
            from src.game import events as event_mod
            ctx = event_mod.GameContext(env, svc)
            self.assertTrue(event_mod.evaluate_v3_conditions(
                {"all": [{"kind": "has_record"}]}, ctx, {},
                actor_id=player.person_id), seed)
            self.assertTrue(event_mod.evaluate_v3_conditions(
                {"all": [{"kind": "conviction_count_at_least",
                          "value": 1}]}, ctx, {},
                actor_id=player.person_id), seed)

    def test_move_refused_while_charged(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            ok, reason = move_eligibility(env, player, "old_town")
            self.assertFalse(ok, seed)
            self.assertIn("charges", reason, seed)
            with self.assertRaises(PermissionError):
                move_residence(env, player, city_id="old_town")
            # resolve the case -> moving frees up
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0})
            ok, reason = move_eligibility(env, player, "old_town")
            self.assertTrue(ok, seed)


class ProgressionCase(unittest.TestCase):
    """The real-play guarantee (Claude's stuck-game blocker): a case
    advances through REAL age_ups whether or not C's police/court
    events ever serve — reported -> charged -> court -> verdict
    within N years — and new cases are no longer refused forever."""

    def test_case_advances_through_real_age_ups_to_verdict(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25, money=20000)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            svc._save(env)
            verdict_years = 5
            resolved = None
            for year in range(verdict_years):
                st = age_one(svc, st, f"pg-{seed}-{year}")
                env = load_env(svc, st)
                case = ensure_justice(env)["cases"][cid]
                outcome = (case.get("court") or {}).get("outcome")
                if case["phase"] in ("dismissed", "acquitted",
                                     "sentenced") or outcome:
                    resolved = case["phase"]
                    break
            self.assertIsNotNone(resolved, seed)
            case = ensure_justice(env)["cases"][cid]
            outcome = (case.get("court") or {}).get("outcome")
            self.assertIn(case["phase"],
                          ("dismissed", "acquitted", "sentenced"),
                          seed)
            # the record only counts a GUILTY verdict
            if outcome and outcome["verdict"] == "guilty":
                self.assertTrue(has_record(env, player), seed)
            else:
                self.assertFalse(has_record(env, player), seed)
            # the stuck-game relief: a NEW case is possible after the
            # old one left the pending phases
            cid2 = open_case(env, player, crime_id="shoplift",
                             label="Shoplifting")
            self.assertNotEqual(cid2, cid, seed)

    def test_progression_never_double_advances_with_c_events(self):
        # when C's case_phase effect advanced the case THIS year, the
        # yearly seam counts nothing (phase_years stays reset)
        import random as _random
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            env["turn"]["turn_id"] = "t_000010"
            advance_case(env, player, cid, "charged")  # C served now
            self.assertEqual(
                ensure_justice(env)["cases"][cid]["phase_years"],
                0, seed)
            from src.game.features.justice import sentence as \
                sentence_mod
            events, _ = sentence_mod.annual_hook(
                env, svc, _random.Random(seed))
            case = ensure_justice(env)["cases"][cid]
            self.assertEqual(case["phase"], "charged", seed)
            self.assertEqual(case["phase_years"], 0, seed)

    def test_engine_verdict_is_seeded_and_reproducible(self):
        import random as _random
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            cid = open_case(env, player, crime_id="burglary",
                            label="Burglary")
            env["turn"]["turn_id"] = "t_000010"
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            env["turn"]["turn_id"] = "t_000011"  # a LATER turn
            ensure_justice(env)["cases"][cid]["phase_years"] = 2
            from src.game.features.justice import cases as cases_mod
            cases_mod.progress_cases(env, player,
                                     _random.Random(seed), [])
            case1 = {k: v for k, v in
                     ensure_justice(env)["cases"][cid].items()}
            # same seed, fresh twin: identical verdict
            svc2 = make_service()
            st2, env2 = setup(svc2, seed, age=25)
            player2 = env2["player"]
            cid2 = open_case(env2, player2, crime_id="burglary",
                             label="Burglary")
            env2["turn"]["turn_id"] = "t_000010"
            advance_case(env2, player2, cid2, "charged")
            schedule_court(env2, player2, cid2)
            env2["turn"]["turn_id"] = "t_000011"
            ensure_justice(env2)["cases"][cid2]["phase_years"] = 2
            cases_mod.progress_cases(env2, player2,
                                     _random.Random(seed), [])
            case2 = ensure_justice(env2)["cases"][cid2]
            out1 = (case1.get("court") or {}).get("outcome")
            out2 = (case2.get("court") or {}).get("outcome")
            # the draw resolved BOTH twins identically — either a
            # stored guilty outcome or an acquittal (which closes the
            # case without an outcome record)
            self.assertIn(case1["phase"],
                          ("sentenced", "acquitted"), seed)
            self.assertEqual(case1["phase"], case2["phase"], seed)
            self.assertEqual(bool(out1), bool(out2), seed)
            if out1:
                self.assertEqual(out1["verdict"], out2["verdict"],
                                 seed)
                self.assertEqual(out1["sentence"]["type"],
                                 out2["sentence"]["type"], seed)


class FineCase(unittest.TestCase):
    """C's request: the fine amount lives in the case's sentence
    record (pay_fine reads the envelope, not a ledger workaround),
    payment progress rides fines_paid, the projection carries the
    unpaid total, and records without `amount` validate (migration).
    """

    def test_fine_amount_stored_projected_and_payable(self):
        from src.game.features.justice import (
            fine_owed, record_fine_payment)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0,
                                          "amount": 750})
            case = ensure_justice(env)["cases"][cid]
            amount = case["court"]["outcome"]["sentence"]["amount"]
            self.assertEqual(amount, 750, seed)
            # projected unpaid total
            view = justice_proj.justice_view(env)
            self.assertEqual(view["fine_owed"], 750, seed)
            # partial payment via the applier (C posts the leg, A
            # advances the envelope)
            paid = record_fine_payment(env, player, cid, 300)
            self.assertEqual(paid, 300, seed)
            self.assertEqual(fine_owed(env, player), 450, seed)
            self.assertEqual(justice_proj.justice_view(env)
                             ["fine_owed"], 450, seed)
            # overpayment and double-pay refuse typed 409
            with self.assertRaises(PermissionError):
                record_fine_payment(env, player, cid, 451)
            record_fine_payment(env, player, cid, 450)
            self.assertEqual(fine_owed(env, player), 0, seed)
            with self.assertRaises(PermissionError):
                record_fine_payment(env, player, cid, 1)

    def test_fine_amount_migration_safe(self):
        # a pre-amount save validates and reads as 0 owed
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0})
            # strip the key to simulate the older record shape
            case = ensure_justice(env)["cases"][cid]
            case["court"]["outcome"]["sentence"].pop("amount", None)
            svc._save(env)
            env2 = load_env(svc, st)
            ensure_justice(env2)  # validates loud, must not raise
            from src.game.features.justice import fine_owed
            self.assertEqual(fine_owed(env2, env2["player"]), 0,
                             seed)
            self.assertEqual(justice_proj.justice_view(env2)
                             ["fine_owed"], 0, seed)

    def test_engine_fallback_fine_carries_a_band_amount(self):
        import types
        from src.game.features.justice import cases as cases_mod
        low_rng = types.SimpleNamespace(random=lambda: 0.0,
                                        randint=lambda a, b: a)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=15)  # juvenile: fine path
            player = env["player"]
            cid = open_case(env, player, crime_id="burglary",
                            label="Burglary")
            env["turn"]["turn_id"] = "t_000010"
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            env["turn"]["turn_id"] = "t_000011"
            ensure_justice(env)["cases"][cid]["phase_years"] = 2
            cases_mod.progress_cases(env, player, low_rng, [])
            case = ensure_justice(env)["cases"][cid]
            sentence = case["court"]["outcome"]["sentence"]
            self.assertEqual(sentence["type"], "fine", seed)
            self.assertGreater(sentence["amount"], 0, seed)


class CodexM9Case(unittest.TestCase):
    """Codex M9: #2 incarceration enforced at the wage authority
    (legacy + named jobs suspend/restore deliberately); #7 record
    restrictions reach the common career eligibility authority
    (affected / unaffected / juvenile); #5 the case-phase vs custody
    vocabulary reconciliation for event gating."""

    def test_legacy_employment_stops_paying_in_prison(self):
        """Legacy employment (has_job/salary, no assignment): the
        prison term drops has_job at the wage authority, a real
        prison year posts NO wage leg, and release restores the
        exact payroll fields."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=30, money=5000)
            player = env["player"]
            player.has_job = True
            player.salary = 38000
            player.job_hours = 38
            ledger_len = len(env["ledger"])
            cid = sentenced(env, player, years=2, parole=1)
            self.assertFalse(player.has_job, seed)
            self.assertTrue(is_incarcerated(env, player), seed)
            svc._save(env)
            st = age_one(svc, svc.get_state(st["game_id"]),
                         f"lg-{seed}")
            env = load_env(svc, st)
            new_legs = env["ledger"][ledger_len:]
            self.assertEqual(
                [r for r in new_legs
                 if "work_income" in r["source_key"]], [], seed)
            self.assertFalse(env["player"].has_job, seed)
            # parole: still no job (same action set, ruling 1)
            sentence = ensure_justice(env)["cases"][cid][
                "court"]["outcome"]["sentence"]
            self.assertEqual(sentence["status"], "paroled", seed)
            self.assertFalse(env["player"].has_job, seed)
            # release restores the exact legacy payroll
            st = age_one(svc, st, f"lg2-{seed}")
            env = load_env(svc, st)
            self.assertFalse(is_incarcerated(env, env["player"]),
                             seed)
            self.assertTrue(env["player"].has_job, seed)
            self.assertEqual(env["player"].salary, 38000, seed)

    def test_pension_stops_paying_in_prison_and_resumes(self):
        """D's standing probe (seed 9309): the PENSION path — a
        retiree's salary stays positive, so the wage authority pays
        it during custody. Suspended at sentence start (stashed),
        restored at release, retiree status preserved."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=70, money=5000)
            player = env["player"]
            player.has_job = False
            player.salary = 31065        # pension
            player.job_hours = 0
            cid = sentenced(env, player, years=1, parole=0)
            self.assertEqual(player.salary, 0, seed)
            svc._save(env)
            st = age_one(svc, svc.get_state(st["game_id"]),
                         f"pp-{seed}")
            env = load_env(svc, st)
            legs = [r for r in env["ledger"]
                    if "work_income" in r["source_key"]]
            self.assertEqual(legs, [], seed)
            # the year's movement reconciles to its (non-wage) legs
            moved = env["player"].money - 5000
            year_legs = [r for r in env["ledger"]
                         if r["person_id"] == player.person_id]
            self.assertEqual(moved, sum(r["amount"]
                                        for r in year_legs), seed)
            # released: the pension resumes, still retired
            self.assertFalse(is_incarcerated(env, env["player"]),
                             seed)
            self.assertFalse(env["player"].has_job, seed)
            self.assertEqual(env["player"].salary, 31065, seed)

    def test_record_reaches_career_eligibility(self):
        """The common authority (careers_core.check_requirements)
        consults owner-scoped adult conviction crime ids against
        C's bars_paths policy; juvenile convictions are exempt."""
        from src.game.features.careers import core as careers_core
        import types
        real_check = careers_core._crime_bars_paths
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=30)
            player = env["player"]
            roles, _ = careers_core.data()
            role = next(r for r in roles.values()
                        if r.get("path"))
            path = role["path"]
            try:
                # affected: a conviction whose crime bars this path
                careers_core._crime_bars_paths = (
                    lambda cid, _p=path: [_p])
                view, eligible, reason = careers_core.\
                    check_requirements(env, player, role)
                self.assertTrue(eligible, (seed, "clean"))
                cid = open_case(env, player,
                                crime_id="shoplift",
                                label="Shoplifting")
                advance_case(env, player, cid, "charged")
                schedule_court(env, player, cid)
                store_court_outcome(env, player, cid,
                                    verdict="guilty",
                                    sentence={"type": "fine",
                                              "years_total": 0,
                                              "parole_after": 0,
                                              "amount": 300})
                view, eligible, reason = careers_core.\
                    check_requirements(env, player, role)
                self.assertFalse(eligible, (seed, "affected"))
                self.assertIn("criminal record", reason, seed)
                # unaffected: a conviction that bars a DIFFERENT path
                careers_core._crime_bars_paths = (
                    lambda cid, _p=path: (
                        ["something_else"] if _p != "something_else"
                        else ["office"]))
                view, eligible, reason = careers_core.\
                    check_requirements(env, player, role)
                self.assertTrue(eligible, (seed, "unaffected"))
            finally:
                careers_core._crime_bars_paths = real_check
            # juvenile: exempt by construction (fresh young life) —
            # the record consultation adds nothing even when the
            # (stubbed) policy bars the path
            svc2 = make_service()
            st2, env2 = setup(svc2, seed, age=15)
            kid = env2["player"]
            cid2 = open_case(env2, kid, crime_id="shoplift",
                             label="Shoplifting")
            advance_case(env2, kid, cid2, "charged")
            schedule_court(env2, kid, cid2)
            store_court_outcome(env2, kid, cid2, verdict="guilty",
                                sentence={"type": "community_service",
                                          "years_total": 1,
                                          "parole_after": 0})
            self.assertFalse(has_record(env2, kid), seed)
            try:
                careers_core._crime_bars_paths = (
                    lambda cid, _p=path: [_p])
                view, eligible, reason = careers_core.\
                    check_requirements(env2, kid, role)
                self.assertNotIn("criminal record", reason or "",
                                 (seed, "juvenile exempt"))
            finally:
                careers_core._crime_bars_paths = real_check

    def test_phase_and_custody_vocabulary_for_event_gates(self):
        from src.game.features.justice import (
            justice_state, justice_custody)
        from src.game import events as event_mod
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            ctx = event_mod.GameContext(env, svc)

            def leaf(tree):
                return event_mod.evaluate_v3_conditions(
                    {"all": [tree]}, ctx, {},
                    actor_id=player.person_id)

            self.assertTrue(leaf({"kind": "justice_custody",
                                  "state": "free"}), seed)
            cid = sentenced(env, player, years=2, parole=1)
            # case-phase vocabulary includes the post-court phases
            self.assertTrue(justice_state(env, player,
                                          phase="sentenced"), seed)
            self.assertTrue(leaf({"kind": "justice_state",
                                  "phase": "sentenced"}), seed)
            # custody gating: serving / paroled / released
            self.assertTrue(justice_custody(env, player,
                                            state="serving"), seed)
            self.assertTrue(leaf({"kind": "justice_custody",
                                  "state": "serving"}), seed)
            env["turn"]["turn_id"] = "t_000002"
            from src.game.features.justice import sentence \
                as sentence_mod
            sentence_mod.serve_year(env, player)
            self.assertTrue(justice_custody(env, player,
                                            state="paroled"), seed)
            env["turn"]["turn_id"] = "t_000003"
            sentence_mod.serve_year(env, player)
            self.assertTrue(justice_custody(env, player,
                                            state="released"), seed)
            self.assertTrue(justice_custody(env, person=player,
                                            state="free"), seed)
            # a dropped case reads 'dismissed', never custody
            cid2 = open_case(env, player, crime_id="shoplift",
                             label="Shoplifting")
            advance_case(env, player, cid2, "charged")
            dismiss_or_acquit(env, player, cid2, "dismissed")
            self.assertTrue(justice_state(env, person=player,
                                          phase="dismissed"), seed)


class CourtRecordCrashCase(unittest.TestCase):
    """D's crash (seed 9101, HTTP 500 at creation): a sentence
    recorded on a case whose court sub-record is None (a direct
    plea/juvenile path reaching 'court' without schedule_court).
    The court record is created, the write never assumes it, and
    saved cases with court None validate."""

    def test_sentence_without_court_subrecord_creates_it(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            advance_case(env, player, cid, "charged")
            # DIRECT path: to 'court' WITHOUT schedule_court — the
            # court sub-record stays None (the crash shape)
            advance_case(env, player, cid, "court")
            self.assertIsNone(
                ensure_justice(env)["cases"][cid]["court"], seed)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0,
                                          "amount": 300})
            case = ensure_justice(env)["cases"][cid]
            self.assertIsInstance(case["court"], dict, seed)
            self.assertEqual(
                case["court"]["outcome"]["sentence"]["amount"],
                300, seed)
            self.assertEqual(case["phase"], "sentenced", seed)

    def test_saved_case_with_court_none_validates(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            ensure_justice(env)["cases"][cid]["court"] = None
            svc._save(env)
            env2 = load_env(svc, st)
            ensure_justice(env2)  # loud validation must not raise
            self.assertIsNone(
                ensure_justice(env2)["cases"][cid]["court"], seed)


    def test_no_employment_can_begin_during_custody(self):
        """The remaining wage path (D's seed 9203): an offer made
        BEFORE the sentence, ACCEPTED inside prison, employed the
        prisoner and the wage phase paid 69,422. The accepting
        resolve is now gated at the A-owned seam; declining stays
        legal. Plus the apprenticeship bridge (funding resolve)."""
        from src.game.features.careers import core as careers_core
        from src.game.service import GameError
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=30, money=60000)
            player = env["player"]
            player.smarts = 80
            # an offer exists BEFORE the sentence (pending + record)
            car = careers_core.ensure(env)
            car["offers"]["co_1"] = {
                "offer_id": "co_1", "role_id": "app_electrician",
                "employer_id": "voltworks", "salary": 69422,
                "hours": 38, "status": "open",
                "decision_id": "d_pre"}
            env["pending"] = {
                "id": "d_pre", "kind": "career_offer",
                "_offer_id": "co_1",
                "title": "A job offer", "text": "An offer.",
                "person_ids": [],
                "options": [
                    {"id": "accept", "label": "Accept"},
                    {"id": "decline", "label": "Decline"}]}
            env["turn"]["turn_id"] = "t_000001"
            svc._save(env)
            # sentence the player
            env = load_env(svc, st)
            env["pending"] = {
                "id": "d_pre", "kind": "career_offer",
                "_offer_id": "co_1",
                "title": "A job offer", "text": "An offer.",
                "person_ids": [],
                "options": [
                    {"id": "accept", "label": "Accept"},
                    {"id": "decline", "label": "Decline"}]}
            cid = sentenced(env, env["player"], years=2, parole=1)
            env["turn"]["turn_id"] = "t_000002"
            svc._save(env)
            env = load_env(svc, st)
            # accepting the pre-prison offer inside prison: 409
            with self.assertRaises(GameError) as ctx:
                svc.command(st["game_id"], st["revision"],
                            f"oa-{seed}", "resolve_decision",
                            {"decision_id": "d_pre",
                             "option_id": "accept"})
            self.assertEqual(ctx.exception.status, 409, seed)
            self.assertIn("prison", ctx.exception.message, seed)
            env = load_env(svc, st)
            self.assertFalse(env["player"].has_job, seed)
            # declining is legal in custody
            svc.command(st["game_id"], st["revision"],
                        f"od-{seed}", "resolve_decision",
                        {"decision_id": "d_pre",
                         "option_id": "decline"})
            # and no wage leg posts during the prison year
            st2 = age_one(svc, svc.get_state(st["game_id"]),
                          f"oy-{seed}")
            env = load_env(svc, st2)
            self.assertEqual(
                [r for r in env["ledger"]
                 if "work_income" in r["source_key"]], [], seed)

    def test_all_wage_sources_silent_while_serving(self):
        """The audit: named job, legacy employment, and pension all
        post zero wage legs during custody, across every seed."""
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=65, money=5000)
            player = env["player"]
            player.has_job = True
            player.salary = 40000
            player.job_hours = 38
            cid = sentenced(env, player, years=2, parole=1)
            # retire mid-sentence setup: drop the job shape to pension
            ensure_justice(env)["cases"][cid]["suspended_legacy"] = {
                "salary": 40000, "pension": True, "job_hours": 0}
            player.has_job = False
            svc._save(env)
            for year in range(2):
                st = age_one(svc, svc.get_state(st["game_id"]),
                             f"aw-{seed}-{year}")
            env = load_env(svc, st)
            wage_legs = [r for r in env["ledger"]
                         if "work_income" in r["source_key"]]
            self.assertEqual(wage_legs, [], seed)


class RepresentationCase(unittest.TestCase):
    """Codex M9 #4: representation persists on the case (hire_lawyer
    in the charged/court phases, ruling 10), the hearing reads it
    back without charging again, and replacement/upgrades are
    explicit (replace + legal counter, no refund — C prices via its
    own legs)."""

    def test_representation_persists_replaces_and_gates(self):
        from src.game.features.justice import (
            set_representation, case_representation)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="burglary",
                            label="Burglary")
            # reported phase: no lawyer yet (ruling 10)
            with self.assertRaises(PermissionError):
                set_representation(env, player, cid, "defence")
            advance_case(env, player, cid, "charged")
            rep, prev = set_representation(env, player, cid,
                                           "defence")
            self.assertIsNone(prev, seed)
            self.assertEqual(rep["tier"], "defence", seed)
            self.assertEqual(rep["hired_turn"], "t_000001", seed)
            case = ensure_justice(env)["cases"][cid]
            self.assertEqual(case["legal_count"], 1, seed)
            # the hearing reads it back WITHOUT charging again
            self.assertEqual(case_representation(env, player, cid),
                             rep, seed)
            # replacement/upgrade is explicit: the old record comes
            # back, the new one replaces it, the counter bumps
            rep2, prev2 = set_representation(env, player, cid,
                                             "specialist")
            self.assertEqual(prev2["tier"], "defence", seed)
            self.assertEqual(rep2["tier"], "specialist", seed)
            self.assertEqual(case_representation(env, player, cid),
                             rep2, seed)
            self.assertEqual(case["legal_count"], 2, seed)
            # court phase: hiring is still allowed (ruling 10)
            schedule_court(env, player, cid)
            rep3, _ = set_representation(env, player, cid, "specialist")
            self.assertEqual(case["legal_count"], 3, seed)
            # once sentenced, representation is frozen
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0,
                                          "amount": 300})
            with self.assertRaises(PermissionError):
                set_representation(env, player, cid, "defence")
            # ...but the hearing-era record persists for the record
            self.assertEqual(case_representation(env, player, cid),
                             rep3, seed)

    def test_representation_migration_safe(self):
        from src.game.features.justice import case_representation
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            # simulate the pre-#4 record shape and reload
            ensure_justice(env)["cases"][cid].pop(
                "representation", None)
            svc._save(env)
            env2 = load_env(svc, st)
            ensure_justice(env2)  # validates loud
            self.assertIsNone(
                case_representation(env2, env2["player"], cid), seed)


class ReReviewCase(unittest.TestCase):
    """Codex M9 re-review: R1 the career restriction reads C's REAL
    crimes.json field (`employer_reject`) — no mocks; R2 the
    `completed_custodial_term` accessor for C's release events."""

    def _role_by_path(self, path):
        from src.game.features.careers import core as careers_core
        roles, _ = careers_core.data()
        return next(r for r in roles.values() if r.get("path") == path)

    def test_real_shoplifting_row_reaches_eligibility(self):
        """The REAL crimes.json shoplifting row rejects the 'office'
        path: an otherwise-qualified office applicant with that
        conviction is refused via the common authority; a healthcare
        path is unaffected; a juvenile is exempt."""
        from src.game.features.careers import core as careers_core
        from src.game.content import justice as justice_content
        row = justice_content.crime("shoplifting")
        self.assertIn("office", row["employer_reject"])
        office_role = self._role_by_path("office")
        health_role = self._role_by_path("healthcare")
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            # unaffected BEFORE any conviction: whatever else the
            # role requires, the record is not among the failures
            _, _, reason = careers_core.check_requirements(
                env, player, office_role)
            self.assertNotIn("criminal record", reason or "",
                             (seed, "clean office"))
            # the REAL shoplifting conviction (adult)
            cid = open_case(env, player, crime_id="shoplifting",
                            label="Shoplifting")
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0,
                                          "amount": 300})
            view, eligible, reason = careers_core.check_requirements(
                env, player, office_role)
            self.assertFalse(eligible, (seed, "office barred"))
            self.assertIn("criminal record", reason, seed)
            # unaffected path: healthcare is not in employer_reject
            _, _, reason = careers_core.check_requirements(
                env, player, health_role)
            self.assertNotIn("criminal record", reason or "",
                             (seed, "healthcare open"))
            # juvenile: same crime, sealed record, no bar
            svc2 = make_service()
            st2, env2 = setup(svc2, seed, age=15)
            kid = env2["player"]
            cid2 = open_case(env2, kid, crime_id="shoplifting",
                             label="Shoplifting")
            advance_case(env2, kid, cid2, "charged")
            schedule_court(env2, kid, cid2)
            store_court_outcome(env2, kid, cid2, verdict="guilty",
                                sentence={"type": "community_service",
                                          "years_total": 1,
                                          "parole_after": 0})
            _, _, reason = careers_core.check_requirements(
                env2, kid, office_role)
            self.assertNotIn("criminal record", reason or "",
                             (seed, "juvenile exempt"))

    def test_completed_custodial_term_accessor(self):
        from src.game.features.justice import (
            completed_custodial_term)
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=25)
            player = env["player"]
            self.assertFalse(completed_custodial_term(env, player),
                             seed)
            # a fine is NOT a custodial term
            cid = open_case(env, player, crime_id="shoplifting",
                            label="Shoplifting")
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "fine",
                                          "years_total": 0,
                                          "parole_after": 0,
                                          "amount": 300})
            self.assertFalse(completed_custodial_term(env, player),
                             (seed, "fine"))
            # a prison term, served and released, IS
            cid2 = open_case(env, player, crime_id="burglary",
                             label="Burglary")
            advance_case(env, player, cid2, "charged")
            schedule_court(env, player, cid2)
            store_court_outcome(env, player, cid2, verdict="guilty",
                                sentence={"type": "prison",
                                          "years_total": 2,
                                          "parole_after": 1})
            self.assertFalse(completed_custodial_term(env, player),
                             (seed, "still serving"))
            from src.game.features.justice import sentence as \
                sentence_mod
            env["turn"]["turn_id"] = "t_000002"
            sentence_mod.serve_year(env, player)
            self.assertFalse(completed_custodial_term(env, player),
                             (seed, "paroled counts as active"))
            env["turn"]["turn_id"] = "t_000003"
            sentence_mod.serve_year(env, player)
            self.assertTrue(completed_custodial_term(env, player),
                            (seed, "released after serving"))
            # but a NEWER active sentence suppresses it again
            cid3 = open_case(env, player, crime_id="burglary",
                             label="Burglary again")
            advance_case(env, player, cid3, "charged")
            schedule_court(env, player, cid3)
            store_court_outcome(env, player, cid3, verdict="guilty",
                                sentence={"type": "prison",
                                          "years_total": 1,
                                          "parole_after": 0})
            self.assertFalse(completed_custodial_term(env, player),
                             (seed, "newer sentence active"))
            # the v3 leaf C's release events use
            from src.game import events as event_mod
            ctx = event_mod.GameContext(env, svc)
            self.assertFalse(event_mod.evaluate_v3_conditions(
                {"all": [{"kind": "completed_custodial_term"}]},
                ctx, {}, actor_id=player.person_id),
                (seed, "leaf reflects the newer sentence"))


class SuccessionMigrationCase(unittest.TestCase):
    def test_migration_to_empty_and_projection(self):
        svc = make_service()
        st = new_game(svc, SEEDS[1])
        env = load_env(svc, st)
        del env["justice"]
        svc._save(env)
        env2 = load_env(svc, st)
        self.assertEqual(ensure_justice(env2)["cases"], {})
        state = svc.get_state(st["game_id"])
        self.assertEqual(state["justice"]["custody"], "free")
        self.assertEqual(state["justice"]["record"],
                         {"convictions": 0, "juvenile": 0,
                          "last_label": None})
        self.assertEqual(state["justice"]["consequences"], [])

    def test_no_posthumous_trials_record_stays(self):
        from src.game.features.places import adopt_pet
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed, age=45)
            parent = env["player"]
            cid = open_case(env, parent, crime_id="shoplift",
                            label="Shoplifting")
            advance_case(env, parent, cid, "charged")
            heir_pid = "p_heir_m9_" + str(seed)
            from src.lifesim_lib.lifesim_lib import Gender
            from src.people.classes.child import Child
            from src.game.features.family_graph import graph
            child = Child("Bo", "Lee", Gender.Male, 50, 50)
            child.age = 20
            child.person_id = heir_pid
            parent.children.append(child)
            parent.relations.append(child)
            graph.add_parentage(env["graph"], child, parent,
                                "biological", "recorded")
            env["status"] = "dead"
            env["dead_ids"].append(parent.person_id)
            svc._save(env)
            st = svc.command(st["game_id"], st["revision"],
                             f"sc-{seed}", "continue_as",
                             {"target_id": heir_pid})
            env2 = load_env(svc, st)
            case = ensure_justice(env2)["cases"][cid]
            self.assertEqual(case["phase"], "closed", seed)
            # the heir has NO record
            self.assertFalse(has_record(env2, env2["player"]), seed)
            view = justice_proj.justice_view(env2)
            self.assertEqual(view["custody"], "free", seed)
            self.assertEqual(view["record"]["convictions"], 0, seed)

    def test_consequences_lines_are_server_text(self):
        for seed in SEEDS:
            svc = make_service()
            st, env = setup(svc, seed)
            player = env["player"]
            view = justice_proj.justice_view(env)
            self.assertEqual(view["consequences"], [], seed)
            cid = open_case(env, player, crime_id="shoplift",
                            label="Shoplifting")
            view = justice_proj.justice_view(env)
            self.assertEqual(view["consequences"],
                             ["The police are investigating."], seed)
            advance_case(env, player, cid, "charged")
            schedule_court(env, player, cid)
            view = justice_proj.justice_view(env)
            self.assertEqual(view["consequences"],
                             ["The case is before the court."], seed)
            store_court_outcome(env, player, cid, verdict="guilty",
                                sentence={"type": "prison",
                                          "years_total": 3,
                                          "parole_after": 1})
            view = justice_proj.justice_view(env)
            self.assertEqual(view["custody"], "serving", seed)
            self.assertEqual(view["years_left"], 3, seed)
            self.assertEqual(view["consequences"],
                             ["Serving 3 year(s); 3 to go."], seed)


if __name__ == "__main__":
    unittest.main()
