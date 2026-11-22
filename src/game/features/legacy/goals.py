"""M8 life goals (A-owned, FROZEN §3 + rulings 5/9/12).

Per-life, owner-keyed. ONE active goal at a time (swappable via
abandon — C's commands call these appliers). C's catalogue supplies
`exclusive_with`; the engine enforces it with a typed 409 BEFORE any
mutation (ruling 5). The check tree is stored ON the goal entry at
adopt time (C passes the catalogue's frozen-vocabulary tree), so the
evaluator never needs the content package.
"""

from src.game.features.legacy.state import _turn, ensure_goals


def _active_entries(env, person):
    st = ensure_goals(env)
    return [e for e in st["entries"].values()
            if e.get("owner_id") == person.person_id
            and e["status"] == "active"]


def active_goal(env, person):
    """The player's ONE active goal entry, or None."""
    active = _active_entries(env, person)
    return active[0] if active else None


def adopt_goal(env, person, *, goal_id, label, check,
               exclusive_with=()):
    """Adopt a life goal. Typed 409 BEFORE any mutation: a second
    active goal (one at a time, swappable), or an exclusive-group
    clash with the current active goal (ruling 5)."""
    st = ensure_goals(env)
    if not isinstance(goal_id, str) or not goal_id:
        raise ValueError("goal_id must be a non-empty string")
    if not isinstance(label, str) or not label:
        raise ValueError("label must be a non-empty string")
    if not isinstance(check, dict) or not check.get("kind"):
        raise ValueError("check must be a condition tree")
    current = _active_entries(env, person)
    if current:
        raise PermissionError(
            "you already have an active goal — abandon it first")
    blocked = set(exclusive_with or ())
    for other in st["entries"].values():
        if other.get("owner_id") != person.person_id \
                or other["status"] == "abandoned":
            continue  # abandoned = opted out of the group
        if other["catalogue_id"] in blocked:
            raise PermissionError(
                f"that goal conflicts with {other['label']}")
    gid = f"g_{st['next_num']}"
    st["next_num"] += 1
    st["entries"][gid] = {
        "goal_id": gid, "catalogue_id": goal_id, "label": label,
        "status": "active", "check": dict(check),
        "started_turn": _turn(env), "closed_turn": None,
        "owner_id": person.person_id}
    return gid


def abandon_goal(env, person, goal_id):
    """ALWAYS legal (no trap): the active goal becomes abandoned; a
    fresh goal can be adopted the same year (swappable)."""
    st = ensure_goals(env)
    entry = st["entries"].get(goal_id)
    if entry is None or entry.get("owner_id") != person.person_id:
        raise ValueError("no such goal")
    if entry["status"] != "active":
        raise PermissionError("that goal is not active")
    entry["status"] = "abandoned"
    entry["closed_turn"] = _turn(env)
    return entry


def complete_goal(env, person, goal_id):
    """INTERNAL (evaluator seam): close the goal completed."""
    st = ensure_goals(env)
    entry = st["entries"].get(goal_id)
    if entry is None or entry.get("owner_id") != person.person_id:
        return None
    if entry["status"] != "active":
        return entry
    entry["status"] = "completed"
    entry["closed_turn"] = _turn(env)
    return entry


def goal_active(env, person, catalogue_id=None):
    """Read-only leaf probe: an active goal (optionally of one
    catalogue id)."""
    for e in _active_entries(env, person):
        if catalogue_id is None or e["catalogue_id"] == catalogue_id:
            return True
    return False


def goal_completed(env, person, catalogue_id=None):
    st = ensure_goals(env)
    for e in st["entries"].values():
        if e.get("owner_id") != person.person_id \
                or e["status"] != "completed":
            continue
        if catalogue_id is None or e["catalogue_id"] == catalogue_id:
            return True
    return False
