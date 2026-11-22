"""M10 projection (A-owned, FROZEN §8 + rulings 5/7/10).

state.business, guarded; B renders verbatim. Ruling 10: revenue and
profit are always separate fields; the household and business
figures never mix. Ruling 7: current price + yearly % only (no
history leaves the server beyond the %). Ruling 5: the Assets
summary composes from these fields (B counts, never computes money).
"""

from src.game.features.business import market as market_mod
from src.game.features.business.state import (
    ensure_businesses, ensure_market, ensure_portfolio)


def _instrument_label(instrument_id):
    try:
        from src.game.content import business as content
        row = content.instrument(instrument_id)
        if isinstance(row, dict) and row.get("label"):
            return row["label"]
    except Exception:
        pass
    return instrument_id


def business_view(env):
    player = env["player"]
    pid = player.person_id
    st = ensure_businesses(env)
    mk = ensure_market(env)
    pf = ensure_portfolio(env)
    businesses_out = []
    for b in sorted(st["entries"].values(),
                    key=lambda b: b["business_id"]):
        if b.get("owner_id") != pid:
            continue
        last = None
        if b.get("pl_history"):
            row = list(b["pl_history"].values())[-1]
            last = {"revenue": row["revenue"], "costs": row["costs"],
                    "profit": row["profit"]}
        businesses_out.append({
            "business_id": b["business_id"], "label": b["label"],
            "status": b["status"], "cash": b["cash"],
            "staff_count": len(b["staff"]), "last_year": last})
    holdings_out = []
    total_value = 0
    for instrument_id, holding in sorted(
            (pf["holdings"].get(pid) or {}).items()):
        if holding.get("units", 0) <= 0:
            continue
        price = mk["prices"].get(instrument_id, [0])[-1]
        value = holding["units"] * price
        total_value += value
        holdings_out.append({
            "instrument_id": instrument_id,
            "label": _instrument_label(instrument_id),
            "units": holding["units"],
            "avg_cost": round(holding.get("cost_basis", 0)
                              / holding["units"]),
            "current_price": price, "value": value})
    market_out = []
    for instrument_id, row in sorted(mk["prices"].items()):
        market_out.append({
            "instrument_id": instrument_id,
            "label": _instrument_label(instrument_id),
            "price": row[-1],
            "year_change_pct": market_mod.year_change_pct(
                env, instrument_id)})
    rentals_out = []
    assets = env.get("assets") or {}
    for home in (assets.get("homes") or {}).values():
        rental = home.get("rental")
        if rental and home.get("owner_id") == pid:
            rentals_out.append({
                "asset_id": home["asset_id"], "label": home["label"],
                "status": rental["status"],
                "rent_per_year": rental["rent_per_year"]})
    return {
        "businesses": businesses_out,
        "portfolio": holdings_out,
        "holdings_count": len(holdings_out),
        "portfolio_value": total_value,
        "portfolio_risk": market_mod.portfolio_risk(env, player),
        "market": market_out,
        "rentals": rentals_out,
        # ruling 2: the arrears counter, catch-up next affordable
        # year — CANONICAL name tax_deferred (one name only; no
        # alias: nothing shipped against the draft spelling)
        "tax_deferred": st["tax_arrears"].get(pid, 0),
    }
