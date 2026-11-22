"""M8 goal/achievement evaluator (A-owned, FROZEN §6).

Runs at the year_close registry line (NO new phase): evaluates the
active life goal's stored check tree, then the save-wide achievement
catalogue — both through the SINGLE v3 condition evaluator
(evaluate_v3_conditions) so goal checks use only the frozen leaf
vocabulary (C's core promise; ruling 8's four accessors are leaves).
Completions journal an honest engine line; C's outcome events ride
the normal v3 pipeline from catalogue outcome refs.
"""

from src.game.features.legacy import achievements as achievements_mod
from src.game.features.legacy import goals as goals_mod


def _catalogue():
    try:
        from src.game.content import legacy as content
        return content
    except Exception:
        return None


def _check_tree_met(env, service, person, tree):
    from src.game import events as event_mod
    context = event_mod.GameContext(env, service)
    return event_mod.evaluate_v3_conditions(
        {"all": [tree]}, context, {}, actor_id=person.person_id)


def annual_hook(env, service, rng=None):
    """year_close seam: evaluate the active goal, then pollable
    achievements. Returns (events, money_entries) — money is always
    empty (goal completion posts nothing; C's outcomes are content)."""
    player = env["player"]
    events = []
    active = goals_mod.active_goal(env, player)
    if active is not None:
        try:
            met = _check_tree_met(env, service, player, active["check"])
        except Exception:
            met = False
        if met:
            goals_mod.complete_goal(env, player, active["goal_id"])
            events.append({
                "kind": "event",
                "text": f"I achieved my goal: {active['label']}.",
                "person_ids": [player.person_id],
                "changes": {}})
    content = _catalogue()
    if content is not None:
        try:
            rows = content.achievements()
        except Exception:
            rows = []
        for row in rows or []:
            # the REAL catalogue key (Codex #4): one-shot identity is
            # the frozen achievement_id, whatever shape C's rows use
            catalogue_id = row.get("achievement_id") \
                or row.get("goal_id") or row.get("catalogue_id")
            if not catalogue_id or achievements_mod.achievement_unlocked(
                    env, catalogue_id):
                continue
            tree = row.get("check")
            if not isinstance(tree, dict):
                continue
            try:
                met = _check_tree_met(env, service, player, tree)
            except Exception:
                met = False
            if met:
                achievements_mod.unlock_achievement(
                    env, player, catalogue_id, label=row.get("label"))
                if row.get("journal"):
                    events.append({
                        "kind": "event",
                        "text": f"Achievement unlocked: "
                                f"{row.get('label', catalogue_id)}.",
                        "person_ids": [player.person_id],
                        "changes": {}})
    return events, []
