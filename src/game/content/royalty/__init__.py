"""M12 royalty content data (Kimi C): original fictional kingdoms and houses.

Catalogue-only: loaders validate loudly and never touch env state or money.
Ruling 15: each kingdom maps to ONE existing M5/M7 country key and that
country's existing default/capital city id (the first city of that country in
places.cities(), matching places' creator_country_city default). Kingdom
labels never replace economic `country` keys.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

REAL_HOUSE_BLOCKLIST = {
    "windsor", "mountbatten", "hanover", "hohenzollern", "habsburg",
    "romanov", "bourbon", "tudor", "stuart", "plantagenet", "capet",
    "valois", "savoy", "wittelsbach", "bonaparte", "orange-nassau",
}


class RoyaltyDataError(ValueError):
    pass


def _load(name, validate):
    if name not in _cache:
        with open(os.path.join(DATA_DIR, "%s.json" % name),
                  encoding="utf-8") as f:
            raw = json.load(f)
        validate(raw)
        _cache[name] = raw
    return _cache[name]


def _require_str(row, key, where):
    if not isinstance(row.get(key), str) or not row[key].strip():
        raise RoyaltyDataError("%s: %s must be a non-empty string" % (where, key))


def _check_real_house_free(label, where):
    lowered = label.lower()
    for bad in REAL_HOUSE_BLOCKLIST:
        if bad in lowered:
            raise RoyaltyDataError("%s: real royal house reference %r is not allowed"
                                   % (where, bad))


def load_houses(reload=False):
    if reload:
        _cache.pop("houses", None)
    return _load("houses", _validate_houses)


def load_kingdoms(reload=False):
    if reload:
        _cache.pop("kingdoms", None)
        _cache.pop("houses", None)
    return _load("kingdoms", _validate_kingdoms)


def houses():
    return load_houses()["houses"]


def kingdoms():
    return load_kingdoms()["kingdoms"]


def house(house_id):
    for h in houses():
        if h["house_id"] == house_id:
            return h
    return None


def kingdom(kingdom_id):
    for k in kingdoms():
        if k["kingdom_id"] == kingdom_id:
            return k
    return None


def load_duties(reload=False):
    if reload:
        _cache.pop("duties", None)
    return _load("duties", _validate_duties)


def duties():
    return load_duties()["duties"]


def duty(duty_id):
    for d in duties():
        if d["duty_id"] == duty_id:
            return d
    return None


def load_estates(reload=False):
    if reload:
        _cache.pop("estates", None)
    return _load("estates", _validate_estates)


def load_arcs(reload=False):
    if reload:
        _cache.pop("arcs", None)
    return _load("arcs", _validate_arcs)


def arcs():
    return load_arcs()["arcs"]


def _validate_arcs(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise RoyaltyDataError("arcs: schema_version must be 1")
    rows = d.get("arcs")
    if not isinstance(rows, list):
        raise RoyaltyDataError("arcs: arcs must be a list")
    seen = set()
    for a in rows:
        if not isinstance(a, dict):
            raise RoyaltyDataError("arcs: rows must be objects")
        for key in ("arc_id", "family", "start_event_id", "decline_event_id",
                    "decline_choice_id", "expiry_rule", "succession_behavior"):
            _require_str(a, key, "arc")
        if a["arc_id"] in seen:
            raise RoyaltyDataError("duplicate arc_id: %r" % a["arc_id"])
        seen.add(a["arc_id"])
        nodes = a.get("nodes")
        if not isinstance(nodes, list) or a["start_event_id"] not in nodes \
                or len(set(nodes)) != len(nodes):
            raise RoyaltyDataError("arc %r: bad nodes list" % a["arc_id"])
        branches = a.get("branches")
        if not isinstance(branches, list) or len(branches) < 2:
            raise RoyaltyDataError("arc %r: needs at least 2 branches" % a["arc_id"])
        flags = set()
        for b in branches:
            for key in ("branch_id", "from_choice_id", "sets_flag",
                        "opens_event_id"):
                _require_str(b, key, "arc branch")
            if b["sets_flag"] in flags or b["opens_event_id"] not in nodes:
                raise RoyaltyDataError("arc %r: duplicate flag or node outside arc" % a["arc_id"])
            flags.add(b["sets_flag"])
            if b.get("scope") not in ("life", "house"):
                raise RoyaltyDataError("arc branch scope must be life or house")
            lc = b.get("later_choices")
            if not isinstance(lc, list) or len(lc) < 2:
                raise RoyaltyDataError("arc branch needs 2+ later choices")


def estates():
    return load_estates()["estates"]


def estate(estate_id):
    for e in estates():
        if e["estate_id"] == estate_id:
            return e
    return None


def _validate_duties(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise RoyaltyDataError("duties: schema_version must be 1")
    rows = d.get("duties")
    if not isinstance(rows, list) or len(rows) < 6:
        raise RoyaltyDataError("duties: need at least 6 duties")
    ids = set()
    youth_count = 0
    for row in rows:
        if not isinstance(row, dict):
            raise RoyaltyDataError("duties: rows must be objects")
        for key in ("duty_id", "label", "description"):
            _require_str(row, key, "duty")
        did = row["duty_id"]
        where = "duty %r" % did
        if did in ids:
            raise RoyaltyDataError("%s: duplicate duty_id" % where)
        ids.add(did)
        _check_real_house_free(row["label"] + " " + row["description"], where)
        min_age = row.get("min_age")
        if not isinstance(min_age, int) or isinstance(min_age, bool) \
                or not (4 <= min_age <= 18):
            raise RoyaltyDataError("%s: min_age must be an int in 4..18" % where)
        if not isinstance(row.get("supervised"), bool):
            raise RoyaltyDataError("%s: supervised must be a bool" % where)
        if min_age < 18:
            youth_count += 1
            if not row["supervised"]:
                raise RoyaltyDataError(
                    "%s: under-18 duties must be supervised" % where)
            _require_str(row, "age_reason", "duty")
        ad = row.get("approval_delta")
        sd = row.get("stress_delta")
        if not isinstance(ad, int) or isinstance(ad, bool) or not 2 <= ad <= 8:
            raise RoyaltyDataError(
                "%s: approval_delta must be an int in 2..8" % where)
        if not isinstance(sd, int) or isinstance(sd, bool) or not 2 <= sd <= 10:
            raise RoyaltyDataError(
                "%s: stress_delta must be an int in 2..10" % where)
        if row.get("money_cost") != 0:
            raise RoyaltyDataError(
                "%s: money_cost must be 0 (duties never charge a fee)" % where)
    if youth_count < 2:
        raise RoyaltyDataError("duties: need at least 2 supervised youth duties")


def _validate_estates(d):
    from src.game.content import assets as assets_content
    from src.game.features.assets.state import HOME_TIER_UPKEEP_PER_YEAR
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise RoyaltyDataError("estates: schema_version must be 1")
    rows = d.get("estates")
    if not isinstance(rows, list) or not rows:
        raise RoyaltyDataError("estates: need at least one estate template")
    ids, kingdom_refs = set(), set()
    for row in rows:
        if not isinstance(row, dict):
            raise RoyaltyDataError("estates: rows must be objects")
        for key in ("estate_id", "kingdom_id", "asset_ref", "tier", "label"):
            _require_str(row, key, "estate")
        eid = row["estate_id"]
        kid = row["kingdom_id"]
        ref = row["asset_ref"]
        where = "estate %r" % eid
        if eid in ids:
            raise RoyaltyDataError("%s: duplicate estate_id" % where)
        ids.add(eid)
        if kingdom(kid) is None:
            raise RoyaltyDataError("%s: unknown kingdom_id %r" % (where, kid))
        if (kid, ref) in kingdom_refs:
            raise RoyaltyDataError(
                "%s: duplicate asset_ref %r for kingdom %r (A dedupes by ref)"
                % (where, ref, kid))
        kingdom_refs.add((kid, ref))
        listing = assets_content.home(ref)
        if listing is None or not isinstance(
                listing.get("base_price"), int) or listing["base_price"] <= 0:
            raise RoyaltyDataError(
                "%s: asset_ref %r must be an existing buyable M5 home with a "
                "base_price" % (where, ref))
        if row["tier"] not in HOME_TIER_UPKEEP_PER_YEAR:
            raise RoyaltyDataError("%s: unknown M5 home tier %r"
                                   % (where, row["tier"]))
        if row.get("office_use_only") is not True:
            raise RoyaltyDataError("%s: office_use_only must be True" % where)
        _require_str(row, "use_note", "estate")
        _check_real_house_free(row["label"], where)


def _validate_houses(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise RoyaltyDataError("houses: schema_version must be 1")
    rows = d.get("houses")
    if not isinstance(rows, list) or len(rows) < 3:
        raise RoyaltyDataError("houses: need at least 3 houses")
    ids, surnames = set(), set()
    for h in rows:
        if not isinstance(h, dict):
            raise RoyaltyDataError("houses: rows must be objects")
        _require_str(h, "house_id", "house")
        _require_str(h, "label", "house")
        _require_str(h, "surname", "house")
        _require_str(h, "house_note", "house")
        hid = h["house_id"]
        where = "house %r" % hid
        if hid in ids or h["surname"] in surnames:
            raise RoyaltyDataError("duplicate house id or surname: %r" % hid)
        ids.add(hid)
        surnames.add(h["surname"])
        _check_real_house_free(h["label"] + " " + h["surname"], where)
        pool = h.get("name_pool")
        if not isinstance(pool, list) or len(pool) < 6:
            raise RoyaltyDataError("%s: name_pool needs at least 6 names" % where)
        for n in pool:
            if not isinstance(n, str) or not n.strip():
                raise RoyaltyDataError("%s: name_pool entries must be strings" % where)
        if len(set(pool)) != len(pool):
            raise RoyaltyDataError("%s: duplicate names in name_pool" % where)


def _validate_kingdoms(d):
    houses_doc = load_houses()
    valid_houses = {h["house_id"]: h for h in houses_doc["houses"]}
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise RoyaltyDataError("kingdoms: schema_version must be 1")
    rows = d.get("kingdoms")
    if not isinstance(rows, list) or len(rows) < 3:
        raise RoyaltyDataError("kingdoms: need at least 3 kingdoms")

    from src.game.content import places as places_content
    city_rows = places_content.cities()
    default_city_by_country = {}
    cities_by_id = {}
    for c in city_rows:
        cities_by_id[c["city_id"]] = c
        default_city_by_country.setdefault(c["country"], c["city_id"])

    ids, used_houses = set(), set()
    for k in rows:
        if not isinstance(k, dict):
            raise RoyaltyDataError("kingdoms: rows must be objects")
        for key in ("kingdom_id", "label", "realm_label", "house_id",
                    "house_label", "country", "capital_city_id", "custom",
                    "scrutiny_pressure", "summary"):
            _require_str(k, key, "kingdom")
        kid = k["kingdom_id"]
        where = "kingdom %r" % kid
        if kid in ids:
            raise RoyaltyDataError("duplicate kingdom_id: %r" % kid)
        ids.add(kid)
        _check_real_house_free(k["label"] + " " + k["realm_label"], where)
        hid = k["house_id"]
        if hid not in valid_houses:
            raise RoyaltyDataError("%s: unknown house_id %r" % (where, hid))
        if k["house_label"] != valid_houses[hid]["label"]:
            raise RoyaltyDataError("%s: house_label must match house label %r"
                                   % (where, valid_houses[hid]["label"]))
        if hid in used_houses:
            raise RoyaltyDataError("house %r mapped to more than one kingdom" % hid)
        used_houses.add(hid)
        cid = k["capital_city_id"]
        city = cities_by_id.get(cid)
        if city is None:
            raise RoyaltyDataError("%s: unknown capital_city_id %r" % (where, cid))
        if city.get("country") != k["country"]:
            raise RoyaltyDataError(
                "%s: capital city country %r != kingdom country %r"
                % (where, city.get("country"), k["country"]))
        if default_city_by_country.get(k["country"]) != cid:
            raise RoyaltyDataError(
                "%s: capital_city_id must be the existing default city %r for country %r"
                % (where, default_city_by_country.get(k["country"]), k["country"]))


def creator_kingdom_options() -> list:
    """Display-ready pregame choices for B's GET /api/royalty-kingdoms."""
    out = []
    for k in kingdoms():
        h = house(k["house_id"])
        out.append({
            "kingdom_id": k["kingdom_id"],
            "label": k["realm_label"],
            "house_label": h["label"],
            "summary": k["summary"],
        })
    return out


def validate_origin_payload(payload) -> str:
    """Validate new-life `profile['royal_origin']`; return kingdom_id or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("royal_origin must be an object like {kingdom_id: ...}")
    if set(payload.keys()) != {"kingdom_id"}:
        raise ValueError("royal_origin only accepts the key kingdom_id")
    kid = payload["kingdom_id"]
    if not isinstance(kid, str) or kingdom(kid) is None:
        raise ValueError("unknown royal origin kingdom_id: %r" % (kid,))
    return kid


def royal_birth_journal_line(kingdom_id: str) -> str:
    """Display-ready birth journal copy for royal-born lives.

    Uses house label ('House Vaelen', never prefixed with a second
    'House') and short kingdom label ('Aldenreach', never realm_label
    'Kingdom of ...'). Economic country keys are unaffected."""
    k = kingdom(kingdom_id)
    if k is None:
        raise ValueError("unknown royal kingdom_id: %r" % (kingdom_id,))
    h = house(k["house_id"])
    hlabel = h["label"] if h["label"].startswith("House ") else "House " + h["label"]
    return ("I was born into %s, the royal family of %s."
            % (hlabel, k["label"]))


def origin_blueprint(kingdom_id: str) -> dict:
    """Pure origin blueprint for A's `_new_game` household creation (copies lists)."""
    k = kingdom(kingdom_id)
    if k is None:
        raise ValueError("unknown royal kingdom_id: %r" % (kingdom_id,))
    h = house(k["house_id"])
    return {
        "kingdom_id": k["kingdom_id"],
        "kingdom_label": k["label"],
        "realm_label": k["realm_label"],
        "house_id": h["house_id"],
        "house_label": h["label"],
        "surname": h["surname"],
        "country": k["country"],
        "capital_city_id": k["capital_city_id"],
        "custom": k["custom"],
        "scrutiny_pressure": k["scrutiny_pressure"],
        "name_pool": list(h["name_pool"]),
        "house_note": h["house_note"],
    }
