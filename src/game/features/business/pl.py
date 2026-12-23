"""M10 yearly P&L phase (A-owned, FROZEN §4 + rulings 1/2/8/10).

Phase id `m10_pl`, wired between finance and m5_events (ruling 8).
Zero rng: revenue conditions and prices are hash-derived. Revenue
and profit are always separate (ruling 10): revenue legs, per-staff
wage legs, and an upkeep leg post on the BUSINESS account; only the
frozen 50% dividend (positive profit) reaches the household, taxed
at the flat 20% with the rest of the year's investment income.
Unpayable wages make the business bankrupt (limited liability — the
household owes nothing). Cash never goes below 0 (ruling 2).
"""

from src.game.features.business.state import (
    PAYOUT_DEN, PAYOUT_NUM, TAX_RATE_BP, _turn, det_hash,
    ensure_businesses, ensure_market)
from src.game.features.business import market as market_mod

REVENUE_PER_STAFF = 42000      # A config fallback (C's catalogue
UPKEEP_PER_YEAR = 6000         # overrides via business type data)


def _business_type(catalogue_id):
    """C's REAL catalogue row (Codex #2) — accessor `business()`."""
    try:
        from src.game.content import business as content
        row = content.business(catalogue_id)
        if isinstance(row, dict):
            return row
    except Exception:
        pass
    return {}


def _post(env, entries, owner_id, occurrence, category, amount,
          description, turn):
    entries.append({
        "phase": "m10_pl", "occurrence_id": occurrence,
        "account_owner_id": owner_id, "category": category,
        "amount": amount, "description": description})


def run_m10_pl_phase(env, ctx, service, rng):
    player = env["player"]
    turn = _turn(env)
    pid = player.person_id
    entries = []
    events = []
    taxable = 0

    # 1. business P&L (owner-scoped, ONE active business per life)
    st = ensure_businesses(env)
    # M13: every business reads the same saved snapshot; a steady world
    # (100) leaves revenue byte-identical
    from src.game.features.world import world_snapshot
    _demand_pct = world_snapshot(env)["business_demand_pct"]
    for b in st["entries"].values():
        if b.get("owner_id") != pid or b["status"] != "active":
            continue
        cat = _business_type(b["catalogue_id"])
        sector = cat.get("sector", b["catalogue_id"])
        year_ix = env.get("market", {}).get("year_index", 0)
        if cat.get("revenue_band_per_year"):
            # C's real model (Codex #2): a deterministic yearly draw
            # inside the catalogue band, with the frozen failure roll
            # (failure_chance) forcing a floor-revenue BAD year — the
            # difficult-year loop
            lo, hi = (int(v) for v in cat["revenue_band_per_year"])
            roll = det_hash(env.get("creation", {}).get(
                "fingerprint", ""), "biz", sector, year_ix)
            fail_at = int(float(cat.get("failure_chance") or 0)
                          * 1000)
            if fail_at and roll % 1000 < fail_at:
                revenue = lo
                events.append({
                    "kind": "event",
                    "text": f"It was a brutal year for {b['label']}.",
                    "person_ids": [pid], "changes": {}})
            else:
                # Codex R1: scale the [0,1000) hash across the WHOLE
                # band — the upper range must be reachable
                revenue = lo + roll * (hi - lo + 1) // 1000
        else:
            per_staff = int(cat.get("revenue_per_staff")
                            or REVENUE_PER_STAFF)
            cond = det_hash(env.get("creation", {}).get(
                "fingerprint", ""), "biz", sector, year_ix) % 41 - 20
            revenue = max(0, round(per_staff
                                   * max(1, len(b["staff"]))
                                   * (100 + cond) / 100))
        revenue = round(revenue * _demand_pct / 100)
        _post(env, entries, b["business_id"],
              f"m10:pl:{b['business_id']}:{turn}", "income",
              revenue, f"Revenue: {b['label']}", turn)
        b["cash"] += revenue
        b["pl_history"][turn] = {"revenue": revenue, "costs": 0,
                                 "profit": 0}
        # overhead arrears catch-up first (Codex R3): last year's
        # unpaid overhead is a DEBT, repaid before anything else
        arrears = b.get("overhead_arrears", 0)
        if arrears:
            paid = min(arrears, b["cash"])
            if paid:
                _post(env, entries, b["business_id"],
                      f"m10:overhead:{b['business_id']}:{turn}",
                      "expenses", -paid, "Overhead arrears", turn)
                b["cash"] -= paid
                # Codex R5: the repayment SETTLES the debt — the
                # expense was already recognised in the shortfall
                # year's costs; counting it here too would double-
                # expense and understate this year's profit and
                # dividend
                b["overhead_arrears"] = arrears - paid
            if b["overhead_arrears"]:
                events.append({
                    "kind": "event",
                    "text": f"{b['label']} still owes back overhead.",
                    "person_ids": [pid], "changes": {}})
        # costs: wages in hiring order, each only while affordable;
        # unpayable wages -> bankruptcy (limited liability)
        unpaid = False
        upkeep = int(cat.get("overhead_per_year")
                     or cat.get("upkeep_per_year")
                     or UPKEEP_PER_YEAR)
        for row in b["staff"]:
            if b["cash"] >= row["wage_per_year"]:
                _post(env, entries, b["business_id"],
                      f"m10:wage:{b['business_id']}:"
                      f"{row['person_id']}:{turn}", "expenses",
                      -row["wage_per_year"],
                      f"Wages: {row['name']}", turn)
                b["cash"] -= row["wage_per_year"]
                b["pl_history"][turn]["costs"] += \
                    row["wage_per_year"]
            else:
                unpaid = True
        # Codex R3: overhead is a REAL cost even when unaffordable —
        # it lands in costs (no phantom profit/dividend) and the
        # unpaid part becomes business arrears, never vanishes
        if not unpaid:
            payable = min(upkeep, b["cash"])
            if payable:
                _post(env, entries, b["business_id"],
                      f"m10:upkeep:{b['business_id']}:{turn}",
                      "expenses", -payable,
                      f"Upkeep: {b['label']}", turn)
                b["cash"] -= payable
            b["pl_history"][turn]["costs"] += upkeep
            short = upkeep - payable
            if short:
                b["overhead_arrears"] = b.get("overhead_arrears",
                                              0) + short
                events.append({
                    "kind": "event",
                    "text": f"{b['label']} couldn't cover its "
                            "overhead this year.",
                    "person_ids": [pid], "changes": {}})
        profit = b["pl_history"][turn]["revenue"] \
            - b["pl_history"][turn]["costs"]
        b["pl_history"][turn]["profit"] = profit
        if unpaid:
            b["status"] = "bankrupt"
            events.append({
                "kind": "event",
                "text": f"{b['label']} went under — I couldn't make "
                        "payroll.",
                "person_ids": [pid], "changes": {}})
        elif profit > 0:
            # Codex R6: the dividend can NEVER overdraw the business
            # account — none is paid while arrears are outstanding,
            # and the payout is capped at the cash on hand after
            # this year's bills; the household tax is computed on
            # the amount ACTUALLY paid (taxable below)
            if b.get("overhead_arrears", 0):
                events.append({
                    "kind": "event",
                    "text": f"No dividend from {b['label']} this "
                            "year — the books aren't clean.",
                    "person_ids": [pid], "changes": {}})
            else:
                dividend = min(profit * PAYOUT_NUM // PAYOUT_DEN,
                               b["cash"])
                if dividend:
                    _post(env, entries, b["business_id"],
                          f"m10:dividend:{b['business_id']}:{turn}",
                          "transfer", -dividend,
                          f"Dividend: {b['label']}", turn)
                    _post(env, entries, pid,
                          f"m10:dividend:{b['business_id']}:{turn}",
                          "income", dividend,
                          f"Dividend: {b['label']}", turn)
                    b["cash"] -= dividend
                    taxable += dividend

    # 2. market step + stock dividends
    market_mod.market_step(env)
    mk = ensure_market(env)
    from src.game.features.business.market import _catalogue_instrument
    pf = env.get("portfolio") or {}
    for owner, holdings in (pf.get("holdings") or {}).items():
        for instrument_id, holding in holdings.items():
            if owner != pid or holding.get("units", 0) <= 0:
                continue
            cat = _catalogue_instrument(instrument_id)
            yield_pct = int((cat or {}).get("dividend_yield_pct")
                            or 0)
            if yield_pct:
                div = max(1, round(
                    holding["units"] * mk["prices"][instrument_id][-1]
                    * yield_pct / 100))
                _post(env, entries, pid,
                      f"m10:div:{instrument_id}:{turn}", "income",
                      div, f"Dividend: {instrument_id}", turn)
                taxable += div

    # 3. rentals
    assets = env.get("assets") or {}
    for home in (assets.get("homes") or {}).values():
        rental = home.get("rental")
        if not rental or rental.get("status") != "let":
            continue
        if home.get("owner_id") != pid or home.get("status") != \
                "owned":
            continue
        _post(env, entries, pid,
              f"m10:rent:{home['asset_id']}:{turn}", "income",
              rental["rent_per_year"],
              f"Rent: {home['label']}", turn)
        taxable += rental["rent_per_year"]

    # 4. income tax: flat 20% on the year's taxable income plus
    # realized gains; arrears counter with catch-up next affordable
    # year; cash never below 0 (rulings 1/2). Codex #7: affordability
    # counts the income QUEUED IN THIS PHASE (dividends/rents post
    # through the coordinator after the phase returns, but the money
    # is the year's and pays the year's tax)
    pending_gains = st["pending_gains"].pop(pid, 0)
    tax_base = taxable + pending_gains
    owed = tax_base * TAX_RATE_BP // 10000 \
        + st["tax_arrears"].get(pid, 0)
    if owed > 0:
        queued_income = sum(
            e["amount"] for e in entries
            if e["account_owner_id"] == pid and e["amount"] > 0)
        payable = min(owed, max(0, player.money + queued_income))
        if payable:
            _post(env, entries, pid, f"m10:tax:{turn}", "tax",
                  -payable, "Income tax", turn)
        st["tax_arrears"][pid] = owed - payable
        if payable < owed:
            events.append({
                "kind": "event",
                "text": "I couldn't cover the tax bill in full — "
                        "the rest is owed.",
                "person_ids": [pid], "changes": {}})

    return {"events": events, "money_entries": entries,
            "pending_decision": None,
            "continuation": {"phase_id": "m5_events",
                             "item_cursor": 0},
            "finished_turn": False}
