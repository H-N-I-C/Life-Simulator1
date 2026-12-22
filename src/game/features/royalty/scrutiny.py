"""M12 royal scrutiny bridge to M11 fame (Batch 2, ruling 9).

Delegates to the existing M11 scandal/recovery appliers; stores ONLY a
persisted royal-occurrence -> M11 scandal_id mapping (never a second
scandal list). Free recovery via `fame.resolve_scandal` works with
zero social accounts; duration is measured in elapsed game years by
M11's `age_at_start` clock, never command revisions.
"""

from src.game.features import fame as fame_mod

from .authority import is_active_household_member
from .state import ensure_royalty, next_occurrence


def start_royal_scrutiny(env, person, *, kind, label, severity=1,
                         occurrence=None):
    """Start (or idempotently return) the M11 scandal for a royal
    scrutiny occurrence. Does NOT create social accounts/followers."""
    st = ensure_royalty(env)
    occ = occurrence or next_occurrence(env, "m12:scrutiny")
    prior = st["occurrences"].get(occ)
    if prior is not None and prior.get("scandal_id"):
        return prior["scandal_id"]
    if not is_active_household_member(env, getattr(person, "person_id", None)):
        raise PermissionError("only active royal household members face official royal scrutiny")
    scandal_id = fame_mod.start_scandal(
        env, person, kind=kind, label=label, severity=severity)
    st["occurrences"][occ] = {
        "kind": "scrutiny", "scandal_id": scandal_id,
        "person_id": person.person_id,
    }
    return scandal_id


def royal_scrutiny_scandal_id(env, occurrence_key):
    """Pure lookup for C's free recovery option (`fame.resolve_scandal`)."""
    if not isinstance(occurrence_key, str):
        return None
    row = ensure_royalty(env)["occurrences"].get(occurrence_key)
    return row.get("scandal_id") if row else None


def scrutiny_summary(env, person):
    """Read-only display summary of the existing M11 scandals + explicit
    distinction between public approval and M11 reputation."""
    pid = getattr(person, "person_id", None)
    fm = env.get("fame") or {}
    lines = []
    active = [s for s in fm.get("scandals", []) if s.get("status") == "active"]
    faded = [s for s in fm.get("scandals", []) if s.get("status") != "active"]
    for s in active:
        lines.append(
            f"Active scrutiny: {s['label']} (severity {s['severity']}). "
            "Free recovery through an M11 apology or time remains available; "
            "public approval is tracked separately from M11 reputation.")
    if not active and faded:
        lines.append(
            f"Recent scrutiny ({faded[-1]['label']}) has faded; public "
            "approval and M11 reputation recover through separate actions.")
    return {"lines": lines, "active_count": len(active),
            "fame_reputation": int(fm.get("reputation", 50)) if pid else None}
