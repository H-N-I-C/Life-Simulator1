"""M11 projection (A-owned, FROZEN §9 + rulings 5/6/7).

state.fame, guarded; B renders verbatim. The header chip shows only
at 'famous' WITH an audience (ruling 6) — B reads fame_band. The
feed is the player's own capped posts, read-only (ruling 7). Costs
of fame ride C's events (ruling 9); only server text leaves here.
"""

from src.game.features.fame.state import (
    _turn, ensure_fame, fame_band, total_followers)


def _platform_label(env, platform_id):
    try:
        from src.game.content import fame as content
        row = content.platform(platform_id)
        if isinstance(row, dict) and row.get("label"):
            return row["label"]
    except Exception:
        pass
    return platform_id


def _post_text(kind):
    """The display caption for a feed row (M11 polish): C's authored
    post_feed_text verbatim, falling back to C's post-type label and
    finally the stored kind for legacy/unknown kinds."""
    try:
        from src.game.content import fame as content
        text = content.post_feed_text(kind)
        if isinstance(text, str) and text.strip():
            return text
        row = content.post_type(kind)
        if isinstance(row, dict) and row.get("label"):
            return row["label"]
    except Exception:
        pass
    return kind


def _engagement_label(likes, comments):
    like_word = "like" if likes == 1 else "likes"
    comment_word = "comment" if comments == 1 else "comments"
    return f"{likes:,} {like_word} · {comments:,} {comment_word}"


def _feed_row(env, p):
    """One read-only feed entry (02-contracts-B §1): C's post text,
    platform tag and labelled engagement (likes + comments), derived
    deterministically from the stored hash-drawn engagement int so
    old saves project cleanly with no envelope migration."""
    platform_label = _platform_label(env, p["platform_id"])
    text = _post_text(p["kind"])
    likes = max(0, int(p.get("engagement") or 0))
    comments = likes // 12
    engagement_label = _engagement_label(likes, comments)
    return {
        "post_id": p["post_id"], "platform_id": p["platform_id"],
        "platform_label": platform_label,
        "kind": p["kind"], "text": text, "turn": p["turn"],
        "engagement": p["engagement"],
        "likes": likes, "comments": comments,
        "engagement_label": engagement_label,
        "line": f"{text} — {platform_label} · {engagement_label}",
    }


def _music_summary(env, person):
    """The Fame-screen track summary (ruling 8: the detail lives in
    Occupation): role label, level n/N, and the NEXT step with its
    unmet prerequisites in honest server text."""
    try:
        from src.game.features.fame import music as music_mod
        state = music_mod.track_state(env, person)
        roles = music_mod._track()["roles"]
    except Exception:
        return None
    labels = {r["role_id"]: r.get("label", r["role_id"])
              for r in roles}
    role_id = state.get("role_id")
    index = next((i for i, r in enumerate(roles)
                  if r["role_id"] == role_id), -1)
    summary = {
        "on_track": role_id is not None,
        "role_id": role_id,
        "role_label": labels.get(role_id) if role_id else None,
        "level": index + 1 if index >= 0 else 0,
        "levels": len(roles),
        "gigs_played": state.get("gigs_played", 0),
        "manager": bool(state.get("manager")),
        "next_step": None,
    }
    if 0 <= index < len(roles) - 1:
        nxt = roles[index + 1]
        missing = []
        try:
            music_mod._check_requirements(env, person,
                                          nxt.get("requires"),
                                          "that step")
        except PermissionError as e:
            missing.append(str(e))
        if person.age < int(nxt.get("min_age") or 0):
            missing.append(
                f"you must be at least {nxt['min_age']} for that")
        summary["next_step"] = {
            "role_id": nxt["role_id"],
            "label": nxt.get("label", nxt["role_id"]),
            "ready": not missing,
            "missing": missing,
        }
    return summary


def fame_view(env):
    player = env["player"]
    fm = ensure_fame(env)
    year = _turn(env)
    accounts_out = [{
        "platform_id": pid,
        "label": _platform_label(env, pid),
        "handle": a["handle"], "followers": a["followers"],
        "parental_safety": bool(a.get("parental_safety")),
    } for pid, a in sorted(fm["accounts"].items())]
    posts_out = [_feed_row(env, p) for p in reversed(fm["posts"][-8:])]
    return {
        "accounts": accounts_out,
        "total_followers": total_followers(env),
        "fame_level": fame_band(env),
        "reputation": fm["reputation"],
        "scandals": [{"scandal_id": s["scandal_id"],
                      "label": s["label"],
                      "severity": s["severity"],
                      "active": s["status"] == "active"}
                     for s in fm["scandals"]],
        "deals_signed": fm["deals_signed"],
        "posts_this_year": dict(fm["year_posts"].get(year, {})),
        "feed": posts_out,
        # the MUSIC track summary (ruling 8: the detail lives in
        # Occupation; this is the Fame-screen shortcut with the
        # role/level/next step)
        "music": _music_summary(env, player),
    }
