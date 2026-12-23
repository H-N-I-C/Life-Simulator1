"""M5 yearly finance phase (A-owned, the ONE new phase).

Served through the existing phase/result boundary from
src/game/features/assets/phase.py; money returns as money_entries and
posts through the one poster (frozen category mapping, no new vocab).
Order inside the phase: liabilities first (interest accrual, scheduled
payment, missed-payment ladder), then ownership costs, then
deterministic value drift (zero rng), then arrears/tenancy bookkeeping.
Living with parents posts NOTHING (the free path).
"""

from src.game.features.assets.state import (
    CAR_DEPRECIATION_BY_CONDITION, CAR_UPKEEP_BASE_PER_YEAR,
    CAR_UPKEEP_FACTOR_BY_CONDITION, HOME_TIER_DRIFT,
    HOME_TIER_UPKEEP_PER_YEAR, POSSESSION_DRIFT_BY_CATEGORY,
    POSSESSION_DRIFT_JITTER, _det_hash, ensure)
from src.game.features.assets import loans as loan_mod


def _table_fraction(table, condition):
    for floor, value in table:
        if condition >= floor:
            return value
    return table[-1][1]


def _band(table, tier):
    return table.get(tier, (-3, 3))


def run_finance_phase(env, ctx, service, rng):
    a = ensure(env)
    player = env["player"]
    year = player.age
    entries = []
    events = []

    # 1. liabilities first: interest accrual, scheduled payment, arrears
    # (Codex P1 #3: one running available-cash budget per year — each
    # payment/fee is reserved before the next liability is checked)
    # M9: loans WAIT untouched while incarcerated (no income, no
    # bills trap — no interest accrual, no missed-payment ladder)
    from src.game.features.justice import is_incarcerated
    incarcerated = is_incarcerated(env, player)
    # M10 Codex #6: rent DUE this year is available for that year's
    # mortgage — the rent leg posts in the m10_pl phase (frozen
    # order), but the finance phase's running budget counts it, so a
    # landlord's payment cannot go missed while rent is owed to them
    rent_due = 0
    if not incarcerated:
        for home in a["homes"].values():
            rental = home.get("rental")
            if rental and rental.get("status") == "let" \
                    and home.get("status") == "owned" \
                    and home.get("owner_id") == player.person_id:
                rent_due += rental["rent_per_year"]
    available = [player.money + rent_due]
    if not incarcerated:
        for loan in list(a["loans"].values()):
            if loan["status"] != "active" \
                    or loan.get("owner_id") != player.person_id:
                continue
            loan_mod.accrue_year_interest(loan)
            l_entries, l_events = loan_mod.service_loan(
                env, player, loan, year, available)
            entries.extend(l_entries)
            events.extend(l_events)

    # 2. ownership costs
    # M7: one care leg per alive pet + ageing + quiet rainbow-day
    # deaths (ruling 10) — before value drift, deterministic
    from src.game.features.places import pets as places_pets
    from src.game.features.places import local_price
    # Codex M7 #3 + kickoff Amendment 1: recurring costs price through
    # the ONE authority (M5 tier quote on the residence country x the
    # city multiplier); C's catalogue quotes call the same accessor
    # M9: a prisoner is billed nothing (the household dissolved at
    # sentence start, ruling 2) — skip ownership costs entirely
    if not incarcerated:
        places_pets.age_pets(env, player, entries, events)
    for home in a["homes"].values():
        if incarcerated or home.get("owner_id") != player.person_id \
                or home.get("office_held"):
            continue
        if home["status"] == "owned":
            upkeep = HOME_TIER_UPKEEP_PER_YEAR.get(home["tier"], 3600)
            entries.append({
                "phase": "finance",
                "occurrence_id": f"fin:upkeep:{home['asset_id']}:{year}",
                "account_owner_id": player.person_id,
                "category": "expenses",
                "amount": -local_price(env, player, upkeep),
                "description": f"Bills and upkeep: {home['label']}"})
        elif home["status"] == "rented" and home.get("tenancy"):
            rent = home["tenancy"]["rent_per_year"]
            entries.append({
                "phase": "finance",
                "occurrence_id": f"fin:rent:{home['asset_id']}:{year}",
                "account_owner_id": player.person_id,
                "category": "expenses",
                "amount": -local_price(env, player, rent),
                "description": f"Rent: {home['label']}"})
    for car in a["cars"].values():
        if incarcerated or car.get("owner_id") != player.person_id \
                or car["status"] != "owned":
            continue
        factor = _table_fraction(CAR_UPKEEP_FACTOR_BY_CONDITION,
                                 car["condition"])
        cost = round(CAR_UPKEEP_BASE_PER_YEAR * factor)
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:upkeep:{car['asset_id']}:{year}",
            "account_owner_id": player.person_id,
            "category": "expenses",
            "amount": -local_price(env, player, cost),
            "description": f"Upkeep: {car['label']}"})
    # insurance premiums: one leg PER POLICY per year (D QA: premiums
    # were folded into the car upkeep leg and only for cars — a policy
    # on any other owned asset never posted). Frozen category
    # (expenses), policy-scoped occurrence key. Codex #8 defensive
    # line: a policy whose asset is no longer owned by the household
    # never charges (sale/repossession already drop the record).
    for policy in a["policies"].values():
        if incarcerated or policy.get("owner_id") != player.person_id:
            continue
        asset = None
        for pool_name in ("homes", "cars", "possessions"):
            if policy.get("asset_id") in a[pool_name]:
                asset = a[pool_name][policy["asset_id"]]
                break
        if asset is not None and (
                asset.get("owner_id") != player.person_id
                or asset.get("status") != "owned"):
            continue
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:premium:{policy['policy_id']}:{year}",
            "account_owner_id": player.person_id,
            "category": "expenses",
            "amount": -local_price(env, player,
                           policy["premium_per_year"]),
            "description": f"Premium: {policy['kind']}"})

    # 3. value drift (deterministic, zero rng — never on reads); legs
    # return below and post through the coordinator's one poster call
    turn_id = env["turn"]["turn_id"]
    for car in a["cars"].values():
        if car.get("owner_id") != player.person_id \
                or car["status"] != "owned":
            continue
        drop = 1 + _det_hash(turn_id, car["asset_id"]) % 4  # 1..4
        car["condition"] = max(0, car["condition"] - drop)
        car["age_years"] = car.get("age_years", 0) + 1
        rate = _table_fraction(CAR_DEPRECIATION_BY_CONDITION,
                               car["condition"])
        car["current_value"] = max(
            0, car["current_value"]
            - round(car["current_value"] * rate))
    for home in a["homes"].values():
        if home.get("owner_id") != player.person_id \
                or home["status"] != "owned" or home.get("office_held"):
            continue
        lo, hi = _band(HOME_TIER_DRIFT, home["tier"])
        pct = lo + _det_hash(turn_id, home["asset_id"]) % (hi - lo + 1)
        home["current_value"] = max(
            0, home["current_value"]
            + round(home["current_value"] * pct / 100))
    for pos in a["possessions"].values():
        if pos.get("owner_id") != player.person_id \
                or pos["status"] != "owned":
            continue
        base = POSSESSION_DRIFT_BY_CATEGORY.get(pos.get("category"), -0.05)
        jitter = (_det_hash(turn_id, pos["asset_id"]) % 3 - 1) \
            * POSSESSION_DRIFT_JITTER
        pos["current_value"] = max(
            0, pos["current_value"]
            + round(pos["current_value"] * (base + jitter)))

    # 4. arrears/tenancy ageing bookkeeping: nothing persists beyond the
    # records themselves (missed_years reset on payment in loans.py)
    return {"events": events, "money_entries": entries,
            "pending_decision": None,
            "continuation": {"phase_id": "family_events",
                             "item_cursor": 0},
            "finished_turn": False}
