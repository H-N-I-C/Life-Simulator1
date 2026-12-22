"""M12 annual royalty hook (Batch 2) — runs in `m7_events` AFTER fame.

Resets per-age duty counters, refreshes non-cash crown-estate service
from the sovereign's approval, reconciles newborn/marital membership,
and returns ONE annual household allowance leg per eligible player
office keyed by `(kingdom_id, person_id, age)` — never revision ids.
"""

from .authority import _is_dead, membership
from .lifecycle import reconcile_household_memberships
from .state import ALLOWANCE_BY_OFFICE, ensure_royalty


def allowance_occurrence(kingdom_id, person_id, age):
    return f"m12:allowance:{kingdom_id}:{person_id}:age{age}"


def annual_hook(env, service, rng=None):
    """Return `(events, money_entries)` for the coordinator's one poster."""
    from src.game.features.royalty import apply_event_approval  # noqa: F401
    st = ensure_royalty(env)
    events = []
    if not st["kingdoms"]:
        return events, []

    reconcile_household_memberships(env)
    player = env["player"]
    pid = player.person_id
    age = player.age

    for life in st["lives"].values():
        if life.get("duty_age") is not None and life["duty_age"] != age:
            life["duty_used"] = 0
            life["duty_age"] = None

    from .estates import sync_catalogue_estates
    from .transition import reconcile_crown_for_deceased
    for kid, kingdom in list(st["kingdoms"].items()):
        sync_catalogue_estates(env, kid)
        sov_id = kingdom.get("sovereign_id")
        if sov_id is not None and _is_dead(env, sov_id):
            reconcile_crown_for_deceased(env, sov_id)
            sov_id = kingdom.get("sovereign_id")
        if sov_id is not None and not _is_dead(env, sov_id):
            sov_life = st["lives"].get(sov_id) or {}
            approval = int(sov_life.get("approval", 50))
            kingdom["estate_service"] = "reduced" if approval < 25 else "full"

    money = []
    if not _is_dead(env, pid):
        mem = membership(env, pid)
        if mem is not None and mem["office"] in ALLOWANCE_BY_OFFICE \
                and not mem["renounced"] and not mem["exiled"]:
            kid = mem["kingdom_id"]
            amount = ALLOWANCE_BY_OFFICE[mem["office"]]
            occ = allowance_occurrence(kid, pid, age)
            if occ not in st["occurrences"]:
                st["occurrences"][occ] = {
                    "kind": "allowance", "person_id": pid,
                    "kingdom_id": kid, "office": mem["office"],
                    "amount": amount,
                }
                life = st["lives"].setdefault(pid, {})
                life["last_allowance_age"] = age
                life["last_allowance_amount"] = amount
                money.append({
                    "phase": "m7_events",
                    "occurrence_id": occ,
                    "account_owner_id": pid,
                    "category": "income",
                    "amount": amount,
                    "description": (
                        f"Annual royal household allowance "
                        f"({mem['office']})"),
                })
                events.append({
                    "kind": "royalty",
                    "text": (f"I received my ${amount:,} annual royal "
                             f"household allowance as {mem['office']}."),
                    "person_ids": [pid],
                    "changes": {"money": amount},
                })
    return events, money
