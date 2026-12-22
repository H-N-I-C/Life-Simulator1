"""Narrow read adapter over C's royalty catalogue (FROZEN v1 §C1).

A owns identity creation and membership validation; C owns authored
kingdom/house names and the residence mapping. This adapter tolerates
C's package still landing during Batch 1 without inventing fallback
kingdoms or city ids: unknown/unavailable kingdoms simply fail
validation as typed ValueError -> 400.
"""


def _module():
    try:
        from src.game.content import royalty as content
        return content
    except ImportError:
        return None


def duty_row(duty_id):
    if not isinstance(duty_id, str) or not duty_id:
        return None
    mod = _module()
    if mod is None:
        return None
    getter = getattr(mod, "duty", None)
    if callable(getter):
        try:
            row = getter(duty_id)
        except Exception:
            row = None
        if isinstance(row, dict):
            return row
    loader = getattr(mod, "duties", None)
    if callable(loader):
        try:
            rows = loader()
            if isinstance(rows, dict):
                rows = rows.get("duties", [])
            for row in rows or []:
                if isinstance(row, dict) and (
                        row.get("duty_id") or row.get("id")) == duty_id:
                    return row
        except Exception:
            return None
    return None


def estate_templates(kingdom_id):
    mod = _module()
    if mod is None:
        return []
    loader = getattr(mod, "estates", None)
    if not callable(loader):
        return []
    try:
        rows = loader()
        if isinstance(rows, dict):
            rows = rows.get("estates", [])
        return [r for r in rows or []
                if isinstance(r, dict)
                and (r.get("kingdom_id") in (None, kingdom_id))]
    except Exception:
        return []


def kingdom_row(kingdom_id):
    if not isinstance(kingdom_id, str) or not kingdom_id:
        return None
    mod = _module()
    if mod is None:
        return None
    blueprint = getattr(mod, "origin_blueprint", None)
    if callable(blueprint):
        try:
            bp = blueprint(kingdom_id)
        except Exception:
            bp = None
        if isinstance(bp, dict):
            return {
                "kingdom_id": bp["kingdom_id"],
                "label": bp.get("realm_label") or bp["kingdom_label"],
                "short_label": bp.get("kingdom_label"),
                "house_id": bp["house_id"],
                "house_label": bp["house_label"],
                "surname": bp.get("surname"),
                "name_pool": list(bp.get("name_pool") or []),
                "sovereign_title": "Sovereign",
                "consort_title": "Consort",
                "heir_title": "Heir",
                "city_id": bp.get("capital_city_id"),
                "country": bp.get("country"),
                "raw": bp,
            }
    row = None
    getter = getattr(mod, "kingdom", None)
    if callable(getter):
        try:
            row = getter(kingdom_id)
        except Exception:
            row = None
    if row is None:
        options = getattr(mod, "creator_kingdom_options", None)
        if callable(options):
            try:
                for opt in options():
                    if isinstance(opt, dict) and (
                            opt.get("kingdom_id") == kingdom_id
                            or opt.get("id") == kingdom_id):
                        row = opt
                        break
            except Exception:
                row = None
    if not isinstance(row, dict):
        return None
    kid = row.get("kingdom_id") or row.get("id")
    house_id = row.get("house_id") or row.get("royal_house_id")
    if not isinstance(kid, str) or not isinstance(house_id, str):
        return None
    titles = row.get("titles") or {}
    house = row.get("house") or {}
    if isinstance(house, str):
        house_label = house
    else:
        house_label = (row.get("house_label") or house.get("label")
                       or house.get("name") or row.get("house_name")
                       or house_id.replace("_", " ").title())
    return {
        "kingdom_id": kid,
        "label": row.get("label") or row.get("name")
        or kid.replace("_", " ").title(),
        "house_id": house_id,
        "house_label": house_label,
        "sovereign_title": (row.get("sovereign_title")
                            or titles.get("sovereign")
                            or row.get("monarch_title") or "Sovereign"),
        "consort_title": (row.get("consort_title")
                          or titles.get("consort") or "Consort"),
        "heir_title": (row.get("heir_title") or titles.get("heir")
                       or "Heir"),
        "city_id": row.get("city_id") or row.get("capital_city_id"),
        "country": row.get("country") or row.get("country_key"),
        "raw": row,
    }
