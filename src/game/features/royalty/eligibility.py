"""M12 pure eligibility authority (FROZEN v1 §A2 + Frozen shapes).

Single read gate shared by C's `royalty_specs`, event serve checks and
A's applier rechecks. Pure: never mutates the envelope, never mints
occurrences, and never raises on unknown catalogue ids.
"""

from .authority import (
    _crown_block_reason, _is_dead, is_active_household_member, membership)
from .catalogue import duty_row, kingdom_row
from .state import (
    DUTY_BUDGET_ADULT, DUTY_BUDGET_YOUTH, ENCOUNTER_COOLDOWN_YEARS,
    ENCOUNTER_MIN_AGE, RETURN_COOLDOWN_YEARS, ensure_royalty)

VISIT_COOLDOWN_REASON = (
    "you have already attended a royal household gathering this year; "
    "next year brings a fresh introduction")
ADULT_VISIT_REASON = (
    "you must be 18 or older to attend a royal household gathering")
ADULT_DESIGNATE_REASON = (
    "only an adult sovereign outside a regency can designate an heir")
CONFIRM_DESIGNATE_REASON = (
    "explicit confirmation is required to change the crown heir")
DUTY_EXHAUSTED_REASON = (
    "you have completed your royal duties for this year; next year "
    "brings a fresh budget")
REST_EXHAUSTED_REASON = "you have already taken your rest this year"
INACTIVE_DUTY_REASON = "only active royal household members perform royal duties"
INACTIVE_REST_REASON = "only active royal household members can take royal rest"

_LATER_BATCH_ACTIONS = ("royal_abdicate", "royal_request_return")


def duty_cost(row):
    cost = (row or {}).get("money_cost", 0)
    if not isinstance(cost, int) or isinstance(cost, bool) or cost < 0:
        return 0
    return cost


def _result(enabled, reason=None, known_costs=None):
    return {"enabled": bool(enabled), "reason": reason,
            "known_costs": list(known_costs or [])}


def _duty_gate(env, person, duty_id, occurrence=None):
    pid = getattr(person, "person_id", None)
    st = ensure_royalty(env)
    if occurrence is not None:
        prior = st["occurrences"].get(occurrence)
        if prior is not None:
            if prior.get("kind") == "duty" and prior.get("person_id") == pid \
                    and prior.get("duty_id") == duty_id:
                return _result(True)
            return _result(False, "that royal occurrence was already used for a different action")
    if not is_active_household_member(env, pid):
        return _result(False, INACTIVE_DUTY_REASON)
    row = duty_row(duty_id)
    if row is None:
        return _result(False, "unknown royal duty")
    age = getattr(person, "age", 0)
    min_age = row.get("min_age", 18)
    if not isinstance(min_age, int) or age < min_age:
        return _result(False, row.get("age_reason")
                       or f"you must be {min_age} or older for this duty")
    if age < 18 and not row.get("supervised", False):
        return _result(False, "that duty is for adults; supervised youth duties are listed separately")
    life = st["lives"].get(pid)
    used = int(life.get("duty_used", 0)) \
        if life is not None and life.get("duty_age") == age else 0
    budget = DUTY_BUDGET_YOUTH if age < 18 else DUTY_BUDGET_ADULT
    if used >= budget:
        return _result(False, DUTY_EXHAUSTED_REASON)
    cost = duty_cost(row)
    costs = [{"kind": "money", "amount": cost}] if cost else []
    if cost and getattr(person, "money", 0) < cost:
        return _result(False, f"this duty costs ${cost:,} and you have "
                       f"${person.money:,}", costs)
    return _result(True, None, costs)


def _rest_gate(env, person):
    if not is_active_household_member(env, getattr(person, "person_id", None)):
        return _result(False, INACTIVE_REST_REASON)
    life = ensure_royalty(env)["lives"].get(person.person_id)
    if life is not None and life.get("rest_age") == person.age:
        return _result(False, REST_EXHAUSTED_REASON)
    return _result(True)


def _visit_gate(env, person, kid):
    if kingdom_row(kid) is None:
        return _result(False, "unknown royal household")
    age = getattr(person, "age", 0)
    if age < ENCOUNTER_MIN_AGE:
        return _result(False, ADULT_VISIT_REASON)
    life = ensure_royalty(env)["lives"].get(getattr(person, "person_id", None))
    last_age = (life or {}).get("encounter_age")
    if last_age is not None and age - last_age < ENCOUNTER_COOLDOWN_YEARS:
        return _result(False, VISIT_COOLDOWN_REASON)
    return _result(True)


def _designate_gate(env, sovereign, person_id, confirmed):
    if confirmed is False:
        return _result(False, CONFIRM_DESIGNATE_REASON)
    pid = getattr(sovereign, "person_id", None)
    mem = membership(env, pid)
    if mem is None or not mem["is_sovereign"] or _is_dead(env, pid):
        return _result(False, "only the reigning sovereign can name a crown heir")
    kingdom = ensure_royalty(env)["kingdoms"][mem["kingdom_id"]]
    if getattr(sovereign, "age", 0) < 18 or kingdom.get("regency"):
        return _result(False, ADULT_DESIGNATE_REASON)
    if person_id is None:
        if kingdom.get("designation") is None:
            return _result(False, "there is no heir designation to revoke")
        return _result(True)
    if not isinstance(person_id, str) or not person_id:
        return _result(False, "person_id must be a non-empty string or null")
    if person_id == pid:
        return _result(False, "the reigning sovereign already holds the crown")
    block = _crown_block_reason(env, kingdom, person_id)
    if block is not None:
        return _result(False, block)
    return _result(True)


def eligibility(env, person, action_id, payload):
    """Pure read authority -> {enabled, reason, known_costs}."""
    if not isinstance(payload, dict):
        return _result(False, "payload must be an object")
    if action_id == "royal_household_visit":
        kid = payload.get("kingdom_id")
        if not isinstance(kid, str) or not kid:
            return _result(False, "a royal household is required")
        return _visit_gate(env, person, kid)
    if action_id == "royal_designate_heir":
        if "person_id" not in payload:
            return _result(False, "person_id is required (explicit null revokes)")
        return _designate_gate(env, person, payload["person_id"],
                               payload.get("confirmed"))
    if action_id == "royal_duty":
        duty_id = payload.get("duty_id")
        if not isinstance(duty_id, str) or not duty_id:
            return _result(False, "a duty_id is required")
        occ = payload.get("occurrence")
        return _duty_gate(env, person, duty_id,
                          occ if isinstance(occ, str) else None)
    if action_id == "royal_rest":
        return _rest_gate(env, person)
    if action_id == "royal_abdicate":
        kid = payload.get("kingdom_id")
        if not isinstance(kid, str) or not kid:
            return _result(False, "a kingdom_id is required")
        return _abdicate_gate(env, person, kid, payload.get("confirmed"))
    if action_id == "royal_request_return":
        kid = payload.get("kingdom_id")
        if not isinstance(kid, str) or not kid:
            return _result(False, "a kingdom_id is required")
        return _return_gate(env, person, kid, payload.get("confirmed"))
    raise ValueError(f"unknown royalty action: {action_id!r}")


def _abdicate_gate(env, person, kid, confirmed):
    if confirmed is False:
        return _result(False, "explicit confirmation is required to abdicate")
    pid = getattr(person, "person_id", None)
    mem = membership(env, pid)
    if mem is None or mem["kingdom_id"] != kid or not mem["is_sovereign"] \
            or _is_dead(env, pid):
        return _result(False, "only the reigning sovereign of this kingdom can abdicate")
    kingdom = ensure_royalty(env)["kingdoms"][kid]
    if getattr(person, "age", 0) < 18 or kingdom.get("regency"):
        return _result(False, "a minor sovereign under a regency cannot abdicate")
    return _result(True)


def _return_gate(env, person, kid, confirmed):
    if confirmed is False:
        return _result(False, "explicit confirmation is required to return from exile")
    pid = getattr(person, "person_id", None)
    rec = ensure_royalty(env)["members"].get(pid)
    if rec is None or rec["kingdom_id"] != kid or _is_dead(env, pid):
        return _result(False, "you are not an exiled member of this royal household")
    if not rec["exiled"]:
        return _result(False, "you are not currently in exile")
    exiled_at = rec.get("exiled_at_age")
    if exiled_at is not None and getattr(person, "age", 0) - exiled_at < RETURN_COOLDOWN_YEARS:
        return _result(False, "you can request to return after one full year in exile")
    return _result(True)
