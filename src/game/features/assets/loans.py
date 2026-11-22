"""M5 loan amortisation / arrears / repossession (A-owned).

The yearly finance phase (phase.py) drives these helpers; the money
legs return as money_entries and post through the one ledger authority.
Frozen thresholds: 3 consecutive missed payments -> default
(repossession for secured loans, deficiency loan otherwise).
"""

from src.game.features.assets.state import (
    LATE_FEE, MISSES_BEFORE_DEFAULT, ensure)


def accrue_year_interest(loan):
    """One year's simple interest on the remaining principal (rounded)."""
    interest = round(loan["principal_remaining"]
                     * loan["annual_rate_bp"] / 10000)
    loan["principal_remaining"] += interest
    return interest


def service_loan(env, person, loan, year, available=None):
    """Attempt the scheduled payment for one loan in the finance phase.
    Returns (money_entries, events). `available` is a one-element list
    holding the RUNNING cash budget for this year (Codex P1 #3): each
    emitted payment or fee is RESERVED here before the next liability
    is checked, so two individually affordable but jointly
    unaffordable loans cannot both drain the same opening balance.
    Affordable -> payment leg, arrears reset; unaffordable -> missed
    payment (late fee, happiness hit, journal) and at 3 consecutive
    misses -> default. The deficiency loan from a default posts its
    loan_borrow leg PAIRED with an equal settlement leg (net cash 0,
    Codex P1 #2)."""
    entries = []
    events = []
    loan_id = loan["loan_id"]
    due = min(loan["payment_per_year"], loan["principal_remaining"])
    # TEST HOOK (tests only, never a player path): a forced miss makes
    # this scheduled payment unaffordable regardless of cash, so D's
    # journeys reach the arrears ladder deterministically
    from src.game.features.assets import test_hooks as _test_hooks
    forced_miss = _test_hooks.consume_forced_miss(env, person)
    cash = available if available is not None else [person.money]
    if cash[0] >= due and not forced_miss:
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:loan:{loan_id}:{year}",
            "account_owner_id": person.person_id,
            "category": "loan_repay", "amount": -due,
            "description": f"Loan payment: {loan_id}"})
        cash[0] -= due
        loan["principal_remaining"] -= due
        loan["missed_years"] = 0
        if loan["principal_remaining"] <= 0:
            loan["principal_remaining"] = 0
            loan["status"] = "paid_off"
            events.append({
                "kind": "event",
                "text": f"I made the final payment on my loan ({loan_id}).",
                "person_ids": [person.person_id], "changes": {}})
        return entries, events
    # missed payment
    loan["missed_years"] += 1
    person.change_happiness(-5)
    cash[0] -= LATE_FEE
    entries.append({
        "phase": "finance",
        "occurrence_id": f"fin:late:{loan_id}:{year}",
        "account_owner_id": person.person_id,
        "category": "other", "amount": -LATE_FEE,
        "description": f"Missed payment fee: {loan_id}"})
    events.append({
        "kind": "event",
        "text": f"I missed a payment on my loan ({loan_id}).",
        "person_ids": [person.person_id],
        "changes": {"happiness": -5, "money": -LATE_FEE}})
    if loan["missed_years"] >= MISSES_BEFORE_DEFAULT:
        d_entries, d_events = default_loan(env, person, loan)
        entries.extend(d_entries)
        events.extend(d_events)
    return entries, events


def default_loan(env, person, loan):
    """3 consecutive misses: repossess the secured asset (deficiency
    loan for any shortfall) or convert an unsecured loan into a
    default_deficiency loan. The new debt posts one loan_borrow leg."""
    a = ensure(env)
    entries = []
    events = []
    loan_id = loan["loan_id"]
    if loan.get("secured_by"):
        r_entries, r_events = repossess(env, person, loan_id)
        entries.extend(r_entries)
        events.extend(r_events)
    else:
        remaining = loan["principal_remaining"]
        loan["status"] = "defaulted"
        deficiency_id = f"l_def_{loan_id}"
        a["loans"][deficiency_id] = {
            "loan_id": deficiency_id, "kind": "default_deficiency",
            "principal_original": remaining,
            "principal_remaining": remaining,
            "annual_rate_bp": loan["annual_rate_bp"],
            "term_years": max(1, loan["term_years"]),
            "payment_per_year": loan["payment_per_year"],
            "secured_by": None, "start_turn": env.get("turn", {}).get(
                "turn_id", ""), "status": "active",
            "missed_years": 0, "owner_id": person.person_id}
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:deficiency:{loan_id}",
            "account_owner_id": person.person_id,
            "category": "loan_borrow", "amount": remaining,
            "description": f"Default deficiency: {loan_id}"})
        # Codex P1 #2: the borrow leg is paired with an equal
        # settlement leg (net cash 0 — a debt TRANSFER, not an
        # advance); the defaulted loan's balance moves to the
        # deficiency loan
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:settle:{loan_id}",
            "account_owner_id": person.person_id,
            "category": "loan_repay", "amount": -remaining,
            "description": f"Defaulted debt settled: {loan_id}"})
        loan["principal_remaining"] = 0
        events.append({
            "kind": "event",
            "text": "My defaulted debt was handed to a collections "
                    f"agency ({loan_id}).",
            "person_ids": [person.person_id], "changes": {}})
    return entries, events


def repossess(env, person, loan_id):
    """Internal applier: the secured asset leaves the household; any
    deficiency (debt beyond the asset's value) becomes an unsecured
    default_deficiency loan with its loan_borrow leg. Journal + typed
    event for C's hooks."""
    a = ensure(env)
    loan = a["loans"][loan_id]
    entries = []
    asset_id = loan.get("secured_by")
    record = None
    for pool_name in ("homes", "cars"):
        if asset_id in a[pool_name]:
            record = a[pool_name][asset_id]
            break
    remaining = loan["principal_remaining"]
    value = int(record.get("current_value", 0)) if record else 0
    deficiency = max(0, remaining - value)
    loan["status"] = "defaulted"
    label = record.get("label", asset_id) if record else asset_id
    if record is not None:
        record["status"] = "repossessed"
        record["owner_id"] = None  # leaves the household
        if record.get("mortgage_id") == loan_id:
            record["mortgage_id"] = None
        if record.get("loan_id") == loan_id:
            record["loan_id"] = None
    # Codex #8: repossession ends ownership — attached policies go too
    for policy_id in [pid_ for pid_, pol in a["policies"].items()
                       if pol.get("asset_id") == asset_id]:
        del a["policies"][policy_id]
    events = [{
        "kind": "event",
        "text": f"My {label} was repossessed.",
        "person_ids": [person.person_id],
        "changes": {"happiness": -10}}]
    person.change_happiness(-10)
    if deficiency:
        deficiency_id = f"l_def_{loan_id}"
        payment = max(1, round(
            deficiency / max(1, loan["term_years"])
            + round(deficiency * loan["annual_rate_bp"] / 10000)))
        a["loans"][deficiency_id] = {
            "loan_id": deficiency_id, "kind": "default_deficiency",
            "principal_original": deficiency,
            "principal_remaining": deficiency,
            "annual_rate_bp": loan["annual_rate_bp"],
            "term_years": max(1, loan["term_years"]),
            "payment_per_year": payment,
            "secured_by": None,
            "start_turn": env.get("turn", {}).get("turn_id", ""),
            "status": "active", "missed_years": 0,
            "owner_id": person.person_id}
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:deficiency:{loan_id}",
            "account_owner_id": person.person_id,
            "category": "loan_borrow", "amount": deficiency,
            "description": f"Repossession deficiency: {loan_id}"})
        # Codex P1 #2: pair the deficiency advance with an equal
        # settlement leg (net cash 0); the repossessed asset itself
        # covers the rest of the debt (asset transfer, no cash leg)
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:settle:{loan_id}",
            "account_owner_id": person.person_id,
            "category": "loan_repay", "amount": -deficiency,
            "description": f"Repossessed debt settled: {loan_id}"})
        loan["principal_remaining"] = 0
        events.append({
            "kind": "event",
            "text": "I still owe money after the repossession "
                    f"({deficiency_id}).",
            "person_ids": [person.person_id], "changes": {}})
    return entries, events
