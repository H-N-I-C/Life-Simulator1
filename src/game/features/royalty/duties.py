"""M12 public duties, approval and once-a-year rest (A-owned, Batch 2).

Approval (0-100) measures personal public-service trust, never fame;
low approval (<25, Embattled) reduces crown-estate household service
without touching succession law or underflowing cash. Duty counts and
rest reset on the game-age year, never revision-derived turn ids.
"""

from src.game.finance import Ledger

from .authority import _is_dead, is_active_household_member, membership
from .catalogue import duty_row
from .eligibility import (
    INACTIVE_DUTY_REASON, INACTIVE_REST_REASON, eligibility)
from .state import (
    APPROVAL_MAX, APPROVAL_MIN, DUTY_BUDGET_ADULT, DUTY_BUDGET_YOUTH,
    REST_STRESS_RELIEF, ensure_royalty, next_occurrence)


def duty_budget(person):
    return DUTY_BUDGET_YOUTH if getattr(person, "age", 0) < 18 \
        else DUTY_BUDGET_ADULT


def duty_used_this_year(env, person):
    life = ensure_royalty(env)["lives"].get(getattr(person, "person_id", None))
    if life is not None and life.get("duty_age") == person.age:
        return int(life.get("duty_used", 0))
    return 0


def _apply_stress(person, delta):
    """Apply stress directly (Player.change_stress is a no-op while
    unemployed); returns the ACTUAL clamped delta."""
    before = int(getattr(person, "stress", 0) or 0)
    after = max(0, min(100, before + int(delta)))
    person.stress = after
    return after - before


def _sync_service(kingdom, approval):
    kingdom["estate_service"] = "reduced" if approval < 25 else "full"


def apply_event_approval(env, person, delta, *, occurrence=None):
    """Bounded approval delta (clamped 0-100), deduped by occurrence;
    returns the ACTUAL applied delta. No ledger leg."""
    if not isinstance(delta, int) or isinstance(delta, bool):
        raise ValueError("approval delta must be an int")
    st = ensure_royalty(env)
    if occurrence and occurrence in st["occurrences"]:
        return st["occurrences"][occurrence].get("approval_delta", 0)
    pid = person.person_id
    life = st["lives"].setdefault(pid, {
        "approval": 50, "duty_used": 0, "duty_age": None,
        "rest_age": None, "encounter_age": None,
        "introduced_npc_ids": [], "arc_flags": {}})
    before = life["approval"]
    life["approval"] = max(APPROVAL_MIN, min(APPROVAL_MAX, before + delta))
    actual = life["approval"] - before
    mem = membership(env, pid)
    if mem is not None and mem["is_sovereign"]:
        _sync_service(st["kingdoms"][mem["kingdom_id"]], life["approval"])
    occ = occurrence or next_occurrence(env)
    st["occurrences"][occ] = {"kind": "approval", "approval_delta": actual,
                              "person_id": pid}
    return actual


def perform_duty(env, person, *, duty_id, occurrence=None):
    """Perform one royal duty within the annual count budget; applies
    approval + stress ONCE here and returns the real applied deltas.
    A repeated server `occurrence` replays the stored result BEFORE
    touching budget/stress or evaluating the fresh-action exhaustion
    gate; conflicting reuse of the key raises ValueError (400)."""
    if not isinstance(duty_id, str) or duty_row(duty_id) is None:
        raise ValueError(f"unknown royal duty: {duty_id!r}")
    st = ensure_royalty(env)
    pid = person.person_id
    if occurrence is not None:
        prior = st["occurrences"].get(occurrence)
        if prior is not None:
            if prior.get("kind") == "duty" and prior.get("person_id") == pid \
                    and prior.get("duty_id") == duty_id:
                return {k: prior[k] for k in (
                    "duty_id", "approval_delta", "stress_delta",
                    "budget_used", "budget_remaining")}
            raise ValueError(
                f"occurrence {occurrence!r} was already used for a "
                "different royal operation")
    from .eligibility import duty_cost
    gate = eligibility(env, person, "royal_duty", {"duty_id": duty_id})
    if not gate["enabled"]:
        raise PermissionError(gate["reason"])
    row = duty_row(duty_id)
    cost = duty_cost(row)
    if cost and getattr(person, "money", 0) < cost:
        raise PermissionError(
            f"this duty costs ${cost:,} and you have ${person.money:,}")

    occ = occurrence or next_occurrence(env)
    life = st["lives"].setdefault(pid, {
        "approval": 50, "duty_used": 0, "duty_age": None,
        "rest_age": None, "encounter_age": None,
        "introduced_npc_ids": [], "arc_flags": {}})
    if life.get("duty_age") != person.age:
        life["duty_used"] = 0
        life["duty_age"] = person.age
    life["duty_used"] += 1
    used = life["duty_used"]
    remaining = max(0, duty_budget(person) - used)

    if cost:
        Ledger(env).post_many(env.get("turn", {}).get(
            "turn_id") or f"t_{env['revision']}", person.age, [{
                "phase": "m7_events",
                "occurrence_id": f"m12:duty:{pid}:{occ}",
                "account_owner_id": pid, "category": "expenses",
                "amount": -cost,
                "description": f"Royal duty: {row.get('label') or duty_id}"}])

    approval_delta = apply_event_approval(
        env, person, int(row.get("approval_delta", 0)),
        occurrence=f"{occ}:approval")
    stress_delta = _apply_stress(person, int(row.get("stress_delta", 0)))
    result = {"duty_id": duty_id, "approval_delta": approval_delta,
              "stress_delta": stress_delta, "budget_used": used,
              "budget_remaining": remaining}
    st["occurrences"][occ] = {
        "kind": "duty", "person_id": pid,
        "money_amount": -cost if cost else 0, **result}
    return result


def decline_duty(env, person, *, duty_id=None, occurrence=None):
    """Free no-op exit (Claude Batch-2 r2 ruling): ALWAYS succeeds with
    zero budget, approval, stress or cash change — including for a
    former marriage-only consort declining a stored duty prompt."""
    return {"duty_id": duty_id, "approval_delta": 0, "stress_delta": 0,
            "budget_used": duty_used_this_year(env, person),
            "budget_remaining": max(0, duty_budget(person)
                                    - duty_used_this_year(env, person))}


def rest(env, person, *, occurrence=None):
    """Once per age year, free: -8 stress (clamped at 0), no approval
    delta. Exhausted rest refuses typed 409 before mutation."""
    st = ensure_royalty(env)
    pid = getattr(person, "person_id", None)
    if not is_active_household_member(env, pid):
        raise PermissionError(INACTIVE_REST_REASON)
    life = st["lives"].get(pid)
    if life is not None and life.get("rest_age") == person.age:
        from .eligibility import REST_EXHAUSTED_REASON
        raise PermissionError(REST_EXHAUSTED_REASON)
    occ = occurrence or next_occurrence(env)
    life = st["lives"].setdefault(pid, {
        "approval": 50, "duty_used": 0, "duty_age": None,
        "rest_age": None, "encounter_age": None,
        "introduced_npc_ids": [], "arc_flags": {}})
    actual = _apply_stress(person, -REST_STRESS_RELIEF)
    life["rest_age"] = person.age
    st["occurrences"][occ] = {"kind": "rest", "person_id": pid,
                              "stress_delta": actual}
    return {"rested": True, "approval_delta": 0, "stress_delta": actual,
            "rest_age": person.age}
