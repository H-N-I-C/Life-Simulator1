"""M10 rentals on M5 owned homes (A-owned, FROZEN §3 + rulings 3/11).

Rentals ride the home record (`home["rental"]`); mortgaged homes
are ALLOWED (ruling 3 — rent can service the mortgage). The
recurring rent leg posts in the m10_pl phase while let. 18+ (ruling
11).
"""

from src.game.features.business.business import _check_adult


def _owned_home(env, person, home_id):
    from src.game.features.assets import state as assets_state
    assets = assets_state.ensure(env)
    home = assets["homes"].get(home_id)
    if home is None or home.get("owner_id") != person.person_id:
        raise ValueError("no such home")
    if home["status"] != "owned":
        raise PermissionError("that home is not owned")
    return home


def advertise_rental(env, person, home_id, rent_per_year):
    _check_adult(person)
    home = _owned_home(env, person, home_id)
    if not isinstance(rent_per_year, int) or rent_per_year <= 0:
        raise ValueError("rent_per_year must be a positive int")
    if home.get("rental"):
        raise PermissionError("that home is already on the market")
    home["rental"] = {"status": "advertised",
                      "rent_per_year": rent_per_year,
                      "tenant_label": None, "since_turn": None,
                      "arrears_years": 0}
    return home["rental"]


def let_rental(env, person, home_id, tenant_label=None):
    """A tenant moves in (C's tenant events call this; the default
    tenant is an honest neutral label)."""
    home = _owned_home(env, person, home_id)
    rental = home.get("rental")
    if rental is None:
        raise PermissionError("that home is not advertised")
    if rental["status"] != "advertised":
        raise PermissionError("that home is not advertised")
    rental["status"] = "let"
    rental["tenant_label"] = tenant_label or "A tenant"
    from src.game.features.business.state import _turn
    rental["since_turn"] = _turn(env)
    return rental


def vacate_rental(env, person, home_id):
    """Codex #9 — C's VACANCY events call this: the tenant leaves,
    the home returns to advertised (rent STOPS until re-let), and
    C re-lets later through let_rental."""
    home = _owned_home(env, person, home_id)
    rental = home.get("rental")
    if not rental or rental.get("status") != "let":
        raise PermissionError("that home is not let")
    rental["status"] = "advertised"
    rental["tenant_label"] = None
    rental["since_turn"] = None
    rental["arrears_years"] = 0
    return rental


def end_rental(env, person, home_id):
    """The tenancy ends (tenant leaves, arrears eviction, or the
    owner's choice); the home returns to the owner's use."""
    home = _owned_home(env, person, home_id)
    if not home.get("rental"):
        raise PermissionError("that home is not let or advertised")
    home.pop("rental")
    return home


def lets_home(env, person, home_id=None):
    assets = env.get("assets") or {}
    for hid, home in (assets.get("homes") or {}).items():
        if home.get("owner_id") != person.person_id \
                or home.get("status") != "owned":
            continue
        rental = home.get("rental")
        if rental and rental.get("status") == "let" \
                and (home_id is None or hid == home_id):
            return True
    return False
