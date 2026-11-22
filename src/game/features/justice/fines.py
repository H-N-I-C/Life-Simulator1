"""M9 fine accounting (A-owned): the fine amount lives in the case's
SENTENCE record (C's pay_fine reads it from the envelope, not a
ledger workaround); payment progress rides the case's fines_paid
counter. Migration-safe: records without an amount key read as 0.
"""

from src.game.features.justice.state import ensure_justice


def fine_sentences(env, person):
    js = ensure_justice(env)
    out = []
    for case in js["cases"].values():
        if case.get("owner_id") != person.person_id:
            continue
        outcome = (case.get("court") or {}).get("outcome")
        sentence = outcome and outcome.get("sentence")
        if sentence and sentence.get("type") == "fine":
            out.append((case, sentence))
    return out


def fine_owed(env, person, case_id=None):
    """Unpaid fine total — one case or across the person's cases.
    Older records without `amount` read as 0 (migration-safe)."""
    total = 0
    for case, sentence in fine_sentences(env, person):
        if case_id is not None and case["case_id"] != case_id:
            continue
        amount = int(sentence.get("amount") or 0)
        total += max(0, amount - case.get("fines_paid", 0))
    return total


def record_fine_payment(env, person, case_id, amount):
    """C's pay_fine calls this AFTER posting its ledger leg: the
    envelope's fines_paid advances by the PAID portion, capped at the
    owed amount (typed 409 when nothing is owed / overpayment)."""
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount <= 0:
        raise ValueError("amount must be a positive int")
    js = ensure_justice(env)
    case = js["cases"].get(case_id)
    if case is None or case.get("owner_id") != person.person_id:
        raise ValueError("no such case")
    outcome = (case.get("court") or {}).get("outcome")
    sentence = outcome and outcome.get("sentence")
    if not sentence or sentence.get("type") != "fine":
        raise PermissionError("that case has no fine")
    owed = max(0, int(sentence.get("amount") or 0)
               - case.get("fines_paid", 0))
    if owed <= 0:
        raise PermissionError("that fine is already paid")
    if amount > owed:
        raise PermissionError(
            f"only ${owed} remains on that fine")
    case["fines_paid"] = case.get("fines_paid", 0) + amount
    return case["fines_paid"]
