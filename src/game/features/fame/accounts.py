"""M11 accounts + posting (A-owned, FROZEN §3 + rulings 4/7).

C's platform catalogue (original names, min_age) is consumed
defensively. Posting is a command riding C's advertised specs
(ruling 7 — no compose box); the cadence cap re-checks INSIDE. Minor
posts carry the parental_safety framing flag (ruling 4).
"""

from src.game.features.fame.state import (
    POST_HISTORY_CAP, POSTS_PER_PLATFORM_PER_YEAR, _turn,
    det_hash, ensure_fame)


def _catalogue_platform(platform_id):
    try:
        from src.game.content import fame as content
        row = content.platform(platform_id)
        if isinstance(row, dict):
            return row
    except Exception:
        pass
    return None


def open_account(env, person, *, platform_id, handle):
    """One account per platform per life. Minors may open when C's
    platform data allows it (parental_safety framing, ruling 4)."""
    fm = ensure_fame(env)
    if not isinstance(handle, str) or not handle.strip() \
            or len(handle.strip()) > 30:
        raise ValueError("handle must be 1-30 characters")
    if platform_id in fm["accounts"]:
        raise PermissionError("you already have an account there")
    cat = _catalogue_platform(platform_id)
    min_age = int((cat or {}).get("min_age") or 0)
    minor = person.age < 18
    if minor:
        if not cat or not cat.get("minors_allowed", True):
            raise PermissionError(
                "you must be 18 or older for that platform")
        if min_age and person.age < min_age:
            raise PermissionError(
                f"that platform requires age {min_age} or older")
    fm["accounts"][platform_id] = {
        "platform_id": platform_id,
        "handle": handle.strip(), "followers": 0,
        "opened_turn": _turn(env),
        "parental_safety": minor}


def post(env, person, *, platform_id, post_kind):
    """The ONLY posting applier (ruling 7: posting goes through C's
    specs). Cadence cap re-checked INSIDE (typed 409); engagement is
    a stored hash draw (reproducible)."""
    fm = ensure_fame(env)
    account = fm["accounts"].get(platform_id)
    if account is None:
        raise PermissionError("open an account there first")
    year = _turn(env)
    counts = fm["year_posts"].setdefault(year, {})
    used = counts.get(platform_id, 0)
    if used >= POSTS_PER_PLATFORM_PER_YEAR:
        raise PermissionError(
            "you've posted enough this year — audiences need space")
    counts[platform_id] = used + 1
    pending = fm.setdefault("growth_posts", {})
    pending[platform_id] = pending.get(platform_id, 0) + 1
    engagement = det_hash(env, "post", platform_id, post_kind,
                          year, used)
    post_id = f"p_{len(fm['posts']) + 1}"
    fm["posts"].append({"post_id": post_id,
                        "platform_id": platform_id,
                        "kind": post_kind, "turn": year,
                        "engagement": engagement})
    del fm["posts"][:-POST_HISTORY_CAP]
    return engagement


def has_account(env, person, platform_id=None):
    fm = ensure_fame(env)
    if platform_id is None:
        return bool(fm["accounts"])
    return platform_id in fm["accounts"]


def account_row(env, person, platform_id):
    fm = ensure_fame(env)
    account = fm["accounts"].get(platform_id)
    return dict(account) if account else None
