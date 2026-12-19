"""M11 fame content data (Kimi C): the original social platforms, the
post kinds, and the ONE specialist music track (roles + gigs).

Data only — every load validates loudly. Fame/follower/reputation
STATE is A's env["fame"] (features/fame); these loaders never touch
an envelope. Tone rules as loader data: original names only (no real
platforms, brands or people), minors get parental-safety framing and
NO contracts (deals/management/adult gigs are 18+ flat).
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

PLATFORM_KINDS = ("text", "visual", "essay")
POST_KINDS = ("song_clip", "gig_photo", "behind_scenes", "hot_take",
              "quiet_update", "milestone_post", "apology_post",
              "tour_diary")
FAME_BANDS = ("unknown", "local", "known", "recognisable",
              "famous")


class FameDataError(ValueError):
    pass


def _load(name, validate):
    if name in _cache:
        return _cache[name]
    with open(os.path.join(DATA_DIR, "%s.json" % name),
              encoding="utf-8") as f:
        raw = json.load(f)
    validate(raw)
    _cache[name] = raw
    return raw


# --------------------------------------------------------------- platforms

def load_platforms(reload=False):
    if reload:
        _cache.pop("platforms", None)
    return _load("platforms", _validate_platforms)


def platforms():
    return load_platforms()["platforms"]


def platform(platform_id):
    for p in platforms():
        if p["platform_id"] == platform_id:
            return p
    return None


# ------------------------------------------------------------ post types

def load_post_types(reload=False):
    if reload:
        _cache.pop("post_types", None)
    return _load("post_types", _validate_post_types)


def post_types():
    return load_post_types()["post_types"]


def post_type(post_type_id):
    for p in post_types():
        if p["post_type_id"] == post_type_id:
            return p
    return None


def post_feed_text(post_type_id):
    row = post_type(post_type_id)
    return (row or {}).get("text")


# ------------------------------------------------------------ music track

def load_music_track(reload=False):
    if reload:
        _cache.pop("music_track", None)
    return _load("music_track", _validate_music_track)


def music_roles():
    return load_music_track()["roles"]


def music_role(role_id):
    for r in music_roles():
        if r["role_id"] == role_id:
            return r
    return None


def gigs():
    return load_music_track()["gigs"]


def gig(gig_id):
    for g in gigs():
        if g["gig_id"] == gig_id:
            return g
    return None


# -------------------------------------------------------------- validation

def _require_str(row, key, where):
    if not isinstance(row.get(key), str) or not row[key]:
        raise FameDataError("%s: missing %r" % (where, key))


def _require_band(row, key, where, lo=0):
    band = row.get(key)
    if (not isinstance(band, list) or len(band) != 2
            or not all(isinstance(x, int) for x in band)
            or band[0] < lo or band[0] > band[1]):
        raise FameDataError("%s: %s must be an int band [lo, hi]"
                            % (where, key))
    return band


_BANNED_NAMES = ("facebook", "instagram", "twitter", "tiktok",
                 "youtube", "spotify", "apple", "google", "snapchat",
                 "coca", "nike", "adidas", "mcdonald", "amazon")


def _check_original(text, where):
    low = text.lower()
    for banned in _BANNED_NAMES:
        if banned in low:
            raise FameDataError(
                "%s: %r borrows a real-world name (original names "
                "only)" % (where, text))


def _validate_platforms(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise FameDataError("platforms: schema_version must be 1")
    items = d.get("platforms")
    if not isinstance(items, list) or len(items) < 3:
        raise FameDataError("platforms: need at least 3")
    ids = set()
    for p in items:
        pid = p.get("platform_id")
        where = "platform %r" % pid
        if not isinstance(pid, str) or not pid:
            raise FameDataError("platform missing platform_id")
        if pid in ids:
            raise FameDataError("duplicate platform_id %r" % pid)
        ids.add(pid)
        _require_str(p, "label", where)
        _check_original(p["label"], where)
        if p.get("kind") not in PLATFORM_KINDS:
            raise FameDataError("%s: unknown kind" % where)
        # minors may open an account from 13 with parental-safety
        # framing (ruling 4); the loader floor is 13
        if not isinstance(p.get("min_age"), int) or p["min_age"] < 13:
            raise FameDataError("%s: min_age 13+" % where)
        _require_band(p, "reach_band", where, lo=1)
        stress = p.get("stress_per_post")
        if not isinstance(stress, int) or stress < 0:
            raise FameDataError("%s: stress_per_post >= 0" % where)
        fits = p.get("post_types")
        if not isinstance(fits, list) or not fits:
            raise FameDataError("%s: post_types" % where)
        for k in fits:
            if k not in POST_KINDS:
                raise FameDataError("%s: unknown post type %r"
                                    % (where, k))


def _validate_post_types(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise FameDataError("post_types: schema_version must be 1")
    items = d.get("post_types")
    if not isinstance(items, list) or len(items) < 6:
        raise FameDataError("post_types: need at least 6")
    ids = set()
    for p in items:
        ptid = p.get("post_type_id")
        where = "post type %r" % ptid
        if not isinstance(ptid, str) or not ptid:
            raise FameDataError("post type missing post_type_id")
        if ptid in ids:
            raise FameDataError("duplicate post_type_id %r" % ptid)
        ids.add(ptid)
        if ptid not in POST_KINDS:
            raise FameDataError("%s: not in the frozen POST_KINDS"
                                % where)
        _require_str(p, "label", where)
        _require_str(p, "text", where)
        fits = p.get("platform_fit")
        if not isinstance(fits, list) or not fits:
            raise FameDataError("%s: platform_fit" % where)
        hint = p.get("effects_hint") or {}
        if not isinstance(hint, dict):
            raise FameDataError("%s: effects_hint" % where)
        _require_band(hint, "fame_delta_band", where + " effects_hint",
                      lo=0)
        stress = hint.get("stress", 0)
        if not isinstance(stress, int) or stress < 0:
            raise FameDataError("%s: stress hint >= 0" % where)
    for kind in POST_KINDS:
        if kind not in ids:
            raise FameDataError("post type %r missing from the "
                                "catalogue" % kind)


def _validate_music_track(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise FameDataError("music_track: schema_version must be 1")
    roles = d.get("roles")
    if not isinstance(roles, list) or len(roles) < 5:
        raise FameDataError("music_track: need at least 5 roles")
    ids = set()
    prev_gigs = -1
    for r in roles:
        rid = r.get("role_id")
        where = "music role %r" % rid
        if not isinstance(rid, str) or not rid:
            raise FameDataError("music role missing role_id")
        if rid in ids:
            raise FameDataError("duplicate role_id %r" % rid)
        ids.add(rid)
        _require_str(r, "label", where)
        _check_original(r["label"], where)
        req = r.get("requires") or {}
        if not isinstance(req, dict):
            raise FameDataError("%s: requires" % where)
        skill = req.get("instrument_skill")
        gigs_played = req.get("gigs_played", 0)
        if skill is not None and (
                not isinstance(skill, int) or not 0 <= skill <= 100):
            raise FameDataError("%s: instrument_skill 0..100" % where)
        if not isinstance(gigs_played, int) or gigs_played < 0:
            raise FameDataError("%s: gigs_played >= 0" % where)
        # depth beyond reskinned promotions: every step above the
        # first needs a REAL completed prerequisite, monotonic
        if prev_gigs >= 0 and gigs_played <= prev_gigs:
            raise FameDataError(
                "%s: each role needs strictly more gigs_played "
                "than the last (progression is earned)" % where)
        prev_gigs = gigs_played
        _require_band(r, "wage_band_per_year", where, lo=0)
        if not isinstance(r.get("min_age"), int) or r["min_age"] < 13:
            raise FameDataError("%s: min_age 13+" % where)
    gigs_list = d.get("gigs")
    if not isinstance(gigs_list, list) or len(gigs_list) < 5:
        raise FameDataError("music_track: need at least 5 gigs")
    gids = set()
    for g in gigs_list:
        gid = g.get("gig_id")
        where = "gig %r" % gid
        if not isinstance(gid, str) or not gid:
            raise FameDataError("gig missing gig_id")
        if gid in gids:
            raise FameDataError("duplicate gig_id %r" % gid)
        gids.add(gid)
        _require_str(g, "label", where)
        _check_original(g["label"], where)
        band = _require_band(g, "pay_band", where, lo=0)
        min_age = g.get("min_age")
        # paid adult venues are 18+ flat (ruling 4); only small-sum
        # busking may start at 13, and never above pocket-money size
        if not isinstance(min_age, int) or min_age < 13:
            raise FameDataError("%s: min_age 13+" % where)
        if min_age < 18 and band[1] > 100:
            raise FameDataError(
                "%s: under-18 gigs are small sums only (<= $100)"
                % where)
        fame_band = g.get("fame_band")
        if fame_band is not None and fame_band not in FAME_BANDS:
            raise FameDataError("%s: unknown fame_band" % where)
