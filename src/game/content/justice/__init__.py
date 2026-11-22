"""M9 justice content data (Kimi C): crimes, court options, prison
activities and rehabilitation.

Data only — every load validates loudly, including the tone contract
as data (kickoff: original, non-glamorising, consequence-led; no
real-world how-to; minors are juvenile cases, never adult prison).
Case/custody/record STATE is A's env["justice"] (features/justice);
these loaders never touch an envelope.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

# Tone as data (D's validator WARN families, loader-enforced loud):
# method/how-to terms and glamor framing are forbidden in any C text.
TONE_BLOCKLIST = (
    "casing", "lock-pick", "lockpick", "disable the", "cut the wire",
    "alarm code", "security bypass", "stake out", "stakeout",
    "getaway", "clean getaway", "the score", "the haul",
    "easy money", "no witnesses", "master thief", "perfect crime",
)
CAREER_PATHS = ("office", "healthcare", "electrical")
REHAB_KINDS = ("compensation", "community", "apology_programme")


class JusticeDataError(ValueError):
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

def load_crimes(reload=False):
    if reload:
        _cache.pop("crimes", None)
    return _load("crimes", _validate_crimes)


def crimes():
    return load_crimes()["crimes"]


def crime(crime_id):
    for c in crimes():
        if c["crime_id"] == crime_id:
            return c
    return None


def load_court(reload=False):
    if reload:
        _cache.pop("court", None)
    return _load("court", _validate_court)


def defence_options():
    return list(load_court()["defence_options"])


def load_prison(reload=False):
    if reload:
        _cache.pop("prison", None)
    return _load("prison", _validate_prison)


def activities():
    return list(load_prison()["activities"])


def activity(activity_id):
    for a in activities():
        if a["activity_id"] == activity_id:
            return a
    return None


def rehab_kinds():
    return dict(load_prison()["rehab_kinds"])


# -------------------------------------------------------------- validation

def _tone_check(text, what):
    if not isinstance(text, str) or not text.strip():
        raise JusticeDataError("%s: required" % what)
    low = text.lower()
    for term in TONE_BLOCKLIST:
        if term in low:
            raise JusticeDataError(
                "%s: tone blocklist term %r (non-glamour / no-how-to "
                "rule)" % (what, term))


def _validate_crimes(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise JusticeDataError("crimes: schema_version must be 1")
    items = d.get("crimes")
    if not isinstance(items, list) or len(items) < 6:
        raise JusticeDataError("crimes: need at least 6 crimes")
    ids = set()
    for c in items:
        cid = c.get("crime_id")
        if not isinstance(cid, str) or not cid:
            raise JusticeDataError("crime missing crime_id: %r" % (c,))
        if cid in ids:
            raise JusticeDataError("duplicate crime_id %r" % cid)
        ids.add(cid)
        _tone_check(c.get("label"), "crime %r label" % cid)
        _tone_check(c.get("description"), "crime %r description" % cid)
        _tone_check(c.get("stakes"), "crime %r stakes" % cid)
        # the absolute juvenile rule: adult-crime rows are 18+
        if c.get("min_age", 0) < 18:
            raise JusticeDataError(
                "crime %r: min_age must be 18 (minors are juvenile "
                "cases only)" % cid)
        payoff = (c.get("payoff") or {}).get("money")
        if not isinstance(payoff, int) or not 0 < payoff <= 2000:
            raise JusticeDataError(
                "crime %r: payoff in 1..2000 (crime never out-earns "
                "lawful work)" % cid)
        chance = c.get("catch_chance")
        if not isinstance(chance, (int, float)) or not 0 < chance < 1:
            raise JusticeDataError("crime %r: catch_chance in (0,1)"
                                   % cid)
        band = c.get("sentence_band") or {}
        lo, hi = band.get("min_years"), band.get("max_years")
        if not isinstance(lo, int) or not isinstance(hi, int) \
                or lo < 0 or lo > hi:
            raise JusticeDataError("crime %r: sentence band" % cid)
        if not isinstance(band.get("parole_after"), int) \
                or not 0 <= band["parole_after"] <= hi:
            raise JusticeDataError("crime %r: parole_after" % cid)
        fine = c.get("fine_band") or {}
        if not isinstance(fine.get("min"), int) \
                or not isinstance(fine.get("max"), int) \
                or fine["min"] <= 0 or fine["min"] > fine["max"]:
            raise JusticeDataError("crime %r: fine band" % cid)
        reject = c.get("employer_reject") or []
        if any(p not in CAREER_PATHS for p in reject):
            raise JusticeDataError("crime %r: employer_reject paths"
                                   % cid)
        if c.get("rehab") not in REHAB_KINDS:
            raise JusticeDataError("crime %r: rehab kind" % cid)
        if c.get("requires_assignment") is not None \
                and not isinstance(c.get("requires_assignment"), bool):
            raise JusticeDataError("crime %r: requires_assignment bool"
                                   % cid)


def _validate_court(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise JusticeDataError("court: schema_version must be 1")
    options = d.get("defence_options")
    if not isinstance(options, list) or len(options) < 3:
        raise JusticeDataError("court: need >= 3 defence options")
    ids = set()
    free = 0
    for o in options:
        oid = o.get("option_id")
        if not isinstance(oid, str) or not oid:
            raise JusticeDataError("defence option missing id")
        if oid in ids:
            raise JusticeDataError("duplicate defence option %r" % oid)
        ids.add(oid)
        _tone_check(o.get("label"), "defence %r label" % oid)
        fee = o.get("fee")
        mit = o.get("mitigation")
        if not isinstance(fee, int) or fee < 0:
            raise JusticeDataError("defence %r: fee" % oid)
        if fee == 0:
            free += 1
        if not isinstance(mit, (int, float)) \
                or not 0 <= mit <= 0.4:
            raise JusticeDataError(
                "defence %r: mitigation in [0, 0.4]" % oid)
    if free < 2:
        raise JusticeDataError("court: self-representation must be "
                               "free (free exit)")
    base = d.get("conviction_base")
    if not isinstance(base, (int, float)) or not 0.5 <= base < 1:
        raise JusticeDataError("court: conviction_base in [0.5, 1)")


def _validate_prison(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise JusticeDataError("prison: schema_version must be 1")
    acts = d.get("activities")
    if not isinstance(acts, list) or len(acts) < 5:
        raise JusticeDataError("prison: need >= 5 activities")
    ids = set()
    for a in acts:
        aid = a.get("activity_id")
        if not isinstance(aid, str) or not aid:
            raise JusticeDataError("activity missing id")
        if aid in ids:
            raise JusticeDataError("duplicate activity %r" % aid)
        ids.add(aid)
        _tone_check(a.get("label"), "activity %r label" % aid)
        if not isinstance(a.get("effects"), dict):
            raise JusticeDataError("activity %r: effects" % aid)
        # no-hard-lock: prison activities are free
        if a.get("cost"):
            raise JusticeDataError(
                "activity %r: prison activities must be free" % aid)
        if not isinstance(a.get("rehab_progress"), int) \
                or not 0 <= a["rehab_progress"] <= 1:
            raise JusticeDataError("activity %r: rehab_progress 0..1"
                                   % aid)
    kinds = d.get("rehab_kinds")
    if not isinstance(kinds, dict) or set(kinds) != set(REHAB_KINDS):
        raise JusticeDataError("prison: rehab_kinds must be exactly %s"
                               % sorted(REHAB_KINDS))
    for kind, k in kinds.items():
        amount = k.get("amount_per_step")
        if not isinstance(amount, int) or amount < 0:
            raise JusticeDataError("rehab %s: amount_per_step" % kind)
        if not isinstance(k.get("steps_to_note"), int) \
                or k["steps_to_note"] < 1:
            raise JusticeDataError("rehab %s: steps_to_note" % kind)
