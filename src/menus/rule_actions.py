"""Headless gameplay rules extracted from the legacy terminal menus.

M2 rule boundary: Kimi C implements, Kimi A (src/game) consumes; A owns the
phase map and the ledger entry schema (docs/collab/M2/), this module conforms
to them. No terminal I/O: no print, input, yes_no, display_event or
clear_screen. Terminal menus stay as presentation wrappers.

`context` is duck-typed: a Player or any object with a `.player` attribute.
Functions never import src.game (no cycles) and never save.

RuleResult is a plain dict:
    {"events": [{"kind", "text", "person_ids", "changes"}],
     "money_entries": [{phase, occurrence_id, leg, account_owner_id,
                        category, amount, description}],
     "pending_decision": None | {...},
     "continuation": None | {"phase_id": str, "item_cursor": int},
     "finished_turn": bool}

Money: rule functions NEVER mutate money; every cash movement is a ledger
entry request in A's schema and A's finance.Ledger posts it once.

Identity: events/postings use the canonical `person.person_id` (A's
authority), never save-slot `ID` and never fabricated test IDs.

Randomness: all draws go through the passed `rng` (random.Random-shaped),
which A's per-game adapter locks and persists. Choice outcomes (job
interview, university acceptance/funding, retirement) are sampled when the
offer is created and stored in the pending decision's private "sampled"
block; resolve_choice applies only stored data and never rolls.
"""

import inspect
import math

from src.lifesim_lib.lifesim_lib import Gender, calculate_tax, clamp
from src.people.classes.player import (
    annual_income_quote,
    sample_expense_retention,
)


# --------------------------------------------------------------------- result

def _result(events=None, money_entries=None, pending_decision=None,
            continuation=None, finished_turn=False, deaths=None):
    return {
        "events": events or [],
        "money_entries": money_entries or [],
        "pending_decision": pending_decision,
        "continuation": continuation,
        "finished_turn": finished_turn,
        "deaths": deaths or [],
    }


def _pid(person):
    return person.person_id


def _event(kind, text, person=None, changes=None):
    return {
        "kind": kind,
        "text": text,
        "person_ids": [_pid(person)] if person is not None else [],
        "changes": changes or {},
    }


def _money(phase, occurrence_id, leg, person, category, amount,
           description):
    """One ledger posting request in A's schema (src/game/finance.py);
    A owns source keys, posting and balances."""
    return {
        "phase": phase,
        "occurrence_id": occurrence_id,
        "leg": leg,
        "account_owner_id": _pid(person),
        "category": category,
        "amount": int(amount),
        "description": description,
    }


def _income_legs(phase, person, quote):
    """Gross/tax/expenses legs; net == gross - tax - expenses holds by
    construction (residual allocated to expenses in annual_income_quote)."""
    return [
        _money(phase, "salary", "gross", person, "income", quote["gross"],
               "Annual gross pay"),
        _money(phase, "salary", "tax", person, "tax", -quote["tax"],
               "Income tax"),
        _money(phase, "salary", "expenses", person, "expenses",
               -quote["expenses"], "Living expenses"),
    ]


def _player(context):
    """Duck-typed context: a Player or an object exposing .player."""
    return getattr(context, "player", context)


def _check(cond, code, message):
    if not cond:
        raise RuleError(code, message)


class RuleError(Exception):
    """Typed rule failure; maps to a 4xx API error. No mutation on raise."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# Randomness wrappers: every draw goes through the caller-supplied rng so
# A's per-game RNG adapter owns the whole stream.
def _one_in(rng, x):
    return x <= 1 or rng.randint(1, x) == 1


def _x_in_y(rng, x, y):
    return rng.uniform(0, y) < x


def _randexpo(rng, lo, avg):
    return lo + rng.expovariate(1 / (avg - lo))


def _round_stochastic(rng, value):
    low = math.floor(value)
    high = math.ceil(value)
    if value < 0:
        return low if rng.random() < high - value else high
    return high if rng.random() < value - low else low


# ==================================================================== ACTIONS
# Source: src/menus/main.py School menu and Job branches. Legacy numbers are
# preserved exactly unless a deviation is called out in a comment.


# ---- School (parity matrix rows 15-17)

def study_harder(player, rng):
    """main.py "Study harder": grades/smarts gain, once per year."""
    _check(player.is_in_school(), "not_allowed", "you are not in school")
    _check(not player.studied, "not_allowed", "you already studied this year")
    before_grades, before_smarts = player.grades, player.smarts
    player.change_grades(rng.randint(5, 7 + (100 - player.grades) // 5))
    player.change_smarts(rng.randint(0, 2) + player.has_trait("NERD"))
    if _x_in_y(rng, player.smarts, 2000):
        player.learn_trait("NERD")
    player.studied = True
    return _result(events=[_event(
        "education", "I began studying harder", player,
        {"grades": player.grades - before_grades,
         "smarts": player.smarts - before_smarts})])


def skip_school(player, rng):
    """main.py "Skip school": core losses apply every time (legacy), the
    positive fun reward only the first time; 1/5 caught (never in uv)."""
    _check(player.is_in_school(), "not_allowed", "you are not in school")
    before_smarts, before_grades = player.smarts, player.grades
    player.change_smarts(-2)
    player.change_grades(-rng.randint(4, 8))
    events = [_event("education", "I skipped school.", player,
                     {"smarts": player.smarts - before_smarts,
                      "grades": player.grades - before_grades})]
    if player.uv_years == 0 and _one_in(rng, 5):
        before_happy = player.happiness
        player.change_happiness(-rng.randint(15, 25))
        player.change_karma(-rng.randint(1, 6))
        events.append(_event(
            "education",
            "I was caught skipping school! I was sent to the "
            "principal's office and got detention.",
            player, {"happiness": player.happiness - before_happy}))
    elif not player.skipped_school:
        before_happy = player.happiness
        player.change_happiness(rng.randint(3, 7))
        player.change_karma(-rng.randint(1, 6))
        events.append(_event("education", "I had a good time.",
                             player,
                             {"happiness": player.happiness - before_happy}))
    player.skipped_school = True
    return _result(events=events)


def drop_out(player, rng):
    """main.py "Drop out": eligibility, parents' refusal branch.

    Student-loan policy (Claude 2026-11-16): loan-financed years accrue
    debt when financed (see yearly_education_phase); dropping out keeps
    the accrued debt."""
    _check(player.is_in_school(), "not_allowed", "you are not in school")
    can_drop_out = player.smarts < rng.randint(8, 12) + rng.randint(0, 13)
    can_drop_out = can_drop_out and not player.tried_to_drop_out
    if (player.age >= 18 or player.uv_years > 0
            or (player.age >= rng.randint(15, 16) and can_drop_out)):
        player.dropped_out = True
        player.grades = None
        if player.uv_years > 0:
            player.uv_years = 0
        return _result(events=[_event(
            "education", "I dropped out of school.", player)])
    player.tried_to_drop_out = True
    return _result(events=[_event(
        "education", "Your parents won't let you drop out of school.",
        player)])


# ---- Jobs (parity matrix rows 18-22)

def sample_job_offer(player, rng):
    """main.py "Find a Job": sample the offer up front so the decision can
    be stored without rerolling."""
    return _round_stochastic(rng, _randexpo(rng, 30000, 65000))


def sample_job_interview(player, salary, rng):
    """main.py interview roll, sampled at OFFER time and stored privately;
    resolve applies only this result."""
    m = 100 + _round_stochastic(rng, (salary - 40000) / 300)
    mod = 50 - player.smarts
    if rng.randint(1, 3) == 1:
        mod += round((50 - player.karma) / 2)
    roll = rng.randint(1, m)
    if mod > 0:
        roll += rng.randint(0, mod)
    elif mod < 0:
        roll -= rng.randint(0, abs(mod))
    success = roll <= 100
    return {"success": success,
            "happiness_delta": 4 if success else -rng.randint(1, 4)}


def work_harder(player, rng):
    """main.py "Work Harder": performance gain, once per year."""
    _check(player.has_job, "not_allowed", "you don't have a job")
    _check(not player.worked_harder, "not_allowed",
           "you already worked harder this year")
    before_perf, before_stress = player.performance, player.stress
    player.change_performance(rng.randint(1, 10))
    player.change_stress(4)
    if player.has_trait("LAZY"):
        player.change_stress(6)
    player.worked_harder = True
    return _result(events=[_event(
        "work", "I worked harder.", player,
        {"performance": player.performance - before_perf,
         "stress": player.stress - before_stress})])


def adjust_hours(player, hours):
    """main.py "Adjust Hours": 38-70, stress reacts to the change."""
    _check(player.has_job, "not_allowed", "you don't have a job")
    _check(isinstance(hours, int) and not isinstance(hours, bool),
           "invalid_input", "hours must be an integer")
    _check(38 <= hours <= 70, "invalid_input",
           "hours must be between 38 and 70")
    before_stress = player.stress
    player.update_hours(hours)
    return _result(events=[_event(
        "work", f"Your work hours are now {hours}.", player,
        {"stress": player.stress - before_stress})])


def request_raise(player, rng):
    """main.py "Request a Raise": gate, approval %, fired-for-asking branch."""
    _check(player.has_job, "not_allowed", "you don't have a job")
    _check(not player.asked_for_raise, "not_allowed",
           "you already asked for a raise this year")
    eligible = (player.age - player.last_raise >= 10
                and player.performance >= rng.randint(40, 120))
    if eligible:
        perc = round(rng.randint(20, 85) / 10, 2)
        before_salary = player.salary
        player.salary += round(player.salary * perc / 100)
        player.times_asked_since_last_raise = 0
        player.last_raise = player.age
        player.asked_for_raise = True
        return _result(events=[_event(
            "work", f"Your request for a raise has been approved. "
                    f"I got a raise of {perc}%.", player,
            {"salary": player.salary - before_salary})])
    events = [_event("work", "Your request for a raise has been rejected.",
                     player)]
    fired = (player.times_asked_since_last_raise >= 2
             and rng.randint(1, 9) == 1)
    if fired:
        player.lose_job()
        before_happy = player.happiness
        player.change_happiness(-rng.randint(25, 35))
        events.append(_event(
            "work", "Your boss fired you for asking for a raise.", player,
            {"happiness": player.happiness - before_happy}))
    player.times_asked_since_last_raise += 1
    player.asked_for_raise = True
    return _result(events=events)


def can_retire(player):
    return player.years_worked >= 10 and player.age >= 65


def retire(player, rng):
    """main.py "Retire": pension from calc_pension, job state cleared.
    Per the phase-map income policy, the pension starts paying NEXT turn;
    this turn's pay was already quoted from the employment state."""
    _check(player.has_job, "not_allowed", "you don't have a job")
    _check(can_retire(player), "not_allowed",
           "you are not eligible to retire")
    pension = player.calc_pension()
    player.lose_job()
    player.salary = pension
    before_happy = player.happiness
    player.change_happiness(rng.randint(25, 50))
    return _result(events=[_event(
        "work",
        f"I retired and am now receiving a yearly pension of "
        f"${pension:,}.", player,
        {"happiness": player.happiness - before_happy})])


def quit_job(player):
    """main.py "Quit Job"."""
    _check(player.has_job, "not_allowed", "you don't have a job")
    player.lose_job()
    return _result(events=[_event("work", "I quit my job.", player)])


# =============================================================== YEARLY PHASES

def _milestone_line(player, situation):
    """Variant line for a legacy life milestone: drawn through C's
    frozen pick_year_line (cosmetic stream only, never the gameplay
    rng); the no-repeat window persists on the player object, which
    rides the envelope (undo/replay-safe)."""
    from src.game.content.journal import milestone_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = milestone_lines.lines_for(situation)
    recents = getattr(player, "_milestone_line_recents", None)
    if recents is None:
        recents = player._milestone_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text
    return pool[0]["text"]


def yearly_work_phase(player, turn_id, rng, year_start_happiness=None):
    """income phase (parity rows 47, 54, 55, 71, 72, 73, 74, 75).

    Subrules run in legacy age_up/random_events order:
    stress +-4, stress drift, salary history + happiness-swing performance,
    retirement offer / forced retirement, performance firing, stress damage,
    then the annual pay quote (employment state as of this phase; a
    mid-turn retiree's pension starts NEXT turn).
    """
    events = []
    pending = None
    if player.has_job:
        # age_up opening stress jitter
        player.change_stress(rng.randint(-4, 4))
        # Stress drift model
        base = 60 - player.happiness * 0.3 + (player.job_hours - 40)
        base += 4 * math.sqrt(sum(1 for c in player.children if c.age < 18))
        base = clamp(base, 0, 100)
        if player.has_trait("MEDITATOR"):
            base *= 2 / 3
        diff = base - player.stress
        if diff > 0:
            player.change_stress(
                rng.randint(0, _round_stochastic(rng, diff / 6)))
        elif diff < 0:
            factor = player.happiness / 25 + 0.5
            if player.has_trait("MEDITATOR"):
                factor += 0.5
            player.change_stress(
                -rng.randint(0, _round_stochastic(rng, abs(diff) / 9 * factor)))
        # Salary history; happiness-swing stress/performance
        player.salary_years.append(player.salary)
        if year_start_happiness is not None:
            happy_change = player.happiness - year_start_happiness
            if happy_change > 0:
                diff2 = max(happy_change - 5, 0) / 2
            else:
                diff2 = min(happy_change + 5, 0)
            player.change_stress(-_round_stochastic(rng, diff2 / 4))
        player.change_performance(
            rng.randint(-4, 4)
            + _round_stochastic(rng, (50 - player.stress) / 20))
        # Retirement offer (sampled now; the ANSWER is a stored decision)
        if can_retire(player) and _one_in(rng, 3):
            pension = player.calc_pension()
            if player.age >= 70 and _one_in(rng, 3):
                # Forced retirement is an EVENT, not a choice.
                _do_retire(player, pension, rng, events)
            else:
                pending = {
                    "kind": "retirement_offer",
                    "title": "Retirement",
                    "text": f"You are eligible to retire and begin "
                            f"receiving a yearly pension of ${pension:,}.",
                    "options": [{"id": "retire", "label": "Retire"},
                                {"id": "keep_working",
                                 "label": "Keep working"}],
                    "sampled": {"pension": pension},
                }
        elif player.performance < 15 \
                and rng.randint(1, player.performance + 1) == 1:
            player.lose_job()
            before_happy = player.happiness
            player.change_happiness(-rng.randint(20, 35))
            events.append(_event(
                "work", "I was fired from my job.\nReason: "
                        "Performance", player,
                {"happiness": player.happiness - before_happy}))
        # Stress damage / high blood pressure
        if player.has_job and player.stress > 65:
            player.change_happiness(-rng.randint(
                0, _round_stochastic(rng, (player.stress - 65) / 5)))
            critical = player.stress > 85
            if critical:
                # Rule policy (documented fix): legacy ADDED health here
                # (positive change under critical stress); damage is applied.
                player.change_health(
                    -_round_stochastic(rng, (player.stress - 80) / 4))
            if critical and "High Blood Pressure" not in player.illnesses \
                    and _one_in(rng, 7):
                player.add_illness("High Blood Pressure")
                player.change_health(-rng.randint(4, 8))
                events.append(_event(
                    "health", "I am suffering from high blood pressure.",
                    player))
    if player.has_job:
        player.years_worked += 1  # legacy random_events increments here
    money = []
    if player.salary > 0:
        retention = sample_expense_retention(rng)
        quote = annual_income_quote(player.salary, player.has_job,
                                    player.job_hours, retention)
        money.extend(_income_legs("work_income", player, quote))
    return _result(events=events, money_entries=money,
                   pending_decision=pending,
                   continuation={"phase_id": "education", "item_cursor": 0})


def resolve_retirement_choice(player, pending, option_id, rng):
    """Resolve a stored retirement offer; applies stored pension only."""
    _check(option_id in [o["id"] for o in pending.get("options", [])],
           "invalid_input", "unknown option")
    events = []
    sampled = pending.get("sampled") or {}
    _check("pension" in sampled, "invalid_input", "missing stored pension")
    if sampled.get("applied"):
        return _result(events=events,
                       continuation={"phase_id": "education",
                                     "item_cursor": 0})
    if option_id == "retire":
        _do_retire(player, sampled["pension"], rng, events)
        sampled["applied"] = True
    return _result(events=events,
                   continuation={"phase_id": "education",
                                 "item_cursor": 0})


def _do_retire(player, pension, rng, events):
    player.lose_job()
    player.salary = pension
    before_happy = player.happiness
    player.change_happiness(rng.randint(25, 50))
    events.append(_event(
        "work", f"I retired and am now receiving a yearly pension of "
                f"${pension:,}.", player,
        {"happiness": player.happiness - before_happy}))


def yearly_education_phase(player, turn_id, rng):
    """education phase (rows 56, 62, 64, 65, 66) in legacy order:
    uv progression/expulsion/graduation, grade drift, school transitions,
    then the age-17 graduation + university application (a stored decision
    with pre-sampled acceptance and per-option funding outcomes)."""
    events = []
    pending = None
    if player.uv_years > 0:
        player.uv_years -= 1
        # Student-loan policy: tuition financed by a loan becomes debt when
        # financed; each enrolled year accrues a year's tuition (legacy
        # total 20k-40k / 4). Leaving without graduating keeps the debt.
        if player.chose_student_loan:
            player.student_loan += rng.randint(5000, 10000)
        if player.uv_years == 0:
            player.grades = None
            player.change_happiness(rng.randint(14, 20))
            player.change_smarts(rng.randint(10, 15))
            events.append(_event("education",
                                 _milestone_line(player, "graduate_university"), player))
            if player.chose_student_loan:
                events.append(_event(
                    "education",
                    _milestone_line(player, "loan_repayment"),
                    player))
        elif player.grades is not None \
                and player.grades < rng.randint(10, 45):
            player.uv_years = 0
            player.grades = None
            player.change_happiness(-rng.randint(30, 50))
            events.append(_event(
                "education",
                _milestone_line(player, "expelled_university"),
                player))
    if player.is_in_school():
        player.change_grades(rng.randint(-3, 3))
        base = round(10 * math.sqrt(player.smarts))
        if player.grades < base - 2:
            player.change_grades(rng.randint(1, 3))
        elif player.grades > base + 2:
            player.change_grades(-rng.randint(1, 3))
        delta = (player.happiness - 50) / 10
        if delta > 0:
            delta /= 2
        player.change_grades(_round_stochastic(rng, delta))
    if player.age == 6:
        player.change_smarts(rng.randint(1, 2)
                             + 2 * player.has_trait("GENIUS"))
        player.calc_grades(rng.randint(4, 8))
        events.append(_event("education",
                             _milestone_line(player, "start_elementary"),
                             player))
    if player.age == 12:
        player.change_smarts(rng.randint(1, 3)
                             + 3 * player.has_trait("GENIUS"))
        player.calc_grades(rng.randint(0, 8))
        events.append(_event("education",
                             _milestone_line(player, "start_middle"),
                             player))
    if player.age == 14:
        player.change_smarts(rng.randint(1, 4)
                             + 4 * player.has_trait("GENIUS"))
        player.calc_grades(rng.randint(-8, 8))
        events.append(_event("education",
                             _milestone_line(player, "start_high"),
                             player))
    if player.age == 17 and not player.dropped_out and player.is_in_school():
        # is_in_school guard: identical to legacy order (17-year-olds are
        # enrolled), and makes the phase idempotent under cursor re-entry
        # (the application must not be re-offered after it resolved once).
        player.grades = None
        player.change_happiness(rng.randint(15, 20))
        player.change_smarts(rng.randint(6, 10))
        events.append(_event("education",
                             _milestone_line(player, "graduate_high"),
                             player))
        if player.smarts >= rng.randint(30, 44):
            pending = _sample_university_application(player, rng)
        else:
            events.append(_event(
                "education",
                _milestone_line(player, "university_rejected"),
                player))
    return _result(events=events, pending_decision=pending,
                   continuation={"phase_id": "debt_service",
                                 "item_cursor": 0})


def debt_service_phase(player, turn_id, rng):
    """debt_service phase: income-contingent student-loan repayment
    (A's frozen rule, src/game/features/education/repayment.py —
    BACKLOG: the legacy flat repayment posted with no income and drove
    unemployed graduates below zero). Cash moves via money_entries
    (A posts); the liability balance itself is model state and is
    reduced here exactly once. Below the income threshold there is NO
    payment; the debt remains and accrues the configured interest."""
    money = []
    events = []
    if player.student_loan > 0:
        from src.game.features.education import repayment as \
            _student_repayment
        amount = _student_repayment.income_contingent_repayment(player)
        if amount > 0:
            money.append(_money("debt_service", "student_loan", "repay",
                                player, "loan_repay", -amount,
                                "Student loan repayment"))
            player.student_loan -= amount
            if player.student_loan == 0:
                events.append(_event(
                    "finances", "You've fully paid off your student loan",
                    player))
        else:
            _student_repayment.accrue_interest(player)
    return _result(events=events, money_entries=money,
                   continuation={"phase_id": "family_events",
                                 "item_cursor": 0})


def _sample_university_application(player, rng):
    """Age-17 flow, legacy main.py:1095-1160. Acceptance and every funding
    option's outcome are sampled NOW; resolve applies stored data only."""
    funding_options = [{"id": "scholarship", "label": "Scholarship"},
                       {"id": "student_loan", "label": "Student Loan"}]
    if player.parents:
        funding_options.append({"id": "parents",
                                "label": "Ask parents to pay"})
    outcomes, effects = {}, {}
    outcomes["scholarship"] = (
        player.smarts >= rng.randint(rng.randint(75, 85), 100))
    effects["scholarship"] = (
        rng.randint(10, 15) + 10 * player.has_trait("CHEERFUL")
        if outcomes["scholarship"] else -rng.randint(7, 9))
    outcomes["student_loan"] = True
    effects["student_loan"] = 0
    if player.parents:
        avg = sum(p.generosity for p in player.parents.values()) \
            / len(player.parents)
        outcomes["parents"] = _x_in_y(rng, (avg / 100) ** 4, 1.0)
        effects["parents"] = (
            rng.randint(7, 9) + 7 * player.has_trait("CHEERFUL")
            if outcomes["parents"] else -rng.randint(7, 9))
    return {
        "kind": "university_application",
        "title": "University",
        "text": "Would you like to apply to university?",
        "options": [{"id": "apply", "label": "Yes"},
                    {"id": "decline", "label": "No"}],
        "sampled": {
            "accepted": True,
            "funding_options": funding_options,
            "funding_outcomes": outcomes,
            "funding_effects": effects,
            "spent": [],
        },
    }


def resolve_university_application(player, pending, option_id, rng):
    """Apply/decline for the age-17 application. Accepting an accepted
    application yields the funding decision (pre-sampled outcomes)."""
    _check(option_id in [o["id"] for o in pending.get("options", [])],
           "invalid_input", "unknown option")
    events = []
    if option_id == "decline":
        return _result(events=events,
                       continuation={"phase_id": "debt_service",
                                     "item_cursor": 0})
    sampled = pending.get("sampled") or {}
    _check(isinstance(sampled.get("funding_options"), list),
           "invalid_input", "missing stored funding options")
    funding_pending = {
        "kind": "university_funding",
        "title": "University",
        "text": ("Your application to university was accepted! How would "
                 "you like to pay for your college tuition?"),
        "options": sampled["funding_options"],
        "sampled": sampled,
    }
    return _result(events=events, pending_decision=funding_pending,
                   continuation={"phase_id": "debt_service",
                                 "item_cursor": 0})


def resolve_university_funding(player, pending, option_id, rng):
    """Resolve a stored funding choice using its pre-sampled outcome.
    Refusal removes that option from the re-offered decision (legacy's
    re-prompt loop); only currently listed options are accepted."""
    available = [o["id"] for o in pending.get("options", [])]
    _check(option_id in available, "invalid_input",
           "unknown or no-longer-available option")
    sampled = pending["sampled"]
    outcomes = sampled.get("funding_outcomes") or {}
    effects = sampled.get("funding_effects") or {}
    _check(option_id in outcomes and option_id in effects,
           "invalid_input", "no stored outcome for this option")
    outcome = outcomes[option_id]
    happy_delta = effects[option_id]
    events = []
    if happy_delta:
        before_happy = player.happiness
        player.change_happiness(happy_delta)
        events.append(_event("education", "", player,
                             {"happiness": player.happiness - before_happy}))
    if option_id == "student_loan":
        player.chose_student_loan = True
    if outcome:
        _enroll_university(player, rng, events)
        return _result(events=events,
                       continuation={"phase_id": "debt_service",
                                     "item_cursor": 0})
    events.append(_event(
        "education",
        _milestone_line(player, {
            "scholarship": "scholarship_rejected",
            "parents": "parents_refused"}.get(option_id,
                                               "funding_refused")),
        player))
    spent = list(sampled.get("spent", [])) + [option_id]
    sampled["spent"] = spent
    reoffer = dict(pending)
    reoffer["options"] = [o for o in pending["options"]
                          if o["id"] not in spent]
    return _result(events=events, pending_decision=reoffer,
                   continuation={"phase_id": "debt_service",
                                 "item_cursor": 0})


def _enroll_university(player, rng, events):
    player.uv_years = 4
    player.calc_grades(rng.randint(-8, 10))
    events.append(_event(
        "education", _milestone_line(player, "enroll_university"),
        player))


# ================================================================== DISPATCH

def _school_action_specs(player):
    return [
        {"id": "study_harder", "category": "education",
         "label": "Study harder", "enabled": not player.studied,
         "reason": None if not player.studied else "already studied this year",
         "limits": ["once per year"]},
        {"id": "skip_school", "category": "education",
         "label": "Skip school", "enabled": True,
         "reason": None, "limits": []},
        {"id": "drop_out", "category": "education", "label": "Drop out",
         "enabled": True, "reason": None, "limits": []},
    ]


def _work_action_specs(player):
    specs = []
    if player.age >= 18 and not player.has_job \
            and not player.is_in_school():
        # Legacy main menu: School and Job branches are mutually exclusive,
        # so university students never see job actions.
        specs.append({"id": "find_job", "category": "work",
                      "label": "Find a job", "enabled": True,
                      "reason": None, "limits": []})
    if player.has_job:
        specs.append({"id": "work_harder", "category": "work",
                      "label": "Work harder", "enabled": not player.worked_harder,
                      "reason": None if not player.worked_harder
                      else "already worked harder this year",
                      "limits": ["once per year"]})
        specs.append({"id": "adjust_hours", "category": "work",
                      "label": "Adjust hours",
                      "inputs": [{"id": "hours", "type": "number",
                                  "label": "Hours per week",
                                  "min": 38, "max": 70, "required": True,
                                  "integer": True}],
                      "enabled": True, "reason": None, "limits": []})
        specs.append({"id": "request_raise", "category": "work",
                      "label": "Request a raise",
                      "enabled": not player.asked_for_raise,
                      "reason": None if not player.asked_for_raise
                      else "already asked this year",
                      "limits": ["once per year"]})
        retiring = can_retire(player)
        specs.append({"id": "retire" if retiring else "quit_job",
                      "category": "work",
                      "label": "Retire" if retiring else "Quit job",
                      "enabled": True, "reason": None, "limits": []})
    return specs


def _dating_target_available(context):
    """True when the dating-app predicate would bind someone right now —
    action_specs and dispatch must agree (no 'enabled but refused')."""
    env = getattr(context, "_env", None)
    if env is None:
        return True  # plain-player projection without an envelope
    from src.game.events import PREDICATES
    try:
        return PREDICATES["adult_non_related_stranger"](
            _player(context).person_id, context) is not None
    except Exception:
        return False


def _activity_specs(p, context=None):
    specs = []
    if 3 <= p.age < 13:
        specs.append({"id": "play_toys", "category": "activities",
                      "label": "Play with your toys",
                      "enabled": not p.played, "reason": None,
                      "limits": ["once per year"]})
    if p.age >= 5:
        specs.append({"id": "arts_and_crafts", "category": "activities",
                      "label": "Arts and Crafts",
                      "enabled": not p.did_arts_and_crafts,
                      "reason": None if not p.did_arts_and_crafts
                      else "already did arts and crafts this year",
                      "limits": ["once per year"]})
    if p.age >= 12:
        specs.extend([
            {"id": "listen_to_music", "category": "activities",
             "label": "Listen to music", "enabled": not p.listened_to_music,
             "reason": None, "limits": ["once per year"]},
            {"id": "meditate", "category": "activities",
             "label": "Meditate", "enabled": not p.meditated,
             "reason": None, "limits": ["once per year"]},
            {"id": "gym", "category": "activities", "label": "Gym",
             "enabled": not p.worked_out and p.health >= 10,
             "reason": "already worked out this year" if p.worked_out
                       else ("you are too sick to work out"
                             if p.health < 10 else None),
             "limits": ["once per year"]},
            {"id": "library", "category": "activities", "label": "Library",
             "enabled": not p.visited_library, "reason": None,
             "limits": ["once per year"]},
            {"id": "read_book", "category": "activities",
             "label": "Read a Book", "enabled": True, "reason": None,
             "limits": []},
        ])
    in_school = p.is_in_school()
    if p.age >= 4:
        can_see_doctor = not in_school
        specs.append({"id": "doctor", "category": "health",
                      "label": "Doctor",
                      "known_costs": ([{"label": "Consultation fee",
                                        "amount": 100}] if p.age >= 18
                                      else []),
                      "enabled": can_see_doctor,
                      "reason": None if can_see_doctor
                                else "not while enrolled in school",
                      "limits": []})
    if p.age >= 18 and not in_school:
        can_pay_witch = p.money >= 50  # minimum fee
        specs.extend([
            {"id": "witch_doctor", "category": "health",
             "label": "Witch Doctor", "enabled": can_pay_witch,
             "reason": None if can_pay_witch else
                       f"the treatment costs at least $50 and you have "
                       f"${p.money:,}",
             "limits": []},
        ])
        surgery_ok = p.age - p.last_plastic_surgery >= 6
        surgery_afford = p.money >= 25000
        surgery_enabled = surgery_ok and surgery_afford
        specs.append({"id": "plastic_surgery", "category": "health",
                      "label": "Plastic Surgery",
                      "enabled": surgery_enabled,
                      "reason": None if surgery_enabled else
                                "wait a few years" if not surgery_ok else
                                f"plastic surgery costs $25,000 and you "
                                f"have ${p.money:,}",
                      "known_costs": [{"label": "Plastic surgery", "amount": 25000}],
                      "limits": []})
    if 21 <= p.age <= 70 and len(p.children) < 5 and not in_school:
        can_adopt = p.money >= 10000  # minimum adoption cost
        specs.append({"id": "adoption", "category": "family",
                      "label": "Adoption", "enabled": can_adopt,
                      "reason": None if can_adopt else
                                f"adoption costs at least $10,000 and you "
                                f"have ${p.money:,}",
                      "limits": []})
    specs.append({"id": "surrender", "category": "life",
                  "label": "Surrender this life", "enabled": True,
                  "reason": None, "limits": []})
    if p.age >= 18:
        specs.append({"id": "lottery", "category": "finances",
                      "label": "Play the lottery",
                      "known_costs": [{"label": "Ticket", "amount": 4}],
                      "enabled": True, "reason": None, "limits": []})
        if not in_school:
            available = _dating_target_available(context) \
                if context is not None else True
            specs.append({"id": "dating_app", "category": "relationships",
                          "label": "Dating app",
                          "enabled": available,
                          "reason": None if available else
                                    "no eligible adults around right now",
                          "limits": []})
    return specs


def _relationship_specs(context, p):
    specs = []
    for rel in p.relations:
        base = {"target_id": _pid(rel), "target_label": rel.name}
        if rel.age >= 5 and p.age >= 5:
            specs.append({**base, "id": "spend_time",
                          "category": "relationships", "label": "Spend time",
                          "enabled": not rel.spent_time,
                          "reason": None if not rel.spent_time
                                    else "already spent time with them this "
                                         "year",
                          "limits": ["once per year per person"]})
        if p.age >= 3 and rel.age >= 5:
            specs.append({**base, "id": "conversation",
                          "category": "relationships",
                          "label": "Have a conversation", "enabled": True,
                          "reason": None, "limits": []})
        if p.age >= 6 and rel.age >= 5:
            specs.append({**base, "id": "compliment",
                          "category": "relationships", "label": "Compliment",
                          "enabled": not rel.was_complimented,
                          "reason": None if not rel.was_complimented
                                    else "already complimented them this year",
                          "limits": ["once per year"]})
            specs.append({**base, "id": "insult", "category": "relationships",
                          "label": "Insult", "enabled": True,
                          "reason": None, "limits": []})
        from src.people.classes.parent import Parent
        if p.age >= 6 and isinstance(rel, Parent):
            specs.append({**base, "id": "ask_for_money",
                          "category": "relationships",
                          "label": "Ask for money", "enabled": True,
                          "reason": None, "limits": []})
        # E2/W3: targetable adult offers (B's "Ask out" / "Propose a
        # union" rows). Advertised only when dispatch will accept: adult
        # player, adult target, not enrolled. Eligibility beyond that
        # (hard validity, consent) is the offer's own typed outcome.
        # A proposal additionally needs the courtship stage: advertised
        # disabled with the exact reason dispatch would refuse.
        if p.age >= 18 and rel.age >= 18 and not p.is_in_school():
            specs.append({**base, "id": "courtship_offer",
                          "category": "relationships",
                          "label": "Ask out", "enabled": True,
                          "reason": None, "limits": []})
            env = getattr(context, "_env", None)
            courting = env is not None and _active_stage_edge(
                env, p.person_id, _pid(rel)) is not None
            specs.append({**base, "id": "union_proposal",
                          "category": "relationships",
                          "label": "Propose a union",
                          "enabled": courting,
                          "reason": None if courting else
                                    "you need an active courtship first",
                          "limits": []})
    return specs


def _currently_pregnant(p):
    return bool(p.is_pregnant or (p.partner is not None
                                  and p.partner.is_pregnant))


def action_specs(context):
    """Allowed actions for the player right now; one shared eligibility
    predicate drives both this projection and the dispatcher. Pure read."""
    p = _player(context)
    if p.is_in_school():
        # M7 places are NOT school-blocked (an 18+ university student
        # can move, adopt, travel and go out) — advertise them in both
        # branches; M5/M6 stay adult-branch (their commands are
        # school-blocked by design)
        return (_school_action_specs(p) + _relationship_specs(context, p)
                + _activity_specs(p, context) + _social_specs(context, p)
                + place_specs(context) + goal_specs(context)
                + justice_specs(context) + business_specs(context)
                + royalty_specs(context))
    specs = (_work_action_specs(p) + _relationship_specs(context, p)
             + _activity_specs(p, context) + _social_specs(context, p)
             + asset_specs(context) + project_specs(context)
             + place_specs(context) + goal_specs(context)
             + justice_specs(context) + business_specs(context)
             + fame_specs(context) + royalty_specs(context))
    if p.age >= 18 and p.marital_status == 0 and p.date_options > 0:
        specs.append({"id": "find_partner", "category": "relationships",
                      "label": "Find a Partner", "enabled": True,
                      "reason": None, "limits": []})
    if p.partner is not None:
        base = {"target_id": _pid(p.partner), "target_label": p.partner.name}
        specs.append({**base, "id": "try_for_baby", "category": "family",
                      "label": "Have a baby",
                      "enabled": not _currently_pregnant(p),
                      "reason": None if not _currently_pregnant(p)
                                else "already pregnant",
                      "limits": []})
        if p.partner.status == 0:
            specs.append({**base, "id": "propose", "category": "relationships",
                          "label": "Propose", "enabled": True,
                          "reason": None, "limits": []})
        if p.partner.status < 2:
            # Legacy main.py offers "Break up" for dating AND engaged.
            specs.append({**base, "id": "break_up",
                          "category": "relationships", "label": "Break up",
                          "enabled": True, "reason": None, "limits": []})
        if p.partner.status == 1:
            specs.append({**base, "id": "plan_wedding",
                          "category": "relationships",
                          "label": "Plan the wedding", "enabled": True,
                          "reason": None, "limits": []})
            specs.append({**base, "id": "call_off_engagement",
                          "category": "relationships",
                          "label": "Call off the engagement",
                          "enabled": True, "reason": None, "limits": []})
        if p.partner.status == 2:
            specs.append({**base, "id": "divorce", "category": "relationships",
                          "label": "Divorce", "enabled": True,
                          "reason": None, "limits": []})
            specs.append({**base, "id": "renew_vows",
                          "category": "relationships", "label": "Renew Vows",
                          "enabled": not p.partner.asked_renew_vows
                          and p.age - p.partner.last_renew_vows >= 10,
                          "reason": None, "limits": []})
    if p.partner is not None and min(p.age, p.partner.age) < 18:
        for spec in specs:
            if spec["id"] in ("try_for_baby", "propose", "plan_wedding", "renew_vows"):
                spec["enabled"] = False
                spec["reason"] = "both participants must be 18 or older"
    return specs


ACTION_IDS = (
    "study_harder", "skip_school", "drop_out", "find_job",
    "work_harder", "adjust_hours", "request_raise", "retire",
    "quit_job",
    # context-bound self actions dispatch through _CONTEXT_SELF_ACTIONS;
    # ACTION_IDS admits them to the service command allowlist
    "dating_app", "courtship_offer", "union_proposal",
    # M4 social actions (C-owned; A's social appliers mutate state)
    "club_join", "club_leave", "social_spend_time", "social_befriend",
    "social_stand_up", "social_tell_someone", "social_reconcile",
    # M5 assets actions (C-owned; A's assets appliers mutate state)
    "rent_home", "end_tenancy", "buy_home", "sell_home", "take_loan",
    "repay_loan", "buy_car", "sell_car", "insure_car", "buy_possession",
    "sell_possession",
    # M6 project actions (C-owned; A's projects appliers mutate state)
    "start_project", "add_hours", "abandon_project",
    # M7 place actions (C-owned; A's places appliers mutate state)
    "move_city", "adopt_pet", "rehome_pet", "pet_care",
    "licence_test", "book_holiday", "nightlife_visit",
    # M8 legacy actions (C-owned; A's legacy appliers mutate state)
    "adopt_goal", "abandon_goal", "write_will",
    # M9 justice actions (C-owned; A's justice appliers mutate state)
    "commit_crime", "hire_lawyer", "prison_activity", "pay_fine",
    # M10 business actions (C-owned; A's business appliers mutate)
    "start_business", "close_business", "hire_staff", "lay_off_staff",
    "invest", "divest", "rent_out_home", "end_rental",
    # M11 fame actions (C-owned; A's fame appliers mutate state)
    "open_account", "post", "join_music", "quit_music",
    "hire_manager", "fire_manager", "play_gig", "advance_track",
    # M12 royalty actions (C-owned; A's royalty appliers mutate)
    "royal_household_visit", "royal_designate_heir",
    "royal_duty", "royal_rest", "royal_abdicate", "royal_request_return",
)

_ACTIONS = {
    "study_harder": lambda p, payload, rng: study_harder(p, rng),
    "skip_school": lambda p, payload, rng: skip_school(p, rng),
    "drop_out": lambda p, payload, rng: drop_out(p, rng),
    "work_harder": lambda p, payload, rng: work_harder(p, rng),
    "adjust_hours": lambda p, payload, rng: adjust_hours(
        p, _require_int(payload, "hours", 38, 70)),
    "request_raise": lambda p, payload, rng: request_raise(p, rng),
    "retire": lambda p, payload, rng: retire(p, rng),
    "quit_job": lambda p, payload, rng: quit_job(p),
}


def _require_int(payload, key, lo, hi):
    value = payload.get(key)
    _check(isinstance(value, (int, float)) and not isinstance(value, bool),
           "invalid_input", f"{key} must be a number")
    _check(float(value).is_integer(), "invalid_input",
           f"{key} must be an integer")
    value = int(value)
    _check(lo <= value <= hi, "invalid_input",
           f"{key} must be between {lo} and {hi}")
    return value


def _guard_romance(player, partner=None):
    from src.game.features.family_graph.graph import (
        GraphError, assert_adult_romantic)
    try:
        assert_adult_romantic(player, partner if partner is not None else player)
    except GraphError as exc:
        raise RuleError(exc.code, exc.message) from exc


def _guard_pending_romance(context, player, pending):
    from src.game.features.family_graph.graph import (
        GraphError, assert_interaction_adults)
    people = getattr(context, "people_by_id", {})
    bound = [player] + [people[pid] for role, pid in (pending.get("bindings") or {}).items()
                        if role != "witness" and pid in people]
    try:
        assert_interaction_adults(pending.get("interaction"), bound or [player])
    except GraphError as exc:
        raise RuleError(exc.code, exc.message) from exc
    if any((o.get("_structural") or {}).get("gain_partner")
           for o in pending.get("options", [])):
        _guard_romance(player, pending.get("sampled_partner"))


def apply_action(context, action_id, payload, rng):
    """Validate and apply one menu action; returns a RuleResult.

    find_job is two-step: the offer (salary + interview outcome) is sampled
    NOW and stored in the pending decision; resolve_choice applies it.
    """
    p = _player(context)
    _check(isinstance(payload, dict), "invalid_input",
           "payload must be an object")
    _check(not (p.is_in_school() and action_id in _SCHOOL_BLOCKED_ACTIONS),
           "not_allowed", "not while enrolled in school")
    if action_id in _SOCIAL_SELF_ACTIONS:
        # M4 social actions (C-owned): the target_id names a SOCIAL
        # envelope person (A's state), not necessarily a canonical
        # relation — resolve it inside the handlers, before the
        # relation-target interception below.
        return _SOCIAL_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _ASSET_SELF_ACTIONS:
        # M5 assets actions (C-owned): envelope asset actions dispatched
        # before the relation-target interception below.
        return _ASSET_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _PROJECT_SELF_ACTIONS:
        # M6 project actions (C-owned): envelope project actions.
        return _PROJECT_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _PLACE_SELF_ACTIONS:
        # M7 place actions (C-owned): envelope place actions.
        return _PLACE_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _LEGACY_SELF_ACTIONS:
        # M8 legacy actions (C-owned): envelope goal actions.
        return _LEGACY_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _JUSTICE_SELF_ACTIONS:
        # M9 justice actions (C-owned): envelope case actions.
        return _JUSTICE_SELF_ACTIONS[action_id](context, p, payload,
                                                 rng)
    if action_id in _BUSINESS_SELF_ACTIONS:
        # M10 business actions (C-owned): envelope business actions.
        return _BUSINESS_SELF_ACTIONS[action_id](context, p, payload,
                                                 rng)
    if action_id in _FAME_SELF_ACTIONS:
        # M11 fame actions (C-owned): envelope fame actions.
        return _FAME_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _ROYALTY_SELF_ACTIONS:
        # M12 Batch 1 royalty actions (C-owned): A's royalty appliers mutate.
        return _ROYALTY_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id == "find_job":
        _check(p.age >= 18, "not_allowed", "you are too young to work")
        _check(not p.has_job, "not_allowed", "you already have a job")
        _check(not p.is_in_school(), "not_allowed",
               "you cannot work while enrolled in school")
        env = getattr(context, "_env", None)
        salary = _offer_price(env, sample_job_offer(p, rng), "salary")
        interview = sample_job_interview(p, salary, rng)
        return _result(pending_decision={
            "kind": "job_offer",
            "title": "Job offer",
            "text": f"You found a job with a salary of ${salary:,}. "
                    f"Would you like to apply?",
            "options": [{"id": "apply", "label": "Apply"},
                        {"id": "walk_away", "label": "Walk away"}],
            "sampled": {"salary": salary, **interview},
            "condition_note": _condition_note(
                getattr(context, "_env", None), "salary"),
        })
    _check(isinstance(payload, dict), "invalid_input",
           "payload must be an object")
    if action_id in _OFFER_ACTIONS:
        _check(not p.is_in_school() or action_id in ("study_harder",
                                                      "skip_school",
                                                      "drop_out"),
               "not_allowed", "not while enrolled in school")
        return _OFFER_ACTIONS[action_id](p, rng)
    if action_id == "find_partner":
        return sample_find_partner(p, rng)
    target = None
    if "target_id" in payload:
        target = _find_person(context, payload["target_id"])
        _require_relation(p, target)
    if action_id in _TARGET_ACTIONS:
        _check(target is not None, "invalid_input",
               "target_id is required")
        return _TARGET_ACTIONS[action_id](p, target, rng)
    if action_id in _PARENT_ACTIONS:
        _check(target is not None, "invalid_input",
               "target_id is required")
        return _PARENT_ACTIONS[action_id](p, target, rng)
    if action_id in _CONTEXT_SELF_ACTIONS:
        return _CONTEXT_SELF_ACTIONS[action_id](context, p, payload, rng)
    if action_id in _SELF_ACTIONS:
        return _SELF_ACTIONS[action_id](p, rng)
    fn = _ACTIONS.get(action_id)
    _check(fn is not None, "invalid_input", f"unknown action: {action_id!r}")
    return fn(p, payload, rng)





def resolve_choice(context, pending, option_id, inputs, rng):
    """Resolve a stored pending decision. Only options currently listed in
    the pending decision are accepted; resolution applies the pre-sampled
    outcome and never rolls against ambient RNG (except outcomes legacy
    genuinely defers, which are sampled at offer creation)."""
    p = _player(context)
    _check(isinstance(pending, dict), "invalid_input", "invalid pending")
    _check(isinstance(option_id, str), "invalid_input",
           "option_id must be a string")
    # A registered kind resolver wins over the generic event path
    # (C's m9_court_hearing carries event_id AND a registered
    # resolver: the stored-draw court seam replaces the flat resolve)
    kind = pending.get("kind")
    if kind in _RESOLVER_KINDS:
        # Registered resolvers come in both dialects: the m9 court
        # resolver takes (context, player, pending, option_id, rng);
        # legacy resolvers take the 4-arg form (optionally +inputs).
        # Dispatch on the DECLARED signature — never guess.
        _resolver = _RESOLVER_KINDS[kind]
        _params = inspect.signature(_resolver).parameters
        if "context" in _params:
            return _resolver(context, p, pending, option_id, rng)
        if "inputs" in _params:
            return _resolver(p, pending, option_id, inputs, rng)
        return _resolver(p, pending, option_id, rng)
    if "event_id" in pending or any("_effects" in o
                                    for o in pending.get("options", [])):
        # event-file pending (loader-generated, flat _effects shape);
        # kinds are event ids and are stable forever (e.g. saved games
        # holding kind 'vaccination_age2').
        return _resolve_event_pending(context, p, pending, option_id, rng,
                                      inputs=inputs)
    resolver = _RESOLVER_KINDS.get(kind)
    if resolver is not None:
        # Resolvers that declare an `inputs` parameter (e.g. baby_naming)
        # receive the bounded client inputs; the rest keep the 4-arg form.
        if "inputs" in inspect.signature(resolver).parameters:
            return resolver(p, pending, option_id, inputs, rng)
        return resolver(p, pending, option_id, rng)
    if kind == "social_reconcile":
        return _resolve_social_reconcile(context, p, pending, option_id,
                                         rng)
    if kind == "job_offer":
        options = [o["id"] for o in pending.get("options", [])]
        _check(option_id in options, "invalid_input", "unknown option")
        if option_id == "walk_away":
            return _result(events=[_event("work", "I walked away.", p)])
        sampled = pending.get("sampled") or {}
        _check("success" in sampled, "invalid_input", "missing stored outcome")
        before_happy = p.happiness
        p.change_happiness(sampled.get("happiness_delta", 0))
        changes = {"happiness": p.happiness - before_happy}
        if sampled["success"]:
            p.get_job(sampled["salary"])
            return _result(events=[_event(
                "work", "I got the job!", p, changes)])
        return _result(events=[_event(
            "work", "I didn't get an interview.", p, changes)])
    if kind == "retirement_offer":
        return resolve_retirement_choice(p, pending, option_id, rng)
    if kind == "university_application":
        return resolve_university_application(p, pending, option_id, rng)
    if kind == "university_funding":
        return resolve_university_funding(p, pending, option_id, rng)
    if kind == "argument":
        return resolve_argument(p, pending, option_id, rng)
    if kind == "pregnancy":
        return resolve_pregnancy(p, pending, option_id, rng)
    if kind == "wedding_plan":
        return resolve_wedding_plan(p, pending, option_id, rng)
    if kind == "date_offer":
        return resolve_date_offer(p, pending, option_id, rng)
    if kind == "doctor_visit":
        return resolve_doctor_visit(p, pending, option_id, rng)
    if kind == "witch_doctor":
        return resolve_witch_doctor(p, pending, option_id, rng)
    if kind == "book_choice":
        return resolve_book_choice(p, pending, option_id, rng)
    if kind == "plastic_surgery":
        return resolve_plastic_surgery(p, pending, option_id, rng)
    if kind == "adoption_offer":
        return resolve_adoption_offer(p, pending, option_id, rng)
    if kind == "adoption_rename":
        return resolve_adoption_rename(p, pending, option_id, rng)
    raise RuleError("invalid_input", f"unknown pending decision: {kind!r}")


_PHASES = {"P5": yearly_work_phase, "P6": yearly_education_phase,
           "income": yearly_work_phase, "work_income": yearly_work_phase,
           "education": yearly_education_phase,
           "debt_service": debt_service_phase}


def advance_phase(context, phase_id, rng, turn_id="turn",
                  year_start_happiness=None):
    p = _player(context)
    fn = _PHASES.get(phase_id)
    _check(fn is not None, "invalid_input", f"unknown phase: {phase_id!r}")
    if fn is yearly_work_phase:
        return fn(p, turn_id, rng,
                  year_start_happiness=year_start_happiness)
    if fn is family_events_phase:
        snapshot = getattr(context, "turn_snapshot", None)
        return fn(p, turn_id, rng,
                  snapshot_ids=set(snapshot) if snapshot else None,
                  env=getattr(context, "_env", None))
    if fn is romance_events_phase:
        # needs the envelope-bound context (graph/policy reads), not the
        # bare player
        return fn(context, rng)
    return fn(p, turn_id, rng)


# ================================================================== M2b RULES
# Source: src/menus/main.py relationship branches and src/menus/activities.py.
# All choice outcomes are pre-sampled at offer creation; money moves only via
# money_entries; deaths inside rules return a terminal transition
# (finished_turn -> year_close) and A performs the actual death/archive.

from src.lifesim_lib.const import COMPLIMENTS, INSULTS, SPEND_TIME_PLACES

# main.py "Plan the wedding" venue table (legacy prices, C-owned rule data).
WEDDING_VENUES = {
    "golf course": 15300,
    "vineyard": 15300,
    "family member's house": 255,
    "courthouse": 51,
    "restaurant": 5100,
    "drive-thru wedding chapel": 255,
    "country club": 15300,
}


def _find_person(context, person_id):
    """Resolve a canonical person_id through the duck-typed context."""
    _check(isinstance(person_id, str), "invalid_input",
           "target_id must be a string")
    lookup = getattr(context, "people_by_id", None)
    if lookup is not None:
        person = lookup.get(person_id)
    else:
        finder = getattr(context, "find_person", None)
        if finder is not None:
            person = finder(person_id)
        else:
            # Plain-Player context: resolve within the player's graph.
            person = _Ctx(context).people_by_id.get(person_id)
    _check(person is not None, "not_found", "unknown target")
    return person


def _require_relation(player, relation):
    _check(relation in player.relations, "not_allowed",
           "that person is not in your relationships")


def _changes(before, after, keys):
    return {k: after[k] - before[k] for k in keys
            if after[k] != before[k]}


def _stat_snapshot(person, keys):
    return {k: getattr(person, k) for k in keys}


# ---- Row 3: Spend time -------------------------------------------------

def spend_time(player, relation, rng):
    """main.py 'Spend time': refusal below 15 rel; enjoyment formulas.
    Once per year per person (legacy re-try grants nothing; the extracted
    rule refuses explicitly — same policy as compliment)."""
    _require_relation(player, relation)
    _check(not relation.spent_time, "not_allowed",
           "you already spent time with them this year")
    _check(player.age >= 5, "not_allowed", "you are too young")
    _check(relation.age >= 5, "not_allowed",
           "they are too young to spend time with")
    if relation.relationship < 15:
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(-4)
        return _result(events=[_event(
            "relationship",
            f"Your {_rel_name(relation)} refused to see you.", player,
            _changes(before, _stat_snapshot(player, ("happiness",)),
                     ("happiness",)),
            )])
    enjoyment1 = max(rng.randint(0, 70), rng.randint(0, 70)) \
        + rng.randint(0, 30)
    if player.has_trait("CHEERFUL"):
        enjoyment1 = max(enjoyment1, rng.randint(0, 100))
    elif player.has_trait("GRUMPY"):
        enjoyment1 = min(enjoyment1, rng.randint(0, 100))
    enjoyment2 = round(rng.triangular(0, 100, relation.relationship))
    from src.people.classes.child import Child
    if isinstance(relation, Child):
        enjoyment1 += _round_stochastic(
            rng, (100 - enjoyment1) * max(0, 18 - relation.age)
            / rng.randint(36, 100))
        enjoyment2 += _round_stochastic(
            rng, (100 - enjoyment2) * max(0, 13 - relation.age)
            / rng.randint(26, 39))
    events = [_event(
        "relationship",
        f"I spent time with my {_rel_name(relation)} "
        f"{rng.choice(SPEND_TIME_PLACES)}.", player)]
    if not relation.spent_time:
        before_p = _stat_snapshot(player, ("happiness",))
        before_r = _stat_snapshot(relation, ("relationship",))
        player.change_happiness(_round_stochastic(rng, enjoyment1 / 12))
        relation.change_relationship(_round_stochastic(rng, enjoyment2 / 12))
        if player.has_trait("CHEERFUL"):
            player.change_happiness(3)
        relation.spent_time = True
        events[0]["changes"] = _changes(
            before_p, _stat_snapshot(player, ("happiness",)), ("happiness",))
        rel_delta = relation.relationship - before_r["relationship"]
        if rel_delta:
            events[0]["changes"]["relationship"] = rel_delta
            events[0]["person_ids"].append(_pid(relation))
    return _result(events=events)


def _rel_name(relation):
    try:
        return relation.name_accusative()
    except Exception:
        return relation.name


# ---- Row 4: Conversation (+ argument sub-choice) -----------------------

def sample_conversation(player, relation, rng):
    """main.py 'Have a conversation': refusal below 25; agreement roll;
    an argument (agreement < 15) yields a stored 3-way decision whose
    outcomes are sampled now."""
    _require_relation(player, relation)
    _check(player.age >= 3, "not_allowed", "you are too young")
    _check(relation.age >= 5, "not_allowed",
           "they are too young to have a conversation with")
    _check(relation.relationship >= 25, "refused",
           "Your %s isn't interested in having a conversation with you."
           % _rel_name(relation))
    agreement = rng.triangular(0, 100, 70)
    agreement += rng.randint(0, max(0, (relation.relationship - 50) // 3))
    from src.people.classes.sibling import Sibling
    if isinstance(relation, Sibling) and _one_in(rng, 2):
        agreement -= rng.randint(0, relation.petulance // 3)
    if player.age < 6:
        v = (6 - player.age) * 8
        agreement += rng.randint(v // 4, v)
    agreement = clamp(round(agreement), rng.randint(0, 10),
                      rng.randint(90, 100))
    result = _result(events=[_event(
        "relationship", "I had a conversation.", player,
        {"agreement": agreement})])
    if not relation.had_conversation:
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(8 if player.has_trait("CHEERFUL") else 4)
        relation.change_relationship(_round_stochastic(rng, agreement / 12))
        relation.had_conversation = True
        result["events"][0]["changes"]["happiness"] = (
            player.happiness - before["happiness"])
    if agreement < 15:
        result["pending_decision"] = {
            "kind": "argument",
            "title": "Argument",
            "text": "You and your %s got into an argument. What will you do?"
                    % _rel_name(relation),
            "options": [{"id": "apologize", "label": "Apologize"},
                        {"id": "disagree", "label": "Agree to disagree"},
                        {"id": "insult", "label": "Insult them"}],
            "sampled": {
                "apologize": {"karma": rng.randint(1, 3),
                              "happiness": -rng.randint(2, 4),
                              "relationship": rng.randint(2, 4)},
                "disagree": {"karma": 0, "happiness": 0, "relationship": 0},
                "insult": {"karma": -rng.randint(2, 6),
                           "relationship": -rng.randint(4, 7)},
            },
            "sampled_target_id": _pid(relation),
        }
    return result


def resolve_argument(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    fx = pending["sampled"][option_id]
    # Tolerant access: sample_conversation's "insult" outcome stores no
    # "happiness" key, and legacy/saved pendings may miss any of these —
    # a missing key is a zero delta, never a KeyError -> 500 (crash_id
    # 62a309a1e51b).
    events = []
    if fx.get("karma"):
        player.change_karma(fx["karma"])
    if fx.get("happiness"):
        player.change_happiness(fx["happiness"])
    target_id = pending.get("sampled_target_id")
    if fx.get("relationship") and target_id:
        target = _find_person(_Ctx(player), target_id)
        target.change_relationship(fx["relationship"])
    label = {"apologize": "I apologized.",
             "disagree": "I agreed to disagree.",
             "insult": "I insulted them."}[option_id]
    return _result(events=[_event("relationship", label, player)])


class _Ctx:
    """Minimal context wrapper so _find_person works inside resolves."""
    def __init__(self, player):
        self.player = player
        self.people_by_id = {}
        def walk(p, seen=None):
            if seen is None:
                seen = set()
            if id(p) in seen or p is None:
                return
            seen.add(id(p))
            if hasattr(p, "person_id"):
                self.people_by_id[p.person_id] = p
            for r in getattr(p, "relations", []) or []:
                walk(r, seen)
            for r in (getattr(p, "parents", None) or {}).values():
                walk(r, seen)
            for r in getattr(p, "children", []) or []:
                walk(r, seen)
            for attr in ("mother", "father", "partner"):
                walk(getattr(p, attr, None), seen)
        walk(player)


# ---- Row 5: Ask parents for money --------------------------------------

def ask_for_money(player, parent, rng):
    """main.py 'Ask for money': generosity gate, formula, 3-strike refusal."""
    from src.people.classes.parent import Parent
    _check(isinstance(parent, Parent), "not_allowed",
           "you can only ask your parents for money")
    _require_relation(player, parent)
    _check(player.age >= 6, "not_allowed", "you are too young")
    if parent.asked_for_money >= 3:
        before = _stat_snapshot(parent, ("relationship",))
        parent.change_relationship(-rng.randint(5, 10))
        return _result(events=[_event(
            "relationship",
            f"My {_rel_name(parent)} told me to stop asking for money.",
            parent, _changes(before,
                             _stat_snapshot(parent, ("relationship",)),
                             ("relationship",)))])
    money = []
    events = []
    if parent.asked_for_money == 0 and _x_in_y(rng, parent.generosity, 35):
        amount = 5 ** (parent.money / 22) * (parent.generosity / 100) ** 2 \
            * math.sqrt(player.age)
        amount = max(rng.randint(1, 5),
                     _round_stochastic(rng, amount * rng.uniform(0.6, 1.4)))
        money.append(_money("relationships", "ask_money", "gift", player,
                            "gift_received", amount,
                            f"Your {_rel_name(parent)} gave you money"))
        before = _stat_snapshot(parent, ("relationship",))
        parent.change_relationship(-rng.randint(0, 8))
        events.append(_event(
            "relationship",
            f"My {_rel_name(parent)} gave me ${amount}.", parent,
            _changes(before, _stat_snapshot(parent, ("relationship",)),
                     ("relationship",))))
    else:
        before = _stat_snapshot(parent, ("relationship",))
        parent.change_relationship(-rng.randint(4, 8))
        events.append(_event(
            "relationship",
            f"My {_rel_name(parent)} refused to give me any money.",
            parent, _changes(before,
                             _stat_snapshot(parent, ("relationship",)),
                             ("relationship",))))
    parent.asked_for_money += 1
    return _result(events=events, money_entries=money)


# ---- Row 6: Compliment --------------------------------------------------

def compliment(player, relation, rng):
    """main.py 'Compliment': appreciation rolls, return-compliment event.
    Once per year per person: legacy allows re-trying but grants nothing;
    the extracted rule refuses explicitly so the displayed enabled/reason
    matches dispatch (documented policy note in the M2 report)."""
    _require_relation(player, relation)
    _check(player.age >= 6, "not_allowed", "you are too young")
    _check(relation.age >= 5, "not_allowed",
           "they are too young to compliment")
    _check(not relation.was_complimented, "not_allowed",
           "you already complimented them this year")
    gen = lambda: rng.randint(0, 50) + rng.randint(0, 50)
    appreciation = gen()
    rel = relation.relationship
    if rel >= rng.randint(51, 100):
        appreciation = max(appreciation, gen())
        if rel >= rng.randint(75, 120):
            appreciation = max(appreciation, gen())
    elif rel <= rng.randint(0, 49):
        appreciation = min(appreciation, gen())
        if rel <= rng.randint(0, 25):
            appreciation = min(appreciation, gen())
    events = [_event("relationship",
                     f"I told my {_rel_name(relation)} that "
                     f"{relation.hes_shes()} "
                     f"{rng.choice(COMPLIMENTS)}.", player)]
    if not relation.was_complimented:
        before_p = _stat_snapshot(player, ("happiness", "karma"))
        before_r = _stat_snapshot(relation, ("relationship",))
        player.change_karma(rng.randint(0, 2))
        relation.change_relationship(_round_stochastic(rng, appreciation / 6))
        roll = rng.randint(1, 300)
        cmp_ = _round_stochastic(rng, appreciation * rel / 50)
        if roll <= cmp_:
            player.change_happiness(
                rng.randint(6, 10) - 3 * player.has_trait("GRUMPY"))
            if player.has_trait("CHEERFUL"):
                player.change_happiness(4)
            if roll <= min(15, cmp_ // 2):
                relation.change_relationship(rng.randint(25, 40))
        relation.was_complimented = True
        events[0]["changes"] = _changes(
            before_p, _stat_snapshot(player, ("happiness", "karma")),
            ("happiness", "karma"))
        rel_delta = relation.relationship - before_r["relationship"]
        if rel_delta:
            events[0]["changes"]["relationship"] = rel_delta
            events[0]["person_ids"].append(_pid(relation))
    return _result(events=events)


# ---- Row 7: Insult ------------------------------------------------------

def insult(player, relation, rng):
    """main.py 'Insult': rel/karma loss; counter-insult or attack branch."""
    _require_relation(player, relation)
    _check(player.age >= 6, "not_allowed", "you are too young")
    _check(relation.age >= 5, "not_allowed",
           "they are too young to insult")
    from src.people.classes.sibling import Sibling
    from src.people.classes.partner import Partner
    before_r = _stat_snapshot(relation, ("relationship",))
    relation.change_relationship(-rng.randint(4, 8))
    player.change_karma(-rng.randint(2, 4))
    events = [_event("relationship",
                     f"I called my {_rel_name(relation)} "
                     f"{rng.choice(INSULTS)}.", relation,
                     {"relationship": relation.relationship
                      - before_r["relationship"]})]
    if isinstance(relation, Sibling):
        attack_chance = 30 * (relation.petulance / 100) ** 1.5
    elif isinstance(relation, Partner):
        attack_chance = 45 * (relation.craziness / 100) ** 2
    else:
        attack_chance = 0
    chance = (50 * (relation.petulance / 100) ** 1.5
              if isinstance(relation, Sibling)
              else (100 - relation.relationship) / 4)
    if _x_in_y(rng, attack_chance, 100):
        damage = rng.randint(4, 10)
        before_p = _stat_snapshot(player, ("happiness", "health"))
        player.was_attacked(damage, can_die=False)
        relation.change_relationship(-rng.randint(4, 8))
        events.append(_event(
            "relationship", f"Your {_rel_name(relation)} attacked you!",
            player, _changes(before_p,
                             _stat_snapshot(player, ("happiness", "health")),
                             ("happiness", "health"))))
    elif _x_in_y(rng, chance, 100):
        before_p = _stat_snapshot(player, ("happiness",))
        player.change_happiness(-rng.randint(2, 6))
        events.append(_event(
            "relationship",
            f"Your {_rel_name(relation)} called you {rng.choice(INSULTS)}!",
            player, _changes(before_p,
                             _stat_snapshot(player, ("happiness",)),
                             ("happiness",))))
    return _result(events=events)


# ---- Row 8: Have a baby -------------------------------------------------

def sample_try_for_baby(player, rng):
    """main.py 'Have a baby': gates; fertility draw; a pregnancy yields a
    stored keep/abort decision. The partner-overrule draw u is sampled once
    and both branches compare against it (deterministic per choice)."""
    _guard_romance(player, player.partner)
    partner = player.partner
    _check(partner is not None, "not_allowed", "you have no partner")
    _check(partner in player.relations, "not_allowed",
           "that person is not in your relationships")
    already = partner.is_pregnant if player.gender == Gender.Male \
        else player.is_pregnant
    _check(not already, "not_allowed", "already pregnant")
    _check(partner.relationship >= rng.randint(45, 75),
           "refused", "Your partner doesn't want to have a baby with you.")
    _check(partner.years_together >= rng.randint(1, 2),
           "refused", "Your partner doesn't want to have a baby with you.")
    fertility = partner.fertility if player.gender == Gender.Male \
        else player.fertility
    if not _x_in_y(rng, fertility, 100):
        return _result(events=[_event(
            "family",
            "Your partner failed to get pregnant."
            if player.gender == Gender.Male else "You failed to get pregnant.",
            player)])
    u = rng.uniform(0, 100)
    base = 10 * (partner.craziness / 100) ** 2
    # legacy: partner-female halves the chance when you KEEP; partner-male
    # halves it when you ABORT
    chances = {"keep": base / 2 if partner.gender == Gender.Female else base,
               "abort": base if partner.gender == Gender.Female else base / 2}
    return _result(pending_decision={
        "kind": "pregnancy",
        "title": "Baby",
        "text": ("Your partner is pregnant with your baby!"
                 if player.gender == Gender.Male else
                 "You are pregnant!"),
        "options": [{"id": "keep", "label": "Keep the baby"},
                    {"id": "abort", "label": "Get an abortion"}],
        "sampled": {"overrule_u": u, "overrule_chance": chances},
    })


def resolve_pregnancy(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    partner = player.partner
    _check(partner is not None, "not_allowed", "you have no partner")
    # Recheck saved offers at resolve, including an overruled abort that
    # would continue pregnancy. No effects or RNG before protected gates.
    _guard_romance(player, partner)
    sampled = pending["sampled"]
    chances = sampled.get("overrule_chance") or {}
    _check(option_id in chances, "invalid_input",
           "no stored outcome for this option")
    overruled = sampled["overrule_u"] < chances[option_id]
    events = []
    is_pregnant = True
    if option_id == "keep":
        if overruled:
            is_pregnant = False
            before = _stat_snapshot(player, ("happiness",))
            player.change_happiness(-rng.randint(10, 15))
            events.append(_event(
                "family",
                "Your partner got an abortion anyway!"
                if partner.gender == Gender.Female else
                "Your partner forced you to get an abortion!", player,
                _changes(before, _stat_snapshot(player, ("happiness",)),
                         ("happiness",))))
    else:
        if overruled:
            before = _stat_snapshot(player, ("happiness",))
            player.change_happiness(-rng.randint(8, 15))
            events.append(_event(
                "family",
                "Your partner refused to get an abortion!"
                if partner.gender == Gender.Female else
                "Your partner forced you to keep the baby!", player,
                _changes(before, _stat_snapshot(player, ("happiness",)),
                         ("happiness",))))
        else:
            is_pregnant = False
            events.append(_event(
                "family",
                "I made my partner get an abortion!"
                if player.gender == Gender.Male else "I got an abortion.",
                player))
    if is_pregnant:
        if player.gender == Gender.Male:
            partner.is_pregnant = True
        else:
            player.is_pregnant = True
            player._recent_child_father = partner
        events.append(_event("family", "The pregnancy continues.", player))
    return _result(events=events)


# ---- Rows 9-14: partner lifecycle ---------------------------------------

def break_up(player):
    """main.py 'Break up' (confirm is a UI concern)."""
    _check(player.partner is not None, "not_allowed", "you have no partner")
    _check(player.partner.status < 2, "not_allowed",
           "you are married; use divorce")
    name = player.partner.name_accusative()
    player.lose_partner()
    return _result(events=[_event(
        "relationship", f"I broke up with {name}.", player)])


def propose(player, rng):
    """main.py 'Propose': years/craziness, one-shot, relationship gate."""
    _guard_romance(player, player.partner)
    partner = player.partner
    _check(partner is not None, "not_allowed", "you have no partner")
    _check(partner.status == 0, "not_allowed",
           "you are already engaged or married")
    if (partner.years_together >= rng.randint(3, 8 - partner.craziness // 20)
            and not partner.was_proposed_to
            and partner.relationship
            >= rng.randint(50, 60) + rng.randint(0, 40)):
        partner.status = 1
        before = _stat_snapshot(partner, ("relationship",))
        partner.change_relationship(rng.randint(20, 50))
        return _result(events=[_event(
            "relationship",
            f"Your {partner.name_accusative()} accepted your proposal!",
            partner, _changes(before,
                              _stat_snapshot(partner, ("relationship",)),
                              ("relationship",)))])
    if not partner.was_proposed_to:
        before_p = _stat_snapshot(player, ("happiness",))
        before_r = _stat_snapshot(partner, ("relationship",))
        player.change_happiness(-rng.randint(3, 8))
        partner.change_relationship(-rng.randint(4, 9))
        partner.was_proposed_to = True
        return _result(events=[_event(
            "relationship",
            f"Your {partner.name_accusative()} rejected your proposal.",
            partner,
            {**_changes(before_p, _stat_snapshot(player, ("happiness",)),
                        ("happiness",)),
             "relationship": partner.relationship
             - before_r["relationship"]})])
    return _result(events=[_event(
        "relationship",
        f"Your {partner.name_accusative()} rejected your proposal.",
        partner)])


def call_off_engagement(player):
    """main.py 'Call off the engagement'."""
    partner = player.partner
    _check(partner is not None and partner.status == 1, "not_allowed",
           "you are not engaged")
    name = partner.name_accusative()
    partner.status = 0
    before = _stat_snapshot(partner, ("relationship",))
    partner.change_relationship(-15)
    return _result(events=[_event(
        "relationship",
        f"I called off my engagement with {name}.", partner,
        _changes(before, _stat_snapshot(partner, ("relationship",)),
                 ("relationship",)))])


def sample_wedding_plan(player, rng):
    """main.py 'Plan the wedding': 4 sampled venues; per-venue sub-choice
    do/edit/cancel is modeled as options on the stored decision."""
    _guard_romance(player, player.partner)
    partner = player.partner
    _check(partner is not None and partner.status == 1, "not_allowed",
           "you are not engaged")
    venues = rng.sample(list(WEDDING_VENUES), 4)
    return _result(pending_decision={
        "kind": "wedding_plan",
        "title": "Wedding",
        "text": "Choose a location:",
        "options": [{"id": f"venue:{v}",
                     "label": f"{v} (${WEDDING_VENUES[v]:,})",
                     "enabled": player.money >= WEDDING_VENUES[v],
                     "reason": None
                     if player.money >= WEDDING_VENUES[v] else
                     f"this venue costs ${WEDDING_VENUES[v]:,} and you have "
                     f"${player.money:,}",
                     "known_costs": [{"label": v,
                                      "amount": WEDDING_VENUES[v]}]}
                    for v in venues] + [{"id": "cancel", "label": "Cancel"}],
        "sampled": {"venues": venues},
    })


def resolve_wedding_plan(player, pending, option_id, rng):
    _guard_romance(player, player.partner)
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    partner = player.partner
    if option_id == "cancel":
        return _result(events=[_event("relationship", "I cancelled the "
                                      "wedding plans.", player)])
    venue = option_id.split(":", 1)[1]
    price = WEDDING_VENUES[venue]
    _check(player.money >= price, "not_allowed",
           f"this wedding plan costs ${price:,} and you have ${player.money:,}")
    money = [_money("relationships", "wedding", "cost", player, "wedding",
                    -price, f"Married at a {venue}")]
    before_p = _stat_snapshot(player, ("happiness",))
    before_r = _stat_snapshot(partner, ("relationship",))
    player.change_happiness(rng.randint(10, 16))
    partner.change_relationship(rng.randint(30, 50))
    partner.status = 2
    partner.last_renew_vows = player.age
    changes = _changes(before_p, _stat_snapshot(player, ("happiness",)),
                       ("happiness",))
    changes["relationship"] = partner.relationship - before_r["relationship"]
    return _result(events=[_event(
        "relationship",
        f"I married {partner.name} at a {venue}.", partner, changes)],
        money_entries=money)


def divorce_partner(player, rng):
    """main.py 'Divorce': 40-60% settlement via money_entries; the terminal
    Player.divorce keeps the legacy mutation for the terminal path."""
    partner = player.partner
    _check(partner is not None and partner.status == 2, "not_allowed",
           "you are not married")
    amount = round(player.money * rng.uniform(0.4, 0.6))
    money = []
    events = []
    if amount > 0:
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(-rng.randint(10, 15))
        money.append(_money("relationships", "divorce", "settlement", player,
                            "transfer", -amount,
                            f"Divorce settlement paid to {partner.name}"))
        events.append(_event(
            "relationship",
            f"The judge ordered you to pay {partner.name} ${amount} to "
            f"settle your divorce.", player,
            _changes(before, _stat_snapshot(player, ("happiness",)),
                     ("happiness",))))
    player.lose_partner()
    events.append(_event("relationship",
                         f"You divorced {partner.name_accusative()}.",
                         player))
    return _result(events=events, money_entries=money)


def renew_vows(player, rng):
    """main.py 'Renew Vows': 10-year spacing, once, relationship gate."""
    _guard_romance(player, player.partner)
    partner = player.partner
    _check(partner is not None and partner.status == 2, "not_allowed",
           "you are not married")
    _check(not partner.asked_renew_vows, "not_allowed",
           "Your partner doesn't want to renew your wedding vows.")
    _check(player.age - partner.last_renew_vows >= 10, "not_allowed",
           "Your partner doesn't want to renew your wedding vows.")
    _check(partner.relationship >= rng.randint(40, 70), "refused",
           "Your partner doesn't want to renew your wedding vows.")
    before_r = _stat_snapshot(partner, ("relationship",))
    before_p = _stat_snapshot(player, ("happiness",))
    partner.change_relationship(rng.randint(15, 20))
    player.change_happiness(rng.randint(10, 16))
    partner.last_renew_vows = player.age
    return _result(events=[_event(
        "relationship",
        f"You and {partner.name_accusative()} renewed your wedding vows.",
        partner,
        {"relationship": partner.relationship - before_r["relationship"],
         "happiness": player.happiness - before_p["happiness"]})])


# ============================================================ M2b ACTIVITIES
# Source: src/menus/activities.py. Costs become money_entries; deaths inside
# a rule return finished_turn with continuation year_close (A performs death).

from src.lifesim_lib.const import MUSIC_ARTISTS, BOOKS
from src.lifesim_lib.lifesim_lib import random_name, random_last_name
from src.people.classes.child import Child


# ---- Row 25: Play with toys --------------------------------------------

def play_toys(player, rng):
    """activities.py 'Play with your toys' (ages 3-12), once per year."""
    _check(3 <= player.age < 13, "not_allowed",
           "toys are for ages 3 to 12")
    _check(not player.played, "not_allowed",
           "you already played with your toys this year")
    if player.is_depressed():
        happy_gain = rng.randint(0, 6)
        if player.has_trait("CHEERFUL"):
            happy_gain += 2
    else:
        happy_gain = rng.randint(5, 10)
        if player.has_trait("CHEERFUL"):
            happy_gain += 5
    events = []
    if not player.played:
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(happy_gain)
        player.played = True
        events.append(_event("activity", "I played with my toys.", player,
                             _changes(before, _stat_snapshot(
                                 player, ("happiness",)), ("happiness",))))
    else:
        events.append(_event("activity", "I played with my toys.",
                             player))
    return _result(events=events)


# ---- Row 26: Arts and crafts --------------------------------------------

def arts_and_crafts(player, rng):
    """activities.py 'Arts and Crafts' (age 5+), once per year."""
    _check(player.age >= 5, "not_allowed", "you are too young")
    _check(not player.did_arts_and_crafts, "not_allowed",
           "you already did arts and crafts this year")
    events = []
    if player.age >= rng.randint(5, 10) and _one_in(rng, 10):
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(-rng.randint(2, 4))
        events.append(_event(
            "activity", "You couldn't think of anything creative to do.",
            player, _changes(before, _stat_snapshot(player, ("happiness",)),
                             ("happiness",))))
    elif not player.did_arts_and_crafts:
        before = _stat_snapshot(player, ("happiness", "smarts"))
        player.change_happiness(rng.randint(2, 5))
        player.change_smarts(rng.randint(1, 2))
        if player.has_trait("CHEERFUL"):
            player.change_happiness(3)
        if player.has_trait("NERD"):
            player.change_smarts(rng.randint(0, 2))
        events.append(_event("activity", "I did arts and crafts.", player,
                             _changes(before, _stat_snapshot(
                                 player, ("happiness", "smarts")),
                                 ("happiness", "smarts"))))
    else:
        events.append(_event("activity", "I did arts and crafts.", player))
    player.did_arts_and_crafts = True
    return _result(events=events)


# ---- Row 27: Listen to music --------------------------------------------

def listen_to_music(player, rng):
    """activities.py 'Listen to music' (age 12+), once per year."""
    _check(player.age >= 12, "not_allowed", "you are too young")
    _check(not player.listened_to_music, "not_allowed",
           "you already listened to music this year")
    if not player.listened_to_music:
        before = _stat_snapshot(player, ("happiness", "health", "smarts"))
        stress0 = player.stress
        player.change_happiness(
            rng.randint(4, 8) + 3 * player.has_trait("CHEERFUL"))
        player.change_health(rng.randint(0, 2))
        player.change_stress(-rng.randint(1, 7))
        player.change_smarts(rng.randint(0, 1 + player.has_trait("NERD")))
        player.listened_to_music = True
        changes = _changes(before, _stat_snapshot(
            player, ("happiness", "health", "smarts")),
            ("happiness", "health", "smarts"))
        if player.stress != stress0:
            changes["stress"] = player.stress - stress0
        return _result(events=[_event("activity",
                                      "You listened to some "
                                      f"{rng.choice(['pop music', 'rock music', 'hip-hop', 'latin music'])}.",
                                      player, changes)])
    return _result(events=[_event("activity", "I listened to some music.",
                                  player)])


# ---- Row 28: Find a Partner ----------------------------------------------

def sample_find_partner(player, rng):
    """activities.py 'Find a Partner': the match and the compatibility
    outcome are sampled now; date_options is consumed at offer time."""
    _guard_romance(player)
    _check(player.age >= 18, "not_allowed", "you are too young")
    _check(player.marital_status == 0, "not_allowed",
           "you are already in a relationship")
    _check(player.date_options > 0, "not_allowed",
           "you are unable to find anyone to ask on a date")
    partner = player.generate_partner()
    compatible = partner.compatibility_check(player)
    player.date_options -= 1
    return _result(pending_decision={
        "kind": "date_offer",
        "title": "A date?",
        "text": f"You met a {'male' if partner.gender == Gender.Male else 'female'} named {partner.name}.",
        "options": [{"id": "ask_out", "label": "Ask them out"},
                    {"id": "decline", "label": "Not my type"}],
        "sampled": {"compatible": compatible},
        "sampled_partner_id": _pid(partner),
        "sampled_partner": partner,
    })


def resolve_date_offer(player, pending, option_id, rng):
    _guard_romance(player, pending.get("sampled_partner"))
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    partner = pending.get("sampled_partner")
    _check(partner is not None, "invalid_input", "missing sampled partner")
    if option_id == "decline":
        return _result(events=[_event("relationship", "I walked away.",
                                      player)])
    if pending["sampled"]["compatible"]:
        before = _stat_snapshot(player, ("happiness",))
        player.change_happiness(rng.randint(15, 20))
        player.partner = partner
        player.relations.append(partner)
        return _result(events=[_event(
            "relationship", f"You are now dating {partner.name}.", player,
            _changes(before, _stat_snapshot(player, ("happiness",)),
                     ("happiness",)))])
    before = _stat_snapshot(player, ("happiness",))
    player.change_happiness(-rng.randint(2, 4))
    return _result(events=[_event(
        "relationship", f"{partner.name} rejected you.", player,
        _changes(before, _stat_snapshot(player, ("happiness",)),
                 ("happiness",)))])


# ---- Row 29: Doctor ------------------------------------------------------

DOCTOR_CURE_TABLE = ("Depression", "High Blood Pressure", "Common Cold",
                     "Flu", "Cancer")


def sample_doctor_visit(player, rng):
    """activities.py 'Doctor': $100 fee at 18+; one stored choice lists the
    illnesses with each treatment outcome pre-sampled (legacy cure rolls)."""
    _check(player.age >= 4, "not_allowed", "you are too young")
    fee = 100 if player.age >= 18 else 0
    illnesses = [str(i) for i in player.illnesses]
    outcomes, gains = {}, {}
    for illness in illnesses:
        if illness == "Depression":
            outcomes[illness] = (_one_in(rng, 4)
                                 and player.happiness >= rng.randint(20, 35))
            gains[illness] = (rng.randint(4, 8), None) if outcomes[illness] \
                else (rng.randint(3, 5), rng.randint(3, 5))
        elif illness == "High Blood Pressure":
            outcomes[illness] = (player.stress < rng.randint(50, 80)
                                 and _one_in(rng, 3))
            gains[illness] = ((rng.randint(4, 8), rng.randint(3, 6))
                              if outcomes[illness]
                              else (rng.randint(3, 5), rng.randint(3, 5)))
        elif illness == "Common Cold":
            outcomes[illness] = True
            gains[illness] = (rng.randint(4, 6), rng.randint(4, 7))
        elif illness == "Flu":
            outcomes[illness] = True
            gains[illness] = (rng.randint(5, 6), rng.randint(4, 8))
        elif illness == "Cancer":
            outcomes[illness] = (_one_in(rng, 20)
                                 and rng.randint(1, 100) <= player.health)
            gains[illness] = ((rng.randint(30, 50), rng.randint(20, 40))
                              if outcomes[illness]
                              else (rng.randint(5, 9), rng.randint(3, 7)))
        else:
            outcomes[illness] = False
            gains[illness] = (rng.randint(3, 5), rng.randint(3, 5))
    options = [{"id": "back", "label": "Back"}] + [
        {"id": f"treat:{name}",
         "label": f"Treat {name}",
         "enabled": not fee or player.money >= fee,
         "reason": None if (not fee or player.money >= fee) else
                   f"the consultation costs ${fee} and you have "
                   f"${player.money:,}",
         "known_costs": ([{"label": "Consultation fee", "amount": fee}]
                         if fee else [])}
        for name in illnesses]
    return _result(pending_decision={
        "kind": "doctor_visit",
        "title": "Doctor",
        "text": ("The doctor lists your illnesses."
                 if illnesses else
                 "The doctor found no illnesses."),
        "options": options,
        "sampled": {"fee": fee, "outcomes": outcomes, "gains": gains},
    })


def resolve_doctor_visit(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "back":
        return _result(events=[_event("health", "I left the doctor.", player)])
    illness = option_id.split(":", 1)[1]
    fee = pending["sampled"]["fee"]
    if fee:
        _check(player.money >= fee, "not_allowed",
               f"the consultation costs ${fee} and you have ${player.money}")
    money = [_money("health", "doctor", "fee", player, "medical", -fee,
                    "Doctor consultation and treatment")] if fee else []
    cured = pending["sampled"]["outcomes"].get(illness, False)
    events = []
    before = _stat_snapshot(player, ("health", "happiness"))
    if cured:
        health_gain, happy_gain = pending["sampled"]["gains"].get(
            illness, (3, 3))
        player.change_health(health_gain)
        if happy_gain:
            player.change_happiness(happy_gain)
        if illness == "Depression":
            player.change_happiness((100 - player.happiness) // 2)
        player.remove_illness(illness)
        events.append(_event(
            "health",
            f"I'm no longer suffering from the {str(illness).lower()}.",
            player,
            _changes(before, _stat_snapshot(player, ("health", "happiness")),
                     ("health", "happiness"))))
    else:
        health_gain, happy_gain = pending["sampled"]["gains"].get(
            illness, (3, 3))
        player.change_health(health_gain)
        player.change_happiness(happy_gain)
        events.append(_event(
            "health",
            f"I'm still suffering from the {str(illness).lower()}.", player,
            _changes(before, _stat_snapshot(player, ("health", "happiness")),
                     ("health", "happiness"))))
    return _result(events=events, money_entries=money)


# ---- Row 30: Witch doctor -----------------------------------------------

def sample_witch_doctor(player, rng):
    """activities.py 'Witch Doctor': fee and outcome sampled now. A lethal
    outcome resolves as a terminal transition (A performs the death)."""
    _check(player.age >= 18, "not_allowed", "you are too young")
    fee = rng.randint(50, 100)
    # Gate on the $50 minimum (what action_specs advertises); the drawn fee
    # still gates the pending's "take" option and resolve re-checks.
    _check(player.money >= 50, "not_allowed",
           f"the treatment costs at least $50 and you have ${player.money:,}")
    health_mod = player.witch_doctor_health + rng.gauss(0, 2)
    if player.health >= 60:
        health_mod -= (player.health - 60) / 10
    if not player.illnesses:
        health_mod -= abs(rng.gauss(0, 5))
    health_mod = _round_stochastic(rng, health_mod)
    wd_delta = rng.gauss(-1.5, 1)
    cure = None
    if health_mod > 0 and player.illnesses \
            and _x_in_y(rng, health_mod, 200):
        cure = rng.choice(list(player.illnesses))
    new_health = clamp(player.health + health_mod, 0, 100)
    return _result(pending_decision={
        "kind": "witch_doctor",
        "title": "Witch Doctor",
        "text": f"The witch doctor offers a \"special\" treatment. Cost: {fee}",
        "options": [{"id": "take", "label": "Take it",
                     "enabled": player.money >= fee,
                     "reason": None if player.money >= fee else
                               f"the treatment costs ${fee} and you have "
                               f"${player.money:,}"},
                    {"id": "refuse", "label": "Refuse"}],
        "sampled": {"fee": fee, "health_mod": health_mod,
                    "witch_doctor_delta": wd_delta, "cure": cure,
                    "fatal": new_health <= 0},
    })


def resolve_witch_doctor(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "refuse":
        return _result(events=[_event("health", "I refused the treatment.",
                                      player)])
    sampled = pending["sampled"]
    _check(player.money >= sampled["fee"], "not_allowed",
           f"the treatment costs ${sampled['fee']} and you have ${player.money}")
    money = [_money("health", "witch_doctor", "fee", player, "medical",
                    -sampled["fee"], "Witch doctor treatment")]
    events = []
    player.witch_doctor_health += sampled["witch_doctor_delta"]
    before = _stat_snapshot(player, ("health", "happiness"))
    player.change_health(sampled["health_mod"])
    player.change_happiness(sampled["health_mod"])
    events.append(_event("health", "I took the witch doctor's treatments.",
                         player, _changes(
                             before, _stat_snapshot(
                                 player, ("health", "happiness")),
                             ("health", "happiness"))))
    if sampled["cure"]:
        player.remove_illness(sampled["cure"])
        events.append(_event(
            "health",
            f"I'm no longer suffering from the "
            f"{str(sampled['cure']).lower()}.",
            player))
    if sampled["fatal"]:
        events.append(_event(
            "death", "You died after taking a witch doctor's treatments.",
            player))
        return _result(events=events, money_entries=money,
                       finished_turn=True,
                       continuation={"phase_id": "year_close",
                                     "item_cursor": 0})
    return _result(events=events, money_entries=money)


# ---- Rows 31-33: Mind & Body ---------------------------------------------

def meditate(player, rng):
    """activities.py 'Meditate' (age 12+), once per year."""
    _check(player.age >= 12, "not_allowed", "you are too young")
    _check(not player.meditated, "not_allowed",
           "you already meditated this year")
    before = _stat_snapshot(player, ("happiness", "health", "karma"))
    stress0 = player.stress
    player.change_health(rng.randint(2, 4))
    player.change_happiness(rng.randint(3, 5))
    player.change_karma(rng.randint(1, 3))
    player.change_stress(-rng.randint(3, 8))
    if player.has_trait("MEDITATOR"):
        player.change_stress(-4)
        player.change_happiness(2)
        player.change_health(rng.randint(1, 2))
    deeper = player.times_meditated == 0 or _one_in(rng, 20)
    if deeper:
        player.change_happiness(2)
        player.change_stress(-3)
        learn = None
        if player.times_meditated > 0 and _x_in_y(rng, 2, 5) \
                and not _x_in_y(rng, player.stress, 100):
            learn = "MEDITATOR"
        if learn:
            player.learn_trait(learn)
    if player.has_trait("CHEERFUL"):
        player.change_happiness(4)
    player.meditated = True
    player.times_meditated += 1
    changes = _changes(before, _stat_snapshot(
        player, ("happiness", "health", "karma")),
        ("happiness", "health", "karma"))
    if player.stress != stress0:
        changes["stress"] = player.stress - stress0
    return _result(events=[_event("activity", "I practiced meditation.",
                                  player, changes)])


def gym(player, rng):
    """activities.py 'Gym' (age 12+, health 10+), once per year."""
    _check(player.age >= 12, "not_allowed", "you are too young")
    _check(player.health >= 10, "not_allowed",
           "your health is too weak to visit the gym")
    _check(not player.worked_out, "not_allowed",
           "you already worked out this year")
    enjoyment = rng.randint(35, 80)
    if rng.randint(1, 3) == 1:
        enjoyment += rng.randint(10, 20)
    before = _stat_snapshot(player, ("happiness", "health", "looks"))
    player.change_happiness(_round_stochastic(rng, enjoyment / 12))
    if player.has_trait("CHEERFUL"):
        player.change_happiness(3)
    player.change_health(rng.randint(3, 6))
    if player.looks < rng.randint(1, 100):
        player.change_looks(rng.randint(2, 4))
    player.worked_out = True
    return _result(events=[_event("activity", "I worked out at the gym.",
                                  player, _changes(
                                      before, _stat_snapshot(
                                          player, ("happiness", "health",
                                                   "looks")),
                                      ("happiness", "health", "looks")))])


def library(player, rng):
    """activities.py 'Library' (age 12+), once per year; NERD/BOOK_LOVER
    trait learning stays a live roll inside the action (legacy order)."""
    _check(player.age >= 12, "not_allowed", "you are too young")
    _check(not player.visited_library, "not_allowed",
           "you already went to the library this year")
    enjoyment = rng.randint(15, 65)
    if player.has_trait("CHEERFUL"):
        enjoyment = max(enjoyment, rng.randint(15, 65))
    elif player.has_trait("GRUMPY"):
        enjoyment = min(enjoyment, rng.randint(15, 65))
    if player.has_trait("GENIUS"):
        enjoyment += rng.randint(5, 20)
    elif player.has_trait("NERD"):
        enjoyment += rng.randint(0, 15)
    if player.has_trait("BOOK_LOVER"):
        enjoyment = max(enjoyment, rng.randint(35, 100))
    before = _stat_snapshot(player, ("happiness", "smarts"))
    happy_gain = enjoyment / 15
    if player.has_trait("BOOK_LOVER"):
        happy_gain *= 1.5
        happy_gain += 2
    player.change_happiness(_round_stochastic(rng, happy_gain))
    if player.has_trait("CHEERFUL"):
        player.change_happiness(3)
    player.change_smarts(rng.randint(2, 5))
    if player.has_trait("GENIUS"):
        player.change_smarts(5)
    elif player.has_trait("NERD"):
        player.change_smarts(3)
    player.times_visited_library += 1
    if _one_in(rng, 48) and rng.random() < 0.95 ** player.times_visited_library:
        if not player.has_trait("NERD") and _x_in_y(rng, player.smarts, 2000):
            player.learn_trait("NERD")
        else:
            player.learn_trait("BOOK_LOVER")
    player.visited_library = True
    return _result(events=[_event("activity", "I went to the library.",
                                  player, _changes(
                                      before, _stat_snapshot(
                                          player, ("happiness", "smarts")),
                                      ("happiness", "smarts")))])


# ---- Row 34: Read a Book (collapsed per Claude) --------------------------

def sample_read_book(player, rng):
    """activities.py 'Read a Book' collapsed to one action (Claude-approved):
    5 sampled age-eligible books; per-book outcome pre-sampled."""
    available = [b for b in BOOKS if player.age >= b[3]]
    _check(player.age >= 12, "not_allowed", "you are too young")
    _check(available, "not_allowed", "no books available for your age")
    selection = rng.sample(available, min(len(available), 5))
    per_book = {}
    for book in selection:
        title = book[0]
        happy_amount = book[4]
        if player.has_trait("BOOK_LOVER"):
            happy_amount = (math.ceil(min(happy_amount * 1.5,
                                          (100 + happy_amount) / 2))
                            if happy_amount > 0
                            else -(abs(happy_amount) // 2))
        enjoyment = rng.randint(25, 50) + rng.randint(0, 25)
        if happy_amount > 0:
            r = (happy_amount / 100) ** 0.7
            enjoyment = _round_stochastic(rng, enjoyment
                                          + (100 - enjoyment) * r)
        learn = []
        if book[2] > rng.randint(48, 150) \
                and _x_in_y(rng, math.sqrt(book[5]), 100):
            learn.append("NERD")
        if _x_in_y(rng, math.sqrt(max(0, happy_amount)), 100):
            learn.append("BOOK_LOVER")
        h_amount = math.ceil(rng.uniform(0.8, 1) * happy_amount
                             * (1 - player.happiness / 100))
        s_amount = math.ceil(rng.uniform(0.8, 1) * book[5]
                             * (1 - player.smarts / 100))
        if player.has_trait("CHEERFUL"):
            h_amount += max(4, h_amount // 3)
        stress_relief = 0
        if happy_amount > 0:
            stress_relief = -_round_stochastic(
                rng, rng.uniform(0, math.sqrt(happy_amount))
                * (min(player.stress / 70, 1)) ** 2)
        per_book[title] = {"enjoyment": enjoyment, "learn": learn,
                           "h_amount": h_amount, "s_amount": s_amount,
                           "stress_relief": stress_relief}
    return _result(pending_decision={
        "kind": "book_choice",
        "title": "Read a Book",
        "text": "Which book would you like to read?",
        "options": [{"id": f"book:{b[0]}", "label": b[0]} for b in selection]
                   + [{"id": "back", "label": "Back"}],
        "sampled": {"per_book": per_book},
    })


def resolve_book_choice(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "back":
        return _result(events=[_event("activity", "I put the book back.",
                                      player)])
    title = option_id.split(":", 1)[1]
    per_book = (pending.get("sampled") or {}).get("per_book") or {}
    fx = per_book.get(title)
    _check(fx is not None, "invalid_input", "unknown book outcome")
    before = _stat_snapshot(player, ("happiness", "smarts"))
    stress0 = player.stress
    player.change_happiness(fx.get("h_amount", 0))
    player.change_smarts(fx.get("s_amount", 0))
    if fx.get("stress_relief"):
        player.change_stress(fx["stress_relief"])
    for trait in fx.get("learn") or []:
        player.learn_trait(trait)
    changes = _changes(before, _stat_snapshot(player, ("happiness", "smarts")),
                       ("happiness", "smarts"))
    if player.stress != stress0:
        changes["stress"] = player.stress - stress0
    return _result(events=[_event(
        "activity", f'You read all of "{title}".', player, changes)])


# ---- Row 35: Plastic Surgery ---------------------------------------------

def sample_plastic_surgery(player, rng):
    """activities.py 'Plastic Surgery': $25000, 6-year spacing; per-surgeon
    outcome (botched vs results) sampled now."""
    _check(player.age >= 18, "not_allowed", "you are too young")
    _check(player.age - player.last_plastic_surgery >= 6, "not_allowed",
           "please wait a while before getting another plastic surgery")
    _check(player.money >= 25000, "not_allowed",
           f"plastic surgery costs $25,000 and you have ${player.money:,}")
    per_surgeon = []
    for name, reputation in player.plastic_surgeons:
        botched = _one_in(rng, 5) and not _x_in_y(rng, reputation, 100)
        if botched:
            d = 100 - reputation
            damage = rng.randint(6, 12) + rng.randint(d // 4, d * 3 // 4)
            fatal = (reputation < 40)  # health loss value; fatality at resolve
            per_surgeon.append({"botched": True,
                                "value": _round_stochastic(rng, damage / 2),
                                "fatal": fatal})
        else:
            rolls = [rng.randint(20, 100) for _ in range(rng.randint(2, 3))]
            results = min(rolls, key=lambda v: abs(v - reputation))
            rep_gain, rep_cap = 0, 0
            if results > reputation:
                if _x_in_y(rng, results - reputation, 80):
                    rep_cap = rng.randint(50, 100)
                    if reputation < rep_cap:
                        rep_gain = rng.randint(2, 6)
            per_surgeon.append({"botched": False,
                                "value": _round_stochastic(rng, results / 2),
                                "reputation": reputation,
                                "rep_gain": rep_gain, "rep_cap": rep_cap})
    return _result(pending_decision={
        "kind": "plastic_surgery",
        "title": "Plastic Surgery",
        "text": "Which plastic surgeon would you like to visit? (Cost: $25000)",
        "options": [{"id": f"surgeon:{i}",
                     "label": f"Dr. {player.plastic_surgeons[i][0]}",
                     "enabled": player.money >= 25000,
                     "reason": None if player.money >= 25000 else
                               f"plastic surgery costs $25,000 and you have "
                               f"${player.money:,}",
                     "known_costs": [{"label": "Plastic surgery",
                                      "amount": 25000}]}
                    for i in range(len(player.plastic_surgeons))]
                   + [{"id": "cancel", "label": "Cancel"}],
        "sampled": {"per_surgeon": per_surgeon},
    })


def resolve_plastic_surgery(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "cancel":
        return _result(events=[_event("health", "I decided against "
                                      "plastic surgery.", player)])
    raw_idx = option_id.split(":", 1)[1]
    _check(raw_idx.isdigit(), "invalid_input", "unknown surgeon")
    idx = int(raw_idx)
    per_surgeon = (pending.get("sampled") or {}).get("per_surgeon") or []
    _check(0 <= idx < len(per_surgeon), "invalid_input", "unknown surgeon")
    sampled = per_surgeon[idx]
    _check(player.money >= 25000, "not_allowed",
           f"plastic surgery costs $25,000 and you have ${player.money:,}")
    money = [_money("health", "plastic_surgery", "cost", player, "medical",
                    -25000, "Plastic surgery")]
    events = []
    if sampled["botched"]:
        before = _stat_snapshot(player, ("happiness", "health", "looks"))
        player.change_happiness(-sampled["value"])
        player.change_health(-sampled["value"])
        player.change_looks(-sampled["value"])
        events.append(_event(
            "health", "Your plastic surgery was botched!", player,
            _changes(before, _stat_snapshot(
                player, ("happiness", "health", "looks")),
                ("happiness", "health", "looks"))))
        if player.health <= 0:
            events.append(_event(
                "death", "You died after receiving a botched plastic "
                "surgery.", player))
            return _result(events=events, money_entries=money,
                           finished_turn=True,
                           continuation={"phase_id": "year_close",
                                         "item_cursor": 0})
    else:
        before = _stat_snapshot(player, ("happiness", "looks"))
        player.change_happiness(sampled["value"])
        player.change_looks(sampled["value"])
        if sampled["rep_gain"]:
            new_rep = player.plastic_surgeons[idx][1] + sampled["rep_gain"]
            player.plastic_surgeons[idx][1] = min(new_rep,
                                                  sampled["rep_cap"])
        events.append(_event(
            "health", "Your plastic surgery was successful.", player,
            _changes(before, _stat_snapshot(player, ("happiness", "looks")),
                     ("happiness", "looks"))))
    player.last_plastic_surgery = player.age
    return _result(events=events, money_entries=money)


# ---- Row 36: Adoption -----------------------------------------------------

def sample_adoption(player, rng):
    """activities.py 'Adoption': offer sampled now (child stats, age, cost);
    acceptance yields a rename decision (A's canonical Child hook)."""
    _check(21 <= player.age <= 70, "not_allowed",
           "adoption is available from age 21 to 70")
    _check(len(player.children) < 5, "not_allowed",
           "you already have enough children")
    gender = (Gender.Male if rng.uniform(0, 100) < 51.2 else Gender.Female)
    smarts = rng.randint(0, 50) + rng.randint(0, 50)
    looks = rng.randint(0, 50) + rng.randint(0, 50)
    age = rng.randint(1, 17)
    cost = rng.randint(10000, 30000)
    # Gate on the $10,000 minimum (what action_specs advertises); the drawn
    # cost still gates the pending's "adopt" option and resolve re-checks.
    _check(player.money >= 10000, "not_allowed",
           f"adoption costs at least $10,000 and you have ${player.money:,}")
    # legacy: the child starts with a random last name; the rename decision
    # offers to change it to match the player's.
    child = Child(random_name(gender), random_last_name(), gender, smarts,
                  looks, adopted=True)
    child.age = age
    return _result(pending_decision={
        "kind": "adoption_offer",
        "title": "Adoption",
        "text": f"You have an opportunity to adopt {child.name}, "
                f"a {age}-year-old {'boy' if gender == Gender.Male else 'girl'}.",
        "options": [{"id": "adopt", "label": "Adopt",
                     "enabled": player.money >= cost,
                     "reason": None if player.money >= cost else
                               f"adoption costs ${cost:,} and you have "
                               f"${player.money:,}",
                     "known_costs": [{"label": "Adoption cost",
                                      "amount": cost}]},
                    {"id": "decline", "label": "Decline"}],
        "sampled": {"cost": cost},
        "sampled_child_id": _pid(child),
        "sampled_child": child,
    })


def resolve_adoption_offer(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "decline":
        return _result(events=[_event("family", "I declined the "
                                      "adoption.", player)])
    child = pending.get("sampled_child")
    _check(child is not None, "invalid_input", "missing sampled child")
    sampled = pending.get("sampled") or {}
    cost = sampled.get("cost")
    _check(isinstance(cost, (int, float)) and not isinstance(cost, bool)
           and cost >= 0, "invalid_input", "missing adoption cost")
    cost = int(cost)
    _check(player.money >= cost, "not_allowed",
           f"adoption costs ${cost:,} and you have ${player.money:,}")
    money = [_money("family_events", "adoption", "cost", player, "other",
                    -cost, "Adoption fee")]
    child.happiness = rng.randint(40, 100)
    before = _stat_snapshot(player, ("happiness",))
    player.change_happiness(rng.randint(15, 30))
    child.set_parent(player)
    player.relations.append(child)
    player.children.append(child)
    return _result(events=[_event(
        "family", f"I adopted {child.name}.", player,
        _changes(before, _stat_snapshot(player, ("happiness",)),
                 ("happiness",)))],
        money_entries=money,
        pending_decision={
            "kind": "adoption_rename",
            "title": "Adoption",
            "text": f"Would you like to change {child.name}'s last name to "
                    f"match yours?",
            "options": [{"id": "rename", "label": "Yes"},
                        {"id": "keep_name", "label": "No"}],
            "sampled_child_id": _pid(child),
            "sampled_child": child,
        })


def resolve_adoption_rename(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    child = pending.get("sampled_child")
    _check(child is not None, "invalid_input", "missing sampled child")
    if option_id == "rename":
        child.lastname = player.lastname
        child.update_name()
    return _result(events=[_event(
        "family", f"{child.name} joined your family.", child)])


# Dispatch tables (defined after all rule functions).
_TARGET_ACTIONS = {
    "spend_time": spend_time,
    "conversation": sample_conversation,
    "compliment": compliment,
    "insult": insult,
}

_SELF_ACTIONS = {
    "try_for_baby": sample_try_for_baby,
    "break_up": lambda p, rng: break_up(p),
    "propose": propose,
    "call_off_engagement": lambda p, rng: call_off_engagement(p),
    "plan_wedding": sample_wedding_plan,
    "divorce": divorce_partner,
    "renew_vows": renew_vows,
    "play_toys": play_toys,
    "arts_and_crafts": arts_and_crafts,
    "listen_to_music": listen_to_music,
    "meditate": meditate,
    "gym": gym,
    "library": library,
    "read_book": sample_read_book,
}

_PARENT_ACTIONS = {
    "ask_for_money": ask_for_money,
}

_OFFER_ACTIONS = {
    "doctor": sample_doctor_visit,
    "witch_doctor": sample_witch_doctor,
    "plastic_surgery": sample_plastic_surgery,
    "adoption": sample_adoption,
}

# Partner lifecycle actions are unreachable from the legacy school menu
# (main.py shows the school menu instead of the partner menus), and the
# service never advertises them while enrolled — so dispatch refuses them
# too. Relationship upkeep (spend time etc.) stays available: the service
# projection offers parent spend_time at any age >= 5 (M1-frozen).
_SCHOOL_BLOCKED_ACTIONS = {
    "try_for_baby", "break_up", "propose", "call_off_engagement",
    "plan_wedding", "divorce", "renew_vows", "find_partner",
    "dating_app", "courtship_offer", "union_proposal",
    # M5: homes/cars/loans wait for adulthood (possessions stay
    # pocket-money legal for any age)
    "rent_home", "end_tenancy", "buy_home", "sell_home", "take_loan",
    "repay_loan", "buy_car", "sell_car", "insure_car",
}


# ===================================================== MORTALITY (phase 4)
# A detects deaths (death_check / sudden); C's sample_relation_death turns
# one death into: reason, inheritance money entry, happiness loss, the
# thanatophobia reaction, and a stored funeral decision. A owns the graph
# mutation (relations removal, partner/child clearing, archive).

from src.lifesim_lib.const import RELATION_SUDDEN_DEATH_REASONS
from src.people.classes.parent import Parent
from src.people.classes.sibling import Sibling
from src.people.classes.partner import Partner


def sample_relation_death(player, relation, rng, sudden=False):
    """Legacy Player.process_relation_death effects (player.py:374-425),
    death half only. A performs removal/archive after calling this."""
    if sudden:
        reasons = list(RELATION_SUDDEN_DEATH_REASONS)
        if relation.age >= 16:
            reasons.append("died after driving off a cliff while texting "
                           "and driving")
        reason = rng.choice(reasons)
        if _one_in(rng, 1000):
            reason = ("starved to death after playing this game for too "
                      "many days without stopping to eat")
    else:
        reason = "died of old age"
    events = [_event(
        "death",
        f"Your {relation.name_accusative() if hasattr(relation, 'name_accusative') else relation.name} "
        f"died at the age of {relation.age}. {relation.he_she().capitalize()} {reason}.",
        relation)]
    happy_remove = rng.randint(40, 55)
    if isinstance(relation, Sibling):
        happy_remove = rng.randint(25, 40)
    elif isinstance(relation, Partner):
        happy_remove = rng.randint(65, 100)
    elif isinstance(relation, Child):
        happy_remove = rng.randint(75, 100)
    before = _stat_snapshot(player, ("happiness", "stress"))
    player.change_happiness(-happy_remove)
    if player.has_trait("THANATOPHOBIA"):
        player.change_happiness(-rng.randint(30, 45))
        player.change_stress(rng.randint(5, 10))
        events.append(_event(
            "death", "You feel intense panic as the death of your loved "
            "one reminds you of how afraid you are of death.", player))
    changes = _changes(before, _stat_snapshot(player, ("happiness", "stress")),
                       ("happiness", "stress"))
    events[0]["changes"] = changes
    money = []
    inheritance = 0
    if isinstance(relation, Parent) and _x_in_y(rng, 70, 100) \
            and _x_in_y(rng, relation.generosity, 100):
        avg = 100000 * (relation.money / 100) ** 2
        lo = max(avg * relation.generosity / 200, 1)
        # _randexpo divides by (avg - lo): a broke parent's avg can be 0
        # (<= lo), which crashed with ZeroDivisionError or drew a negative
        # "inheritance". Clamp the mean above lo so the draw stays positive.
        avg = max(avg, lo + 1)
        inheritance = max(1, _round_stochastic(rng, _randexpo(rng, lo, avg)))
        money.append(_money("mortality",
                            f"inheritance:{_pid(relation)}", "transfer",
                            player, "inheritance", inheritance,
                            f"Inherited from {relation.name}"))
        player.change_happiness(
            _round_stochastic(rng, 1.5 * math.log10(inheritance)))
    pending = {
        "kind": "funeral",
        "title": "Funeral",
        "text": f"Would you like to attend {relation.name}'s funeral?",
        "options": [{"id": "attend", "label": "Attend the funeral"},
                    {"id": "skip", "label": "Don't attend"}],
        "sampled": {
            "attend": {"happiness": rng.randint(3, 5),
                       "karma": rng.randint(3, 5)},
            "skip": {"happiness": 0, "karma": -rng.randint(2, 5)},
        },
    }
    return _result(events=events, money_entries=money,
                   pending_decision=pending)


def resolve_funeral_choice(player, pending, option_id, rng):
    """Legacy funeral branch: attend (+happiness/+karma) or skip (-karma)."""
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    fx = pending["sampled"][option_id]
    before = _stat_snapshot(player, ("happiness", "karma"))
    # .get: a stored outcome missing a key means a zero delta, never a
    # KeyError -> 500 (same crash class as resolve_argument).
    player.change_happiness(fx.get("happiness", 0))
    player.change_karma(fx.get("karma", 0))
    label = ("I attended the funeral." if option_id == "attend"
             else "I didn't attend the funeral.")
    return _result(events=[_event("death", label, player,
                                  _changes(before, _stat_snapshot(
                                      player, ("happiness", "karma")),
                                      ("happiness", "karma")))])



def _relation_phrase(target, player):
    """Journal phrase: 'My mother Lin and I' / 'My partner Sam and I'."""
    from src.people.classes.parent import Parent
    from src.people.classes.partner import Partner
    from src.people.classes.child import Child
    from src.people.classes.sibling import Sibling
    from src.lifesim_lib.lifesim_lib import Gender
    first = getattr(target, 'firstname', None) or getattr(target, 'name', 'them')
    if isinstance(target, Parent):
        role = 'mother' if target.gender == Gender.Female else 'father'
        return f'My {role} {first} and I'
    if isinstance(target, Partner):
        return f'My partner {first} and I'
    if isinstance(target, Child):
        return f'My child {first} and I'
    if isinstance(target, Sibling):
        return f'My sibling {first} and I'
    return f'{first} and I'

def _apply_structural(context, player, pending, structural, events, money,
                      deaths, rng):
    """The v2.1 structural effect set, shared by both pending dialects.
    Mutates events/money/deaths lists in place; returns the (possibly
    extended) structural dict."""
    if structural.get("lose_partner") and player.partner is not None:
        player.lose_partner()
    if structural.get("divorce"):
        partner = player.partner
        if partner is not None:
            name = partner.name_accusative()
            player.lose_partner()
            events.append(_event("relationship",
                                 f"You divorced {name}.", player))
    if structural.get("partner_death"):
        partner = player.partner
        _check(partner is not None, "not_found", "no partner in the graph")
        # #3: the stored outcome (announcement) is authoritative — never
        # resample a different cause after the event announced "presumed
        # dead". A's single graph transition consumes the typed death
        # instruction (canonical person_id) exactly once: archive/remove/
        # mark dead, preserving journal references.
        cause = structural.get("partner_death")
        deaths.append({"person_id": _pid(partner),
                       "cause": str(cause),
                       "announcement": (
                           f"My partner {partner.firstname} is presumed "
                           f"dead after disappearing")})
        result = sample_relation_death(
            player, partner, rng, sudden=False)
        events.extend(result["events"])
        money.extend(result["money_entries"])
        structural = dict(structural)
        structural["_funeral_pending"] = result["pending_decision"]
    if structural.get("gain_partner"):
        stored = pending.get("sampled_partner")
        _check(stored is not None, "not_found",
               "no stored partner for this offer")
        _guard_romance(player, stored)
        player.partner = stored
        if stored not in player.relations:
            player.relations.append(stored)
    if structural.get("end_job"):
        # M13 (Amendment 2): a player-chosen layoff ends the job through
        # the EXISTING job-ending code — A's careers dismiss for named
        # assignments, Player.lose_job for the legacy job — never a
        # second implementation, never automatic.
        end_job = structural.get("end_job") or {}
        env = getattr(context, "_env", None)
        _check(isinstance(env, dict), "not_available",
               "employment records are not reachable here")
        reason = str(end_job.get("reason") or "layoff")
        from src.game.features.careers import core as _careers_core
        _careers_core.dismiss(env, player, reason=reason)
        # The chosen option's own story reports the loss; a second line
        # here would replace that story in the outcome pop-up.
        if getattr(player, "has_job", False):
            player.lose_job()
    return structural


def _resolve_event_pending(context, player, pending, option_id, rng,
                           inputs=None):
    """Resolve a loader-generated event pending (flat _effects + optional
    _structural). Applies stats/relationships directly, money via ledger
    entries (A posts), structural effects via the matching rule helpers,
    terminal outcomes as finished_turn -> year_close. Never rerolls:
    everything was pre-sampled at offer creation."""
    _guard_pending_romance(context, player, pending)
    if pending.get("schema_dialect") == "v3":
        return _resolve_event_v3(context, player, pending, option_id, rng,
                                 inputs=inputs)
    option = next((o for o in pending.get("options", [])
                   if o["id"] == option_id), None)
    _check(option is not None, "invalid_input", "unknown option")
    _check(option.get("enabled", True), "not_allowed",
           option.get("reason") or "this option is not available")
    _check(isinstance(pending.get("event_id"), str) and pending["event_id"],
           "invalid_input", "missing event id")
    events = []
    money = []
    deaths = []
    person_ids = list(pending.get("person_ids", []))
    for pid in (pending.get("_pre_person_ids_extra") or []):
        if pid not in person_ids:
            person_ids.append(pid)
    if option.get("_person_ids_extra"):
        person_ids += [i for i in option["_person_ids_extra"]
                       if i not in person_ids]
    targets = []
    for pid in person_ids:
        try:
            targets.append(_find_person(context, pid))
        except RuleError:
            pass
    targets = [t for t in targets if hasattr(t, "change_relationship")]
    # #4: event pre-effects are sampled at offer creation and normally
    # applied by A's serve-time applier (which sets pre_applied). Apply
    # here only when they were never applied (legacy/saved pendings).
    if pending.get("pre_effects") and not pending.get("pre_applied"):
        pre_fx = dict(pending["pre_effects"])
        pre_structural = {}
        for key in ("lose_partner", "divorce", "gain_partner",
                    "partner_death", "terminal"):
            if key in pre_fx:
                pre_structural[key] = pre_fx.pop(key)
        for key, amount in pre_fx.items():
            if key == "money" and amount:
                money.append(_money(
                    "decision_offer", f"{pending['event_id']}:pre", "main",
                    player, "other", amount,
                    f"{pending.get('title', 'Event')} (before the choice)"))
            elif key == "relationship":
                for target in targets:
                    target.change_relationship(amount)
            elif key in STAT_NAMES:
                getattr(player, f"change_{key}")(amount)
        structural_pre = pre_structural
    else:
        structural_pre = {}
    fx = dict(option.get("_effects", {}))
    before = _stat_snapshot(player, tuple(STAT_NAMES))
    money_before = player.money

    structural = dict(structural_pre)
    structural.update(option.get("_structural") or {})
    for key, amount in fx.items():
        if key == "money":
            if amount:
                money.append(_money(
                    "decision_offer", f"{pending['event_id']}:{option_id}",
                    "main", player, "other", amount,
                    f"{pending.get('title', 'Event')}: {option['label']}"))
        elif key == "relationship":
            for target in targets:
                before_r = target.relationship
                target.change_relationship(amount)
                delta_r = target.relationship - before_r
                if abs(delta_r) >= 5:
                    closer = delta_r > 0
                    events.append(_event(
                        "decision",
                        f"{_relation_phrase(target, player)} "
                        f"{'grew closer' if closer else 'drifted apart'} "
                        f"this year.", target,
                        {"relationship": delta_r}))
        elif key in STAT_NAMES:
            getattr(player, f"change_{key}")(amount)

    structural = _apply_structural(context, player, pending, structural,
                                   events, money, deaths, rng)

    changes = _changes(before, _stat_snapshot(player, tuple(STAT_NAMES)),
                       STAT_NAMES)
    outcome_text = option.get("_outcome", "").format(
        name="I")
    events.append(_event("decision", outcome_text or
                         pending.get("title", "Event"), player, changes))
    finished = bool(structural.get("terminal"))
    if finished:
        events.append(_event(
            "death", outcome_text or "You died.", player))
    return _result(
        events=events, money_entries=money,
        pending_decision=structural.get("_funeral_pending"),
        continuation={"phase_id": "year_close", "item_cursor": 0}
        if finished else None,
        finished_turn=finished, deaths=deaths)


# ------------------------------------------------------- v3 (M2.5) resolve
# Domain-effect appliers for v3 typed effects (frozen event-schema-v3.md
# §4). A (graph transitions) and B (policy commands) register the
# authoritative appliers when their domains land; C's knowledge effects
# register with the knowledge layer (M2.5 step 3). Signature:
#   applier(context, player, bindings, value, rng)
#     -> (events, money_entries)
_DOMAIN_EFFECTS = {}


def register_domain_effect(name, applier):
    _DOMAIN_EFFECTS[name] = applier


def _render_v3_outcome(template, player, bindings, context):
    """Render a v3 outcome template: {name} -> player firstname,
    {person:role} -> the BOUND person's name (stored bindings, never a
    re-pick). Unresolvable refs keep their placeholder text instead of
    raising (A's parenting gap: .format(name=...) crashed on {person:})."""
    import re as _re
    out = template.replace("{name}", player.firstname)
    if "{person:" not in out:
        return out

    def sub(match):
        bound = bindings.get(match.group(1))
        if bound is None:
            return match.group(0)
        try:
            person = _find_person(context, bound)
        except RuleError:
            return match.group(0)
        name = getattr(person, "name", None)
        return name if name else match.group(0)

    prev = None
    while prev != out:
        prev = out
        out = _re.sub(r"\{person:(\w+)\}", sub, out)
    return out


def _resolve_event_v3(context, player, pending, option_id, rng,
                      inputs=None):
    """Resolve a v3 pending (frozen event-schema-v3.md §6/§7).

    Stale bindings never crash and never silently re-pick: an unresolvable
    bound person resolves to a safe explicit cancellation ('The moment has
    passed.'), preserving attempt usage. Domain effects are validated
    against the registry BEFORE anything mutates (no partial application);
    an unregistered domain API is a typed error, not a 500."""
    _guard_pending_romance(context, player, pending)
    option = next((o for o in pending.get("options", [])
                   if o["id"] == option_id), None)
    _check(option is not None, "invalid_input", "unknown option")
    _check(option.get("enabled", True), "not_allowed",
           option.get("reason") or "this option is not available")
    _check(isinstance(pending.get("event_id"), str) and pending["event_id"],
           "invalid_input", "missing event id")

    # 0. AUTHORITATIVE affordability (BACKLOG fix): the enabled gate is
    # computed at serve time; cash can drop before this resolve (a
    # chained pending, a pre-effect). No resolve may drive cash below
    # zero: total the chosen option's charge (declared cost + negative
    # money effect + negative pre-effect) and refuse BEFORE any
    # mutation, exactly like a stale 'price changed' 409.
    charge = int(option.get("_cost") or 0)
    biz_cost = int(option.get("_biz_cost") or 0)
    fx_preview = dict(option.get("_effects") or {})
    if fx_preview.get("money", 0) < 0:
        charge += -fx_preview["money"]
    pre = pending.get("pre_effects") or {}
    if not pending.get("pre_applied") and pre.get("money", 0) < 0:
        charge += -pre["money"]
    if charge > 0 and charge > player.money:
        raise RuleError(
            "not_allowed",
            "this choice costs $%d and you have $%d — the moment to "
            "afford it has passed" % (charge, player.money))

    # 1. Revalidate every bound person id (chronology/membership guard
    # for romantic offers lives in A's graph; here we only need the
    # person to still exist in the walkable graph).
    bindings = pending.get("bindings") or {}
    stale = False
    for pid in bindings.values():
        if pid is None:
            continue
        try:
            _find_person(context, pid)
        except RuleError:
            stale = True
    if stale:
        title = pending.get("title") or "the offer"
        return _result(events=[_event(
            "decision",
            f"I let the chance slip by: '{title}' is no longer "
            f"possible, someone involved has moved on.",
            player)])

    # 2. Domain effects must all be applicable before anything mutates.
    domain = dict(option.get("_domain") or {})
    refused_offer = ((pending.get("sampled") or {}).get("accepted") is False
                     and "offer" in domain)
    if refused_offer:
        domain = {"offer": domain["offer"]}  # record refusal, never gains
    elif "offer" in domain:
        # Resolve stored consent before chemistry can adjust the new edge.
        domain = {"offer": domain["offer"], **{
            key: value for key, value in domain.items() if key != "offer"}}
    for key in domain:
        _check(key in _DOMAIN_EFFECTS, "not_available",
               f"domain effect {key!r} is not available in this engine yet")
    # M12: event heir designation needs the player's submitted explicit
    # confirmation, checked BEFORE anything mutates.
    royalty_event_confirmation(domain.get("royalty"), inputs)

    events = []
    money = []
    deaths = []
    person_ids = [pid for pid in bindings.values() if pid is not None]
    for pid in (pending.get("_pre_person_ids_extra") or []):
        if pid not in person_ids:
            person_ids.append(pid)
    if option.get("_person_ids_extra"):
        person_ids += [i for i in option["_person_ids_extra"]
                       if i not in person_ids]
    # the chosen option's cost posts exactly once (previewed by the
    # enabled gate; the event pipeline never charged it before).
    # Codex M10 #3: a business-account cost spends from the BUSINESS
    # account via A's debit_business — ownership/status/liquidity
    # re-checked inside, before any mutation, never the household.
    if biz_cost:
        env = getattr(context, "_env", None)
        _check(isinstance(env, dict), "not_available",
               "business account is not reachable here")
        import src.game.features.business as _biz_engine
        _b = _biz_engine.active_business(env, player)
        _check(_b is not None, "not_allowed",
               "you no longer run that business")
        try:
            _biz_engine.debit_business(
                env, player, _b["business_id"], biz_cost,
                occurrence="ev:bizcost:%s:%s" % (pending["event_id"],
                                                 option["id"]),
                description="%s: %s" % (pending.get("title")
                                        or pending["event_id"],
                                        option["label"]))
        except PermissionError as _e:
            raise RuleError("not_allowed", str(_e))
        except ValueError as _e:
            raise RuleError("invalid_input", str(_e))
    # Codex M10 #9: a rental transition moves the tenancy through A's
    # appliers — vacate: let -> advertised (rent STOPS); let:
    # advertised -> let with a named tenant (rent resumes). Applied
    # after the domain checks, before the stored effects post.
    rt = option.get("_rental_transition")
    if rt in ("vacate", "let"):
        env = getattr(context, "_env", None)
        _check(isinstance(env, dict), "not_available",
               "rental records are not reachable here")
        import src.game.features.business as _rent_engine
        home_id = None
        for hid, home in ((env.get("assets") or {})
                          .get("homes") or {}).items():
            if home.get("owner_id") != player.person_id \
                    or home.get("status") != "owned":
                continue
            status = (home.get("rental") or {}).get("status")
            if rt == "vacate" and status == "let":
                home_id = hid
                break
            if rt == "let" and status == "advertised":
                home_id = hid
                break
        _check(home_id is not None, "not_allowed",
               "the rental is no longer in that state")
        try:
            if rt == "vacate":
                _rent_engine.vacate_rental(env, player, home_id)
            else:
                from src.game.content import business as _rent_content
                names = _rent_content.tenant_names() or ["A tenant"]
                _label = names[rng.randrange(len(names))] \
                    if rng is not None else names[0]
                _rent_engine.let_rental(env, player, home_id,
                                        tenant_label=_label)
        except PermissionError as _e:
            raise RuleError("not_allowed", str(_e))
        except ValueError as _e:
            raise RuleError("invalid_input", str(_e))
    # M11: a fame op on the chosen option routes through A's frozen
    # appliers (contract §3) — scandals and press mutate A's
    # env["fame"], deals and gigs post A's m11:sponsor/m11:gig legs.
    # C never posts a fame leg here.
    _fame_op = option.get("_fame_op")
    if isinstance(_fame_op, dict):
        env = getattr(context, "_env", None)
        _check(isinstance(env, dict), "not_available",
               "fame records are not reachable here")
        engine = _require_fame_engine()
        op = _fame_op.get("op")
        try:
            if op == "scandal":
                engine.start_scandal(
                    env, player, kind=_fame_op["kind"],
                    label=_fame_op["label"],
                    severity=int(_fame_op["severity"]))
            elif op == "good_press":
                engine.good_press(env, player,
                                  label=_fame_op["label"])
            elif op == "resolve_scandal":
                scandals = ((env.get("fame") or {})
                            .get("scandals") or [])
                active = next((s for s in scandals
                               if s.get("status") == "active"),
                              None)
                # M11 yearly fade hook may have faded the scandal after
                # an apology option was served: a free stale recovery
                # no-ops cleanly rather than refusing with 409.
                if active is not None:
                    engine.resolve_scandal(env, player,
                                           active["scandal_id"])
            elif op == "deal":
                # ruling 4: deals are 18+ flat
                _check(getattr(player, "age", 0) >= 18,
                       "not_allowed",
                       "you must be 18 or older to sign a deal")
                engine.sign_deal(env, player,
                                 payout=int(_fame_op["payout"]),
                                 sponsor_label=_fame_op["label"])
            elif op == "gig":
                # ruling 4: under-18 gigs are small sums with
                # parental framing; A's play_gig is the one seam —
                # it draws the pay (hash, replay-safe), posts the
                # right leg family (m11:gig / m11:minor_gig),
                # applies the manager multiplier and counts the gig
                _min = int(_fame_op.get("min_age") or 18)
                _check(getattr(player, "age", 0) >= _min,
                       "not_allowed",
                       "you are too young for that gig")
                if hasattr(engine, "gig_eligibility"):
                    _g_ok, _g_reason = engine.gig_eligibility(
                        env, player, _fame_op["gig_id"])
                    _check(_g_ok, "not_allowed",
                           _g_reason or "you can't play that gig now")
                engine.play_gig(env, player,
                                gig_id=_fame_op["gig_id"])
                _music_practice_gain(env, player)
                if engine.next_step_ready(env, player):
                    engine.advance_track(env, player)
        except PermissionError as _e:
            raise RuleError("not_allowed", str(_e))
        except ValueError as _e:
            raise RuleError("invalid_input", str(_e))
    cost = option.get("_cost")
    if isinstance(cost, int) and cost > 0:
        money.append(_money(
            "events", "ev:cost:%s:%s" % (pending["event_id"],
                                         option["id"]),
            "cost", player, "expenses", -cost,
            "%s: %s" % (pending.get("title") or pending["event_id"],
                        option["label"])))
    targets = []
    for pid in person_ids:
        try:
            targets.append(_find_person(context, pid))
        except RuleError:
            pass
    targets = [t for t in targets if hasattr(t, "change_relationship")]

    if pending.get("pre_effects") and not pending.get("pre_applied"):
        for key, amount in dict(pending["pre_effects"]).items():
            if key == "money" and amount:
                money.append(_money(
                    "decision_offer", f"{pending['event_id']}:pre", "main",
                    player, "other", amount,
                    f"{pending.get('title', 'Event')} (before the choice)"))
            elif key == "relationship":
                for target in targets:
                    target.change_relationship(amount)
            elif key in STAT_NAMES:
                getattr(player, f"change_{key}")(amount)

    before = _stat_snapshot(player, tuple(STAT_NAMES))
    fx = {} if refused_offer else dict(option.get("_effects", {}))
    for key, amount in fx.items():
        if key == "money":
            if amount:
                money.append(_money(
                    "decision_offer", f"{pending['event_id']}:{option_id}",
                    "main", player, "other", amount,
                    f"{pending.get('title', 'Event')}: {option['label']}"))
        elif key == "relationship":
            for target in targets:
                before_r = target.relationship
                target.change_relationship(amount)
                delta_r = target.relationship - before_r
                if abs(delta_r) >= 5:
                    closer = delta_r > 0
                    events.append(_event(
                        "decision",
                        f"{_relation_phrase(target, player)} "
                        f"{'grew closer' if closer else 'drifted apart'} "
                        f"this year.", target, {"relationship": delta_r}))
        elif key in STAT_NAMES:
            getattr(player, f"change_{key}")(amount)

    structural = dict(option.get("_structural") or {})
    structural = _apply_structural(context, player, pending, structural,
                                   events, money, deaths, rng)

    for key, value in domain.items():
        applier = _DOMAIN_EFFECTS[key]
        kwargs = {}
        if "occurrence_id" in inspect.signature(applier).parameters:
            kwargs["occurrence_id"] = f"{pending['id']}:{key}"
        if "inputs" in inspect.signature(applier).parameters:
            kwargs["inputs"] = inputs
        evs, mon = applier(context, player, bindings, value, rng, **kwargs)
        events.extend(evs or [])
        money.extend(mon or [])

    changes = _changes(before, _stat_snapshot(player, tuple(STAT_NAMES)),
                       STAT_NAMES)
    outcome_text = _render_v3_outcome(option.get("_outcome", ""),
                                      player, bindings, context)
    if refused_offer and option.get("_effects"):
        outcome_text = "The offer was declined."
    events.append(_event("decision", outcome_text or
                         pending.get("title", "Event"), player, changes))
    finished = bool(structural.get("terminal"))
    if finished:
        events.append(_event("death", outcome_text or "You died.", player))
    # Tag every emitted event with the audience/fact so A's journal
    # filter (knowledge_journal_visible) can apply the frozen §2 rule at
    # serialization. A player_known occurrence the player experienced
    # firsthand needs no fact record — it is public to them.
    audience = (pending.get("audience") or {}).get("scope", "public")
    fact_id = pending.get("fact_id")
    if audience == "player_known" and not fact_id:
        audience = "public"
    for entry in events:
        entry["audience"] = audience
        if fact_id:
            entry["fact_id"] = fact_id
    return _result(
        events=events, money_entries=money,
        pending_decision=structural.get("_funeral_pending"),
        continuation={"phase_id": "year_close", "item_cursor": 0}
        if finished else None,
        finished_turn=finished, deaths=deaths)


STAT_NAMES = ("happiness", "health", "smarts", "looks", "karma", "stress")


# ============================================================ M2.5 DATING
# Dating-app offers (frozen event-schema-v3.md + policy-evaluator.md):
# the app picks an adult stranger (A's registered graph predicate), B's
# evaluator scores hard-validity + acceptance, and THIS path draws
# accept/refuse ONCE with the seeded rng, storing the draw in the
# pending. Resolve applies stored data only; a stored refusal replaces
# the accept outcome text (no conditional logic in the resolver). Graph
# edge creation on acceptance is A's "offer" domain applier.

DATING_APP_EVENT = {
    "id": "m25_dating_app_date",
    "title": "A match wants to meet",
    "text": "{person:target} from the app asks {name} out for coffee.",
    "interaction": {"kind": "date", "romantic": True},
    "roles": {
        "actor": {"kind": "person", "select": "player"},
        "target": {"kind": "person", "select": "predicate",
                   "predicate": "adult_non_related_stranger"},
    },
    "choices": [
        {"id": "accept", "label": "Go on the date", "cost": {},
         "effects": {"stats": {"happiness": {"randint": [5, 12]}},
                     "chemistry": {"between": ["actor", "target"],
                                   "delta": {"randint": [3, 8]}},
                     "offer": {"interaction": "propose_courtship",
                               "to": "target", "as": "npc"}},
         "outcome_text": "We had a lovely evening."},
        {"id": "decline", "label": "Not tonight", "cost": {},
         "effects": {}, "outcome_text": "I swiped away."},
    ],
    "audience": {"scope": "player_known", "participants": ["actor",
                                                           "target"]},
}


# E2 (fix round 2): the generic targetable adult offer journey B's UI
# calls ("Ask out" / "Propose a union"). Same ratified draw contract as
# the dating app: B's evaluator gates hard validity, ONE seeded accept
# draw is stored in the pending, resolve applies the stored answer via
# A's "offer" domain applier (accepted courtship -> relationship edge,
# accepted proposal -> union; a stored no records a declined offer).
# The player initiates, so the offer effect carries no "as": "npc".

COURTSHIP_OFFER_EVENT = {
    "id": "m25_courtship_offer",
    "title": "Asking them out",
    "text": "{name} works up the nerve to ask {person:target} out.",
    "interaction": {"kind": "propose_courtship", "romantic": True},
    "roles": {
        "actor": {"kind": "person", "select": "player"},
        "target": {"kind": "person", "select": "predicate",
                   "predicate": "adult_acquaintance"},
    },
    "choices": [
        {"id": "ask", "label": "Ask them out", "cost": {},
         "effects": {"stats": {"stress": 1},
                     "offer": {"interaction": "propose_courtship",
                               "to": "target"}},
         "outcome_text": "I asked, and they said yes."},
        {"id": "back_out", "label": "Lose my nerve", "cost": {},
         "effects": {}, "outcome_text":
             "I put the question away for another day."},
    ],
    "audience": {"scope": "player_known", "participants": ["actor",
                                                           "target"]},
}

UNION_PROPOSAL_EVENT = {
    "id": "m25_union_proposal",
    "title": "A proposal",
    "text": "{name} gets down on one knee in front of {person:target}.",
    "interaction": {"kind": "propose_union", "romantic": True},
    "roles": {
        "actor": {"kind": "person", "select": "player"},
        "target": {"kind": "person", "select": "predicate",
                   "predicate": "adult_acquaintance"},
    },
    "choices": [
        {"id": "ask", "label": "Propose a union", "cost": {},
         "effects": {"stats": {"stress": 2},
                     "offer": {"interaction": "propose_union",
                               "to": "target"}},
         "outcome_text": "They said yes — we are engaged to be wed."},
        {"id": "back_out", "label": "Not yet", "cost": {},
         "effects": {}, "outcome_text":
             "The ring stays in my pocket a little longer."},
    ],
    "audience": {"scope": "player_known", "participants": ["actor",
                                                           "target"]},
}

# action id -> (evaluator kind, event def, stored-refusal outcome text)
_TARGETED_OFFER_ACTIONS = {
    "courtship_offer": (
        "propose_courtship", COURTSHIP_OFFER_EVENT,
        "I asked, and they turned me down."),
    "union_proposal": (
        "propose_union", UNION_PROPOSAL_EVENT,
        "They said no to the proposal."),
}

# W3: the romantic kinds that satisfy the documented courtship stage
# before a union proposal (any active romantic relationship edge).
_STAGE_KINDS = ("courtship", "committed", "lover", "consort")


def _active_stage_edge(env, a_id, b_id):
    """Active romantic relationship edge between the pair — the
    courtship stage a union proposal requires. None if not courting."""
    pair = {a_id, b_id}
    for rel in env["graph"].get("relationships") or []:
        if rel.get("status") == "active" \
                and set(rel.get("person_ids") or ()) == pair \
                and rel.get("kind") in _STAGE_KINDS:
            return rel
    return None


def terminate_active_conception(env, player, turn=None,
                                cause="miscarriage"):
    """W2 miscarriage writer hook: a pregnancy that ends in loss retires
    its recorded conception outcome AT THE MISCARRIAGE, so the next
    pregnancy never reuses the lost draw. The outcome is marked
    `terminated` with the cause AND `consumed` — A's existing
    consumed-record semantics guarantee it is never rerolled or applied
    to a later child, while `terminated`/`terminated_turn` keep the
    immutable history of the loss. The active binding is cleared.
    Returns the retired outcome key or None."""
    outcomes = (env.get("graph") or {}).get("conception_outcomes") or {}
    key = getattr(player, "_active_conception_key", None)
    outcome = outcomes.get(key) if key else None
    if outcome is None or outcome.get("consumed") \
            or outcome.get("terminated"):
        # fall back: the unconsumed, unterminated outcome bound to this
        # player's pair (the miscarriage branch knows the carrier, not
        # the key)
        partner = getattr(player, "partner", None)
        pid = getattr(player, "person_id", None)
        paid = getattr(partner, "person_id", None)
        pair = {p for p in (pid, paid) if p}
        for candidate, record in outcomes.items():
            if record.get("consumed") or record.get("terminated"):
                continue
            if {record.get("bio_mother_id"),
                    record.get("bio_father_id")} == pair:
                key, outcome = candidate, record
                break
        else:
            return None
    outcome["terminated"] = cause
    if turn is not None:
        outcome["terminated_turn"] = turn
    outcome["consumed"] = True
    if getattr(player, "_active_conception_key", None) == key:
        player._active_conception_key = None
    return key


def _plural_union_event(event, interaction):
    """Copy of a proposal event with every interaction reference swapped
    to the plural kind (the stored offer must carry the kind actually
    evaluated so the applier records/form the right union type)."""
    derived = dict(event)
    derived["interaction"] = {"kind": interaction, "romantic": True}
    choices = []
    for option in event["choices"]:
        option = dict(option)
        effects = option.get("effects") or {}
        if "offer" in effects:
            effects = dict(effects)
            offer = dict(effects["offer"])
            offer["interaction"] = interaction
            effects["offer"] = offer
            option["effects"] = effects
        choices.append(option)
    derived["choices"] = choices
    return derived


def sample_targeted_offer(context, player, payload, rng, action_id):
    """E2: player-initiated courtship/proposal offer to one chosen adult.
    Authorised offer->response per the ratified draw contract: hard
    validity from B's evaluator (18+/alive/not-self can never be scored
    around), ONE seeded accept draw stored in the pending, resolve
    applies the stored answer through A's registered appliers."""
    from src.game.events import EventEngine
    interaction, event, refusal_text = _TARGETED_OFFER_ACTIONS[action_id]
    env = getattr(context, "_env", None)
    _check(env is not None, "invalid_input",
           f"{action_id} needs the game service context")
    target_id = (payload or {}).get("target_id")
    _check(isinstance(target_id, str) and target_id, "invalid_input",
           "target_id is required")
    _check(target_id != player.person_id, "invalid_input",
           "you cannot target yourself")
    _find_person(context, target_id)  # typed not_found for unknown ids
    from src.game.events import EventEngine
    from src.game.features.family_graph.service_view import (
        ServiceGraphView, ServicePolicyView)
    from src.game.features.relationship_policy.evaluator import (
        evaluate_offer)
    from src.game.events import GameContext
    graph = ServiceGraphView(env)
    policy = ServicePolicyView(env)
    if action_id == "union_proposal":
        # W3 stage contract (ratified B->C R5 item): a union proposal
        # requires an active courtship-stage edge. Attemptable regardless
        # of law — recognition is a consequence, never a gate.
        _check(_active_stage_edge(env, player.person_id, target_id)
               is not None, "not_allowed",
               "you need an active courtship before proposing a union")
        # Ordinary vs plural: an existing active union on EITHER side
        # makes this a plural proposal, so the evaluator reads the
        # jurisdiction's plural recognition and the stored offer carries
        # the kind the applier must form.
        if graph.active_union_count(player.person_id) \
                or graph.active_union_count(target_id):
            interaction = "propose_plural_union"
            event = _plural_union_event(event, interaction)
    scored = evaluate_offer(interaction, player.person_id, target_id,
                            graph, policy, env.get("policy_revision", 0))
    _check(scored.get("hard", {}).get("ok"), "not_allowed",
           "this is not possible right now")
    p_accept = (scored.get("acceptance") or {}).get("p_accept")
    if p_accept is None:
        p_accept = 1.0 - float(
            (scored.get("refusal") or {}).get("p_refuse", 0.0))
    p_accept = min(max(float(p_accept), 0.02), 0.98)
    accepted = rng.random() < p_accept
    v3_context = GameContext(env, context._service)
    pending = EventEngine.instantiate3(
        event, 0, rng, v3_context, prebound={"target": target_id})
    sampled = dict(pending.get("sampled") or {})
    sampled["accepted"] = accepted
    sampled["p_accept"] = p_accept
    sampled["score"] = scored.get("score")
    # W3: persist the law projection at offer creation so the accepted
    # offer forms the union with the recognition the evaluator actually
    # projected (never the applier's recognized default), plus the
    # configured consequences of a forbidden/unrecognized ceremony.
    projected = scored.get("projected_recognition")
    if projected:
        sampled["projected_recognition"] = projected
    consequences = scored.get("projected_consequences")
    if consequences:
        sampled["projected_consequences"] = list(consequences)
    pending["sampled"] = sampled
    reasons = scored.get("reasons") or []
    if reasons:
        from src.game.features.knowledge.drama import filter_reasons
        pending["reasons"] = filter_reasons(env, reasons)
    if not accepted:
        # Stored refusal: happiness/stress effects are replaced by the
        # refusal outcome; ONLY the offer domain survives so resolving
        # records the declined attempt (A's graph accounting).
        for option in pending["options"]:
            if option["id"].endswith("_ask"):
                option["_effects"] = {}
                domain = option.get("_domain") or {}
                option["_domain"] = (
                    {"offer": domain["offer"]} if "offer" in domain
                    else None)
                option["_outcome"] = refusal_text
    return _result(pending_decision=pending)


def sample_dating_app(context, player, payload, rng):
    """Create a dating-app date offer: bind target, score with B's
    evaluator, draw accept/refuse once, store everything in the pending.

    R3 ratified contract (M2.5-fix-round-2.md): one sampled-once draw per
    offer, stored here, never redrawn; accept = (u < p_accept) with B's
    p_accept clamped to [0.02, 0.98] so refusal is always possible and
    acceptance is never impossible for an eligible adult pair. Hard
    validity (18+, alive, not self) is the separate gate above."""
    from src.game.events import EventEngine, PREDICATES
    env = getattr(context, "_env", None)
    _check(env is not None, "invalid_input",
           "the dating app needs the game service context")
    target_id = PREDICATES["adult_non_related_stranger"](
        player.person_id, context)
    _check(target_id is not None, "not_found",
           "no eligible adults around right now")
    from src.game.features.family_graph.service_view import (
        ServiceGraphView, ServicePolicyView)
    from src.game.features.relationship_policy.evaluator import (
        evaluate_offer)
    from src.game.events import GameContext
    graph = ServiceGraphView(env)
    policy = ServicePolicyView(env)
    scored = evaluate_offer("date", player.person_id, target_id, graph,
                            policy, env.get("policy_revision", 0))
    _check(scored.get("hard", {}).get("ok"), "not_allowed",
           "this match is not possible right now")
    p_accept = (scored.get("acceptance") or {}).get("p_accept")
    if p_accept is None:
        # tolerant fallback for pre-contract evaluator results
        p_accept = 1.0 - float(
            (scored.get("refusal") or {}).get("p_refuse", 0.0))
    p_accept = min(max(float(p_accept), 0.02), 0.98)
    accepted = rng.random() < p_accept
    # instantiate3 resolves names/money/affordability through the proper
    # GameContext adapter (the RuleContext boundary has no person_name).
    v3_context = GameContext(env, context._service)
    pending = EventEngine.instantiate3(
        DATING_APP_EVENT, 0, rng, v3_context, prebound={"target": target_id})
    sampled = dict(pending.get("sampled") or {})
    sampled["accepted"] = accepted
    sampled["p_accept"] = p_accept
    sampled["score"] = scored.get("score")
    pending["sampled"] = sampled
    reasons = scored.get("reasons") or []
    if reasons:
        from src.game.features.knowledge.drama import filter_reasons
        pending["reasons"] = filter_reasons(env, reasons)
    if not accepted:
        # Stored refusal: the accept option's effects are replaced by the
        # refusal outcome, sampled once here and never rerolled.
        for option in pending["options"]:
            if option["id"].endswith("_accept"):
                option["_effects"] = {}
                domain = option.get("_domain") or {}
                option["_domain"] = {"offer": domain["offer"]} if "offer" in domain else None
                option["_outcome"] = (
                    "I got stood up — they never replied.")
    return _result(pending_decision=pending)


# Self actions that need the duck-typed rule CONTEXT (not just the
# player): offer creation binds and scores against the envelope.
# ---------------------------------------------------------------------------
# M4 social actions (Kimi C): clubs + person social actions. Social graph
# state is A's env["social_state"] — mutations go ONLY through A's
# appliers (join_club/leave_club, apply_kind, apply_closeness,
# apply_popularity_delta, record_memory). The bullying outcome table is
# C's (src/game/content/social/bullying.json), applied by
# apply_bullying_response — A's social_invite resolve applier calls this
# SAME helper for "bullying_response" domain effects, so event options
# and the person-overlay actions share one outcome table.
# ---------------------------------------------------------------------------

def _social_env(context):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict) and "player" in env, "invalid_input",
           "social actions need the game context")
    return env


def _social_appliers():
    try:
        from src.game.features.social import state as social_state
    except ImportError:
        return None
    names = ("join_club", "leave_club", "apply_kind", "apply_closeness",
             "apply_popularity_delta", "record_memory")
    if not all(hasattr(social_state, n) for n in names):
        return None
    return social_state


def _require_social_appliers():
    appliers = _social_appliers()
    _check(appliers is not None, "not_allowed",
           "social circles are not open in this save yet")
    return appliers


def _school_stage(person):
    if not person.is_in_school():
        return None
    if person.age <= 11:
        return "elementary"
    if person.age <= 14:
        return "middle"
    return "high"


def club_eligibility(env, person, club, member_ids=None):
    """Single source for advertised specs AND dispatch (and A's
    join_club re-checks before any mutation). Pure read."""
    age = getattr(person, "age", 0)
    if club.get("adults_only") and age < 18:
        return False, "you must be 18 or older to join"
    if age < club["min_age"]:
        return False, "you are too young to join this club"
    if age > club["max_age"]:
        return False, "this club is not for your age group"
    sch = club.get("school")
    if sch:
        stage = _school_stage(person)
        if stage is None:
            return False, "this club meets at school"
        if stage not in sch["stages"]:
            return False, "this club is for other school years"
    if member_ids is None:
        circles = ((env.get("social_state") or {}).get("circles") or {})
        member_ids = ((circles.get("clubs") or {})
                      .get(club["id"]) or {}).get("member_ids") or []
    if getattr(person, "person_id", None) in member_ids:
        return False, "you are already a member of this club"
    if len(member_ids) >= club["member_cap"]:
        return False, "this club is full"
    return True, None


def club_specs(env, person):
    """Per-club advertised action specs — A merges these into
    state.social.clubs[].actions (B's card renders them verbatim)."""
    from src.game.content import social as social_content
    st = env.get("social_state") or {}
    circles = (st.get("circles") or {}).get("clubs") or {}
    specs = []
    for club in social_content.load_clubs()["clubs"]:
        members = ((circles.get(club["id"]) or {})
                   .get("member_ids") or [])
        cost = club["cost_per_year"]
        base = {"club_id": club["id"], "category": "social", "inputs": [],
                "limits": []}
        if person.person_id in members:
            specs.append({**base, "id": "club_leave",
                          "label": "Leave the club",
                          "known_costs": [], "enabled": True,
                          "reason": None})
        else:
            ok, reason = club_eligibility(env, person, club, members)
            label = "Join %s" % club["label"]
            if cost:
                label += " ($%d/year)" % cost
            specs.append({**base, "id": "club_join", "label": label,
                          "known_costs": ([{"kind": "money",
                                            "amount": cost}] if cost
                                          else []),
                          "enabled": ok, "reason": reason})
    return specs


def cmd_club_join(context, p, payload, rng):
    env = _social_env(context)
    cid = (payload or {}).get("club_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "club_id must be a non-empty string")
    from src.game.content import social as social_content
    club = social_content.club(cid)
    _check(club is not None, "invalid_input", "unknown club: %r" % (cid,))
    appliers = _require_social_appliers()
    ok, reason = club_eligibility(env, p, club)
    _check(ok, "not_allowed", reason)
    try:
        appliers.join_club(env, p, cid)
    except ValueError as exc:
        raise RuleError("invalid_input", str(exc)) from exc
    except PermissionError as exc:
        raise RuleError("not_allowed", str(exc)) from exc
    return _result()


def cmd_club_leave(context, p, payload, rng):
    env = _social_env(context)
    cid = (payload or {}).get("club_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "club_id must be a non-empty string")
    appliers = _require_social_appliers()
    try:
        appliers.leave_club(env, p, cid)
    except ValueError as exc:
        raise RuleError("invalid_input", str(exc)) from exc
    except PermissionError as exc:
        raise RuleError("not_allowed", str(exc)) from exc
    return _result()


def _social_book(env):
    """C-owned action bookkeeping (caps/once-per-life), additive."""
    book = env.setdefault("social_rules_state",
                          {"spent_year": {}, "befriended": [],
                           "reconcile_year": {}})
    book.setdefault("spent_year", {})
    book.setdefault("befriended", [])
    book.setdefault("reconcile_year", {})
    return book


def _social_record(env, person_id):
    st = env.get("social_state") or {}
    rec = (st.get("people") or {}).get(person_id)
    _check(rec is not None, "not_found",
           "you have no social connection with that person")
    _check(rec.get("status", "active") != "faded", "not_allowed",
           "that connection has faded")
    return rec


def _arc_of(rec):
    arc = rec.get("arc")
    if arc is None and rec.get("kind") == "bully":
        arc = "targeted"
    return arc


def _arc_stage(env, person, pid):
    """Arc stage through A's accessor when landed (authoritative),
    with the kind-record fallback for bare envelopes."""
    try:
        from src.game.features.social import state as social_state
        arc = social_state.arc_stage(env, person.person_id, pid)
        if arc is not None:
            return arc
    except Exception:
        pass
    rec = (env.get("social_state") or {}).get("people", {}).get(pid) or {}
    return _arc_of(rec)


def _social_name(context, person_id):
    """A social person's display name: envelope NPCs live in
    env['social_people'] (A's circles store canonical Persons there —
    the same walk A's drift uses), NOT in the family-graph
    people_by_id, so resolve both before falling back."""
    env = getattr(context, "_env", None)
    if isinstance(env, dict):
        for person in env.get("social_people") or []:
            if getattr(person, "person_id", None) == person_id:
                name = getattr(person, "firstname", None)
                if name:
                    return name
    lookup = getattr(context, "people_by_id", None) or {}
    person = lookup.get(person_id)
    return getattr(person, "firstname", None) or "them"


def _spend_time_gate(env, p, rec, person_id):
    # any acquaintance and up: shared time is HOW acquaintances become
    # friends (t7 review) — not only existing friends
    if rec.get("kind") not in ("acquaintance", "friend", "best_friend"):
        return False, "befriend them first, then make time for them"
    book = _social_book(env)
    if book["spent_year"].get(person_id) == p.age:
        return False, "you already made time for them this year"
    return True, None


def _befriend_gate(env, p, rec, person_id):
    if rec.get("kind") not in (None, "acquaintance"):
        return False, "you already have a relationship with them"
    if _arc_stage(env, p, person_id) in ("targeted", "escalated"):
        return False, "not while they are bullying you"
    if person_id in _social_book(env)["befriended"]:
        return False, "you already tried that with them"
    return True, None


def _stand_up_gate(env, p, rec, person_id):
    if rec.get("kind") != "bully":
        return False, "they are not bullying you"
    if _arc_stage(env, p, person_id) not in ("targeted", "escalated"):
        return False, "that trouble is already behind you"
    return True, None


def apply_bullying_response(env, person, target_id, response, rng,
                            context=None):
    """THE bullying outcome table application (C-owned). Used by C's
    social_stand_up action and by A's resolve applier for the
    "bullying_response" domain effect. Journals the ACTUAL outcome."""
    from src.game.content import social as social_content
    table_all = social_content.load_bullying()["responses"]
    _check(response in table_all, "invalid_input",
           "unknown bullying response: %r" % (response,))
    table = table_all[response]
    # ONE outcome table, TWO entry points: A's resolve applier owns the
    # application when landed — delegate so event options and these
    # proactive actions can never diverge.
    try:
        from src.game.features.social import bullying as social_bullying
    except ImportError:
        social_bullying = None
    if social_bullying is not None and hasattr(social_bullying,
                                               "apply_response"):
        service = getattr(context, "_service", None)
        result = social_bullying.apply_response(env, service, person,
                                                response, target_id)
        events = result.get("events") or []
        if events:
            return events[0]
        return _event("social", "I %s." % response.replace("_", " "),
                      person, {})
    st = env.get("social_state") or {}
    rec = (st.get("people") or {}).get(target_id) or {}
    appliers = _require_social_appliers()
    name = (_social_name(context, target_id)
            if context is not None else "them")
    old_arc = _arc_of(rec)
    new_arc = table.get("to_stage")
    if response == "stand_up" \
            and getattr(person, "health", 0) < table.get("health_min", 0):
        new_arc = table.get("fail_to_stage")
    if new_arc:
        rec["arc"] = new_arc
    if table.get("karma"):
        person.change_karma(table["karma"])
    if table.get("stress"):
        before = person.stress
        person.change_stress(table["stress"])
    if table.get("edge_to"):
        try:
            appliers.apply_kind(env, person, target_id, table["edge_to"])
        except ValueError as exc:
            raise RuleError("invalid_input", str(exc)) from exc
    memory_lines = {
        "tell_someone": "They reported my bullying. I backed off, "
                        "mostly.",
        "stand_up": "They looked me in the eye and said stop. I did, "
                    "eventually.",
        "avoid": "They started taking the long way round to avoid me.",
        "befriend": "We made an unlikely peace. I was mostly bored, "
                    "not evil.",
    }
    try:
        appliers.record_memory(env, person, target_id,
                               memory_lines[response])
    except ValueError:
        pass  # memory cap reached — the arc state still records it
    if response == "stand_up" and new_arc == table.get("fail_to_stage"):
        text = ("I tried to stand up to %s and it went wrong; things "
                "got worse before they got better." % name)
    else:
        texts = {
            "tell_someone": "I told someone in charge about the "
                            "bullying. The weight of carrying it alone "
                            "lifted the same day.",
            "stand_up": "I stood up to %s and said my piece, voice "
                        "shaking but words steady. It changed "
                        "something." % name,
            "avoid": "I kept my distance and my head down, and got "
                     "through it one quiet day at a time.",
            "befriend": "I made an unlikely peace with %s. Turns out "
                        "they were mostly bored, not evil." % name,
        }
        text = texts[response]
    changes = {}
    if new_arc and new_arc != old_arc:
        changes["bullying_arc"] = "%s->%s" % (old_arc, new_arc)
    return _event("social", text, person, changes)


def cmd_social_spend_time(context, p, payload, rng):
    env = _social_env(context)
    pid = (payload or {}).get("target_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "target_id must be a non-empty string")
    rec = _social_record(env, pid)
    ok, reason = _spend_time_gate(env, p, rec, pid)
    _check(ok, "not_allowed", reason)
    appliers = _require_social_appliers()
    try:
        appliers.apply_closeness(env, p, pid, 6, "spent time together")
    except ValueError as exc:
        raise RuleError("invalid_input", str(exc)) from exc
    _social_book(env)["spent_year"][pid] = p.age
    return _result()


def cmd_social_befriend(context, p, payload, rng):
    env = _social_env(context)
    pid = (payload or {}).get("target_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "target_id must be a non-empty string")
    rec = _social_record(env, pid)
    ok, reason = _befriend_gate(env, p, rec, pid)
    _check(ok, "not_allowed", reason)
    appliers = _require_social_appliers()
    name = _social_name(context, pid)
    try:
        appliers.apply_kind(env, p, pid, "friend")
        appliers.apply_closeness(env, p, pid, 10, "became friends")
    except ValueError as exc:
        raise RuleError("invalid_input", str(exc)) from exc
    _social_book(env)["befriended"].append(pid)
    return _result(events=[_event(
        "social",
        "I made a proper friend of %s. Some friendships start with a "
        "small brave hello." % name, p, {"kind": "friend"})])


def cmd_social_stand_up(context, p, payload, rng):
    env = _social_env(context)
    pid = (payload or {}).get("target_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "target_id must be a non-empty string")
    rec = _social_record(env, pid)
    ok, reason = _stand_up_gate(env, p, rec, pid)
    _check(ok, "not_allowed", reason)
    event = apply_bullying_response(env, p, pid, "stand_up", rng,
                                    context)
    return _result(events=[event])


def cmd_social_tell_someone(context, p, payload, rng):
    env = _social_env(context)
    st = env.get("social_state") or {}
    people = st.get("people") or {}
    target_id = next(
        (pid for pid, rec in people.items()
         if rec.get("kind") == "bully"
         and rec.get("status", "active") == "active"
         and _arc_stage(env, p, pid) in ("targeted", "escalated")), None)
    _check(target_id is not None, "not_allowed",
           "there is no bullying to report right now")
    event = apply_bullying_response(env, p, target_id, "tell_someone",
                                    rng, context)
    return _result(events=[event])


def _social_specs(context, p):
    """Person-overlay social actions (B renders them on the person
    overlay with the server's enabled/reason). Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    st = env.get("social_state") or {}
    people = st.get("people") or {}
    specs = []
    any_arc = False
    for pid, rec in people.items():
        status = rec.get("status", "active")
        if status == "faded":
            continue  # keep-contact: faded people get no overlay actions
        name = _social_name(context, pid)
        base = {"target_id": pid, "target_label": name,
                "category": "social", "inputs": [],
                "known_costs": [], "limits": []}
        kind = rec.get("kind")
        if rec.get("status") == "estranged":
            # a real falling-out (friend/best_friend only): reconcile
            # is the ONLY overlay action an estranged person gets
            if kind in ("friend", "best_friend"):
                ok, reason = _reconcile_gate(env, p, rec, pid)
                specs.append({**base, "id": "social_reconcile",
                              "label": "Reach out to %s" % name,
                              "enabled": ok, "reason": reason})
            continue
        if kind in ("acquaintance", "friend", "best_friend"):
            ok, reason = _spend_time_gate(env, p, rec, pid)
            specs.append({**base, "id": "social_spend_time",
                          "label": "Spend time with %s" % name,
                          "enabled": ok, "reason": reason})
        if kind in (None, "acquaintance"):
            ok, reason = _befriend_gate(env, p, rec, pid)
            specs.append({**base, "id": "social_befriend",
                          "label": "Befriend %s" % name,
                          "enabled": ok, "reason": reason})
        if kind == "bully":
            arc = _arc_stage(env, p, pid)
            if arc in ("targeted", "escalated"):
                any_arc = True
                ok, reason = _stand_up_gate(env, p, rec, pid)
                specs.append({**base, "id": "social_stand_up",
                              "label": "Stand up to %s" % name,
                              "enabled": ok, "reason": reason})
        if kind == "rival":
            ok, reason = _reconcile_gate(env, p, rec, pid)
            specs.append({**base, "id": "social_reconcile",
                          "label": "Reach out to %s" % name,
                          "enabled": ok, "reason": reason})
    if any_arc:
        specs.append({"id": "social_tell_someone",
                      "label": "Tell someone about the bullying",
                      "category": "social", "inputs": [],
                      "known_costs": [], "limits": [],
                      "enabled": True, "reason": None})
    return specs


def _reconcile_gate(env, p, rec, person_id):
    """Amendment 1: reconcile is only for a REAL falling-out (estranged
    friend/best_friend) or a rival edge; once per year per person."""
    estranged = rec.get("status") == "estranged"         and rec.get("kind") in ("friend", "best_friend")
    rival = rec.get("kind") == "rival"
    if not (estranged or rival):
        return False, "there is no falling-out to mend here"
    if _social_book(env)["reconcile_year"].get(person_id) == p.age:
        return False, "you already tried that this year"
    return True, None


def _social_pool_line(env, situation):
    """Line from C's social journal pool ({name} placeholder left for
    the caller): cosmetic-stream draw through the frozen selector with
    a persisted no-repeat window."""
    from src.game.content.journal import social_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = social_lines.lines_for(situation)
    recents = env.setdefault("social_journal_recents", [])
    picked = pick_year_line(env["player"], None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text
    return pool[0]["text"]


P_RECONCILE_ACCEPT = 0.5  # frozen stored-draw chance (Amendment 1)


def cmd_social_reconcile(context, p, payload, rng):
    env = _social_env(context)
    pid = (payload or {}).get("target_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "target_id must be a non-empty string")
    rec = _social_record(env, pid)
    ok, reason = _reconcile_gate(env, p, rec, pid)
    _check(ok, "not_allowed", reason)
    _require_social_appliers()
    # ONE stored draw, resolved at the shared resolve boundary
    p_accept = P_RECONCILE_ACCEPT
    name = _social_name(context, pid)
    pending = {
        "kind": "social_reconcile",
        "title": "Reach out to %s?" % name,
        "text": ("%s and I have not been on good terms. Do I make the "
                 "first move?" % name),
        "person_ids": [p.person_id, pid],
        "sampled": {"p_accept": p_accept, "target_id": pid},
        "options": [
            {"id": "reach_out", "label": "Reach out first",
             "known_costs": [], "known_effects": []},
            {"id": "let_it", "label": "Let it lie",
             "known_costs": [], "known_effects": []}],
    }
    return _result(pending_decision=pending)


def _resolve_social_reconcile(context, p, pending, option_id, rng):
    env = _social_env(context)
    sampled = pending.get("sampled") or {}
    pid = sampled.get("target_id")
    _check(isinstance(pid, str), "invalid_input", "missing target")
    # any resolve consumes the once-per-year try (decline stays free of
    # side effects but cannot be spammed for a re-roll)
    _social_book(env)["reconcile_year"][pid] = p.age
    name = _social_name(context, pid)
    if option_id != "reach_out":
        return _result(events=[_event(
            "social",
            "I let the falling-out with %s lie for now; some doors "
            "keep." % name, p, {})])
    appliers = _require_social_appliers()
    rec = _social_record(env, pid)
    ok = rng.random() < sampled.get("p_accept", P_RECONCILE_ACCEPT)
    if ok:
        target_kind = "acquaintance" if rec.get("kind") == "rival"             else (rec.get("kind") or "friend")
        try:
            appliers.apply_kind(env, p, pid, target_kind)
            appliers.apply_closeness(env, p, pid, 10, "reconciled")
        except ValueError as exc:
            raise RuleError("invalid_input", str(exc)) from exc
        text = _social_pool_line(env, "reconciled").format(name=name)
        return _result(events=[_event("social", text, p,
                                      {"reconciled": True})])
    text = ("I reached out to %s and they were not ready to mend "
            "things; I left the door open a crack." % name)
    return _result(events=[_event("social", text, p,
                                  {"reconciled": False})])


_SOCIAL_SELF_ACTIONS = {
    "club_join": cmd_club_join,
    "club_leave": cmd_club_leave,
    "social_spend_time": cmd_social_spend_time,
    "social_befriend": cmd_social_befriend,
    "social_stand_up": cmd_social_stand_up,
    "social_tell_someone": cmd_social_tell_someone,
    "social_reconcile": cmd_social_reconcile,
}

_CONTEXT_SELF_ACTIONS = {
    "dating_app": sample_dating_app,
    "courtship_offer": lambda c, p, payload, r: sample_targeted_offer(
        c, p, payload, r, "courtship_offer"),
    "union_proposal": lambda c, p, payload, r: sample_targeted_offer(
        c, p, payload, r, "union_proposal"),
}


# =============================================================== M5 ASSETS
# Money/homes/cars content rules (Kimi C). Catalogues live in
# src/game/content/assets (labels, tier pricing, product tables);
# asset/loan/tenancy STATE is A's env["assets"] and mutates ONLY
# through A's appliers (src/game/features/assets). Every command:
# typed errors before mutation, single-source gates shared with
# asset_specs, tier-adjusted quoting through the content accessors, and
# a journal line from the asset_lines pool (cosmetic stream only).
_ASSET_ACTION_IDS = (
    "rent_home", "end_tenancy", "buy_home", "sell_home", "take_loan",
    "repay_loan", "buy_car", "sell_car", "insure_car", "buy_possession",
    "sell_possession",
)


def _asset_line(player, situation, **fmt):
    """Asset-beat journal line: drawn through C's frozen pick_year_line
    on the cosmetic stream; the no-repeat window persists on the player
    object (envelope-riding, undo/replay-safe)."""
    from src.game.content.journal import asset_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = asset_lines.lines_for(situation)
    recents = getattr(player, "_asset_line_recents", None)
    if recents is None:
        recents = player._asset_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _assets_env(context):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "asset actions need the game service context")
    return env


def _assets_state(env):
    return env.get("assets") or {}


def _assets_engine():
    """A's assets feature module when landed, else None (commands then
    refuse with a typed 409 — never a silent half-mutation)."""
    try:
        from src.game.features import assets as engine
    except ImportError:
        return None
    return engine


def _require_assets_engine():
    engine = _assets_engine()
    _check(engine is not None, "not_allowed",
           "the assets engine has not reached this save yet")
    return engine


def _engine_call(fn, *args, **kwargs):
    """A's appliers raise ValueError/PermissionError (A's typed
    errors); map them onto the rule-action dialect exactly like the
    M3/M4 social commands."""
    try:
        return fn(*args, **kwargs)
    except ValueError as exc:
        raise RuleError("invalid_input", str(exc)) from exc
    except PermissionError as exc:
        raise RuleError("not_allowed", str(exc)) from exc


def _register_fn(engine, kind):
    """A's record-only acquisition applier (register_car /
    register_possession): posted by the package __init__ or the state
    submodule, depending on A's export preference."""
    fn = getattr(engine, "register_" + kind, None)
    if fn is None:
        from src.game.features.assets import state as engine_state
        fn = getattr(engine_state, "register_" + kind, None)
    _check(fn is not None, "not_allowed",
           "buying %ss is not available in this save yet" % kind)
    return fn


def _purchase_fees(price):
    """A's purchase fee (frozen: max(MIN_FEE, price // FEE_RATE_DIV)) —
    the preview must charge what A's purchase leg charges."""
    try:
        from src.game.features.assets import purchase_fee
        return purchase_fee(price)
    except ImportError:
        return max(500, price // 50)


def _a_tier(env):
    """Bridge for A's engine tier vocab (A keyed its tables high/mid/
    low; C's frozen catalogue says high/medium/low — same three tiers,
    one name differs)."""
    from src.game.content import assets as assets_content
    tier = assets_content.tier_for_country(_country(env))
    return {"medium": "mid"}.get(tier, tier)


def _asset_book(env):
    """C-owned bookkeeping for the commands (A's state never carries
    product ids): product_id -> loan_id for active loans taken through
    the commands. Envelope-riding, additive, pickle/undo-safe."""
    book = env.setdefault("asset_rules_state", {"loan_products": {}})
    book.setdefault("loan_products", {})
    return book


def _country(env):
    return env.get("country") or ""


def _tenanted_home(state):
    for h in (state.get("homes") or {}).values():
        if h.get("tenancy") or h.get("status") == "rented":
            return h
    return None


def _owned_home(state, person=None):
    """First private owned home (never an office_held crown estate)."""
    pid = getattr(person, "person_id", None)
    for h in (state.get("homes") or {}).values():
        if h.get("status") != "owned" or h.get("office_held"):
            continue
        if person is not None and h.get("owner_id") not in (None, pid):
            continue
        return h
    return None


def _car_insured(state, asset_id):
    for pol in (state.get("policies") or {}).values():
        if pol.get("asset_id") == asset_id:
            return pol
    return None


def _rent_gate(env, person, home):
    """Single source for advertised specs AND dispatch. Pure read."""
    if getattr(person, "age", 0) < home.get("min_age", 18):
        return False, "you must be %d or older to rent this place" \
            % home.get("min_age", 18)
    if "rent" not in home["tenure"]:
        return False, "this home is not for rent"
    if _tenanted_home(_assets_state(env)) is not None:
        return False, "you are already renting a home"
    deposit, rent = _rent_quote(env, person, home)
    if person.money < deposit + rent:
        return False, "cannot afford the deposit and the first year's rent"
    return True, None


def _buy_home_gate(env, person, home):
    from src.game.content import assets as assets_content
    if getattr(person, "age", 0) < home.get("min_age", 18):
        return False, "you must be %d or older to buy this place" \
            % home.get("min_age", 18)
    if "buy" not in home["tenure"]:
        return False, "this home is not for sale"
    if _owned_home(_assets_state(env), person) is not None:
        return False, "you already own a home"
    price = _offer_price(env, assets_content.home_price(
        home, _country(env)), "home")
    # Cash buyers skip the income rule entirely (Amendment 1). Cash
    # means the FULL price + purchase fees — the same figure the spec
    # advertises and the cash dispatch charges (spec/dispatch parity).
    if person.money >= price + _purchase_fees(price):
        return True, None
    product = assets_content.loan_product("home_mortgage")
    deposit = price * product["deposit_fraction"]
    if person.money < deposit:
        return False, "cannot afford the deposit"
    # Amendment 1 (mortgage affordability): a mortgage needs a steady
    # income — a current job with yearly income at least INCOME_COVER
    # times the yearly repayment, or cash for the full price (above).
    # The repayment mirrors A's frozen amortisation one year of simple
    # interest plus an equal principal slice.
    principal = price - int(round(price * product["deposit_fraction"]))
    rate = product["rate_bp_by_band"][assets_content.credit_band(person, env)]
    term = sorted(product["term_years"])[len(product["term_years"]) // 2]
    payment = round(principal * rate / 10000) \
        + max(1, round(principal / max(1, term)))
    income = getattr(person, "salary", 0) or 0
    if not (getattr(person, "has_job", False)
            and income >= payment * MORTGAGE_INCOME_COVER):
        return False, "needs a steady income: the bank wants a job " \
            "paying at least %sx the yearly repayment" \
            % ("%g" % MORTGAGE_INCOME_COVER)
    return True, None


# Mortgage affordability (Amendment 1, M5/02-contracts-C.md): yearly
# income must cover this multiple of the yearly repayment, or the
# buyer needs cash for the full price.
MORTGAGE_INCOME_COVER = 2.5


def _take_loan_gate(env, person, product):
    if product["kind"] == "mortgage":
        return False, "mortgages are arranged when you buy a home"
    if getattr(person, "age", 0) < 18:
        return False, "you must be 18 or older to take out a loan"
    # A's loan records do not carry product ids, so the one-active-
    # product-per-life rule rides C's own bookkeeping
    book = _asset_book(env)["loan_products"]
    loan_id = book.get(product["product_id"])
    if loan_id is not None:
        loan = (_assets_state(env).get("loans") or {}).get(loan_id)
        if loan is not None and loan.get("status") == "active":
            return False, "you already have an active loan of this kind"
    return True, None


def _repay_loan_gate(env, person, loan, amount):
    if loan is None:
        return False, "no such loan"
    if loan.get("status") != "active":
        return False, "that loan is already settled"
    if amount > loan.get("principal_remaining", 0):
        return False, "that is more than the outstanding balance"
    if person.money < amount:
        return False, "cannot afford that repayment"
    return True, None


def _buy_car_gate(env, person, car, condition):
    from src.game.content import assets as assets_content
    if getattr(person, "age", 0) < car.get("min_age", 18):
        return False, "you are too young to buy a car"
    price = assets_content.car_price(car, _country(env), condition)
    if person.money < price:
        return False, "cannot afford it"
    return True, None


def cmd_rent_home(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    hid = (payload or {}).get("home_id")
    _check(isinstance(hid, str) and hid, "invalid_input",
           "home_id must be a non-empty string")
    home = assets_content.home(hid)
    _check(home is not None, "invalid_input", "unknown home: %r" % (hid,))
    ok, reason = _rent_gate(env, p, home)
    _check(ok, "not_allowed", reason)
    engine = _require_assets_engine()
    deposit, rent = _rent_quote(env, p, home)
    _engine_call(engine.rent_home, env, p, home_id=hid, label=home["label"],
                 tier=_a_tier(env), rent_per_year=rent)
    money = []
    if deposit:
        money.append(_money("finance", "fin:rent:deposit:%s" % hid,
                            "deposit", p, "expenses", -deposit,
                            "Rental deposit: %s" % home["label"]))
    return _result(events=[_event("assets", _asset_line(
        p, "rented_home", label=home["label"]), p)],
        money_entries=money)


def cmd_end_tenancy(context, p, payload, rng):
    env = _assets_env(context)
    _check(_tenanted_home(_assets_state(env)) is not None, "not_allowed",
           "you are not renting a home")
    engine = _require_assets_engine()
    _engine_call(engine.end_tenancy, env, p)
    return _result()


def cmd_buy_home(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    hid = (payload or {}).get("home_id")
    _check(isinstance(hid, str) and hid, "invalid_input",
           "home_id must be a non-empty string")
    home = assets_content.home(hid)
    _check(home is not None, "invalid_input", "unknown home: %r" % (hid,))
    ok, reason = _buy_home_gate(env, p, home)
    _check(ok, "not_allowed", reason)
    engine = _require_assets_engine()
    product = assets_content.loan_product("home_mortgage")
    price = _offer_price(env, assets_content.home_price(
        home, _country(env)), "home")
    fees = _purchase_fees(price)
    if p.money >= price + fees:
        # cash buyers pay price + fees, exactly as the spec advertised
        # (Amendment 1 gate parity — the mortgage branch is only for
        # buyers who need the loan)
        _engine_call(engine.acquire_home, env, p, home_id=hid,
                     label=home["label"], tier=_a_tier(env), price=price,
                     funding="cash")
        return _result(events=[_event("assets", _asset_line(
            p, "bought_home", label=home["label"]), p)])
    deposit = int(round(price * product["deposit_fraction"]))
    principal = price - deposit
    rate = product["rate_bp_by_band"][
        assets_content.credit_band(p, env)]
    term = sorted(product["term_years"])[len(product["term_years"]) // 2]
    from src.game.features.assets.state import _scheduled_payment
    _engine_call(engine.acquire_home, env, p, home_id=hid,
                 label=home["label"], tier=_a_tier(env), price=price,
                 funding={"mortgage": {
                     "principal": principal, "annual_rate_bp": rate,
                     "term_years": term,
                     "payment_per_year": _scheduled_payment(
                         principal, rate, term)}})
    return _result(events=[_event("assets", _asset_line(
        p, "bought_home", label=home["label"]), p)])


def cmd_sell_home(context, p, payload, rng):
    env = _assets_env(context)
    owned = _owned_home(_assets_state(env), p)
    _check(owned is not None, "not_allowed", "you do not own a home")
    engine = _require_assets_engine()
    _engine_call(engine.sell_asset, env, p, asset_id=owned["asset_id"])
    return _result(events=[_event("assets", _asset_line(
        p, "sold_home", label=owned.get("label", "my home"),
        amount=owned.get("current_value", 0)), p)])


def cmd_take_loan(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    pid = (payload or {}).get("product_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "product_id must be a non-empty string")
    product = assets_content.loan_product(pid)
    _check(product is not None, "invalid_input",
           "unknown loan product: %r" % (pid,))
    amount = _require_int(payload, "amount", product["min_amount"],
                          product["max_amount"])
    ok, reason = _take_loan_gate(env, p, product)
    _check(ok, "not_allowed", reason)
    term = payload.get("term_years")
    if term is not None:
        term = _require_int(payload, "term_years", 1, 30)
        _check(term in product["term_years"], "invalid_input",
               "term must be one of %s" % product["term_years"])
    else:
        term = sorted(product["term_years"])[
            len(product["term_years"]) // 2]
    engine = _require_assets_engine()
    rate = product["rate_bp_by_band"][
        assets_content.credit_band(p, env)]
    loan_id = _engine_call(engine.take_loan, env, p, amount=amount,
                           kind=product["kind"], term_years=term,
                           rate_bp=rate, product={
                               "min_amount": product["min_amount"],
                               "max_amount": product["max_amount"],
                               "min_term_years": min(product["term_years"]),
                               "max_term_years": max(product["term_years"]),
                               "rate_bp": rate})
    if loan_id is not None:
        _asset_book(env)["loan_products"][product["product_id"]] = loan_id
    return _result(events=[_event("assets", _asset_line(
        p, "took_loan", label=product["label"].lower(),
        amount=amount), p)])


def cmd_repay_loan(context, p, payload, rng):
    env = _assets_env(context)
    loan_id = (payload or {}).get("loan_id")
    _check(isinstance(loan_id, str) and loan_id, "invalid_input",
           "loan_id must be a non-empty string")
    loan = (_assets_state(env).get("loans") or {}).get(loan_id)
    _check(loan is not None, "not_found", "no such loan")
    amount = _require_int(payload, "amount", 1, 10 ** 12)
    ok, reason = _repay_loan_gate(env, p, loan, amount)
    _check(ok, "not_allowed", reason)
    # Claude's ruling RETRACTED then re-issued via A's M5 amendment:
    # manual repayments post the per-call key fin:repay:{loan_id}:{n}
    # (envelope counter, undo-safe), so several repays in one year are
    # distinct legs — no same-year gate, no LedgerConflict possible.
    engine = _require_assets_engine()
    paid = _engine_call(engine.repay_loan, env, p, loan_id, amount)
    if paid is not None and loan.get("status") != "active":
        book = _asset_book(env)["loan_products"]
        for pid, lid in list(book.items()):
            if lid == loan_id:
                del book[pid]
    return _result(events=[_event("assets", _asset_line(
        p, "repaid_loan",
        label=(loan.get("kind") or "loan").replace("_", " "),
        amount=paid if paid is not None else amount), p)])


def cmd_buy_car(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    cid = (payload or {}).get("car_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "car_id must be a non-empty string")
    car = assets_content.car(cid)
    _check(car is not None, "invalid_input", "unknown car: %r" % (cid,))
    condition = (payload or {}).get("condition", "used")
    _check(condition in ("new", "used"), "invalid_input",
           "condition must be 'new' or 'used'")
    ok, reason = _buy_car_gate(env, p, car, condition)
    _check(ok, "not_allowed", reason)
    engine = _require_assets_engine()
    price = assets_content.car_price(car, _country(env), condition)
    asset_id = _engine_call(
        _register_fn(engine, "car"), env, p, car_id=cid,
        label=car["label"], price=price,
        age_years=0 if condition == "new" else 5)
    money = [_money("finance", "fin:buy:%s" % asset_id, "purchase", p,
                    "expenses", -price,
                    "Purchase: %s (%s)" % (car["label"], condition))]
    return _result(events=[_event("assets", _asset_line(
        p, "bought_car", label=car["label"], amount=price), p)],
        money_entries=money)


def cmd_sell_car(context, p, payload, rng):
    env = _assets_env(context)
    asset_id = (payload or {}).get("asset_id")
    _check(isinstance(asset_id, str) and asset_id, "invalid_input",
           "asset_id must be a non-empty string")
    car = (_assets_state(env).get("cars") or {}).get(asset_id)
    _check(car is not None, "not_found", "you do not own that car")
    engine = _require_assets_engine()
    _engine_call(engine.sell_asset, env, p, asset_id=asset_id)
    return _result(events=[_event("assets", _asset_line(
        p, "sold_car", label=car.get("label", "my car"),
        amount=car.get("current_value", 0)), p)])


def cmd_insure_car(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    asset_id = (payload or {}).get("asset_id")
    _check(isinstance(asset_id, str) and asset_id, "invalid_input",
           "asset_id must be a non-empty string")
    car = (_assets_state(env).get("cars") or {}).get(asset_id)
    _check(car is not None, "not_found", "you do not own that car")
    pid = (payload or {}).get("product_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "product_id must be a non-empty string")
    product = assets_content.insurance_product(pid)
    _check(product is not None and product["kind"] == "car_insurance",
           "invalid_input", "unknown insurance product: %r" % (pid,))
    _check(_car_insured(_assets_state(env), asset_id) is None,
           "not_allowed", "that car is already insured")
    engine = _require_assets_engine()
    catalogue_car = assets_content.car(car.get("catalogue_id")
                                       or car.get("car_id") or "")
    premium = assets_content.car_premium(
        product, catalogue_car or {"insurance_group": 2},
        car.get("current_value", 0), _country(env))
    _engine_call(engine.insure, env, p, asset_id, policy={
        "kind": "car_insurance", "product_id": pid,
        "premium_per_year": premium})
    return _result(events=[_event("assets", _asset_line(
        p, "insured_car", label=car.get("label", "my car"),
        amount=premium), p)])


def cmd_buy_possession(context, p, payload, rng):
    env = _assets_env(context)
    from src.game.content import assets as assets_content
    pid = (payload or {}).get("possession_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "possession_id must be a non-empty string")
    item = assets_content.possession(pid)
    _check(item is not None, "invalid_input",
           "unknown possession: %r" % (pid,))
    _check(getattr(p, "age", 0) >= item.get("min_age", 0),
           "not_allowed", "you are too young for that")
    price = assets_content.quote(item["base_price"], _country(env))
    _check(p.money >= price, "not_allowed", "cannot afford it")
    engine = _require_assets_engine()
    price = assets_content.quote(item["base_price"], _country(env))
    asset_id = _engine_call(
        _register_fn(engine, "possession"), env, p, possession_id=pid,
        label=item["label"], category=item["category"], price=price,
        heirloom=bool(item.get("heirloom")))
    money = [_money("finance", "fin:buy:%s" % asset_id, "purchase", p,
                    "expenses", -price,
                    "Purchase: %s" % item["label"])]
    return _result(events=[_event("assets", _asset_line(
        p, "bought_possession", label=item["label"], amount=price), p)],
        money_entries=money)


def cmd_sell_possession(context, p, payload, rng):
    env = _assets_env(context)
    asset_id = (payload or {}).get("asset_id")
    _check(isinstance(asset_id, str) and asset_id, "invalid_input",
           "asset_id must be a non-empty string")
    item = (_assets_state(env).get("possessions") or {}).get(asset_id)
    _check(item is not None, "not_found", "you do not own that")
    engine = _require_assets_engine()
    _engine_call(engine.sell_asset, env, p, asset_id=asset_id)
    return _result(events=[_event("assets", _asset_line(
        p, "sold_possession", label=item.get("label", "my things"),
        amount=item.get("current_value", 0)), p)])


_ASSET_SELF_ACTIONS = {
    "rent_home": cmd_rent_home,
    "end_tenancy": cmd_end_tenancy,
    "buy_home": cmd_buy_home,
    "sell_home": cmd_sell_home,
    "take_loan": cmd_take_loan,
    "repay_loan": cmd_repay_loan,
    "buy_car": cmd_buy_car,
    "sell_car": cmd_sell_car,
    "insure_car": cmd_insure_car,
    "buy_possession": cmd_buy_possession,
    "sell_possession": cmd_sell_possession,
}


def asset_specs(context):
    """C-owned M5 action specs (B's Assets tab renders these): one spec
    per available action with tier-adjusted known_costs, enabled+reason
    from the SAME gates the dispatcher checks. Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    if p.is_in_school():
        return []
    from src.game.content import assets as assets_content
    country = _country(env)
    state = _assets_state(env)
    person_cash = getattr(p, "money", 0)
    specs = []
    base = {"category": "assets", "limits": []}
    for home in assets_content.homes():
        if "rent" in home["tenure"]:
            ok, reason = _rent_gate(env, p, home)
            deposit, rent = _rent_quote(env, p, home)
            costs = [{"label": "Deposit", "amount": deposit}]
            if home.get("deposit_months", 0) != 1 or deposit != rent:
                costs.append({"label": "Rent per year", "amount": rent})
            specs.append({**base, "id": "rent_home",
                          "label": "Rent %s" % home["label"],
                          "home_id": home["home_id"], "enabled": ok,
                          "reason": reason, "known_costs": costs,
                          "condition_note": _condition_note(env, "rent")})
        if "buy" in home["tenure"]:
            ok, reason = _buy_home_gate(env, p, home)
            product = assets_content.loan_product("home_mortgage")
            price = _offer_price(env, assets_content.home_price(
                home, country), "home")
            deposit = int(round(price * product["deposit_fraction"]))
            # D finding: the preview must match the charge — A's
            # purchase leg covers deposit + fees, so the advertised
            # figure is deposit + purchase_fee(price)
            fees = _purchase_fees(price)
            costs = []
            if person_cash >= price + fees:
                costs.append({"label": "Price + fees", "amount": price
                              + fees})
            else:
                costs.append({"label": "Deposit + fees",
                              "amount": deposit + fees})
            specs.append({**base, "id": "buy_home",
                          "label": "Buy %s" % home["label"],
                          "home_id": home["home_id"], "enabled": ok,
                          "reason": reason, "known_costs": costs,
                          "condition_note": _condition_note(env, "home")})
    for car in assets_content.cars():
        for condition in ("used", "new"):
            price = assets_content.car_price(car, country, condition)
            ok, reason = _buy_car_gate(env, p, car, condition)
            word = "Used" if condition == "used" else "New"
            specs.append({**base, "id": "buy_car",
                          "label": "Buy %s %s" % (word.lower(),
                                                  car["label"]),
                          "car_id": car["car_id"], "condition": condition,
                          "enabled": ok, "reason": reason,
                          "known_costs": [{"label": "Price",
                                           "amount": price}]})
    for item in assets_content.possessions():
        price = assets_content.quote(item["base_price"], country)
        can_afford = p.money >= price
        specs.append({**base, "id": "buy_possession",
                      "label": "Buy %s" % item["label"],
                      "possession_id": item["possession_id"],
                      "enabled": can_afford and p.age >= item.get(
                          "min_age", 0),
                      "reason": None if can_afford else "cannot afford it",
                      "known_costs": [{"label": "Price",
                                       "amount": price}]})
    if _tenanted_home(state) is not None:
        specs.append({**base, "id": "end_tenancy",
                      "label": "End the tenancy", "enabled": True,
                      "reason": None, "known_costs": []})
    owned = _owned_home(state, p)
    if owned is not None:
        specs.append({**base, "id": "sell_home",
                      "label": "Sell %s" % owned.get("label",
                                                     "my home"),
                      "enabled": True, "reason": None, "known_costs": []})
    for car in (state.get("cars") or {}).values():
        # only cars this player currently owns are sellable/insurable
        # (quality guide §3: a sold car's record must not be advertised)
        if car.get("status") != "owned" or car.get("owner_id") not in (
                None, getattr(p, "person_id", None)):
            continue
        specs.append({**base, "id": "sell_car",
                      "label": "Sell %s" % car.get("label", "my car"),
                      "target_id": car.get("asset_id"),
                      "target_label": car.get("label"),
                      "asset_id": car.get("asset_id"), "enabled": True,
                      "reason": None, "known_costs": []})
        if _car_insured(state, car.get("asset_id")) is None:
            for product in assets_content.insurance_products():
                specs.append({**base, "id": "insure_car",
                              "label": "Insure %s (%s)" % (
                                  car.get("label", "my car"),
                                  product["label"]),
                              "asset_id": car.get("asset_id"),
                              "product_id": product["product_id"],
                              "enabled": True, "reason": None,
                              "known_costs": [{"label": "Premium per year",
                                               "amount": assets_content.car_premium(
                                                   product,
                                                   assets_content.car(
                                                       car.get("catalogue_id")
                                                       or car.get("car_id")
                                                       or "")
                                                   or {"insurance_group": 2},
                                                   car.get("current_value", 0),
                                                   country)}]})
    for product in assets_content.loan_products():
        if product["kind"] == "mortgage":
            continue
        ok, reason = _take_loan_gate(env, p, product)
        specs.append({**base, "id": "take_loan",
                      "label": "Take %s" % _indefinite_name(product["label"].lower()),
                      "product_id": product["product_id"], "enabled": ok,
                      "reason": reason,
                      "known_costs": [{"label": "Borrow",
                                       "amount": product["min_amount"]}]})
    for loan in (state.get("loans") or {}).values():
        if loan.get("status") != "active":
            continue
        remaining = loan.get("principal_remaining", 0)
        # same gate as dispatch (quality guide §3): an unaffordable
        # repayment is advertised disabled with the dispatch reason
        ok, reason = _repay_loan_gate(env, p, loan, remaining)
        specs.append({**base, "id": "repay_loan",
                      "label": "Repay %s (%s%d left)" % (
                          (loan.get("kind") or "loan").replace("_", " "),
                          "$", remaining),
                      "target_id": loan.get("loan_id"),
                      "target_label": (loan.get("kind") or "loan"
                                       ).replace("_", " "),
                      "loan_id": loan.get("loan_id"), "enabled": ok,
                      "reason": reason,
                      "known_costs": [{"label": "Outstanding balance",
                                       "amount": remaining}]})
    for item in (state.get("possessions") or {}).values():
        specs.append({**base, "id": "sell_possession",
                      "label": "Sell %s" % item.get("label", "my things"),
                      "asset_id": item.get("asset_id"), "enabled": True,
                      "reason": None, "known_costs": []})
    return specs


def _next_phase_after(phase_id, default="family_events"):
    """The phase that follows `phase_id` in A's PHASE_ORDER (fallback
    for the window before A wires the m5 phase in)."""
    try:
        from src.game.coordinator import PHASE_ORDER
        if phase_id in PHASE_ORDER:
            idx = PHASE_ORDER.index(phase_id)
            if idx + 1 < len(PHASE_ORDER):
                return PHASE_ORDER[idx + 1]
    except Exception:
        pass
    return default


def _owns_car(state):
    return any(c.get("status") == "owned"
               for c in (state.get("cars") or {}).values())


def m5_events_phase(context, rng):
    """Yearly M5 money events, TWO slots (D finding: one pool per year
    diluted car events below visibility — no breakdown in 12 years
    across 3 seeds):

    Slot 1 — car owners get a dedicated m5_car_ draw (breakdowns,
    bills, fines), served with `_keep_phase` so the phase re-runs after
    the resolve. Requires A's PHASE_ORDER wiring for the re-run.
    Slot 2 — the general m5_home_/m5_money_ draw.

    Cadence: a two-year cooldown per event id (not once-per-life), so
    breakdowns and bills recur."""
    from src.game import events as event_mod
    from src.game import rule_adapter
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict) and "graph" in env and
           "next_decision_num" in env, "invalid_input",
           "m5_events needs the game service context")
    player = env["player"]
    done = {"phase_id": _next_phase_after("m5_events"), "item_cursor": 0}
    if env.get("pending"):
        return _result(continuation=done)
    seen = env.setdefault("m5_seen", {})
    age = getattr(player, "age", 0)
    seen_ids = [eid for eid, seen_age in seen.items()
                if age - seen_age < 2]
    engine = event_mod.EventEngine(event_mod.load_event_files())
    v3_context = event_mod.GameContext(env, context._service)

    def _serve(ev, bindings):
        seen[ev["id"]] = age
        seq = env["next_decision_num"]
        env["next_decision_num"] += 1
        pending = event_mod.EventEngine.instantiate3(
            ev, seq, rng, v3_context, prebound=bindings)
        if pending.get("pre_effects"):
            rule_adapter.apply_effects_bundle(
                env, context._service, player, pending["pre_effects"],
                occurrence="%s:pre" % ev["id"],
                person_ids=pending.get("_pre_person_ids_extra") or [],
                journal_kind="event",
                outcome_text=pending["text"],
                audience=pending.get("audience") or "public",
                fact_id=pending.get("fact_id"))
            pending["pre_applied"] = True
        return pending

    if env.get("m5_car_slot_year") != age \
            and _owns_car(_assets_state(env)):
        ev, bindings = engine.sample_v3(
            rng, age, seen_ids, v3_context, prefixes=("m5_car_",),
            actor_id=player.person_id)
        if ev is not None:
            env["m5_car_slot_year"] = age
            pending = _serve(ev, bindings)
            result = _result(
                pending_decision=pending,
                continuation={"phase_id": "m5_events", "item_cursor": 0})
            result["_keep_phase"] = True
            return result

    ev, bindings = engine.sample_v3(
        rng, age, seen_ids, v3_context,
        prefixes=("m5_home_", "m5_money_"),
        actor_id=player.person_id)
    if ev is None:
        return _result(continuation=done)
    return _result(pending_decision=_serve(ev, bindings),
                   continuation=done)


# register the phase (same pattern as romance_events)
_PHASES["m5_events"] = m5_events_phase


# =============================================================== M6 PROJECTS
# Long projects & remembered consequences (Kimi C content slice).
# Catalogues live in src/game/content/projects; project/consequence
# STATE is A's env["projects"]/env["consequences"] (features/projects)
# and mutates ONLY through A's appliers. Commands follow the M5
# dialect: typed errors before mutation, single-source gates shared
# with project_specs, money through the one poster.
_PROJECT_ACTION_IDS = ("start_project", "add_hours", "abandon_project")

# C's advertisement of the engine's overcommit cost (A's numbers are
# authoritative; this text never quotes different figures)
TRADEOFF_NOTICE = ("over the 40 h weekly budget — costs health and "
                   "stress every year until back within budget")


def _project_line(player, situation, **fmt):
    """Project-beat journal line through C's frozen pick_year_line on
    the cosmetic stream (no-repeat window on the player object,
    envelope-riding)."""
    from src.game.content.journal import project_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = project_lines.lines_for(situation)
    recents = getattr(player, "_project_line_recents", None)
    if recents is None:
        recents = player._project_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _projects_env(context):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "project actions need the game service context")
    return env


def _projects_engine():
    try:
        from src.game.features import projects as engine
    except ImportError:
        return None
    return engine


def _require_projects_engine():
    engine = _projects_engine()
    _check(engine is not None, "not_allowed",
           "the projects engine has not reached this save yet")
    return engine


def _project_entries(env):
    projects_env = env.get("projects")
    if not isinstance(projects_env, dict):
        return {}
    return projects_env.get("entries") or {}


def _active_project(env, project_id, person=None):
    entry = _project_entries(env).get(project_id)
    if entry is None or entry.get("status") != "active":
        return None
    if person is not None and entry.get("owner_id") not in (
            None, getattr(person, "person_id", None)):
        return None
    return entry


def _resumable_entry(env, person, catalogue_id):
    """An ABANDONED project of this owner with the same catalogue id:
    A's start_project reactivates it (A Amendment 3/h), so C skips the
    second charge and labels the action a resume."""
    for entry in _project_entries(env).values():
        if entry.get("status") == "abandoned" \
                and entry.get("catalogue_id") == catalogue_id \
                and entry.get("owner_id") in (
                    None, getattr(person, "person_id", None)):
            return entry
    return None


def _start_project_gate(env, person, project, hours_per_week=None,
                        resume=False):
    """Single source for advertised specs AND dispatch (Codex #7: the
    specs call this with hours_per_week=None, skipping only the
    per-option check; a resume skips the price check — the instrument
    was already paid for). Pure read."""
    from src.game.content import projects as content
    age = getattr(person, "age", 0)
    if age < project.get("min_age", 0):
        return False, "you must be %d or older for that" \
            % project.get("min_age", 0)
    max_age = project.get("max_age")
    if max_age is not None and age > max_age:
        return False, "that is a project for a younger you"
    gate = content.trait_gate(project)
    if gate is not None:
        traits = set(getattr(person, "traits", None) or [])
        if not traits & set(gate["any_of"]):
            return False, gate["reason"]
    for entry in _project_entries(env).values():
        if entry.get("status") == "active" \
                and entry.get("catalogue_id") == project["project_id"] \
                and entry.get("owner_id") in (
                    None, getattr(person, "person_id", None)):
            return False, "that project is already active"
    if hours_per_week is not None \
            and hours_per_week not in content.hours_options(project):
        return False, "%d h/week is not an option for that project" \
            % hours_per_week
    if not resume:
        price = content.quote_price(project, env.get("country") or "")
        if price and person.money < price:
            return False, "cannot afford it"
    return True, None


def _tradeoff_needed(env, person, added_hours):
    """Single source for the budget crossing (specs AND dispatch read
    A's accessors, ruling 8 + Codex #6: free_hours, never the
    hardcoded 40; `added_hours` is the DELTA for re-budgeting, so
    reducing hours never needs a tradeoff)."""
    engine = _projects_engine()
    if engine is None or added_hours <= 0:
        return False
    committed = engine.committed_hours(env, person)
    return committed + added_hours > engine.free_hours(env, person)


def cmd_start_project(context, p, payload, rng):
    env = _projects_env(context)
    from src.game.content import projects as content
    cid = (payload or {}).get("catalogue_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "catalogue_id must be a non-empty string")
    project = content.project(cid)
    _check(project is not None, "invalid_input",
           "unknown project: %r" % (cid,))
    hours = _require_int(payload, "hours_per_week", 1, 24)
    _check(hours in content.hours_options(project), "invalid_input",
           "%d h/week is not an option for that project" % hours)
    resume = _resumable_entry(env, p, cid) is not None
    tradeoff = bool((payload or {}).get("tradeoff", False))
    ok, reason = _start_project_gate(env, p, project, hours,
                                     resume=resume)
    _check(ok, "not_allowed", reason)
    if _tradeoff_needed(env, p, hours) and not tradeoff:
        raise RuleError("not_allowed",
                        "over the weekly time budget — %s"
                        % TRADEOFF_NOTICE)
    engine = _require_projects_engine()
    _engine_call(engine.start_project, env, p, catalogue_id=cid,
                 label=project["label"], required=project["required"],
                 hours_per_week=hours, tradeoff=tradeoff)
    price = 0 if resume else content.quote_price(
        project, env.get("country") or "")
    money = []
    if price:
        money.append(_money("projects", "proj:start:%s" % cid, "start",
                            p, "expenses", -price,
                            "Project start: %s" % project["label"]))
    return _result(events=[_event("projects", _project_line(
        p, "restarted" if resume else "started",
        label=project["label"]), p)], money_entries=money)


def cmd_add_hours(context, p, payload, rng):
    env = _projects_env(context)
    from src.game.content import projects as content
    project_id = (payload or {}).get("project_id")
    _check(isinstance(project_id, str) and project_id, "invalid_input",
           "project_id must be a non-empty string")
    entry = _active_project(env, project_id, p)
    _check(entry is not None, "not_found",
           "no such active project")
    hours = _require_int(payload, "hours_per_week", 1, 24)
    project = content.project(entry.get("catalogue_id"))
    _check(project is not None, "not_found", "unknown project catalogue")
    _check(hours in content.hours_options(project), "invalid_input",
           "%d h/week is not an option for that project" % hours)
    tradeoff = bool((payload or {}).get("tradeoff", False))
    # Codex #6: the budget check is on the DELTA — reducing hours is
    # always free of the tradeoff requirement
    added = hours - entry.get("hours_per_week", 0)
    if _tradeoff_needed(env, p, added) and not tradeoff:
        raise RuleError("not_allowed",
                        "over the weekly time budget — %s"
                        % TRADEOFF_NOTICE)
    engine = _require_projects_engine()
    _engine_call(engine.add_hours, env, p, project_id, hours,
                 tradeoff=tradeoff)
    return _result(events=[_event("projects", _project_line(
        p, "progress_year", label=entry.get("label",
                                            project["label"])), p)])


def cmd_abandon_project(context, p, payload, rng):
    env = _projects_env(context)
    from src.game.content import projects as content
    project_id = (payload or {}).get("project_id")
    _check(isinstance(project_id, str) and project_id, "invalid_input",
           "project_id must be a non-empty string")
    entry = _active_project(env, project_id, p)
    _check(entry is not None, "not_found",
           "no such active project")
    engine = _require_projects_engine()
    _engine_call(engine.abandon_project, env, p, project_id)
    project = content.project(entry.get("catalogue_id"))
    label = entry.get("label", project["label"] if project
                      else "the project")
    hook = content.abandon_hook(project) if project else None
    if hook:
        # a second abandonment in a later year must not re-record the
        # same chain — but the guard is per LIFE (Codex R3): keyed by
        # (owner_id, source_key), so a parent's abandonment never
        # suppresses the heir's own remembered consequence
        existing = ((env.get("consequences") or {})
                    .get("entries") or {}).values()
        if not any(c.get("source_key") == hook["source_key"]
                   and c.get("owner_id", p.person_id) == p.person_id
                   for c in existing):
            cons = _engine_call(engine.record_consequence, env, p,
                                source_key=hook["source_key"],
                                due_age_offset=hook["due_age_offset"],
                                effects=hook["effects"],
                                journal_text=hook["journal_text"])
            _check(cons is not None, "invalid_input",
                   "could not record the abandonment consequence")
    return _result(events=[_event("projects", _project_line(
        p, "abandoned", label=label), p)])


_PROJECT_SELF_ACTIONS = {
    "start_project": cmd_start_project,
    "add_hours": cmd_add_hours,
    "abandon_project": cmd_abandon_project,
}


def project_specs(context):
    """C-owned M6 action specs (B's Projects module renders these):
    one start_project spec per catalogue entry (hours_options inline),
    one add_hours/abandon_project per active project. Budget figures
    read A's committed_hours accessor (ruling 8), never the
    projection. Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    from src.game.content import projects as content
    country = env.get("country") or ""
    specs = []
    base = {"category": "projects", "limits": []}
    engine = _projects_engine()
    for project in content.projects():
        # Codex #7: the spec reuses the COMMAND gate (hours=None skips
        # only the per-option check), so a spec is disabled with the
        # dispatch reason whenever the command would refuse — parity
        # at $0 / exact price / $1 short. A resumable abandoned record
        # (A Amendment 3/h) advertises as a free "Resume".
        resume_entry = _resumable_entry(env, p, project["project_id"])
        ok, reason = _start_project_gate(env, p, project, None,
                                         resume=resume_entry
                                         is not None)
        price = 0 if resume_entry is not None else \
            content.quote_price(project, country)
        costs = [{"label": "Cost", "amount": price}] if price else []
        spec = {**base, "id": "start_project",
                "label": "%s %s" % ("Resume" if resume_entry
                                    else "Start", project["label"]),
                "catalogue_id": project["project_id"],
                "resume": resume_entry is not None,
                "hours_options": content.hours_options(project),
                "enabled": ok, "reason": reason,
                "known_costs": costs}
        if engine is not None and ok:
            for h in content.hours_options(project):
                if _tradeoff_needed(env, p, h):
                    spec["tradeoff_notice"] = TRADEOFF_NOTICE
                    break
        specs.append(spec)
    for entry in _project_entries(env).values():
        if entry.get("status") != "active" or entry.get("owner_id") \
                not in (None, getattr(p, "person_id", None)):
            continue
        project = content.project(entry.get("catalogue_id"))
        label = entry.get("label", project["label"] if project
                          else "the project")
        pid = entry.get("project_id")
        specs.append({**base, "id": "add_hours",
                      "label": "Change hours on %s" % label,
                      "target_id": pid, "target_label": label,
                      "project_id": pid, "enabled": True, "reason": None,
                      "known_costs": [],
                      "hours_options": content.hours_options(project)
                      if project else []})
        abandon = {**base, "id": "abandon_project",
                   "label": "Abandon %s" % label, "target_id": pid,
                   "target_label": label, "project_id": pid,
                   "enabled": True, "reason": None, "known_costs": []}
        hook = content.abandon_hook(project) if project else None
        if hook:
            abandon["reason"] = "progress is kept, but it may come " \
                "back to you"
        specs.append(abandon)
    return specs


def m6_outcomes_phase(context, rng):
    """Yearly completion-outcome slot: serves at most ONE prj_out_*
    v3 event — a completed project's outcome that C has not served
    this life (the project_done leaf reads A's env["projects"] plus
    C's env["m6_outcomes_served"], ruling 7). Runs after A's
    `projects` phase; A wires PHASE_ORDER."""
    from src.game import events as event_mod
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict) and "graph" in env and
           "next_decision_num" in env, "invalid_input",
           "m6_outcomes needs the game service context")
    player = env["player"]
    done = {"phase_id": _next_phase_after("m6_outcomes"), "item_cursor": 0}
    if env.get("pending"):
        return _result(continuation=done)
    engine = event_mod.EventEngine(event_mod.load_event_files())
    v3_context = event_mod.GameContext(env, context._service)
    ev, bindings = engine.sample_v3(
        rng, getattr(player, "age", 0), [], v3_context,
        prefixes=("prj_out_",), actor_id=player.person_id)
    if ev is None:
        return _result(continuation=done)
    # per-life served marking (Codex R2): keyed by person_id so a
    # parent's served outcomes never suppress the heir's own
    served = env.setdefault("m6_outcomes_served", {})
    if not isinstance(served, dict):
        served = env["m6_outcomes_served"] = {}
    life_served = served.setdefault(player.person_id, [])
    seq = env["next_decision_num"]
    env["next_decision_num"] += 1
    pending = event_mod.EventEngine.instantiate3(
        ev, seq, rng, v3_context, prebound=bindings)
    ref = ev["id"]
    life_served.append(ref)
    return _result(pending_decision=pending, continuation=done)


# register the phase (same pattern as m5_events)
_PHASES["m6_outcomes"] = m6_outcomes_phase

# =============================================================== M7 PLACES
# Places & everyday life content rules (Kimi C). Catalogues live in
# src/game/content/places; place/pet/licence STATE is A's
# env["places"]/env["pets"]/env["licences"] (features/places) and
# mutates ONLY through A's appliers. Commands follow the M5/M6
# dialect: typed errors before mutation, single-source gates shared
# with place_specs, money only through the one poster, the fixed 18+
# nightlife rule, price variation ONLY via the M5 tier multiplier
# (ruling 1 - no exchange rates).
_PLACE_ACTION_IDS = (
    "move_city", "adopt_pet", "rehome_pet", "pet_care",
    "licence_test", "book_holiday", "nightlife_visit",
)


def _place_line(player, situation, **fmt):
    """Place-beat journal line through C's frozen pick_year_line on
    the cosmetic stream."""
    from src.game.content.journal import place_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = place_lines.lines_for(situation)
    recents = getattr(player, "_place_line_recents", None)
    if recents is None:
        recents = player._place_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _pet_line(player, situation, **fmt):
    from src.game.content.journal import pet_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = pet_lines.lines_for(situation)
    recents = getattr(player, "_pet_line_recents", None)
    if recents is None:
        recents = player._pet_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _mid_sentence(label):
    """Lower-case a leading indefinite/definite article so catalogue
    titles read correctly inside a sentence template ('Book A week at
    the beach' -> 'Book a week at the beach')."""
    for article in ("A ", "An ", "The "):
        if label.startswith(article):
            return article.strip().lower() + " " + label[len(article):]
    return label


def _places_env(context):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "place actions need the game service context")
    return env


def _local_quote(env, person, base):
    """M7 Amendment 1: price = round(quote(base, residence_country)
    x city.living_cost_multiplier), through A's local_price accessor
    ONLY (Codex R3: no silent fallback — accessor errors propagate;
    C never re-implements the arithmetic). A $0 base stays free; the
    engine-absent path keeps the plain M5 creator-country quote so
    content loads standalone."""
    if not base:
        return 0
    engine = _places_engine()
    if engine is not None:
        return int(engine.local_price(env, person, base))
    from src.game.content import places as places_content
    return places_content.quote(base, env.get("country") or "")


def _places_engine():
    try:
        from src.game.features import places as engine
    except ImportError:
        return None
    return engine


def _offer_price(env, quoted, kind):
    """M13 (freeze 2/3): scale a NEW quote by the world snapshot through
    A's offer_price — the only new-quote authority. An env without a
    world block (pre-migration save, standalone content load) keeps the
    unadjusted quote; steady state changes nothing."""
    if not isinstance(env, dict) or not isinstance(env.get("world"), dict):
        return quoted
    from src.game.features import world as _world_engine
    return _world_engine.offer_price(env, quoted, kind)


def _condition_note(env, kind):
    """M13 (freeze 4): the verbatim reason line for a quoted price, or
    None in steady / without a world block."""
    if not isinstance(env, dict) or not isinstance(env.get("world"), dict):
        return None
    from src.game.features import world as _world_engine
    return _world_engine.price_note(env, kind)


def _rent_quote(env, person, home):
    """M13: the advertised rent/deposit pair for a listing — base tier
    quote adjusted by the world snapshot, deposit derived from the
    ALREADY-ADJUSTED rent (freeze 3). Single source for gates, dispatch
    and specs so all three show the same number."""
    from src.game.content import assets as assets_content
    base = assets_content.home_rent(home, _country(env))
    rent = _offer_price(env, base, "rent")
    deposit = rent * home.get("deposit_months", 1) // 12
    return deposit, rent


def _require_places_engine():
    engine = _places_engine()
    _check(engine is not None, "not_allowed",
           "the places engine has not reached this save yet")
    return engine


def _residence_city(env):
    places_env = env.get("places")
    if isinstance(places_env, dict):
        res = places_env.get("residence")
        if isinstance(res, dict) and res.get("city_id"):
            return res["city_id"]
    # A section 8: residence resolves lazily to the creator country's
    # first city - mirror that fallback for gates before A lands
    try:
        from src.game.content import places as places_content
        home = env.get("country") or ""
        for c in places_content.cities():
            if c["country"] == home:
                return c["city_id"]
    except Exception:
        pass
    return None


def _pet_entries(env):
    pets_env = env.get("pets")
    if isinstance(pets_env, dict):
        return pets_env.get("entries") or {}
    return {}


def _licence_stage_now(env, person, licence_id):
    """The stored stage through A's accessor (entries are keyed per
    owner — raw dict reads miss the composite key)."""
    engine = _places_engine()
    if engine is None:
        return "none"
    try:
        if engine.licence_stage(env, person, licence_id,
                                level="full"):
            return "full"
        if engine.licence_stage(env, person, licence_id,
                                level="learner"):
            return "learner"
    except Exception:
        pass
    return "none"


def _licence_attempts_used(env, person, licence_id):
    engine = _places_engine()
    if engine is not None:
        try:
            from src.game.features.places.licences import \
                attempts_used_this_year
            return attempts_used_this_year(env, person, licence_id)
        except Exception:
            pass
    turn = env.get("turn", {}).get("turn_id")
    env_l = env.get("licences")
    if isinstance(env_l, dict):
        for entry in (env_l.get("entries") or {}).values():
            if entry.get("licence_id") == licence_id and entry.get(
                    "owner_id") in (None, getattr(
                        person, "person_id", None)):
                return dict((entry.get("attempts") or {}).get(turn)
                            or {})
    return {"theory": 0, "practical": 0}


def _household_count(env, person):
    """The moving party: player + visible household (partner +
    children)."""
    n = 1
    n += len(getattr(person, "children", None) or [])
    if getattr(person, "partner", None) is not None:
        n += 1
    return n


def _move_cost(env, person, city):
    from src.game.content import places as places_content
    table = places_content.load_moving()
    current = places_content.city(_residence_city(env) or "")
    abroad = current is None or current["country"] != city["country"]
    if not abroad:
        return _local_quote(env, person, table["same_country"]["base"])
    base = _local_quote(env, person, table["abroad"]["base"])
    members = _household_count(env, person)
    per = _local_quote(env, person, table["abroad"]["per_family_member"])
    return base + per * max(0, members - 1)


def _move_gate(env, person, city):
    """Single source for the move spec AND dispatch (Codex #4):
    DELEGATES to A's move_eligibility probe (A landed it for Codex
    #2) with the mirrored fallback only while the engine is absent.
    C adds nothing here — the cost check lives in cmd/specs on top."""
    engine = _places_engine()
    if engine is not None:
        try:
            ok, reason = engine.move_eligibility(
                env, person, city["city_id"])
            if reason is None and not ok:
                reason = "unknown city"
            return ok, reason
        except Exception:
            pass
    current = _residence_city(env)
    if city["city_id"] == current:
        return False, "that is already your home"
    if getattr(person, "age", 0) < 18:
        return False, "you must be 18 or older to move on your own"
    requirements = city.get("move_requirements") or {}
    min_cash = int(requirements.get("min_cash") or 0)
    if person.money < min_cash:
        return False, "you need $%s saved to make the move" \
            % format(min_cash, ",")
    visa = requirements.get("visa", "none")
    if visa == "job_offer":
        try:
            from src.game.features.careers import core as careers_core
            assignment = careers_core.active_assignment(
                env, person.person_id)
            tags = set(city.get("job_tags") or [])
            ok = False
            if assignment is not None and tags:
                roles, _ = careers_core.data()
                role = roles.get(assignment.get("role_id")) or {}
                ok = role.get("path") in tags
        except Exception:
            ok = False
        if not ok:
            return False, "you need a job offer in that city to " \
                "get a visa"
    elif visa == "family":
        close = False
        for rel in getattr(person, "relations", []) or []:
            if type(rel).__name__ in ("Parent", "Sibling", "Partner",
                                      "Child"):
                close = True
                break
        if not close:
            return False, "you need family there to get a visa"
    return True, None


def cmd_move_city(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    cid = (payload or {}).get("city_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "city_id must be a non-empty string")
    city = places_content.city(cid)
    _check(city is not None, "invalid_input", "unknown city: %r" % (cid,))
    ok, reason = _move_gate(env, p, city)
    _check(ok, "not_allowed", reason)
    cost = _move_cost(env, p, city)
    _check(p.money >= cost, "not_allowed",
           "cannot afford the move (%d needed)" % cost)
    engine = _require_places_engine()
    _engine_call(engine.move_residence, env, p, city_id=cid)
    money = [_money("places", "m7:move:%s" % cid, "move", p,
                    "expenses", -cost,
                    "Move to %s" % city["label"])]
    return _result(events=[_event("places", _place_line(
        p, "moved", label=city["label"]), p)], money_entries=money)


def _renting_pets_banned(env):
    from src.game.content import assets as assets_content
    state = env.get("assets") or {}
    for h in (state.get("homes") or {}).values():
        if h.get("tenancy"):
            home = assets_content.home(h.get("catalogue_id") or "")
            if home is not None and home.get("pets_allowed") is False:
                return True
    return False


def _adopt_pet_gate(env, person, entry):
    """Single source for the adopt_pet spec AND dispatch (B finding
    1, Codex #4): mirrors A's frozen age rule (16 solo, 8 with a
    living household parent) and housing rule (A's own
    has_pet_housing accessor), with A's exact refusal reasons, plus
    the fee check."""
    from src.game.content import places as places_content
    min_age = int(entry.get("min_age") or 16)
    effective = 8 if _household_has_parent(person) else min_age
    if getattr(person, "age", 0) < effective:
        return False, "you must be at least %d to adopt a pet" \
            % effective
    if entry.get("housing_gate") == "no_rental_ban":
        engine = _places_engine()
        if engine is not None:
            try:
                if not engine.has_pet_housing(env, person):
                    return False, "your current home does not " \
                        "allow pets"
            except Exception:
                if _renting_pets_banned(env):
                    return False, "your current home does not " \
                        "allow pets"
        elif _renting_pets_banned(env):
            return False, "your current home does not allow pets"
    fee = _local_quote(env, person, entry["adoption_fee"])
    if person.money < fee:
        return False, "cannot afford it"
    return True, None


def _household_has_parent(player):
    """Mirror of A's pets._household_has_parent (kept in sync until
    A exports the probe): any living Parent in the relation list."""
    from src.people.classes.parent import Parent
    for rel in getattr(player, "relations", []) or []:
        if isinstance(rel, Parent):
            return True
    return False


def cmd_adopt_pet(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    sid = (payload or {}).get("species_id")
    _check(isinstance(sid, str) and sid, "invalid_input",
           "species_id must be a non-empty string")
    entry = places_content.pet_species(sid)
    _check(entry is not None, "invalid_input",
           "unknown species: %r" % (sid,))
    name = (payload or {}).get("name")
    _check(isinstance(name, str) and name.strip() and len(name) <= 24,
           "invalid_input", "name must be 1-24 characters")
    ok, reason = _adopt_pet_gate(env, p, entry)
    _check(ok, "not_allowed", reason)
    fee = _local_quote(env, p, entry["adoption_fee"])
    engine = _require_places_engine()
    _engine_call(engine.adopt_pet, env, p, species_id=sid,
                 name=name.strip())
    money = []
    if fee:
        money.append(_money("places", "m7:pet:adopt:%s" % sid, "adopt",
                            p, "expenses", -fee,
                            "Adopted %s" % entry["label"]))
    return _result(events=[_event("places", _pet_line(
        p, "adopted", name=name.strip(), label=entry["label"]), p)],
        money_entries=money)


def cmd_rehome_pet(context, p, payload, rng):
    env = _places_env(context)
    pet_id = (payload or {}).get("pet_id")
    _check(isinstance(pet_id, str) and pet_id, "invalid_input",
           "pet_id must be a non-empty string")
    entry = _pet_entries(env).get(pet_id)
    _check(entry is not None, "not_found", "no such pet")
    _check(entry.get("status") == "alive", "not_allowed",
           "that pet is no longer with you")
    engine = _require_places_engine()
    _engine_call(engine.rehome_pet, env, p, pet_id)
    return _result(events=[_event("places", _pet_line(
        p, "goodbye", name=entry.get("name", "my pet"),
        label=entry.get("label", "pet")), p)])


def cmd_pet_care(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    pet_id = (payload or {}).get("pet_id")
    _check(isinstance(pet_id, str) and pet_id, "invalid_input",
           "pet_id must be a non-empty string")
    entry = _pet_entries(env).get(pet_id)
    _check(entry is not None, "not_found", "no such pet")
    _check(entry.get("status") == "alive", "not_allowed",
           "that pet is no longer with you")
    kind = (payload or {}).get("kind")
    options = places_content.care_options()
    _check(kind in options, "invalid_input",
           "kind must be one of %s" % sorted(options))
    cost = _local_quote(env, p, options[kind])
    _check(p.money >= cost, "not_allowed", "cannot afford it")
    engine = _require_places_engine()
    year = getattr(p, "age", 0)
    label = places_content.care_labels().get(kind, kind)
    money = [_money("places", "m7:pet:care:%s:%s:%s"
                    % (pet_id, year, kind),
                    "care", p, "expenses", -cost,
                    "%s: %s" % (label, entry.get("name", pet_id)))]
    return _result(events=[_event("places", _pet_line(
        p, "vet_year", name=entry.get("name", "my pet"),
        label=entry.get("label", "pet")), p)], money_entries=money)


def _licence_gate(env, person, entry, stage):
    """Single source for the licence spec AND dispatch (Codex #4):
    stage order (theory before practical), the smarts floor for
    theory, the age ladder, and the annual attempt cap — all with
    the dispatch reasons."""
    age = getattr(person, "age", 0)
    stage_now = _licence_stage_now(env, person, entry["licence_id"])
    if stage == "theory":
        if stage_now != "none":
            return False, "you have already passed the theory"
        if age < entry["learner_min_age"]:
            return False, "you must be %d or older to start" \
                % entry["learner_min_age"]
        if getattr(person, "smarts", 0) < entry["theory"]["min_smarts"]:
            return False, "study more before you sit the theory"
    else:
        if stage_now == "full":
            return False, "you already hold a full licence"
        if stage_now != "learner":
            return False, "you must hold a learner licence first"
        if age < entry["full_min_age"]:
            return False, "you must be %d or older for the practical" \
                % entry["full_min_age"]
    used = _licence_attempts_used(env, person,
                                  entry["licence_id"]).get(stage, 0)
    if used >= entry["practical"]["attempts_per_year"]:
        return False, "no %s attempts left this year" % stage
    fee = None
    return True, None


def cmd_licence_test(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    lid = (payload or {}).get("licence_id")
    _check(isinstance(lid, str) and lid, "invalid_input",
           "licence_id must be a non-empty string")
    entry = places_content.licence(lid)
    _check(entry is not None, "invalid_input",
           "unknown licence: %r" % (lid,))
    stage = (payload or {}).get("stage")
    _check(stage in ("theory", "practical"), "invalid_input",
           "stage must be 'theory' or 'practical'")
    ok, reason = _licence_gate(env, p, entry, stage)
    _check(ok, "not_allowed", reason)
    fee = _local_quote(env, p, entry[stage]["fee"])
    _check(p.money >= fee, "not_allowed", "cannot afford it")
    # Codex #6: the outcome is a REAL draw on the command's seeded
    # rng, stored through A — either way the fee posts exactly once
    # and the journal tells the truth
    draw_rng = rng if rng is not None else __import__("random")
    passed = draw_rng.random() < entry[stage]["pass_chance"]
    engine = _require_places_engine()
    _engine_call(engine.record_licence_attempt, env, p, lid, stage,
                 bool(passed))
    # n = this year's attempt count for the frozen occurrence key
    n = _licence_attempts_used(env, p, lid).get(stage, 1)
    money = [_money("places", "m7:licence:%s:%s:%d" % (lid, stage, n),
                    stage, p, "expenses", -fee,
                    "%s test: %s (attempt %d)"
                    % (stage.capitalize(), entry["label"], n))]
    return _result(events=[_event("places", _place_line(
        p, "licence_passed" if passed else "licence_failed",
        label="%s %s" % (entry["label"], stage)), p)],
        money_entries=money)


def cmd_book_holiday(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    pid = (payload or {}).get("package_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "package_id must be a non-empty string")
    entry = places_content.package(pid)
    _check(entry is not None, "invalid_input",
           "unknown package: %r" % (pid,))
    _check(getattr(p, "age", 0) >= entry.get("min_age", 0),
           "not_allowed", "you are too young for that trip")
    _check(_residence_city(env) is not None, "not_allowed",
           "settle somewhere first")
    cost = _local_quote(env, p, entry["base_price"])
    _check(p.money >= cost, "not_allowed", "cannot afford it")
    # ruling 6: state.trip is STRUCK - C keeps its own holiday
    # content state; the m7_events phase serves the package's
    # events_while_away from this record. Codex #7: the booking is
    # owned by THIS life; a successor never inherits the trip.
    env["m7_trip"] = {"package_id": pid,
                      "owner_id": p.person_id,
                      "booked_turn": env.get("turn", {})
                      .get("turn_id"),
                      "booked_age": getattr(p, "age", 0),
                      "events_served": []}
    money = [_money("places", "m7:holiday:%s" % pid, "holiday", p,
                    "expenses", -cost, "Holiday: %s" % entry["label"])]
    return _result(events=[_event("places", _place_line(
        p, "moved", label="booked %s" % _mid_sentence(
            entry["label"])), p)], money_entries=money)


def cmd_nightlife_visit(context, p, payload, rng):
    env = _places_env(context)
    from src.game.content import places as places_content
    vid = (payload or {}).get("venue_id")
    _check(isinstance(vid, str) and vid, "invalid_input",
           "venue_id must be a non-empty string")
    entry = places_content.venue(vid)
    _check(entry is not None, "invalid_input",
           "unknown venue: %r" % (vid,))
    # the fixed 18+ rule (ruling 2, M4 Amendment 1 pattern)
    _check(getattr(p, "age", 0) >= 18, "not_allowed",
           "you must be 18 or older to go out there")
    _check(_residence_city(env) in entry["city_gate"], "not_allowed",
           "there is no such place in your city")
    cost = _local_quote(env, p, entry["cover_charge"])
    _check(p.money >= cost, "not_allowed", "cannot afford it")
    money = []
    if cost:
        money.append(_money("places", "m7:night:%s" % vid, "cover", p,
                            "expenses", -cost,
                            "Night out: %s" % entry["label"]))
    return _result(events=[_event("places", _place_line(
        p, "moved", label="a night at %s" % entry["label"]), p)],
        money_entries=money)


_PLACE_SELF_ACTIONS = {
    "move_city": cmd_move_city,
    "adopt_pet": cmd_adopt_pet,
    "rehome_pet": cmd_rehome_pet,
    "pet_care": cmd_pet_care,
    "licence_test": cmd_licence_test,
    "book_holiday": cmd_book_holiday,
    "nightlife_visit": cmd_nightlife_visit,
}


def place_specs(context):
    """C-owned M7 action specs (B renders these; move eligibility is
    deliberately spec-advertised, not projected - A section 9).
    Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    from src.game.content import places as places_content
    specs = []
    base = {"category": "places", "limits": []}
    current = _residence_city(env)
    for city in places_content.cities():
        cost = _move_cost(env, p, city)
        ok, reason = _move_gate(env, p, city)
        if ok and p.money < cost:
            ok, reason = False, "cannot afford the move (%d needed)" \
                % cost
        specs.append({**base, "id": "move_city",
                      "label": "Move to %s" % city["label"],
                      "city_id": city["city_id"],
                      "visa": city["move_requirements"]["visa"],
                      "enabled": ok, "reason": reason,
                      "known_costs": [{"label": "Moving costs",
                                       "amount": cost}]})
    labels = places_content.care_labels()
    for sp in places_content.species():
        ok, reason = _adopt_pet_gate(env, p, sp)
        fee = _local_quote(env, p, sp["adoption_fee"])
        costs = ([{"label": "Adoption fee", "amount": fee}]
                 if fee else [])
        specs.append({**base, "id": "adopt_pet",
                      "label": "Adopt %s" % _indefinite_name(sp["label"].lower()),
                      "species_id": sp["species_id"],
                      "min_age": sp["min_age"], "enabled": ok,
                      "reason": reason, "known_costs": costs,
                      "inputs": [{"id": "name", "type": "text",
                                  "label": "Name", "required": True,
                                  "max": 24}]})
    for pet_id, pet in _pet_entries(env).items():
        if pet.get("status") != "alive" \
                or pet.get("owner_id") not in (
                    None, getattr(p, "person_id", None)):
            continue
        specs.append({**base, "id": "rehome_pet",
                      "label": "Rehome %s" % pet.get("name", "pet"),
                      "target_id": pet_id,
                      "target_label": pet.get("name"),
                      "pet_id": pet_id, "enabled": True, "reason": None,
                      "known_costs": []})
        for kind, price in places_content.care_options().items():
            cost = _local_quote(env, p, price)
            specs.append({**base, "id": "pet_care",
                          "label": "%s for %s" % (labels.get(
                              kind, kind.capitalize()),
                                                  pet.get("name",
                                                          "pet")),
                          "target_id": pet_id,
                          "target_label": pet.get("name"),
                          "pet_id": pet_id, "kind": kind,
                          "enabled": p.money >= cost,
                          "reason": None if p.money >= cost
                          else "cannot afford it",
                          "known_costs": [{"label": kind.capitalize(),
                                           "amount": cost}]})
    for l in places_content.licences():
        fee_by_stage = {stage: _local_quote(env, p, l[stage]["fee"])
                        for stage in ("theory", "practical")}
        for stage in ("theory", "practical"):
            ok, reason = _licence_gate(env, p, l, stage)
            if ok and p.money < fee_by_stage[stage]:
                ok, reason = False, "cannot afford it"
            specs.append({**base, "id": "licence_test",
                          "label": "Sit the %s (%s)" % (
                              stage, l["label"][0].lower()
                              + l["label"][1:]),
                          "licence_id": l["licence_id"], "stage": stage,
                          "enabled": ok, "reason": reason,
                          "known_costs": [{"label": "%s fee" % stage,
                                           "amount": fee_by_stage[
                                               stage]}]})
    for pkg in places_content.packages():
        cost = _local_quote(env, p, pkg["base_price"])
        age = getattr(p, "age", 0)
        if age < pkg.get("min_age", 0):
            ok, reason = False, "you are too young for that trip"
        elif _residence_city(env) is None:
            # same residence check as cmd_book_holiday (Codex BUG 1:
            # advertised != dispatched for a homeless player)
            ok, reason = False, "settle somewhere first"
        elif p.money < cost:
            ok, reason = False, "cannot afford it"
        else:
            ok, reason = True, None
        specs.append({**base, "id": "book_holiday",
                      "label": "Book %s" % _mid_sentence(
                          pkg["label"]),
                      "package_id": pkg["package_id"], "enabled": ok,
                      "reason": reason,
                      "known_costs": [{"label": "Trip",
                                       "amount": cost}]})
    for v in places_content.venues():
        cost = _local_quote(env, p, v["cover_charge"])
        age = getattr(p, "age", 0)
        if age < 18:
            ok, reason = False, "you must be 18 or older to go out " \
                                "there"
        elif current not in v["city_gate"]:
            ok, reason = False, "there is no such place in your city"
        elif p.money < cost:
            ok, reason = False, "cannot afford it"
        else:
            ok, reason = True, None
        specs.append({**base, "id": "nightlife_visit",
                      "label": "A night at %s" % v["label"],
                      "venue_id": v["venue_id"], "enabled": ok,
                      "reason": reason,
                      "known_costs": ([{"label": "Cover charge",
                                        "amount": cost}] if cost
                                      else [])})
    return specs


def _memory_slot(env, person):
    """The remembered-consequence slot (BACKLOG: 6 chains at weight 1
    in a 207-event pool meant ~41% of lives never saw one). Returns
    (state_dict, served_ids, due) where due means at most one chain
    every 3 years per life, tracked per person like the outcome
    markers."""
    state = env.setdefault("m6_mem_state", {})
    if not isinstance(state, dict):
        state = env["m6_mem_state"] = {}
    pid = getattr(person, "person_id", None)
    mine = state.setdefault(pid, {"last": None})
    served_env = env.get("m6_mem_served")
    if not isinstance(served_env, dict):
        served_env = env["m6_mem_served"] = {}
    served = served_env.setdefault(pid, [])
    age = getattr(person, "age", 0)
    due = mine.get("last") is None or age - mine["last"] >= 3
    return mine, served, due


def m7_events_phase(context, rng):
    """Yearly M7 slot (after m6_outcomes, before family_events -
    ruling 9), served through the single v3 dispatch path. Trip
    events named by a booked holiday package are served FIRST while
    the trip record is open (A's places.serve_trip_event marks them);
    m7_pet_rainbow_day is excluded - A's pet-death seam serves it
    (ruling 10: a quiet moment, never from the general pool).
    Cadence: two-year cooldown per event id, so everyday life
    recurs without spam."""
    from src.game import events as event_mod
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict) and "graph" in env and
           "next_decision_num" in env, "invalid_input",
           "m7_events needs the game service context")
    player = env["player"]
    done = {"phase_id": _next_phase_after("m7_events"), "item_cursor": 0}
    if env.get("pending"):
        return _result(continuation=done)
    seen_env = env.setdefault("m7_seen", {})
    if not isinstance(seen_env, dict):
        seen_env = env["m7_seen"] = {}
    seen = seen_env.setdefault(player.person_id, {})
    age = getattr(player, "age", 0)
    seen_ids = [eid for eid, seen_age in seen.items()
                if age - seen_age < 2]
    seen_ids.append("m7_pet_rainbow_day")  # A's death seam owns it
    # chain events plant per-life consequences (A's store dedups the
    # source_key): exclude every chain this life already served
    mem_state, mem_served, mem_due = _memory_slot(env, player)
    seen_ids.extend(mem_served)
    engine = event_mod.EventEngine(event_mod.load_event_files())
    v3_context = event_mod.GameContext(env, context._service)
    trip = env.get("m7_trip")
    if isinstance(trip, dict) and trip.get("owner_id") not in (
            None, player.person_id):
        # Codex #7: the predecessor's unfinished booking expires with
        # their life; archive it for the record, never serve it
        env.setdefault("m7_trip_archive", []).append(trip)
        env["m7_trip"] = None
        trip = None
    if isinstance(trip, dict):
        pkg = None
        try:
            from src.game.content import places as _places_content
            pkg = _places_content.package(trip.get("package_id") or "")
        except Exception:
            pkg = None
        away = [eid for eid in ((pkg or {}).get("events_while_away")
                                or [])
                if eid not in (trip.get("events_served") or [])]
        if away:
            ev, bindings = engine.sample_v3(
                rng, age, [i for i in seen_ids if i not in away],
                v3_context, prefixes=tuple(away),
                actor_id=player.person_id)
            if ev is not None:
                seen[ev["id"]] = age
                seq = env["next_decision_num"]
                env["next_decision_num"] += 1
                pending = event_mod.EventEngine.instantiate3(
                    ev, seq, rng, v3_context, prebound=bindings)
                trip.setdefault("events_served", []).append(ev["id"])
                if not [eid for eid in
                        ((pkg or {}).get("events_while_away") or [])
                        if eid not in trip["events_served"]]:
                    env["m7_trip"] = None
                return _result(pending_decision=pending,
                               continuation=done)
    # Memory slot (BACKLOG): at most one m6_mem_ chain every 3 years
    # per life, checked BEFORE the general pool so an eligible chain
    # reliably serves within its window; already-served chains never
    # re-serve (a repeat would hit A's per-life source_key dedup at
    # resolve with a different due_age)
    mem_state, mem_served, mem_due = _memory_slot(env, player)
    if mem_due:
        ev, bindings = engine.sample_v3(
            rng, age, list(mem_served), v3_context,
            prefixes=("m6_mem_",), actor_id=player.person_id)
        if ev is not None:
            mem_served.append(ev["id"])
            mem_state["last"] = age
            seq = env["next_decision_num"]
            env["next_decision_num"] += 1
            pending = event_mod.EventEngine.instantiate3(
                ev, seq, rng, v3_context, prebound=bindings)
            return _result(pending_decision=pending,
                           continuation=done)
    # M12 royal slot (Claude, codex-m12-final #1): royal family members
    # (including former/exiled members, whose scenes gate themselves)
    # get a chance at one m12_roy_ event per year BEFORE the general
    # pool. Ordinary lives make NO extra RNG draw here, so their event
    # stream is unchanged. Served ids are recorded per life and always
    # excluded, enforcing once_per_lifetime in production.
    royal_pending = _m12_royal_slot(env, player, engine, rng, age,
                                    v3_context, seen)
    if royal_pending is not None:
        return _result(pending_decision=royal_pending, continuation=done)
    ev, bindings = engine.sample_v3(
        rng, age, seen_ids, v3_context,
        prefixes=("m7_pet_", "m7_hol_", "m7_night_", "m7_move_",
                  "m7_lic_", "m8_", "m9_pol_", "m9_court_", "m9_pri_",
                  "m9_juv_", "m9_rehab_", "m10_biz_", "m10_mkt_",
                  "m10_ten_", "m10_rent_", "m11_aud_", "m11_sca_",
                  "m11_spon_", "m11_mus_", "m13_world_"),
        actor_id=player.person_id)
    if ev is None:
        return _result(continuation=done)
    seen[ev["id"]] = age
    if ev["id"].startswith("m8_"):
        mem_served.append(ev["id"])
    seq = env["next_decision_num"]
    env["next_decision_num"] += 1
    pending = event_mod.EventEngine.instantiate3(
        ev, seq, rng, v3_context, prebound=bindings)
    return _result(pending_decision=pending, continuation=done)


M12_ROYAL_EVENT_CHANCE = 0.6


def _m12_royal_slot(env, player, engine, rng, age, v3_context, seen):
    """Serve at most one m12_roy_ event per year to a royal member.
    Returns the instantiated pending or None. Non-members return before
    any RNG draw."""
    from src.game import events as event_mod
    try:
        from src.game.features import royalty as _roy
        mem = _roy.membership(env, player.person_id)
    except Exception:
        return None
    if mem is None:
        return None
    slot = env.setdefault("m12_royal_events", {}).setdefault(
        player.person_id, {"served": [], "last": None})
    if slot.get("last") == age:
        return None
    if rng.random() >= M12_ROYAL_EVENT_CHANCE:
        return None
    ev, bindings = engine.sample_v3(
        rng, age, list(slot["served"]), v3_context,
        prefixes=("m12_roy_",), actor_id=player.person_id)
    if ev is None:
        return None
    slot["served"].append(ev["id"])
    slot["last"] = age
    seen[ev["id"]] = age
    seq = env["next_decision_num"]
    env["next_decision_num"] += 1
    return event_mod.EventEngine.instantiate3(
        ev, seq, rng, v3_context, prebound=bindings)


# register the phase (same pattern as m6_outcomes)
_PHASES["m7_events"] = m7_events_phase

# =============================================================== M8 LEGACY
# Legacy & goals content rules (Kimi C). Catalogues live in
# src/game/content/legacy; goal/achievement STATE and evaluation is
# A's (features/legacy). Rulings: goals are per-life owner-keyed (12);
# adopt_goal/abandon_goal are C-owned commands following the M3-M7
# pattern, calling A's appliers; check trees use only the frozen v3
# condition vocabulary via A's four accessors (ruling 8).
_LEGACY_ACTION_IDS = ("adopt_goal", "abandon_goal")


def _legacy_line(player, situation, **fmt):
    """Legacy-beat journal line through C's frozen pick_year_line on
    the cosmetic stream."""
    from src.game.content.journal import goal_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = goal_lines.lines_for(situation)
    recents = getattr(player, "_legacy_line_recents", None)
    if recents is None:
        recents = player._legacy_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _legacy_engine():
    try:
        from src.game.features import legacy as engine
    except ImportError:
        return None
    return engine


def _require_legacy_engine():
    engine = _legacy_engine()
    _check(engine is not None, "not_allowed",
           "the legacy engine has not reached this save yet")
    return engine


def _adopt_goal_gate(env, person, goal):
    """Single source for the goal spec AND dispatch (ruling 5):
    min_age plus engine exclusivity (A re-checks inside its applier).
    Pure read."""
    age = getattr(person, "age", 0)
    if age < goal.get("min_age", 0):
        return False, "you must be %d or older for that goal" \
            % goal.get("min_age", 0)
    engine = _legacy_engine()
    if engine is not None:
        active_fn = getattr(engine, "active_goal", None)
        if active_fn is not None:
            try:
                current = active_fn(env, person)
            except Exception:
                current = None
            if current:
                return False, "you already have an active goal — " \
                    "abandon it first"
    return True, None


def cmd_adopt_goal(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "goal actions need the game service context")
    from src.game.content import legacy as content
    gid = (payload or {}).get("goal_id")
    _check(isinstance(gid, str) and gid, "invalid_input",
           "goal_id must be a non-empty string")
    goal = content.goal(gid)
    _check(goal is not None, "invalid_input",
           "unknown goal: %r" % (gid,))
    ok, reason = _adopt_goal_gate(env, p, goal)
    _check(ok, "not_allowed", reason)
    engine = _require_legacy_engine()
    # A's shallow validation wants a root kind; tree-operator roots
    # (not/any) wrap one level — A's evaluator re-wraps in all:[...]
    # so semantics are identical (flagged to A to relax the check)
    check = dict(goal["check"])
    if not check.get("kind"):
        check = {"kind": "all", "all": [check]}
    _engine_call(engine.adopt_goal, env, p, goal_id=gid,
                 label=goal["label"], check=check,
                 exclusive_with=tuple(
                     content.exclusive_with(goal)))
    return _result(events=[_event("legacy", _legacy_line(
        p, "adopted", label=goal["label"].lower()), p)])


def cmd_abandon_goal(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "goal actions need the game service context")
    from src.game.content import legacy as content
    gid = (payload or {}).get("goal_id")
    _check(isinstance(gid, str) and gid, "invalid_input",
           "goal_id must be a non-empty string")
    goal = content.goal(gid)
    _check(goal is not None, "invalid_input",
           "unknown goal: %r" % (gid,))
    engine = _require_legacy_engine()
    # abandonment is ALWAYS legal (no trap); A's abandon takes the
    # entry id of the player's active goal for this catalogue id
    entry_id = None
    active_fn = getattr(engine, "active_goal", None)
    if active_fn is not None:
        try:
            active = active_fn(env, p)
            if active and active.get("catalogue_id") == gid:
                entry_id = active.get("goal_id")
        except Exception:
            entry_id = None
    _check(entry_id is not None, "not_allowed",
           "that goal is not active")
    _engine_call(engine.abandon_goal, env, p, entry_id)
    return _result(events=[_event("legacy", _legacy_line(
        p, "abandoned", label=goal["label"].lower()), p)])


def _acquire_possession_domain(context, player, bindings, value,
                               rng, **kwargs):
    """M8 resolve seam (ruling 11): an m8 acquire choice creates the
    heirloom-flagged M5 possession through A's register_possession.
    The paid choice's cost.money already charged; the record carries
    the heirloom base value."""
    if not isinstance(value, dict) or not value.get("possession_id"):
        raise ValueError("acquire_possession needs a possession_id")
    from src.game.content import legacy as legacy_content
    from src.game.content import assets as assets_content
    hid = value["possession_id"]
    heirloom = legacy_content.heirloom(hid)
    row = assets_content.possession(hid)
    if heirloom is None or row is None:
        raise ValueError("unknown heirloom: %r" % (hid,))
    from src.game.features.assets import state as assets_state
    assets_state.register_possession(
        context._env, player, possession_id=hid, label=row["label"],
        category="collection", price=heirloom["base_price"],
        heirloom=True)
    return [], []


register_domain_effect("acquire_possession",
                       _acquire_possession_domain)


def _owned_asset_ids(env, person):
    state = env.get("assets") or {}
    owned = set()
    for table in ("homes", "cars", "possessions"):
        for asset_id, rec in (state.get(table) or {}).items():
            if rec.get("status") == "owned" and not rec.get(
                    "office_held") and rec.get("owner_id") in (
                        None, getattr(person, "person_id", None)):
                owned.add(asset_id)
    # M10: an active business is a bequestable asset (ruling in
    # 02-contracts-C / codex-m10-review #4); A's will applier routes
    # it at succession, preserving account and staff.
    for bid, rec in ((env.get("businesses") or {})
                     .get("entries") or {}).items():
        if rec.get("status") == "active" and rec.get(
                "owner_id") in (None, getattr(
                    person, "person_id", None)):
            owned.add(bid)
    return owned


def cmd_write_will(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "will actions need the game service context")
    _check(getattr(p, "age", 0) >= 18, "not_allowed",
           "you must be 18 or older to write a will")
    heir_id = (payload or {}).get("heir_id")
    _check(heir_id is None or isinstance(heir_id, str),
           "invalid_input", "heir_id must be a string or null")
    bequests = (payload or {}).get("bequests") or []
    _check(isinstance(bequests, list), "invalid_input",
           "bequests must be a list")
    owned = _owned_asset_ids(env, p)
    for row in bequests:
        _check(isinstance(row, dict), "invalid_input",
               "bequests must be objects")
        asset_id = row.get("asset_id")
        _check(isinstance(asset_id, str) and asset_id
               and asset_id in owned, "invalid_input",
               "bequests can only name assets you own")
        bid = row.get("heir_id")
        _check(bid is None or isinstance(bid, str),
               "invalid_input", "bequest heir_id must be a string "
               "or null")
    engine = _require_legacy_engine()
    _engine_call(engine.write_will, env, p, heir_id=heir_id,
                 bequests=bequests)
    from src.game.content.journal import legacy_lines
    line = None
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = legacy_lines.lines_for("will_written")
    recents = getattr(p, "_legacy_line_recents", None)
    if recents is None:
        recents = p._legacy_line_recents = []
    picked = pick_year_line(p, None, recents, integration._APP_RNG,
                            pool=pool)
    if picked:
        line_id, line = picked
        recents.append(line_id)
        del recents[:-40]
    return _result(events=[_event("legacy", line or
                                  pool[0]["text"], p)])


_LEGACY_SELF_ACTIONS = {
    "adopt_goal": cmd_adopt_goal,
    "abandon_goal": cmd_abandon_goal,
    "write_will": cmd_write_will,
}


def goal_specs(context):
    """C-owned M8 goal specs (B's Legacy screen renders these):
    one adopt_goal per catalogue goal, one abandon_goal per A-known
    active goal. Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    from src.game.content import legacy as content
    specs = []
    base = {"category": "legacy", "limits": [], "known_costs": []}
    engine = _legacy_engine()
    active_entry = None
    if engine is not None:
        fn = getattr(engine, "active_goal", None)
        if fn is not None:
            try:
                active_entry = fn(env, p)
            except Exception:
                active_entry = None
    for goal in content.goals():
        ok, reason = _adopt_goal_gate(env, p, goal)
        spec = {**base, "id": "adopt_goal",
                "label": "Adopt the goal: %s" % goal["label"],
                "goal_id": goal["goal_id"],
                "description": goal["description"],
                "enabled": ok, "reason": reason}
        if active_entry and active_entry.get(
                "catalogue_id") == goal["goal_id"]:
            spec["enabled"] = False
            spec["reason"] = "already active"
        elif active_entry:
            spec["enabled"] = False
            spec["reason"] = "you already have an active goal — " \
                "abandon it first"
        specs.append(spec)
    if active_entry:
        goal = content.goal(active_entry.get("catalogue_id"))
        if goal is not None:
            specs.append({**base, "id": "abandon_goal",
                          "label": "Abandon the goal: %s"
                          % goal["label"],
                          "goal_id": goal["goal_id"], "enabled": True,
                          "reason": None})
    age = getattr(p, "age", 0)
    specs.append({**base, "id": "write_will",
                  "label": "Write a will",
                  "enabled": age >= 18,
                  "reason": None if age >= 18
                  else "you must be 18 or older to write a will",
                  "inputs": [
                      {"id": "heir_id", "type": "text",
                       "label": "Heir (child id, optional)",
                       "required": False}]})
    return specs



# =============================================================== M9 JUSTICE
# Crime & justice content rules (Kimi C). Catalogues live in
# src/game/content/justice; case/custody/record STATE is A's
# env["justice"] (features/justice). Kickoff tone contract governs
# every word: consequence-led, non-glamorising, no real-world
# how-to; minors are juvenile cases, never adult prison.
_JUSTICE_ACTION_IDS = ("commit_crime", "hire_lawyer", "prison_activity",
                       "pay_fine")


def _justice_line(player, situation, **fmt):
    """Justice-beat journal line through C's frozen pick_year_line on
    the cosmetic stream."""
    from src.game.content.journal import justice_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = justice_lines.lines_for(situation)
    recents = getattr(player, "_justice_line_recents", None)
    if recents is None:
        recents = player._justice_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _justice_engine():
    try:
        from src.game.features import justice as engine
    except ImportError:
        return None
    return engine


def _require_justice_engine():
    engine = _justice_engine()
    _check(engine is not None, "not_allowed",
           "the justice engine has not reached this save yet")
    return engine


def _under_investigation(env, person):
    engine = _justice_engine()
    if engine is None:
        return False
    try:
        return bool(engine.justice_state(env, person))
    except Exception:
        return False


def _incarcerated(env, person):
    engine = _justice_engine()
    if engine is None:
        return False
    try:
        return bool(engine.is_incarcerated(env, person))
    except Exception:
        return False


def _my_cases(env, person):
    js = env.get("justice")
    if not isinstance(js, dict):
        return {}
    return {cid: c for cid, c in (js.get("cases") or {}).items()
            if c.get("owner_id") in (None, getattr(
                person, "person_id", None))}


def cmd_commit_crime(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "crime actions need the game service context")
    from src.game.content import justice as content
    cid = (payload or {}).get("crime_id")
    _check(isinstance(cid, str) and cid, "invalid_input",
           "crime_id must be a non-empty string")
    crime = content.crime(cid)
    _check(crime is not None, "invalid_input",
           "unknown crime: %r" % (cid,))
    _check(getattr(p, "age", 0) >= crime.get("min_age", 18),
           "not_allowed", "you must be 18 or older for that")
    _check(not _under_investigation(env, p), "not_allowed",
           "you are already in trouble with the law")
    _check(not _incarcerated(env, p), "not_allowed",
           "you are in prison")
    if crime.get("requires_assignment"):
        try:
            from src.game.features.careers import core as careers_core
            has = careers_core.active_assignment(
                env, p.person_id) is not None
        except Exception:
            has = False
        _check(has, "not_allowed",
               "you need a job in the till to skim from")
    engine = _require_justice_engine()
    # ruling 8: the caught path opens the case SYNCHRONOUSLY inside
    # the command; the not-caught path posts the one payoff leg
    draw_rng = rng if rng is not None else __import__("random")
    caught = draw_rng.random() < crime["catch_chance"]
    if caught:
        _engine_call(engine.open_case, env, p, crime_id=cid,
                     label=crime["label"])
        return _result(events=[_event("justice", _justice_line(
            p, "arrested", label=crime["label"].lower()), p)])
    money = [_money("justice", "m9:payoff:%s" % cid, "payoff", p,
                    "income", crime["payoff"]["money"],
                    "Ill-gotten gains: %s" % crime["label"])]
    return _result(events=[_event("justice", _justice_line(
        p, "got_away", label=crime["label"].lower()), p)],
        money_entries=money)


def cmd_hire_lawyer(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "legal actions need the game service context")
    from src.game.content import justice as content
    case_id = (payload or {}).get("case_id")
    _check(isinstance(case_id, str) and case_id, "invalid_input",
           "case_id must be a non-empty string")
    case = _my_cases(env, p).get(case_id)
    _check(case is not None, "not_found", "no such case")
    # ruling 10: allowed in the charged and court phases
    _check(case.get("phase") in ("charged", "court"), "not_allowed",
           "that case does not need a lawyer yet")
    option = next((o for o in content.defence_options()
                   if o["option_id"] == "hire_lawyer"), None)
    fee = option["fee"] if option else 1200
    _check(p.money >= fee, "not_allowed", "cannot afford it")
    n = 1 + len([r for r in env.get("ledger") or []
                 if "m9:legal:%s" % case_id in
                 (r.get("source_key") or "")])
    money = [_money("justice", "m9:legal:%s:%d" % (case_id, n),
                    "legal", p, "legal", -fee,
                    "Legal defence: %s" % case.get("label", case_id))]
    # Amendment 4: representation persists ON the case through A's
    # applier (typed 409 outside charged/court — checked above too);
    # the hearing reads it back WITHOUT charging again
    from src.game.features.justice import representation as \
        justice_repr
    _engine_call(justice_repr.set_representation, env, p, case_id,
                 "hire_lawyer")
    return _result(events=[_event("justice", _justice_line(
        p, "lawyer_hired", label=case.get("label", "the case")), p)],
        money_entries=money)


def cmd_prison_activity(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "prison actions need the game service context")
    from src.game.content import justice as content
    aid = (payload or {}).get("activity_id")
    _check(isinstance(aid, str) and aid, "invalid_input",
           "activity_id must be a non-empty string")
    activity = content.activity(aid)
    _check(activity is not None, "invalid_input",
           "unknown activity: %r" % (aid,))
    _check(_incarcerated(env, p), "not_allowed",
           "that is only for inside")
    # apply the catalogue effects for real and measure the clamped
    # deltas (Codex M9 #6: the journal must claim only what landed)
    applied = {}
    for key, delta in (activity.get("effects") or {}).get("stats",
                                                           {}).items():
        fn = getattr(p, "change_%s" % key, None)
        if fn is None or not isinstance(delta, int):
            continue
        before = getattr(p, key, 0)
        fn(delta)
        actual = getattr(p, key, 0) - before
        if actual:
            applied[key] = actual
    # rehabilitation progress: C-side ledger until A publishes the
    # authoritative seam (same pattern as the retired fine ledger)
    progress = int(activity.get("rehab_progress") or 0)
    rehab_total = 0
    if progress:
        book = env.setdefault("m9_rehab", {})
        pid = getattr(p, "person_id", None)
        entry = book.setdefault(pid, {"steps": 0, "noted": 0})
        entry["steps"] += progress
        rehab_total = entry["steps"]
    journal_situation = "prison_year"
    if rehab_total and rehab_total // 3 > 0 and \
            rehab_total // 3 > (env["m9_rehab"]
                                [getattr(p, "person_id", None)]
                                ["noted"]):
        env["m9_rehab"][getattr(p, "person_id", None)]["noted"] = \
            rehab_total // 3
        journal_situation = "rehab_step"
    return _result(events=[_event("justice", _justice_line(
        p, journal_situation, label=activity["label"]), p,
        changes=applied or None)])


def cmd_pay_fine(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "fine actions need the game service context")
    case_id = (payload or {}).get("case_id")
    _check(isinstance(case_id, str) and case_id, "invalid_input",
           "case_id must be a non-empty string")
    case = _my_cases(env, p).get(case_id)
    _check(case is not None, "not_found", "no such case")
    engine = _require_justice_engine()
    from src.game.features.justice import fines as justice_fines
    outcome = ((case.get("court") or {}).get("outcome")) or {}
    sentence = outcome.get("sentence") or {}
    _check(sentence.get("type") == "fine", "not_allowed",
           "that case has no fine to pay")
    # the authoritative UNPAID balance lives on A's case record
    # (Codex M9 #1: the m9_fines ledger workaround is retired)
    owed = justice_fines.fine_owed(env, p, case_id)
    _check(owed > 0, "not_allowed", "that fine is already paid")
    amount = (payload or {}).get("amount")
    _check(amount == owed, "invalid_input",
           "the unpaid balance is exactly $%d" % owed)
    _check(p.money >= owed, "not_allowed", "cannot afford it")
    # record through A BEFORE the leg returns: the command boundary
    # is the one transaction; a refusal above leaves no leg, and a
    # retry finds the fine already paid (idempotent, no re-charge)
    _engine_call(justice_fines.record_fine_payment, env, p, case_id,
                 owed)
    money = [_money("justice", "m9:fine:%s" % case_id, "fine", p,
                    "legal", -owed,
                    "Fine: %s" % case.get("label", case_id))]
    return _result(events=[_event("justice", _justice_line(
        p, "fine_paid", label=case.get("label", "the case")), p)],
        money_entries=money)


_JUSTICE_SELF_ACTIONS = {
    "commit_crime": cmd_commit_crime,
    "hire_lawyer": cmd_hire_lawyer,
    "prison_activity": cmd_prison_activity,
    "pay_fine": cmd_pay_fine,
}


def justice_specs(context):
    """C-owned M9 specs (B's 'Risky choices' tiles, the Justice
    screen rows). Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    from src.game.content import justice as content
    specs = []
    base = {"category": "justice", "limits": []}
    age = getattr(p, "age", 0)
    in_custody = _incarcerated(env, p)
    investigating = _under_investigation(env, p)
    for crime in content.crimes():
        if age < 18:
            continue  # minors never see crime tiles (ruling 7)
        ok, reason = True, None
        if in_custody:
            ok, reason = False, "you are in prison"
        elif investigating:
            ok, reason = False, "you are already in trouble with " \
                "the law"
        elif crime.get("requires_assignment"):
            try:
                from src.game.features.careers import core as c_core
                if c_core.active_assignment(env, p.person_id) is None:
                    ok, reason = False, "you need a job in the " \
                        "till to skim from"
            except Exception:
                pass
        specs.append({**base, "id": "commit_crime",
                      "label": crime["label"],
                      "description": crime["description"],
                      "crime_id": crime["crime_id"],
                      "consequences": crime["stakes"],
                      "enabled": ok, "reason": reason,
                      "known_costs": []})
    for case_id, case in _my_cases(env, p).items():
        if case.get("phase") in ("charged", "court"):
            fee = next((o["fee"] for o in content.defence_options()
                        if o["option_id"] == "hire_lawyer"), 1200)
            specs.append({**base, "id": "hire_lawyer",
                          "label": "Hire a lawyer (%s)"
                          % case.get("label", case_id),
                          "target_id": case_id,
                          "case_id": case_id,
                          "enabled": p.money >= fee,
                          "reason": None if p.money >= fee
                          else "cannot afford it",
                          "known_costs": [{"label": "Legal fee",
                                           "amount": fee}]})
        outcome = ((case.get("court") or {}).get("outcome")) or {}
        sentence = outcome.get("sentence") or {}
        if case.get("phase") == "sentenced" \
                and sentence.get("type") == "fine":
            engine = _justice_engine()
            owed = None
            if engine is not None:
                try:
                    from src.game.features.justice import fines as \
                        justice_fines
                    owed = justice_fines.fine_owed(env, p, case_id)
                except Exception:
                    owed = None
            if owed:
                specs.append({**base, "id": "pay_fine",
                              "label": "Pay the fine (%s)"
                              % case.get("label", case_id),
                              "case_id": case_id,
                              "amount": owed,
                              "enabled": p.money >= owed,
                              "reason": None if p.money >= owed
                              else "cannot afford it",
                              "known_costs": [{"label": "Fine",
                                               "amount": owed}]})
    if in_custody:
        for activity in content.activities():
            specs.append({**base, "id": "prison_activity",
                          "label": activity["label"],
                          "activity_id": activity["activity_id"],
                          "enabled": True, "reason": None,
                          "known_costs": []})
    return specs


# ---- court resolution (the stored draw, A section 4) -------------------
def resolve_m9_court(context, player, pending, option_id, rng):
    """The hearing: the chosen defence shapes the draw; the outcome
    is drawn ONCE on the resolve rng and stored through A (replay
    byte-identical)."""
    from src.game.content import justice as content
    env = getattr(context, "_env", None)
    option = next((o for o in pending.get("options", [])
                   if o["id"] == option_id), None)
    _check(option is not None, "invalid_input", "unknown option")
    _check(option.get("enabled", True), "not_allowed",
           option.get("reason") or "this option is not available")
    case_id = (pending.get("bindings") or {}).get("case")
    cases = _my_cases(env, player)
    if case_id is None:
        # actor-only court event: the player's case before the court
        case_id = next((cid for cid, c in cases.items()
                        if c.get("phase") == "court"), None)
    case = cases.get(case_id)
    if case is None or case.get("phase") != "court":
        # STALE HEARING (D's hard-lock, seed 9203): A's yearly seam
        # may adjudicate the case (engine verdict/acquittal) AFTER
        # this pending was served — the letter of the law moved on
        # without the hearing. Resolve safely so the pending always
        # clears (the free-exit rule), never a 404 trap.
        title = pending.get("title") or "the hearing"
        return _result(events=[_event(
            "decision",
            "The court dealt with '%s' without me in the end — the "
            "papers say it is over." % title, player)])
    _check(case.get("phase") == "court", "not_allowed",
           "that case is not before the court")
    draw_rng = rng if rng is not None else __import__("random")
    chosen = next((o for o in content.defence_options()
                   if option_id.endswith("_%s" % o["option_id"])),
                  content.defence_options()[0])
    engine = _require_justice_engine()
    from src.game.features.justice import representation as \
        justice_repr
    events = []
    money = []
    # Amendment 4: a stored appointment (hired pre-hearing via the
    # command) is read back WITHOUT charging again; hiring at the
    # hearing charges once and stores it through A
    stored = justice_repr.case_representation(env, player, case_id)
    if stored is not None:
        defence = next(
            (o for o in content.defence_options()
             if o["option_id"] == stored["tier"]), chosen)
    else:
        defence = chosen
        if defence["fee"]:
            money.append(_money(
                "justice", "m9:legal:%s:%d"
                % (case_id, 1 + case.get("legal_count", 0)),
                "legal", player, "legal", -defence["fee"],
                "Legal defence: %s" % case.get("label", case_id)))
            _engine_call(justice_repr.set_representation, env, player,
                         case_id, defence["option_id"])
            case = _my_cases(env, player).get(case_id) or case
    court_cfg = content.load_court()
    guilty = draw_rng.random() < max(
        0.05, court_cfg["conviction_base"] - defence["mitigation"])
    if not guilty:
        _engine_call(engine.store_court_outcome, env, player, case_id,
                     verdict="acquitted")
        events.append(_event("justice", _justice_line(
            player, "verdict_not_guilty",
            label=case.get("label", "the case")), player))
        return _result(events=events, money_entries=money)
    crime = content.crime(case.get("crime_id")) or {}
    band = crime.get("sentence_band") or {"min_years": 0,
                                          "max_years": 0,
                                          "parole_after": 0}
    fine_band = crime.get("fine_band") or {"min": 100, "max": 400}
    juvenile = bool(case.get("juvenile"))
    prison_ok = band["max_years"] >= 1 and not juvenile
    sentence = None
    if prison_ok and draw_rng.random() < 0.7:
        years = draw_rng.randint(max(1, band["min_years"]),
                                 band["max_years"])
        sentence = {"type": "prison", "years_total": years,
                    "parole_after": min(band["parole_after"],
                                        years - 1)}
    else:
        amount = draw_rng.randint(fine_band["min"], fine_band["max"])
        sentence = {"type": "fine", "amount": amount}
    _engine_call(engine.store_court_outcome, env, player, case_id,
                 verdict="guilty", sentence=sentence)
    if sentence["type"] == "fine":
        # C's fine ledger (A's stored sentence omits the amount)
        env.setdefault("m9_fines", {})[case_id] = sentence["amount"]
    if sentence["type"] == "prison":
        from src.game.features.justice import sentence as \
            justice_sentence
        _engine_call(justice_sentence.begin_sentence, env, player,
                     case)
        events.append(_event(
            "justice", _justice_line(
                player, "verdict_guilty_prison",
                label=case.get("label", "the case"),
                years=sentence["years_total"]), player))
    else:
        events.append(_event(
            "justice", _justice_line(
                player, "verdict_guilty_fine",
                label=case.get("label", "the case"),
                amount=sentence["amount"]), player))
    return _result(events=events, money_entries=money)


# (the court resolver is registered below, once _RESOLVER_KINDS
# exists at module level)


def _case_phase_domain(context, player, bindings, value, rng,
                       **kwargs):
    """m9 police/juvenile events advance the player's reported case
    through A's phase machine (reported -> charged -> court, where a
    court is scheduled)."""
    if not isinstance(value, dict):
        raise ValueError("case_phase needs a steps list")
    env = getattr(context, "_env", None)
    engine = _justice_engine()
    if engine is None:
        raise ValueError("justice engine unavailable")
    cases = _my_cases(env, player)
    target = None
    for cid, case in cases.items():
        if case.get("phase") == "reported":
            target = cid
            break
    if target is None:
        return [], []
    for step in value.get("steps") or []:
        _engine_call(engine.advance_case, env, player, target, step)
    return [], []


register_domain_effect("case_phase", _case_phase_domain)


def _open_case_domain(context, player, bindings, value, rng,
                      **kwargs):
    """M9 juvenile events (Codex #8): the choice opens a REAL case
    through A's applier — A computes juvenile from the player's age
    and a juvenile case can never carry prison. The authored text may
    then speak about the case honestly."""
    if not isinstance(value, dict) or not value.get("label"):
        raise ValueError("open_case needs a label")
    env = getattr(context, "_env", None)
    engine = _justice_engine()
    if engine is None:
        raise ValueError("justice engine unavailable")
    crime_id = value.get("crime_id") or "juvenile_offence"
    _engine_call(engine.open_case, env, player, crime_id=crime_id,
                 label=value["label"])
    return [], []


register_domain_effect("open_case", _open_case_domain)


# register the court resolver once _RESOLVER_KINDS exists (defined
# below at module level)
def _register_m9_resolvers():
    _RESOLVER_KINDS["m9_court_hearing"] = resolve_m9_court
    # C's prison-phase commands ride A's custody gate (the allowlist
    # A exposes; idempotent per id)
    engine = _justice_engine()
    if engine is not None:
        try:
            engine.register_custody_action("prison_activity")
        except Exception:
            pass


# =============================================================== M10 BUSINESS
# Business & investing content rules (Kimi C). Catalogues live in
# src/game/content/business; business/portfolio/rental STATE and ALL
# money legs are A's (features/business — A posts, C never posts a
# business leg; rulings: ONE business per life (9), accounts never
# mixed (10), 18+ (11), recurring money only in A's m10_pl phase (8).
# C validates, gates, journals, and prices (the M5/M7 quote rule).
_BUSINESS_ACTION_IDS = ("start_business", "close_business",
                        "hire_staff", "lay_off_staff", "invest",
                        "divest", "rent_out_home", "end_tenancy")


def _business_line(player, situation, **fmt):
    """Business-beat journal line through C's frozen pick_year_line
    on the cosmetic stream."""
    from src.game.content.journal import business_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = business_lines.lines_for(situation)
    recents = getattr(player, "_business_line_recents", None)
    if recents is None:
        recents = player._business_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-40]
        return text.format(**fmt) if fmt else text
    return pool[0]["text"].format(**fmt) if fmt else pool[0]["text"]


def _business_engine():
    try:
        from src.game.features import business as engine
    except ImportError:
        return None
    return engine


def _require_business_engine():
    engine = _business_engine()
    _check(engine is not None, "not_allowed",
           "the business engine has not reached this save yet")
    return engine


def _holding(env, person, instrument_id):
    """The portfolio holding record (units/cost_basis) from A's
    envelope; holds_instrument is the BOOL leaf, not the record."""
    pf = env.get("portfolio")
    if not isinstance(pf, dict):
        return None
    mine = (pf.get("holdings") or {}).get(
        getattr(person, "person_id", None)) or {}
    return mine.get(instrument_id)


def _active_business(env, person):
    engine = _business_engine()
    if engine is None:
        return None
    try:
        return engine.active_business(env, person)
    except Exception:
        return None


def cmd_start_business(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "business actions need the game service context")
    from src.game.content import business as content
    bid = (payload or {}).get("business_id")
    _check(isinstance(bid, str) and bid, "invalid_input",
           "business_id must be a non-empty string")
    item = content.business(bid)
    _check(item is not None, "invalid_input",
           "unknown business: %r" % (bid,))
    _check(getattr(p, "age", 0) >= item.get("min_age", 18),
           "not_allowed", "you must be 18 or older to sign that")
    _check(_active_business(env, p) is None, "not_allowed",
           "you already run a business — sell or close it first")
    _check(p.money >= item["min_cash_to_start"], "not_allowed",
           "you need $%d set aside to survive the first year"
           % item["min_cash_to_start"])
    capital = _local_quote(env, p, item["startup_cost"])
    engine = _require_business_engine()
    # A posts the founding capital transfer (household -> business
    # account, one group) and re-checks affordability inside
    _engine_call(engine.found_business, env, p, catalogue_id=bid,
                 label=item["label"], capital=capital)
    return _result(events=[_event("business", _business_line(
        p, "started", label=item["label"]), p)])


def cmd_close_business(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "business actions need the game service context")
    rec = _active_business(env, p)
    _check(rec is not None, "not_allowed", "you run no business")
    reason = (payload or {}).get("reason", "sell")
    _check(reason in ("sell", "fold"), "invalid_input",
           "reason must be 'sell' or 'fold'")
    engine = _require_business_engine()
    if reason == "sell":
        _engine_call(engine.sell_business, env, p,
                     business_id=rec.get("business_id"))
        situation = "sold"
    else:
        # folding is always legal (no trap)
        _engine_call(engine.close_business, env, p,
                     business_id=rec.get("business_id"))
        situation = "folded"
    return _result(events=[_event("business", _business_line(
        p, situation, label=rec.get("label", "the business")), p)])


def cmd_hire_staff(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "business actions need the game service context")
    from src.game.content import business as content
    rec = _active_business(env, p)
    _check(rec is not None, "not_allowed", "you run no business")
    item = content.business(rec.get("catalogue_id")) or {}
    staff = list(rec.get("staff") or [])
    _check(len(staff) < item.get("staff_max", 0), "not_allowed",
           "the team is full")
    engine = _require_business_engine()
    draw_rng = rng if rng is not None else __import__("random")
    names = content.tenant_names()
    existing = {s.get("name") for s in staff}
    pool = [n for n in names if n not in existing] or names
    name = pool[draw_rng.randrange(len(pool))]
    _engine_call(engine.hire_staff, env, p,
                 business_id=rec.get("business_id"), name=name,
                 wage_per_year=item.get("wage_per_staff_per_year",
                                        20000))
    return _result(events=[_event("business", _business_line(
        p, "hired", label=name), p)])


def cmd_lay_off_staff(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "business actions need the game service context")
    rec = _active_business(env, p)
    _check(rec is not None, "not_allowed", "you run no business")
    staff = list(rec.get("staff") or [])
    _check(staff, "not_allowed", "there is nobody to lay off")
    engine = _require_business_engine()
    victim = staff[-1]
    _engine_call(engine.fire_staff, env, p,
                 business_id=rec.get("business_id"),
                 staff_pid=victim.get("staff_id")
                 or victim.get("person_id") or victim.get("name"))
    return _result(events=[_event("business", _business_line(
        p, "staff_left", label=victim.get("name", "someone")), p)])


def cmd_invest(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "investing needs the game service context")
    from src.game.content import business as content
    iid = (payload or {}).get("instrument_id")
    _check(isinstance(iid, str) and iid, "invalid_input",
           "instrument_id must be a non-empty string")
    item = content.instrument(iid)
    _check(item is not None, "invalid_input",
           "unknown instrument: %r" % (iid,))
    _check(getattr(p, "age", 0) >= item.get("min_age", 18),
           "not_allowed", "you must be 18 or older to invest")
    amount = _require_int(payload, "amount", 100, 10 ** 12)
    engine = _require_business_engine()
    price = engine.market_price(env, iid)
    _check(isinstance(price, int) and price > 0, "not_allowed",
           "that has no listed price right now")
    units = amount // price
    _check(units >= 1, "invalid_input",
           "that amount buys nothing at $%d a unit" % price)
    # A's buy leg now carries C's fee_per_trade INSIDE it (A's M10
    # Amendment) — C's affordability gate must mirror A's exact cost
    # (units x price + base fee) so the leg can never overdraw
    fee = int(item.get("fee_per_trade") or 0)
    _check(p.money >= units * price + fee, "not_allowed",
           "cannot afford it")
    _engine_call(engine.buy_stock, env, p, instrument_id=iid,
                 units=units)
    return _result(events=[_event("business", _business_line(
        p, "invested", label=item["label"]), p)])


def cmd_divest(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "investing needs the game service context")
    from src.game.content import business as content
    iid = (payload or {}).get("instrument_id")
    _check(isinstance(iid, str) and iid, "invalid_input",
           "instrument_id must be a non-empty string")
    item = content.instrument(iid)
    _check(item is not None, "invalid_input",
           "unknown instrument: %r" % (iid,))
    engine = _require_business_engine()
    holding = _holding(env, p, iid)
    _check(bool(holding) and int(holding.get("units", 0)) > 0,
           "not_allowed", "you hold none of that")
    amount = _require_int(payload, "amount", 1, 10 ** 12)
    price = engine.market_price(env, iid)
    units = min(amount // max(1, price),
                int(holding.get("units", 0)))
    _check(units >= 1, "invalid_input",
           "that amount sells nothing at $%d a unit" % price)
    # A posts the sale proceeds
    _engine_call(engine.sell_stock, env, p, instrument_id=iid,
                 units=units)
    return _result(events=[_event("business", _business_line(
        p, "divested", label=item["label"]), p)])


def cmd_rent_out_home(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "rental actions need the game service context")
    from src.game.content import assets as assets_content
    from src.game.content import business as content
    asset_id = (payload or {}).get("asset_id")
    _check(isinstance(asset_id, str) and asset_id, "invalid_input",
           "asset_id must be a non-empty string")
    home = ((env.get("assets") or {}).get("homes") or {}).get(asset_id)
    _check(home is not None, "not_found", "no such home")
    _check(home.get("status") == "owned" and not home.get("office_held")
           and home.get("owner_id") in (None, getattr(p, "person_id", None)),
           "not_allowed", "you do not own that home")
    _check(not home.get("rental") and not home.get("tenancy"),
           "not_allowed", "that home is already on the market")
    _check(getattr(p, "age", 0) >= 18, "not_allowed",
           "you must be 18 or older to be a landlord")
    engine = _require_business_engine()
    catalogue = assets_content.home(home.get("catalogue_id") or "")
    bills = (catalogue or {}).get("bills_estimate_per_year", 1000)
    rent = max(1, _offer_price(env, _local_quote(
        env, p, int(round(bills * content.rent_constants()[
            "rent_multiplier_of_upkeep"]))), "rent"))
    _engine_call(engine.advertise_rental, env, p, home_id=asset_id,
                 rent_per_year=rent)
    draw_rng = rng if rng is not None else __import__("random")
    names = content.tenant_names()
    tenant = names[draw_rng.randrange(len(names))]
    _engine_call(engine.let_rental, env, p, home_id=asset_id,
                 tenant_label=tenant)
    return _result(events=[_event("business", _business_line(
        p, "tenant_moved_in", label=tenant), p)])


def cmd_end_rental(context, p, payload, rng):
    # M5 owns the `end_tenancy` id (ending your own rental); the M10
    # landlord command is `end_rental` (ending a tenant's lease)
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "rental actions need the game service context")
    asset_id = (payload or {}).get("asset_id")
    _check(isinstance(asset_id, str) and asset_id, "invalid_input",
           "asset_id must be a non-empty string")
    home = ((env.get("assets") or {}).get("homes") or {}).get(asset_id)
    _status = (home.get("rental") or {}).get("status") \
        if home is not None else None
    _check(home is not None and _status in ("let", "advertised"),
           "not_allowed",
           "that home has no tenancy or vacancy to end")
    engine = _require_business_engine()
    _engine_call(engine.end_rental, env, p, home_id=asset_id)
    return _result(events=[_event("business", _business_line(
        p, "tenant_moved_out",
        label=((home.get("rental") or {}).get("tenant_label")
               or "the tenant")), p)])


_BUSINESS_SELF_ACTIONS = {
    "start_business": cmd_start_business,
    "close_business": cmd_close_business,
    "hire_staff": cmd_hire_staff,
    "lay_off_staff": cmd_lay_off_staff,
    "invest": cmd_invest,
    "divest": cmd_divest,
    "rent_out_home": cmd_rent_out_home,
    "end_rental": cmd_end_rental,
}


# ---------------------------------------------------------------------------
# M11 fame (C-owned commands + specs; A's fame appliers mutate state)
# src/game/content/fame; fame/follower/reputation STATE and ALL fame
# money legs are A's (features/fame — A posts, C never posts a fame
# leg; rulings: one music track (1), under-18s parental framing and NO
# contracts (4), fame does NOT pass on inheritance (5), original
# names only (10)). C validates, gates, journals, prices.
_FAME_ACTION_IDS = ("open_account", "post")


def _fame_engine():
    try:
        from src.game.features import fame as engine
    except ImportError:
        return None
    return engine


def _require_fame_engine():
    engine = _fame_engine()
    _check(engine is not None, "not_available",
           "the fame engine has not landed yet")
    return engine


def _fame_line(player, situation, **fmt):
    """Fame-beat journal line through C's frozen pick_year_line on
    the cosmetic stream."""
    from src.game.content.journal import fame_lines
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    pool = fame_lines.lines_for(situation)
    recents = getattr(player, "_fame_line_recents", None)
    if recents is None:
        recents = player._fame_line_recents = []
    picked = pick_year_line(player, None, recents,
                            integration._APP_RNG, pool=pool)
    if not picked:
        return None
    line_id, line = picked
    recents.append(line_id)
    del recents[:-40]
    if fmt:
        try:
            line = line.format(**fmt)
        except (KeyError, IndexError, ValueError):
            pass
    return line


def _fame_handle(p, platform_id):
    base = getattr(p, "firstname", None) or getattr(p, "name", None) \
        or "me"
    return "@%s" % str(base).lower().replace(" ", ".")


def cmd_open_account(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "fame actions need the game service context")
    from src.game.content import fame as content
    pid = (payload or {}).get("platform_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "platform_id must be a non-empty string")
    platform = content.platform(pid)
    _check(platform is not None, "invalid_input",
           "unknown platform: %r" % (pid,))
    handle = (payload or {}).get("handle") or _fame_handle(p, pid)
    engine = _require_fame_engine()
    # A enforces the platform min_age and the parental_safety flag;
    # C re-checks the catalogue floor so the refusal is typed even
    # before A's engine is present
    _check(getattr(p, "age", 0) >= platform["min_age"], "not_allowed",
           "you must be at least %d to join %s"
           % (platform["min_age"], platform["label"]))
    try:
        engine.open_account(env, p, platform_id=pid, handle=handle)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))
    return _result(events=[_event(
        "fame", _fame_line(p, "opened_account",
                           label=platform["label"]) or
        "I opened an account on %s." % platform["label"], p)])


def cmd_post(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "fame actions need the game service context")
    from src.game.content import fame as content
    pid = (payload or {}).get("platform_id")
    _check(isinstance(pid, str) and pid, "invalid_input",
           "platform_id must be a non-empty string")
    platform = content.platform(pid)
    _check(platform is not None, "invalid_input",
           "unknown platform: %r" % (pid,))
    kind = (payload or {}).get("post_type_id")
    _check(isinstance(kind, str) and kind, "invalid_input",
           "post_type_id must be a non-empty string")
    post_type = content.post_type(kind)
    _check(post_type is not None, "invalid_input",
           "unknown post type: %r" % (kind,))
    _check(pid in post_type["platform_fit"], "invalid_input",
           "that kind of post does not fit %s" % platform["label"])
    engine = _require_fame_engine()
    try:
        engine.post(env, p, platform_id=pid, post_kind=kind)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))
    situation = "first_post" \
        if not getattr(p, "_fame_posted_once", False) \
        else "posted"
    p._fame_posted_once = True
    return _result(events=[_event(
        "fame", _fame_line(p, situation, label=platform["label"]) or
        "I posted on %s." % platform["label"], p)])


_FAME_MANAGER_FEE = 500  # C's pricing (A Amendment 1: C prices the fee)


def _track_state(env, engine, p):
    try:
        return engine.track_state(env, p)
    except Exception:
        return None


def _instrument_skill(env, p):
    try:
        from src.game.features.careers import core as careers_core
        values = careers_core.skill_values(env, p.person_id)
        for key in ("instrument", "music"):
            if isinstance(values.get(key), (int, float)):
                return int(values[key])
    except Exception:
        pass
    return 0


def _music_gate(env, p, row, track):
    """C's enabled/reason computation for a role or gig — the same
    catalogue data A re-checks inside its appliers (parity)."""
    min_age = int(row.get("min_age") or 0)
    if p.age < min_age:
        return False, "you must be at least %d for that" % min_age
    req = row.get("requires") or {}
    need_skill = req.get("instrument_skill")
    if need_skill is not None:
        have = _instrument_skill(env, p)
        if have < need_skill:
            return False, "your musicianship is %d and that needs %d" \
                % (have, need_skill)
    need_gigs = req.get("gigs_played", 0)
    if track and track.get("gigs_played", 0) < need_gigs:
        return False, "you have played %d gigs and that needs %d" \
            % (track.get("gigs_played", 0), need_gigs)
    need_followers = req.get("followers")
    if need_followers:
        total = 0
        for a in ((env.get("fame") or {})
                  .get("accounts") or {}).values():
            try:
                total += int(a.get("followers") or 0)
            except (TypeError, ValueError):
                pass
        if total < need_followers:
            return False, "you need a bigger audience for that " \
                "(%d of %d followers)" % (total, need_followers)
    return True, None


def cmd_join_music(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    from src.game.content import fame as content
    rid = (payload or {}).get("role_id")
    _check(isinstance(rid, str) and rid, "invalid_input",
           "role_id must be a non-empty string")
    role = content.music_role(rid)
    _check(role is not None, "invalid_input",
           "unknown track role: %r" % (rid,))
    engine = _require_fame_engine()
    track = _track_state(env, engine, p)
    _check(not track or track.get("role_id") is None, "not_allowed",
           "you're already on the track — quit first")
    ok, reason = _music_gate(env, p, role, track)
    _check(ok, "not_allowed", reason or "not eligible yet")
    try:
        result = engine.join_track(env, p, role_id=rid)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))
    salary = (result or {}).get("salary")
    line = _fame_line(p, "track_joined", label=role["label"])
    if salary:
        line = (line or "") + \
            " The pay is %d a year, when the year behaves." % salary
    return _result(events=[_event(
        "fame", line or "I joined the music track as %s."
        % role["label"], p)])


def cmd_quit_music(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    engine = _require_fame_engine()
    track = _track_state(env, engine, p)
    _check(bool(track) and track.get("role_id"), "not_allowed",
           "you're not on the music track")
    from src.game.content import fame as content
    role = content.music_role(track["role_id"])
    try:
        engine.quit_track(env, p)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    return _result(events=[_event(
        "fame", _fame_line(p, "track_quit",
                           label=(role or {}).get("label", "the music"))
        or "I left the music track.", p)])


def cmd_advance_track(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    engine = _require_fame_engine()
    track = _track_state(env, engine, p)
    _check(bool(track) and track.get("role_id"), "not_allowed",
           "you're not on the music track")
    _check(engine.next_step_ready(env, p), "not_allowed",
           "the next music step isn't ready yet")
    try:
        result = engine.advance_track(env, p)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    from src.game.content import fame as content
    role = content.music_role(result["role_id"])
    label = (role or {}).get("label", result["role_id"])
    line = "My big break landed: I'm now %s, playing for real money and real crowds." % label
    return _result(events=[_event("fame", line, p)])


def cmd_hire_manager(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    engine = _require_fame_engine()
    # ruling 4: management is 18+ flat
    _check(getattr(p, "age", 0) >= 18, "not_allowed",
           "you must be 18 or older to sign a manager")
    track = _track_state(env, engine, p)
    _check(bool(track) and track.get("role_id"), "not_allowed",
           "you're not on the music track")
    _check(not track.get("manager"), "not_allowed",
           "you already have a manager")
    _check(p.money >= _FAME_MANAGER_FEE, "not_allowed",
           "the signing fee is $%d and you have $%d"
           % (_FAME_MANAGER_FEE, p.money))
    money = [_money("m11", "m11:manager:%s:%s"
                    % (p.person_id, getattr(p, "age", 0)),
                    "cost", p, "expenses", -_FAME_MANAGER_FEE,
                    "Manager signing fee")]
    try:
        engine.hire_manager(env, p)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    return _result(events=[_event(
        "fame", _fame_line(p, "manager_hired") or
        "I signed a manager.", p)], money_entries=money)


def cmd_fire_manager(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    engine = _require_fame_engine()
    track = _track_state(env, engine, p)
    _check(bool(track) and track.get("manager"), "not_allowed",
           "you don't have a manager")
    try:
        engine.fire_manager(env, p)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    return _result(events=[_event(
        "fame", _fame_line(p, "manager_fired") or
        "I ended the management agreement.", p)])


def _music_practice_gain(env, p, amount=2):
    """Every gig practises the craft: a small DETERMINISTIC
    musicianship gain (no rng — replay-safe), clamped to headroom.
    This is the real path in: baseline musicianship (0-7) plus a
    couple of years of busking clears the entry role's gate."""
    try:
        from src.game.features.skills import state as skills_state
        values = skills_state.values(env, p.person_id)
        headroom = 100 - int(values.get("instrument", 0))
        if headroom <= 0:
            return 0
        gain = min(amount, headroom)
        skills_state.add_gain(env, p.person_id, "instrument", gain,
                              "gig_played", getattr(p, "age", 0))
        return gain
    except Exception:
        return 0


def cmd_play_gig(context, p, payload, rng):
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "music actions need the game service context")
    from src.game.content import fame as content
    gid = (payload or {}).get("gig_id")
    _check(isinstance(gid, str) and gid, "invalid_input",
           "gig_id must be a non-empty string")
    row = content.gig(gid)
    _check(row is not None, "invalid_input",
           "unknown gig: %r" % (gid,))
    engine = _require_fame_engine()
    track = _track_state(env, engine, p)
    ok, reason = _music_gate(env, p, row, track)
    _check(ok, "not_allowed", reason or "not eligible yet")
    try:
        amount, gigs_played = engine.play_gig(env, p, gig_id=gid)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))
    _music_practice_gain(env, p)
    situation = "gig_good" if (amount or 0) > 0 else "gig_bad"
    return _result(events=[_event(
        "fame", _fame_line(p, situation, label=row["label"]) or
        "I played %s." % row["label"], p)])


_FAME_SELF_ACTIONS = {
    "open_account": cmd_open_account,
    "post": cmd_post,
    "join_music": cmd_join_music,
    "quit_music": cmd_quit_music,
    "hire_manager": cmd_hire_manager,
    "fire_manager": cmd_fire_manager,
    "play_gig": cmd_play_gig,
    "advance_track": cmd_advance_track,
}


def _indefinite_name(label):
    article = "an" if str(label)[:1].lower() in "aeiou" else "a"
    return "%s %s" % (article, label)


def fame_specs(context):
    """C-owned M11 specs (B's Fame screen renders these). Pure read;
    empty until A's fame engine lands (the M10 pattern)."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    engine = _fame_engine()
    if engine is None:
        return []
    p = _player(context)
    from src.game.content import fame as content
    base = {"category": "fame", "limits": []}
    specs = []
    # the account map lives in A's frozen envelope shape §2 — read
    # directly (A exposes leaves, not an accounts accessor)
    accounts = ((env.get("fame") or {}).get("accounts") or {})
    for platform in content.platforms():
        if platform["platform_id"] in accounts:
            continue
        ok = p.age >= platform["min_age"]
        specs.append({**base, "id": "open_account",
                      "label": "Join %s" % platform["label"],
                      "platform_id": platform["platform_id"],
                      "enabled": ok,
                      "reason": None if ok else
                      "you must be at least %d to join %s"
                      % (platform["min_age"], platform["label"]),
                      "known_costs": [],
                      "inputs": [{
                          "id": "handle", "type": "text",
                          "label": "Handle (optional)",
                          "required": False}]})
    year = (env.get("turn") or {}).get("turn_id")
    used_posts = ((env.get("fame") or {}).get("year_posts") or {})
    cap = getattr(engine, "POSTS_PER_PLATFORM_PER_YEAR", 4)
    for platform in content.platforms():
        pid = platform["platform_id"]
        if pid not in accounts:
            continue
        n_used = int((used_posts.get(year) or {}).get(pid, 0))
        ok_post = n_used < cap
        post_reason = None if ok_post else (
            "you've posted enough this year — audiences need space")
        for kind in platform["post_types"]:
            post_type = content.post_type(kind)
            specs.append({**base, "id": "post",
                          "label": post_type["label"]
                          + " (%s)" % platform["label"],
                          "platform_id": pid,
                          "post_type_id": kind, "enabled": ok_post,
                          "reason": post_reason, "known_costs": []})
    # the ONE music track (ruling 1) — A's careers wiring makes each
    # join a REAL assignment; specs mirror A's gates with C's data
    track = _track_state(env, engine, p)
    on_track = bool(track) and track.get("role_id") is not None
    for role in content.music_roles():
        if on_track:
            ok, reason = False, \
                "you're already on the track — quit first"
        else:
            ok, reason = _music_gate(env, p, role, track)
        specs.append({**base, "id": "join_music",
                      "label": "Become %s" % _indefinite_name(role["label"]),
                      "role_id": role["role_id"],
                      "enabled": ok, "reason": reason,
                      "known_costs": []})
    if on_track:
        role = content.music_role(track["role_id"])
        roles = content.music_roles()
        rids = [r["role_id"] for r in roles]
        idx = rids.index(track["role_id"]) \
            if track["role_id"] in rids else -1
        if 0 <= idx < len(roles) - 1:
            nxt = roles[idx + 1]
            ok = engine.next_step_ready(env, p)
            specs.append({**base, "id": "advance_track",
                          "label": "Break through as %s" % nxt["label"],
                          "role_id": nxt["role_id"],
                          "enabled": ok,
                          "reason": None if ok else
                          "not ready yet — build your instrument skill and gig experience",
                          "known_costs": []})
        specs.append({**base, "id": "quit_music",
                      "label": "Step away from %s"
                      % (role or {}).get("label", "the music"),
                      "enabled": True, "reason": None,
                      "known_costs": []})
        if track.get("manager"):
            specs.append({**base, "id": "fire_manager",
                          "label": "End the management agreement",
                          "enabled": True, "reason": None,
                          "known_costs": []})
        else:
            ok = p.age >= 18
            reason = None if ok else \
                "you must be 18 or older to sign a manager"
            if ok and p.money < _FAME_MANAGER_FEE:
                ok, reason = False, \
                    "the signing fee is $%d and you have $%d" \
                    % (_FAME_MANAGER_FEE, p.money)
            specs.append({**base, "id": "hire_manager",
                          "label": "Hire a manager ($%d signing fee)"
                          % _FAME_MANAGER_FEE,
                          "enabled": ok, "reason": reason,
                          "known_costs": [{"label": "Signing fee",
                                           "amount": _FAME_MANAGER_FEE}]})
    for gig_row in content.gigs():
        if hasattr(engine, "gig_eligibility"):
            ok, reason = engine.gig_eligibility(
                env, p, gig_row["gig_id"])
        else:
            ok, reason = _music_gate(env, p, gig_row, track)
        specs.append({**base, "id": "play_gig",
                      "label": "Play: %s" % gig_row["label"],
                      "gig_id": gig_row["gig_id"],
                      "enabled": ok, "reason": reason,
                      "known_costs": []})
    return specs


# ---- M12 Batch 1 royalty adapters (Kimi C) -----------------------------

_ROYALTY_READ_SEAMS = ("membership", "eligibility",
                       "designation_candidates", "royalty_view")


def _royalty_engine():
    try:
        from src.game.features import royalty as engine
    except ImportError:
        return None
    return engine


def _require_royalty_seam(engine, name):
    fn = getattr(engine, name, None) if engine is not None else None
    _check(callable(fn), "not_available",
           "the royalty engine seam %s has not landed yet" % name)
    return fn


def _require_royalty_engine():
    engine = _royalty_engine()
    _check(engine is not None, "not_available",
           "the royalty engine has not landed yet")
    return engine


def _strict_payload(payload, expected_keys):
    _check(isinstance(payload, dict), "invalid_input",
           "payload must be an object")
    _check(set(payload.keys()) == set(expected_keys), "invalid_input",
           "payload must have exactly the keys: %s"
           % ", ".join(sorted(expected_keys)))


def cmd_royal_household_visit(context, p, payload, rng):
    _strict_payload(payload, ("kingdom_id",))
    kid = payload["kingdom_id"]
    _check(isinstance(kid, str) and bool(kid), "invalid_input",
           "kingdom_id must be a non-empty string")
    from src.game.content import royalty as content
    row = content.kingdom(kid)
    _check(row is not None, "invalid_input",
           "unknown royal kingdom: %r" % (kid,))
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "royal visits need the game service context")
    engine = _require_royalty_engine()
    visit_fn = _require_royalty_seam(engine, "visit_household")
    elig_fn = _require_royalty_seam(engine, "eligibility")
    el = elig_fn(env, p, "royal_household_visit", {"kingdom_id": kid})
    _check(bool(el.get("enabled")), "not_allowed",
           el.get("reason") or "you cannot visit that household right now")
    try:
        res = visit_fn(env, p, kid)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))

    npc_pid = (res or {}).get("person_id") if isinstance(res, dict) else None
    npc_name = None
    if isinstance(npc_pid, str) and npc_pid:
        person = (getattr(context, "people_by_id", None) or {}).get(npc_pid)
        npc_name = getattr(person, "name", None) \
            or getattr(person, "first_name", None)
    who = npc_name or ("a member of %s" % content.house(row["house_id"])["label"])
    text = ("I attended %s's household gathering and met %s. It was a free, "
            "unpressured introduction — nothing about courtship or marriage "
            "was promised, and I can build an ordinary acquaintance through "
            "the usual ways or simply walk away." % (row["label"], who))
    ev = _event("royalty", text, p)
    if isinstance(npc_pid, str) and npc_pid:
        ev["person_ids"].append(npc_pid)
    return _result(events=[ev])


def cmd_royal_designate_heir(context, p, payload, rng):
    _strict_payload(payload, ("person_id", "confirmed"))
    confirmed = payload["confirmed"]
    _check(isinstance(confirmed, bool), "invalid_input",
           "confirmed must be a boolean")
    _check(confirmed is True, "not_allowed",
           "you must explicitly confirm changing the crown heir designation")
    pid = payload["person_id"]
    _check(pid is None or (isinstance(pid, str) and bool(pid)), "invalid_input",
           "person_id must be a non-empty string or null (explicit revoke)")
    target_person = None
    if pid is not None:
        target_person = _find_person(context, pid)
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "heir designation needs the game service context")
    engine = _require_royalty_engine()
    des_fn = _require_royalty_seam(engine, "designate_heir")
    elig_fn = _require_royalty_seam(engine, "eligibility")
    el = elig_fn(env, p, "royal_designate_heir",
                 {"person_id": pid, "confirmed": True})
    _check(bool(el.get("enabled")), "not_allowed",
           el.get("reason") or "that crown heir designation is not available")
    try:
        res = des_fn(env, p, person_id=pid, confirmed=True)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))

    if pid is None:
        text = ("I have revoked my choice of a designated crown heir. The crown "
                "now passes by birth-order primogeniture again; nobody's royal "
                "birthright was removed and my private will is unchanged.")
    else:
        name = getattr(target_person, "name", None) \
            or getattr(target_person, "first_name", None) \
            or "my chosen relative"
        if isinstance(res, dict) and res.get("changed") is False:
            text = ("%s remains my designated crown heir. The crown, royal "
                    "office and crown estates still transfer only at "
                    "succession; my private will is unchanged." % name)
        else:
            text = ("I have formally named %s as my designated crown heir. "
                    "They receive the crown, royal office and crown estates "
                    "at succession only if still eligible — otherwise the "
                    "crown follows birth order, and my private will never "
                    "changes." % name)
    ev = _event("royalty", text, p)
    if pid is not None:
        ev["person_ids"].append(pid)
    return _result(events=[ev])


def _signed(n):
    n = int(n or 0)
    return ("%+d" % n) if n else "0"


def cmd_royal_duty(context, p, payload, rng):
    _strict_payload(payload, ("duty_id",))
    did = payload["duty_id"]
    _check(isinstance(did, str) and bool(did), "invalid_input",
           "duty_id must be a non-empty string")
    from src.game.content import royalty as content
    row = content.duty(did)
    _check(row is not None, "invalid_input",
           "unknown royal duty: %r" % (did,))
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "royal duties need the game service context")
    engine = _require_royalty_engine()
    perform_fn = _require_royalty_seam(engine, "perform_duty")
    elig_fn = _require_royalty_seam(engine, "eligibility")
    el = elig_fn(env, p, "royal_duty", {"duty_id": did})
    _check(bool(el.get("enabled")), "not_allowed",
           el.get("reason") or "you cannot perform that duty right now")
    try:
        res = perform_fn(env, p, duty_id=did)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))

    res = res if isinstance(res, dict) else {}
    text = ("I completed a royal duty: %s. Public approval changed by %s "
            "and stress by %s; %s duty slots remain this year, and I "
            "posted no extra money entries." % (
                row["label"],
                _signed(res.get("approval_delta", row["approval_delta"])),
                _signed(res.get("stress_delta", row["stress_delta"])),
                res.get("budget_remaining", "?")))
    return _result(events=[_event("royalty", text, p)])


def cmd_royal_rest(context, p, payload, rng):
    _strict_payload(payload, ())
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "royal rest needs the game service context")
    engine = _require_royalty_engine()
    rest_fn = _require_royalty_seam(engine, "rest")
    elig_fn = _require_royalty_seam(engine, "eligibility")
    el = elig_fn(env, p, "royal_rest", {})
    _check(bool(el.get("enabled")), "not_allowed",
           el.get("reason") or "royal rest is not available right now")
    try:
        res = rest_fn(env, p)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))

    sd = (res or {}).get("stress_delta", 0) if isinstance(res, dict) else 0
    text = ("I took a quiet day of royal rest away from court. My stress "
            "changed by %s; my yearly duty budget is untouched and it "
            "cost nothing. Public approval is tracked separately from "
            "my tabloid reputation." % _signed(sd))
    return _result(events=[_event("royalty", text, p)])


def _royalty_recovery_target(env, engine, value):
    occ_key = value.get("occurrence_key")
    scandals = ((env.get("fame") or {}).get("scandals") or [])
    if occ_key:
        lookup = getattr(engine, "royal_scrutiny_scandal_id", None)
        if not callable(lookup):
            return None
        sid = lookup(env, occ_key)
        if not sid:
            return None
        return next((s for s in scandals
                     if s.get("scandal_id") == sid
                     and s.get("status") == "active"), None)
    return next((s for s in scandals if s.get("status") == "active"),
                None)


def royalty_op_eligibility(env, person, value, occurrence=None):
    """Shared pure serve/resolve gate for domain.royalty values.

    Returns (enabled, reason). Never mutates, never turns a missing A
    seam into enabled (fail closed). `occurrence` is a TRUSTED server
    occurrence (never read from client value/payload) used only so A's
    replay-aware authority can recognise a completed operation before
    the fresh-action budget/active gates."""
    if not isinstance(value, dict) or person is None:
        return False, "invalid royal event effect"
    if not isinstance(env, dict):
        return False, "royal effects need the game service context"
    engine = _royalty_engine()
    if engine is None or not callable(getattr(engine, "membership", None)):
        return False, "the royal engine is not available right now"
    op = value.get("op")
    pid = getattr(person, "person_id", None)
    occ = occurrence if isinstance(occurrence, str) and occurrence else None
    if op == "duty":
        if not callable(getattr(engine, "perform_duty", None)) \
                or not callable(getattr(engine, "eligibility", None)):
            return False, "the royal duty seam is not available yet"
        did = value.get("duty_id")
        payload = {"duty_id": did}
        if occ is not None:
            payload["occurrence"] = occ
        el = engine.eligibility(env, person, "royal_duty", payload)
        return bool(el.get("enabled")), el.get("reason")
    if op == "rest":
        if not callable(getattr(engine, "rest", None)) \
                or not callable(getattr(engine, "eligibility", None)):
            return False, "the royal rest seam is not available yet"
        el = engine.eligibility(env, person, "royal_rest", {})
        return bool(el.get("enabled")), el.get("reason")
    if op == "decline_duty":
        # Claude ruling (fix round 2): free decline/let-it-pass is ALWAYS
        # enabled (even for a former consort); A's aligned decline_duty
        # is a pure zero-effect no-op exit.
        return True, None
    if op == "scrutiny_start":
        if not callable(getattr(engine, "start_royal_scrutiny", None)):
            return False, "the royal scrutiny bridge is not available yet"
        active_fn = getattr(engine, "is_active_household_member", None)
        if not callable(active_fn):
            return False, "the active royal membership authority is not available yet"
        # A's start_royal_scrutiny replays an already-recorded bridge
        # occurrence before checking active participation; mirror that.
        if occ is not None and callable(
                getattr(engine, "royal_scrutiny_scandal_id", None)) \
                and engine.royal_scrutiny_scandal_id(env, occ):
            return True, None
        if not active_fn(env, pid):
            return False, "only active royal household members face official royal scrutiny"
        return True, None
    if op == "scrutiny_recover":
        if not callable(getattr(engine, "royal_scrutiny_scandal_id", None)):
            return False, "the royal scrutiny bridge is not available yet"
        from src.game.features import fame as fame_mod
        if not callable(getattr(fame_mod, "resolve_scandal", None)):
            return False, "the M11 recovery seam is not available yet"
        if _royalty_recovery_target(env, engine, value) is None:
            if value.get("occurrence_key"):
                return False, "that scrutiny story is not active or cannot be found"
            return False, "there is no active tabloid scrutiny to recover from"
        return True, None
    if op == "approval":
        if not callable(getattr(engine, "apply_event_approval", None)):
            return False, "the royal event approval seam is not available yet"
        if engine.membership(env, pid) is None:
            return False, "only royal family members receive royal approval effects"
        return True, None
    if op == "arc_flag":
        if not callable(getattr(engine, "set_arc_flag", None)):
            return False, "the royal arc-flag seam is not available yet"
        if engine.membership(env, pid) is None:
            return False, "only royal family members carry royal arc flags"
        return True, None
    if op == "exile":
        # Authored-consequence exile only (Claude ruling): A's set_exile.
        if not callable(getattr(engine, "set_exile", None)):
            return False, "the royal exile seam is not available yet"
        mem = engine.membership(env, pid)
        # Trusted-occurrence replay BEFORE fresh-action gates: a matching
        # completed exile (even after return/reload) replays as a no-op;
        # conflicting reuse is refused before any mutation.
        prior_fn = getattr(engine, "exile_occurrence", None)
        if occ is not None and callable(prior_fn):
            prior = prior_fn(env, occ)
            if prior is not None:
                if prior.get("kind") == "exile" \
                        and prior.get("person_id") == pid:
                    return True, None
                return False, "that royal occurrence was already used for a different action"
        if mem is None:
            return False, "only royal family members can be sent into exile"
        if mem.get("exiled"):
            return False, "you are already living in exile"
        return True, None
    if op == "designate":
        # Event designation/change/revoke through A's designate_heir
        # authority (minors/regency/ineligible/stale refused by A's
        # shared gate). The target was bound ONCE at serve time.
        if not callable(getattr(engine, "designate_heir", None)) \
                or not callable(getattr(engine, "eligibility", None)):
            return False, "the crown heir designation seam is not available yet"
        if "person_id" not in value:
            return False, "no eligible royal family member can be named right now"
        target = value["person_id"]
        if target is not None and (not isinstance(target, str) or not target):
            return False, "invalid crown heir designation target"
        el = engine.eligibility(env, person, "royal_designate_heir",
                                {"person_id": target, "confirmed": True})
        return bool(el.get("enabled")), el.get("reason")
    return False, "unknown royal event operation"


def royalty_event_confirmation(value, inputs):
    """Explicit player-submitted confirmation for event designation
    ops (never read from the stored operation). Missing/non-bool ->
    invalid_input (400); explicit false -> not_allowed (409)."""
    if not isinstance(value, dict) or value.get("op") != "designate":
        return
    _check(isinstance(inputs, dict) and "confirmed" in inputs,
           "invalid_input",
           "confirm the crown heir change with the confirmed checkbox")
    _check(isinstance(inputs["confirmed"], bool), "invalid_input",
           "confirmed must be a boolean")
    _check(inputs["confirmed"] is True, "not_allowed",
           "you must explicitly confirm changing the crown heir designation")


def _royalty_domain(context, player, bindings, value, rng,
                    occurrence_id=None, inputs=None):
    """domain.royalty applier: calls ONLY A's appliers (and M11's frozen
    resolve_scandal for free recovery). A posts any money legs or none;
    C always returns money=[] so no leg or stat is ever applied twice."""
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "not_available",
           "royal effects need the game service context")
    _check(isinstance(value, dict), "invalid_input",
           "royal domain effect must be an object")
    occ = occurrence_id if isinstance(occurrence_id, str) and occurrence_id \
        else None
    ok, why = royalty_op_eligibility(env, player, value, occurrence=occ)
    _check(ok, "not_allowed",
           why or "this royal action is not available right now")
    engine = _require_royalty_engine()
    op = value.get("op")
    try:
        if op == "duty":
            did = value["duty_id"]
            res = _require_royalty_seam(engine, "perform_duty")(
                env, player, duty_id=did, occurrence=occ)
            from src.game.content import royalty as content
            label = (content.duty(did) or {}).get("label") or "a royal duty"
            res = res if isinstance(res, dict) else {}
            text = ("I carried out the royal duty '%s': public approval "
                    "changed by %s, stress by %s, with %s duty slots "
                    "left this year." % (
                        label,
                        _signed(res.get("approval_delta")),
                        _signed(res.get("stress_delta")),
                        res.get("budget_remaining", "?")))
            return [_event("royalty", text, player)], []
        if op == "decline_duty":
            _require_royalty_seam(engine, "decline_duty")(
                env, player, duty_id=value.get("duty_id"), occurrence=occ)
            return [], []
        if op == "rest":
            res = _require_royalty_seam(engine, "rest")(
                env, player, occurrence=occ)
            sd = (res or {}).get("stress_delta", 0) \
                if isinstance(res, dict) else 0
            text = ("I stepped back from court for a free day of royal "
                    "rest; my stress changed by %s and no money or duty "
                    "slots were spent." % _signed(sd))
            return [_event("royalty", text, player)], []
        if op == "scrutiny_start":
            sev = value.get("severity", 1)
            sid_fn = _require_royalty_seam(engine, "start_royal_scrutiny")
            sid_fn(env, player, kind=value["kind"],
                   label=value["label"], severity=int(sev),
                   occurrence=occ)
            text = ("A tabloid story about %s has put my household under "
                    "scrutiny. It uses the ordinary M11 scandal record — "
                    "not a separate royal scandal list — and free "
                    "recovery stays open." % value["label"])
            return [_event("royalty", text, player)], []
        if op == "scrutiny_recover":
            target = _royalty_recovery_target(env, engine, value)
            _check(target is not None, "not_allowed",
                   "there is no active scrutiny story to recover from")
            from src.game.features import fame as fame_mod
            fame_mod.resolve_scandal(env, player, target["scandal_id"])
            text = ("I responded openly and put the tabloid story '%s' to "
                    "rest through the shared M11 recovery path, without "
                    "paying for press. My public approval score is "
                    "separate from M11 reputation." % target["label"])
            return [_event("royalty", text, player)], []
        if op == "approval":
            actual = _require_royalty_seam(engine, "apply_event_approval")(
                env, player, value["delta"], occurrence=occ)
            text = ("My steady public service shifted royal public approval "
                    "by %s through the household's once-only trust record "
                    "(separate from tabloid reputation)." % _signed(actual))
            return [_event("royalty", text, player)], []
        if op == "arc_flag":
            set_flag_fn = _require_royalty_seam(engine, "set_arc_flag")
            set_flag_fn(env, player, value["flag"],
                        value=value.get("value", True),
                        scope=value.get("scope", "life"), occurrence=occ)
            return [], []
        if op == "exile":
            prior = None
            prior_fn = getattr(engine, "exile_occurrence", None)
            if occ is not None and callable(prior_fn):
                prior = prior_fn(env, occ)
            kid = (prior or {}).get("kingdom_id") or (engine.membership(
                env, getattr(player, "person_id", None)) or {}).get(
                    "kingdom_id")
            _require_royalty_seam(engine, "set_exile")(
                env, player, kingdom_id=kid, occurrence=occ)
            text = ("The rift ended with my leaving court for exile. My "
                    "birthright and private belongings remain mine, and "
                    "after a full year I may ask to return.")
            return [_event("royalty", text, player)], []
        if op == "designate":
            royalty_event_confirmation(value, inputs)
            target = value["person_id"]
            res = _require_royalty_seam(engine, "designate_heir")(
                env, player, person_id=target, confirmed=True,
                occurrence=occ)
            if target is None:
                text = ("I formally revoked my choice of a designated crown "
                        "heir. The crown follows birth order again; no "
                        "birthright was removed and my private will is "
                        "unchanged.")
                return [_event("royalty", text, player)], []
            who = _find_person(context, target)
            name = getattr(who, "name", None) or "my chosen relative"
            if isinstance(res, dict) and res.get("changed") is False:
                text = ("%s remains my designated crown heir; nothing about "
                        "the crown or my private will changed." % name)
            else:
                text = ("I formally named %s as my designated crown heir. "
                        "The crown, royal office and crown estates pass to "
                        "them at succession only if they are still eligible "
                        "— otherwise birth order applies — and my private "
                        "will is untouched." % name)
            ev = _event("royalty", text, player)
            ev["person_ids"].append(target)
            return [ev], []
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))
    raise RuleError("invalid_input", "unknown royal event operation")


register_domain_effect("royalty", _royalty_domain)


def royalty_finance_lines(view):
    """Display-ready allowance/estate finance lines composed ONLY of
    A's verbatim strings from royalty_view (zero client math, zero
    recomputed amounts, no invented forecasts)."""
    if not isinstance(view, dict):
        return {"lines": [], "allowance_lines": [], "estate_lines": []}
    al = view.get("allowance") or {}
    es = view.get("estates") or {}
    allowance_lines = [
        al[k] for k in ("line", "last_payment_line", "next_year_line")
        if isinstance(al.get(k), str) and al[k].strip()
    ]
    # One card-level private-vs-office note, never per-row upkeep/use
    # explanations repeated across the estate list.
    pn = es.get("private_note_line")
    estate_lines = [pn] if isinstance(pn, str) and pn.strip() else []
    return {"allowance_lines": allowance_lines,
            "estate_lines": estate_lines,
            "lines": allowance_lines + estate_lines}


def _cmd_royal_confirmed_exit(context, p, payload, action_id):
    _strict_payload(payload, ("kingdom_id", "confirmed"))
    kid = payload["kingdom_id"]
    _check(isinstance(kid, str) and bool(kid), "invalid_input",
           "kingdom_id must be a non-empty string")
    confirmed = payload["confirmed"]
    _check(isinstance(confirmed, bool), "invalid_input",
           "confirmed must be a boolean")
    _check(confirmed is True, "not_allowed",
           "you must explicitly confirm this royal exit")
    env = getattr(context, "_env", None)
    _check(isinstance(env, dict), "invalid_input",
           "royal exit actions need the game service context")
    engine = _require_royalty_engine()
    elig_fn = _require_royalty_seam(engine, "eligibility")
    el = elig_fn(env, p, action_id, {"kingdom_id": kid, "confirmed": True})
    _check(bool(el.get("enabled")), "not_allowed",
           el.get("reason") or "this royal action is not available right now")

    if action_id == "royal_abdicate":
        fn = _require_royalty_seam(engine, "abdicate")
    else:
        fn = _require_royalty_seam(engine, "request_return")
    try:
        fn(env, p, kingdom_id=kid, confirmed=True)
    except PermissionError as e:
        raise RuleError("not_allowed", str(e))
    except ValueError as e:
        raise RuleError("invalid_input", str(e))

    if action_id == "royal_abdicate":
        text = ("I have formally and freely abdicated the crown as an adult "
                "sovereign acting of my own choice. My own personal "
                "succession rights are permanently renounced, while the "
                "crown, royal office and crown estates pass once together "
                "by royal succession (a still-eligible designated heir "
                "first, otherwise birth order). My children's remaining "
                "rights follow crown law; my private property, private "
                "will and private job are untouched, and no money or "
                "housing fee was charged.")
    else:
        text = ("I have made a free, explicitly confirmed request to "
                "return from my former royal exit. Where permitted this "
                "restores only future eligibility: it never unseats a "
                "current sovereign, never grants back-pay of missed "
                "allowances, leaves private property and private life "
                "intact, and uses the free housing fallback with no fee.")
    return _result(events=[_event("royalty", text, p)])


def cmd_royal_abdicate(context, p, payload, rng):
    return _cmd_royal_confirmed_exit(context, p, payload, "royal_abdicate")


def cmd_royal_request_return(context, p, payload, rng):
    return _cmd_royal_confirmed_exit(context, p,
                                    payload, "royal_request_return")


_ROYALTY_SELF_ACTIONS = {
    "royal_household_visit": cmd_royal_household_visit,
    "royal_designate_heir": cmd_royal_designate_heir,
    "royal_duty": cmd_royal_duty,
    "royal_rest": cmd_royal_rest,
    "royal_abdicate": cmd_royal_abdicate,
    "royal_request_return": cmd_royal_request_return,
}


def royalty_specs(context):
    """C-owned M12 specs (pure read; Claude Option A for heir specs).
    Visit + heir designation plus Batch 2 duty/rest for royal members.
    Every enabled/reason/known_costs comes verbatim from A's eligibility.
    Batch 3 adds confirmed abdicate + request-return specs. There is NO
    self-exile or separate revoke command. Allowance/estates have NO
    action specs (paid at A's yearly seam, estate cards carry no tiles)."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    engine = _royalty_engine()
    if engine is None or any(not callable(getattr(engine, s, None))
                             for s in _ROYALTY_READ_SEAMS):
        return []
    from src.game.content import royalty as content
    p = _player(context)
    base = {"category": "royalty", "limits": []}
    specs = []

    for k in content.kingdoms():
        kid = k["kingdom_id"]
        el = engine.eligibility(env, p, "royal_household_visit",
                                {"kingdom_id": kid})
        specs.append({**base, "id": "royal_household_visit",
                      "label": "Visit %s's royal household" % k["label"],
                      "kingdom_id": kid, "inputs": [],
                      "enabled": bool(el.get("enabled")),
                      "reason": el.get("reason"),
                      "known_costs": list(el.get("known_costs") or []),
                      "description": (
                          "A free household gathering open to adult visitors "
                          "wherever you live — you do not need to live in %s "
                          "or be wealthy or famous. You meet one adult member "
                          "of %s for an unpressured introduction; there is no "
                          "obligation to court or marry them, and walking "
                          "away afterwards is free. Household custom: %s"
                          % (k["label"],
                             content.house(k["house_id"])["label"],
                             k["custom"]))})

    m = engine.membership(env, p.person_id)
    if m:
        viewer_youth = getattr(p, "age", 0) < 18
        for d in content.duties():
            # Cohort visibility: adults see adult duties, youths see
            # supervised youth duties; A's eligibility still supplies
            # enabled/reason and enforces age/supervised gates on dispatch.
            if (d["min_age"] < 18) != viewer_youth:
                continue
            did = d["duty_id"]
            el = engine.eligibility(env, p, "royal_duty",
                                    {"duty_id": did})
            specs.append({**base, "id": "royal_duty",
                          "label": d["label"], "duty_id": did,
                          "inputs": [],
                          "limits": ["uses one yearly duty slot",
                                     "no monetary cost"],
                          "approval_delta": d["approval_delta"],
                          "stress_delta": d["stress_delta"],
                          "effects": ["%+d approval" % d["approval_delta"],
                                      "%+d stress" % d["stress_delta"]],
                          "enabled": bool(el.get("enabled")),
                          "reason": el.get("reason"),
                          "known_costs": list(el.get("known_costs") or []),
                          "description": d["description"]})
        el = engine.eligibility(env, p, "royal_rest", {})
        relief = getattr(engine, "REST_STRESS_RELIEF", None)
        stress_delta = -relief if isinstance(relief, int) \
            and not isinstance(relief, bool) else -8
        relief_txt = "by %d" % abs(stress_delta)
        specs.append({**base, "id": "royal_rest",
                      "label": "Take a quiet day of royal rest",
                      "inputs": [], "limits": ["once per year"],
                      "approval_delta": 0,
                      "stress_delta": stress_delta,
                      "effects": ["%+d stress" % stress_delta],
                      "enabled": bool(el.get("enabled")),
                      "reason": el.get("reason"),
                      "known_costs": list(el.get("known_costs") or []),
                      "description": (
                          "Rest away from public duties once a year. "
                          "Reduces stress %s without spending any duty "
                          "slots or charging money. Once taken, rest "
                          "stays disabled with A's reason until your "
                          "next birthday year; declining is separate "
                          "and always free." % relief_txt)})
    if m and m.get("is_sovereign") and m.get("kingdom_id"):
        kid = m["kingdom_id"]
        view = engine.royalty_view(env) or {}
        des = view.get("designation") or {}
        current_pid = des.get("person_id") if isinstance(des, dict) else None
        for cand in engine.designation_candidates(env, kid):
            if not cand.get("eligible"):
                continue
            pid = cand["person_id"]
            if current_pid is not None and pid == current_pid:
                continue
            el = engine.eligibility(
                env, p, "royal_designate_heir",
                {"person_id": pid, "confirmed": True})
            label = cand.get("label") or "your relative"
            rel = cand.get("relationship_label") or "royal relative"
            specs.append({**base, "id": "royal_designate_heir",
                          "label": "Name %s as crown heir" % label,
                          "person_id": pid, "confirmed": True,
                          "inputs": [], "known_costs": [],
                          "enabled": bool(el.get("enabled")),
                          "reason": el.get("reason"),
                          "description": (
                              "Name %s (your %s) as your chosen heir to the "
                              "crown. This is free and you can change or "
                              "revoke it at any time while you reign. If they "
                              "are still eligible at succession they receive "
                              "the crown, royal office and crown estates "
                              "together; otherwise birth-order primogeniture "
                              "applies. Your private will, private property "
                              "and playable heir are never changed by this."
                              % (label, rel.lower()))})
        if current_pid is not None:
            el = engine.eligibility(
                env, p, "royal_designate_heir",
                {"person_id": None, "confirmed": True})
            specs.append({**base, "id": "royal_designate_heir",
                          "label": "Revoke heir designation (return to birth order)",
                          "person_id": None, "confirmed": True,
                          "inputs": [], "known_costs": [],
                          "enabled": bool(el.get("enabled")),
                          "reason": el.get("reason"),
                          "description": (
                              "Withdraw your current choice of crown heir so "
                              "future succession returns to default absolute "
                              "primogeniture (eldest eligible branch first). "
                              "This is free, removes nobody's royal "
                              "birthright, and leaves your private will and "
                              "private property untouched.")})
    if m and m.get("is_sovereign") and m.get("kingdom_id"):
        # Emitted for reigning sovereigns including minor/regency ones,
        # with enabled/reason always from A (disabled under regency).
        kid = m["kingdom_id"]
        el = engine.eligibility(
            env, p, "royal_abdicate",
            {"kingdom_id": kid, "confirmed": True})
        specs.append({**base, "id": "royal_abdicate",
                      "label": "Abdicate the crown permanently",
                      "kingdom_id": kid, "confirmed": True,
                      "inputs": [], "limits": ["no monetary cost"],
                      "known_costs": list(el.get("known_costs") or []),
                      "enabled": bool(el.get("enabled")),
                      "reason": el.get("reason"),
                      "description": (
                          "Permanently surrender your own rights to this "
                          "crown. This is free and needs your explicit "
                          "confirmation, but cannot be undone: the crown, "
                          "royal office and crown estates pass once to an "
                          "eligible designated heir if one is still "
                          "valid, otherwise by birth-order primogeniture. "
                          "It does not automatically disinherit your "
                          "children, and never changes your private will, "
                          "private property or private job. No self-exile "
                          "command exists; exile only ever comes from "
                          "authored events.")})
    if m and m.get("exiled") and m.get("kingdom_id"):
        # Return is exile-only per A's gate; a permanently renounced
        # (abdicated) person is never offered a disabled return tile.
        kid = m["kingdom_id"]
        el = engine.eligibility(
            env, p, "royal_request_return",
            {"kingdom_id": kid, "confirmed": True})
        specs.append({**base, "id": "royal_request_return",
                      "label": "Request return to the royal family",
                      "kingdom_id": kid, "confirmed": True,
                      "inputs": [], "limits": ["no monetary cost"],
                      "known_costs": list(el.get("known_costs") or []),
                      "enabled": bool(el.get("enabled")),
                      "reason": el.get("reason"),
                      "description": (
                          "Ask to return after exile with "
                          "your explicit confirmation. Free and without "
                          "any paid housing or relocation fee. Return "
                          "never displaces the current sovereign and "
                          "grants no back-pay of missed allowances; any "
                          "restored future eligibility and free fallback "
                          "housing follow A's gate.")})
    return specs


def business_specs(context):
    """C-owned M10 specs (B's Business screen + Assets section render
    these). Pure read."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return []
    p = _player(context)
    from src.game.content import business as content
    specs = []
    base = {"category": "business", "limits": []}
    age = getattr(p, "age", 0)
    mine = _active_business(env, p)
    if age < 18:
        return specs
    for item in content.businesses():
        price = _local_quote(env, p, item["startup_cost"])
        ok, reason = True, None
        if mine is not None:
            ok, reason = False, "you already run a business — " \
                "sell or close it first"
        elif p.money < item["min_cash_to_start"]:
            ok, reason = False, "you need $%d set aside to survive " \
                "the first year" % item["min_cash_to_start"]
        elif p.money < price:
            ok, reason = False, "cannot afford it"
        specs.append({**base, "id": "start_business",
                      "label": "Start %s" % item["label"].lower(),
                      "description": item["description"],
                      "business_id": item["business_id"],
                      "enabled": ok, "reason": reason,
                      "known_costs": [{"label": "Capital",
                                       "amount": price}]})
    for item in content.instruments():
        engine = _business_engine()
        price = None
        if engine is not None:
            try:
                price = engine.market_price(env,
                                            item["instrument_id"])
            except Exception:
                price = None
        fee = int(item.get("fee_per_trade") or 0)
        ok = p.money > fee + (price or 100)
        specs.append({**base, "id": "invest",
                      "label": "Invest in %s" % item["label"],
                      "instrument_id": item["instrument_id"],
                      "enabled": ok,
                      "reason": None if ok else "cannot afford it",
                      "known_costs": [{"label": "Broker fee (in the "
                                       "trade leg)", "amount": fee}],
                      "inputs": [{
                          "id": "amount", "type": "number",
                          "label": "Amount to invest ($)",
                          "min": 100, "max": max(100, p.money),
                          "required": True, "integer": True}]})
    for asset_id, home in ((env.get("assets") or {})
                           .get("homes") or {}).items():
        if home.get("status") != "owned" or home.get("office_held") \
                or home.get("rental") or home.get("tenancy") \
                or home.get("owner_id") not in (
                    None, getattr(p, "person_id", None)):
            continue
        specs.append({**base, "id": "rent_out_home",
                      "label": "Rent out %s"
                      % home.get("label", "the place"),
                      "asset_id": asset_id, "enabled": True,
                      "reason": None, "known_costs": []})
    for asset_id, home in ((env.get("assets") or {})
                           .get("homes") or {}).items():
        # a sold home keeps its old lease record; only a home still
        # owned has a tenancy to end (the engine's own rule)
        if home.get("status") != "owned" or home.get("owner_id") \
                != getattr(p, "person_id", None):
            continue
        _status = (home.get("rental") or {}).get("status")
        if _status == "let":
            _label = "End the tenancy (%s)" \
                % home.get("label", "the place")
        elif _status == "advertised":
            # Codex M10 R4: a vacated home still offers a free path —
            # take the vacancy off the market (or re-let via the
            # new-tenant event)
            _label = "Take %s off the rental market" \
                % home.get("label", "the place")
        else:
            continue
        specs.append({**base, "id": "end_rental",
                      "label": _label,
                      "asset_id": asset_id, "enabled": True,
                      "reason": None, "known_costs": []})
    for item in content.instruments():
        holding = _holding(env, p, item["instrument_id"])
        if holding and holding.get("units"):
            engine = _business_engine()
            price = None
            if engine is not None:
                try:
                    price = engine.market_price(
                        env, item["instrument_id"])
                except Exception:
                    price = None
            price = price or 1
            max_amount = int(holding.get("units", 0)) * price
            specs.append({**base, "id": "divest",
                          "label": "Sell %s" % item["label"],
                          "instrument_id": item["instrument_id"],
                          "enabled": True, "reason": None,
                          "known_costs": [],
                          "inputs": [{
                              "id": "amount", "type": "number",
                              "label": "Amount to sell ($)",
                              "min": price, "max": max_amount,
                              "required": True, "integer": True}]})

    if mine is not None:
        item = content.business(mine.get("catalogue_id")) or {}
        staff = list(mine.get("staff") or [])
        specs.append({**base, "id": "close_business",
                      "label": "Sell %s" % mine.get("label",
                                                    "the business"),
                      "close_reason": "sell", "enabled": True,
                      "reason": None, "known_costs": []})
        specs.append({**base, "id": "close_business",
                      "label": "Fold %s" % mine.get("label",
                                                    "the business"),
                      "close_reason": "fold", "enabled": True,
                      "reason": None, "known_costs": []})
        if item and len(staff) < item.get("staff_max", 0):
            wage = item.get("wage_per_staff_per_year", 20000)
            specs.append({**base, "id": "hire_staff",
                          "label": "Hire staff (%s)"
                          % mine.get("label", "the business"),
                          "enabled": True, "reason": None,
                          "known_costs": [{"label": "Yearly wage",
                                           "amount": wage}]})
        if staff:
            specs.append({**base, "id": "lay_off_staff",
                          "label": "Lay off staff (%s)"
                          % mine.get("label", "the business"),
                          "enabled": True, "reason": None,
                          "known_costs": []})

    return specs

def romance_events_phase(context, rng):
    """Yearly v3 romance slot (fix round 2, R7): offers at most ONE rom_*
    occurrence per year through the single v3 dispatch path
    (EventEngine.sample_v3: seen-cadence + age bounds + the evaluated
    condition tree + role bindability, one weighted draw). Cadence lives
    in env["v3_seen"] (plain list, pickle-safe). A wires the phase into
    the coordinator (PHASE_ORDER after drama_events + RULE_PHASES) —
    two lines, requested via contracts README Open items; until then
    this phase is inert in production but fully exercised in tests.
    Children never enter: every shipped rom_* event declares
    interaction.romantic with min_age 18."""
    from src.game import events as event_mod
    from src.game import rule_adapter
    env = getattr(context, "_env", None)
    _check(env is not None and "graph" in env and
           "next_decision_num" in env, "invalid_input",
           "romance_events needs the game service context")
    player = env["player"]
    done = {"phase_id": "illness", "item_cursor": 0}
    if player.age < 18 or env.get("pending"):
        return _result(continuation=done)
    seen = env.setdefault("v3_seen", [])
    engine = event_mod.EventEngine(event_mod.load_event_files())
    v3_context = event_mod.GameContext(env, context._service)
    ev, bindings = engine.sample_v3(
        rng, player.age, seen, v3_context, prefixes=("rom_",),
        actor_id=player.person_id)
    if ev is None:
        return _result(continuation=done)
    seq = env["next_decision_num"]
    env["next_decision_num"] += 1
    seen.append(ev["id"])
    pending = event_mod.EventEngine.instantiate3(
        ev, seq, rng, v3_context, prebound=bindings)
    if pending.get("pre_effects"):
        rule_adapter.apply_effects_bundle(
            env, context._service, player, pending["pre_effects"],
            occurrence=f"{ev['id']}:pre",
            person_ids=pending.get("_pre_person_ids_extra") or [],
            journal_kind="event",
            outcome_text=pending["text"],
            audience=pending.get("audience") or "public",
            fact_id=pending.get("fact_id"))
        pending["pre_applied"] = True
    return _result(pending_decision=pending, continuation=done)


# register the phase (defined after the _PHASES dict; same pattern as
# _SELF_ACTIONS["surrender"])
_PHASES["romance_events"] = romance_events_phase


# register in resolve_choice dispatch
_RESOLVER_KINDS = {    "argument": resolve_argument,
    "pregnancy": resolve_pregnancy,
    "wedding_plan": resolve_wedding_plan,
    "date_offer": resolve_date_offer,
    "doctor_visit": resolve_doctor_visit,
    "witch_doctor": resolve_witch_doctor,
    "book_choice": resolve_book_choice,
    "plastic_surgery": resolve_plastic_surgery,
    "adoption_offer": resolve_adoption_offer,
    "adoption_rename": resolve_adoption_rename,
    "funeral": resolve_funeral_choice,
}


# ========================================================== ILLNESS (phase)
# Legacy Player.random_events illness block (rows 58-60, 50). Fatal outcomes
# return finished_turn -> year_close (A performs the death).

from src.lifesim_lib.lifesim_lib import TranslateMarker


def illness_phase(player, turn_id, rng):
    events = []
    for illness in list(player.illnesses):
        if illness == "Depression":
            if player.happiness >= rng.randint(20, 35):
                before = _stat_snapshot(player, ("happiness", "health"))
                player.change_happiness((100 - player.happiness) // 2)
                player.change_health(rng.randint(4, 8))
                player.remove_illness("Depression")
                events.append(_event(
                    "health", "I am no longer suffering from depression",
                    player, _changes(before, _stat_snapshot(
                        player, ("happiness", "health")),
                        ("happiness", "health"))))
            else:
                before = _stat_snapshot(player, ("happiness", "health"))
                player.change_happiness(-rng.randint(1, 2))
                player.change_health(-rng.randint(1, 4))
                events.append(_event(
                    "health", "I'm suffering from depression.", player,
                    _changes(before, _stat_snapshot(
                        player, ("happiness", "health")),
                        ("happiness", "health"))))
        elif illness == "High Blood Pressure":
            before = _stat_snapshot(player, ("health",))
            player.change_health(-rng.randint(1, 5))
            events.append(_event(
                "health", "Your high blood pressure troubles you.", player,
                _changes(before, _stat_snapshot(player, ("health",)),
                         ("health",))))
            if player.stress > rng.randint(80, 95) \
                    and player.health < rng.randint(1, 15) \
                    and rng.randint(1, 3) == 1:
                events.append(_event(
                    "death", "You died due to a massive heart attack.",
                    player))
                return _result(events=events, finished_turn=True,
                               continuation={"phase_id": "year_close",
                                             "item_cursor": 0})
            if player.stress < rng.randint(25, 60) and _one_in(rng, 2):
                before = _stat_snapshot(player, ("happiness", "health"))
                player.change_happiness(rng.randint(4, 8))
                player.change_health(rng.randint(4, 8))
                player.remove_illness("High Blood Pressure")
                events.append(_event(
                    "health",
                    "I am no longer suffering from high blood pressure",
                    player, _changes(before, _stat_snapshot(
                        player, ("happiness", "health")),
                        ("happiness", "health"))))
        elif illness == "Cancer":
            before = _stat_snapshot(player, ("happiness", "health"))
            player.change_happiness(-rng.randint(5, 9))
            player.change_health(-rng.randint(10, 18))
            events.append(_event(
                "health", "You are suffering from cancer.", player,
                _changes(before, _stat_snapshot(
                    player, ("happiness", "health")),
                    ("happiness", "health"))))
            if player.health <= 0:
                events.append(_event(
                    "death",
                    "You died due to complications associated with cancer.",
                    player))
                return _result(events=events, finished_turn=True,
                               continuation={"phase_id": "year_close",
                                             "item_cursor": 0})
        elif illness in ("Common Cold", "Flu"):
            player.remove_illness(illness)
            events.append(_event(
                "health",
                f"I recovered from the {str(illness).lower()}.", player))
    if player.age >= 4 and _one_in(rng, 2000):
        before = _stat_snapshot(player, ("happiness", "health"))
        player.add_illness(TranslateMarker("Cancer"))
        player.change_health(-rng.randint(16, 50))
        player.change_happiness(-rng.randint(30, 50))
        events.append(_event(
            "health", "I've been diagnosed with cancer.", player,
            _changes(before, _stat_snapshot(player, ("happiness", "health")),
                     ("happiness", "health"))))
    elif _one_in(rng, 20):
        if player.age >= 3 and _one_in(rng, 6):
            before = _stat_snapshot(player, ("happiness", "health"))
            player.add_illness(TranslateMarker("Flu"))
            player.change_health(-rng.randint(2, 5))
            player.change_happiness(-rng.randint(3, 5))
            events.append(_event("health", "I've come down with the flu.",
                                 player, _changes(
                                     before, _stat_snapshot(
                                         player, ("happiness", "health")),
                                     ("happiness", "health"))))
        else:
            before = _stat_snapshot(player, ("happiness", "health"))
            player.add_illness(TranslateMarker("Common Cold"))
            player.change_health(-rng.randint(1, 4))
            player.change_happiness(-rng.randint(2, 4))
            events.append(_event(
                "health", "I've come down with the common cold.", player,
                _changes(before, _stat_snapshot(
                    player, ("happiness", "health")),
                    ("happiness", "health"))))
    if player.happiness < rng.randint(1, 10) and not player.is_depressed():
        if not player.has_trait("NON_EMOTIONAL") or _one_in(rng, 2):
            before = _stat_snapshot(player, ("happiness", "health"))
            player.add_illness(TranslateMarker("Depression"))
            player.change_happiness(-50)
            player.change_health(-rng.randint(4, 8))
            events.append(_event(
                "health", "I'm suffering from depression.", player,
                _changes(before, _stat_snapshot(
                    player, ("happiness", "health")),
                    ("happiness", "health"))))
    return _result(events=events,
                   continuation={"phase_id": "annual_events",
                                 "item_cursor": 0})


_PHASES["illness"] = illness_phase


# ==================================================== FAMILY_EVENTS (phase)
# Rows 48/49 (pregnancy/birth + naming decision) and 76 (child yearly split
# into the three canonical subrules). Babies are created through A's hook
# (player.generate_child) at SAMPLE time; the stored naming decision only
# applies the chosen name. A walks the year snapshot so newborns get no
# further update this turn.

def child_stat_year(child, rng):
    """Child.age_up stats/school slice (child.py): happiness drift, child
    university progression and school milestones. Returns events."""
    events = []
    if rng.randint(1, 2) == 1:
        if child.happiness < rng.randint(46, 50):
            child.change_happiness(rng.randint(0, 4))
        elif child.happiness > rng.randint(50, 54):
            child.change_happiness(-rng.randint(0, 3))
    if child.is_in_uv > 0:
        child.is_in_uv -= 1
        if child.is_in_uv == 0:
            child.change_smarts(rng.randint(6, 12))
            child.change_happiness(rng.randint(8, 14))
            events.append(_event(
                "family", f"Your {child.name_accusative()} graduated from "
                "university.", child))
    if child.age == 6:
        child.change_smarts(rng.randint(0, 2))
    if child.age == 12:
        child.change_smarts(rng.randint(0, 3))
    if child.age == 14:
        child.change_smarts(rng.randint(0, 4))
    if child.age == 17:
        child.change_smarts(rng.randint(5, 10))
        child.change_happiness(rng.randint(5, 10))
        if child.smarts >= rng.randint(35, 45) and rng.randint(1, 4) < 4:
            child.is_in_uv = 4
    return events


def child_money_year(child, rng):
    """Child.age_up income slice: net income to the CHILD's account as a
    child_net money entry (M1-fixed net, not full salary)."""
    if child.salary <= 0:
        return [], 0
    child.years_worked += 1
    retention = sample_expense_retention(rng)
    quote = annual_income_quote(child.salary, True, 40, retention)
    entry = _money("family_events", f"child_net:{_pid(child)}", "net", child,
                   "child_net", quote["net"], "Child net income")
    return [entry], quote["net"]


def child_social_year(child, rng):
    """Child.age_up partner/job slice (child.py). Partner death and the
    divorce/breakup/marriage transitions; jobs for unemployed adults."""
    events = []
    if child.partner:
        child.partner.age_up()
        if child.partner.death_check():
            child.partner = None
        else:
            breakup_chance = 45 if child.partner.status == 2 else 15
            if (child.may_divorce or child.partner.status != 2) \
                    and rng.randint(1, breakup_chance) == 1:
                child.change_happiness(-rng.randint(5, 20))
                if child.partner.status == 2:
                    if child.partner_desire > (cap := rng.randint(5, 12)):
                        child.partner_desire -= rng.randint(3, 10)
                        if child.partner_desire < cap:
                            child.partner_desire = cap
                else:
                    if child.partner_desire > (cap := rng.randint(10, 15)):
                        child.partner_desire -= rng.randint(1, 6)
                        if child.partner_desire < cap:
                            child.partner_desire = cap
                child.partner = None
            elif (child.age >= 18 and child.partner.age >= 18
                    and child.partner.status < 2
                    and child.partner.years_together
                    >= rng.randint(3, 7) and _one_in(rng, 5)):
                child.partner.change_relationship(rng.randint(10, 45))
                _guard_romance(child, child.partner)
                child.partner.status = 2
                child.may_divorce = _one_in(rng, 2)
    elif child.age >= 18 and rng.randint(1, 700) <= child.partner_desire:
        attempts = min(rng.randint(9, 11),
                       _round_stochastic(rng, child.partner_desire / 8))
        for _ in range(max(0, attempts)):
            partner = child.generate_partner()
            _guard_romance(child, partner)
            if partner.compatibility_check(child):
                child.partner = partner
                child.change_happiness(rng.randint(5, 20))
                break
    can_get_job = child.salary == 0 and child.age >= 18 \
        and child.is_in_uv == 0
    if can_get_job and rng.randint(1, 3) == 1:
        for _ in range(rng.randint(2, 7)):
            salary = _round_stochastic(rng, _randexpo(rng, 30000, 65000))
            if child.salary < rng.randint(30000, 40000) \
                    and rng.randint(1, 3) < 3:
                continue
            m = 100 + _round_stochastic(rng, (salary - 40000) / 300)
            mod = 50 - child.smarts
            roll = rng.randint(1, m)
            if mod > 0:
                roll += rng.randint(0, mod)
            elif mod < 0:
                roll -= rng.randint(0, abs(mod))
            if roll <= 100:
                child.years_worked = 0
                child.salary = salary
                break
    return events


def family_events_phase(player, turn_id, rng, snapshot_ids=None,
                        env=None):
    """family_events phase: births/naming first, then per-child yearly
    subrules. A iterates the frozen turn snapshot: pass snapshot_ids
    (person_id set) so only snapshot members are updated — newborns are
    excluded (age 0, no second yearly update) and non-members are skipped."""
    events = []
    money = []
    pending = None
    if player.gender == Gender.Female and player.is_pregnant:
        player.is_pregnant = False
        if not _x_in_y(rng, player.fertility, 150) and _one_in(rng, 5):
            before = _stat_snapshot(player, ("happiness",))
            player.change_happiness(-rng.randint(30, 50))
            events.append(_event(
                "family", "I suffered a miscarriage and lost the baby!",
                player, _changes(before, _stat_snapshot(
                    player, ("happiness",)), ("happiness",))))
            if env is not None:
                # W2: retire the lost pregnancy's recorded conception so
                # the next pregnancy draws fresh (A's consumers skip
                # terminated records; see terminate_active_conception)
                terminate_active_conception(env, player, turn=turn_id)
        else:
            father = player._recent_child_father or player.partner
            player._recent_child_father = None
            _check(father is not None, "invalid_input",
                   "no father recorded for the pregnancy")
            c = player.generate_child(father)  # A's canonical creation hook
            events.extend(_birth_events(player, c, rng, mother=True))
            pending = {
                "kind": "baby_naming",
                "title": f"A baby {'boy' if c.gender == Gender.Male else 'girl'}!",
                "text": "What will you name them?",
                "person_ids": [_pid(c)],
                "options": [{"id": "name", "label": "Choose a name",
                             "inputs": [{"id": "name", "type": "text",
                                         "label": "First name",
                                         "required": True, "min": 1,
                                         "max": 40}]}],
                "sampled": {},
                "sampled_child_id": _pid(c),
                "sampled_child": c,
            }
    elif player.partner is not None and player.partner.is_pregnant:
        partner = player.partner
        partner.is_pregnant = False
        if not _x_in_y(rng, partner.fertility, 100) and _one_in(rng, 5):
            before = _stat_snapshot(player, ("happiness",))
            player.change_happiness(-rng.randint(30, 50))
            events.append(_event(
                "family",
                f"My {partner.name_accusative()} suffered a miscarriage "
                "and lost the baby!", player,
                _changes(before, _stat_snapshot(player, ("happiness",)),
                         ("happiness",))))
            if env is not None:
                # W2: the binding lives on the service player either way
                terminate_active_conception(env, player, turn=turn_id)
        else:
            c = player.generate_child(partner)
            events.extend(_birth_events(player, c, rng, mother=False))
            pending = {
                "kind": "baby_naming",
                "title": f"A baby {'boy' if c.gender == Gender.Male else 'girl'}!",
                "text": "What will you name them?",
                "person_ids": [_pid(c)],
                "options": [{"id": "name", "label": "Choose a name",
                             "inputs": [{"id": "name", "type": "text",
                                         "label": "First name",
                                         "required": True, "min": 1,
                                         "max": 40}]}],
                "sampled": {},
                "sampled_child_id": _pid(c),
                "sampled_child": c,
            }
    for child in list(player.children):
        if snapshot_ids is not None and _pid(child) not in snapshot_ids:
            continue  # newborn or non-snapshot member
        events.extend(child_stat_year(child, rng))
        entries, _ = child_money_year(child, rng)
        money.extend(entries)
        events.extend(child_social_year(child, rng))
    return _result(events=events, money_entries=money,
                   pending_decision=pending,
                   continuation={"phase_id": "illness", "item_cursor": 0})


def _birth_events(player, child, rng, mother):
    events = []
    before = _stat_snapshot(player, ("happiness", "stress"))
    player.change_happiness(rng.randint(35, 50))
    player.change_stress(rng.randint(0, 10))
    player.relations.append(child)
    player.children.append(child)
    if player.partner:
        player.partner.change_relationship(
            rng.randint(3, 10) if mother else rng.randint(8, 15))
    events.append(_event(
        "family", f"I'm the {'mother' if mother else 'father'} of a "
        f"baby named {child.name}.", player,
        _changes(before, _stat_snapshot(player, ("happiness", "stress")),
                 ("happiness", "stress"))))
    events[-1]["person_ids"].append(_pid(child))
    return events


def resolve_baby_naming(player, pending, option_id, inputs, rng):
    """apply_action/resolve naming: bounded text input per frozen schema."""
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    child = pending.get("sampled_child")
    _check(child is not None, "invalid_input", "missing sampled child")
    _check(isinstance(inputs, dict), "invalid_input", "inputs must be an object")
    name = inputs.get("name")
    _check(isinstance(name, str), "invalid_input", "name must be a string")
    name = name.strip()
    _check(1 <= len(name) <= 40, "invalid_input",
           "name must be 1-40 characters")
    child.firstname = name
    child.update_name()
    return _result(events=[_event(
        "family", f"The baby was named {child.name}.", child)])


_RESOLVER_KINDS["baby_naming"] = resolve_baby_naming
_register_m9_resolvers()
_PHASES["family_events"] = family_events_phase


# ---- Row 38: Surrender (deliberate death, double-confirmed) ---------------

def sample_surrender(player, rng):
    """activities.py 'Surrender' as a stored two-step confirmation.

    Step 1 warns; step 2 is the final confirm. The terminal transition runs
    at resolve of step 2: A performs the death (status/archive/journal) and
    the succession flow; nothing else executes this turn except close work.
    """
    return _result(pending_decision={
        "kind": "surrender_confirm",
        "title": "Surrender this life",
        "text": "Are you sure you want to surrender this life?",
        "options": [{"id": "continue", "label": "Keep living"},
                    {"id": "ask_final", "label": "Continue to final warning",
                     "known_effects": ["this cannot be undone"]}],
        "sampled": {},
    })


def resolve_surrender_confirm(player, pending, option_id, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "continue":
        return _result(events=[_event("life", "I keep living.", player)])
    return _result(pending_decision={
        "kind": "surrender_final",
        "title": "Final warning",
        "text": "This will kill your current character. Continue?",
        "options": [{"id": "cancel", "label": "Cancel"},
                    {"id": "surrender", "label": "End this life",
                     "known_effects": ["death", "life summary",
                                       "continue as a child if eligible"]}],
        "sampled": {},
    })


def resolve_surrender_final(player, pending, option_id, rng):
    """The final confirm: terminal transition. A performs the actual death
    (die() equivalent: status dead, archive, summary) and succession."""
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "cancel":
        return _result(events=[_event("life", "I keep living.", player)])
    return _result(
        events=[_event("death", "I surrendered.", player)],
        finished_turn=True,
        continuation={"phase_id": "year_close", "item_cursor": 0})


_RESOLVER_KINDS["surrender_confirm"] = resolve_surrender_confirm
_RESOLVER_KINDS["surrender_final"] = resolve_surrender_final
_SELF_ACTIONS["surrender"] = sample_surrender


# ============================================================ SUCCESSION
# Parity row 77. A owns the identity-preserving graph conversion
# (convert_child_to_player); C supplies the eligibility predicate, the
# balanced cash transfer instructions and the successor gameplay state,
# all derived from the legacy convert_child_to_player semantics.

def eligible_successors(player):
    """Children the player can continue as: living children of the player.
    (Legacy allowed any child; eligibility is membership + liveness.)"""
    return [c for c in player.children
            if getattr(c, "health", 1) > 0]


def succession_instructions(player, child, rng):
    """Balanced transfer + gameplay instructions for A's graph conversion.

    Cash (legacy split): the successor inherits max(1, round(money/num))
    via the ledger (category transfer, phase succession); the residual
    stays with the deceased's estate and is recorded as an estate_close
    posting — share + residual == player.money exactly: no manufactured
    or silently dropped money. Gameplay state mirrors convert_child_to_player:
    generation+1, carried-over job/university state, carried-over partner.
    A performs every graph/identity mutation from these instructions.
    """
    _check(child in player.children, "not_allowed",
           "the successor must be one of your children")
    _check(getattr(child, "health", 1) > 0, "not_allowed",
           "the successor must be alive")
    num = max(1, len(player.children))
    money_entries = []
    share = 0
    residual = player.money
    if player.money > 0:
        share = max(1, _round_stochastic(rng, player.money / num))
        money_entries.append(_money("succession", "inheritance", "cash",
                                    child, "transfer", share,
                                    f"Cash inheritance from {player.name}"))
        residual = player.money - share
        money_entries.append(_money("succession", "estate", "residual",
                                    player, "estate_close", -residual,
                                    "Residual estate closed with the life"))
    gameplay = {
        "generation": player.generation + 1,
        "age": child.age,
        "happiness": round_stochastic_pair(
            rng, getattr(child, "relationship", child.happiness),
            child.happiness),
        "health": child.health,
        "smarts": child.smarts,
        "looks": child.looks,
    }
    uv_years = getattr(child, "is_in_uv", 0)
    if uv_years:
        gameplay["university"] = {
            "chose_student_loan": True,
            "uv_years": uv_years,
        }
    if child.salary > 0:
        gameplay["job"] = {
            "salary": child.salary,
            "years_worked": child.years_worked,
            "salary_years": [child.salary] * child.years_worked,
        }
    instructions = {
        "successor_id": _pid(child),
        "deceased_id": _pid(player),
        "generation": player.generation + 1,
        "money_entries": money_entries,
        "cash_share": share,
        "estate_residual": residual,
        "gameplay": gameplay,
        "sibling_ids": [_pid(c) for c in player.children if c is not child],
        "partner_id": _pid(child.partner) if child.partner else None,
        "preserve": ["person_id", "appearance", "firstname", "lastname"],
    }
    return instructions


def round_stochastic_pair(rng, relationship, happiness):
    """Legacy convert: successor happiness = round((rel + happy) / 2)."""
    return round((relationship + happiness) / 2)


# ============================================== AGEING SUBRULES (map §1)
# Canonical headless entries for relations_age / player_stats. Composite
# Person.age_up/Player.age_up stay terminal-only.

def increment_age(person):
    """Age +1 only (no drift)."""
    person.age += 1
    return person.age


def stat_drift(player, rng):
    """Person.age_up stat drift with explicit rng (age must already be
    incremented by increment_age): +-3 on the four stats, teen looks
    progression, post-50 looks decay."""
    player.change_happiness(rng.randint(-3, 3))
    player.change_health(rng.randint(-3, 3))
    player.change_smarts(rng.randint(-3, 3))
    player.change_looks(rng.randint(-3, 3))
    if player.age == 13:
        if rng.randint(1, 4) == 1:
            player.teen_looks_inc = rng.randint(0, 1)
        else:
            player.teen_looks_inc = min(rng.randint(0, 12)
                                        for _ in range(4))
    if player.age >= 13 and player.age < rng.randint(24, 27):
        player.change_looks(player.teen_looks_inc)
    if player.age > 50 and player.looks > rng.randint(20, 25) \
            and rng.randint(1, 4) < 4:
        decay = min((player.age - 51) // 5 + 1, 4)
        player.change_looks(-rng.randint(0, decay))


def relation_year_drift(relation, player_age, rng):
    """Parent relationship drift: +1 while the player is under 18, else
    -1/-1/0. Other relation kinds have no automatic yearly drift."""
    from src.people.classes.parent import Parent
    if isinstance(relation, Parent):
        if player_age < 18:
            relation.change_relationship(1)
        else:
            relation.change_relationship(rng.choice((-1, -1, 0)))
    return relation.relationship


def relation_year(relation, player_age, rng):
    """The ONE C primitive for a relation's yearly update (map section 1;
    A's relations_age calls this for SNAPSHOT members only). Performs the
    full legacy relation year EXCEPT child schooling/income/social (those
    are family_events' child slices): age+1, Person stat drift, per-year
    interaction flag resets, Partner extras, relationship drift.
    Composite relationship.age_up/Child.age_up are never called."""
    increment_age(relation)
    stat_drift(relation, rng)
    for flag in ("spent_time", "had_conversation", "was_complimented"):
        if hasattr(relation, flag):
            setattr(relation, flag, False)
    if relation is not None and hasattr(relation, "years_together"):
        relation.years_together += 1
        if hasattr(relation, "was_proposed_to"):
            relation.was_proposed_to = False
        if hasattr(relation, "asked_renew_vows"):
            relation.asked_renew_vows = False
    relation_year_drift(relation, player_age, rng)
    return relation


def apply_yearly_trait_effects(player, rng):
    """Player.age_up trait block with explicit rng (existing-trait
    modifiers only; trait gains are annual_events stored choices)."""
    events = []
    if player.age >= 6:
        if player.has_trait("WELL_KEPT"):
            player.change_looks(rng.randint(0, 2))
        elif player.has_trait("BADLY_KEPT"):
            player.change_looks(-rng.randint(0, 3))
    if player.has_trait("SICKLY"):
        player.change_health(-rng.randint(0, 4))
    if player.has_trait("MOODY") and not player.is_depressed():
        player.change_happiness(rng.randint(-6, 6))
    if player.has_trait("GRUMPY") and player.happiness > 33:
        if rng.randint(1, 10) == 1:
            player.change_happiness(-rng.randint(5, 8))
        else:
            player.change_happiness(-rng.randint(1, 5))
    if player.has_trait("FAST_WORKER"):
        player.change_performance(rng.randint(0, 3))
    elif player.has_trait("SLOW_WORKER"):
        player.change_performance(-rng.randint(0, 3))
    if player.has_trait("LAZY"):
        player.change_performance(-rng.randint(0, 5))
        player.change_stress(-rng.randint(0, 4))
    if player.has_trait("GENIUS"):
        if player.age < rng.randint(18, 25):
            player.change_smarts(rng.randint(0, 9))
        else:
            player.change_smarts(rng.randint(0, 4))
    return events


# ---- Row 37: Lottery ------------------------------------------------------

def sample_lottery(player, rng):
    """activities.py 'Lottery': ticket count choice; the winning numbers
    and the next jackpot are sampled NOW (stored private); guesses arrive
    as bounded inputs at resolve."""
    _check(player.age >= 18, "not_allowed", "you are too young")
    # Affordability gates the paid OPTIONS in the pending (and resolve
    # re-checks); the action itself stays available so a broke player can
    # walk away — frozen M1 behavior (test_game_m2a lottery flow).
    winning = sorted(rng.sample(range(1, 21), 4))
    next_jackpot = _round_stochastic(rng, _randexpo(rng, 100000, 1000000))
    return _result(pending_decision={
        "kind": "lottery",
        "title": "Lottery",
        "text": f"Play the lottery today! Jackpot: "
                f"${player.lottery_jackpot:,}. Guess the 4 winning numbers "
                f"(1-20, unique).",
        "options": [
            {"id": "buy_one", "label": "Buy a ticket ($4)",
             "enabled": player.money >= 4,
             "reason": None if player.money >= 4 else
                       f"a ticket costs $4 and you have ${player.money:,}",
             "known_costs": [{"label": "Ticket", "amount": 4}],
             "inputs": [{"id": "numbers", "type": "numbers", "count": 4,
                         "min": 1, "max": 20, "unique": True,
                         "label": "Your numbers", "required": True}]},
            {"id": "buy_ten", "label": "Buy 10 tickets ($40)",
             "enabled": player.money >= 40,
             "reason": None if player.money >= 40 else
                       f"10 tickets cost $40 and you have ${player.money:,}",
             "known_costs": [{"label": "Tickets", "amount": 40}],
             "inputs": [{"id": "numbers", "type": "numbers", "count": 4,
                         "min": 1, "max": 20, "unique": True,
                         "lines": 10, "label": "Your numbers (one line per "
                         "ticket)", "required": True}]},
            {"id": "back", "label": "Back", "known_costs": []},
        ],
        "sampled": {"winning": winning, "next_jackpot": next_jackpot},
    })


def _validate_guess_line(line):
    _check(isinstance(line, (list, tuple)) and len(line) == 4,
           "invalid_input", "each ticket needs exactly 4 numbers")
    nums = []
    for v in line:
        _check(isinstance(v, int) and not isinstance(v, bool),
               "invalid_input", "numbers must be integers")
        _check(1 <= v <= 20, "invalid_input",
               "numbers must be between 1 and 20")
        nums.append(v)
    _check(len(set(nums)) == 4, "invalid_input",
           "numbers must be unique within a line")


def resolve_lottery(player, pending, option_id, inputs, rng):
    options = [o["id"] for o in pending.get("options", [])]
    _check(option_id in options, "invalid_input", "unknown option")
    if option_id == "back":
        return _result(events=[_event("finances", "I saved my money.",
                                      player)])
    _check(isinstance(inputs, dict), "invalid_input",
           "inputs must be an object")
    raw = inputs.get("numbers")
    lines = raw if option_id == "buy_ten" else [raw]
    _check(isinstance(lines, list) and lines, "invalid_input",
           "numbers are required")
    if option_id == "buy_ten":
        _check(len(lines) <= 10, "invalid_input", "at most 10 tickets")
    for line in lines:
        _validate_guess_line(line)
    cost = 4 * (10 if option_id == "buy_ten" else 1) \
        if option_id == "buy_ten" else 4
    _check(player.money >= cost, "not_allowed",
           f" tickets cost ${cost} and you have ${player.money}")
    sampled = pending.get("sampled") or {}
    _check(isinstance(sampled.get("winning"), list), "invalid_input",
           "missing stored winning numbers")
    money = [_money("annual_events", "lottery", "tickets", player,
                    "activity", -cost, "Lottery tickets")]
    events = []
    won = any(set(line) == set(sampled["winning"]) for line in lines)
    if won:
        money.append(_money("annual_events", "lottery", "jackpot", player,
                            "lottery", player.lottery_jackpot,
                            "Lottery jackpot"))
        player.change_happiness(100)
        player.lottery_jackpot = sampled["next_jackpot"]
        events.append(_event(
            "finances", f"I won the lottery jackpot!", player))
    else:
        events.append(_event(
            "finances",
            f"I didn't win. The winning numbers were "
            f"{', '.join(map(str, sampled['winning']))}.", player))
    return _result(events=events, money_entries=money)


_RESOLVER_KINDS["lottery"] = resolve_lottery
_SELF_ACTIONS["lottery"] = sample_lottery
