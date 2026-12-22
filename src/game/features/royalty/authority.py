"""M12 family/title read authority (FROZEN v1 §A2 + Frozen shapes).

Pure queries over canonical people, `env["graph"]["parentage"]` and
`env["royalty"]`. Reads never mint ids, populate records or advance the
crown. Default absolute primogeniture and the designation override are
kept strictly separate.
"""

from src.game.features.family_graph.graph import graph_relatedness

from .catalogue import kingdom_row
from .state import ensure_royalty


def _walk_family(env):
    """Cycle-safe person_id -> Person across the living player graph,
    archive and attached children (so royal grandchildren remain
    resolvable even when their parent is an NPC sibling)."""
    from src.game.service import GameService
    from src.people.classes.person import Person
    out = {}
    roots = [env.get("player")]
    roots.extend(env.get("archive") or [])
    roots.extend(env.get("social_people") or [])
    seen = set()
    stack = list(roots)
    while stack:
        person = stack.pop()
        if id(person) in seen or not isinstance(person, Person):
            continue
        seen.add(id(person))
        pid = getattr(person, "person_id", None)
        if pid and pid not in out:
            out[pid] = person
        for rel in getattr(person, "relations", None) or []:
            stack.append(rel)
        for attr in ("mother", "father", "partner"):
            stack.append(getattr(person, attr, None))
        for child in getattr(person, "children", None) or []:
            stack.append(child)
    for person in GameService._walk_people(env.get("player")):
        if person.person_id not in out:
            out[person.person_id] = person
    return out


def _parentage_children(env):
    """parent_id -> [(child_id, birth_order)] over biological + adoptive
    edges, deduped per child keeping the earliest recorded ordinal."""
    grouped = {}
    for edge in (env.get("graph") or {}).get("parentage", []):
        if edge.get("role") not in ("biological", "adoptive"):
            continue
        par, cid = edge.get("parent_id"), edge.get("child_id")
        order = edge.get("birth_order")
        if not isinstance(order, int) or isinstance(order, bool):
            order = 10 ** 6
        bucket = grouped.setdefault(par, {})
        if cid not in bucket or order < bucket[cid]:
            bucket[cid] = order
    return {
        par: sorted(bucket.items(), key=lambda kv: (kv[1], kv[0]))
        for par, bucket in grouped.items()
    }


def _birthright_parents(env, child_id):
    return [e["parent_id"] for e in (env.get("graph") or {})
            .get("parentage", [])
            if e.get("child_id") == child_id
            and e.get("role") in ("biological", "adoptive")]


def _is_dead(env, person_id):
    return person_id in (env.get("dead_ids") or [])


def _active_union_partner_ids(env, person_id):
    graph = env.get("graph") or {}
    partners = set()
    for union in graph.get("unions", []):
        if union.get("status") == "active" \
                and person_id in (union.get("person_ids") or []):
            a, b = union["person_ids"]
            partners.add(b if a == person_id else a)
    player = env.get("player")
    if player is not None:
        pid = getattr(player, "person_id", None)
        partner = getattr(player, "partner", None)
        ppid = getattr(partner, "person_id", None)
        if ppid and getattr(partner, "status", None) == 2:
            if pid == person_id:
                partners.add(ppid)
            elif ppid == person_id and pid:
                partners.add(pid)
    return partners


def _is_active_consort(env, person_id, kid):
    """Active consort of `kid`: married/unioned to a living birthright
    member while not sovereign themselves. A marriage-only spouse is a
    consort of any birthright member; a royal-born member holds consort
    office when married to the reigning sovereign (birthright kept)."""
    st = ensure_royalty(env)
    rec = st["members"].get(person_id)
    kingdom = st["kingdoms"].get(kid)
    if rec is None or kingdom is None:
        return False
    for other_id in _active_union_partner_ids(env, person_id):
        other = st["members"].get(other_id)
        if other is not None and other["kingdom_id"] == kid \
                and other["birthright"] and not _is_dead(env, other_id) \
                and (not rec["birthright"]
                     or other_id == kingdom.get("sovereign_id")):
            return True
    return False


def _descendant_depth(env, ancestor_id, person_id):
    if ancestor_id == person_id:
        return 0
    frontier = [(p, 1) for p in _birthright_parents(env, person_id)]
    seen = set()
    while frontier:
        cur, depth = frontier.pop(0)
        if cur == ancestor_id:
            return depth
        if cur in seen:
            continue
        seen.add(cur)
        frontier.extend((p, depth + 1)
                        for p in _birthright_parents(env, cur))
    return None


def _crown_block_reason(env, kingdom, person_id):
    """The single shared exclusion predicate (ruling 5). Returns None
    when eligible, else a display-ready reason."""
    rec = ensure_royalty(env)["members"].get(person_id)
    if rec is None or rec["kingdom_id"] != kingdom["kingdom_id"]:
        return "is not a member of this royal family"
    if not rec["birthright"]:
        return ("marriage into the family does not confer a place "
                "in the line of succession")
    if _is_dead(env, person_id):
        return "has died"
    if rec["renounced"]:
        return "renounced their place in the line of succession"
    if rec["exiled"]:
        return "is currently in exile"
    return None


def _preorder_members(env, kingdom, people):
    """Canonical family preorder of every recorded member linked to the
    dynasty (eligible or not, living or dead), starting from founder."""
    kids_map = _parentage_children(env)
    order = []
    seen = set()

    def visit(pid):
        if pid in seen:
            return
        seen.add(pid)
        if pid in people or pid in ensure_royalty(env)["members"]:
            order.append(pid)
        for cid, _ord in kids_map.get(pid, []):
            visit(cid)

    visit(kingdom["founder_id"])
    # Marriage-only spouses/former consorts attach after the birth line
    # in deterministic member-id order; never sorted by client age.
    for pid in sorted(ensure_royalty(env)["members"]):
        if pid not in seen:
            visit(pid)
    return order


def _gender_word(person, male, female, neutral):
    from src.lifesim_lib.lifesim_lib import Gender
    gender = getattr(person, "gender", None)
    if gender == Gender.Male:
        return male
    if gender == Gender.Female:
        return female
    return neutral


def _relationship_label(env, kingdom, person_id, people):
    sovereign_id = kingdom.get("sovereign_id")
    person = people.get(person_id)
    if person_id == sovereign_id:
        return "Reigning sovereign"
    if sovereign_id and sovereign_id in people:
        depth = _descendant_depth(env, sovereign_id, person_id)
        if depth == 1:
            direct = [e for e in (env.get("graph") or {}).get("parentage", [])
                      if e.get("parent_id") == sovereign_id
                      and e.get("child_id") == person_id]
            adopted = direct and all(e["role"] == "adoptive" for e in direct)
            base = _gender_word(person, "son", "daughter", "child")
            return f"Adopted {base}" if adopted else base.capitalize()
        if depth is not None and depth >= 2:
            prefix = "" if depth == 2 else ("great-" * (depth - 2))
            return _gender_word(person, f"{prefix}Grandson",
                                f"{prefix}Granddaughter",
                                f"{prefix}Grandchild").capitalize()
        rel = graph_relatedness(env.get("graph") or {}, sovereign_id,
                                person_id)
        cat = rel["category"]
        if cat == "sibling":
            base = _gender_word(person, "Brother", "Sister", "Sibling")
            sov_parents = _birthright_parents(env, sovereign_id)
            order = (_parentage_children(env).get(sov_parents[0], [])
                     if sov_parents else [])
            ids = [cid for cid, _o in order]
            if sovereign_id in ids and person_id in ids \
                    and ids.index(person_id) > ids.index(sovereign_id):
                return f"Younger {base}"
            if sovereign_id in ids and person_id in ids \
                    and ids.index(person_id) < ids.index(sovereign_id):
                return f"Elder {base}"
            return base
        if cat == "aunt_uncle_niece_nephew":
            is_child_of_sib = any(
                sovereign_id in _birthright_parents(env, p)
                for p in _birthright_parents(env, person_id))
            if is_child_of_sib:
                return _gender_word(person, "Nephew", "Niece", "Nibling")
            return _gender_word(person, "Uncle", "Aunt", "Parent's sibling")
        if cat == "first_cousin":
            return "First cousin"
    if not (ensure_royalty(env)["members"].get(person_id) or {}
            ).get("birthright", False):
        return "Spouse by marriage"
    return "Royal relative"


def membership(env, person_id):
    if not isinstance(person_id, str) or not person_id:
        return None
    st = ensure_royalty(env)
    rec = st["members"].get(person_id)
    if rec is None:
        return None
    kid = rec["kingdom_id"]
    kingdom = st["kingdoms"].get(kid)
    if kingdom is None:
        return None
    cat = kingdom_row(kid) or {}
    is_sovereign = (kingdom.get("sovereign_id") == person_id
                    and not _is_dead(env, person_id)
                    and not rec["renounced"] and not rec["exiled"])
    consort = (not is_sovereign and not _is_dead(env, person_id)
               and not rec["renounced"] and not rec["exiled"]
               and _is_active_consort(env, person_id, kid))
    office = "sovereign" if is_sovereign else "consort" if consort else None
    klabel = cat.get("label") or kid.replace("_", " ").title()
    if is_sovereign:
        title = f"{cat.get('sovereign_title', 'Sovereign')} of {klabel}"
        style = _gender_word(_walk_family(env).get(person_id),
                             "His Majesty", "Her Majesty", "Their Majesty")
        mem_label = "Reigning sovereign"
    elif consort:
        title = f"{cat.get('consort_title', 'Consort')} of {klabel}"
        style = _gender_word(_walk_family(env).get(person_id),
                             "His Highness", "Her Highness",
                             "Their Highness")
        mem_label = ("Royal-born consort" if rec["birthright"]
                     else "Consort by marriage")
    elif rec["exiled"]:
        title, style = None, None
        mem_label = "Royal-born (in exile)" if rec["birthright"] \
            else "Former consort (in exile)"
    elif rec["renounced"]:
        title, style = None, None
        mem_label = "Renounced royal rights"
    elif rec["birthright"]:
        title, style = None, None
        mem_label = "Royal-born family member"
    else:
        title = None
        style = "Courtesy style (former consort)" if rec["courtesy_style"] \
            else None
        mem_label = "Former consort (no active office)"
    return {
        "person_id": person_id,
        "kingdom_id": kid,
        "house_id": rec["house_id"],
        "entry_route": rec["entry_route"],
        "birthright": rec["birthright"],
        "renounced": rec["renounced"],
        "exiled": rec["exiled"],
        "office": office,
        "courtesy_style": bool(rec["courtesy_style"]),
        "is_sovereign": is_sovereign,
        "membership_label": mem_label,
        "title_label": title,
        "style_label": style,
    }


def is_active_household_member(env, person_id):
    """Active participation authority (duties/rest/official scrutiny):
    a living, unrenounced, unexiled royal-BORN member OR an active
    sovereign/consort. A former marriage-only consort keeps historical
    membership and courtesy style, but no active household duties/rest
    until they marry into an active consort role again."""
    mem = membership(env, person_id)
    if mem is None or mem["renounced"] or mem["exiled"] \
            or _is_dead(env, person_id):
        return False
    return bool(mem["birthright"]
                or mem["office"] in ("sovereign", "consort"))


def succession_order(env, kingdom_id):
    """Pure default absolute-primogeniture claimant ids (ruling 9):
    no designation applied, no ineligible rows, reigning sovereign
    excluded from their own heir list while their branch is traversed."""
    if not isinstance(kingdom_id, str):
        return []
    st = ensure_royalty(env)
    kingdom = st["kingdoms"].get(kingdom_id)
    if kingdom is None:
        return []
    people = _walk_family(env)
    kids_map = _parentage_children(env)
    reigning = kingdom.get("sovereign_id")
    out = []
    seen = set()

    def visit(pid):
        if pid in seen:
            return
        seen.add(pid)
        if pid != reigning and _crown_block_reason(env, kingdom, pid) is None:
            out.append(pid)
        for cid, _ord in kids_map.get(pid, []):
            visit(cid)

    for cid, _ord in kids_map.get(kingdom["founder_id"], []):
        visit(cid)
    return out


def designation_candidates(env, kingdom_id):
    """Living bounded royal-family rows in canonical preorder (ruling 10).
    Includes diagnostic ineligible rows with the shared exclusion reason;
    the reigning sovereign is excluded (a sovereign is never their own
    designee). C's Option A specs are the sole UI inventory."""
    if not isinstance(kingdom_id, str):
        return []
    st = ensure_royalty(env)
    kingdom = st["kingdoms"].get(kingdom_id)
    if kingdom is None:
        return []
    people = _walk_family(env)
    reigning = kingdom.get("sovereign_id")
    rows = []
    for pid in _preorder_members(env, kingdom, people):
        if pid == reigning or _is_dead(env, pid):
            continue
        person = people.get(pid)
        if person is None:
            continue
        reason = _crown_block_reason(env, kingdom, pid)
        rows.append({
            "person_id": pid,
            "label": person.name,
            "relationship_label": _relationship_label(env, kingdom, pid,
                                                     people),
            "minor": person.age < 18,
            "eligible": reason is None,
            "reason": reason,
        })
    return rows


def effective_successor(env, kingdom_id):
    """Pure selector (ruling 5/6 + ratified ruling 13): still-eligible
    designation first, else default primogeniture, else vacant crown."""
    vacant = {
        "person_id": None, "label": None, "relationship_label": None,
        "eligible": False, "reason": "no eligible claimant remains in the "
        "royal line", "basis": "none", "fallback_reason": None,
    }
    if not isinstance(kingdom_id, str):
        return dict(vacant, reason="unknown royal household")
    st = ensure_royalty(env)
    kingdom = st["kingdoms"].get(kingdom_id)
    if kingdom is None:
        return dict(vacant, reason="unknown royal household")
    people = _walk_family(env)
    des = kingdom.get("designation")
    fallback_reason = None
    if des is not None:
        current_reign = (des.get("sovereign_id") == kingdom.get("sovereign_id")
                         and des.get("office_generation")
                         == kingdom.get("office_generation"))
        if not current_reign:
            fallback_reason = "the designation belonged to a previous reign"
        else:
            block = _crown_block_reason(env, kingdom, des.get("person_id"))
            if block is None:
                pid = des["person_id"]
                person = people.get(pid)
                return {
                    "person_id": pid,
                    "label": person.name if person else "Royal relative",
                    "relationship_label": _relationship_label(
                        env, kingdom, pid, people),
                    "eligible": True,
                    "reason": None,
                    "basis": "designated",
                    "fallback_reason": None,
                }
            fallback_reason = block
    order = succession_order(env, kingdom_id)
    if order:
        pid = order[0]
        person = people.get(pid)
        return {
            "person_id": pid,
            "label": person.name if person else "Royal relative",
            "relationship_label": _relationship_label(env, kingdom, pid,
                                                     people),
            "eligible": True,
            "reason": None,
            "basis": "default",
            "fallback_reason": fallback_reason,
        }
    return dict(vacant, fallback_reason=fallback_reason)


def assert_title_uniqueness(env):
    """Invariant (ruling 4): at most ONE living, unrenounced, unexiled
    sovereign per kingdom, and no person holds two crowns. Raises
    ValueError on corruption; returns True when valid."""
    st = ensure_royalty(env)
    holders = {}
    for kid, kingdom in st["kingdoms"].items():
        pid = kingdom.get("sovereign_id")
        if pid is None:
            continue
        if pid in holders:
            raise ValueError(f"duplicate sovereign {pid} across kingdoms")
        holders[pid] = kid
        if _is_dead(env, pid):
            raise ValueError(f"deceased person {pid} still holds crown {kid}")
        rec = st["members"].get(pid)
        if rec is None or rec["kingdom_id"] != kid or rec["renounced"] \
                or rec["exiled"]:
            raise ValueError(f"ineligible sovereign {pid} holds crown {kid}")
    return True
