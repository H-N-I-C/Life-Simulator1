"""M8 legacy content data (Kimi C): life goals, achievements,
heirlooms.

Data only — every load validates loudly. Goal/achievement STATE and
evaluation is A's (features/legacy); heirlooms are MEANING on top of
A's M5 possession records (the flag is set via A's register_possession
seam, ruling 11). Check trees use ONLY the frozen v3 condition
vocabulary (ruling 8: A's four accessors are leaves C's trees call);
save-wide achievements name an A-side `eval` probe instead.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

TIERS = ("bronze", "silver", "gold")


class LegacyDataError(ValueError):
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


# --------------------------------------------------------------- accessors

def load_goals(reload=False):
    if reload:
        _cache.pop("goals", None)
    return _load("goals", _validate_goals)


def goals():
    return load_goals()["goals"]


def goal(goal_id):
    for g in goals():
        if g["goal_id"] == goal_id:
            return g
    return None


def load_achievements(reload=False):
    if reload:
        _cache.pop("achievements", None)
    return _load("achievements", _validate_achievements)


def achievements():
    return load_achievements()["achievements"]


def achievement(achievement_id):
    for a in achievements():
        if a["achievement_id"] == achievement_id:
            return a
    return None


def load_heirlooms(reload=False):
    if reload:
        _cache.pop("heirlooms", None)
    return _load("heirlooms", _validate_heirlooms)


def heirlooms():
    return load_heirlooms()["heirlooms"]


def heirloom(heirloom_id):
    for h in heirlooms():
        if h["heirloom_id"] == heirloom_id:
            return h
    return None


def exclusive_with(goal):
    return list(goal.get("exclusive_with") or [])


# -------------------------------------------------------------- validation

def _check_tree_kinds(node, what):
    """Every check tree must use only the frozen v3 condition kinds
    (ruling 8) — validated against the live registry."""
    from src.game.events import V3_CONDITION_KINDS
    if not isinstance(node, dict):
        raise LegacyDataError("%s: bad condition node" % what)
    for branch in ("all", "any"):
        if branch in node:
            sub = node.get(branch)
            if not isinstance(sub, list) or not sub:
                raise LegacyDataError(
                    "%s: %s needs a non-empty list" % (what, branch))
            for i, n in enumerate(sub):
                _check_tree_kinds(n, "%s[%s]" % (what, i))
    if "not" in node:
        _check_tree_kinds(node["not"], "%s.not" % what)
        return
    if "all" in node or "any" in node:
        return
    kind = node.get("kind")
    if kind not in V3_CONDITION_KINDS:
        raise LegacyDataError("%s: unknown condition kind %r"
                              % (what, kind))


def _require_str(d, key, what):
    if not isinstance(d.get(key), str) or not d[key]:
        raise LegacyDataError("%s: %s required" % (what, key))


def _validate_goals(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise LegacyDataError("goals: schema_version must be 1")
    items = d.get("goals")
    if not isinstance(items, list) or len(items) < 12:
        raise LegacyDataError("goals: need at least 12 goals")
    ids = set()
    for g in items:
        gid = g.get("goal_id")
        if not isinstance(gid, str) or not gid:
            raise LegacyDataError("goal missing goal_id: %r" % (g,))
        if gid in ids:
            raise LegacyDataError("duplicate goal_id %r" % gid)
        ids.add(gid)
        _require_str(g, "label", "goal %r" % gid)
        _require_str(g, "description", "goal %r" % gid)
        if not isinstance(g.get("min_age"), int) or g["min_age"] < 0:
            raise LegacyDataError("goal %r: min_age" % gid)
        exclusive = g.get("exclusive_with")
        if not isinstance(exclusive, list):
            raise LegacyDataError("goal %r: exclusive_with list" % gid)
        if "check" not in g:
            raise LegacyDataError("goal %r: check required" % gid)
        _check_tree_kinds(g["check"], "goal %r check" % gid)
        if g.get("journal") != "goal_lines":
            raise LegacyDataError("goal %r: journal must name "
                                  "goal_lines" % gid)
    for g in items:
        for other in g.get("exclusive_with") or []:
            if other not in ids:
                raise LegacyDataError(
                    "goal %r: exclusive_with names unknown goal %r"
                    % (g["goal_id"], other))


def _validate_achievements(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise LegacyDataError("achievements: schema_version must be 1")
    items = d.get("achievements")
    if not isinstance(items, list) or len(items) < 18:
        raise LegacyDataError("achievements: need at least 18")
    ids = set()
    tiers = set()
    for a in items:
        aid = a.get("achievement_id")
        if not isinstance(aid, str) or not aid:
            raise LegacyDataError("achievement missing id: %r" % (a,))
        if aid in ids:
            raise LegacyDataError("duplicate achievement_id %r" % aid)
        ids.add(aid)
        # A's evaluator consumes the frozen catalogue_id (Codex M8
        # #4): expose it and pin it to the achievement id
        if a.get("catalogue_id") != aid:
            raise LegacyDataError(
                "achievement %r: catalogue_id must equal "
                "achievement_id" % aid)
        _require_str(a, "label", "achievement %r" % aid)
        _require_str(a, "description", "achievement %r" % aid)
        if a.get("tier") not in TIERS:
            raise LegacyDataError("achievement %r: tier one of %s"
                                  % (aid, TIERS))
        tiers.add(a["tier"])
        eval_name = a.get("eval")
        check = a.get("check")
        if eval_name is None and check is None:
            raise LegacyDataError("achievement %r: eval or check"
                                  % aid)
        if eval_name is not None:
            if not isinstance(eval_name, str) \
                    or not eval_name.startswith("a:"):
                raise LegacyDataError(
                    "achievement %r: eval must be an a: probe name"
                    % aid)
        if check is not None:
            _check_tree_kinds(check, "achievement %r check" % aid)
        if a.get("journal") is not None:
            raise LegacyDataError("achievement %r: achievements are "
                                  "toast-only (journal must be null)"
                                  % aid)
    if tiers != set(TIERS):
        raise LegacyDataError("achievements: need every tier used")


def _validate_heirlooms(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise LegacyDataError("heirlooms: schema_version must be 1")
    items = d.get("heirlooms")
    if not isinstance(items, list) or len(items) < 6:
        raise LegacyDataError("heirlooms: need at least 6")
    ids = set()
    for h in items:
        hid = h.get("heirloom_id")
        if not isinstance(hid, str) or not hid:
            raise LegacyDataError("heirloom missing id: %r" % (h,))
        if hid in ids:
            raise LegacyDataError("duplicate heirloom_id %r" % hid)
        ids.add(hid)
        _require_str(h, "label", "heirloom %r" % hid)
        price = h.get("base_price")
        if not isinstance(price, int) or price <= 0:
            raise LegacyDataError("heirloom %r: base_price" % hid)
        # heirlooms appreciate in meaning: value drift stays A's
        # table, content pins zero depreciation
        if h.get("value_depreciation_per_year") != 0.0:
            raise LegacyDataError("heirloom %r: depreciation must be "
                                  "0.0 (meaning, not decay)" % hid)
        _require_str(h, "origin", "heirloom %r" % hid)
        story = h.get("story")
        if not isinstance(story, str) or len(story.split()) < 6:
            raise LegacyDataError("heirloom %r: story >= 6 words" % hid)
        if h.get("journal") != "heirloom_lines":
            raise LegacyDataError("heirloom %r: journal must name "
                                  "heirloom_lines" % hid)
        # ruling 11: every heirloom is an M5 possession row (the flag
        # rides the possession record through A's register_possession
        # seam and passes with inheritance)
        from src.game.content import assets as assets_content
        row = assets_content.possession(hid)
        if row is None:
            raise LegacyDataError(
                "heirloom %r: no M5 possession row with that id "
                "(ruling 11)" % hid)
        if row.get("base_price") != h["base_price"]:
            raise LegacyDataError(
                "heirloom %r: possession base_price %r != heirloom "
                "base_price %r" % (hid, row.get("base_price"),
                                   h["base_price"]))
        if row.get("category") != "collection":
            raise LegacyDataError(
                "heirloom %r: possessions row must be a collection"
                % hid)
