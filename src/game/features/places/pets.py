"""M7 pets (A-owned, FROZEN §5 + rulings 10/11).

Envelope entities with a lifespan drawn ONCE at adoption (stored,
never re-sampled — replay/undo safe). The yearly step (A's finance
phase) posts ONE care leg per alive pet (multiplier-adjusted), ages
them, and turns deaths into QUIET journal moments (ruling 10: never
a forced popup; pets are never kin/romance bindable). Succession:
the pet survives to the heir (owner_id re-pointed at continue_as).
"""

import random as _random

from src.game.features.places.state import (
    PET_STATUSES, _turn, ensure_pets)


def _species(catalogue_id):
    try:
        from src.game.content import places as content
        return content.species(catalogue_id)
    except Exception:
        return None


def _household_has_parent(player):
    for rel in getattr(player, "relations", []) or []:
        if type(rel).__name__ == "Parent":
            return True
    return False


def has_pet_housing(env, person):
    """Owns a home, or rents a pet-friendly listing (C's M5 schema
    addition `pets_allowed`, default true). Read-only leaf probe."""
    from src.game.features.assets import state as assets_state
    assets = assets_state.ensure(env)
    for home in assets["homes"].values():
        if home.get("owner_id") != person.person_id:
            continue
        if home.get("status") == "owned":
            return True
        if home.get("status") == "rented":
            listing = None
            try:
                from src.game.content import assets as assets_content
                listing = assets_content.home(home.get("catalogue_id"))
            except Exception:
                listing = None
            if listing is None \
                    or listing.get("pets_allowed", True):
                return True
    return False


def adopt_pet(env, person, *, species_id, name, rng=None):
    """The ONLY pet-creation mutator. Name validated typed 400; age
    gate 16 solo / 8 with a household parent; housing gate per the
    species. The lifespan is drawn here through the given rng (callers
    inside commands pass nothing and ride the seeded simulation
    stream) and STORED on the entity."""
    ps = ensure_pets(env)
    if not isinstance(name, str) or not name.strip():
        raise ValueError("your pet needs a name")
    name = name.strip()
    if len(name) > 24:
        raise ValueError("that name is too long (24 characters max)")
    species = _species(species_id)
    if species is None:
        # catalogue absent: minimal defaults so the engine stays usable
        species = {"species_id": species_id, "label": species_id,
                   "adoption_fee": 0, "care_cost_per_year": 300,
                   "lifespan_years": [8, 14], "min_age": 16,
                   "housing_gate": None}
    min_age = int(species.get("min_age") or 16)
    effective = 8 if _household_has_parent(person) else min_age
    if person.age < effective:
        raise PermissionError(
            f"you must be at least {effective} to adopt a pet")
    if species.get("housing_gate") == "no_rental_ban" \
            and not has_pet_housing(env, person):
        raise PermissionError("your current home does not allow pets")
    draw = rng if rng is not None else _random
    lo, hi = species.get("lifespan_years") or [8, 14]
    lifespan = draw.randint(int(lo), int(hi))
    pet_id = f"pet_{ps['next_num']}"
    ps["next_num"] += 1
    ps["entries"][pet_id] = {
        "pet_id": pet_id, "name": name, "species_id": species_id,
        "label": species.get("label", species_id),
        "adopted_turn": _turn(env), "owner_id": person.person_id,
        "age_years": 0, "lifespan_years": lifespan,
        "care_cost_per_year": int(species.get("care_cost_per_year")
                                  or 300),
        "status": "alive", "deceased_turn": None}
    return pet_id


def rehome_pet(env, person, pet_id):
    """ALWAYS legal (no trap, ruling 11 spirit): the pet leaves the
    household; the record is removed (C's journal pool carries the
    beat). No refund either way."""
    ps = ensure_pets(env)
    pet = ps["entries"].get(pet_id)
    if pet is None or pet.get("owner_id") != person.person_id:
        raise ValueError("no such pet")
    del ps["entries"][pet_id]


def owns_pet(env, person, species=None, any_pet=False):
    ps = ensure_pets(env)
    for pet in ps["entries"].values():
        if pet.get("owner_id") != person.person_id \
                or pet.get("status") != "alive":
            continue
        if any_pet or species is None \
                or pet.get("species_id") == species:
            return True
    return False


def pet_status(env, pet, turn=None):
    """Frozen vocabulary (FROZEN §9): newly_adopted (adopted this
    year), getting_on (age >= 0.8 x lifespan), healthy."""
    turn = turn if turn is not None else _turn(env)
    if pet.get("adopted_turn") == turn:
        return "newly_adopted"
    if pet["age_years"] * 5 >= pet["lifespan_years"] * 4:
        return "getting_on"
    return "healthy"


def age_pets(env, person, entries, events, turn=None):
    """Yearly finance-phase step: ONE care leg per alive pet
    (frozen key fin:pet:{pet_id}:{year}, residence-multiplier
    adjusted), then ageing and quiet rainbow-day deaths (ruling 10)."""
    ps = ensure_pets(env)
    turn = turn if turn is not None else _turn(env)
    from src.game.features.places.residence import local_price
    for pet_id in sorted(ps["entries"]):
        pet = ps["entries"][pet_id]
        if pet.get("owner_id") != person.person_id \
                or pet.get("status") != "alive":
            continue
        cost = local_price(env, person,
                           pet["care_cost_per_year"])
        entries.append({
            "phase": "finance",
            "occurrence_id": f"fin:pet:{pet_id}:{turn}",
            "account_owner_id": person.person_id,
            "category": "expenses", "amount": -cost,
            "description": f"Pet care: {pet['name']}"})
        pet["age_years"] += 1
        if pet["age_years"] >= pet["lifespan_years"]:
            pet["status"] = "deceased"
            pet["deceased_turn"] = turn
            events.append({
                "kind": "event",
                "text": f"{pet['name']} passed away, quietly, at "
                        f"{pet['age_years']}.",
                "person_ids": [person.person_id],
                "changes": {}})
    return entries, events
