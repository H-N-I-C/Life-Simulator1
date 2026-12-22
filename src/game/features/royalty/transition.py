"""M12 crown/death/abdication/exile transition & regency (Batch 3).

One shared transaction chooses the crown successor ONCE — still-eligible
designation first, absolute primogeniture otherwise, or a vacant crown
(`basis: "none"`). Crown, office generation and crown-estate use rights
move together; the outgoing reign's designation is archived (never
carried into the next reign); private wills and playable continuation
stay strictly separate.
"""

from .authority import (
    _is_dead, _walk_family, assert_title_uniqueness, effective_successor)
from .catalogue import kingdom_row
from .state import ensure_royalty, next_occurrence


def _release_office_residence(env, person, kingdom_id):
    """Free $0-safe commoner housing fallback: updates `places.residence`
    directly (never paid `move_residence`, which enforces min_cash and
    closes jobs). Private homes, tenancies, pets and debts stay intact."""
    from src.game.features.places import state as places_state
    cat = kingdom_row(kingdom_id) or {}
    fallback_city = cat.get("city_id")
    pl = places_state.ensure_places(env)
    current = pl.get("residence") or {}
    if fallback_city and (not current.get("city_id")
                          or current.get("city_id") == fallback_city):
        pl["residence"] = {"city_id": fallback_city,
                           "since_turn": f"exit:{env.get('revision', 0)}"}
    return pl.get("residence")


def reconcile_crown(env, kingdom_id, *, cause="death", occurrence=None):
    """Advance (or fill a vacant) crown once for an exit/death/refill.

    Idempotent: a still-living sovereign on `cause="death"`, an unchanged
    vacancy with no eligible claimant, or an already-completed transition
    `occurrence` are no-ops (never minting new reign generations/history).
    Conflicting reuse of a non-transition occurrence raises ValueError.
    """
    st = ensure_royalty(env)
    if occurrence is not None:
        prior_occ = st["occurrences"].get(occurrence)
        if prior_occ is not None and prior_occ.get("kind") not in (
                "crown_transition", "crown_noop"):
            raise ValueError(
                f"occurrence {occurrence!r} was already used for a "
                "different royal operation")
        if prior_occ is not None and prior_occ.get("kind") == "crown_noop":
            return None
        for prior_row in st["transitions"]:
            if prior_row.get("occurrence") == occurrence:
                return prior_row
    kingdom = st["kingdoms"].get(kingdom_id)
    if kingdom is None:
        return None
    outgoing_id = kingdom.get("sovereign_id")
    if cause == "death" and outgoing_id is not None \
            and not _is_dead(env, outgoing_id):
        return None
    people = _walk_family(env)
    outgoing = people.get(outgoing_id)
    outgoing_age = outgoing.age if outgoing is not None \
        else env["player"].age

    # Pure selector revalidates THIS reign's designation before we clear it
    eff = effective_successor(env, kingdom_id)
    if outgoing_id is None and eff["person_id"] is None:
        # Unchanged vacancy: nobody exited and nobody is eligible yet.
        if occurrence is not None:
            st["occurrences"][occurrence] = {
                "kind": "crown_noop", "kingdom_id": kingdom_id,
                "reason": "vacant_no_eligible_claimant",
            }
        return None
    previous_gen = int(kingdom["office_generation"])
    des = kingdom.get("designation")
    if des is not None:
        hist = kingdom.setdefault("designation_history", [])
        hist.append({
            "occurrence": des.get("set_occurrence"),
            "action": "archived_on_transition",
            "person_id": des.get("person_id"),
            "sovereign_id": des.get("sovereign_id"),
            "office_generation": des.get("office_generation"),
            "age": outgoing_age,
        })
        del hist[:-20]

    kingdom["sovereign_id"] = eff["person_id"]
    kingdom["office_generation"] = previous_gen + 1
    kingdom["designation"] = None
    new_person = people.get(eff["person_id"]) if eff["person_id"] else None
    is_minor = bool(new_person is not None and new_person.age < 18)
    kingdom["regency"] = is_minor
    kingdom["regency_cleared_generation"] = (
        None if is_minor else kingdom["office_generation"])

    basis_line = {"designated": "Designated heir",
                  "default": "Default primogeniture",
                  "none": "Vacant crown"}[eff["basis"]]
    occ = occurrence or next_occurrence(env)
    row = {
        "occurrence": occ,
        "kingdom_id": kingdom_id,
        "office_generation": previous_gen,
        "previous_sovereign_id": outgoing_id,
        "new_sovereign_id": eff["person_id"],
        "cause": cause,
        "basis": eff["basis"],
        "basis_label": basis_line,
        "fallback_reason": eff["fallback_reason"],
        "age": outgoing_age,
        "person_id": outgoing_id,
        "new_holder_label": eff["label"],
    }
    st["transitions"].append(row)
    st["occurrences"][occ] = {
        "kind": "crown_transition", "kingdom_id": kingdom_id,
        "office_generation": previous_gen + 1,
    }
    assert_title_uniqueness(env)
    return row


def reconcile_crown_for_deceased(env, person_id):
    """Run the crown transition if `person_id` was a reigning sovereign."""
    if not _is_dead(env, person_id):
        return None
    st = ensure_royalty(env)
    for kid, kingdom in st["kingdoms"].items():
        if kingdom.get("sovereign_id") == person_id:
            return reconcile_crown(env, kid, cause="death")
    return None


def clear_regency_on_adulthood(env, service=None):
    """Clear an under-18 sovereign's regency ONCE at the 18th-birthday
    `relations_age` seam (guarded by office_generation). Never re-awards
    the office or an extra allowance."""
    from .authority import _walk_family
    st = ensure_royalty(env)
    people = _walk_family(env)
    cleared = []
    for kid, kingdom in st["kingdoms"].items():
        if not kingdom.get("regency"):
            continue
        sov_id = kingdom.get("sovereign_id")
        sov = people.get(sov_id)
        if sov is None or _is_dead(env, sov_id) or sov.age < 18:
            continue
        if kingdom.get("regency_cleared_generation") == kingdom["office_generation"]:
            continue
        kingdom["regency"] = False
        kingdom["regency_cleared_generation"] = kingdom["office_generation"]
        cleared.append(sov_id)
        if service is not None:
            service._journal(
                env, "royalty",
                f"{sov.name} came of age at 18 and took up the full powers "
                "of the crown; the regency ended.",
                [sov_id])
    return cleared
