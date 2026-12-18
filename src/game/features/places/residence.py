"""M7 residence + moving (A-owned, FROZEN §3/§4 + rulings 3/8).

`move_residence` re-checks eligibility INSIDE (typed 409 before any
mutation): unknown city, already resident, below min_cash, visa
(ruling 3: `family` = a living parent/sibling/partner/child; no
relation-city attribute in M7). Frozen carry-over (ruling 8): owned
assets/loans/policies/cash/relationships/pets/licences stay; the
active job CLOSES (reason "moved"); a rented M5 tenancy ENDS.
"""

from src.game.features.places.state import (
    _turn, catalogue_city, cities, ensure_places, resolve_residence)


def residence_view(env):
    res = resolve_residence(env)
    if res is None:
        return None
    city = catalogue_city(res["city_id"])
    if city is None:
        # catalogue absent (pre-content tree): minimal honest view
        return {"city_id": res["city_id"], "label": res["city_id"],
                "country": env.get("country"), "tier": None}
    return {"city_id": city["city_id"], "label": city["label"],
            "country": city["country"], "tier": city.get("tier")}


def residence_matches(env, city_id=None, tier=None, abroad=None):
    """Read-only probe for C's `residence` condition leaf."""
    view = residence_view(env)
    if view is None:
        return False
    player = env.get("player")
    if city_id is not None and view["city_id"] != city_id:
        return False
    if tier is not None and view.get("tier") != tier:
        return False
    if abroad is not None:
        home = player is not None and view["country"] == env.get(
            "country")
        if bool(abroad) == home:
            return False
    return True


def local_price(env, person, base):
    """THE pricing authority (kickoff Amendment 1, Codex R2):
    price = round(quote(base, residence_country) x city.
    living_cost_multiplier) — the M5 economy-tier quote applied to
    the CURRENT residence country (never the origin), composed with
    the city's cost multiplier. C's specs and dispatch call ONLY
    this; `person` scopes future per-person pricing without a
    signature change."""
    if not isinstance(base, int) or isinstance(base, bool) or base < 0:
        raise ValueError("base price must be a non-negative int")
    res = resolve_residence(env)
    country = env.get("country")
    city_mult = 1.0
    if res is not None:
        city = catalogue_city(res["city_id"])
        if city is not None:
            if city.get("country"):
                country = city["country"]
            try:
                city_mult = float(city.get("living_cost_multiplier")
                                  or 1.0)
            except (TypeError, ValueError):
                city_mult = 1.0
    tier_mult = 1.0
    try:
        from src.game.content import assets as assets_content
        tier = assets_content.tier_for_country(country)
        tier_mult = assets_content.tier_multiplier(tier)
    except Exception:
        tier_mult = 1.0
    from src.game.features.assets.state import quote as _tier_quote
    return round(_tier_quote(base, tier_mult) * city_mult)


def local_cost_multiplier(env):
    """Codex M7 #3: the moving-aware recurring-cost multiplier — the
    CURRENT residence city's living_cost_multiplier (the residence
    city carries its own country; the creator/origin country
    env['country'] is never consulted). Fallback 1.0 when unresolved
    or the catalogue is silent. C's quote code reuses THIS accessor so
    catalogue quotes and recurring costs never disagree."""
    res = resolve_residence(env)
    if res is None:
        return 1.0
    city = catalogue_city(res["city_id"])
    if city is None:
        return 1.0
    try:
        return float(city.get("living_cost_multiplier") or 1.0)
    except (TypeError, ValueError):
        return 1.0


def job_tags(env):
    """The resident city's job tags (careers-posting filter seam)."""
    res = resolve_residence(env)
    if res is None:
        return []
    city = catalogue_city(res["city_id"])
    return list(city.get("job_tags") or []) if city else []


def _living_close_relation(player):
    for rel in getattr(player, "relations", []) or []:
        if rel.person_id in ("mother", "father"):
            return rel
    for rel in getattr(player, "relations", []) or []:
        role = type(rel).__name__
        if role in ("Parent", "Sibling", "Partner", "Child"):
            return rel
    return None


def move_eligibility(env, person, city_id):
    """PURE probe (Codex M7 #2): the full move eligibility check with
    NO mutation, so C's specs and dispatch share one source. Returns
    (ok, reason); reason is the verbatim advertisement string. An
    unknown city returns (False, None) — a 400, not a gate reason."""
    city = catalogue_city(city_id)
    if city is None:
        return False, None
    res = resolve_residence(env)
    if res is not None and res["city_id"] == city_id:
        return False, "that is already your home"
    if person.age < 18:
        return False, ("you must be 18 or older to move on your own "
                       "(minors move when the family does)")
    # M7 Amendment 2 (M9 ruling 3): no moving while charged, serving,
    # or on parole — justice first
    try:
        from src.game.features.justice import (
            justice_state as _pending, is_incarcerated as _inside)
        if _pending(env, person) or _inside(env, person):
            return False, ("you cannot move while facing charges or "
                           "serving a sentence")
    except Exception:
        pass
    requirements = city.get("move_requirements") or {}
    min_cash = int(requirements.get("min_cash") or 0)
    if person.money < min_cash:
        return False, (f"you need ${min_cash:,} saved to make the "
                       "move")
    visa = requirements.get("visa", "none")
    if visa == "job_offer":
        from src.game.features.careers import core as careers_core
        assignment = careers_core.active_assignment(
            env, person.person_id)
        tags = set(city.get("job_tags") or [])
        ok = False
        if assignment is not None and tags:
            roles, _ = careers_core.data()
            role = careers_core._row_or_none(
                roles, assignment.get("role_id")) or {}
            # careers roles carry `path` (office/trades/...): a city's
            # job_tags match a role's path
            ok = role.get("path") in tags
        if not ok:
            return False, ("you need a job offer in that city to get "
                           "a visa")
    elif visa == "family":
        if _living_close_relation(person) is None:
            return False, "you need family there to get a visa"
    return True, None


def move_residence(env, person, *, city_id):
    """The ONLY residence mutator. Re-runs the eligibility probe
    INSIDE (typed 409 before any mutation — Codex #2 adult gate
    included), then carries out the frozen move effects."""
    ok, reason = move_eligibility(env, person, city_id)
    if not ok:
        if reason is None:
            raise ValueError(f"unknown city: {city_id!r}")
        raise PermissionError(reason)
    pl = ensure_places(env)
    res = resolve_residence(env)
    # eligibility passed: carry out the frozen move effects
    from src.game.features.careers import core as careers_core
    careers_state = careers_core.ensure(env)
    assignment = careers_core.active_assignment(env, person.person_id)
    if assignment is not None:
        careers_core._close_assignment(
            careers_state, person.person_id, assignment, "moved",
            careers_core._attempt_bucket(env))
        careers_state["assignments"].pop(person.person_id, None)
        careers_core._sync_music_exit(env, assignment)
    # ruling 8 closes THE JOB, not just the M3 record: legacy or
    # scenario employment (has_job/salary with no assignment) must not
    # survive the move either. apply_adapter with no active assignment
    # clears the legacy flags (retiree pensions are untouched — the
    # adapter only zeroes salary when the person WAS employed)
    if assignment is not None or getattr(person, "has_job", False):
        careers_core.apply_adapter(env, person)
    # end a rented tenancy (owned homes carry over, ruling 8)
    from src.game.features.assets import state as assets_state
    assets = assets_state.ensure(env)
    for hid, home in list(assets["homes"].items()):
        if home.get("owner_id") == person.person_id \
                and home.get("status") == "rented":
            del assets["homes"][hid]
    if res is not None:
        pl["move_history"].append({
            "city_id": res["city_id"], "from_turn": res["since_turn"],
            "to_turn": _turn(env), "owner_id": person.person_id})
    pl["residence"] = {"city_id": city_id, "since_turn": _turn(env)}
    return pl["residence"]
