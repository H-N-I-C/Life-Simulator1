"""M8 goal-check accessors (A-owned, kickoff ruling 8).

Four tiny read-only probes C's check trees consume as frozen v3
condition leaves: money_at_least, children_count_at_least,
age_at_least, countries_lived_at_least. Also owns_heirloom (ruling
11: the flag lives on M5 possession records).
"""


def money_at_least(env, person, value):
    return person.money >= int(value)


def children_count_at_least(env, person, value):
    living = [c for c in getattr(person, "children", []) or []
              if c.person_id not in (env.get("dead_ids") or [])]
    return len(living) >= int(value)


def age_at_least(env, person, value):
    return person.age >= int(value)


def countries_lived_at_least(env, person, value):
    """Distinct countries the person has lived in: the current
    residence city PLUS every city in the M7 move_history (city
    countries via C's catalogue; the origin country never counts
    unless actually lived in)."""
    from src.game.features.places.state import (
        catalogue_city, resolve_residence)
    countries = set()
    res = resolve_residence(env)
    if res is not None:
        city = catalogue_city(res["city_id"])
        if city is not None and city.get("country"):
            countries.add(city["country"])
    places_env = env.get("places") or {}
    for row in places_env.get("move_history") or []:
        city = catalogue_city(row.get("city_id"))
        if city is not None and city.get("country"):
            countries.add(city["country"])
    return len(countries) >= int(value)


def owns_heirloom(env, person, catalogue_id=None, any_heirloom=True):
    """Read-only probe: the person holds an heirloom-flagged M5
    possession (ruling 11 — the flag rides the possession record)."""
    assets = env.get("assets") or {}
    for rec in (assets.get("possessions") or {}).values():
        if rec.get("owner_id") != person.person_id \
                or rec.get("status") != "owned":
            continue
        if not rec.get("heirloom"):
            continue
        if any_heirloom or catalogue_id is None \
                or rec.get("catalogue_id") == catalogue_id:
            return True
    return False
