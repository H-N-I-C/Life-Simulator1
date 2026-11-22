"""M7 places content data (Kimi C): cities, pets, licences, holidays,
venues, move costs.

Data only — every load validates loudly. Residence/pet/licence STATE
is A's env["places"]/env["pets"]/env["licences"] (features/places);
these loaders never touch an envelope. A's engine reads this package
(state._catalogue_* seams), so accessor names are A-facing contract.
Price variation is ONLY the M5 tier multiplier (ruling 1) — no
exchange rates.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

TIERS = ("high", "medium", "low")
# ruling (Claude): job_tags are the careers role PATH names verbatim
# (A's visa check matches role["path"] against a city's tags)
JOB_TAGS = ("office", "healthcare", "electrical")
VISAS = ("none", "job_offer", "family")
PET_KINDS = ("dog", "cat", "small", "bird")


class PlacesDataError(ValueError):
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

def load_cities(reload=False):
    if reload:
        _cache.pop("cities", None)
    return _load("cities", _validate_cities)


def cities():
    return load_cities()["cities"]


def city(city_id):
    for c in cities():
        if c["city_id"] == city_id:
            return c
    return None


def load_moving(reload=False):
    if reload:
        _cache.pop("moving", None)
    return _load("moving", _validate_moving)


def load_pets(reload=False):
    if reload:
        _cache.pop("pets", None)
    return _load("pets", _validate_pets)


def species(species_id=None):
    """A-facing dual accessor: `species()` returns the full list;
    `species(species_id)` returns one record or None (A's engine
    calls the lookup form)."""
    items = load_pets()["species"]
    if species_id is None:
        return items
    for s in items:
        if s["species_id"] == species_id:
            return s
    return None


def pet_species(species_id):
    return species(species_id)


def care_options():
    return dict(load_pets()["care_options"])


def care_labels():
    return dict(load_pets().get("care_labels") or {})


def load_licences(reload=False):
    if reload:
        _cache.pop("licences", None)
    return _load("licences", _validate_licences)


def licences():
    return load_licences()["licences"]


def licence(licence_id):
    for l in licences():
        if l["licence_id"] == licence_id:
            return l
    return None


def load_holidays(reload=False):
    if reload:
        _cache.pop("holidays", None)
    return _load("holidays", _validate_holidays)


def packages():
    return load_holidays()["packages"]


def package(package_id):
    for p in packages():
        if p["package_id"] == package_id:
            return p
    return None


def load_venues(reload=False):
    if reload:
        _cache.pop("venues", None)
    return _load("venues", _validate_venues)


def venues():
    return load_venues()["venues"]


def venue(venue_id):
    for v in venues():
        if v["venue_id"] == venue_id:
            return v
    return None


def quote(base_price, country):
    """The ONE price-variation rule (M5 tier multiplier, ruling 1);
    free things (cover 0, fee 0) stay free."""
    if not base_price:
        return 0
    from src.game.content import assets as assets_content
    return assets_content.quote(base_price, country)


# -------------------------------------------------------------- validation

def _require_str(d, key, what):
    if not isinstance(d.get(key), str) or not d[key]:
        raise PlacesDataError("%s: %s required" % (what, key))


def _validate_cities(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("cities: schema_version must be 1")
    items = d.get("cities")
    if not isinstance(items, list) or len(items) < 10:
        raise PlacesDataError("cities: need at least 10 cities")
    ids = set()
    labels = set()
    countries = set()
    tiers = set()
    from src.game.content import assets as assets_content
    for c in items:
        cid = c.get("city_id")
        if not isinstance(cid, str) or not cid:
            raise PlacesDataError("city missing city_id: %r" % (c,))
        if cid in ids:
            raise PlacesDataError("duplicate city_id %r" % cid)
        ids.add(cid)
        _require_str(c, "label", "city %r" % cid)
        if c["label"] in labels:
            raise PlacesDataError("city %r: duplicate label" % cid)
        labels.add(c["label"])
        _require_str(c, "country", "city %r" % cid)
        countries.add(c["country"])
        if c.get("tier") not in TIERS:
            raise PlacesDataError("city %r: bad tier" % cid)
        tiers.add(c["tier"])
        # ruling 1 + A §1: the city tier must MATCH its country's M5
        # tier — no invented economics
        actual = assets_content.tier_for_country(c["country"])
        if actual != c["tier"]:
            raise PlacesDataError(
                "city %r: tier %r does not match country %r (M5 tier "
                "%r)" % (cid, c["tier"], c["country"], actual))
        mult = c.get("living_cost_multiplier")
        if not isinstance(mult, (int, float)) \
                or not 0.5 <= mult <= 1.5:
            raise PlacesDataError("city %r: living multiplier 0.5-1.5"
                                  % cid)
        tags = c.get("job_tags")
        if not isinstance(tags, list) or not tags or any(
                t not in JOB_TAGS for t in tags):
            raise PlacesDataError("city %r: job_tags must be a "
                                  "non-empty subset of %s"
                                  % (cid, sorted(JOB_TAGS)))
        req = c.get("move_requirements") or {}
        cash = req.get("min_cash")
        if not isinstance(cash, int) or cash < 0:
            raise PlacesDataError("city %r: min_cash int >= 0" % cid)
        if req.get("visa") not in VISAS:
            raise PlacesDataError("city %r: visa one of %s"
                                  % (cid, sorted(VISAS)))
        if not isinstance(c.get("nightlife"), bool):
            raise PlacesDataError("city %r: nightlife bool" % cid)
    # ruling: job_tags must be the careers role PATH names verbatim —
    # cross-check against the live careers data, not just the frozen
    # vocab, so a careers addition cannot drift silently
    import json as _json
    _base = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))  # src/game
    with open(os.path.join(_base, "content", "careers",
                           "careers.json"),
              encoding="utf-8") as _f:
        _careers = _json.load(_f)
    _paths = {r.get("path") for r in _careers.get("roles", [])}
    for c in items:
        for t in c["job_tags"]:
            if t not in _paths:
                raise PlacesDataError(
                    "city %r: job_tag %r is not a careers path (%s)"
                    % (c["city_id"], t, sorted(_paths)))
    if tiers != set(TIERS):
        raise PlacesDataError("cities: need cities in every tier")
    if len(countries) < 6:
        raise PlacesDataError("cities: need at least 6 countries")
    # A §8: the creator country's residence line must resolve lazily —
    # guarantee >=1 city per creator country (Australia pinned by the
    # game's default creator)
    if not any(c["country"] == "Australia" for c in items):
        raise PlacesDataError("cities: creator country (Australia) "
                              "needs at least one city")


def _validate_moving(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("moving: schema_version must be 1")
    for key in ("same_country", "abroad"):
        block = d.get(key)
        if not isinstance(block, dict):
            raise PlacesDataError("moving: %s block required" % key)
        base = block.get("base")
        if not isinstance(base, int) or base <= 0:
            raise PlacesDataError("moving.%s: base positive int" % key)
    per = d["abroad"].get("per_family_member")
    if not isinstance(per, int) or per < 0:
        raise PlacesDataError("moving.abroad: per_family_member int")


def _validate_pets(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("pets: schema_version must be 1")
    care = d.get("care_options")
    if not isinstance(care, dict) or not care:
        raise PlacesDataError("pets: care_options required")
    for kind, price in care.items():
        if not isinstance(price, int) or price <= 0:
            raise PlacesDataError("pets: care option %r price" % kind)
    labels = d.get("care_labels") or {}
    if set(labels) != set(care):
        raise PlacesDataError("pets: care_labels must cover exactly "
                              "the care_options kinds")
    for text in labels.values():
        if "_" in text or not isinstance(text, str) or not text:
            raise PlacesDataError("pets: care label must be human "
                                  "text, no raw ids")
    items = d.get("species")
    if not isinstance(items, list) or len(items) < 6:
        raise PlacesDataError("pets: need at least 6 species")
    ids = set()
    free = 0
    for s in items:
        sid = s.get("species_id")
        if not isinstance(sid, str) or not sid:
            raise PlacesDataError("pet missing species_id: %r" % (s,))
        if sid in ids:
            raise PlacesDataError("duplicate species_id %r" % sid)
        ids.add(sid)
        _require_str(s, "label", "pet %r" % sid)
        if s.get("species") not in PET_KINDS:
            raise PlacesDataError("pet %r: bad species kind" % sid)
        fee = s.get("adoption_fee")
        if not isinstance(fee, int) or fee < 0:
            raise PlacesDataError("pet %r: adoption_fee int >= 0" % sid)
        if fee == 0:
            free += 1
        cost = s.get("care_cost_per_year")
        if not isinstance(cost, int) or cost <= 0:
            raise PlacesDataError("pet %r: care cost positive int"
                                  % sid)
        band = s.get("lifespan_years")
        if (not isinstance(band, list) or len(band) != 2
                or not all(isinstance(x, int) and x > 0 for x in band)
                or band[0] >= band[1]):
            raise PlacesDataError("pet %r: lifespan band [lo, hi)"
                                  % sid)
        happy = s.get("happiness_per_year")
        if not isinstance(happy, int) or happy <= 0:
            raise PlacesDataError("pet %r: happiness positive" % sid)
        if not isinstance(s.get("min_age"), int) or s["min_age"] < 0:
            raise PlacesDataError("pet %r: min_age" % sid)
        if s.get("housing_gate") not in (None, "no_rental_ban"):
            raise PlacesDataError("pet %r: bad housing_gate" % sid)
    if free < 2:
        raise PlacesDataError("pets: need at least 2 free adoptions")


def _validate_licences(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("licences: schema_version must be 1")
    items = d.get("licences")
    if not isinstance(items, list) or not items:
        raise PlacesDataError("licences: licences required")
    ids = set()
    for l in items:
        lid = l.get("licence_id")
        if not isinstance(lid, str) or not lid:
            raise PlacesDataError("licence missing licence_id")
        if lid in ids:
            raise PlacesDataError("duplicate licence_id %r" % lid)
        ids.add(lid)
        _require_str(l, "label", "licence %r" % lid)
        if not isinstance(l.get("learner_min_age"), int) \
                or not isinstance(l.get("full_min_age"), int) \
                or l["learner_min_age"] >= l["full_min_age"]:
            raise PlacesDataError("licence %r: age ladder invalid" % lid)
        for stage in ("theory", "practical"):
            block = l.get(stage)
            if not isinstance(block, dict):
                raise PlacesDataError("licence %r: %s block" % (lid,
                                                                stage))
            fee = block.get("fee")
            if not isinstance(fee, int) or fee < 0:
                raise PlacesDataError("licence %r: %s fee" % (lid,
                                                              stage))
            chance = block.get("pass_chance")
            if not isinstance(chance, (int, float)) \
                    or not 0 < chance < 1:
                raise PlacesDataError("licence %r: %s pass_chance in "
                                      "(0, 1)" % (lid, stage))
        if not isinstance(l["practical"].get("attempts_per_year"), int) \
                or l["practical"]["attempts_per_year"] < 1:
            raise PlacesDataError("licence %r: attempts_per_year" % lid)
        if not isinstance(l.get("overseas_conversion", {}).get("fee"),
                          int):
            raise PlacesDataError("licence %r: conversion fee" % lid)


def _validate_holidays(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("holidays: schema_version must be 1")
    items = d.get("packages")
    if not isinstance(items, list) or len(items) < 5:
        raise PlacesDataError("holidays: need at least 5 packages")
    ids = set()
    cheap = 0
    for p in items:
        pid = p.get("package_id")
        if not isinstance(pid, str) or not pid:
            raise PlacesDataError("package missing package_id")
        if pid in ids:
            raise PlacesDataError("duplicate package_id %r" % pid)
        ids.add(pid)
        _require_str(p, "label", "package %r" % pid)
        price = p.get("base_price")
        if not isinstance(price, int) or price <= 0:
            raise PlacesDataError("package %r: base_price" % pid)
        if price < 300:
            cheap += 1
        if not isinstance(p.get("min_age"), int) or p["min_age"] < 0:
            raise PlacesDataError("package %r: min_age" % pid)
        away = p.get("events_while_away")
        if (not isinstance(away, list) or not away
                or any(not isinstance(e, str)
                       or not e.startswith("m7_hol_") for e in away)):
            raise PlacesDataError("package %r: events_while_away must "
                                  "name 1-3 m7_hol_* ids" % pid)
        if not isinstance(p.get("family_ok"), bool):
            raise PlacesDataError("package %r: family_ok bool" % pid)
    if cheap < 1:
        raise PlacesDataError("holidays: need a cheap package")


def _validate_venues(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise PlacesDataError("venues: schema_version must be 1")
    items = d.get("venues")
    if not isinstance(items, list) or len(items) < 5:
        raise PlacesDataError("venues: need at least 5 venues")
    ids = set()
    for v in items:
        vid = v.get("venue_id")
        if not isinstance(vid, str) or not vid:
            raise PlacesDataError("venue missing venue_id")
        if vid in ids:
            raise PlacesDataError("duplicate venue_id %r" % vid)
        ids.add(vid)
        _require_str(v, "label", "venue %r" % vid)
        if not isinstance(v.get("cover_charge"), int) \
                or v["cover_charge"] < 0:
            raise PlacesDataError("venue %r: cover charge" % vid)
        gate = v.get("city_gate")
        if not isinstance(gate, list) or not gate or any(
                city(c) is None for c in gate):
            raise PlacesDataError("venue %r: city_gate must name "
                                  "known cities" % vid)
        # ruling 2 + the fixed 18+ rule: nightlife is adults-only,
        # loader-enforced (M4 Amendment 1 pattern)
        if v.get("adults_only") is not True:
            raise PlacesDataError("venue %r: adults_only must be true"
                                  % vid)
