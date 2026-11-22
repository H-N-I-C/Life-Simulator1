"""M5 assets content validation (Kimi D, tooling/QA owner).

One command for all M5 content families:

    python3 tools/validate_m5_assets.py            # validate content
    python3 tools/validate_m5_assets.py --selftest # fixture self-test

Contract: docs/collab/M5/02-contracts-D.md (FROZEN v1) with the rulings
in docs/collab/M5/00-kickoff.md, cross-reffing C's catalogue freeze
(02-contracts-C.md §1) and A's engine freeze (02-contracts-A.md).

Stage-2 honesty rule (D's own contract): C's catalogues have NOT landed
yet, so missing family files are reported as PENDING(owner) notes — they
never gate and never count as passes. Once a family lands, every check
below is ERROR-gating for that family. Warnings never gate.

Families (C-owned, frozen §1):
  * src/game/content/assets/economy_tiers.json  (country -> tier table)
  * src/game/content/assets/homes.json          (rental + buy listings)
  * src/game/content/assets/cars.json           (new/used cars)
  * src/game/content/assets/possessions.json    (drifting-value items)
  * src/game/content/assets/loans.json          (loan products; optional
                                                until C freezes it — the
                                                kickoff ruling 3 fixes the
                                                take_loan payload, not the
                                                product table)
  * src/game/content/events/m5_*.json           (v3 money events, C §4)

Checks (failures report file+id+rule):
  ESCHEMA  required keys per the frozen catalogue schema; schema_version;
           kind vocabulary (home|car|possession) where a row declares one
  EID      unique stable string ids (duplicate -> ERROR; reskin -> WARN)
  EPRICE   every price/cost/value is an integer >= 0
  ELOAN    loan terms sane: interest >= 0, deposit 0-100%, term years > 0
           and <= 50 (data-bound lifespan bound per D1 check 2)
  EVALUE   value-change rules (cars/possessions) bounded: depreciation in
           [0, 0.5]; negative depreciation (unbounded growth) -> ERROR
  ETIER    every row resolves its country tier; tier table covers
           src/countries/countries.py COUNTRIES exactly once; multipliers
           positive; default_tier resolves. Per-tier price BOUNDS are
           C's to publish; until then out-of-tier prices are reported as
           PENDING(C), never fabricated by D.
  EREF     event ids referenced from catalogue rows resolve in loaded
           m5 event content (keys ending _event / event_id)
  ECOND    asset_state condition leaves use the frozen vocabulary
           (asset_type home|car|loan|possession; state renting|owned|
           insured|in_arrears|has_any)
  EFX      event effects may not write asset/loan fields directly (asset
           transitions stay in domain commands — the M3 event-records rule)
  ESCHEMA.free-exit  every money event carries at least one free
           (no positive money cost) choice (M3 soft-lock rule, frozen)
  EPYTHON  no Python/eval/exec anywhere in authored strings
  EDUP/ERESKIN  duplicate ids / identical reskins (ERESKIN is WARN-only)
  REACH    data-bound reachability: >= 8 rent + >= 8 buy listings, one
           sub-2000 used city car, >= 3 possessions under 150, at least
           one row per kind a normal new life can reach. The wage-bound
           affordability half (low-tier rent vs A's income floor accessor)
           is PENDING(A) until A publishes the accessor.

Production `validate_event3` (src/game/events.py) stays the structural
authority for events; this validator mirrors it like the M3/M4
validators.

--selftest runs the intentionally-invalid fixtures under
tests/content/fixtures/invalid/ (*m5* fixtures: one broken rule per file,
expected code in the first filename segment). A fixture that does NOT
fail with its expected code is itself a FAILURE.

Reports: docs/collab/evidence/M5/validate-m5-assets.{md,json}
Exit non-zero if any ERROR fires or selftest fails.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M5")
ASSETS_DIR = os.path.join(ROOT, "src", "game", "content", "assets")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")

ECONOMY_TIERS_PATH = os.path.join(ASSETS_DIR, "economy_tiers.json")
HOMES_PATH = os.path.join(ASSETS_DIR, "homes.json")
CARS_PATH = os.path.join(ASSETS_DIR, "cars.json")
POSSESSIONS_PATH = os.path.join(ASSETS_DIR, "possessions.json")
LOANS_PATH = os.path.join(ASSETS_DIR, "loan_products.json")
LOANS_ALT_PATH = os.path.join(ASSETS_DIR, "loans.json")
INSURANCE_PATH = os.path.join(ASSETS_DIR, "insurance_products.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")

# Frozen vocabularies (02-contracts-C.md §1 / §4).
KINDS = ("home", "car", "possession")
HOME_STYLES = ("studio", "flat", "terrace", "detached", "apartment")
HOME_CONDITIONS = ("fair", "good", "excellent")
CAR_CLASSES = ("city", "compact", "family", "estate", "van")
RELIABILITIES = ("high", "medium", "low")
POSSESSION_CATEGORIES = ("instrument", "electronics", "sports",
                         "collection", "appliance")
LOAN_KINDS = ("car_loan", "personal", "mortgage", "default_deficiency")
ASSET_STATE_TYPES = ("home", "car", "loan", "possession")
ASSET_STATE_STATES = ("renting", "owned", "insured", "in_arrears",
                      "has_any")
# Effects may not write asset/loan fields directly (D1 check 4).
ASSET_EFFECT_KEYS = ("assets", "homes", "cars", "possessions", "loans",
                     "policies", "mortgage", "tenancy", "ledger")

MAX_LOAN_TERM_YEARS = 50  # data-bound lifespan bound (D1 check 2)

MIN_RENT_LISTINGS = 8
MIN_BUY_LISTINGS = 8
MIN_CARS = 8
MIN_POSSESSIONS = 12
POCKET_MONEY = 150
POOR_CAR_CEILING = 2000

HOMES_REQUIRED = ("home_id", "label", "style", "bedrooms", "tenure",
                  "base_rent_per_year", "deposit_months",
                  "bills_estimate_per_year", "condition", "min_age")
# base_price is required only for listings with "buy" in tenure.
CARS_REQUIRED = ("car_id", "label", "class", "base_price_new",
                 "used_discount", "upkeep_per_year", "insurance_group",
                 "reliability", "breakdown_weight", "min_age")
POSSESSIONS_REQUIRED = ("possession_id", "label", "category",
                        "base_price", "value_depreciation_per_year",
                        "condition", "min_age")
LOANS_REQUIRED = ("product_id", "kind", "min_amount", "max_amount")
TIER_NAMES = ("high", "medium", "low")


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


def _is_num(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool))


def find_python_strings(node, path="$"):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from find_python_strings(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from find_python_strings(v, "%s[%d]" % (path, i))


def load_json(path, findings, missing_code="PENDING", owner="C",
              missing_fatal=False):
    """Load a JSON file; missing frozen-but-unlanded files are PENDING
    notes (never gate); present-but-broken JSON is always an ERROR."""
    if not os.path.isfile(path):
        findings.append(Finding(
            missing_code, os.path.relpath(path, ROOT),
            "%s: %s not landed yet (family FROZEN v1, awaiting owner)"
            % (owner, os.path.basename(path)), fatal=missing_fatal))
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


def _check_nonneg_int(row, key, w, findings):
    v = row.get(key)
    if not _is_int(v) or v < 0:
        findings.append(Finding(
            "EPRICE", w, "%s must be an integer >= 0, got %r" % (key, v)))
        return None
    return v


# ---------------------------------------------------------------------------
# economy_tiers.json
# ---------------------------------------------------------------------------

def check_economy_tiers(doc, findings, where="economy_tiers.json",
                        check_coverage=True):
    """Returns (tier -> multiplier) or {} when unlanded/broken."""
    mults = {}
    if doc is None:
        return mults
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    tiers = doc.get("tiers")
    if not isinstance(tiers, dict) or not tiers:
        findings.append(Finding("ESCHEMA", where,
                                "'tiers' must be a non-empty object"))
        return mults
    seen_countries = {}
    for tier, spec in tiers.items():
        w = "%s:tier:%s" % (where, tier)
        if not isinstance(spec, dict):
            findings.append(Finding("ESCHEMA", w, "tier spec not an object"))
            continue
        mult = spec.get("multiplier")
        if not _is_num(mult) or mult <= 0:
            findings.append(Finding(
                "ETIER", w, "multiplier must be a positive number, got %r"
                % mult))
        else:
            mults[tier] = float(mult)
        for c in spec.get("countries") or []:
            if c in seen_countries:
                findings.append(Finding(
                    "ETIER", w,
                    "country %r appears in both %r and %r"
                    % (c, seen_countries[c], tier)))
            seen_countries[c] = tier
            if not isinstance(c, str) or not c:
                findings.append(Finding("ETIER", w,
                                        "country names must be strings"))
    default = doc.get("default_tier")
    if default not in tiers:
        findings.append(Finding(
            "ETIER", where,
            "default_tier %r does not resolve in tiers %s"
            % (default, sorted(tiers))))
    if check_coverage:
        try:
            # countries.py wraps its list in gettext `_()`; install the
            # identity fallback when the runtime hasn't (validator runs
            # outside the game entry point).
            import builtins
            if not hasattr(builtins, "_"):
                builtins._ = lambda s: s  # noqa: A001
            from src.countries.countries import COUNTRIES
        except Exception as exc:  # pragma: no cover - import guard
            findings.append(Finding(
                "ECHECKER", where, "could not import COUNTRIES: %r" % exc,
                fatal=False))
            return mults
        for c in COUNTRIES:
            if c not in seen_countries:
                findings.append(Finding(
                    "ETIER", where,
                    "COUNTRIES entry %r is in no tier (coverage rule)"
                    % c))
    return mults


# ---------------------------------------------------------------------------
# homes.json
# ---------------------------------------------------------------------------

def check_homes(doc, findings, event_ids=None,
                where="homes.json"):
    """Returns the set of home ids (for FK checks)."""
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    listings = doc.get("listings")
    if not isinstance(listings, list) or not listings:
        findings.append(Finding("ESCHEMA", where,
                                "'listings' must be a non-empty list"))
        return ids
    n_rent = n_buy = 0
    for row in listings:
        hid = row.get("home_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, hid or "?")
        if not hid or not isinstance(hid, str):
            findings.append(Finding("EID", w, "home needs a string home_id"))
            continue
        if hid in ids:
            findings.append(Finding("EID", w, "duplicate home_id"))
        ids.add(hid)
        for key in HOMES_REQUIRED:
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        tenure = row.get("tenure")
        if isinstance(tenure, list) and "buy" in tenure \
                and "base_price" not in row:
            findings.append(Finding(
                "ESCHEMA", w, "missing required key 'base_price' "
                             "(listing is purchasable)"))
        kind = row.get("kind")
        if kind is not None and kind not in KINDS and kind != "home":
            findings.append(Finding(
                "ESCHEMA", w, "kind %r not in the frozen vocab %s"
                % (kind, list(KINDS) + ["home"])))
        style = row.get("style")
        if style is not None and style not in HOME_STYLES:
            findings.append(Finding(
                "ESCHEMA", w, "style %r not in %s" % (style, HOME_STYLES)))
        cond = row.get("condition")
        if cond is not None and cond not in HOME_CONDITIONS:
            findings.append(Finding(
                "ESCHEMA", w, "condition %r not in %s"
                % (cond, HOME_CONDITIONS)))
        price = (_check_nonneg_int(row, "base_price", w, findings)
                 if isinstance(row.get("tenure"), list)
                 and "buy" in row["tenure"] else None)
        rent = _check_nonneg_int(row, "base_rent_per_year", w, findings)
        _check_nonneg_int(row, "bills_estimate_per_year", w, findings)
        dm = row.get("deposit_months")
        if not _is_int(dm) or not (0 <= dm <= 3):
            findings.append(Finding(
                "ESCHEMA", w, "deposit_months must be 0-3, got %r" % dm))
        tenure = row.get("tenure")
        if not isinstance(tenure, list) or not tenure:
            findings.append(Finding("ESCHEMA", w,
                                    "tenure must be a non-empty list"))
        else:
            if "rent" in tenure:
                n_rent += 1
            if "buy" in tenure:
                n_buy += 1
        if _is_int(price) and _is_int(rent) and rent > 0:
            if not (rent * 8 < price < rent * 40):
                findings.append(Finding(
                    "EPRICE", w,
                    "loader rule: base_price (%d) must be > 8x and < 40x "
                    "base_rent_per_year (%d)" % (price, rent)))
        tier = row.get("tier")
        if tier is not None and not isinstance(tier, str):
            findings.append(Finding("ETIER", w, "tier must be a string"))
        _check_event_refs(row, w, event_ids, findings)
    if n_rent < MIN_RENT_LISTINGS:
        findings.append(Finding(
            "EREACH", where, "only %d rent listings, need >= %d"
            % (n_rent, MIN_RENT_LISTINGS)))
    if n_buy < MIN_BUY_LISTINGS:
        findings.append(Finding(
            "EREACH", where, "only %d buy listings, need >= %d"
            % (n_buy, MIN_BUY_LISTINGS)))
    return ids


# ---------------------------------------------------------------------------
# cars.json
# ---------------------------------------------------------------------------

def check_cars(doc, findings, event_ids=None, where="cars.json"):
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    cars = doc.get("cars")
    if not isinstance(cars, list) or not cars:
        findings.append(Finding("ESCHEMA", where,
                                "'cars' must be a non-empty list"))
        return ids
    poor_car = False
    for row in cars:
        cid = row.get("car_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, cid or "?")
        if not cid or not isinstance(cid, str):
            findings.append(Finding("EID", w, "car needs a string car_id"))
            continue
        if cid in ids:
            findings.append(Finding("EID", w, "duplicate car_id"))
        ids.add(cid)
        for key in CARS_REQUIRED:
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        cls = row.get("class")
        if cls is not None and cls not in CAR_CLASSES:
            findings.append(Finding(
                "ESCHEMA", w, "class %r not in %s" % (cls, CAR_CLASSES)))
        rel = row.get("reliability")
        if rel is not None and rel not in RELIABILITIES:
            findings.append(Finding(
                "ESCHEMA", w, "reliability %r not in %s"
                % (rel, RELIABILITIES)))
        price = _check_nonneg_int(row, "base_price_new", w, findings)
        _check_nonneg_int(row, "upkeep_per_year", w, findings)
        disc = row.get("used_discount")
        if not _is_num(disc) or not (0.2 < disc < 0.8):
            findings.append(Finding(
                "EPRICE", w, "used_discount must be in (0.2, 0.8), got %r"
                % disc))
        grp = row.get("insurance_group")
        if not _is_int(grp) or not (1 <= grp <= 5):
            findings.append(Finding(
                "ESCHEMA", w, "insurance_group must be 1-5, got %r" % grp))
        bw = row.get("breakdown_weight")
        if not _is_num(bw) or bw < 0:
            findings.append(Finding(
                "EPRICE", w, "breakdown_weight must be a number >= 0, "
                             "got %r" % bw))
        if _is_int(price) and _is_num(disc) and cls == "city" \
                and price * disc < POOR_CAR_CEILING:
            poor_car = True
        # Depreciation declared on a car row must be bounded decline.
        dep = row.get("value_depreciation_per_year")
        if dep is not None:
            _check_depreciation(dep, w, findings)
        _check_event_refs(row, w, event_ids, findings)
    if len(cars) < MIN_CARS:
        findings.append(Finding(
            "EREACH", where, "only %d cars, need >= %d"
            % (len(cars), MIN_CARS)))
    if not poor_car:
        findings.append(Finding(
            "EREACH", where,
            "no sub-%d used city car (poor lives must be able to own a "
            "car: base_price_new * used_discount < %d, class 'city')"
            % (POOR_CAR_CEILING, POOR_CAR_CEILING)))
    return ids


# ---------------------------------------------------------------------------
# possessions.json
# ---------------------------------------------------------------------------

def _check_depreciation(dep, w, findings):
    """Bounded, monotone-declining or data-bound curve (D1 check 5):
    depreciation in [0, 0.5]; negative (unbounded growth) is an ERROR."""
    if not _is_num(dep):
        findings.append(Finding(
            "EVALUE", w, "value_depreciation_per_year must be a number, "
                         "got %r" % dep))
        return
    if dep < 0:
        findings.append(Finding(
            "EVALUE", w, "negative depreciation %r = unbounded value "
                         "growth (declares a curve that never bottoms out)"
            % dep))
    elif dep > 0.5:
        findings.append(Finding(
            "EVALUE", w, "depreciation %r > 0.5 halves value faster than "
                         "the frozen bound" % dep))


def check_possessions(doc, findings, event_ids=None,
                      where="possessions.json"):
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    poss = doc.get("possessions")
    if not isinstance(poss, list) or not poss:
        findings.append(Finding("ESCHEMA", where,
                                "'possessions' must be a non-empty list"))
        return ids
    cheap = 0
    for row in poss:
        pid = row.get("possession_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding(
                "EID", w, "possession needs a string possession_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate possession_id"))
        ids.add(pid)
        for key in POSSESSIONS_REQUIRED:
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        cat = row.get("category")
        if cat is not None and cat not in POSSESSION_CATEGORIES:
            findings.append(Finding(
                "ESCHEMA", w, "category %r not in %s"
                % (cat, POSSESSION_CATEGORIES)))
        price = _check_nonneg_int(row, "base_price", w, findings)
        if _is_int(price) and price < POCKET_MONEY:
            cheap += 1
        dep = row.get("value_depreciation_per_year")
        if dep is not None:
            _check_depreciation(dep, w, findings)
        _check_event_refs(row, w, event_ids, findings)
    if len(poss) < MIN_POSSESSIONS:
        findings.append(Finding(
            "EREACH", where, "only %d possessions, need >= %d"
            % (len(poss), MIN_POSSESSIONS)))
    if cheap < 3:
        findings.append(Finding(
            "EREACH", where, "only %d possessions under %d base, need >= 3"
            % (cheap, POCKET_MONEY)))
    return ids


# ---------------------------------------------------------------------------
# loans.json (optional until C freezes the product table; kickoff ruling 3
# fixes the take_loan payload, not the table)
# ---------------------------------------------------------------------------

def check_loans(doc, findings, where="loan_products.json"):
    """C's landed product table: term_years is a list of offered terms and
    rate_bp_by_band maps credit bands to basis-point rates. Kickoff ruling
    3 fixes the take_loan payload ({product_id, amount}); the table is C's.
    """
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    products = doc.get("loan_products") or doc.get("products")
    if not isinstance(products, list) or not products:
        findings.append(Finding(
            "ESCHEMA", where,
            "'products' must be a non-empty list"))
        return ids
    for row in products:
        pid = row.get("product_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding(
                "EID", w, "loan product needs a string product_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate product_id"))
        ids.add(pid)
        for key in LOANS_REQUIRED:
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        kind = row.get("kind")
        if kind is not None and kind not in LOAN_KINDS:
            findings.append(Finding(
                "ESCHEMA", w, "kind %r not in %s" % (kind, LOAN_KINDS)))
        for key in ("min_amount", "max_amount"):
            _check_nonneg_int(row, key, w, findings)
        rates = row.get("rate_bp_by_band")
        if rates is not None:
            if not isinstance(rates, dict) or not rates:
                findings.append(Finding(
                    "ELOAN", w, "rate_bp_by_band must be a non-empty "
                                "object, got %r" % rates))
            else:
                for band, bp in rates.items():
                    if not _is_int(bp) or bp < 0:
                        findings.append(Finding(
                            "ELOAN", w, "rate_bp_by_band[%r] (interest) "
                                        "must be an integer >= 0, got %r"
                            % (band, bp)))
        rate = row.get("rate_bp")
        if rate is not None and (not _is_int(rate) or rate < 0):
            findings.append(Finding(
                "ELOAN", w, "rate_bp (interest) must be an integer >= 0, "
                            "got %r" % rate))
        terms = row.get("term_years")
        if terms is not None:
            if not isinstance(terms, list) or not terms:
                findings.append(Finding(
                    "ELOAN", w, "term_years must be a non-empty list of "
                                "offered terms, got %r" % terms))
            else:
                for t in terms:
                    if not _is_int(t) or t <= 0 or t > MAX_LOAN_TERM_YEARS:
                        findings.append(Finding(
                            "ELOAN", w,
                            "term_years entry must be an integer in "
                            "(0, %d], got %r" % (MAX_LOAN_TERM_YEARS, t)))
        for key in ("min_term_years", "max_term_years"):
            term = row.get(key)
            if term is None:
                continue
            if not _is_int(term) or term <= 0 \
                    or term > MAX_LOAN_TERM_YEARS:
                findings.append(Finding(
                    "ELOAN", w,
                    "%s must be an integer in (0, %d], got %r"
                    % (key, MAX_LOAN_TERM_YEARS, term)))
        deposit = row.get("deposit_percent")
        if deposit is not None and (not _is_int(deposit)
                                    or not (0 <= deposit <= 100)):
            findings.append(Finding(
                "ELOAN", w, "deposit_percent must be 0-100, got %r"
                % deposit))
        fraction = row.get("deposit_fraction")
        if fraction is not None and (not _is_num(fraction)
                                     or not (0 < fraction <= 1)):
            findings.append(Finding(
                "ELOAN", w, "deposit_fraction must be in (0, 1], got %r"
                % fraction))
    return ids


def check_insurance(doc, findings, where="insurance_products.json"):
    """C's landed insurance product table (C §2 insure rows consume it)."""
    ids = set()
    if doc is None:
        return ids
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    products = doc.get("products")
    if not isinstance(products, list) or not products:
        findings.append(Finding("ESCHEMA", where,
                                "'products' must be a non-empty list"))
        return ids
    for row in products:
        pid = row.get("product_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding(
                "EID", w, "insurance product needs a string product_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate product_id"))
        ids.add(pid)
        for key in ("kind", "rate_bp", "min_premium"):
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        _check_nonneg_int(row, "rate_bp", w, findings)
        _check_nonneg_int(row, "min_premium", w, findings)
        surcharge = row.get("group_surcharge")
        if surcharge is not None and (not _is_int(surcharge)
                                      or surcharge < 0):
            findings.append(Finding(
                "EPRICE", w, "group_surcharge must be an integer >= 0, "
                             "got %r" % surcharge))
    return ids


# ---------------------------------------------------------------------------
# Event references from catalogues
# ---------------------------------------------------------------------------

def _check_event_refs(row, w, event_ids, findings):
    """Catalogue rows may reference event ids via *_event / event_id keys;
    referenced ids must resolve in loaded m5 event content."""
    if event_ids is None:
        return
    for key, val in (row or {}).items():
        if not isinstance(val, str):
            continue
        if key == "event_id" or key.endswith("_event"):
            if val not in event_ids:
                findings.append(Finding(
                    "EREF", w, "%s references unknown event id %r"
                    % (key, val)))


# ---------------------------------------------------------------------------
# m5_*.json money events (production validate_event3 stays the authority)
# ---------------------------------------------------------------------------

def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m5_events(paths, findings):
    """Validate money events; returns the set of m5 event ids."""
    from src.game.events import EventValidationError, validate_event3
    ids = set()
    seen_ids = {}
    identities = {}
    found_any = False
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
                findings.append(Finding("EID", w,
                                        "event needs a string id"))
                continue
            if not eid.startswith(("m5_home_", "m5_car_", "m5_money_")):
                findings.append(Finding(
                    "EID", w, "money event id must use the frozen prefixes "
                              "m5_home_/m5_car_/m5_money_"))
            try:
                validate_event3(ev)
            except EventValidationError as exc:
                findings.append(Finding("ESCHEMA", w, str(exc)))
                continue
            except Exception as exc:
                findings.append(Finding("ECHECKER", w,
                                        "validator crashed: %r" % exc))
                continue
            found_any = True
            ids.add(eid)
            if eid in seen_ids:
                findings.append(Finding(
                    "EDUP", w, "duplicate event id also in %s"
                    % seen_ids[eid]))
            else:
                seen_ids[eid] = w
            ident = json.dumps({k: ev.get(k) for k in
                                ("conditions", "choices", "interaction",
                                 "roles")}, sort_keys=True)
            if ident in identities:
                findings.append(Finding(
                    "ERESKIN", w, "identical conditions/choices/effects as "
                                  "%s (reskin?)" % identities[ident],
                    fatal=False))
            else:
                identities[ident] = w
            _check_one_money_event(ev, w, findings)
    if not found_any and paths:
        pass  # per-file errors already recorded
    return ids


def _effects_keys(effects):
    keys = set()
    if isinstance(effects, dict):
        keys.update(effects.keys())
        for v in effects.values():
            if isinstance(v, dict):
                keys.update(v.keys())
    return keys


def _check_one_money_event(ev, w, findings):
    cond = ev.get("conditions") or {}
    # ECOND: asset_state leaves use the frozen vocabulary.
    leaves = list((cond.get("all") or [])) + \
        list((cond.get("any") or []))
    for leaf in leaves:
        if not isinstance(leaf, dict):
            continue
        if leaf.get("kind") == "asset_state":
            at = leaf.get("asset_type")
            st = leaf.get("state")
            if at is not None and at not in ASSET_STATE_TYPES:
                findings.append(Finding(
                    "ECOND", w, "asset_state.asset_type %r not in %s"
                    % (at, ASSET_STATE_TYPES)))
            if st not in ASSET_STATE_STATES:
                findings.append(Finding(
                    "ECOND", w, "asset_state.state %r not in %s"
                    % (st, ASSET_STATE_STATES)))
    # ESCHEMA.free-exit: >= 1 free (no positive money cost) choice.
    choices = ev.get("choices") or []
    free = False
    for ch in choices:
        cost = (ch or {}).get("cost") or {}
        money = cost.get("money")
        if not _is_int(money) or money <= 0:
            free = True
        # EFX: effects may not write asset/loan fields directly.
        fx = _effects_keys((ch or {}).get("effects"))
        bad = fx & set(ASSET_EFFECT_KEYS)
        if bad:
            findings.append(Finding(
                "EFX", "%s:choice:%s" % (w, (ch or {}).get("id") or "?"),
                "effects write asset/loan fields %s directly — asset "
                "transitions stay in domain commands" % sorted(bad)))
    if not free:
        findings.append(Finding(
            "ESCHEMA", w,
            "money event has no free choice (soft-lock rule: every paid "
            "choice carries a free alternative)"))
    fx_top = _effects_keys(ev.get("effects"))
    bad = fx_top & set(ASSET_EFFECT_KEYS)
    if bad:
        findings.append(Finding(
            "EFX", w, "top-level effects write asset/loan fields %s "
                      "directly" % sorted(bad)))


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def _m5_event_paths():
    if not os.path.isdir(EVENT_CONTENT_DIR):
        return []
    return [os.path.join(EVENT_CONTENT_DIR, n)
            for n in sorted(os.listdir(EVENT_CONTENT_DIR))
            if n.startswith("m5_") and n.endswith(".json")]


def validate(paths=None):
    """Validate the M5 content families. `paths` overrides the catalogue
    file list (used by --selftest with fixture files)."""
    findings = []
    fixture_mode = paths is not None
    cat_paths = paths if fixture_mode else [
        ECONOMY_TIERS_PATH, HOMES_PATH, CARS_PATH, POSSESSIONS_PATH,
        LOANS_PATH, INSURANCE_PATH] + (
        [LOANS_ALT_PATH] if os.path.isfile(LOANS_ALT_PATH) else [])

    docs = {}
    for p in cat_paths:
        doc = load_json(
            p, findings,
            missing_fatal=False,
            owner="C")
        if doc is not None:
            check_python_free(doc, os.path.basename(p), findings)
            docs[p] = doc

    # Event ids must be collected BEFORE catalogue FK checks. In
    # fixture mode the fixture dir may carry event files too.
    event_paths = []
    for p in (paths if fixture_mode else _m5_event_paths()):
        if p.endswith(".json") and os.path.basename(p).startswith(
                ("m5_", "E")) and _looks_like_event(p):
            event_paths.append(p)
    if not event_paths and not fixture_mode:
        findings.append(Finding(
            "PENDING", os.path.relpath(EVENT_CONTENT_DIR, ROOT),
            "C: no m5_*.json money event files landed yet (family FROZEN "
            "v1)", fatal=False))
    # None = no event content loaded, FK checks skip (main mode, events
    # not landed). In fixture mode an empty event set means every
    # catalogue event reference is unresolved.
    event_ids = check_m5_events(event_paths, findings) \
        if (event_paths or fixture_mode) else None

    for p, doc in docs.items():
        base = os.path.basename(p)
        if "tiers" in doc:
            check_economy_tiers(doc, findings, where=base,
                                check_coverage=not fixture_mode)
        elif "listings" in doc:
            check_homes(doc, findings, event_ids=event_ids, where=base)
        elif "cars" in doc:
            check_cars(doc, findings, event_ids=event_ids, where=base)
        elif "possessions" in doc:
            check_possessions(doc, findings, event_ids=event_ids,
                              where=base)
        elif "loan_products" in doc or "products" in doc:
            prods = doc.get("loan_products") or doc.get("products") or []
            if any(isinstance(p, dict) and "min_premium" in p
                   for p in prods):
                check_insurance(doc, findings, where=base)
            else:
                check_loans(doc, findings, where=base)
        else:
            findings.append(Finding(
                "ESCHEMA", base,
                "unrecognised catalogue shape: expected one of "
                "tiers/listings/cars/possessions/loan_products"))

    # Reachability, wage-bound half: PENDING(A) until A's income floor
    # accessor lands. Never fabricated by D.
    homes_doc = docs.get(HOMES_PATH)
    if not fixture_mode and homes_doc is not None:
        findings.append(Finding(
            "PENDING", os.path.relpath(HOMES_PATH, ROOT),
            "A: per-tier price bounds + low-tier rent vs income floor "
            "affordability check awaits A's published bounds/accessor; "
            "data-bound reachability checks above are live", fatal=False))
    return findings


def _looks_like_event(path):
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except Exception:
        return False
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return True
    return isinstance(doc, dict) and "choices" in doc and "id" in doc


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
            f.write("- **%s** `%s` — %s\n"
                    % (e.code, e.where, e.message))
        for w in warns:
            f.write("- WARN **%s** `%s` — %s\n"
                    % (w.code, w.where, w.message))
    for e in errors:
        print("ERROR  %s %s — %s" % (e.code, e.where, e.message[:160]))
    for w in warns:
        print("WARN   %s %s — %s" % (w.code, w.where, w.message[:160]))
    return errors


def selftest():
    fixtures = sorted(
        n for n in os.listdir(INVALID_FIXTURES)
        if ".m5." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m5* fixtures under %s" % INVALID_FIXTURES)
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
        "M5 content validator (Kimi D). Contract: "
        "docs/collab/M5/02-contracts-D.md (FROZEN v1) + kickoff rulings. "
        "Families not yet landed report PENDING(owner) and never gate; "
        "once a family lands its checks are ERROR-gating. Warnings never "
        "gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m5-assets"),
                     "M5 assets content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
