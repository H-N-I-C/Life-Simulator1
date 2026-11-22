"""M8 projections (A-owned, FROZEN §9 + rulings 2/3).

state.legacy (goals, achievements with the FROZEN status vocabulary,
heirlooms from the M5 possession records, will summary, family_memory
with the RATIFIED uncover_count int — ruling 3), state.family_tree
(derived read-only), state.life_records (all generations, newest
last). B renders verbatim; no derived live figures beyond frozen
fields.
"""

from src.game.features.legacy.state import (
    FAMILY_MEMORY_PER_SUCCESSION,
    ensure_achievements, ensure_family_memory, ensure_goals,
    ensure_life_records, ensure_wills)

NEWEST_MEMORY_VISIBLE = FAMILY_MEMORY_PER_SUCCESSION


def _cause_label(cause):
    """Human display label for the snake_case cause vocabulary —
    B renders this; `cause` itself stays the logic value verbatim."""
    if not isinstance(cause, str) or not cause:
        return None
    known = {
        "old_age": "Old age",
        "illness": "Illness",
        "accident": "Accident",
        "crime": "Violence",
    }
    if cause in known:
        return known[cause]
    return cause.replace("_", " ").strip().title() or None


def legacy_views(env):
    player = env["player"]
    goals = ensure_goals(env)
    achievements = ensure_achievements(env)
    wills = ensure_wills(env)
    records = ensure_life_records(env)
    memory = ensure_family_memory(env)
    goals_out = [{
        "goal_id": e["goal_id"], "label": e["label"],
        "status": e["status"], "catalogue_id": e["catalogue_id"],
    } for e in sorted(goals["entries"].values(),
                      key=lambda e: (e.get("started_turn") or "",
                                     e["goal_id"]))
        if e.get("owner_id") == player.person_id]
    achievements_out = [{
        "achievement_id": e["achievement_id"], "label": e["label"],
        "catalogue_id": e["catalogue_id"],
        "unlocked_turn": e["unlocked_turn"],
        "generation": e.get("generation"),
    } for e in sorted(achievements["entries"].values(),
                      key=lambda e: (e.get("unlocked_turn") or "",
                                     e["achievement_id"]))]
    assets = env.get("assets") or {}
    heirlooms_out = [{
        "asset_id": rec["asset_id"], "label": rec["label"],
        "catalogue_id": rec.get("catalogue_id"),
        # Codex #5: frozen provenance fields, preserved across holders
        "origin_name": (rec.get("heirloom_provenance") or {})
        .get("origin_name"),
        "origin_generation": (rec.get("heirloom_provenance") or {})
        .get("origin_generation"),
    } for rec in sorted((assets.get("possessions") or {}).values(),
                        key=lambda r: r.get("asset_id") or "")
        if rec.get("owner_id") == player.person_id
        and rec.get("status") == "owned" and rec.get("heirloom")]
    will = wills["entries"].get(player.person_id)
    heir_name = None
    if will is not None and will.get("heir_id"):
        for child in getattr(player, "children", []) or []:
            if child.person_id == will["heir_id"]:
                heir_name = child.name
                break
    memory_entries = list(memory["entries"])
    visible = memory_entries[-NEWEST_MEMORY_VISIBLE:]
    memory_out = [{"memory_id": m["memory_id"], "text": m["text"],
                   "generation": m.get("generation")}
                  for m in visible]
    legacy = {
        "goals": goals_out,
        "achievements": achievements_out,
        "heirlooms": heirlooms_out,
        "will": ({"heir_id": will.get("heir_id"),
                  "heir_name": heir_name,
                  "bequests": len(will.get("bequests") or [])}
                 if will is not None else None),
        "family_memory": memory_out,
        "uncover_count": max(0, len(memory_entries)
                             - len(visible)),
    }
    records_out = []
    for pid in sorted(records["entries"],
                      key=lambda p: records["entries"][p]
                      .get("generation") or 0):
        row = dict(records["entries"][pid])
        row["cause_label"] = _cause_label(row.get("cause"))
        records_out.append(row)
    return {"legacy": legacy,
            "life_records": records_out}
