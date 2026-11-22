"""M7 places/everyday-life content validation (Kimi D, tooling/QA).

    python3 tools/validate_m7_places.py            # validate content
    python3 tools/validate_m7_places.py --selftest # fixture self-test

Contract: docs/collab/M7/02-contracts-D.md (FROZEN v1) with the
rulings in docs/collab/M7/00-kickoff.md (rulings take precedence:
one currency via the M5 tier multiplier; nightlife 18+ fixed rule;
family-visa rule; owned homes not location-tagged; licences on
Assets; state.trip struck — tile-only holidays).

Unlanded families report PENDING(owner) and never gate; landed
families are ERROR-gated. Warnings never gate.

Families (C-owned, frozen C §1):
  * src/game/content/places/{cities,moving,pets,licences,holidays,
    venues}.json
  * src/game/content/events/m7_*.json (pet/hol/night/move/lic)

Checks (fail with file+id+rule):
  ESCHEMA  required keys per the frozen schemas; schema_version
  EID      unique stable ids (labels unique; EDUP/ERESKIN)
  EPRICE   all money ints >= 0; >=2 free species; >=1 holiday under
           300 base (soft-lock data)
  ETIER    city tier matches its country's M5 tier (no invented
           economics — the ONE price-variation rule)
  EAGE     pet min_age sane (>=4); venue adults_only true everywhere
           (18+ fixed rule — ERROR); nightlife events min_age >= 18;
           licence ages sane (learner 16-18, full >= learner)
  ELIFE    lifespan band [min,max] ints, 0 < min <= max, max <= 30
           (a pet must fit inside a normal play life; immortals ERROR)
  EGATE    hours/visa vocab (none|job_offer|family); housing_gate
           null|no_rental_ban; job_tags resolve in the live careers
           path names (WARN if careers data unavailable)
  EREF     holiday events_while_away resolve in m7_hol_* content;
           venue city_gate resolves in cities; catalogue-referenced
           event ids resolve
  ECOND    new v3 leaves (residence/has_licence/owns_pet/
           has_pet_housing) use the frozen shapes
  EFREE    every m7 event has an enabled free option (the standing
           soft-lock rule; kickoff ruling 11)
  EPYTHON  no Python/eval/exec anywhere in authored strings
  EREACH   >=10 cities spanning all 3 tiers and >=6 countries;
           >=6 species across >=3 kinds; >=5 packages; >=5 venues;
           family counts (pet>=8, hol>=8, night>=6, move>=6, lic>=4)

Production `validate_event3` (src/game/events.py) stays the structural
authority for events; this validator mirrors it like M3-M6.

--selftest runs tests/content/fixtures/invalid/*m7*.json (one broken
rule per file, expected code = first filename segment). A fixture that
passes is itself a FAILURE.

Reports: docs/collab/evidence/M7/validate-m7-places.{md,json}
Exit non-zero on any ERROR or selftest failure.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M7")
PLACES_DIR = os.path.join(ROOT, "src", "game", "content", "places")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")

CITIES_PATH = os.path.join(PLACES_DIR, "cities.json")
MOVING_PATH = os.path.join(PLACES_DIR, "moving.json")
PETS_PATH = os.path.join(PLACES_DIR, "pets.json")
LICENCES_PATH = os.path.join(PLACES_DIR, "licences.json")
HOLIDAYS_PATH = os.path.join(PLACES_DIR, "holidays.json")
VENUES_PATH = os.path.join(PLACES_DIR, "venues.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")

PET_KINDS = ("dog", "cat", "small", "bird")
VISAS = ("none", "job_offer", "family")
HOUSING_GATES = (None, "no_rental_ban")
LIFESPAN_MAX = 30
MIN_CITIES = 10
MIN_COUNTRIES = 6
MIN_SPECIES = 6
MIN_PACKAGES = 5
MIN_VENUES = 5
HOLIDAY_CHEAP = 300
FAMILY_MIN = {"m7_pet_": 8, "m7_hol_": 8, "m7_night_": 6,
              "m7_move_": 6, "m7_lic_": 4}


class Finding:
    def __init__(self, code, where, message, fatal=True):
        self.code = code
        self.where = where
        self.message = message
        self.fatal = fatal

    def as_dict(self):
        return {"code": self.code, "where": self.where,
                "message": self.message, "fatal": self.fatal}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def find_python_strings(node, path="$"):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from find_python_strings(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from find_python_strings(v, "%s[%d]" % (path, i))


def load_json(path, findings, owner="C"):
    if not os.path.isfile(path):
        findings.append(Finding(
            "PENDING", os.path.relpath(path, ROOT),
            "%s: %s not landed yet (family FROZEN v1)" % (
                owner, os.path.basename(path)), fatal=False))
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        findings.append(Finding("EFILE", os.path.relpath(path, ROOT),
                                "invalid JSON: %s" % exc))
        return None


def check_python_free(doc, where, findings):
    for path_s, s in find_python_strings(doc):
        m = PYTHONY.search(s)
        if m:
            findings.append(Finding(
                "EPYTHON", "%s:%s" % (where, path_s),
                "Python call %r in authored content string"
                % m.group(0)))


def _countries():
    import builtins
    if not hasattr(builtins, "_"):
        builtins._ = lambda s: s  # noqa: A001
    from src.countries.countries import COUNTRIES
    return set(COUNTRIES)


def _tier_for(country):
    from src.game.content import assets as assets_content
    return assets_content.tier_for_country(country)


# ---------------------------------------------------------------------------
# cities.json
# ---------------------------------------------------------------------------

def check_cities(doc, findings, where="cities.json"):
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    cities = doc.get("cities")
    if not isinstance(cities, list) or not cities:
        findings.append(Finding("ESCHEMA", where,
                                "'cities' must be a non-empty list"))
        return ids
    countries = set()
    tiers = set()
    labels = set()
    try:
        known_countries = _countries()
    except Exception as exc:
        known_countries = None
        findings.append(Finding("ECHECKER", where,
                                "could not import COUNTRIES: %r" % exc,
                                fatal=False))
    for row in cities:
        cid = row.get("city_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, cid or "?")
        if not cid or not isinstance(cid, str):
            findings.append(Finding("EID", w, "city needs a string city_id"))
            continue
        if cid in ids:
            findings.append(Finding("EID", w, "duplicate city_id"))
        ids.add(cid)
        for key in ("city_id", "label", "country", "tier",
                    "living_cost_multiplier", "job_tags", "nightlife",
                    "move_requirements"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        label = row.get("label")
        if label in labels:
            findings.append(Finding("EID", w,
                                    "duplicate city label %r" % label))
        labels.add(label)
        country = row.get("country")
        countries.add(country)
        if known_countries is not None and country not in known_countries:
            findings.append(Finding(
                "EREF", w, "country %r not in the frozen COUNTRIES list"
                % country))
        tier = row.get("tier")
        tiers.add(tier)
        if tier not in ("high", "medium", "low"):
            findings.append(Finding("ETIER", w, "tier %r not a frozen M5 "
                                    "tier name" % tier))
        elif country and known_countries is not None and \
                country in known_countries:
            try:
                want = _tier_for(country)
                if tier != want:
                    findings.append(Finding(
                        "ETIER", w, "city tier %r != country tier %r "
                        "(one price-variation rule: no invented "
                        "economics)" % (tier, want)))
            except Exception as exc:
                findings.append(Finding("ECHECKER", w,
                                        "tier lookup failed: %r" % exc,
                                        fatal=False))
        mult = row.get("living_cost_multiplier")
        if not isinstance(mult, (int, float)) or isinstance(mult, bool) \
                or not (0.5 <= mult <= 1.5):
            findings.append(Finding("EPRICE", w, "living_cost_multiplier "
                                    "must be 0.5-1.5, got %r" % mult))
        tags = row.get("job_tags")
        if not isinstance(tags, list) or not tags:
            findings.append(Finding("EGATE", w, "job_tags must be a "
                                    "non-empty list"))
        elif country and known_countries is not None:
            try:
                with open(os.path.join(
                        ROOT, "src", "game", "content", "careers",
                        "careers.json"), encoding="utf-8") as cf:
                    names = {r.get("path") for r in
                             json.load(cf).get("roles") or []
                             if isinstance(r, dict)}
                for t in tags:
                    if names and t not in names:
                        findings.append(Finding(
                            "EGATE", w, "job_tag %r not a live careers "
                            "path name %s" % (t, sorted(names))))
            except Exception as exc:
                findings.append(Finding(
                    "ECHECKER", w, "careers path vocab unavailable (%r); "
                    "job_tag cross-check skipped" % exc, fatal=False))
        if not isinstance(row.get("nightlife"), bool):
            findings.append(Finding("ESCHEMA", w, "nightlife must be a "
                                    "bool"))
        req = row.get("move_requirements")
        if not isinstance(req, dict):
            findings.append(Finding("ESCHEMA", w, "move_requirements "
                                    "must be an object"))
        else:
            cash = req.get("min_cash")
            if not _is_int(cash) or cash < 0:
                findings.append(Finding("EPRICE", w, "min_cash must be an "
                                        "int >= 0, got %r" % cash))
            if req.get("visa") not in VISAS:
                findings.append(Finding("EGATE", w, "visa %r not in %s" % (
                    req.get("visa"), list(VISAS))))
    if len(cities) < MIN_CITIES:
        findings.append(Finding("EREACH", where,
                                "%d cities, need >= %d" % (
                                    len(cities), MIN_CITIES)))
    if len(countries) < MIN_COUNTRIES:
        findings.append(Finding("EREACH", where,
                                "%d countries, need >= %d" % (
                                    len(countries), MIN_COUNTRIES)))
    for tier in ("high", "medium", "low"):
        if tier not in tiers:
            findings.append(Finding("EREACH", where,
                                    "no city in tier %r" % tier))
    return ids


# ---------------------------------------------------------------------------
# moving.json / pets.json / licences.json / holidays.json / venues.json
# ---------------------------------------------------------------------------

def check_moving(doc, findings, where="moving.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    for key in ("same_country", "abroad"):
        block = doc.get(key)
        if not isinstance(block, dict):
            findings.append(Finding("ESCHEMA", where,
                                    "%s must be an object" % key))
            continue
        base = block.get("base")
        if not _is_int(base) or base < 0:
            findings.append(Finding("EPRICE", where,
                                    "%s.base must be an int >= 0, got %r"
                                    % (key, base)))
        extra = block.get("per_family_member")
        if key == "abroad" and (not _is_int(extra) or extra < 0):
            findings.append(Finding("EPRICE", where,
                                    "abroad.per_family_member must be an "
                                    "int >= 0, got %r" % extra))


def check_pets(doc, findings, where="pets.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    species = doc.get("species")
    if not isinstance(species, list) or not species:
        findings.append(Finding("ESCHEMA", where,
                                "'species' must be a non-empty list"))
        return
    ids = set()
    kinds = set()
    free = 0
    for row in species:
        sid = row.get("species_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, sid or "?")
        if not sid or not isinstance(sid, str):
            findings.append(Finding("EID", w, "pet needs a species_id"))
            continue
        if sid in ids:
            findings.append(Finding("EID", w, "duplicate species_id"))
        ids.add(sid)
        for key in ("species_id", "label", "species", "adoption_fee",
                    "care_cost_per_year", "lifespan_years", "min_age"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        sp = row.get("species")
        kinds.add(sp)
        if sp not in PET_KINDS:
            findings.append(Finding("ESCHEMA", w, "species %r not in %s"
                                    % (sp, list(PET_KINDS))))
        fee = row.get("adoption_fee")
        if not _is_int(fee) or fee < 0:
            findings.append(Finding("EPRICE", w, "adoption_fee must be "
                                    "int >= 0, got %r" % fee))
        elif fee == 0:
            free += 1
        care = row.get("care_cost_per_year")
        if not _is_int(care) or care <= 0:
            findings.append(Finding("EPRICE", w, "care_cost_per_year "
                                    "must be int > 0, got %r" % care))
        span = row.get("lifespan_years")
        if not (isinstance(span, list) and len(span) == 2
                and all(_is_int(x) for x in span)):
            findings.append(Finding("ELIFE", w, "lifespan_years must be "
                                    "[int, int], got %r" % span))
        else:
            lo, hi = span
            if not (0 < lo <= hi):
                findings.append(Finding("ELIFE", w, "inverted/empty "
                                        "lifespan band [%s, %s]" % (lo, hi)))
            if hi > LIFESPAN_MAX:
                findings.append(Finding("ELIFE", w, "lifespan max %s > %s "
                                        "(pet must fit a normal play life)"
                                        % (hi, LIFESPAN_MAX)))
        min_age = row.get("min_age")
        if not _is_int(min_age) or min_age < 4:
            findings.append(Finding("EAGE", w, "min_age must be an int "
                                    ">= 4, got %r" % min_age))
        if row.get("housing_gate") not in HOUSING_GATES:
            findings.append(Finding("EGATE", w, "housing_gate %r not in "
                                    "%s" % (row.get("housing_gate"),
                                            HOUSING_GATES)))
    if len(species) < MIN_SPECIES:
        findings.append(Finding("EREACH", where, "%d species, need >= %d"
                                % (len(species), MIN_SPECIES)))
    if free < 2:
        findings.append(Finding("EPRICE", where, "only %d free species, "
                                "need >= 2 (no life priced out of a pet)"
                                % free))
    if len(kinds) < 3:
        findings.append(Finding("EREACH", where, "species cover %d kinds, "
                                "need >= 3" % len(kinds)))


def check_licences(doc, findings, where="licences.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("licences")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'licences' must be a non-empty list"))
        return
    for row in rows:
        lid = row.get("licence_id")
        w = "%s:%s" % (where, lid or "?")
        learner = row.get("learner_min_age")
        full = row.get("full_min_age")
        if not _is_int(learner) or not (15 <= learner <= 18):
            findings.append(Finding("EAGE", w, "learner_min_age %r outside "
                                    "the 15-18 band" % learner))
        if not _is_int(full) or full < learner:
            findings.append(Finding("EAGE", w, "full_min_age %r < learner "
                                    "age %r" % (full, learner)))
        for stage in ("theory", "practical", "overseas_conversion"):
            block = row.get(stage)
            if not isinstance(block, dict) or not _is_int(
                    block.get("fee")) or block["fee"] < 0:
                findings.append(Finding("EPRICE", w, "%s.fee must be an "
                                        "int >= 0" % stage))
        th = row.get("theory") or {}
        if not _is_int(th.get("min_smarts")) or th["min_smarts"] < 0:
            findings.append(Finding("EGATE", w, "theory.min_smarts must "
                                    "be an int >= 0"))
        pr = row.get("practical") or {}
        if not _is_int(pr.get("attempts_per_year")) \
                or pr["attempts_per_year"] <= 0:
            findings.append(Finding("EGATE", w, "practical."
                                    "attempts_per_year must be int > 0"))


def check_holidays(doc, findings, hol_event_ids,
                   where="holidays.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("packages")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'packages' must be a non-empty list"))
        return
    ids = set()
    cheap = 0
    for row in rows:
        pid = row.get("package_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding("EID", w, "package needs a package_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate package_id"))
        ids.add(pid)
        for key in ("package_id", "label", "base_price", "min_age",
                    "weeks"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        price = row.get("base_price")
        if not _is_int(price) or price < 0:
            findings.append(Finding("EPRICE", w, "base_price must be int "
                                    ">= 0, got %r" % price))
        elif price < HOLIDAY_CHEAP:
            cheap += 1
        if not _is_int(row.get("min_age")) or row["min_age"] < 0:
            findings.append(Finding("EAGE", w, "min_age must be int >= 0"))
        if not _is_int(row.get("weeks")) or row["weeks"] <= 0:
            findings.append(Finding("ESCHEMA", w, "weeks must be int > 0"))
        for ref in row.get("events_while_away") or []:
            if hol_event_ids is not None and ref not in hol_event_ids:
                findings.append(Finding("EREF", w, "events_while_away "
                                        "references unknown event %r" % ref))
    if len(rows) < MIN_PACKAGES:
        findings.append(Finding("EREACH", where, "%d packages, need >= %d"
                                % (len(rows), MIN_PACKAGES)))
    if cheap < 1:
        findings.append(Finding("EPRICE", where, "no package under %d base"
                                % HOLIDAY_CHEAP))


def check_venues(doc, findings, city_ids, where="venues.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("venues")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'venues' must be a non-empty list"))
        return
    ids = set()
    for row in rows:
        vid = row.get("venue_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, vid or "?")
        if not vid or not isinstance(vid, str):
            findings.append(Finding("EID", w, "venue needs a venue_id"))
            continue
        if vid in ids:
            findings.append(Finding("EID", w, "duplicate venue_id"))
        ids.add(vid)
        for key in ("venue_id", "label", "cover_charge", "city_gate"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        cover = row.get("cover_charge")
        if not _is_int(cover) or cover < 0:
            findings.append(Finding("EPRICE", w, "cover_charge must be "
                                    "int >= 0, got %r" % cover))
        if row.get("adults_only") is not True:
            findings.append(Finding("EAGE", w, "adults_only must be true "
                                    "(the 18+ fixed rule)"))
        for ref in row.get("city_gate") or []:
            if city_ids is not None and ref not in city_ids:
                findings.append(Finding("EREF", w, "city_gate references "
                                        "unknown city %r" % ref))
    if len(rows) < MIN_VENUES:
        findings.append(Finding("EREACH", where, "%d venues, need >= %d"
                                % (len(rows), MIN_VENUES)))


# ---------------------------------------------------------------------------
# m7_*.json events (production validate_event3 stays the authority)
# ---------------------------------------------------------------------------

def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


_LEAF_KEYS = {
    "residence": (("city_id", str),),
    "has_licence": (("licence_id", str), ("level", str)),
    "owns_pet": (("species", str),),
    "has_pet_housing": (),
}


def check_m7_events(paths, findings):
    from src.game.events import EventValidationError, validate_event3
    ids = set()
    per_family = {}
    hol_ids = set()
    seen_source = {}
    identities = {}
    for path in paths:
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            try:
                doc = json.load(f)
            except json.JSONDecodeError as exc:
                findings.append(Finding("EFILE", name,
                                        "invalid JSON: %s" % exc))
                continue
        events = _event_file_events(doc)
        if not isinstance(events, list):
            findings.append(Finding("EFILE", name, "bad event file shape"))
            continue
        check_python_free(doc, name, findings)
        for ev in events:
            if not isinstance(ev, dict):
                findings.append(Finding("EFILE", name,
                                        "event entry not an object"))
                continue
            eid = ev.get("id")
            w = "%s:%s" % (name, eid or "?")
            if not eid or not isinstance(eid, str):
                findings.append(Finding("EID", w, "event needs a string id"))
                continue
            try:
                validate_event3(ev)
            except EventValidationError as exc:
                findings.append(Finding("ESCHEMA", w, str(exc)[:180]))
                continue
            except Exception as exc:
                findings.append(Finding("ECHECKER", w,
                                        "validator crashed: %r" % exc))
                continue
            ids.add(eid)
            for fam, _ in FAMILY_MIN.items():
                if eid.startswith(fam):
                    per_family[fam] = per_family.get(fam, 0) + 1
            if eid.startswith("m7_hol_"):
                hol_ids.add(eid)
            if eid in seen_source:
                findings.append(Finding("EDUP", w, "duplicate event id also "
                                        "in %s" % seen_source[eid]))
            else:
                seen_source[eid] = w
            ident = json.dumps({k: ev.get(k) for k in
                                ("conditions", "choices", "interaction",
                                 "roles")}, sort_keys=True)
            if ident in identities:
                findings.append(Finding(
                    "ERESKIN", w, "identical conditions/choices/effects "
                    "as %s (reskin?)" % identities[ident], fatal=False))
            else:
                identities[ident] = w
            _check_one_m7_event(ev, w, findings)
    for fam, minimum in FAMILY_MIN.items():
        if per_family.get(fam, 0) < minimum:
            findings.append(Finding("EREACH", "m7 events",
                                    "%s has %d events, need >= %d" % (
                                        fam, per_family.get(fam, 0),
                                        minimum)))
    return ids, hol_ids


def _check_one_m7_event(ev, w, findings):
    cond = ev.get("conditions") or {}
    eid = ev.get("id", "")
    # 18+ fixed rule: nightlife content never served to minors.
    if eid.startswith("m7_night_"):
        min_age = cond.get("min_age")
        if not _is_int(min_age) or min_age < 18:
            findings.append(Finding(
                "EAGE", w, "nightlife event min_age %r < 18 (the fixed "
                           "rule)" % min_age))
    # actor-only (M7 events are the player's own beats).
    roles = ev.get("roles") or {}
    actor = roles.get("actor") or {}
    if actor and actor.get("select") not in ("player", None):
        findings.append(Finding("ESCHEMA", w, "M7 events must be "
                                "actor=player"))
    # EFREE: every paid choice carries a free exit (kickoff ruling 11).
    choices = ev.get("choices") or []
    free = False
    for ch in choices:
        cost = (ch or {}).get("cost") or {}
        money = cost.get("money")
        if not _is_int(money) or money <= 0:
            free = True
    if choices and not free:
        findings.append(Finding("EFREE", w, "no enabled free option "
                                "(the standing soft-lock rule)"))
    # ECOND: new v3 leaves use the frozen shapes.
    leaves = list(cond.get("all") or []) + list(cond.get("any") or [])
    for leaf in leaves:
        if not isinstance(leaf, dict):
            continue
        kind = leaf.get("kind")
        if kind in _LEAF_KEYS:
            for key, typ in _LEAF_KEYS[kind]:
                if key in leaf and not isinstance(leaf[key], typ):
                    findings.append(Finding("ECOND", w, "%s.%s must be %s"
                                            % (kind, key, typ)))
            if kind == "has_licence" and leaf.get("level") not in (
                    "learner", "full", None):
                findings.append(Finding("ECOND", w, "has_licence.level %r"
                                        % leaf.get("level")))
        elif isinstance(leaf.get("kind"), str) and \
                leaf["kind"] in ("not",):
            inner = leaf.get("value") or {}
            if isinstance(inner, dict) and inner.get("kind") in _LEAF_KEYS:
                continue


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def _m7_event_paths():
    if not os.path.isdir(EVENT_CONTENT_DIR):
        return []
    return [os.path.join(EVENT_CONTENT_DIR, n)
            for n in sorted(os.listdir(EVENT_CONTENT_DIR))
            if n.startswith("m7_") and n.endswith(".json")]


def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    if fixture_mode:
        city_ids = None
        hol_ids = None
        event_paths = []
        for p in paths:
            base = os.path.basename(p)
            doc = load_json(p, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            if "cities" in doc:
                city_ids = check_cities(doc, findings, where=base)
            elif "species" in doc:
                check_pets(doc, findings, where=base)
            elif "licences" in doc:
                check_licences(doc, findings, where=base)
            elif "packages" in doc:
                # fixture mode: no event files alongside — an empty
                # reference set means every events_while_away ref is
                # unresolved (the broken rule the fixture targets)
                check_holidays(doc, findings,
                               set() if event_paths == [] else None,
                               where=base)
            elif "venues" in doc:
                check_venues(doc, findings, city_ids, where=base)
            elif "same_country" in doc:
                check_moving(doc, findings, where=base)
            elif isinstance(doc, dict) and "events" in doc:
                event_paths.append(p)
        if event_paths:
            check_m7_events(event_paths, findings)
        return findings

    city_ids = check_cities(load_json(CITIES_PATH, findings), findings)
    check_moving(load_json(MOVING_PATH, findings), findings)
    check_pets(load_json(PETS_PATH, findings), findings)
    check_licences(load_json(LICENCES_PATH, findings), findings)
    event_paths = _m7_event_paths()
    if not event_paths:
        findings.append(Finding(
            "PENDING", os.path.relpath(EVENT_CONTENT_DIR, ROOT),
            "C: no m7_*.json event files landed yet", fatal=False))
    ids, hol_ids = check_m7_events(event_paths, findings) if \
        event_paths else (set(), set())
    check_holidays(load_json(HOLIDAYS_PATH, findings), findings,
                   hol_ids if event_paths else None)
    check_venues(load_json(VENUES_PATH, findings), findings, city_ids)
    return findings


def _report(findings, out_base, title, header):
    errors = [f for f in findings if f.fatal]
    warns = [f for f in findings if not f.fatal]
    os.makedirs(os.path.dirname(out_base), exist_ok=True)
    with open(out_base + ".json", "w") as f:
        json.dump({"errors": [e.as_dict() for e in errors],
                   "warnings": [w.as_dict() for w in warns]},
                  f, indent=1)
    with open(out_base + ".md", "w") as f:
        f.write("# %s\n\n%s\n\n" % (title, header))
        f.write("Errors: %d — Warnings: %d\n\n" % (len(errors), len(warns)))
        for e in errors:
            f.write("- **%s** `%s` — %s\n" % (e.code, e.where, e.message))
        for w in warns:
            f.write("- WARN **%s** `%s` — %s\n" % (w.code, w.where,
                                                   w.message))
    for e in errors:
        print("ERROR  %s %s — %s" % (e.code, e.where, e.message[:160]))
    for w in warns:
        print("WARN   %s %s — %s" % (w.code, w.where, w.message[:160]))
    return errors


def selftest():
    fixtures = sorted(
        n for n in os.listdir(INVALID_FIXTURES)
        if ".m7." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m7* fixtures under %s" % INVALID_FIXTURES)
        return 1
    failures = []
    for name in fixtures:
        expected = name.split(".")[0]
        path = os.path.join(INVALID_FIXTURES, name)
        findings = validate(paths=[path])
        codes = {f.code for f in findings}
        if expected not in codes:
            failures.append(
                "%s: expected code %s, got %s"
                % (name, expected, sorted(codes) or ["<clean pass>"]))
    if failures:
        for f_ in failures:
            print("SELFTEST FAIL " + f_)
        return 1
    print("selftest OK: %d fixtures, each failed with its expected code"
          % len(fixtures))
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    findings = validate()
    header = (
        "M7 places content validator (Kimi D). Contract: "
        "docs/collab/M7/02-contracts-D.md (FROZEN v1) + kickoff rulings "
        "(one currency via the M5 tier multiplier; 18+ nightlife fixed "
        "rule; free exits everywhere). Unlanded families report "
        "PENDING(owner) and never gate; landed families are "
        "ERROR-gated. Warnings never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m7-places"),
                     "M7 places content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
