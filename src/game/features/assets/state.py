"""M5 assets envelope + appliers (A-owned, FROZEN contract §2).

`env["assets"]` is a validated versioned dict (schema_version 1). The
appliers in this module are the ONLY asset/loan mutators; every money
movement posts through the one ledger authority with the frozen
occurrence keys from 02-contracts-A.md. Typed errors exactly like
M3/M4: ValueError -> 400, PermissionError -> 409.
"""

import zlib

from src.game.finance import Ledger

SCHEMA_VERSION = 1

# -- A-owned phase config (D validator input) --------------------------------
# Consumed by the finance phase (phase.py) and the appliers. C's
# catalogues carry base prices; these tables carry the engine-side
# per-tier upkeep, depreciation and drift constants.

HOME_TIER_UPKEEP_PER_YEAR = {   # utilities + maintenance, owned homes
    "high": 5200, "mid": 3600, "low": 1800,
}
# per-tier yearly market drift band (percent, inclusive, deterministic hash)
HOME_TIER_DRIFT = {
    "high": (-2, 4), "mid": (-3, 3), "low": (-4, 2),
}
# car depreciation rate (fraction of value per year) by condition band
CAR_DEPRECIATION_BY_CONDITION = (
    (70, 0.04), (40, 0.07), (0, 0.10),
)
CAR_UPKEEP_BASE_PER_YEAR = 650
# car upkeep condition multiplier (fraction of base)
CAR_UPKEEP_FACTOR_BY_CONDITION = (
    (80, 0.7), (50, 1.0), (0, 1.4),
)
# possession yearly value drift by category (fraction)
POSSESSION_DRIFT_BY_CATEGORY = {
    "electronics": -0.10, "instrument": -0.05, "sports": -0.07,
    "collection": 0.03, "appliance": -0.08,
}
POSSESSION_DRIFT_JITTER = 0.02
LATE_FEE = 250
MISSES_BEFORE_DEFAULT = 3
FEE_RATE_DIV = 50         # purchase fee = max(MIN_FEE, price // FEE_RATE_DIV)
MIN_PURCHASE_FEE = 500

LOAN_KINDS = ("car_loan", "personal", "mortgage", "default_deficiency")
HOME_STATUSES = ("owned", "rented", "repossessed", "sold")
LOAN_STATUSES = ("active", "paid_off", "defaulted")


def _det_hash(*parts):
    """Deterministic hash (stable across runs — NOT builtin hash())."""
    return zlib.crc32(":".join(str(p) for p in parts).encode("utf-8"))


def new_assets_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "repay_next_num": 1,
            "homes": {}, "cars": {}, "possessions": {},
            "loans": {}, "policies": {}}


def ensure(env):
    """Return the validated assets envelope, normalizing an absent one to
    the empty state (pre-M5 saves validate to the empty envelope)."""
    assets = env.get("assets")
    if assets is None:
        assets = new_assets_state()
        env["assets"] = assets
    _validate(assets)
    return assets


def _validate(a):
    if not isinstance(a, dict) \
            or a.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(a.get("next_num"), int):
        raise ValueError("assets envelope has an invalid schema_version")
    # M5 amendment (Claude ruling): manual repay legs use their own
    # per-call occurrence counter, undo-safe via the snapshot
    if not isinstance(a.get("repay_next_num"), int):
        a["repay_next_num"] = 1
    for key in ("homes", "cars", "possessions", "loans", "policies"):
        if not isinstance(a.get(key), dict):
            raise ValueError(f"assets.{key} must be a dict")
    for hid, h in a["homes"].items():
        if not isinstance(h, dict) or h.get("asset_id") != hid:
            raise ValueError("assets.homes entry")
        if h.get("status") not in HOME_STATUSES:
            raise ValueError("home status")
    for lid, l in a["loans"].items():
        if not isinstance(l, dict) or l.get("loan_id") != lid:
            raise ValueError("assets.loans entry")
        if l.get("kind") not in LOAN_KINDS:
            raise ValueError("loan kind")
        if l.get("status") not in LOAN_STATUSES:
            raise ValueError("loan status")
        for field in ("principal_original", "principal_remaining",
                      "annual_rate_bp", "payment_per_year", "missed_years"):
            if not isinstance(l.get(field), int):
                raise ValueError(f"loan {field}")


def _next_id(a, prefix):
    n = a["next_num"]
    a["next_num"] = n + 1
    return f"{prefix}_{n}"


def _owner(person):
    return person.person_id


# -- affordability / quoting (shared by C's gates and dispatch) --------------

def affordable(env, person, amount):
    """Cash affordability check (the single source for gates)."""
    return isinstance(amount, int) and amount >= 0 \
        and person.money >= amount


def quote(base_price, tier_multiplier=1.0):
    """Tier-adjusted integer price (the single quote for specs+dispatch)."""
    if not isinstance(base_price, int) or base_price < 0:
        raise ValueError("base price must be a non-negative int")
    return max(0, round(base_price * tier_multiplier))


def purchase_fee(price):
    return max(MIN_PURCHASE_FEE, price // FEE_RATE_DIV)


# -- ledger helpers ----------------------------------------------------------

def _ledger(env):
    return Ledger(env)


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"t_{env['revision']:06d}"


def _post(env, person, entry, entries=None):
    """Post one leg through the one authority; rolls back on failure when
    part of a batch (`entries`)."""
    if entries is not None:
        entries.append(entry)
        return
    _ledger(env).post_many(_turn(env), person.age, [entry])


def _require_owner(record, person):
    # M12: office-held crown estates are institutional records; reject
    # BEFORE the legacy `owner_id is None` wildcard so they can never be
    # sold, used as loan collateral or privately insured.
    if record.get("office_held"):
        raise PermissionError(
            "crown estates are held by the crown and cannot be sold, "
            "mortgaged or insured privately")
    if record.get("owner_id") not in (None, person.person_id):
        raise PermissionError("this asset belongs to someone else")


# -- appliers (the ONLY asset/loan mutators) ---------------------------------

def acquire_home(env, person, *, home_id=None, label=None, tier="mid",
                 price, funding="cash", mortgage=None):
    """Buy a home. `price` is the tier-adjusted int. funding="cash" posts
    one purchase leg (price + fees); funding={"mortgage": {principal,
    rate_bp, term_years, payment_per_year}} creates the loan record and
    posts the loan_borrow leg for the principal; the purchase leg covers
    deposit + fees and shares the leg group. Affordability for the
    deposit+fees (or full cash price) is validated BEFORE any leg."""
    a = ensure(env)
    if not isinstance(price, int) or price <= 0:
        raise ValueError("price must be a positive int")
    if tier not in HOME_TIER_UPKEEP_PER_YEAR:
        raise ValueError(f"unknown home tier: {tier}")
    if isinstance(funding, dict):
        mortgage = funding.get("mortgage")
        funding = "mortgage" if mortgage else "cash"
    fee = purchase_fee(price)
    entries = []
    if funding == "cash":
        total = price + fee
        if not affordable(env, person, total):
            raise PermissionError(
                f"this home costs ${total} and you have ${person.money}")
    elif funding == "mortgage":
        for field in ("principal", "annual_rate_bp", "term_years",
                      "payment_per_year"):
            if not isinstance(mortgage.get(field), int) or \
                    isinstance(mortgage[field], bool):
                raise ValueError(f"mortgage.{field} must be an int")
        principal = mortgage["principal"]
        if principal <= 0 or principal >= price:
            raise ValueError("mortgage principal must be positive and "
                             "below the price")
        deposit = price - principal + fee
        if not affordable(env, person, deposit):
            raise PermissionError(
                f"the deposit and fees are ${deposit} and you have "
                f"${person.money}")
    else:
        raise ValueError("funding must be 'cash' or {'mortgage': {...}}")

    asset_id = _next_id(a, "h")
    group_id = f"buy:{asset_id}"
    loan_id = None
    if funding == "mortgage":
        loan_id = _next_id(a, "l")
        a["loans"][loan_id] = {
            "loan_id": loan_id, "kind": "mortgage",
            "principal_original": principal,
            "principal_remaining": principal,
            "annual_rate_bp": mortgage["annual_rate_bp"],
            "term_years": mortgage["term_years"],
            "payment_per_year": mortgage["payment_per_year"],
            "secured_by": asset_id,
            "start_turn": _turn(env), "status": "active",
            "missed_years": 0, "owner_id": _owner(person),
        }
        _post(env, person, {
            "phase": "finance", "occurrence_id": f"fin:borrow:{loan_id}:0",
            "account_owner_id": _owner(person), "category": "loan_borrow",
            "amount": principal,
            "description": f"Mortgage drawdown: {label or home_id}",
            "group_id": group_id}, entries)
    _post(env, person, {
        "phase": "finance",
        "occurrence_id": f"fin:buy:{asset_id}",
        "account_owner_id": _owner(person), "category": "expenses",
        # frozen contract: the buy leg is ALWAYS -(price + fees); the
        # mortgage principal arrives through its own loan_borrow leg —
        # netting the principal out of the buy leg would manufacture
        # cash (D money-conservation probe)
        "amount": -(price + fee),
        "description": f"Purchase: {label or home_id} (+fees)",
        "group_id": group_id}, entries)
    _ledger(env).post_many(_turn(env), person.age, entries)
    a["homes"][asset_id] = {
        "asset_id": asset_id, "label": label or str(home_id),
        "catalogue_id": home_id, "tier": tier, "status": "owned",
        "current_value": price, "condition": 70,
        "mortgage_id": loan_id, "tenancy": None,
        "owner_id": _owner(person)}
    return asset_id


def take_loan(env, person, *, amount, kind, term_years, rate_bp,
              secured_by=None, product=None):
    """Draw down a loan. C's loan-product data bounds amount/term/rate:
    `product` = {min_amount, max_amount, min_term_years, max_term_years,
    rate_bp}; when given, amount/term/rate must match it. One
    loan_borrow leg."""
    a = ensure(env)
    if kind not in LOAN_KINDS or kind == "default_deficiency":
        raise ValueError("invalid loan kind")
    for field, value in (("amount", amount), ("term_years", term_years),
                         ("rate_bp", rate_bp)):
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"{field} must be an int")
    if amount <= 0 or term_years <= 0 or rate_bp < 0:
        raise ValueError("amount/term/rate out of range")
    if product is not None:
        if not (product["min_amount"] <= amount
                <= product["max_amount"]):
            raise ValueError("amount outside the product band")
        if not (product["min_term_years"] <= term_years
                <= product["max_term_years"]):
            raise ValueError("term outside the product band")
        if rate_bp != product["rate_bp"]:
            raise ValueError("rate outside the product band")
    if secured_by is not None:
        pool = a["homes"] if secured_by in a["homes"] else a["cars"]
        if secured_by not in pool:
            raise ValueError("secured_by asset does not exist")
        _require_owner(pool[secured_by], person)
        existing = [l for l in a["loans"].values()
                    if l.get("secured_by") == secured_by
                    and l["status"] == "active"]
        if existing:
            raise PermissionError("that asset already secures a loan")
    loan_id = _next_id(a, "l")
    payment = _scheduled_payment(amount, rate_bp, term_years)
    a["loans"][loan_id] = {
        "loan_id": loan_id, "kind": kind,
        "principal_original": amount, "principal_remaining": amount,
        "annual_rate_bp": rate_bp, "term_years": term_years,
        "payment_per_year": payment,
        "secured_by": secured_by, "start_turn": _turn(env),
        "status": "active", "missed_years": 0,
        "owner_id": _owner(person)}
    _ledger(env).post_many(_turn(env), person.age, [{
        "phase": "finance", "occurrence_id": f"fin:borrow:{loan_id}:0",
        "account_owner_id": _owner(person), "category": "loan_borrow",
        "amount": amount, "description": f"Loan drawdown: {kind}"}])
    return loan_id


def _scheduled_payment(principal, rate_bp, term_years):
    """Year-end payment covering one year's simple interest plus equal
    principal slices over the remaining term (frozen amortisation)."""
    interest = round(principal * rate_bp / 10000)
    return interest + max(1, round(principal / max(1, term_years)))


def repay_loan(env, person, loan_id, amount):
    """Partial or full repayment; full sets paid_off. Manual repays post
    the per-call key fin:repay:{loan_id}:{n} (n from the envelope
    counter, undo-safe); the yearly phase's scheduled payment keeps its
    own fin:loan:{loan_id}:{year} key (Claude ruling, M5 amendment)."""
    a = ensure(env)
    loan = a["loans"].get(loan_id)
    if loan is None or loan.get("owner_id") not in (None, person.person_id):
        raise ValueError("no such loan")
    if loan["status"] != "active":
        raise PermissionError("that loan is not active")
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise ValueError("amount must be a positive int")
    pay = min(amount, loan["principal_remaining"])
    if not affordable(env, person, pay):
        raise PermissionError(
            f"that repayment is ${pay} and you have ${person.money}")
    # M5 amendment (Claude ruling): the scheduled phase payment keeps
    # fin:loan:{loan_id}:{year}; a MANUAL repay posts its own per-call
    # key fin:repay:{loan_id}:{n} with n from the envelope counter, so
    # several repays in one year are distinct legs (no LedgerConflict)
    n = a["repay_next_num"]
    a["repay_next_num"] = n + 1
    _ledger(env).post_many(_turn(env), person.age, [{
        "phase": "finance", "occurrence_id": f"fin:repay:{loan_id}:{n}",
        "account_owner_id": _owner(person), "category": "loan_repay",
        "amount": -pay, "description": f"Loan repayment: {loan_id}"}])
    loan["principal_remaining"] -= pay
    if loan["principal_remaining"] <= 0:
        loan["principal_remaining"] = 0
        loan["status"] = "paid_off"
        loan["missed_years"] = 0
    return pay


def sell_asset(env, person, asset_id):
    """Sell at engine-computed current value: the outstanding secured
    loan is repaid from the proceeds (repay leg), and the GROSS sale
    value posts as a positive income leg 'Sale: <label>' (Codex P1 #1
    amendment: net-of-debt income deducted the principal twice). Net
    proceeds are returned, not posted. The asset becomes sold."""
    a = ensure(env)
    record, pool = _find_asset(a, asset_id)
    if record is None:
        raise ValueError("no such asset")
    _require_owner(record, person)
    if record["status"] != "owned":
        raise PermissionError("that asset is not owned")
    value = int(record.get("current_value", 0))
    entries = []
    net = value
    loan_id = record.get("mortgage_id") or record.get("loan_id")
    if loan_id and loan_id in a["loans"]:
        loan = a["loans"][loan_id]
        if loan["status"] == "active" and loan["principal_remaining"] > 0:
            pay = min(value, loan["principal_remaining"])
            entries.append({
                "phase": "finance",
                "occurrence_id": f"fin:sellloan:{loan_id}:{asset_id}",
                "account_owner_id": _owner(person),
                "category": "loan_repay", "amount": -pay,
                "description": f"Loan settled from sale: {loan_id}"})
            loan["principal_remaining"] -= pay
            net = value - pay
            if loan["principal_remaining"] <= 0:
                loan["principal_remaining"] = 0
                loan["status"] = "paid_off"
    entries.append({
        "phase": "finance", "occurrence_id": f"fin:sell:{asset_id}",
        "account_owner_id": _owner(person), "category": "income",
        "amount": value, "description": f"Sale: {record['label']}"})
    _ledger(env).post_many(_turn(env), person.age, entries)
    record["status"] = "sold"
    # Codex #8: the sale ends ownership — attached policies die with it
    for policy_id in [pid_ for pid_, pol in a["policies"].items()
                       if pol.get("asset_id") == asset_id]:
        del a["policies"][policy_id]
    return net


def rent_home(env, person, *, home_id, rent_per_year, label=None,
              tier="mid"):
    """Start a tenancy (record only; the recurring rent leg posts in the
    finance phase). One rented home at a time per household."""
    a = ensure(env)
    if not isinstance(rent_per_year, int) or rent_per_year <= 0:
        raise ValueError("rent_per_year must be a positive int")
    for h in a["homes"].values():
        if h.get("owner_id") == person.person_id \
                and h.get("status") == "rented":
            raise PermissionError("you are already renting a home")
    if tier not in HOME_TIER_UPKEEP_PER_YEAR:
        raise ValueError(f"unknown home tier: {tier}")
    asset_id = _next_id(a, "h")
    a["homes"][asset_id] = {
        "asset_id": asset_id, "label": label or str(home_id),
        "catalogue_id": home_id, "tier": tier, "status": "rented",
        "current_value": 0, "condition": 60, "mortgage_id": None,
        "tenancy": {"landlord": "market",
                    "rent_per_year": rent_per_year,
                    "since_turn": _turn(env)},
        "owner_id": _owner(person)}
    return asset_id


def end_tenancy(env, person):
    """Close the current tenancy (record only; no leg)."""
    a = ensure(env)
    for hid, h in list(a["homes"].items()):
        if h.get("owner_id") == person.person_id \
                and h.get("status") == "rented":
            del a["homes"][hid]
            return hid
    raise PermissionError("you are not renting a home")


def insure(env, person, asset_id, *, policy):
    """Attach an insurance policy record; the premium posts in the
    finance phase. `policy` = {kind, premium_per_year}."""
    a = ensure(env)
    record, _pool = _find_asset(a, asset_id)
    if record is None:
        raise ValueError("no such asset")
    _require_owner(record, person)
    if record["status"] != "owned":
        raise PermissionError("that asset is not owned")
    premium = policy.get("premium_per_year")
    if not isinstance(premium, int) or premium <= 0:
        raise ValueError("premium_per_year must be a positive int")
    for p in a["policies"].values():
        if p.get("asset_id") == asset_id:
            raise PermissionError("that asset is already insured")
    policy_id = _next_id(a, "po")
    a["policies"][policy_id] = {
        "policy_id": policy_id, "kind": policy.get("kind", "insurance"),
        "asset_id": asset_id, "premium_per_year": premium,
        "since_turn": _turn(env), "owner_id": _owner(person)}
    return policy_id


def cancel_policy(env, person, policy_id):
    a = ensure(env)
    policy = a["policies"].get(policy_id)
    if policy is None or policy.get("owner_id") not in (
            None, person.person_id):
        raise ValueError("no such policy")
    del a["policies"][policy_id]


def _find_asset(a, asset_id):
    for pool_name in ("homes", "cars", "possessions"):
        pool = a[pool_name]
        if asset_id in pool:
            return pool[asset_id], pool
    return None, None


def register_car(env, person, *, car_id=None, label, price, age_years=0,
                 condition=None):
    """Record a car acquired through a purchase flow. `price` is the
    tier-adjusted amount ALREADY posted by the caller's purchase leg;
    this applier only creates the record (returns asset_id)."""
    a = ensure(env)
    if not isinstance(price, int) or price <= 0:
        raise ValueError("price must be a positive int")
    asset_id = _next_id(a, "c")
    a["cars"][asset_id] = {
        "asset_id": asset_id, "label": label, "catalogue_id": car_id,
        "current_value": price,
        "condition": condition if condition is not None else max(
            30, 95 - 8 * age_years),
        "age_years": age_years, "loan_id": None, "policy_id": None,
        "status": "owned", "owner_id": _owner(person)}
    return asset_id


def _stamp_heirloom_provenance(env, rec, person):
    """Codex M8 #5: provenance (origin life/name/generation) is
    stamped ONCE, at heirloom acquisition, and PRESERVED across
    holders — ownership routing never touches it."""
    if rec.get("heirloom_provenance"):
        return rec["heirloom_provenance"]
    rec["heirloom_provenance"] = {
        "origin_life_id": person.person_id,
        "origin_name": person.name,
        "origin_generation": env.get("generation", 1)}
    return rec["heirloom_provenance"]


def register_possession(env, person, *, possession_id=None, label,
                        category, price, heirloom=False):
    if category not in POSSESSION_DRIFT_BY_CATEGORY:
        raise ValueError(f"unknown possession category: {category}")
    a = ensure(env)
    asset_id = _next_id(a, "p")
    a["possessions"][asset_id] = {
        "asset_id": asset_id, "label": label,
        "catalogue_id": possession_id, "category": category,
        "current_value": price, "condition": 80, "status": "owned",
        "heirloom": bool(heirloom),  # ruling 11: the M8 heirloom flag
        "owner_id": _owner(person)}   # rides the possession record and
    if heirloom:                     # passes with M5 inheritance
        _stamp_heirloom_provenance(env, a["possessions"][asset_id],
                                   person)
    return asset_id


def set_heirloom(env, person, asset_id, heirloom=True):
    """The ONLY heirloom-flag mutator (ruling 11): flag (or unflag)
    an owned possession record; the flag rides the record through
    M5 inheritance. Flagging stamps provenance once (Codex #5)."""
    a = ensure(env)
    rec = a["possessions"].get(asset_id)
    if rec is None or rec.get("owner_id") != person.person_id:
        raise ValueError("no such possession")
    if rec["status"] != "owned":
        raise PermissionError("that possession is not owned")
    rec["heirloom"] = bool(heirloom)
    if heirloom:
        _stamp_heirloom_provenance(env, rec, person)
    return rec
