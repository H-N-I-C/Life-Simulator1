"""M6 projects projection (A-owned, FROZEN §7 + rulings 1/2/8).

B renders this verbatim; `pct` is an INT; entries are ordered active >
completed > abandoned, oldest start first within each status; the
"comes back in N years" chip reads `age_in`; `preview_label` is stored
at record time (ruling 1) and never composed here.
"""

from src.game.features.projects import state as projects

_STATUS_ORDER = {"active": 0, "completed": 1, "abandoned": 2}


def projects_view(env):
    st = projects.ensure(env)
    cs = projects.ensure_consequences(env)
    player = env["player"]
    entries = []
    for entry in sorted(
            st["entries"].values(),
            key=lambda e: (_STATUS_ORDER[e["status"]],
                           e.get("started_turn") or "",
                           e["project_id"])):
        if entry.get("owner_id") not in (None, player.person_id):
            continue
        entries.append({
            "project_id": entry["project_id"],
            "label": entry["label"],
            "status": entry["status"],
            "progress": entry["progress"],
            "required": entry["required"],
            "hours_per_week": entry["hours_per_week"],
            "pct": min(100, entry["progress"] * 100 // entry["required"]),
        })
    pending = []
    for rec in sorted(cs["entries"].values(),
                      key=lambda r: (r["due_age"],
                                     r["consequence_id"])):
        if rec["status"] != "pending":
            continue
        # Codex #4: only THIS life's pending consequences project
        owner = rec.get("owner_id")
        if owner is not None and owner != player.person_id:
            continue
        pending.append({
            "consequence_id": rec["consequence_id"],
            "due_age": rec["due_age"],
            "age_in": rec["due_age"] - player.age,
            "preview_label": rec.get("preview_label")
            or rec["journal_text"],
        })
    return {
        # Amendment 1: the budget is the person's FREE hours (pool
        # minus school/university/job obligations), not the raw constant
        "budget_hours_per_week": projects.free_hours(env, player),
        "committed_hours_per_week": projects.committed_hours(env, player),
        "overcommit": bool(st["overcommit"].get("active")),
        "entries": entries,
        "pending_consequences": pending,
    }
