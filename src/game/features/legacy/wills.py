"""M8 wills (A-owned, FROZEN §3/§4).

One ACTIVE will per life; versioned. The heir must be one of the
person's LIVING children (typed 409 otherwise; null = the M2 default
succession). Bequests route HEIRLOOM possession ids (ruling 11: the
flag lives on M5 possession records) to named heirs — each must also
be a living child; invalid bequests fall back at resolution, never at
write time unless the heir id itself is unknown.
"""

from src.game.features.legacy.state import _turn, ensure_wills


def _living_children(person):
    return [c for c in getattr(person, "children", []) or []
            if getattr(c, "person_id", None)]


def write_will(env, person, *, heir_id=None, bequests=()):
    """Write (or re-write) the person's will. One bequest per asset;
    heirs must be living children; null heir = M2 default."""
    st = ensure_wills(env)
    children = {c.person_id for c in _living_children(person)}
    if heir_id is not None and heir_id not in children:
        raise PermissionError("your heir must be one of your children")
    clean = []
    seen = set()
    for row in bequests or ():
        asset_id = row.get("asset_id")
        bid = row.get("heir_id")
        if not isinstance(asset_id, str) or not asset_id:
            raise ValueError("bequests need an asset_id")
        if asset_id in seen:
            raise ValueError("duplicate bequest")
        seen.add(asset_id)
        rec = next((r for pool in ("homes", "cars", "possessions")
                    for r in ((env.get("assets") or {}).get(pool) or {})
                    .values() if r.get("asset_id") == asset_id), None)
        if rec is not None and rec.get("office_held"):
            raise PermissionError(
                "crown estates belong to the office and cannot be bequeathed")
        if bid is not None and bid not in children:
            raise PermissionError(
                "a bequest heir must be one of your children")
        clean.append({"asset_id": asset_id, "heir_id": bid})
    previous = st["entries"].get(person.person_id)
    version = (previous or {}).get("version", 0) + 1
    st["entries"][person.person_id] = {
        "version": version, "written_turn": _turn(env),
        "heir_id": heir_id, "bequests": clean}
    return st["entries"][person.person_id]


def has_will(env, person):
    st = ensure_wills(env)
    will = st["entries"].get(person.person_id)
    return bool(will and will.get("bequests")) or will is not None


def resolve_will(env, deceased):
    """Resolution seam (continue_as): returns the will record or
    None. Ineligible heirs/bequests fall back at the seam (journal
    line), never a surprise game-over (FROZEN §4)."""
    st = ensure_wills(env)
    return st["entries"].get(deceased.person_id)
