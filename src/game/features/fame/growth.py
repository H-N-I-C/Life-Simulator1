"""M11 audience growth (A-owned, FROZEN §4 + ruling 2).

Year seam, zero rng: base growth + per-post bonus + fame-band bonus,
scaled by the year's hash condition; INACTIVE accounts decay;
scandals multiply decay and block the band bonus; scandals fade
after SCANDAL_FADE_YEARS; reputation drifts toward 50 when quiet.
Registered in the existing year block (no new phase).
"""

from src.game.features.fame.state import (
    GROWTH_BASE_PCT, GROWTH_VARIANCE, INACTIVITY_DECAY_PCT,
    POST_BONUS_PCT, SCANDAL_FADE_YEARS as SCANDAL_YEARS_TO_FADE,
    _turn, band_index, det_hash, ensure_fame, fame_band)


def annual_hook(env, service, rng=None):
    """Year seam: audience drift + scandal fade + reputation drift.
    Returns (events, money_entries) — growth posts no legs."""
    player = env["player"]
    fm = ensure_fame(env)
    year = _turn(env)
    events = []
    active_scandals = [s for s in fm["scandals"]
                       if s.get("status") == "active"]
    scandal_pressure = sum(1 + 0.25 * s.get("severity", 1)
                           for s in active_scandals)
    band_ix = band_index(fame_band(env))
    counts = fm.pop("growth_posts", {}) or {}
    for platform_id, account in fm["accounts"].items():
        posts = counts.get(platform_id, 0)
        followers = account["followers"]
        if posts == 0:
            decay = INACTIVITY_DECAY_PCT * max(1, scandal_pressure)
            followers = followers * (100 - round(decay)) // 100
        else:
            cond = det_hash(env, "audience", platform_id, year) \
                % (2 * GROWTH_VARIANCE + 1) - GROWTH_VARIANCE
            growth = GROWTH_BASE_PCT + POST_BONUS_PCT * posts
            if not active_scandals:
                growth += band_ix * 2          # fame compounds
            growth = growth * (100 + cond) // 100
            followers = followers * (100 + growth) // 100 + posts \
                * (10 + det_hash(env, "eng", platform_id, year) % 40)
        account["followers"] = max(0, int(followers))
    # scandal fade by AGE — Codex M11 #4: the duration is YEARS,
    # not command revisions or turn arithmetic
    for scandal in fm["scandals"]:
        if scandal.get("status") == "active" \
                and player.age - int(scandal.get("age_at_start",
                                                 player.age)) \
                >= SCANDAL_YEARS_TO_FADE:
            scandal["status"] = "faded"
            events.append({
                "kind": "event",
                "text": f"The {scandal['label']} story finally ran "
                        "out of steam.",
                "person_ids": [player.person_id], "changes": {}})
    # reputation drift toward 50 when no scandal is active
    if not active_scandals and fm["reputation"] != 50:
        fm["reputation"] += 1 if fm["reputation"] < 50 else -1
    return events, []


def _age(since_turn, year):
    """Turn ids sort by year within a life; a year-based age proxy."""
    try:
        return int(str(year).split("_")[-1]) \
            - int(str(since_turn).split("_")[-1])
    except (ValueError, IndexError):
        return 0
