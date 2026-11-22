"""M7 projections (A-owned, FROZEN §9 + ruling 6).

state.places / state.pets / state.licences. `state.trip` is STRUCK
(ruling 6): no trip key is projected. B renders these verbatim; move
eligibility is NOT here (C's per-city specs are the single source).
"""

from src.game.features.places.licences import attempts_used_this_year
from src.game.features.places.pets import pet_status
from src.game.features.places.residence import residence_view
from src.game.features.places.state import (
    ensure_licences, ensure_pets, ensure_places)


def places_views(env):
    player = env["player"]
    places = ensure_places(env)
    pets = ensure_pets(env)
    licences = ensure_licences(env)
    pets_out = []
    for pet in sorted(pets["entries"].values(),
                      key=lambda p: p["pet_id"]):
        if pet.get("owner_id") != player.person_id:
            continue
        # deceased pets STAY in the projection with status "deceased"
        # (D pet_end: the goodbye must be visible; no lifetime figures
        # — the frozen no-spoiler pin still holds)
        if pet.get("status") == "deceased":
            pets_out.append({
                "pet_id": pet["pet_id"], "name": pet["name"],
                "species_id": pet["species_id"], "label": pet["label"],
                "age_years": pet["age_years"],
                "care_cost_per_year": pet["care_cost_per_year"],
                "status": "deceased",
            })
            continue
        pets_out.append({
            "pet_id": pet["pet_id"], "name": pet["name"],
            "species_id": pet["species_id"], "label": pet["label"],
            "age_years": pet["age_years"],
            "care_cost_per_year": pet["care_cost_per_year"],
            "status": pet_status(env, pet),
        })
    labels = {"driving": "Driving licence"}
    cat = None
    try:
        from src.game.content import places as content
        cat = content.licence("driving")
    except Exception:
        cat = None
    if cat is not None:
        labels["driving"] = cat.get("label", labels["driving"])
    licences_out = []
    for entry in sorted(licences["entries"].values(),
                        key=lambda e: (e.get("licence_id") or "",
                                       e.get("owner_id") or "")):
        if entry.get("owner_id") != player.person_id:
            continue  # another life's record (Codex #1); a missing
        # owner is never a wildcard — load normalization assigns one
        if entry["stage"] == "none":
            continue
        licences_out.append({
            "licence_id": entry["licence_id"],
            "label": labels.get(entry["licence_id"],
                                entry["licence_id"]),
            "stage": entry["stage"],
            "country_issued": entry["country_issued"],
            "attempts_used_this_year": attempts_used_this_year(
                env, player, entry["licence_id"]),
        })
    return {
        "places": {"residence": residence_view(env)},
        "pets": pets_out,
        "licences": licences_out,
    }
