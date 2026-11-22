"""M9 sentence/prison state (A-owned, FROZEN §5 + rulings 1/2/6).

The prison year: served with the normal Age button (ruling 6 — A's
age_up owns the clock). At sentence START the household dissolves
(ruling 2): the active job is SUSPENDED (not closed — tenure resumes
at release), tenancies end and pets are automatically rehomed, each
journaled, so a prisoner is never billed for what they cannot use.
While serving/paroled (ruling 1: same action set): no wage legs
(C asks is_incarcerated), no ownership-cost legs, M6 accrual pauses.
"""

from src.game.features.justice.state import (
    SENTENCE_STATUSES, _turn, ensure_justice)


def _active_sentence(env, person):
    js = ensure_justice(env)
    for case in js["cases"].values():
        if case.get("owner_id") != person.person_id:
            continue
        outcome = (case.get("court") or {}).get("outcome")
        sentence = outcome and outcome.get("sentence")
        if sentence and sentence.get("status") in ("serving",
                                                   "paroled"):
            return case, sentence
    return None, None


def is_incarcerated(env, person):
    _, sentence = _active_sentence(env, person)
    return sentence is not None


def custody_state(env, person):
    _, sentence = _active_sentence(env, person)
    if sentence is None:
        return "free"
    return sentence["status"]


def begin_sentence(env, person, case):
    """Sentence start (called from store_court_outcome for prison
    terms): suspend employment deliberately — the NAMED job (M3
    assignment) AND LEGACY employment (has_job/salary with no
    assignment, e.g. scenario starts) both stop, so the wage
    authority (the payroll fields C's work_income reads) pays
    NOTHING in prison (Codex #2). Tenancy ends and pets rehome —
    journaled; no bills trap (ruling 2)."""
    from src.game.features.careers import core as careers_core
    careers_state = careers_core.ensure(env)
    assignment = careers_core.active_assignment(env, person.person_id)
    if assignment is not None:
        case["suspended_assignment"] = dict(assignment)
        careers_core._close_assignment(
            careers_state, person.person_id, assignment,
            "imprisoned", careers_core._attempt_bucket(env))
        careers_state["assignments"].pop(person.person_id, None)
        careers_core.apply_adapter(env, person)
    elif getattr(person, "has_job", False):
        # LEGACY employment: no assignment record — stash the payroll
        # fields and drop has_job AND salary (the wage authority's
        # gate reads salary) so no wage legs can compute in prison;
        # both restore exactly at release (Codex #2)
        case["suspended_legacy"] = {
            "salary": int(getattr(person, "salary", 0) or 0),
            "job_hours": int(getattr(person, "job_hours", 0) or 0)}
        person.has_job = False
        person.salary = 0
        person.job_hours = 0
    elif int(getattr(person, "salary", 0) or 0) > 0:
        # PENSION (retiree: has_job False, salary = pension): the
        # wage authority pays any positive salary, so a prisoner
        # would collect it — stash and zero, restore at release
        # (D's standing probe: NO income legs during a prison year)
        case["suspended_legacy"] = {
            "salary": int(person.salary), "pension": True,
            "job_hours": 0}
        person.salary = 0
        person.job_hours = 0
    events = []
    from src.game.features.assets import state as assets_state
    assets = assets_state.ensure(env)
    ended = [hid for hid, home in assets["homes"].items()
             if home.get("owner_id") == person.person_id
             and home.get("status") == "rented"]
    for hid in ended:
        del assets["homes"][hid]
    if ended:
        events.append({
            "kind": "event",
            "text": "My rental ended while I'm inside.",
            "person_ids": [person.person_id], "changes": {}})
    from src.game.features.places import state as places_state
    pets = places_state.ensure_pets(env)
    rehomed = [pid for pid, pet in pets["entries"].items()
               if pet.get("owner_id") == person.person_id
               and pet.get("status") == "alive"]
    for pid in rehomed:
        del pets["entries"][pid]
    if rehomed:
        events.append({
            "kind": "event",
            "text": "My pets went to new homes while I'm inside.",
            "person_ids": [person.person_id], "changes": {}})
    for event in events:
        from src.game import rule_adapter
        rule_adapter.journal_events(env, [event])
    return events


def serve_year(env, person):
    """INTERNAL (year seam): every serving/paroled sentence accrues
    one year; parole at years_served >= parole_after; release at
    years_total. Returns journal events."""
    events = []
    case, sentence = _active_sentence(env, person)
    if sentence is None:
        return events
    sentence["years_served"] += 1
    if sentence["years_served"] >= sentence["years_total"]:
        sentence["status"] = "released"
        events.append({
            "kind": "event",
            "text": f"I served my time ({sentence['years_total']} "
                    "years) and walked free.",
            "person_ids": [person.person_id], "changes": {}})
        events.extend(_resume_after_release(env, person, case))
    elif sentence["status"] == "serving" \
            and sentence["years_served"] >= sentence["parole_after"]:
        sentence["status"] = "paroled"
        events.append({
            "kind": "event",
            "text": "I was released on parole.",
            "person_ids": [person.person_id], "changes": {}})
    return events


def _resume_after_release(env, person, case):
    events = []
    suspended = case.get("suspended_assignment")
    if suspended:
        from src.game.features.careers import core as careers_core
        careers_state = careers_core.ensure(env)
        restored = dict(suspended)
        restored["status"] = "active"
        restored["accepted_turn"] = _turn(env)
        careers_state["assignments"][person.person_id] = restored
        careers_core.apply_adapter(env, person)
        case["suspended_assignment"] = None
        events.append({
            "kind": "event",
            "text": "I got my old job back.",
            "person_ids": [person.person_id], "changes": {}})
    legacy = case.get("suspended_legacy")
    if legacy:
        # LEGACY employment (or a stashed PENSION) restores
        # deliberately (Codex #2) — the payroll fields come back
        # exactly; a pensioner stays retired (has_job untouched)
        person.salary = legacy["salary"]
        person.job_hours = legacy["job_hours"]
        if not legacy.get("pension"):
            person.has_job = True
        case["suspended_legacy"] = None
        events.append({
            "kind": "event",
            "text": "I picked my old work back up."
            if not legacy.get("pension")
            else "My pension payments resumed.",
            "person_ids": [person.person_id], "changes": {}})
    return events


def close_cases_of_deceased(env, deceased):
    """Succession seam (FROZEN §7): no posthumous trials; open cases
    close 'died_pending', sentences end. The criminal record does not
    pass to the heir (per-life)."""
    js = ensure_justice(env)
    for case in js["cases"].values():
        if case.get("owner_id") != deceased.person_id:
            continue
        if case["phase"] in ("reported", "charged", "court"):
            case["phase"] = "closed"
        outcome = (case.get("court") or {}).get("outcome")
        sentence = outcome and outcome.get("sentence")
        if sentence and sentence.get("status") in ("serving",
                                                   "paroled"):
            sentence["status"] = "released"
    return js


def annual_hook(env, service, rng=None):
    """Year seam (ruling 6 — the Age button owns the clock): accrue
    sentence years; PROGRESS pending cases (the real-play guarantee:
    reported -> charged -> court -> verdict, even when C's police/
    court events never serve — see cases.progress_cases); seal
    juvenile counts at adulthood. Returns (events, money_entries) —
    prison years post NO legs."""
    player = env["player"]
    events = serve_year(env, player)
    from src.game.features.justice import cases as cases_mod
    cases_mod.progress_cases(env, player, rng, events)
    from src.game.features.justice.state import record_for
    rec = record_for(env, player)
    if player.age >= 18 and rec.get("sealed_at_turn") is None:
        rec["sealed_at_turn"] = _turn(env)
    return events, []
