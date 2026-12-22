"""M12 entry & relationship lifecycle (A-owned, FROZEN v1 §A1).

- Royal-born creator origin: bounded canonical household (one founding
  sovereign parent + one consort parent + the player) created ONCE
  inside `_new_game` on the saved gameplay stream. Never sovereign by
  default for the player; zero ledger legs or payouts at creation.
- Marital membership: an active canonical union (or a recorded legacy
  marriage, partner.status == 2) with a birthright member confers active
  consort status. Divorce/dissolution/widowhood revokes active consort
  entitlement and leaves a display-only courtesy style; independent
  royal birthrights on either spouse are never erased.
"""

from src.appearance.integration import ensure_person_id
from src.lifesim_lib.lifesim_lib import Gender
from src.people.classes.parent import Parent

from .authority import (
    _active_union_partner_ids, _birthright_parents, _is_active_consort,
    _walk_family)
from .catalogue import kingdom_row
from .state import APPROVAL_START, ensure_royalty, next_occurrence


def _new_life_record():
    return {
        "approval": APPROVAL_START,
        "duty_used": 0,
        "duty_age": None,
        "rest_age": None,
        "encounter_age": None,
        "introduced_npc_ids": [],
        "arc_flags": {},
    }


def _member_row(kid, house_id, route, birthright, age):
    return {
        "person_id": None,
        "kingdom_id": kid,
        "house_id": house_id,
        "entry_route": route,
        "birthright": birthright,
        "renounced": False,
        "exiled": False,
        "exiled_at_age": None,
        "courtesy_style": False,
        "joined_age": age,
        "departed_age": None,
        "former_marriages": [],
    }


def validate_royal_origin(royal_origin):
    """Creator-profile validation (pure; raises ValueError -> 400).
    Returns the normalized {kingdom_id} or None when absent."""
    if royal_origin is None:
        return None
    if not isinstance(royal_origin, dict) \
            or set(royal_origin.keys()) != {"kingdom_id"}:
        raise ValueError("royal_origin must be an object {kingdom_id}")
    kid = royal_origin["kingdom_id"]
    if not isinstance(kid, str) or not kid.strip() or len(kid) > 64:
        raise ValueError("royal_origin.kingdom_id must be a non-empty string")
    cat = kingdom_row(kid.strip())
    if cat is None:
        raise ValueError(f"unknown royal kingdom: {kid!r}")
    return {"kingdom_id": cat["kingdom_id"], "catalogue": cat}


def initialize_royal_origin(env, player, royal_origin, *, service=None,
                            occurrence=None):
    """Create the bounded founding household ONCE before `_new_game`
    stores its creation response. Idempotent per player/kingdom."""
    from src.game.features.family_graph import graph as graph_mod
    from src.game.features.places import state as places_state

    checked = validate_royal_origin(royal_origin)
    if checked is None:
        return None
    kid = checked["kingdom_id"]
    cat = checked["catalogue"]
    st = ensure_royalty(env)
    pid = ensure_person_id(player)
    if pid in st["members"] or kid in st["kingdoms"]:
        existing = st["kingdoms"].get(kid)
        return {"kingdom_id": kid, "created": False,
                "sovereign_id": (existing or {}).get("sovereign_id")}

    sov_gender = Gender.Male if service_rng_bit() == 0 else Gender.Female
    con_gender = Gender.Female if sov_gender == Gender.Male else Gender.Male
    from random import choice, randint
    sov_age = randint(26, 34)
    con_age = max(20, sov_age + randint(-3, 3))
    surname = cat.get("surname") or player.lastname
    sovereign = Parent(surname, sov_age, sov_gender)
    consort = Parent(surname, con_age, con_gender)
    pool = cat.get("name_pool") or []
    if pool:
        sovereign.firstname = choice(pool)
        # Two spouses must never share one name.
        consort.firstname = choice(
            [n for n in pool if n != sovereign.firstname] or pool)
        sovereign.update_name()
        consort.update_name()
    sovereign.relationship = 90
    consort.relationship = 85
    ensure_person_id(sovereign)
    ensure_person_id(consort)
    # Player.__init__ always generates an ordinary Mother/Father pair.
    # Royal origin replaces that parental household outright (before any
    # graph edges, journal lines or policy profiles reference them), so
    # People, player.parents, parentage and the Legacy tree all agree.
    default_parents = set((getattr(player, "parents", None) or {}).values())
    if default_parents:
        player.relations = [r for r in player.relations
                            if r not in default_parents]
    player.parents = {}
    player.relations.extend([sovereign, consort])
    player.parents["Father" if sov_gender == Gender.Male else "Mother"] = \
        sovereign
    player.parents["Father" if con_gender == Gender.Male else "Mother"] = \
        consort

    recognition = {
        "status": "recognized",
        "jurisdiction_id": "jur-neutral-default",
        "law_version": 1,
        "basis": "ceremony",
    }
    graph_mod.form_union(env["graph"], sovereign, consort, "marriage",
                         recognition, turn=0)
    graph_mod.add_parentage(env["graph"], player, sovereign, "biological",
                            "birth", confidence="certain", turn=0,
                            birth_order=0)
    graph_mod.add_parentage(env["graph"], player, consort, "biological",
                            "birth", confidence="certain", turn=0,
                            birth_order=0)

    st["kingdoms"][kid] = {
        "kingdom_id": kid,
        "house_id": cat["house_id"],
        "founder_id": sovereign.person_id,
        "sovereign_id": sovereign.person_id,
        "office_generation": 1,
        "regency": sovereign.age < 18,
        "regency_cleared_generation": 1 if sovereign.age >= 18 else None,
        "estate_service": "full",
        "arc_flags": {},
        "designation": None,
    }
    for member, route, birthright in (
            (sovereign, "birth", True),
            (consort, "marriage", False),
            (player, "birth", True)):
        row = _member_row(kid, cat["house_id"], route, birthright,
                          member.age)
        row["person_id"] = member.person_id
        st["members"][member.person_id] = row
        st["lives"][member.person_id] = _new_life_record()

    city_id = cat.get("city_id")
    if isinstance(city_id, str) and places_state.catalogue_city(city_id) \
            is not None:
        places_state.ensure_places(env)["residence"] = {
            "city_id": city_id, "since_turn": "t_000000"}

    if not occurrence:
        occurrence = next_occurrence(env)
    st["transitions"].append({
        "occurrence": occurrence,
        "kingdom_id": kid,
        "office_generation": 1,
        "previous_sovereign_id": None,
        "new_sovereign_id": sovereign.person_id,
        "cause": "founding",
        "basis": "default",
        "fallback_reason": None,
        "age": sovereign.age,
        "person_id": sovereign.person_id,
    })
    if service is not None:
        from src.game.content.royalty import royal_birth_journal_line
        service._journal(
            env, "birth",
            royal_birth_journal_line(kid),
            [pid, sovereign.person_id, consort.person_id])
    return {"kingdom_id": kid, "created": True,
            "sovereign_id": sovereign.person_id}


def service_rng_bit():
    """One deterministic draw on the mounted gameplay stream (inside
    `_GameRNG` during creation)."""
    from random import randint
    return randint(0, 1)


def reconcile_household_memberships(env, *, occurrence=None):
    """Reconcile the player, their current/former union partners and all
    recorded members. Covers legacy wedding resolves where the new
    commoner spouse is not yet in `members`."""
    st = ensure_royalty(env)
    if not st["kingdoms"]:
        return False
    player = env.get("player")
    pid = getattr(player, "person_id", None)
    candidates = []
    for cand in ([pid] if pid else []) \
            + sorted(_active_union_partner_ids(env, pid)) \
            + list(_walk_family(env)) + list(st["members"]):
        if cand and cand not in candidates:
            candidates.append(cand)
    changed = False
    for cand in candidates:
        if reconcile_membership(env, cand, occurrence=occurrence):
            changed = True
    return changed


def reconcile_membership(env, person_id, *, occurrence=None):
    """Idempotent reconciliation for one canonical person_id.

    1. Birthright derivation: a living person with a canonical biological
       or adoptive parentage edge to a birthright royal member gains
       birth/adoption membership in that parent's kingdom/house (with
       their own fresh per-life counters; marriage-only spouses never
       confer inherited birthright).
    2. Marital reconciliation: an active union/marriage with a birthright
       royal grants consort membership; on divorce/dissolve/widowhood
       marks `departed_age` + `courtesy_style` (no active office). A
       former marriage-only member remarrying into a DIFFERENT kingdom
       moves to the new spouse's kingdom/house and archives the prior
       marriage in `former_marriages`. Existing birthrights are never
       revoked or overwritten.
    Returns True only when membership state actually changed.
    """
    st = ensure_royalty(env)
    if not st["kingdoms"]:
        return False
    people = _walk_family(env)
    person = people.get(person_id)
    rec = st["members"].get(person_id)
    age = (person.age if person is not None
           else env["player"].age)

    if rec is None and person_id not in env.get("dead_ids", []):
        for par_id in sorted(_birthright_parents(env, person_id)):
            par = st["members"].get(par_id)
            if par is not None and par["birthright"]:
                rec = _member_row(par["kingdom_id"], par["house_id"],
                                  "birth", True, age)
                rec["person_id"] = person_id
                st["members"][person_id] = rec
                st["lives"].setdefault(person_id, _new_life_record())
                if occurrence is None:
                    occurrence = next_occurrence(env)
                return True

    if rec is not None and rec["birthright"]:
        return False

    for other_id in sorted(_active_union_partner_ids(env, person_id)):
        other = st["members"].get(other_id)
        if other is None or not other["birthright"] \
                or person_id in env.get("dead_ids", []):
            continue
        kid = other["kingdom_id"]
        if rec is None:
            if person is None:
                return False
            rec = _member_row(kid, other["house_id"], "marriage", False,
                              age)
            rec["person_id"] = person_id
            st["members"][person_id] = rec
            st["lives"].setdefault(person_id, _new_life_record())
            if occurrence is None:
                occurrence = next_occurrence(env)
            return True
        if rec["kingdom_id"] == kid:
            if rec["departed_age"] is not None:
                rec["departed_age"] = None
                rec["courtesy_style"] = False
                if occurrence is None:
                    occurrence = next_occurrence(env)
                return True
            return False
        if not rec["birthright"] and (
                rec["departed_age"] is not None
                or not _is_active_consort(env, person_id, rec["kingdom_id"])):
            rec.setdefault("former_marriages", []).append({
                "kingdom_id": rec["kingdom_id"],
                "house_id": rec["house_id"],
                "entry_route": rec["entry_route"],
                "joined_age": rec["joined_age"],
                "departed_age": (rec["departed_age"]
                                 if rec["departed_age"] is not None else age),
            })
            rec["kingdom_id"] = kid
            rec["house_id"] = other["house_id"]
            rec["joined_age"] = age
            rec["departed_age"] = None
            rec["courtesy_style"] = False
            if occurrence is None:
                occurrence = next_occurrence(env)
            return True
        return False

    if rec is not None and not rec["birthright"] \
            and rec["departed_age"] is None \
            and not _is_active_consort(env, person_id, rec["kingdom_id"]):
        rec["departed_age"] = age
        rec["courtesy_style"] = True
        if occurrence is None:
            occurrence = next_occurrence(env)
        return True
    return False
