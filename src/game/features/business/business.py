"""M10 business appliers (A-owned, FROZEN §3 + rulings 9/10/11).

ONE active business per life (ruling 9, typed 409). The business
account is a DISTINCT ledger owner (biz_N): capital in, revenue,
wages, and upkeep post on it; the household account only ever sees
the founding outflow, dividends, sale proceeds — never the business
float (ruling 10). All contract commands are 18+ (ruling 11). Zero
rng: goodwill is hash-derived.
"""

from src.game.features.business.state import (
    _turn, det_hash, ensure_businesses)


def _check_adult(person):
    if person.age < 18:
        raise PermissionError(
            "you must be 18 or older to sign contracts")


def _catalogue_business(catalogue_id):
    """C's REAL catalogue row (Codex #2) — accessor `business()`,
    schema per C's businesses.json: capital_min/max,
    min_cash_to_start, min_age, revenue_band_per_year,
    wage_per_staff_per_year, overhead_per_year, failure_chance,
    sell_value_band. Absent row/field -> None/{} fallbacks."""
    try:
        from src.game.content import business as content
        row = content.business(catalogue_id)
        if isinstance(row, dict):
            return row
    except Exception:
        pass
    return None


def _post(env, person, entry):
    from src.game.finance import Ledger
    ledger = Ledger(env)
    ledger.post_many(_turn(env), person.age, [entry])


def active_business(env, person):
    st = ensure_businesses(env)
    for b in st["entries"].values():
        if b.get("owner_id") == person.person_id \
                and b["status"] == "active":
            return b
    return None


def found_business(env, person, *, catalogue_id, label, capital):
    """Found the person's ONE business. Capital leaves the household
    (m10:found, transfer) and lands on the business account
    (m10:capital) — one leg group, affordability checked BEFORE any
    leg (cash never below 0)."""
    _check_adult(person)
    st = ensure_businesses(env)
    if active_business(env, person) is not None:
        raise PermissionError(
            "you already run a business — sell or close it first")
    cat = _catalogue_business(catalogue_id)
    if not isinstance(capital, int) or isinstance(capital, bool) \
            or capital <= 0:
        raise ValueError("capital must be a positive int")
    if cat is not None:
        if cat.get("min_age") and person.age < int(cat["min_age"]):
            raise PermissionError(
                f"you must be at least {cat['min_age']} to start "
                "that business")
        # Codex R2: C quotes startup through local_price (tier x
        # city multiplier) and passes the QUOTED amount — validate
        # against the QUOTED band, not the raw catalogue figures
        from src.game.features.places import local_price
        lo = local_price(env, person,
                         int(cat.get("capital_min") or 1))
        hi = local_price(env, person, int(cat.get("capital_max")
                                          or capital))
        if not lo <= capital <= hi:
            raise ValueError(
                f"capital outside the band for {catalogue_id} "
                f"(quoted ${lo}-${hi})")
        need = int(cat.get("min_cash_to_start") or capital)
        if person.money < need:
            raise PermissionError(
                f"you need ${need:,} saved to start that business")
    elif person.money < capital:
        raise PermissionError(
            f"founding takes ${capital} and you have ${person.money}")
    bid = f"biz_{st['next_num']}"
    st["next_num"] += 1
    group = f"m10:found:{bid}"
    _post(env, person, {
        "phase": "m10_pl", "occurrence_id": f"m10:found:{bid}",
        "account_owner_id": person.person_id, "category": "transfer",
        "amount": -capital, "description": f"Founded {label}",
        "group_id": group})
    _post(env, person, {
        "phase": "m10_pl", "occurrence_id": f"m10:capital:{bid}",
        "account_owner_id": bid, "category": "transfer",
        "amount": capital, "description": f"Capital: {label}",
        "group_id": group})
    st["entries"][bid] = {
        "business_id": bid, "owner_id": person.person_id,
        "catalogue_id": catalogue_id, "label": label,
        "founded_turn": _turn(env), "capital_paid_in": capital,
        "cash": capital, "staff": [], "status": "active",
        "pl_history": {}}
    return bid


def hire_staff(env, person, business_id, *, name, wage_per_year):
    """Staff are PERSISTENT IDENTITIES: minted NPC records stored on
    the business (the exit check). Wages post yearly from the
    BUSINESS account in the m10_pl phase."""
    _check_adult(person)
    st = ensure_businesses(env)
    b = st["entries"].get(business_id)
    if b is None or b.get("owner_id") != person.person_id:
        raise ValueError("no such business")
    if b["status"] != "active":
        raise PermissionError("that business is not active")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("a name is required")
    if not isinstance(wage_per_year, int) or wage_per_year <= 0:
        raise ValueError("wage_per_year must be a positive int")
    from src.game.features.social.circles import _npc_person
    from src.lifesim_lib.lifesim_lib import Gender
    gender = Gender.Male if det_hash(
        env.get("creation", {}).get("fingerprint", ""),
        "staff", business_id, len(b["staff"])) % 2 == 0 \
        else Gender.Female
    npc = _npc_person(env, name.strip(), "Worker", max(
        18, person.age - 5), gender)
    b["staff"].append({"person_id": npc.person_id,
                       "name": name.strip(),
                       "wage_per_year": wage_per_year,
                       "since_turn": _turn(env)})
    return npc.person_id


def fire_staff(env, person, business_id, staff_pid):
    """Always legal (free exit): a small severance posts from the
    business account."""
    st = ensure_businesses(env)
    b = st["entries"].get(business_id)
    if b is None or b.get("owner_id") != person.person_id:
        raise ValueError("no such business")
    row = next((s for s in b["staff"]
                if s["person_id"] == staff_pid), None)
    if row is None:
        raise ValueError("no such staff member")
    b["staff"].remove(row)
    severance = max(1, row["wage_per_year"] // 20)
    severance = min(severance, b["cash"])
    if severance:
        b["cash"] -= severance
        _post(env, person, {
            "phase": "m10_pl",
            "occurrence_id": f"m10:sever:{business_id}:{staff_pid}",
            "account_owner_id": business_id, "category": "expenses",
            "amount": -severance,
            "description": f"Severance: {row['name']}"})
    return severance


def sell_business(env, person, business_id):
    """Price = cash + capital + hash-derived goodwill (C's sector
    multiplier applies); proceeds post as household income; the
    business account empties to zero — accounts never mix (ruling
    10), and the books balance by construction."""
    st = ensure_businesses(env)
    b = st["entries"].get(business_id)
    if b is None or b.get("owner_id") != person.person_id:
        raise ValueError("no such business")
    if b["status"] != "active":
        raise PermissionError("that business is not active")
    cat = _catalogue_business(b["catalogue_id"])
    base = b["cash"] + b["capital_paid_in"]
    if cat is not None and cat.get("sell_value_band"):
        band = cat["sell_value_band"]
        lo, hi = int(band[0] * 100), int(band[1] * 100)
        mult = (lo + det_hash(
            env.get("creation", {}).get("fingerprint", ""),
            "sellmult", business_id) % max(1, hi - lo + 1)) / 100
        price = round(base * mult)
    else:
        goodwill = det_hash(
            env.get("creation", {}).get("fingerprint", ""),
            "goodwill", business_id) % 5000
        price = base + goodwill
    group = f"m10:sale:{business_id}"
    if b["cash"]:
        _post(env, person, {
            "phase": "m10_pl",
            "occurrence_id": f"m10:saleacct:{business_id}",
            "account_owner_id": business_id, "category": "transfer",
            "amount": -b["cash"], "description": "Sale: account",
            "group_id": group})
    _post(env, person, {
        "phase": "m10_pl", "occurrence_id": f"m10:sale:{business_id}",
        "account_owner_id": person.person_id, "category": "income",
        "amount": price, "description": f"Sold {b['label']}",
        "group_id": group})
    b["cash"] = 0
    b["status"] = "sold"
    return price


def close_business(env, person, business_id):
    """Always legal: remaining business cash returns to the owner."""
    st = ensure_businesses(env)
    b = st["entries"].get(business_id)
    if b is None or b.get("owner_id") != person.person_id:
        raise ValueError("no such business")
    if b["status"] != "active":
        raise PermissionError("that business is not active")
    if b["cash"]:
        _post(env, person, {
            "phase": "m10_pl",
            "occurrence_id": f"m10:close:{business_id}",
            "account_owner_id": person.person_id,
            "category": "transfer", "amount": b["cash"],
            "description": f"Wound up {b['label']}"})
        _post(env, person, {
            "phase": "m10_pl",
            "occurrence_id": f"m10:closeacct:{business_id}",
            "account_owner_id": business_id, "category": "transfer",
            "amount": -b["cash"], "description": "Close: account"})
    b["cash"] = 0
    b["status"] = "closed"
    return b


def debit_business(env, person, business_id, amount, *,
                   occurrence, description=""):
    """C's business events (#3 seam): spend FROM THE BUSINESS
    ACCOUNT — ownership + active status re-checked inside, amount
    positive, and the business account never overdraws (typed 409
    when the cash cannot cover it). `occurrence` is C's idempotence
    key for the event."""
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount <= 0:
        raise ValueError("amount must be a positive int")
    if not isinstance(occurrence, str) or not occurrence:
        raise ValueError("occurrence must be a non-empty string")
    st = ensure_businesses(env)
    b = st["entries"].get(business_id)
    if b is None or b.get("owner_id") != person.person_id:
        raise ValueError("no such business")
    if b["status"] != "active":
        raise PermissionError("that business is not active")
    if amount > b["cash"]:
        raise PermissionError(
            f"the business account cannot cover ${amount} "
            f"(it holds ${b['cash']})")
    b["cash"] -= amount
    _post(env, person, {
        "phase": "m10_pl", "occurrence_id": occurrence,
        "account_owner_id": business_id, "category": "expenses",
        "amount": -amount,
        "description": description or "Business expense"})
    return b["cash"]


def owns_business(env, person, catalogue_id=None):
    b = active_business(env, person)
    if b is None:
        return False
    return catalogue_id is None \
        or b["catalogue_id"] == catalogue_id
