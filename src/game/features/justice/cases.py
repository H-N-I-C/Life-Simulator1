"""M9 case appliers (A-owned, FROZEN §3 + rulings 8/12).

Typed like M3-M8; eligibility re-checked INSIDE; C's commands and
event resolvers call these. `juvenile` is COMPUTED by A (age < 18),
never C-passed; a juvenile case can NEVER carry a prison sentence.
"""

from src.game.features.justice.state import (
    CASE_PHASES, _turn, ensure_justice)

_TRANSITIONS = {
    "reported": ("charged", "dismissed", "closed"),
    "charged": ("court", "dismissed", "closed"),
    "court": ("sentenced", "acquitted", "dismissed", "closed"),
    "sentenced": ("closed",),
    "dismissed": ("closed",),
    "acquitted": ("closed",),
    "closed": (),
}
PENDING_PHASES = ("reported", "charged", "court")


def open_case(env, person, *, crime_id, label, occurred_turn=None):
    """Ruling 8: commit_crime's caught path calls this SYNCHRONOUSLY
    inside the command. Opens a case in `reported`."""
    js = ensure_justice(env)
    if not isinstance(crime_id, str) or not crime_id:
        raise ValueError("crime_id must be a non-empty string")
    if not isinstance(label, str) or not label:
        raise ValueError("label must be a non-empty string")
    case_id = f"case_{js['next_num']}"
    js["next_num"] += 1
    js["cases"][case_id] = {
        "case_id": case_id, "owner_id": person.person_id,
        "crime_id": crime_id, "label": label,
        "juvenile": person.age < 18,
        "phase": "reported",
        "occurred_turn": occurred_turn or _turn(env),
        "phase_years": 0, "last_advanced_turn": None,
        "court": None, "fines_paid": 0, "legal_count": 0,
        "suspended_assignment": None}
    return case_id


def advance_case(env, person, case_id, phase):
    """The phase machine: illegal jumps are typed 409s. Stamps
    last_advanced_turn so the yearly progression (and C's case_phase
    events) never double-advance the same case in one year."""
    js = ensure_justice(env)
    case = js["cases"].get(case_id)
    if case is None or case.get("owner_id") != person.person_id:
        raise ValueError("no such case")
    if phase not in CASE_PHASES:
        raise ValueError(f"unknown phase: {phase}")
    if phase not in _TRANSITIONS[case["phase"]]:
        raise PermissionError(
            f"a case cannot move from {case['phase']} to {phase}")
    case["phase"] = phase
    case["last_advanced_turn"] = _turn(env)
    case["phase_years"] = 0
    return case


def schedule_court(env, person, case_id, scheduled_turn=None):
    case = advance_case(env, person, case_id, "court")
    case["court"] = {"scheduled_turn": scheduled_turn or _turn(env),
                     "outcome": None, "drawn_at_turn": None}
    return case


def dismiss_or_acquit(env, person, case_id, verdict):
    """Close WITHOUT a record entry (record counts guilty outcomes
    only)."""
    if verdict not in ("dismissed", "acquitted"):
        raise ValueError("verdict must be dismissed or acquitted")
    case = advance_case(env, person, case_id, verdict)
    return case


def progress_cases(env, person, rng, events):
    """THE YEARLY PROGRESSION (the real-play guarantee): the oldest
    pending case advances one step per year — reported -> charged ->
    court — whether or not C's police/court events served this year
    (C's case_phase effect may ACCELERATE via advance_case, which
    stamps last_advanced_turn so this seam never double-advances).
    A case that makes NO progress for 2 consecutive years is DROPPED
    (dismissed, no record). At court, C's court pending (kind
    m9_court_hearing) is given a full year to serve; only then does
    the engine draw the verdict itself on the SEEDED year rng
    (reproducible under seeds; stored via store_court_outcome)."""
    js = ensure_justice(env)
    pending = [c for c in sorted(js["cases"].values(),
                                 key=lambda c: c["case_id"])
               if c.get("owner_id") == person.person_id
               and c["phase"] in PENDING_PHASES]
    if not pending:
        return events
    case = pending[0]
    turn = _turn(env)
    if case.get("last_advanced_turn") == turn:
        return events  # C advanced it this year; count nothing
    case["phase_years"] = case.get("phase_years", 0) + 1
    if case["phase"] == "reported":
        if case["phase_years"] >= 2:
            dismiss_or_acquit(env, person, case["case_id"],
                              "dismissed")
            events.append({
                "kind": "event",
                "text": f"The investigation into {case['label']} "
                        "went nowhere, and the case was dropped.",
                "person_ids": [person.person_id], "changes": {}})
        else:
            advance_case(env, person, case["case_id"], "charged")
            events.append({
                "kind": "event",
                "text": f"I was formally charged over {case['label']}.",
                "person_ids": [person.person_id], "changes": {}})
    elif case["phase"] == "charged":
        if case["phase_years"] >= 2:
            dismiss_or_acquit(env, person, case["case_id"],
                              "dismissed")
            events.append({
                "kind": "event",
                "text": f"The case over {case['label']} fell apart "
                        "before trial, and was dropped.",
                "person_ids": [person.person_id], "changes": {}})
        else:
            schedule_court(env, person, case["case_id"], turn)
            events.append({
                "kind": "event",
                "text": f"My trial over {case['label']} was "
                        "scheduled.",
                "person_ids": [person.person_id], "changes": {}})
    elif case["phase"] == "court":
        outcome = (case.get("court") or {}).get("outcome")
        # C's court pending gets the rest of the scheduling year PLUS
        # a full further year to serve; only TWO stagnant years at
        # court trigger the engine's own draw (the year seam runs
        # before C's later-year serving phases, so one year is not
        # enough time to conclude C never served)
        if outcome is None and case["phase_years"] >= 2 \
                and not _court_pending_open(env, case):
            events.extend(_engine_verdict(env, person, case, rng))
    return events


def _court_pending_open(env, case):
    pending = env.get("pending")
    if not isinstance(pending, dict):
        return False
    if pending.get("kind") == "m9_court_hearing":
        return True
    return pending.get("case_id") == case["case_id"]


def _engine_verdict(env, person, case, rng):
    """The fallback draw (only when C served no court pending for a
    full year): verdict + sentence on the SEEDED year rng, validated
    and stored through store_court_outcome — replay byte-identical."""
    draw = rng.random() if rng is not None else 0.5
    chance = 0.5
    band = None
    try:
        from src.game.content import justice as content
        crime = content.crime(case["crime_id"])
        if isinstance(crime, dict):
            chance = float(crime.get("court_chance") or 0.5)
            band = crime.get("sentence_band") or None
    except Exception:
        pass
    if draw >= chance:
        dismiss_or_acquit(env, person, case["case_id"], "acquitted")
        return [{
            "kind": "event",
            "text": f"The court acquitted me over {case['label']}.",
            "person_ids": [person.person_id], "changes": {}}]
    if band and not case.get("juvenile"):
        lo = max(1, int(band.get("min_years") or 1))
        hi = max(lo, int(band.get("max_years") or lo))
        years = rng.randint(lo, hi) if rng is not None else lo
        sentence = {"type": "prison", "years_total": years,
                    "parole_after": max(0, years // 2)}
    else:
        amount = int(band.get("fine") or 500) if band else 500
        sentence = {"type": "fine", "years_total": 0,
                    "parole_after": 0, "amount": amount}
    store_court_outcome(env, person, case["case_id"],
                        verdict="guilty", sentence=sentence)
    return [{
        "kind": "event",
        "text": f"The court found me guilty over {case['label']}.",
        "person_ids": [person.person_id], "changes": {}}]


from src.game.features.justice.court import store_court_outcome  # noqa: E402,F401


def active_case(env, person):
    js = ensure_justice(env)
    for case in js["cases"].values():
        if case.get("owner_id") == person.person_id \
                and case["phase"] in PENDING_PHASES:
            return case
    return None


def open_case_for(env, person):
    """Alias matching C's probe vocabulary (ruling: already under
    investigation gate)."""
    return active_case(env, person)
