"""M9 legal representation (A-owned, Codex M9 #4 + ruling 10).

`hire_lawyer` (C's command) persists representation ON the case
through A's applier — the hearing (C's resolver) reads it back
without charging again. Replacement/upgrades are explicit: hiring
again REPLACES the record (no refund — C's pricing policy lives in
C's fee legs) and bumps the per-case legal counter (the frozen
m9:legal:{case_id}:{n} occurrence). Allowed only in the charged and
court phases (ruling 10: before the court pending exists, and at the
hearing itself).
"""

from src.game.features.justice.state import _turn, ensure_justice

REPRESENTATION_PHASES = ("charged", "court")


def set_representation(env, person, case_id, tier):
    """The ONLY representation mutator (Codex #4). Typed 409 before
    any mutation: the case must be in charged/court; replacement is
    explicit — the old record is returned and discarded (C prices
    upgrades via its own legs)."""
    if not isinstance(tier, str) or not tier:
        raise ValueError("tier must be a non-empty string")
    js = ensure_justice(env)
    case = js["cases"].get(case_id)
    if case is None or case.get("owner_id") != person.person_id:
        raise ValueError("no such case")
    if case["phase"] not in REPRESENTATION_PHASES:
        raise PermissionError(
            "you can only hire a lawyer once charges are laid")
    previous = case.get("representation")
    case["representation"] = {"tier": tier, "hired_turn": _turn(env)}
    case["legal_count"] = case.get("legal_count", 0) + 1
    return case["representation"], previous


def case_representation(env, person, case_id):
    """Read-back for the hearing (C's resolver): the stored
    representation, or None. Older cases without the key read as
    None (migration-safe)."""
    js = ensure_justice(env)
    case = js["cases"].get(case_id)
    if case is None or case.get("owner_id") != person.person_id:
        return None
    rep = case.get("representation")
    return dict(rep) if isinstance(rep, dict) else None
