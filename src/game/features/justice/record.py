"""M9 record probes (A-owned, FROZEN §6 + ruling 12).

Adult convictions only — juvenile counts are sealed at 18 and
invisible here; a juvenile is never in an adult record probe.
"""

from src.game.features.justice.state import ensure_justice


def _record(env, person):
    js = ensure_justice(env)
    return js["record"].get(person.person_id) or {}


def has_record(env, person):
    """Read-only careers gate seam: any ADULT conviction, and only
    after the juvenile record is sealed (age >= 18)."""
    rec = _record(env, person)
    if person.age < 18:
        return False
    return rec.get("convictions", 0) > 0


def conviction_count(env, person, value=1):
    rec = _record(env, person)
    if person.age < 18:
        return False
    return rec.get("convictions", 0) >= int(value)


def justice_state(env, person, phase=None):
    """v3 leaf probe — the FULL case-phase vocabulary (Codex #5):
    phase None -> any PENDING case (the investigation gate C's
    commit_crime uses); a named phase (reported/charged/court/
    sentenced/dismissed/acquitted/closed) matches any of the
    person's cases in exactly that phase, so prison/release events
    gate on 'sentenced' and dropped cases on 'dismissed'."""
    js = ensure_justice(env)
    for case in js["cases"].values():
        if case.get("owner_id") != person.person_id:
            continue
        if phase is None:
            if case["phase"] in ("reported", "charged", "court"):
                return True
        elif case["phase"] == phase:
            return True
    return False


def conviction_crime_ids(env, person):
    """Owner-scoped ADULT conviction crime ids (juvenile exempt) —
    the careers eligibility authority consults these against C's
    crime/path policy (Codex #7)."""
    rec = _record(env, person)
    return list(rec.get("crime_ids") or [])


def completed_custodial_term(env, person):
    """TRUE when a prison term was ACTUALLY served and the person
    walked free — not a fine/community sentence, and never while a
    NEWER sentence is still active (Codex re-review R2; C's release/
    reintegration events gate on this)."""
    js = ensure_justice(env)
    served_prison = False
    for case in js["cases"].values():
        if case.get("owner_id") != person.person_id:
            continue
        outcome = (case.get("court") or {}).get("outcome")
        sentence = outcome and outcome.get("sentence")
        if not sentence:
            continue
        if sentence.get("status") in ("serving", "paroled"):
            return False  # a newer sentence is still active
        if sentence.get("type") == "prison" \
                and sentence.get("status") == "released" \
                and sentence.get("years_served", 0) >= 1:
            served_prison = True
    return served_prison


def justice_custody(env, person, state=None):
    """v3 leaf probe — the custody vocabulary (Codex #5): 'free',
    'serving', 'paroled', or 'released' (any completed sentence).
    None -> incarcerated at all."""
    from src.game.features.justice.sentence import (
        _active_sentence, custody_state as _custody)
    if state is None:
        return _active_sentence(env, person)[1] is not None
    if state in ("free", "serving", "paroled"):
        return _custody(env, person) == state
    if state == "released":
        js = ensure_justice(env)
        for case in js["cases"].values():
            if case.get("owner_id") != person.person_id:
                continue
            outcome = (case.get("court") or {}).get("outcome")
            sentence = outcome and outcome.get("sentence")
            if sentence and sentence.get("status") == "released":
                return True
        return False
    return False
