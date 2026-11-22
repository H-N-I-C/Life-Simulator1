"""M11 fame envelope (A-owned, FROZEN §2 + rulings 2/5).

Per-life, owner-scoped via the envelope living on the player (one
fame envelope per save keyed implicitly to the current life — the
succession seam RESETS it, ruling 5). Zero-rng hash core.
"""

import hashlib

SCHEMA_VERSION = 1
POSTS_PER_PLATFORM_PER_YEAR = 4      # ruling 2: ratified as drafted
POST_HISTORY_CAP = 20
SCANDAL_FADE_YEARS = 3
GROWTH_BASE_PCT = 4
POST_BONUS_PCT = 3
INACTIVITY_DECAY_PCT = 6
GROWTH_VARIANCE = 10
BUSK_PER_YEAR_CAP = 500              # ruling 4: small sums only
FAME_BANDS = ("unknown", "local", "known", "recognisable", "famous")


def new_fame_state():
    return {"schema_version": SCHEMA_VERSION,
            "accounts": {}, "posts": [], "reputation": 50,
            "scandals": [], "year_posts": {}, "deals_signed": 0,
            "growth_posts": {}}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure_fame(env):
    fm = env.get("fame")
    if fm is None:
        fm = new_fame_state()
        env["fame"] = fm
    if not isinstance(fm, dict) \
            or fm.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(fm.get("accounts"), dict) \
            or not isinstance(fm.get("posts"), list) \
            or not isinstance(fm.get("scandals"), list):
        raise ValueError("fame envelope has an invalid shape")
    if not isinstance(fm.get("reputation"), int):
        raise ValueError("fame.reputation")
    return fm


def det_hash(env, *parts):
    basis = env.get("creation", {}).get("fingerprint", "")
    seed = ":".join([str(basis)] + [str(p) for p in parts]).encode(
        "utf-8")
    return int.from_bytes(hashlib.sha256(seed).digest()[:4],
                          "big") % 1000


def total_followers(env):
    fm = ensure_fame(env)
    return sum(a.get("followers", 0)
               for a in fm["accounts"].values())


def fame_band(env):
    """The frozen band name for the current audience (FROZEN §9
    vocabulary; the header chip shows only at 'famous', ruling 6)."""
    n = total_followers(env)
    if n >= 1000000:
        return "famous"
    if n >= 100000:
        return "recognisable"
    if n >= 10000:
        return "known"
    if n >= 1000:
        return "local"
    return "unknown"


def band_index(name):
    return FAME_BANDS.index(name) if name in FAME_BANDS else 0


def close_accounts_on_death(env):
    """Succession seam (ruling 5): the audience decays, the accounts
    go quiet; the heir starts fresh (the envelope resets). Returns
    the follower count at death for the life record."""
    fm = ensure_fame(env)
    followers = total_followers(env)
    fresh = new_fame_state()
    env["fame"] = fresh
    return followers
