"""M12 royal arc flags (A-owned, FROZEN v1 §A2).

Plain boolean flags: `scope="life"` writes `lives[pid].arc_flags[flag]`
(owner-scoped, never inherited by a successor); `scope="house"` writes
`kingdoms[kid].arc_flags[flag]` (persists across reigns). Matches the
`royal_arc_flag` condition leaf's direct boolean comparison. Fails
closed for nonmembers and dedupes server occurrences before mutation.
"""

from .authority import membership
from .lifecycle import _new_life_record
from .state import ensure_royalty, next_occurrence

SCOPES = ("life", "house")


def set_arc_flag(env, person, flag, value=True, *, scope="life",
                 occurrence=None):
    """Set a royal story flag; returns {flag, value, scope, changed}.
    A repeated matching server occurrence replays without re-mutating;
    conflicting reuse raises ValueError; nonmembers refuse PermissionError."""
    if not isinstance(flag, str) or not flag:
        raise ValueError("flag must be a non-empty string")
    if not isinstance(value, bool):
        raise ValueError("value must be a bool")
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {SCOPES}")
    pid = getattr(person, "person_id", None)
    mem = membership(env, pid)
    if mem is None:
        raise PermissionError("only royal family members carry royal arc flags")

    st = ensure_royalty(env)
    if occurrence is not None:
        prior = st["occurrences"].get(occurrence)
        if prior is not None:
            if prior.get("kind") == "arc_flag" and prior.get("person_id") == pid \
                    and prior.get("flag") == flag and prior.get("scope") == scope \
                    and prior.get("value") == value:
                return {k: prior[k] for k in ("flag", "value", "scope", "changed")}
            raise ValueError(
                f"occurrence {occurrence!r} was already used for a "
                "different royal operation")

    if scope == "life":
        target = st["lives"].setdefault(pid, _new_life_record())["arc_flags"]
    else:
        kingdom = st["kingdoms"].get(mem["kingdom_id"])
        if kingdom is None:
            raise PermissionError("that royal household is not established")
        target = kingdom["arc_flags"]
    previous = bool(target.get(flag, False))
    changed = previous != value

    occ = occurrence or next_occurrence(env)
    target[flag] = value
    result = {"flag": flag, "value": value, "scope": scope, "changed": changed}
    st["occurrences"][occ] = {"kind": "arc_flag", "person_id": pid, **result}
    return result


def arc_flag(env, person, flag, *, scope="life"):
    """Pure read probe (never mutates env): False for nonmembers,
    unknown scope or unset flags."""
    if scope not in SCOPES or not isinstance(flag, str):
        return False
    pid = getattr(person, "person_id", None)
    rec = (env.get("royalty") or {}).get("members", {}).get(pid)
    if rec is None:
        return False
    if scope == "life":
        flags = ((env.get("royalty") or {}).get("lives", {}).get(pid) or {}
                 ).get("arc_flags") or {}
    else:
        flags = ((env.get("royalty") or {}).get("kingdoms", {})
                 .get(rec["kingdom_id"]) or {}).get("arc_flags") or {}
    return bool(flags.get(flag, False))
