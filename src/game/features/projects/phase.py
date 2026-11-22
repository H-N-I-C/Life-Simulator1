"""M6 yearly projects phase (A-owned, FROZEN §4 + ruling 9).

Runs after `finance` (M5), before `family_events`. Internal order per
ruling 9: (1) progress accrual (+ completion), (2) the overcommit cost
and clearing, (3) due consequences. Deterministic — zero rng anywhere;
money returns through the one poster; the phase calls nothing of C's
(ruling 7: outcome serving stays C-side in env["m6_outcomes_served"]).
"""

from src.game.features.projects import consequences as consequences_mod
from src.game.features.projects import state as projects
from src.game.features.projects.state import _turn

# overcommit tradeoff cost (A-owned engine numbers; C's spec text defers
# to them, never quoting a different figure)
OVERCOMMIT_HEALTH_DELTA = -4
OVERCOMMIT_STRESS_DELTA = 6


def run_projects_phase(env, ctx, service, rng):
    st = projects.ensure(env)
    player = env["player"]
    year = player.age
    entries = []
    events = []

    # 1. progress accrual: one year's points per active project
    #    (frozen formula: hours_per_week * 52 weeks // points_per_hour,
    #    C's family table constant stored on the record at start)
    #    M9: accrual PAUSES while incarcerated (age still passes)
    from src.game.features.justice import is_incarcerated
    skip_accrual = is_incarcerated(env, player)
    for project_id in sorted(st["entries"]):
        entry = st["entries"][project_id]
        if skip_accrual or entry["status"] != "active" \
                or entry.get("owner_id") != player.person_id:
            continue
        points = (entry["hours_per_week"] * projects.WEEKS_PER_YEAR
                  // max(1, entry.get("points_per_hour") or 1))
        before = projects.progress(env, player, project_id, points)
        if before >= entry["required"]:
            # record C's completion outcome hook id (pinned pattern
            # prj_out_ + catalogue_id) — serving stays C-side, but the
            # engine stores the real ref instead of leaving it null
            outcome_ref = None
            try:
                from src.game.content import projects as content
                cat = content.project(entry["catalogue_id"])
                outcome_ref = content.outcome_ref(cat)
            except Exception:
                outcome_ref = f"prj_out_{entry['catalogue_id']}"
            projects.complete_project(env, player, project_id,
                                      outcome_ref)
            events.append({
                "kind": "event",
                "text": f"I finished {entry['label']}.",
                "person_ids": [player.person_id],
                "changes": {}})

    # 2. overcommit: cost while still over budget, clearing when back
    #    within budget (engine-owned; occurrence label proj:overcommit:
    #    {turn} — stats only, no money leg)
    committed = projects.committed_hours(env, player)
    over = st["overcommit"]
    if over.get("active"):
        if committed <= projects.free_hours(env, player):
            over["active"] = False
            over["since_turn"] = None
            events.append({
                "kind": "event",
                "text": "My schedule is finally manageable again.",
                "person_ids": [player.person_id],
                "changes": {}})
        else:
            before_h = player.health
            before_s = player.stress
            player.change_health(OVERCOMMIT_HEALTH_DELTA)
            # legacy change_stress is a no-op without a job; the
            # overcommit cost is the engine's own and applies anyway
            from src.lifesim_lib.lifesim_lib import clamp
            player.stress = clamp(player.stress + OVERCOMMIT_STRESS_DELTA,
                                  0, 100)
            # the overcommit year must be a FINDABLE ledger row under
            # its frozen occurrence key (a $0 marker: the cost is
            # health/stress, so money conservation is exact)
            entries.append({
                "phase": "projects",
                "occurrence_id": f"proj:overcommit:{_turn(env)}",
                "account_owner_id": player.person_id,
                "category": "other", "amount": 0,
                "description": "Overcommitted year "
                               f"(health {OVERCOMMIT_HEALTH_DELTA}, "
                               f"stress +{OVERCOMMIT_STRESS_DELTA})"})
            events.append({
                "kind": "event",
                "text": "The overcommitted years are wearing me down.",
                "person_ids": [player.person_id],
                "changes": {"health": player.health - before_h,
                            "stress": player.stress - before_s}})

    # 3. due consequences (and expiry of missed ones)
    consequences_mod.apply_due(env, player, year, entries, events)

    return {"events": events, "money_entries": entries,
            "pending_decision": None,
            "continuation": {"phase_id": "m6_outcomes",
                             "item_cursor": 0},
            "finished_turn": False}
