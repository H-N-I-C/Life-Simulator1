"""M6 projects content data (Kimi C): the project catalogue loader.

Data only — every load validates (content errors are loud, never
silent). Project/consequence STATE is A's `env["projects"]` /
`env["consequences"]` (features/projects); these loaders never touch
an envelope. A's engine reads this package directly
(state._catalogue_project), so the accessor names below are A-facing
contract as well as C's.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

FAMILIES = ("instrument", "writing", "training", "craft", "language")
HOURS_POOL = (1, 2, 4, 6, 10, 15)


class ProjectsDataError(ValueError):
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

def load_catalogue(reload=False):
    if reload:
        _cache.pop("projects", None)
    return _load("projects", _validate)


def families():
    return load_catalogue()["families"]


def family(name):
    return families().get(name)


def projects():
    return load_catalogue()["projects"]


def project(project_id):
    for p in projects():
        if p["project_id"] == project_id:
            return p
    return None


def hours_options(p):
    return list(p["hours_options"])


def outcome_ref(p):
    return "prj_out_%s" % p["project_id"]


def quote_price(p, country):
    """Tier-adjusted start price through the M5 accessor (the ONE
    price-variation rule, reused); free projects stay free."""
    if not p.get("base_price"):
        return 0
    from src.game.content import assets as assets_content
    return assets_content.quote(p["base_price"], country)


def trait_gate(p):
    return p.get("trait_gate")


def abandon_hook(p):
    return p.get("abandon_hook")


# -------------------------------------------------------------- validation

def _validate(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise ProjectsDataError("projects: schema_version must be 1")
    fams = d.get("families")
    if not isinstance(fams, dict) or set(fams) != set(FAMILIES):
        raise ProjectsDataError("projects: families must be exactly %s"
                                % sorted(FAMILIES))
    for name, f in fams.items():
        pph = (f or {}).get("points_per_hour")
        if not isinstance(pph, int) or pph <= 0:
            raise ProjectsDataError("projects: family %s needs a "
                                    "positive points_per_hour" % name)
    items = d.get("projects")
    if not isinstance(items, list) or not items:
        raise ProjectsDataError("projects: projects must be non-empty")
    ids = set()
    labels = set()
    per_family = {name: 0 for name in FAMILIES}
    free = 0
    cheap = 0
    for p in items:
        pid = p.get("project_id")
        if not isinstance(pid, str) or not pid:
            raise ProjectsDataError("project missing project_id: %r"
                                    % (p,))
        if pid in ids:
            raise ProjectsDataError("duplicate project_id %r" % pid)
        ids.add(pid)
        label = p.get("label")
        if not isinstance(label, str) or not label:
            raise ProjectsDataError("project %r: label required" % pid)
        if label in labels:
            raise ProjectsDataError("project %r: duplicate label %r"
                                    % (pid, label))
        labels.add(label)
        if p.get("family") not in FAMILIES:
            raise ProjectsDataError("project %r: unknown family" % pid)
        per_family[p["family"]] += 1
        required = p.get("required")
        if not isinstance(required, int) or required <= 0:
            raise ProjectsDataError("project %r: required positive int"
                                    % pid)
        options = p.get("hours_options")
        if (not isinstance(options, list) or not options
                or any(o not in HOURS_POOL for o in options)):
            raise ProjectsDataError("project %r: hours_options must be "
                                    "a non-empty subset of %s"
                                    % (pid, HOURS_POOL))
        price = p.get("base_price")
        if not isinstance(price, int) or price < 0:
            raise ProjectsDataError("project %r: base_price int >= 0"
                                    % pid)
        if price == 0:
            free += 1
        elif price < 150:
            cheap += 1
        min_age = p.get("min_age")
        if not isinstance(min_age, int) or min_age < 0:
            raise ProjectsDataError("project %r: min_age invalid" % pid)
        max_age = p.get("max_age")
        if max_age is not None and (not isinstance(max_age, int)
                                    or max_age < min_age):
            raise ProjectsDataError("project %r: max_age invalid" % pid)
        ref = p.get("outcome_ref")
        if ref != "prj_out_%s" % pid:
            raise ProjectsDataError(
                "project %r: outcome_ref must be the pinned "
                "prj_out_<project_id>" % pid)
        gate = p.get("trait_gate")
        if gate is not None:
            if not isinstance(gate, dict) \
                    or not isinstance(gate.get("any_of"), list) \
                    or not gate["any_of"] \
                    or not isinstance(gate.get("reason"), str):
                raise ProjectsDataError("project %r: trait_gate needs "
                                        "any_of + reason" % pid)
        # duration sanity at the middle advertised option: the engine
        # accrues hours*52/points_per_hour per year
        mid = sorted(options)[len(options) // 2]
        pph = fams[p["family"]]["points_per_hour"]
        years = required / (mid * 52.0 / pph)
        if not 0.5 <= years <= 6:
            raise ProjectsDataError(
                "project %r: middle-option duration %.1fy outside "
                "0.5..6 (required=%d, hours=%d, pph=%d)"
                % (pid, years, required, mid, pph))
        hook = p.get("abandon_hook")
        if hook is not None:
            if not isinstance(hook, dict):
                raise ProjectsDataError("project %r: bad abandon_hook"
                                        % pid)
            if not str(hook.get("source_key", "")).startswith(
                    "chain:prj:"):
                raise ProjectsDataError("project %r: abandon_hook "
                                        "source_key must start "
                                        "chain:prj:" % pid)
            if not isinstance(hook.get("due_age_offset"), int) \
                    or not 1 <= hook["due_age_offset"] <= 10:
                raise ProjectsDataError("project %r: hook "
                                        "due_age_offset 1..10" % pid)
            for key in ("effects", "journal_text"):
                if key not in hook:
                    raise ProjectsDataError("project %r: hook missing "
                                            "%s" % (pid, key))
            if len(str(hook["journal_text"]).split()) < 6:
                raise ProjectsDataError("project %r: hook journal_text "
                                        ">= 6 words" % pid)
    for name, n in per_family.items():
        if n < 3:
            raise ProjectsDataError("projects: need >= 3 per family, "
                                    "%s has %d" % (name, n))
    if free < 3:
        raise ProjectsDataError("projects: need >= 3 free projects")
    if free + cheap < 5:
        raise ProjectsDataError("projects: need >= 5 free or "
                                "pocket-money projects")
