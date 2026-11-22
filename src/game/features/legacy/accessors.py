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
    """Distinct countries the PERSON has lived in (per-life, Codex
    M8 #6): their own move_history entries (owner-keyed; owner-less
    legacy entries count for the current life) plus the current
    residence. The deceased's travels never inflate an heir's
    goal."""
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
        owner = row.get("owner_id")
        if owner is not None and owner != person.person_id:
            continue
        city = catalogue_city(row.get("city_id"))
        if city is not None and city.get("country"):
            countries.add(city["country"])
    return len(countries) >= int(value)


def save_countries_lived_at_least(env, person, value):
    """SAVE-WIDE travel aggregation (Codex M8 #6): distinct countries
    across EVERY life recorded in the move_history plus the current
    residence — for save-wide achievements, never per-life goals."""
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


# ---------------------------------------------------- M8 ruling-8 ext.
# (Amendment: C's save-wide achievements as frozen-vocabulary check
# trees; each opaque a:* eval id becomes one read-only accessor leaf)

def holiday_ever_booked(env, person, value=None):
    """A holiday leg exists anywhere in the save's ledger (the frozen
    m7:holiday occurrence key — one authority, no parallel state)."""
    for row in env.get("ledger") or []:
        if "m7:holiday:" in (row.get("source_key") or ""):
            return True
    return False


def friend_made(env, person, value=None):
    """The M4 social envelope holds at least one friend-kind edge for
    this life (kinded records count even when faded)."""
    social = env.get("social_state") or {}
    people_map = social.get("people") or {}
    for rec in people_map.values():
        if rec.get("kind") in ("friend", "best_friend"):
            return True
    return False


def homeowning_generations_at_least(env, person, value):
    """Dynasty probe: distinct generations (life records with a home
    owned at death, plus the current life if it owns one) >= value.
    finalize_life stamps owned_home_at_death (Amendment)."""
    records = env.get("life_records") or {}
    generations = set()
    for rec in (records.get("entries") or {}).values():
        if rec.get("owned_home_at_death"):
            generations.add(rec.get("generation"))
    assets = env.get("assets") or {}
    for home in (assets.get("homes") or {}).values():
        if home.get("owner_id") == person.person_id \
                and home.get("status") == "owned":
            generations.add(env.get("generation", 1))
            break
    generations.discard(None)
    return len(generations) >= int(value)


def pet_inherited(env, person, value=None):
    """This life received a pet from a predecessor (the continue_as
    seam stamps inherited_from — Amendment)."""
    pets = env.get("pets") or {}
    for pet in (pets.get("entries") or {}).values():
        if pet.get("owner_id") == person.person_id \
                and pet.get("inherited_from"):
            return True
    return False


def save_net_worth_at_least(env, person, value):
    """Sum of every completed life's net worth at death PLUS the
    current net worth (A's M5 projection) >= value."""
    total = 0
    records = env.get("life_records") or {}
    for rec in (records.get("entries") or {}).values():
        if isinstance(rec.get("net_worth_at_death"), int):
            total += rec["net_worth_at_death"]
    try:
        from src.game.features.assets import projection as assets_proj
        total += assets_proj.assets_view(env)["net_worth"]
    except Exception:
        pass
    return total >= int(value)


def pets_remembered_count_at_least(env, person, value):
    """Rainbow road: deceased pets remembered across the SAVE (the
    records stay in the M7 envelope; status deceased)."""
    pets = env.get("pets") or {}
    count = sum(1 for pet in (pets.get("entries") or {}).values()
                if pet.get("status") == "deceased")
    return count >= int(value)
