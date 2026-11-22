"""M10 business & investing content data (Kimi C): business types,
the seeded fictional market, and rental content constants.

Data only — every load validates loudly. Business/portfolio/tenancy
STATE is A's env["business"] (features/business); these loaders never
touch an envelope. Honesty rules as loader data: revenue bands always
cover wages+overhead (revenue is never profit by construction), and
min_cash_to_start >= startup_cost (a business never forces a loan).
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

SECTORS = ("food", "services", "retail", "works")
INSTRUMENT_KINDS = ("fund", "shares")


class BusinessDataError(ValueError):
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

def load_businesses(reload=False):
    if reload:
        _cache.pop("businesses", None)
    return _load("businesses", _validate_businesses)


def businesses():
    return load_businesses()["businesses"]


def business(business_id):
    for b in businesses():
        if b["business_id"] == business_id:
            return b
    return None


def load_market(reload=False):
    if reload:
        _cache.pop("market", None)
    return _load("market", _validate_market)


def sectors():
    return dict(load_market()["sectors"])


def instruments():
    return list(load_market()["instruments"])


def instrument(instrument_id):
    for i in instruments():
        if i["instrument_id"] == instrument_id:
            return i
    return None


def load_rentals(reload=False):
    if reload:
        _cache.pop("rentals", None)
    return _load("rentals", _validate_rentals)


def tenant_names():
    return list(load_rentals()["tenant_names"])


def rent_constants():
    return {"rent_multiplier_of_upkeep":
            load_rentals()["rent_multiplier_of_upkeep"],
            "vacancy_chance": load_rentals()["vacancy_chance"],
            "default_lease_years": load_rentals()["default_lease_years"]}


# -------------------------------------------------------------- validation

def _require_str(d, key, what):
    if not isinstance(d.get(key), str) or not d[key]:
        raise BusinessDataError("%s: %s required" % (what, key))


def _validate_businesses(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise BusinessDataError("businesses: schema_version must be 1")
    items = d.get("businesses")
    if not isinstance(items, list) or len(items) < 6:
        raise BusinessDataError("businesses: need at least 6 types")
    ids = set()
    sectors_seen = set()
    for b in items:
        bid = b.get("business_id")
        if not isinstance(bid, str) or not bid:
            raise BusinessDataError("business missing business_id")
        if bid in ids:
            raise BusinessDataError("duplicate business_id %r" % bid)
        ids.add(bid)
        _require_str(b, "label", "business %r" % bid)
        _require_str(b, "description", "business %r" % bid)
        if b.get("sector") not in SECTORS:
            raise BusinessDataError("business %r: unknown sector" % bid)
        sectors_seen.add(b["sector"])
        cost = b.get("startup_cost")
        if not isinstance(cost, int) or cost <= 0:
            raise BusinessDataError("business %r: startup_cost" % bid)
        # the no-debt-trap guard: a business never forces a loan
        if not isinstance(b.get("min_cash_to_start"), int) \
                or b["min_cash_to_start"] < cost:
            raise BusinessDataError(
                "business %r: min_cash_to_start >= startup_cost "
                "(no forced loans)" % bid)
        if b.get("capital_min") != cost \
                or b.get("capital_max") != b["min_cash_to_start"]:
            raise BusinessDataError(
                "business %r: capital band must span "
                "[startup_cost, min_cash_to_start] (A validates "
                "founding capital against it)" % bid)
        if not isinstance(b.get("min_age"), int) or b["min_age"] < 18:
            raise BusinessDataError(
                "business %r: min_age 18 (contracts)" % bid)
        staff_lo = b.get("staff_min")
        staff_hi = b.get("staff_max")
        if not isinstance(staff_lo, int) or not isinstance(
                staff_hi, int) or staff_lo < 0 or staff_lo > staff_hi:
            raise BusinessDataError("business %r: staff bounds" % bid)
        wage = b.get("wage_per_staff_per_year")
        overhead = b.get("overhead_per_year")
        if not isinstance(wage, int) or wage < 0 \
                or not isinstance(overhead, int) or overhead < 0:
            raise BusinessDataError("business %r: wage/overhead" % bid)
        band = b.get("revenue_band_per_year")
        if (not isinstance(band, list) or len(band) != 2
                or not all(isinstance(x, int) for x in band)
                or band[0] >= band[1]):
            raise BusinessDataError("business %r: revenue band" % bid)
        # honesty as data: a well-run year CAN profit and a badly
        # run one CAN lose — the band must straddle the cost line
        costs_worst = overhead + wage * max(1, staff_hi)
        costs_best = overhead + wage * max(0, staff_lo)
        if not band[0] < costs_worst or not band[1] > costs_best:
            raise BusinessDataError(
                "business %r: the revenue band must straddle the "
                "cost line (a bad year loses, a good year profits)"
                % bid)
        chance = b.get("failure_chance")
        if not isinstance(chance, (int, float)) \
                or not 0 < chance < 0.3:
            raise BusinessDataError(
                "business %r: failure_chance in (0, 0.3)" % bid)
        sell = b.get("sell_value_band")
        if (not isinstance(sell, list) or len(sell) != 2
                or not all(isinstance(x, (int, float)) for x in sell)
                or not 0 < sell[0] < sell[1]):
            raise BusinessDataError("business %r: sell band" % bid)
    if sectors_seen != set(SECTORS):
        raise BusinessDataError("businesses: every sector needs a "
                                "business")


def _validate_market(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise BusinessDataError("market: schema_version must be 1")
    sectors = d.get("sectors")
    if not isinstance(sectors, dict) or set(sectors) != set(SECTORS):
        raise BusinessDataError("market: sectors must be exactly %s"
                                % sorted(SECTORS))
    for name, s in sectors.items():
        band = (s or {}).get("drift_per_year")
        if (not isinstance(band, list) or len(band) != 2
                or not all(isinstance(x, (int, float)) for x in band)
                or band[0] >= 0 or band[0] >= band[1]
                or band[1] > 0.5):
            raise BusinessDataError(
                "market: sector %s drift band must span negative to "
                "moderate positive" % name)
    items = d.get("instruments")
    if not isinstance(items, list) or len(items) < 3:
        raise BusinessDataError("market: need at least 3 instruments")
    ids = set()
    diversified = 0
    for i in items:
        iid = i.get("instrument_id")
        if not isinstance(iid, str) or not iid:
            raise BusinessDataError("instrument missing id")
        if iid in ids:
            raise BusinessDataError("duplicate instrument %r" % iid)
        ids.add(iid)
        _require_str(i, "label", "instrument %r" % iid)
        if i.get("kind") not in INSTRUMENT_KINDS:
            raise BusinessDataError("instrument %r: kind" % iid)
        secs = i.get("sectors")
        if not isinstance(secs, list) or not secs or any(
                s not in sectors for s in secs):
            raise BusinessDataError("instrument %r: sectors" % iid)
        if len(secs) > 1:
            diversified += 1
        fee = i.get("fee_per_trade")
        if not isinstance(fee, int) or fee < 0:
            raise BusinessDataError("instrument %r: fee" % iid)
        if not isinstance(i.get("min_age"), int) or i["min_age"] < 18:
            raise BusinessDataError("instrument %r: min_age 18" % iid)
    if diversified < 1:
        raise BusinessDataError("market: need a diversified fund")


def _validate_rentals(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise BusinessDataError("rentals: schema_version must be 1")
    names = d.get("tenant_names")
    if not isinstance(names, list) or len(names) < 12 or any(
            not isinstance(n, str) or not n.strip() for n in names):
        raise BusinessDataError("rentals: >= 12 original tenant names")
    if len(set(names)) != len(names):
        raise BusinessDataError("rentals: duplicate tenant names")
    mult = d.get("rent_multiplier_of_upkeep")
    if not isinstance(mult, (int, float)) or not 1.0 <= mult <= 6.0:
        raise BusinessDataError("rentals: rent multiplier 1..6")
    vac = d.get("vacancy_chance")
    if not isinstance(vac, (int, float)) or not 0 <= vac < 1:
        raise BusinessDataError("rentals: vacancy_chance [0, 1)")
    lease = d.get("default_lease_years")
    if not isinstance(lease, int) or not 1 <= lease <= 5:
        raise BusinessDataError("rentals: default lease 1..5")
