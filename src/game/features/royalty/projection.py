"""M12 read projection (`state.royalty`, FROZEN v1 shape, Batches 1-4).

Field map (all display text authored server-side; NO candidate list —
Claude Option A keeps C's advertised specs as the sole inventory):
- identity: {kingdom_id, kingdom_label, house_label, membership_label,
  title_label, style_label, line, is_sovereign}
- office: {holder_person_id, holder_label, vacant}
- regency: {active, line}
- approval: {value, band_label, line}
- duties: {remaining, budget, line, conflict_line}
- allowance: {entitled, amount, line, last_payment_line, next_year_line}
- estates: {rows: [{asset_id, label, tier, current_value, use_line,
  residence_line}], service_label, private_note_line}
- succession: {order: [{person_id, name, style_label, relation_label,
  minor, status_label}], excluded: [{person_id, name, exclusion_reason}]}
- designation: {active, person_id, label, valid, reason_line, reign_label}
- effective_successor: {person_id, label, basis, basis_label,
  fallback_reason}
- history: [{text}]
- scrutiny_summary: {lines, active_count, fame_reputation}
- exit_status: {state_label, line, return_line, housing_line}
"""

from .authority import (
    _is_active_consort, _walk_family, designation_candidates,
    effective_successor, is_active_household_member, membership,
    succession_order)
from .catalogue import kingdom_row
from .duties import duty_budget, duty_used_this_year
from .eligibility import eligibility
from .estates import crown_estate_rows
from .scrutiny import scrutiny_summary
from .state import (
    ALLOWANCE_BY_OFFICE, APPROVAL_START, approval_band, ensure_royalty)


def _basis_label(basis):
    return {"designated": "Designated heir",
            "default": "Default primogeniture",
            "none": "Vacant crown"}.get(basis, basis)


def royalty_view(env):
    player = env.get("player")
    pid = getattr(player, "person_id", None)
    st = ensure_royalty(env)
    mem = membership(env, pid)
    if mem is None:
        return None
    active_member = is_active_household_member(env, pid)
    kid = mem["kingdom_id"]
    kingdom = st["kingdoms"].get(kid)
    if kingdom is None:
        return None
    cat = kingdom_row(kid) or {}
    people = _walk_family(env)
    holder_id = kingdom.get("sovereign_id")
    holder = people.get(holder_id)
    eff = effective_successor(env, kid)
    des = kingdom.get("designation")
    des_row = None
    if des is not None:
        des_person = people.get(des["person_id"])
        still_valid = (eff["basis"] == "designated"
                       and eff["person_id"] == des["person_id"])
        reason_line = None
        if not still_valid:
            reason_line = eff.get("fallback_reason") or (
                "The designation no longer applies to the current reign.")
        des_row = {
            "active": True,
            "person_id": des["person_id"],
            "label": des_person.name if des_person else "Royal relative",
            "valid": still_valid,
            "reason_line": reason_line,
            "reign_label": f"Reign {des['office_generation']}",
        }

    cand_by_id = {r["person_id"]: r for r in designation_candidates(env, kid)}
    order_ids = succession_order(env, kid)
    order_rows = []
    for cid in order_ids:
        cm = membership(env, cid) or {}
        cp = people.get(cid)
        order_rows.append({
            "person_id": cid,
            "name": cp.name if cp else "Royal relative",
            "style_label": cm.get("style_label"),
            "relation_label": cand_by_id.get(cid, {}).get(
                "relationship_label") or "Royal relative",
            "minor": bool(cp is not None and cp.age < 18),
            "status_label": cm.get("membership_label"),
        })
    excluded_rows = []
    for row in designation_candidates(env, kid):
        if not row["eligible"]:
            excluded_rows.append({
                "person_id": row["person_id"],
                "name": row["label"],
                "exclusion_reason": row["reason"],
            })

    life = st["lives"].get(pid) or {}
    approval = int(life.get("approval", APPROVAL_START))
    office = mem["office"]
    allowance = ALLOWANCE_BY_OFFICE.get(office, 0)
    consort = office == "consort" or _is_active_consort(env, pid, kid)
    klabel = cat.get("label") or kid.replace("_", " ").title()
    hlabel = cat.get("house_label") or mem["house_id"]
    history = []
    for t in st["transitions"]:
        if t["kingdom_id"] != kid:
            continue
        acceded = people.get(t.get("new_sovereign_id"))
        acceded_name = (acceded.name if acceded is not None
                        else t.get("new_holder_label"))
        short_klabel = cat.get("short_label") or klabel
        basis_text = t.get("basis_label") or _basis_label(t["basis"])
        text = (f"{acceded_name} acceded to the crown of {short_klabel} "
                f"({basis_text})."
                if acceded_name else f"The crown of {short_klabel} became vacant.")
        if t.get("fallback_reason"):
            text += f" Designated heir {t['fallback_reason']}."
        history.append({"text": text})
    history = history[-10:]

    return {
        "identity": {
            "kingdom_id": kid,
            "kingdom_label": klabel,
            "house_label": hlabel,
            "membership_label": mem["membership_label"],
            "title_label": mem["title_label"],
            "style_label": mem["style_label"],
            "line": ("Born into the royal family." if mem["birthright"]
                     else "Married into the royal family; a divorce "
                     "would end your consort role."),
            "is_sovereign": mem["is_sovereign"],
        },
        "office": {
            "holder_person_id": holder_id,
            "holder_label": holder.name if holder else "Vacant crown",
            "vacant": holder_id is None,
        },
        "regency": {
            "active": bool(kingdom.get("regency")),
            "line": (f"{holder.name} reigns under a supervised regency "
                     "until age 18." if kingdom.get("regency") and holder
                     else None),
        },
        "approval": {
            "value": approval,
            "band_label": approval_band(approval),
            "line": f"Public approval {approval}/100 "
                    f"({approval_band(approval)})",
        },
        "duties": {
            "remaining": (max(0, duty_budget(player)
                              - duty_used_this_year(env, player))
                          if active_member else 0),
            "budget": duty_budget(player),
            "line": (f"{max(0, duty_budget(player) - duty_used_this_year(env, player))} "
                     f"of {duty_budget(player)} duties remaining this year."
                     if active_member else
                     "Official royal duties are for active royal household "
                     "members; your history and ordinary life remain open."),
            "conflict_line": None,
        },
        "allowance": {
            "entitled": allowance > 0 and not mem["renounced"]
            and not mem["exiled"],
            "amount": allowance,
            "line": (f"Annual household allowance: ${allowance:,}"
                     if allowance else "No active office allowance."),
            "last_payment_line": (
                f"Last paid ${life['last_allowance_amount']:,} at age "
                f"{life['last_allowance_age']}."
                if life.get("last_allowance_age") is not None else None),
            "next_year_line": ("Paid once at the yearly seam while you "
                               "hold this office; no midyear payout."),
        },
        "estates": {
            "rows": crown_estate_rows(env, kid),
            "service_label": (
                "Household estates are maintained for the reigning office."
                if kingdom.get("estate_service") == "full" else
                "Reduced household service while public approval is Embattled; "
                "never billed to personal cash."),
            "private_note_line": ("Office-use crown estates never count "
                                  "as personal net worth or inheritables."),
        },
        "succession": {"order": order_rows, "excluded": excluded_rows},
        "designation": des_row or {
            "active": False, "person_id": None, "label": None,
            "valid": False,
            "reason_line": "No designated heir; absolute primogeniture "
                           "decides the crown.",
            "reign_label": f"Reign {kingdom['office_generation']}",
        },
        "effective_successor": {
            "person_id": eff["person_id"],
            "label": eff["label"],
            "basis": eff["basis"],
            "basis_label": _basis_label(eff["basis"]),
            "fallback_reason": eff["fallback_reason"],
        },
        "history": history,
        "scrutiny_summary": scrutiny_summary(env, player),
        "exit_status": {
            "state_label": ("In exile" if mem["exiled"]
                            else "Abdicated — ordinary life" if mem["renounced"]
                            else "Active consort" if consort
                            else "Former consort" if mem["courtesy_style"]
                            else "Royal family member"),
            "line": mem["membership_label"] + "".join(
                " Formerly consort in "
                f"{(kingdom_row(fm['kingdom_id']) or {}).get('label') or 'a former royal house'}."
                for fm in (st["members"].get(pid) or {}).get(
                    "former_marriages", [])),
            "return_line": (
                (lambda g: ("You may request to return; this never displaces "
                            "the reigning sovereign."
                            if g["enabled"] else g["reason"]))(
                    eligibility(env, player, "royal_request_return",
                                {"kingdom_id": kid, "confirmed": True}))
                if mem["exiled"] else None),
            "housing_line": (
                "Free commoner residence; private property, debts and "
                "ordinary work remain untouched."
                if (mem["exiled"] or mem["renounced"]) else None),
        },
    }
