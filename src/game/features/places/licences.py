"""M7 licences (A-owned, FROZEN §3/§9 + Codex M7 #1: PER PERSON).

Every record is scoped to its owner's person_id (Codex #1: a
successor must NOT inherit the deceased's licence — each life earns
its own). Attempt caps, stage order and min ages re-checked INSIDE the
applier (typed 409 before any mutation); C's command owns the fee leg
and the pass/fail outcome, then calls here to record it.
`country_issued` = the residence country at pass time. No expiry
(FROZEN). Storage key is composite (owner:licence) so two lives can
each hold the same licence id; legacy owner-less records are
backfilled to the current player (dev-tree saves only — the envelope
shipped empty).
"""

from src.game.features.places.state import (
    LICENCE_STAGES, _turn, ensure_licences)
from src.game.features.places.residence import residence_view


def _key(owner_id, licence_id):
    return f"{owner_id}:{licence_id}"


def _catalogue(licence_id):
    try:
        from src.game.content import places as content
        return content.licence(licence_id)
    except Exception:
        return None


def _limits(licence_id):
    cat = _catalogue(licence_id)
    if cat is None:
        cat = {}
    return {
        "learner_min_age": int(cat.get("learner_min_age") or 16),
        "full_min_age": int(cat.get("full_min_age") or 17),
        "theory_attempts": int((cat.get("theory") or {}).get(
            "attempts_per_year") or 99),
        "practical_attempts": int((cat.get("practical") or {}).get(
            "attempts_per_year") or 2),
    }


def record_licence_attempt(env, person, licence_id, stage, passed):
    """Record one test attempt for THIS person. Stage order (theory
    before full), min ages, and the per-year attempt cap are enforced
    here; records are keyed per owner so a successor starts clean."""
    if stage not in ("theory", "practical"):
        raise ValueError("stage must be 'theory' or 'practical'")
    lc = ensure_licences(env)
    key = _key(person.person_id, licence_id)
    entry = lc["entries"].setdefault(key, {
        "licence_id": licence_id, "owner_id": person.person_id,
        "stage": "none", "country_issued": None, "since_turn": None,
        "attempts": {}})
    limits = _limits(licence_id)
    # Codex M7 #5: the stage chain none -> learner -> full is enforced
    # BEFORE any mutation (a refused repeat leaves cash/stage/attempts
    # untouched; C posts the fee only after this call)
    if stage == "theory":
        if entry["stage"] != "none":
            raise PermissionError(
                "you already passed the theory test")
        if person.age < limits["learner_min_age"]:
            raise PermissionError(
                f"you must be at least {limits['learner_min_age']} "
                "to sit the theory test")
    else:
        if entry["stage"] == "full":
            raise PermissionError(
                "you already hold a full licence")
        if entry["stage"] != "learner":
            raise PermissionError(
                "you must hold a learner licence first")
        if person.age < limits["full_min_age"]:
            raise PermissionError(
                f"you must be at least {limits['full_min_age']} "
                "for the practical test")
    turn = _turn(env)
    attempts = entry["attempts"].setdefault(turn,
                                            {"theory": 0, "practical": 0})
    cap = limits[f"{stage}_attempts"]
    if attempts[stage] >= cap:
        raise PermissionError(
            f"no {stage} attempts left this year — try again next year")
    attempts[stage] += 1
    if passed:
        entry["stage"] = "learner" if stage == "theory" else "full"
        entry["since_turn"] = turn
        view = residence_view(env)
        if view is not None:
            entry["country_issued"] = view["country"]
    return entry


def _entry_for(env, person, licence_id):
    lc = ensure_licences(env)
    for entry in lc["entries"].values():
        if entry.get("licence_id") == licence_id \
                and entry.get("owner_id") == person.person_id:
            return entry
    return None


def licence_stage(env, person, licence_id, level=None):
    """Read-only probe for C's `has_licence` leaf — THIS person only."""
    entry = _entry_for(env, person, licence_id)
    if entry is None:
        return False
    if level is None:
        return entry["stage"] != "none"
    return entry["stage"] == level


def attempts_used_this_year(env, person, licence_id):
    entry = _entry_for(env, person, licence_id)
    if entry is None:
        return {"theory": 0, "practical": 0}
    return dict(entry["attempts"].get(_turn(env),
                                      {"theory": 0, "practical": 0}))
