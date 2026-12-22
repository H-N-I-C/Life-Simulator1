"""M12 crown estates: M5-compatible office-held home records (Batch 2).

Crown estates reuse `env["assets"]["homes"]` identity/valuation with
`office_held: True`, `kingdom_id`, `owner_id: None`, `status: "owned"`,
`mortgage_id: None`, `tenancy: None`. They are never sold, mortgaged,
insured, rented out, privately bequeathed or counted as personal net
worth, and their upkeep is a non-cash catalogue service provision.
"""

from src.game.features.assets import state as assets_state

from .state import ensure_royalty

CROWN_UPKEEP_NOTE = (
    "Maintained for the reigning office; never billed to personal cash "
    "and never counted in personal net worth.")


def ensure_crown_estate(env, kingdom_id, *, asset_ref, label,
                        tier="high", base_value, condition=85):
    """Idempotent applier creating (or returning) the kingdom's
    office-held M5 home record for `asset_ref`. Zero ledger legs."""
    from src.game.content import assets as assets_content
    if not isinstance(asset_ref, str) or not asset_ref:
        raise ValueError("asset_ref is required")
    if tier not in assets_state.HOME_TIER_UPKEEP_PER_YEAR:
        raise ValueError(f"unknown home tier: {tier}")
    if not isinstance(base_value, int) or isinstance(base_value, bool) \
            or base_value <= 0:
        raise ValueError("base_value must be a positive int")
    if not isinstance(label, str) or not label.strip():
        raise ValueError("crown estate needs a display label")

    st = ensure_royalty(env)
    if kingdom_id not in st["kingdoms"]:
        raise ValueError(f"unknown royal kingdom: {kingdom_id!r}")
    kingdom = st["kingdoms"][kingdom_id]
    ids = kingdom.setdefault("estate_asset_ids", [])
    a = assets_state.ensure(env)
    for aid in ids:
        existing = a["homes"].get(aid)
        if existing is not None and existing.get("catalogue_id") == asset_ref:
            return existing

    asset_id = assets_state._next_id(a, "h")
    rec = {
        "asset_id": asset_id,
        "label": label.strip(),
        "catalogue_id": asset_ref,
        "tier": tier,
        "status": "owned",
        "current_value": int(base_value),
        "condition": max(0, min(100, int(condition))),
        "mortgage_id": None,
        "loan_id": None,
        "tenancy": None,
        "owner_id": None,
        "office_held": True,
        "kingdom_id": kingdom_id,
    }
    a["homes"][asset_id] = rec
    ids.append(asset_id)
    return rec


def sync_catalogue_estates(env, kingdom_id):
    """Create any authored C crown-estate templates not yet materialized
    for `kingdom_id` (uses M5 home tier/valuation data; never invents
    rows when C's catalogue has none)."""
    from .catalogue import estate_templates
    from src.game.content import assets as assets_content
    created = []
    for tpl in estate_templates(kingdom_id):
        ref = tpl.get("asset_ref") or tpl.get("home_id")
        listing = assets_content.home(ref) if ref else None
        base = tpl.get("base_value")
        if base is None and listing is not None:
            base = listing.get("base_price")
        if not isinstance(base, int) or base <= 0:
            continue
        label = tpl.get("label") or (listing or {}).get("label")
        if not label:
            continue
        rec = ensure_crown_estate(
            env, kingdom_id, asset_ref=ref or f"crown_{kingdom_id}",
            label=label, tier=tpl.get("tier") or "high", base_value=base)
        if rec["asset_id"] not in created:
            created.append(rec["asset_id"])
    return created


def crown_estate_rows(env, kingdom_id):
    """Read-only display rows for `royalty_view['estates']`."""
    from .catalogue import kingdom_row
    st = ensure_royalty(env)
    kingdom = st["kingdoms"].get(kingdom_id)
    if kingdom is None:
        return []
    a = assets_state.ensure(env)
    service = kingdom.get("estate_service", "full")
    use_line = ("In active royal use — residence and official duties."
                if service == "full" else
                "Reduced household service while public approval is low.")
    out = []
    for aid in kingdom.get("estate_asset_ids", []):
        rec = a["homes"].get(aid)
        if rec is None or not rec.get("office_held"):
            continue
        out.append({
            "asset_id": aid,
            "label": rec["label"],
            "tier": rec["tier"],
            "current_value": rec["current_value"],
            "use_line": use_line,
            "residence_line": CROWN_UPKEEP_NOTE,
        })
    return out
