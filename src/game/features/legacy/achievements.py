"""M8 achievements (A-owned, FROZEN §3 + ruling 12).

SAVE-WIDE and one-shot: the save is the player's legacy. Unlocking
is idempotent per catalogue id (a repeat returns the existing id,
never a duplicate); C's resolver seams and the yearly evaluator both
go through this applier.
"""

from src.game.features.legacy.state import _turn, ensure_achievements


def unlock_achievement(env, person, catalogue_id, data=None,
                       label=None):
    """Unlock one achievement for the SAVE. Idempotent per
    catalogue_id."""
    if not isinstance(catalogue_id, str) or not catalogue_id:
        raise ValueError("catalogue_id must be a non-empty string")
    st = ensure_achievements(env)
    for existing in st["entries"].values():
        if existing["catalogue_id"] == catalogue_id:
            return existing["achievement_id"]
    aid = f"ach_{st['next_num']}"
    st["next_num"] += 1
    st["entries"][aid] = {
        "achievement_id": aid, "catalogue_id": catalogue_id,
        "label": label or catalogue_id,
        "unlocked_turn": _turn(env),
        "generation": env.get("generation", 1),
        "data": dict(data or {}),
        "life_id": person.person_id}
    return aid


def achievement_unlocked(env, catalogue_id):
    st = ensure_achievements(env)
    return any(e["catalogue_id"] == catalogue_id
               for e in st["entries"].values())
