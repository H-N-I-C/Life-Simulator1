"""M10 seeded market + portfolio (A-owned, FROZEN §3 + rulings 11/12).

The market is a STORED per-instrument price history; each yearly
step appends one hash-derived price (basis + instrument + year) —
twin seeds see twin markets and undo/replay is byte-identical
(ruling 12). Zero rng. Trades are 18+ (ruling 11); cash never goes
below 0; realized gains are stashed for the next m10_pl tax pass.
"""

from src.game.features.business.business import _check_adult
from src.game.features.business.state import (
    _turn, det_hash, ensure_market, ensure_portfolio)


def _catalogue_instrument(instrument_id):
    try:
        from src.game.content import business as content
        row = content.instrument(instrument_id)
        if isinstance(row, dict):
            return row
    except Exception:
        pass
    return None


def _price_row(env, instrument_id):
    mk = ensure_market(env)
    row = mk["prices"].get(instrument_id)
    if row is None:
        cat = _catalogue_instrument(instrument_id)
        base = int((cat or {}).get("base_price") or 100)
        row = mk["prices"][instrument_id] = [base]
    return row


def market_price(env, instrument_id):
    """THE quote authority (C's specs call only this)."""
    return _price_row(env, instrument_id)[-1]


def year_change_pct(env, instrument_id):
    """Ruling 7: the yearly % (an int) — no charts anywhere."""
    row = _price_row(env, instrument_id)
    if len(row) < 2 or row[-2] == 0:
        return 0
    return round((row[-1] - row[-2]) * 100 / row[-2])


def _drift_band(env, instrument_id):
    """C's real schema (Codex #5): per-instrument drift is drawn
    inside its SECTORS' bands — an instrument listing several
    sectors averages their bands (diversification narrows the
    effective range). Returns (min_pct, max_pct) ints."""
    cat = _catalogue_instrument(instrument_id) or {}
    sectors = cat.get("sectors") or []
    table = {}
    try:
        from src.game.content import business as content
        table = content.sectors() or {}
    except Exception:
        pass
    if sectors and table:
        lo = round(sum(float(table[x]["drift_per_year"][0]) * 100
                        for x in sectors if x in table)
                    / len(sectors))
        hi = round(sum(float(table[x]["drift_per_year"][1]) * 100
                       for x in sectors if x in table)
                   / len(sectors))
        return lo, hi
    band = int(cat.get("drift_band_pct") or 10)
    return -band, band


def market_step(env):
    """Append one hash-derived yearly price per known instrument —
    the drift drawn inside the instrument's (sector) band. M13
    (Amendment 3): the snapshot's market_drift_pct SHIFTS the yearly
    change, it never multiplies it: pct += round((drift_pct - 100)/2);
    a steady world (100) leaves it byte-identical."""
    mk = ensure_market(env)
    from src.game.features.world import world_snapshot
    drift_shift = round((world_snapshot(env)["market_drift_pct"] - 100) / 2)
    mk["year_index"] += 1
    for instrument_id, row in mk["prices"].items():
        lo, hi = _drift_band(env, instrument_id)
        drift = det_hash(mk.get("basis", ""), "mkt",
                         instrument_id, mk["year_index"])
        pct = lo + drift % max(1, hi - lo + 1)
        pct += drift_shift
        row.append(max(1, round(row[-1]
                                * (100 + pct) / 100)))


def portfolio_risk(env, person):
    """Concentration risk (Codex #5): the Herfindahl index of the
    holding value shares, as an int 0..100 — 100 is a single
    concentrated position, lower as the portfolio diversifies. C's
    events gate on `portfolio_risk_at_least`."""
    pf = ensure_portfolio(env)
    mk = ensure_market(env)
    shares = []
    for instrument_id, holding in (pf["holdings"].get(
            person.person_id) or {}).items():
        if holding.get("units", 0) > 0:
            shares.append(holding["units"] * mk["prices"].get(
                instrument_id, [0])[-1])
    total = sum(shares)
    if total <= 0:
        return 0
    return round(sum((v / total) ** 2 for v in shares) * 100)


def _holdings(env, person, instrument_id=None, create=False):
    pf = ensure_portfolio(env)
    if create:
        mine = pf["holdings"].setdefault(person.person_id, {})
        if instrument_id is None:
            return mine
        return mine.setdefault(instrument_id,
                               {"units": 0, "cost_basis": 0})
    mine = pf["holdings"].get(person.person_id, {})
    if instrument_id is None:
        return mine
    return mine.get(instrument_id)


def holds_instrument(env, person, instrument_id=None):
    mine = _holdings(env, person)
    if instrument_id is None:
        return any(h.get("units", 0) > 0
                   for h in mine.values())
    holding = mine.get(instrument_id)
    return bool(holding and holding.get("units", 0) > 0)


def buy_stock(env, person, *, instrument_id, units):
    _check_adult(person)
    if not isinstance(units, int) or isinstance(units, bool) \
            or units <= 0:
        raise ValueError("units must be a positive int")
    cat = _catalogue_instrument(instrument_id) or {}
    if cat.get("min_age") and person.age < int(cat["min_age"]):
        raise PermissionError(
            f"you must be at least {cat['min_age']} to buy that")
    price = market_price(env, instrument_id)
    fee = int(cat.get("fee_per_trade") or 0)
    cost = units * price + fee
    if person.money < cost:
        raise PermissionError(
            f"that costs ${cost} and you have ${person.money}")
    from src.game.finance import Ledger
    Ledger(env).post_many(_turn(env), person.age, [{
        "phase": "m10_pl",
        "occurrence_id": f"m10:stock:buy:{instrument_id}:"
                         f"{env['revision']}",
        "account_owner_id": person.person_id, "category": "expenses",
        "amount": -cost,
        "description": f"Bought {units} x {instrument_id}"}])
    holding = _holdings(env, person, instrument_id, create=True)
    total_cost = holding.get("cost_basis", 0) + cost
    total_units = holding.get("units", 0) + units
    holding["units"] = total_units
    holding["cost_basis"] = total_cost
    return cost


def sell_stock(env, person, *, instrument_id, units=None):
    _check_adult(person)
    holding = _holdings(env, person, instrument_id)
    if not holding or holding.get("units", 0) <= 0:
        raise PermissionError("you hold none of that")
    sell_units = holding["units"] if units is None else units
    if not isinstance(sell_units, int) or sell_units <= 0 \
            or sell_units > holding["units"]:
        raise ValueError("invalid units")
    price = market_price(env, instrument_id)
    proceeds = sell_units * price
    avg = holding["cost_basis"] / holding["units"]
    gain = round(proceeds - avg * sell_units)
    from src.game.finance import Ledger
    Ledger(env).post_many(_turn(env), person.age, [{
        "phase": "m10_pl",
        "occurrence_id": f"m10:stock:sell:{instrument_id}:"
                         f"{env['revision']}",
        "account_owner_id": person.person_id, "category": "income",
        "amount": proceeds,
        "description": f"Sold {sell_units} x {instrument_id}"}])
    holding["units"] -= sell_units
    holding["cost_basis"] = max(
        0, round(holding["cost_basis"] - avg * sell_units))
    if gain > 0:
        from src.game.features.business.state import \
            ensure_businesses
        pending = ensure_businesses(env)["pending_gains"]
        pending[person.person_id] = pending.get(person.person_id,
                                                0) + gain
    return proceeds
