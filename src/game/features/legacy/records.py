"""M8 completed-life records (A-owned, FROZEN §3/§5).

Stamped ONCE per life at the death/succession seam from the CURRENT
envelope state — never invents figures. Idempotent on person_id:
replays and double seams return the existing record. Records are
NEVER pruned (exit check: accessible after succession).
"""

from src.game.features.legacy.state import ensure_life_records


def finalize_life(env, deceased, successor_id=None):
    """Stamp the life record for the just-ended life. Figures come
    from the live envelopes: money from the ledger balance, net worth
    from A's M5 projection, goals/achievements ids from the envelopes.
    Idempotent per person_id — EXCEPT that a backfilled legacy stub
    (died_turn None, from M2's shallow completed_lives) is COMPLETED
    in place, since the seam knows the real figures and successor."""
    records = ensure_life_records(env)
    pid = deceased.person_id
    existing = records["entries"].get(pid)
    if existing is not None and existing.get("died_turn") is not None:
        return existing
    net_worth = None
    try:
        from src.game.features.assets import projection as assets_proj
        net_worth = assets_proj.assets_view(env)["net_worth"]
    except Exception:
        net_worth = None
    goals_completed = []
    goals_env = env.get("goals") or {}
    for e in (goals_env.get("entries") or {}).values():
        if e.get("owner_id") == pid and e.get("status") == "completed":
            goals_completed.append(e["catalogue_id"])
    achievements = []
    ach_env = env.get("achievements") or {}
    for e in (ach_env.get("entries") or {}).values():
        if e.get("life_id") == pid:
            achievements.append(e["catalogue_id"])
    records["entries"][pid] = {
        "person_id": pid,
        "generation": env.get("generation", 1),
        "name": deceased.name,
        "born_turn": (existing or {}).get("born_turn"),
        "died_turn": _died_turn(env),
        "age_at_death": deceased.age,
        "money_at_death": getattr(deceased, "money", 0),
        "net_worth_at_death": net_worth,
        "goals_completed": goals_completed,
        "achievements": achievements,
        "cause": (existing or {}).get("cause"),
        "successor_id": successor_id,
        # M8 dynasty probe: did the deceased own a PRIVATE home at death?
        "owned_home_at_death": any(
            h.get("owner_id") == pid and h.get("status") == "owned"
            and not h.get("office_held")
            for h in ((env.get("assets") or {}).get("homes")
                      or {}).values()),
    }
    return records["entries"][pid]


def _died_turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"
