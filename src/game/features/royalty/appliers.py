"""M12 Batch-1 mutating appliers: designate_heir + visit_household.

All validation and eligibility rechecks complete BEFORE any mutation or
occurrence mint. Both actions are free ($0, zero ledger legs).
"""

from random import choice, randint

from src.lifesim_lib.lifesim_lib import Gender
from src.people.classes.partner import Partner

from .authority import (
    _crown_block_reason, _is_dead, _parentage_children, _walk_family,
    assert_title_uniqueness)
from .catalogue import kingdom_row
from .eligibility import eligibility
from .lifecycle import _member_row, _new_life_record
from .state import (
    ENCOUNTER_MAX_NPCS, ensure_royalty, next_occurrence)

AUDIT_CAP = 20


def _check_confirm(confirmed, action="changing the crown heir designation"):
    if not isinstance(confirmed, bool):
        raise ValueError("confirmed must be a boolean")
    if confirmed is not True:
        raise PermissionError(f"you must explicitly confirm {action}")


def designate_heir(env, sovereign, *, person_id, confirmed, occurrence=None):
    """Set/change (non-null person_id) or revoke (explicit None) the
    reigning adult sovereign's crown-heir designation. Scoped to the
    current `(sovereign_id, office_generation)`; never touches private
    wills, title holders, assets or allowance."""
    from .authority import membership
    _check_confirm(confirmed)
    if person_id is not None and (not isinstance(person_id, str)
                                  or not person_id):
        raise ValueError("person_id must be a non-empty string or null")
    if person_id is not None and person_id not in _walk_family(env):
        raise ValueError(f"unknown person: {person_id!r}")

    gate = eligibility(env, sovereign, "royal_designate_heir",
                       {"person_id": person_id, "confirmed": True})
    if not gate["enabled"]:
        raise PermissionError(gate["reason"])

    st = ensure_royalty(env)
    mem = membership(env, sovereign.person_id)
    kingdom = st["kingdoms"][mem["kingdom_id"]]
    des = kingdom.get("designation")
    same_reign = (des is not None
                  and des.get("sovereign_id") == sovereign.person_id
                  and des.get("office_generation")
                  == kingdom["office_generation"])
    if person_id is not None and same_reign and des["person_id"] == person_id:
        return {"changed": False, "designation": dict(des)}
    if person_id is None and des is None:
        return {"changed": False, "designation": None}

    occ = occurrence or next_occurrence(env)
    prior_audit = list(des.get("audit", [])) if same_reign else []
    prior_audit.append({
        "occurrence": occ,
        "action": ("revoked" if person_id is None
                   else "changed" if same_reign else "set"),
        "person_id": person_id,
        "previous_person_id": des["person_id"] if same_reign else None,
        "sovereign_id": sovereign.person_id,
        "office_generation": kingdom["office_generation"],
        "age": sovereign.age,
    })
    del prior_audit[:-AUDIT_CAP]
    kingdom.setdefault("designation_history", []).append(prior_audit[-1])
    del kingdom["designation_history"][:-AUDIT_CAP]

    if person_id is None:
        kingdom["designation"] = None
        return {"changed": True, "designation": None}
    record = {
        "sovereign_id": sovereign.person_id,
        "office_generation": kingdom["office_generation"],
        "person_id": person_id,
        "set_occurrence": occ,
        "set_age": sovereign.age,
        "audit": prior_audit,
    }
    kingdom["designation"] = record
    assert_title_uniqueness(env)
    return {"changed": True, "designation": dict(record)}


def _new_household_npc(env, cat, *, age=None, relationship=45):
    """One canonical adult royal NPC persisted in `env["social_people"]`
    (addressable by People/person-view/relationship commands without
    becoming a blood relation of the player)."""
    from src.appearance.integration import ensure_appearance, ensure_person_id
    gender = Gender.Male if randint(0, 1) == 0 else Gender.Female
    npc_age = age if age is not None else randint(22, 38)
    npc = Partner(npc_age, gender, 50, 50, relationship, 0)
    pool = cat.get("name_pool") or []
    if pool:
        npc.firstname = choice(pool)
    npc.lastname = cat.get("surname") or npc.lastname
    npc.update_name()
    ensure_person_id(npc)
    ensure_appearance(npc)
    env.setdefault("social_people", []).append(npc)
    return npc


def _ensure_visit_kingdom(env, kid, cat):
    """Lazily establish the visited kingdom's single reigning sovereign
    on the player's first encounter command (never on reads/migration).
    Returns (kingdom_row, sovereign_person, created_sovereign)."""
    st = ensure_royalty(env)
    kingdom = st["kingdoms"].get(kid)
    if kingdom is not None:
        sov = _walk_family(env).get(kingdom.get("sovereign_id"))
        return kingdom, sov, False
    sovereign = _new_household_npc(env, cat, age=randint(48, 62))
    st["kingdoms"][kid] = {
        "kingdom_id": kid,
        "house_id": cat["house_id"],
        "founder_id": sovereign.person_id,
        "sovereign_id": sovereign.person_id,
        "office_generation": 1,
        "regency": False,
        "regency_cleared_generation": 1,
        "estate_service": "full",
        "arc_flags": {},
        "designation": None,
    }
    row = _member_row(kid, cat["house_id"], "birth", True, sovereign.age)
    row["person_id"] = sovereign.person_id
    st["members"][sovereign.person_id] = row
    st["lives"].setdefault(sovereign.person_id, _new_life_record())
    return st["kingdoms"][kid], sovereign, True


def _pick_introduction_target(env, kingdom, sovereign, person, cat):
    """Choose an unmet adult birthright relative of the household, or
    mint one bounded relative if none is available yet."""
    st = ensure_royalty(env)
    pid = person.person_id
    life = st["lives"].setdefault(pid, _new_life_record())
    met = set(life["introduced_npc_ids"])
    people = _walk_family(env)
    kingdom_rec = st["kingdoms"][kingdom["kingdom_id"]]

    # Prefer existing living adult birthright relatives (children,
    # siblings, cousins) not yet introduced to the visitor.
    candidates = []
    if kingdom["founder_id"] != sovereign.person_id:
        candidates.extend(cid for cid, _o in _parentage_children(env)
                          .get(kingdom["founder_id"], []))
    else:
        # sovereign's younger siblings / adult children of the house
        for other_pid in sorted(st["members"]):
            rec = st["members"][other_pid]
            if rec["kingdom_id"] == kingdom["kingdom_id"] \
                    and rec["birthright"] and other_pid != pid:
                candidates.append(other_pid)
    from src.game.features.family_graph.graph import graph_relatedness
    for cand_id in candidates:
        cand = people.get(cand_id)
        if cand is None or cand_id in met or cand_id == pid:
            continue
        if cand_id == kingdom.get("sovereign_id"):
            continue
        if cand.age < 18 or _is_dead(env, cand_id):
            continue
        if graph_relatedness(env.get("graph") or {}, pid, cand_id)[
                "category"] == "parent_child":
            continue
        if _crown_block_reason(env, kingdom_rec, cand_id) is not None:
            continue
        return cand, False

    if len(life["introduced_npc_ids"]) >= ENCOUNTER_MAX_NPCS:
        # bounded household: re-introduce the first met adult member
        for cand_id in life["introduced_npc_ids"]:
            cand = people.get(cand_id)
            if cand is not None and cand.age >= 18 and not _is_dead(env, cand_id):
                return cand, False
    npc = _new_household_npc(env, cat)
    row = _member_row(kingdom["kingdom_id"], cat["house_id"], "birth",
                      True, npc.age)
    row["person_id"] = npc.person_id
    st["members"][npc.person_id] = row
    st["lives"].setdefault(npc.person_id, _new_life_record())
    # link the new adult relative to the sovereign as their child when
    # the sovereign is older by a generation, else as a house kinsman
    from src.game.features.family_graph.graph import add_parentage
    if sovereign.age >= npc.age + 16:
        add_parentage(env["graph"], npc, sovereign, "biological",
                      "birth", confidence="certain",
                      turn=env.get("revision", 0))
    return npc, True


def visit_household(env, person, kingdom_id, *, occurrence=None):
    """Free, residence-agnostic adult encounter (ruling 2 + ruling 15):
    introduces ONE bounded adult royal NPC with no forced attraction or
    marriage, records the 1-year age-keyed cooldown, and never pays out
    money or grants followers."""
    gate = eligibility(env, person, "royal_household_visit",
                       {"kingdom_id": kingdom_id})
    if not gate["enabled"]:
        raise PermissionError(gate["reason"])
    cat = kingdom_row(kingdom_id)
    if cat is None:
        raise ValueError(f"unknown royal kingdom: {kingdom_id!r}")

    occ = occurrence or next_occurrence(env)
    kingdom, sovereign, _created_sov = _ensure_visit_kingdom(
        env, kingdom_id, cat)
    if sovereign is None or _is_dead(env, sovereign.person_id):
        raise PermissionError("that royal household has no reigning host")
    target, created = _pick_introduction_target(
        env, kingdom, sovereign, person, cat)

    st = ensure_royalty(env)
    life = st["lives"].setdefault(person.person_id, _new_life_record())
    life["encounter_age"] = person.age
    if target.person_id not in life["introduced_npc_ids"]:
        life["introduced_npc_ids"].append(target.person_id)
    st["occurrences"][occ] = {
        "kind": "household_visit",
        "scandal_id": None,
        "kingdom_id": kingdom_id,
        "npc_person_id": target.person_id,
    }
    assert_title_uniqueness(env)
    return {"person_id": target.person_id, "created": created,
            "visit_occurrence": occ}


def abdicate(env, person, *, kingdom_id, confirmed, occurrence=None):
    """Free, confirmed permanent surrender of the reigning adult
    sovereign's OWN succession rights, advancing the crown ONCE through
    the shared selector. Children keep their birthrights; private assets
    and ordinary life continue with a free commoner residence."""
    from .authority import membership
    from .transition import _release_office_residence, reconcile_crown
    _check_confirm(confirmed, "abdicating the crown")
    gate = eligibility(env, person, "royal_abdicate",
                       {"kingdom_id": kingdom_id, "confirmed": True})
    if not gate["enabled"]:
        raise PermissionError(gate["reason"])
    st = ensure_royalty(env)
    mem = membership(env, person.person_id)
    if mem["kingdom_id"] != kingdom_id:
        raise PermissionError("that is not your crown")
    rec = st["members"][person.person_id]
    rec["renounced"] = True
    row = reconcile_crown(env, kingdom_id, cause="abdication",
                          occurrence=occurrence)
    _release_office_residence(env, person, kingdom_id)
    return row


def set_exile(env, person, *, kingdom_id, occurrence=None):
    """Authored-consequence exile ONLY (no voluntary self-exile command).
    Suspends court office/use/allowance and active claim/designee
    eligibility without erasing birthright or private property; an
    exiled sovereign advances the crown once."""
    from .transition import _release_office_residence, reconcile_crown
    st = ensure_royalty(env)
    pid = getattr(person, "person_id", None)
    if occurrence is not None:
        # Trusted-occurrence replay BEFORE any fresh-action gate (even
        # after return/reload): a matching completed exile is a no-op;
        # conflicting reuse is rejected before mutation.
        prior = st["occurrences"].get(occurrence)
        if prior is not None:
            if prior.get("kind") == "exile" \
                    and prior.get("person_id") == pid \
                    and prior.get("kingdom_id") == kingdom_id:
                return exile_replay_result(env, prior)
            raise ValueError(
                f"occurrence {occurrence!r} was already used for a "
                "different royal operation")
    rec = st["members"].get(pid)
    if rec is None or rec["kingdom_id"] != kingdom_id:
        raise ValueError("person is not a member of that royal household")
    if kingdom_id not in st["kingdoms"]:
        raise ValueError(f"unknown royal kingdom: {kingdom_id!r}")
    if rec["exiled"]:
        return {"changed": False, "transition": None}
    occ = occurrence or next_occurrence(env)
    rec["exiled"] = True
    rec["exiled_at_age"] = person.age
    row = None
    crown_occ = None
    if st["kingdoms"][kingdom_id].get("sovereign_id") == pid:
        crown_occ = f"{occ}:crown"
        row = reconcile_crown(env, kingdom_id, cause="exile",
                              occurrence=crown_occ)
        _release_office_residence(env, person, kingdom_id)
    st["occurrences"][occ] = {
        "kind": "exile", "person_id": pid, "kingdom_id": kingdom_id,
        "exiled_at_age": person.age, "was_sovereign": crown_occ is not None,
        "transition_occurrence": crown_occ}
    return {"changed": True, "transition": row}


def exile_replay_result(env, prior):
    """Stored result of a completed exile occurrence (no mutation)."""
    st = ensure_royalty(env)
    row = None
    tocc = prior.get("transition_occurrence")
    if tocc:
        for t in st["transitions"]:
            if t.get("occurrence") == tocc:
                row = t
                break
    return {"changed": False, "replayed": True, "transition": row}


def exile_occurrence(env, occurrence):
    """Read-only: the recorded exile occurrence row, or None."""
    if not isinstance(occurrence, str) or not occurrence:
        return None
    prior = ensure_royalty(env)["occurrences"].get(occurrence)
    return dict(prior) if isinstance(prior, dict) else None


def request_return(env, person, *, kingdom_id, confirmed, occurrence=None):
    """Free, confirmed return from exile after the 1-year cooldown.
    Restores future claim/designee eligibility ONLY — never unseats the
    incumbent, revives an archived designation or grants back-pay."""
    _check_confirm(confirmed, "returning from exile")
    gate = eligibility(env, person, "royal_request_return",
                       {"kingdom_id": kingdom_id, "confirmed": True})
    if not gate["enabled"]:
        raise PermissionError(gate["reason"])
    st = ensure_royalty(env)
    rec = st["members"][person.person_id]
    rec["exiled"] = False
    rec["returned_age"] = person.age
    return {"changed": True, "kingdom_id": kingdom_id,
            "sovereign_id": st["kingdoms"][kingdom_id].get("sovereign_id")}
