"""M11 reputation + scandals (A-owned, FROZEN §3).

Scandals are the COST of fame (the exit check): reputation and
followers drop, stress rises. C's scandal events call these appliers;
every scandal has a free recovery path via C's content (ruling 9) —
resolve_scandal ends the active decay.
"""

from src.game.features.fame.state import _turn, ensure_fame


def reputation(env, person):
    return ensure_fame(env)["reputation"]


def start_scandal(env, person, *, kind, label, severity=1):
    """C's scandal events. severity 1-3: reputation -12 per point,
    a severity-scaled follower drop, stress up (the cost of fame)."""
    fm = ensure_fame(env)
    if not isinstance(label, str) or not label.strip():
        raise ValueError("a scandal needs a label")
    severity = max(1, min(3, int(severity)))
    fm["reputation"] = max(0, fm["reputation"] - 12 * severity)
    drop_pct = 8 * severity
    for account in fm["accounts"].values():
        account["followers"] = account["followers"] \
            * (100 - drop_pct) // 100
    person.change_stress(5 * severity) if hasattr(
        person, "change_stress") else None
    scandal_id = f"sc_{len(fm['scandals']) + 1}"
    fm["scandals"].append({
        "scandal_id": scandal_id, "kind": kind, "label": label.strip(),
        "severity": severity, "since_turn": _turn(env),
        "age_at_start": person.age, "status": "active"})
    return scandal_id


def good_press(env, person, *, label):
    """C's redemption events: reputation +6 (capped), a small lift."""
    fm = ensure_fame(env)
    fm["reputation"] = min(100, fm["reputation"] + 6)
    for account in fm["accounts"].values():
        account["followers"] = account["followers"] * 105 // 100 + 25
    return fm["reputation"]


def resolve_scandal(env, person, scandal_id):
    """C's recovery arcs end the scandal: no further decay pressure.
    Always legal (ruling 9: a free recovery path exists)."""
    fm = ensure_fame(env)
    for scandal in fm["scandals"]:
        if scandal["scandal_id"] == scandal_id:
            scandal["status"] = "faded"
            return scandal
    raise ValueError("no such scandal")


def has_active_scandal(env, person):
    return any(s.get("status") == "active"
               for s in ensure_fame(env)["scandals"])
