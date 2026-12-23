"""M13 world state: ensure/migrate, clock, snapshot, views, prices.

Everything operates on the plain env dict; nothing here touches the
gameplay RNG, the ledger or any other feature's state. See errors.py
for the state shape and freeze docs for the contracts.
"""

import hashlib
from copy import deepcopy

from src.game.features.world.errors import WorldDataError

SCHEMA_VERSION = 1
_PCT_KEYS = ("salary_pct", "home_price_pct", "rent_pct",
             "business_demand_pct", "market_drift_pct")
_KIND_TO_PCT = {"salary": "salary_pct", "home": "home_price_pct",
                "rent": "rent_pct"}
_NOTE_KEYS = ("home", "rent", "salary")
_HISTORY_MAX = 40
_EFFECT_LABELS = (
    ("salary_pct", "New salaries"),
    ("home_price_pct", "Home prices"),
    ("rent_pct", "Rents"),
    ("business_demand_pct", "Business demand"),
    ("market_drift_pct", "Investment growth"),
)


def _effect_sentences(effects):
    """Amendment 1: the view sends history effects as finished
    sentences (100 is skipped; drift reads 'Investment growth ...').
    The stored rows keep the raw ints — only the projection formats."""
    sentences = []
    for key, label in _EFFECT_LABELS:
        pct = effects.get(key)
        if not isinstance(pct, int) or isinstance(pct, bool) \
                or pct == 100:
            continue
        diff = abs(pct - 100)
        direction = "higher" if pct > 100 else "lower"
        sentences.append(f"{label} {diff}% {direction}")
    return sentences


def _det_hash(*parts):
    digest = hashlib.sha256(
        "\x1f".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(digest[:8], "big")


# ------------------------------------------------------------- content

def _load_conditions(conditions=None):
    if conditions is not None:
        _validate_conditions(conditions)
        return conditions
    try:
        from src.game.content.world import load_conditions
    except ImportError as e:
        raise WorldDataError(
            "world content is not installed yet") from e
    data = load_conditions()
    _validate_conditions(data)
    return data


def _load_start_years(start_years=None):
    if start_years is not None:
        _validate_start_years(start_years)
        return start_years
    try:
        from src.game.content.world import load_start_years
    except ImportError as e:
        raise WorldDataError(
            "world content is not installed yet") from e
    data = load_start_years()
    _validate_start_years(data)
    return data


def _check(cond, message):
    if not cond:
        raise WorldDataError(message)


def _pct(value, what):
    _check(isinstance(value, int) and not isinstance(value, bool)
           and 80 <= value <= 125, f"{what} must be an int in 80..125")
    return value


def _validate_conditions(data):
    _check(isinstance(data, dict), "conditions must be an object")
    _check(data.get("schema_version") == 1,
           "conditions schema_version must be 1")
    states = data.get("states")
    _check(isinstance(states, dict) and states,
           "conditions.states must be a non-empty object")
    for name, row in states.items():
        _check(isinstance(name, str) and name, "state names must be strings")
        _check(isinstance(row, dict), f"state {name} must be an object")
        for key in _PCT_KEYS:
            _pct(row.get(key), f"{name}.{key}")
        if name == "steady":
            for key in _PCT_KEYS:
                _check(row[key] == 100,
                       f"steady.{key} must be 100 throughout")
        _check(isinstance(row.get("label"), str) and row["label"],
               f"{name}.label must be a non-empty string")
        _check(isinstance(row.get("reason_line"), str) and row["reason_line"],
               f"{name}.reason_line must be a non-empty string")
        notes = row.get("notes")
        _check(isinstance(notes, dict), f"{name}.notes must be an object")
        for key in _NOTE_KEYS:
            _check(isinstance(notes.get(key), str) and notes[key],
                   f"{name}.notes.{key} must be a non-empty string")
        _check(isinstance(row.get("min_years"), int)
               and not isinstance(row["min_years"], bool)
               and row["min_years"] >= 1,
               f"{name}.min_years must be an int >= 1")
        _check(isinstance(row.get("max_years"), int)
               and not isinstance(row["max_years"], bool)
               and row["max_years"] >= row["min_years"],
               f"{name}.max_years must be an int >= min_years")
        nxt = row.get("next")
        _check(isinstance(nxt, dict) and nxt, f"{name}.next must be non-empty")
        for target, weight in nxt.items():
            _check(target in states, f"{name}.next names unknown {target}")
            _check(isinstance(weight, int)
                   and not isinstance(weight, bool) and weight >= 1,
                   f"{name}.next.{target} weight must be an int >= 1")
    _check("steady" in states, "conditions must define the steady state")
    return data


def _validate_start_years(data):
    _check(isinstance(data, dict), "start_years must be an object")
    _check(data.get("schema_version") == 1,
           "start_years schema_version must be 1")
    years = data.get("years")
    _check(isinstance(years, list) and years,
           "start_years.years must be a non-empty list")
    seen = set()
    for entry in years:
        _check(isinstance(entry, dict), "start_years entries must be objects")
        year = entry.get("year")
        _check(isinstance(year, int) and not isinstance(year, bool),
               "start_years.year must be an int")
        _check(year not in seen, f"duplicate start year {year}")
        seen.add(year)
        _check(isinstance(entry.get("label"), str) and entry["label"],
               "start_years.label must be a non-empty string")
    _check(isinstance(data.get("default"), int)
           and not isinstance(data["default"], bool)
           and data["default"] in seen,
           "start_years.default must be one of the listed years")
    return data


# ------------------------------------------------------------- ensure

def _basis(env, salt=""):
    # Same seed must give the same economy history (spec check 5): the
    # basis follows the creation fingerprint like new_market_state in
    # business/state.py, with game_id only as the fallback for bare
    # envelope dicts without a creation block. Callers that create
    # UNSDED games pass a per-game salt (the game_id), because their
    # fingerprint is profile-only and would otherwise replay one
    # economy for every identical profile.
    fp = ""
    if isinstance(env, dict):
        fp = (env.get("creation") or {}).get("fingerprint") or ""
        if not fp:
            fp = env.get("game_id") or ""
    return hashlib.sha256(
        f"world:{fp}:{salt}".encode()).hexdigest()


def _row_snapshot(year, state, row):
    snap = {"year": year, "state": state, "label": row["label"],
            "reason_line": row["reason_line"]}
    for key in _PCT_KEYS:
        snap[key] = row[key]
    return snap


def _default_world(env, start_year, age, steady_row, basis_salt=""):
    year = start_year + max(0, int(age or 0))
    return {"schema_version": SCHEMA_VERSION, "start_year": start_year,
            "year": year, "basis": _basis(env, basis_salt),
            "state": "steady",
            "state_since": year,
            "snapshot": _row_snapshot(year, "steady", steady_row),
            "history": [], "last_advance": None}


def ensure_world(env, *, conditions=None, start_years=None, age=None,
                 start_year=None, basis_salt=""):
    """Create or migrate env['world'] once; idempotent; validates shape.

    Migration of a save with no world yet (ruling 9): default start year
    plus the player's current age, state steady, empty history — never
    invented past events. ``basis_salt`` is for creation-time callers:
    unseeded games salt the basis with their game_id so identical
    profiles do not replay one shared economy.
    """
    _check(isinstance(env, dict), "env must be a dict")
    conds = _load_conditions(conditions)
    existing = env.get("world")
    if existing is None:
        years = _load_start_years(start_years)
        if start_year is None:
            start_year = years["default"]
        _check(isinstance(start_year, int)
               and not isinstance(start_year, bool),
               "start_year must be an int")
        _check(any(e["year"] == start_year for e in years["years"]),
               "start_year must come from the creator list")
        env["world"] = _default_world(env, start_year, age,
                                      conds["states"]["steady"],
                                      basis_salt)
        return env["world"]
    _check(isinstance(existing, dict), "env['world'] must be an object")
    _check(existing.get("schema_version") == SCHEMA_VERSION,
           "unsupported world schema_version")
    _check(isinstance(existing.get("start_year"), int),
           "world.start_year must be an int")
    _check(isinstance(existing.get("year"), int)
           and existing["year"] >= existing["start_year"],
           "world.year must be an int >= start_year")
    _check(isinstance(existing.get("basis"), str) and existing["basis"],
           "world.basis must be a non-empty string")
    _check(existing.get("state") in conds["states"],
           "world.state must be a known condition state")
    _check(isinstance(existing.get("state_since"), int),
           "world.state_since must be an int")
    history = existing.get("history")
    _check(isinstance(history, list),
           "world.history must be a list")
    snap = existing.get("snapshot")
    _check(isinstance(snap, dict)
           and snap.get("year") == existing["year"]
           and snap.get("state") == existing["state"],
           "world.snapshot must match year/state")
    for key in ("label", "reason_line") + _PCT_KEYS:
        _check(key in snap, f"world.snapshot missing {key}")
    existing.setdefault("last_advance", None)
    return existing


# ------------------------------------------------------------- clock

def _pick_next(conds, basis, state, state_since, year):
    row = conds["states"][state]
    elapsed = year - state_since
    if elapsed < row["min_years"]:
        return state
    options = [(s, w) for s, w in row["next"].items() if s != state]
    if elapsed >= row["max_years"] or not options:
        if not options:
            return state
    else:
        options = list(row["next"].items())
    total = sum(w for _, w in options)
    roll = _det_hash(basis, "world_state", year) % total
    for name, weight in options:
        if roll < weight:
            return name
        roll -= weight
    return options[-1][0]


def advance_year(env, occurrence, *, conditions=None):
    """+1 year, next state, new snapshot, history row on state change.

    Same occurrence twice is a no-op (occurrence = the year's turn_id, so
    a resumed year never advances the clock twice). Deterministic: the
    transition is drawn from the save's own basis, never the gameplay RNG.
    """
    _check(isinstance(occurrence, str) and occurrence,
           "occurrence must be a non-empty string (the turn_id)")
    conds = _load_conditions(conditions)
    w = ensure_world(env, conditions=conds)
    if w.get("last_advance") == occurrence:
        return world_snapshot(env)
    w["year"] += 1
    nxt = _pick_next(conds, w["basis"], w["state"], w["state_since"],
                      w["year"])
    if nxt != w["state"]:
        row = conds["states"][nxt]
        w["history"].append({
            "year": w["year"], "kind": "economy",
            "title": row["label"], "line": row["reason_line"],
            "effects": {key: row[key] for key in _PCT_KEYS}})
        w["state"] = nxt
        w["state_since"] = w["year"]
    w["snapshot"] = _row_snapshot(w["year"], w["state"],
                                  conds["states"][w["state"]])
    w["last_advance"] = occurrence
    return world_snapshot(env)


# ------------------------------------------------------------- reads

def world_snapshot(env):
    """The one condition snapshot every consumer reads (ints, 100 neutral).

    Never writes, never draws RNG.
    """
    w = env.get("world")
    _check(isinstance(w, dict), "env has no world state")
    snap = w.get("snapshot")
    _check(isinstance(snap, dict), "world.snapshot missing")
    return dict(snap)


def world_view(env):
    """state.world projection: newest-first history, capped at 40.

    History rows are display-ready: kind is the word 'Economy' and
    effects is a list of finished sentences (Amendment 1)."""
    w = env.get("world")
    _check(isinstance(w, dict), "env has no world state")
    snap = world_snapshot(env)
    history = []
    for row in reversed(w.get("history", [])):
        display = dict(row)
        display["kind"] = "Economy"
        display["effects"] = _effect_sentences(row.get("effects") or {})
        history.append(display)
    return {"year": snap["year"], "state": snap["state"],
            "label": snap["label"], "reason_line": snap["reason_line"],
            "history": history[:_HISTORY_MAX]}


def birth_year(env, person):
    """Derived: year - age, for every person. Never stored twice."""
    w = env.get("world")
    _check(isinstance(w, dict) and isinstance(w.get("year"), int),
           "env has no world clock")
    if isinstance(person, dict):
        age = person.get("age")
    else:
        age = getattr(person, "age", None)
    _check(isinstance(age, int) and not isinstance(age, bool),
           "person age must be an int")
    return w["year"] - age


def matches_state(env, states):
    """Read-only v3 condition-leaf body for C's world_state leaf:
    absent world -> False; never writes."""
    if not isinstance(env, dict):
        return False
    w = env.get("world")
    if not isinstance(w, dict):
        return False
    return w.get("state") in set(states or ())


# ------------------------------------------------------------- prices

def offer_price(env, quoted, kind):
    """The only new-quote authority (freeze 2): the price the call site
    produces TODAY scaled by the snapshot pct. Steady changes nothing;
    city factors stay exactly as each site computes them."""
    _check(isinstance(quoted, int) and not isinstance(quoted, bool)
           and quoted >= 0, "quoted must be a non-negative int")
    pct_key = _KIND_TO_PCT.get(kind)
    _check(pct_key is not None, f"unknown offer kind: {kind!r}")
    snap = world_snapshot(env)
    return round(quoted * snap[pct_key] / 100)


def price_note(env, kind, *, conditions=None):
    """Reason text for a quoted price (freeze 4): None when the pct is
    100; otherwise the state's notes[kind], FORMATTED through C's
    content formatter (pct/state substitution), verbatim for B to
    render."""
    _check(kind in _NOTE_KEYS, f"unknown note kind: {kind!r}")
    snap = world_snapshot(env)
    if snap[_KIND_TO_PCT[kind]] == 100:
        return None
    if conditions is None:
        # C's formatter is the single source for the substitution
        from src.game.content.world import price_note as _format_note
        return _format_note(snap["state"], kind)
    row = conditions["states"][snap["state"]]
    return row["notes"][kind].format(
        pct=row[_KIND_TO_PCT[kind]], state=row["label"])


def clone_world(env):
    """Deep-copy helper for the undo seam: the whole world state must
    survive a pickle round-trip unchanged (verified by tests)."""
    return deepcopy(env.get("world"))
