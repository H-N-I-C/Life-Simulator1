"""M7 envelopes (A-owned, FROZEN §2). Three additive versioned dicts;
validated, undo/replay-safe. Pets are ENVELOPE entities (NPC-like per
the kickoff), never graph people. `state.trip` is struck (ruling 6) —
no trip state anywhere.
"""

SCHEMA_VERSION = 1
PET_STATUSES = ("healthy", "getting_on", "newly_adopted", "deceased")
LICENCE_STAGES = ("none", "learner", "full")


def new_places_state():
    return {"schema_version": SCHEMA_VERSION,
            "residence": None,       # {city_id, since_turn} | null
            "move_history": []}


def new_pets_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {}}


def new_licences_state():
    return {"schema_version": SCHEMA_VERSION, "entries": {}}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure_places(env):
    pl = env.get("places")
    if pl is None:
        pl = new_places_state()
        env["places"] = pl
    _validate_places(pl)
    _normalize_history_owners(env, pl)
    return pl


def _normalize_history_owners(env, pl):
    """Codex re-review R2: owner-less legacy move_history rows are
    NORMALIZED at load (ensure) — assigned to the CURRENT player, so
    after a succession they belong to the predecessor and never act
    as a wildcard for the heir (the M7 licences pattern)."""
    player = env.get("player")
    if player is None:
        return
    for row in pl.get("move_history") or []:
        if isinstance(row, dict) and not row.get("owner_id"):
            row["owner_id"] = player.person_id


def ensure_pets(env):
    ps = env.get("pets")
    if ps is None:
        ps = new_pets_state()
        env["pets"] = ps
    _validate_pets(ps)
    return ps


def ensure_licences(env):
    lc = env.get("licences")
    if lc is None:
        lc = new_licences_state()
        env["licences"] = lc
    _validate_licences(lc)
    _normalize_legacies(env, lc)
    return lc


def _normalize_legacies(env, lc):
    """Codex re-review R1: owner-less legacy records are NORMALIZED at
    load (ensure) — assigned to the CURRENT player and re-keyed to the
    composite owner:licence shape, keeping stage/counters. A missing
    owner is NEVER a wildcard: an underage heir must never inherit a
    licence the deceased happened to hold."""
    player = env.get("player")
    if player is None:
        return
    for key in list(lc["entries"]):
        entry = lc["entries"][key]
        if entry.get("owner_id"):
            continue
        entry["owner_id"] = player.person_id
        new_key = f"{player.person_id}:{entry['licence_id']}"
        if new_key != key:
            if new_key in lc["entries"]:
                # a scoped record already exists: it wins, the legacy
                # duplicate is dropped
                del lc["entries"][key]
            else:
                lc["entries"][new_key] = lc["entries"].pop(key)


def _validate_places(pl):
    if not isinstance(pl, dict) \
            or pl.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(pl.get("move_history"), list):
        raise ValueError("places envelope has an invalid shape")
    res = pl.get("residence")
    if res is not None and (
            not isinstance(res, dict)
            or not isinstance(res.get("city_id"), str)):
        raise ValueError("places.residence shape")


def _validate_pets(ps):
    if not isinstance(ps, dict) \
            or ps.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(ps.get("next_num"), int) \
            or not isinstance(ps.get("entries"), dict):
        raise ValueError("pets envelope has an invalid shape")
    for pid, e in ps["entries"].items():
        if not isinstance(e, dict) or e.get("pet_id") != pid:
            raise ValueError("pets.entries record")
        if e.get("status") not in ("alive", "deceased"):
            raise ValueError("pet status")
        for field in ("age_years", "lifespan_years"):
            if not isinstance(e.get(field), int):
                raise ValueError(f"pet {field}")


def _validate_licences(lc):
    if not isinstance(lc, dict) \
            or lc.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(lc.get("entries"), dict):
        raise ValueError("licences envelope has an invalid shape")
    for lid, e in lc["entries"].items():
        if not isinstance(e, dict) or not isinstance(
                e.get("licence_id"), str):
            raise ValueError("licences.entries record")
        if e.get("stage") not in LICENCE_STAGES:
            raise ValueError("licence stage")


# -- C's catalogue accessors (defensive: C's package may be absent) ----

def _content():
    try:
        from src.game.content import places as content
        return content
    except Exception:
        return None


def catalogue_city(city_id):
    content = _content()
    if content is None or not isinstance(city_id, str):
        return None
    try:
        return content.city(city_id)
    except Exception:
        return None


def cities():
    content = _content()
    if content is None:
        return []
    try:
        return list(content.cities())
    except Exception:
        return []


def creator_country_city(env):
    """The deterministic first city of the creator's country (C's
    loader guarantees >= 1); None when the catalogue is absent."""
    country = env.get("country")
    for city in cities():
        if city.get("country") == country:
            return city
    return None


def resolve_residence(env):
    """Migration/backfill seam (FROZEN §8): a null residence resolves
    LAZILY to the creator country's first city — derived from the
    existing creation record, nothing invented."""
    pl = ensure_places(env)
    if pl["residence"] is None:
        city = creator_country_city(env)
        if city is not None:
            pl["residence"] = {"city_id": city["city_id"],
                               "since_turn": "t_000000"}
    return pl["residence"]
