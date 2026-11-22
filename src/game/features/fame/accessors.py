"""M11 read-only accessors (A-owned, FROZEN §7)."""

from src.game.features.fame.state import (
    band_index, det_hash, ensure_fame, fame_band, total_followers)


def _platform_label(env, platform_id):
    try:
        from src.game.content import fame as content
        row = content.platform(platform_id)
        if isinstance(row, dict) and row.get("label"):
            return row["label"]
    except Exception:
        pass
    return platform_id


def fame_level_at_least(env, person, value=1):
    """value may be a band NAME ('known') or a band index (2)."""
    current = fame_band(env)
    if isinstance(value, str):
        return band_index(current) >= band_index(value)
    return band_index(current) >= int(value)


def followers_at_least(env, person, value):
    return total_followers(env) >= int(value)


def reputation_at_least(env, person, value):
    return ensure_fame(env)["reputation"] >= int(value)


def deals_signed_at_least(env, person, value):
    return ensure_fame(env)["deals_signed"] >= int(value)
