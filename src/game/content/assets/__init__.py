"""M5 assets content data (Kimi C): economy tiers, homes, cars,
possessions, loan and insurance product catalogues.

Data only — every load validates (content errors are loud, never
silent). Holdings/loans/tenancy state is A's `env["assets"]`; these
loaders never touch an envelope. C's rule actions and A's engine both
quote through this package's accessors so specs, dispatch and the
finance phase can never disagree on a price.
"""

import json
import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

_cache = {}

TIERS = ("high", "medium", "low")
CREDIT_BANDS = ("good", "fair", "poor")


class AssetsDataError(ValueError):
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

def load_tiers(reload=False):
    if reload:
        _cache.pop("economy_tiers", None)
    return _load("economy_tiers", _validate_tiers)


def tier_for_country(country):
    """Country name -> tier name (frozen COUNTRIES list; default_tier
    for anything unknown)."""
    tiers = load_tiers()["tiers"]
    for name, t in tiers.items():
        if country in t["countries"]:
            return name
    return load_tiers()["default_tier"]


def tier_multiplier(tier):
    tiers = load_tiers()["tiers"]
    if tier not in tiers:
        raise AssetsDataError("unknown economy tier %r" % (tier,))
    return float(tiers[tier]["multiplier"])


def country_multiplier(country):
    return tier_multiplier(tier_for_country(country))


def quote(base_price, country):
    """Tier-adjusted int price — the ONE price-variation rule (§1.1)."""
    _check_amount(base_price, "base_price")
    return max(1, int(round(base_price * country_multiplier(country))))


def load_homes(reload=False):
    if reload:
        _cache.pop("homes", None)
    return _load("homes", _validate_homes)


def homes():
    return load_homes()["listings"]


def home(home_id):
    for h in homes():
        if h["home_id"] == home_id:
            return h
    return None


def home_price(h, country):
    return quote(h["base_price"], country)


def home_rent(h, country):
    return quote(h["base_rent_per_year"], country)


def home_deposit(h, country):
    return home_rent(h, country) * h["deposit_months"] // 12


def load_cars(reload=False):
    if reload:
        _cache.pop("cars", None)
    return _load("cars", _validate_cars)


def cars():
    return load_cars()["cars"]


def car(car_id):
    for c in cars():
        if c["car_id"] == car_id:
            return c
    return None


def car_price(c, country, condition="new"):
    if condition == "new":
        return quote(c["base_price_new"], country)
    if condition == "used":
        return max(1, int(round(quote(c["base_price_new"], country)
                                * c["used_discount"])))
    raise AssetsDataError("unknown car condition %r" % (condition,))


def load_possessions(reload=False):
    if reload:
        _cache.pop("possessions", None)
    return _load("possessions", _validate_possessions)


def possessions():
    return load_possessions()["possessions"]


def possession(possession_id):
    for p in possessions():
        if p["possession_id"] == possession_id:
            return p
    return None


def load_loan_products(reload=False):
    if reload:
        _cache.pop("loan_products", None)
    return _load("loan_products", _validate_loan_products)


def loan_products():
    return load_loan_products()["products"]


def loan_product(product_id):
    for p in loan_products():
        if p["product_id"] == product_id:
            return p
    return None


def load_insurance_products(reload=False):
    if reload:
        _cache.pop("insurance_products", None)
    return _load("insurance_products", _validate_insurance_products)


def insurance_products():
    return load_insurance_products()["products"]


def insurance_product(product_id):
    for p in insurance_products():
        if p["product_id"] == product_id:
            return p
    return None


def car_premium(product, c, current_value, country):
    """Premium per year for a car: max(min_premium, value*rate_bp)
    plus a per-group surcharge, tier-adjusted. Shared by C's insure
    gate/spec and A's finance phase (one formula)."""
    base = max(product["min_premium"],
               int(round(current_value * product["rate_bp"] / 10000.0)))
    base += product["group_surcharge"] * (c["insurance_group"] - 1)
    return quote(base, country)


def credit_band(person, env):
    """Deterministic band for rate_bp_by_band: any active loan with a
    missed year -> poor; any active loan -> fair; otherwise good.
    Read-only; replaced by A if a richer credit model lands."""
    loans = ((env or {}).get("assets") or {}).get("loans") or {}
    band = "good"
    for loan in loans.values():
        if loan.get("status") != "active":
            continue
        if loan.get("missed_years", 0) > 0:
            return "poor"
        band = "fair"
    return band


def catalogue():
    """id -> display record for B's Assets tab (B never parses content
    JSON; A's projection carries state, this carries labels/constants)."""
    out = {}
    for h in homes():
        out[h["home_id"]] = {"label": h["label"], "category": "home",
                             "kind": "listing",
                             "tenure": list(h["tenure"])}
    for c in cars():
        out[c["car_id"]] = {"label": c["label"], "category": "car",
                            "kind": "car",
                            "class": c["class"]}
    for p in possessions():
        out[p["possession_id"]] = {"label": p["label"],
                                   "category": "possession",
                                   "kind": "possession",
                                   "possession_category": p["category"]}
    return out


# -------------------------------------------------------------- validation

def _check_amount(value, what):
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise AssetsDataError("%s must be a positive int: %r"
                              % (what, value))


def _require_str(d, key, what):
    if not isinstance(d.get(key), str) or not d[key]:
        raise AssetsDataError("%s: %s required" % (what, key))


def _validate_tiers(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("economy_tiers: schema_version must be 1")
    tiers = d.get("tiers")
    if not isinstance(tiers, dict) or set(tiers) != set(TIERS):
        raise AssetsDataError("economy_tiers: tiers must be exactly %s"
                              % sorted(TIERS))
    seen = []
    for name in TIERS:
        t = tiers[name]
        mult = t.get("multiplier")
        if not isinstance(mult, (int, float)) or mult <= 0:
            raise AssetsDataError("economy_tiers.%s: bad multiplier" % name)
        countries = t.get("countries")
        if not isinstance(countries, list) or not countries:
            raise AssetsDataError("economy_tiers.%s: countries required"
                                  % name)
        seen.extend(countries)
    if len(seen) != len(set(seen)):
        raise AssetsDataError("economy_tiers: a country in two tiers")
    # countries.py uses the translation builtin at module level; install
    # it into builtins the way the app's translation setup does.
    import builtins
    from src.lifesim_lib import translation as _translation
    builtins._ = _translation._
    from src.countries.countries import COUNTRIES
    frozen = set(str(c) for c in COUNTRIES)
    if set(seen) != frozen:
        raise AssetsDataError(
            "economy_tiers: must cover the frozen COUNTRIES list exactly "
            "(missing %s, extra %s)"
            % (sorted(frozen - set(seen))[:5],
               sorted(set(seen) - frozen)[:5]))
    if d.get("default_tier") not in tiers:
        raise AssetsDataError("economy_tiers: default_tier must be a tier")


_STYLES = {"studio", "flat", "terrace", "detached", "apartment"}
_CONDITIONS = {"fair", "good", "excellent"}
_TENURES = {"rent", "buy"}


def _validate_homes(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("homes: schema_version must be 1")
    listings = d.get("listings")
    if not isinstance(listings, list):
        raise AssetsDataError("homes: listings must be a list")
    ids = set()
    n_rent = n_buy = 0
    for h in listings:
        hid = h.get("home_id")
        if not isinstance(hid, str) or not hid:
            raise AssetsDataError("home missing home_id: %r" % (h,))
        if hid in ids:
            raise AssetsDataError("duplicate home_id %r" % hid)
        ids.add(hid)
        for key in ("label", "style", "condition"):
            _require_str(h, key, "home %r" % hid)
        if h["style"] not in _STYLES:
            raise AssetsDataError("home %r: bad style" % hid)
        if h["condition"] not in _CONDITIONS:
            raise AssetsDataError("home %r: bad condition" % hid)
        tenure = h.get("tenure")
        if not isinstance(tenure, list) or not tenure or any(
                t not in _TENURES for t in tenure):
            raise AssetsDataError("home %r: tenure must be non-empty "
                                  "subset of rent/buy" % hid)
        rent = h.get("base_rent_per_year")
        _check_amount(rent, "home %r base_rent_per_year" % hid)
        if "rent" in tenure:
            n_rent += 1
        if "buy" in tenure:
            n_buy += 1
            price = h.get("base_price")
            _check_amount(price, "home %r base_price" % hid)
            if not (rent * 8 < price < rent * 40):
                raise AssetsDataError(
                    "home %r: base_price must be between 8x and 40x the "
                    "yearly rent (got price=%d rent=%d)"
                    % (hid, price, rent))
        elif "base_price" in h:
            raise AssetsDataError("home %r: price without buy tenure" % hid)
        dep = h.get("deposit_months")
        if not isinstance(dep, int) or not 0 <= dep <= 3:
            raise AssetsDataError("home %r: deposit_months 0-3" % hid)
        bills = h.get("bills_estimate_per_year")
        if not isinstance(bills, int) or bills < 0:
            raise AssetsDataError("home %r: bills estimate invalid" % hid)
        if not isinstance(h.get("bedrooms"), int) or h["bedrooms"] < 0:
            raise AssetsDataError("home %r: bedrooms invalid" % hid)
        if not isinstance(h.get("min_age"), int) or h["min_age"] < 0:
            raise AssetsDataError("home %r: min_age invalid" % hid)
    if n_rent < 8 or n_buy < 8:
        raise AssetsDataError("homes: need at least 8 rent and 8 buy "
                              "listings (got %d rent, %d buy)"
                              % (n_rent, n_buy))


_CAR_CLASSES = {"city", "compact", "family", "estate", "van"}
_RELIABILITY = {"high", "medium", "low"}


def _validate_cars(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("cars: schema_version must be 1")
    cars_ = d.get("cars")
    if not isinstance(cars_, list) or len(cars_) < 8:
        raise AssetsDataError("cars: need at least 8 cars")
    ids = set()
    cheap_used = False
    for c in cars_:
        cid = c.get("car_id")
        if not isinstance(cid, str) or not cid:
            raise AssetsDataError("car missing car_id: %r" % (c,))
        if cid in ids:
            raise AssetsDataError("duplicate car_id %r" % cid)
        ids.add(cid)
        _require_str(c, "label", "car %r" % cid)
        if c.get("class") not in _CAR_CLASSES:
            raise AssetsDataError("car %r: bad class" % cid)
        _check_amount(c.get("base_price_new"), "car %r price" % cid)
        disc = c.get("used_discount")
        if not isinstance(disc, (int, float)) or not 0.2 < disc < 0.8:
            raise AssetsDataError("car %r: used_discount in (0.2, 0.8)"
                                  % cid)
        if int(round(c["base_price_new"] * disc)) < 2000:
            cheap_used = True
        upkeep = c.get("upkeep_per_year")
        if not isinstance(upkeep, int) or upkeep < 0:
            raise AssetsDataError("car %r: upkeep invalid" % cid)
        grp = c.get("insurance_group")
        if not isinstance(grp, int) or not 1 <= grp <= 5:
            raise AssetsDataError("car %r: insurance_group 1-5" % cid)
        if c.get("reliability") not in _RELIABILITY:
            raise AssetsDataError("car %r: bad reliability" % cid)
        bw = c.get("breakdown_weight")
        if not isinstance(bw, int) or not 1 <= bw <= 3:
            raise AssetsDataError("car %r: breakdown_weight 1-3" % cid)
        if not isinstance(c.get("min_age"), int) or c["min_age"] < 0:
            raise AssetsDataError("car %r: min_age invalid" % cid)
    if not cheap_used:
        raise AssetsDataError("cars: need one used car under 2000 base so "
                              "poor lives are not locked out of car "
                              "ownership")


_POSSESSION_CATEGORIES = {"instrument", "electronics", "sports",
                          "collection", "appliance"}


def _validate_possessions(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("possessions: schema_version must be 1")
    items = d.get("possessions")
    if not isinstance(items, list) or len(items) < 12:
        raise AssetsDataError("possessions: need at least 12 items")
    ids = set()
    cheap = 0
    for p in items:
        pid = p.get("possession_id")
        if not isinstance(pid, str) or not pid:
            raise AssetsDataError("possession missing id: %r" % (p,))
        if pid in ids:
            raise AssetsDataError("duplicate possession_id %r" % pid)
        ids.add(pid)
        _require_str(p, "label", "possession %r" % pid)
        if p.get("category") not in _POSSESSION_CATEGORIES:
            raise AssetsDataError("possession %r: bad category" % pid)
        _check_amount(p.get("base_price"), "possession %r price" % pid)
        if p["base_price"] < 150:
            cheap += 1
        dep = p.get("value_depreciation_per_year")
        if not isinstance(dep, (int, float)) or not 0 <= dep <= 0.5:
            raise AssetsDataError("possession %r: depreciation in "
                                  "[0, 0.5] (0 = appreciates)" % pid)
        if p.get("condition") not in _CONDITIONS:
            raise AssetsDataError("possession %r: bad condition" % pid)
        if not isinstance(p.get("min_age"), int) or p["min_age"] < 0:
            raise AssetsDataError("possession %r: min_age invalid" % pid)
    if cheap < 3:
        raise AssetsDataError("possessions: need at least 3 items under "
                              "150 base")


_LOAN_KINDS = {"personal", "car_loan", "mortgage"}


def _validate_loan_products(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("loan_products: schema_version must be 1")
    products = d.get("products")
    if not isinstance(products, list) or not products:
        raise AssetsDataError("loan_products: products required")
    ids = set()
    for p in products:
        pid = p.get("product_id")
        if not isinstance(pid, str) or not pid:
            raise AssetsDataError("loan product missing product_id")
        if pid in ids:
            raise AssetsDataError("duplicate product_id %r" % pid)
        ids.add(pid)
        _require_str(p, "label", "loan product %r" % pid)
        if p.get("kind") not in _LOAN_KINDS:
            raise AssetsDataError("loan product %r: bad kind" % pid)
        lo, hi = p.get("min_amount"), p.get("max_amount")
        _check_amount(lo, "product %r min_amount" % pid)
        _check_amount(hi, "product %r max_amount" % pid)
        if lo > hi:
            raise AssetsDataError("product %r: min > max" % pid)
        terms = p.get("term_years")
        if (not isinstance(terms, list) or not terms or any(
                not isinstance(t, int) or not 1 <= t <= 30 for t in terms)):
            raise AssetsDataError("product %r: term_years invalid" % pid)
        bands = p.get("rate_bp_by_band")
        if (not isinstance(bands, dict)
                or set(bands) != set(CREDIT_BANDS)
                or any(not isinstance(v, int) or not 1 <= v <= 10000
                       for v in bands.values())):
            raise AssetsDataError("product %r: rate_bp_by_band must cover "
                                  "%s with bp ints" % (pid, CREDIT_BANDS))
        if p["kind"] == "mortgage":
            frac = p.get("deposit_fraction")
            if not isinstance(frac, (int, float)) or not 0 < frac < 0.5:
                raise AssetsDataError("mortgage %r: deposit_fraction in "
                                      "(0, 0.5)" % pid)


def _validate_insurance_products(d):
    if not isinstance(d, dict) or d.get("schema_version") != 1:
        raise AssetsDataError("insurance_products: schema_version 1")
    products = d.get("products")
    if not isinstance(products, list) or not products:
        raise AssetsDataError("insurance_products: products required")
    ids = set()
    for p in products:
        pid = p.get("product_id")
        if not isinstance(pid, str) or not pid:
            raise AssetsDataError("insurance product missing product_id")
        if pid in ids:
            raise AssetsDataError("duplicate product_id %r" % pid)
        ids.add(pid)
        _require_str(p, "label", "insurance product %r" % pid)
        if p.get("kind") != "car_insurance":
            raise AssetsDataError("insurance product %r: kind must be "
                                  "car_insurance (M5 scope)" % pid)
        rate = p.get("rate_bp")
        if not isinstance(rate, int) or not 1 <= rate <= 2000:
            raise AssetsDataError("insurance product %r: rate_bp 1-2000"
                                  % pid)
        _check_amount(p.get("min_premium"),
                      "product %r min_premium" % pid)
        surcharge = p.get("group_surcharge")
        if not isinstance(surcharge, int) or surcharge < 0:
            raise AssetsDataError("insurance product %r: group_surcharge "
                                  ">= 0" % pid)
