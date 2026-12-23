"""M13 world calendar + economic cycle content (Kimi C).

Strict loaders for `start_years.json` and `conditions.json` (frozen
docs/collab/M13/03-freeze.md item 16). Every loader validates its file
loudly (WorldDataError) and caches the parsed doc. This package is pure
content: it never touches env, RNG or the running game.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_PCT_KEYS = ("salary_pct", "home_price_pct", "rent_pct",
             "business_demand_pct", "market_drift_pct")
_KIND_TO_PCT = {"salary": "salary_pct", "home": "home_price_pct",
                "rent": "rent_pct"}
STATES = ("boom", "steady", "downturn", "recovery")


class WorldDataError(Exception):
    """Loud content failure, mirroring AssetsDataError."""


_cache = {}


def _load(name, validate):
    if name in _cache:
        return _cache[name]
    path = os.path.join(DATA_DIR, "%s.json" % name)
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    validate(doc)
    _cache[name] = doc
    return doc


def _clear_cache():
    _cache.clear()


# ------------------------------------------------------------- start years

def load_start_years(reload=False):
    if reload:
        _cache.pop("start_years", None)
    return _load("start_years", _validate_start_years)


def _validate_start_years(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise WorldDataError("start_years: schema_version must be 1")
    if not isinstance(d.get("default"), int) or isinstance(
            d["default"], bool):
        raise WorldDataError("start_years: default must be an int year")
    years = d.get("years")
    if not isinstance(years, list) or not years:
        raise WorldDataError("start_years: years must be a non-empty list")
    seen = set()
    for y in years:
        if not isinstance(y, dict):
            raise WorldDataError("start_years: year entry must be an object")
        year = y.get("year")
        if not isinstance(year, int) or isinstance(year, bool) \
                or year < 1800 or year > 2300:
            raise WorldDataError(
                "start_years: year must be an int in 1800..2300: %r"
                % (year,))
        if year in seen:
            raise WorldDataError("start_years: duplicate year %r" % (year,))
        seen.add(year)
        if not isinstance(y.get("label"), str) or not y["label"]:
            raise WorldDataError("start_years: year %r needs a label"
                                 % (year,))
    if d["default"] not in seen:
        raise WorldDataError("start_years: default %r not in years"
                             % (d["default"],))


def start_year_choices():
    """[{year, label}] for B's creator select and A's validation."""
    return [dict(y) for y in load_start_years()["years"]]


def default_start_year():
    return load_start_years()["default"]


def start_year_allowed(year):
    return any(y["year"] == year for y in load_start_years()["years"])


# ------------------------------------------------------------- conditions

def load_conditions(reload=False):
    if reload:
        _cache.pop("conditions", None)
    return _load("conditions", _validate_conditions)


def _validate_conditions(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise WorldDataError("conditions: schema_version must be 1")
    states = d.get("states")
    if not isinstance(states, dict) or set(states) != set(STATES):
        raise WorldDataError(
            "conditions: states must be exactly %s" % (sorted(STATES),))
    for name, s in states.items():
        what = "state %r" % name
        if not isinstance(s, dict):
            raise WorldDataError("conditions: %s must be an object" % what)
        if not isinstance(s.get("label"), str) or not s["label"]:
            raise WorldDataError("conditions: %s needs a label" % what)
        for key in _PCT_KEYS:
            v = s.get(key)
            if not isinstance(v, int) or isinstance(v, bool) \
                    or not 80 <= v <= 125:
                raise WorldDataError(
                    "conditions: %s.%s must be an int in 80..125: %r"
                    % (what, key, v))
        if name == "steady" and any(s[k] != 100 for k in _PCT_KEYS):
            raise WorldDataError("conditions: steady must be 100 throughout")
        if not isinstance(s.get("reason_line"), str) or not s["reason_line"]:
            raise WorldDataError("conditions: %s needs a reason_line"
                                 % what)
        notes = s.get("notes")
        if not isinstance(notes, dict):
            raise WorldDataError("conditions: %s needs notes" % what)
        for kind in ("home", "rent", "salary"):
            if not isinstance(notes.get(kind), str) or not notes[kind]:
                raise WorldDataError(
                    "conditions: %s.notes.%s must be a non-empty str"
                    % (what, kind))
        lo, hi = s.get("min_years"), s.get("max_years")
        if not isinstance(lo, int) or not isinstance(hi, int) \
                or isinstance(lo, bool) or isinstance(hi, bool) \
                or lo < 1 or hi < lo:
            raise WorldDataError(
                "conditions: %s needs 1 <= min_years <= max_years"
                % what)
        nxt = s.get("next")
        if not isinstance(nxt, dict) or not nxt:
            raise WorldDataError("conditions: %s needs next weights" % what)
        for target, w in nxt.items():
            if target not in STATES:
                raise WorldDataError(
                    "conditions: %s.next has unknown state %r"
                    % (what, target))
            if not isinstance(w, int) or isinstance(w, bool) or w < 1:
                raise WorldDataError(
                    "conditions: %s.next[%r] must be an int >= 1"
                    % (what, target))


def conditions():
    return load_conditions()["states"]


def condition(state):
    if state not in STATES:
        raise WorldDataError("unknown world state %r" % (state,))
    return dict(load_conditions()["states"][state])


def price_pct(state, kind):
    """Snapshot percentage for kind in home|rent|salary (100 = neutral)."""
    if kind not in _KIND_TO_PCT:
        raise WorldDataError("unknown price kind %r" % (kind,))
    return condition(state)[_KIND_TO_PCT[kind]]


def reason_line(state):
    return condition(state)["reason_line"]


def price_note(state, kind):
    """Verbatim reason text for kind in home|rent|salary, formatted with
    the state's percentage. None for steady (callers hide it)."""
    if kind not in _KIND_TO_PCT:
        raise WorldDataError("unknown price kind %r" % (kind,))
    if state == "steady":
        return None
    c = condition(state)
    return c["notes"][kind].format(pct=c[_KIND_TO_PCT[kind]],
                                   state=c["label"])
