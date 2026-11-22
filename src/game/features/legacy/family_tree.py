"""M8 family tree (A-owned, FROZEN §5 + Codex #7).

READ-ONLY derivation — never stored. Nodes span the LIVING graph and
the ARCHIVE (dead ancestors stay in the tree); generations are
derived from RECORDED life generations (life_records / env
generation) propagated along the canonical parentage edges — never
from traversal or insertion order. Adoption and separation stay
graph facts; D's exit checks (no self-siblings, no duplicates)
assert against this single view.
"""


def family_tree(env):
    player = env.get("player")
    if player is None:
        return None
    nodes = {}
    edges = []

    def add_person(person, generation=None, role=None):
        pid = getattr(person, "person_id", None)
        if pid is None:
            return None
        if pid not in nodes:
            nodes[pid] = {
                "person_id": pid, "name": person.name,
                "gender": str(getattr(person, "gender", "")),
                "age": getattr(person, "age", None),
                "generation": generation,
                "relation_role": role,
                "alive": pid not in (env.get("dead_ids") or []),
            }
        else:
            if generation is not None \
                    and (nodes[pid]["generation"] is None
                         or generation < nodes[pid]["generation"]):
                nodes[pid]["generation"] = generation
            if role is not None:
                nodes[pid]["relation_role"] = role
        return pid

    # -- gather nodes: the living walk + the archive (Codex #7) ------
    def role_of(person):
        if person is player:
            return "self"
        name = type(person).__name__
        return {"Parent": "parent", "Partner": "partner",
                "Child": "child", "Sibling": "sibling"}.get(
                    name, "relation")

    def walk(person, seen):
        if person is None:
            return
        pid = getattr(person, "person_id", None)
        if pid is None or pid in seen:
            return
        seen.add(pid)
        add_person(person, role=role_of(person))
        for rel in getattr(person, "relations", []) or []:
            walk(rel, seen)
        walk(getattr(person, "partner", None), seen)

    walk(player, set())
    for person in env.get("archive") or []:
        walk(person, set())

    # -- generation authority: recorded life generations + the -------
    # -- current env generation for the player (Codex #7) ------------
    records = env.get("life_records") or {}
    for pid, rec in (records.get("entries") or {}).items():
        if pid in nodes and isinstance(rec.get("generation"), int):
            nodes[pid]["generation"] = rec["generation"]
    if player.person_id in nodes:
        nodes[player.person_id]["generation"] = env.get("generation", 1)

    # -- parentage edges from the canonical graph ---------------------
    graph = env.get("graph")
    parentage = list(graph.get("parentage") or []) \
        if isinstance(graph, dict) else []
    for edge in parentage:
        parent_id = edge.get("parent_id")
        child_id = edge.get("child_id")
        if parent_id not in nodes and \
                isinstance((records.get("entries") or {}).get(parent_id),
                           dict):
            rec = records["entries"][parent_id]
            nodes[parent_id] = {
                "person_id": parent_id, "name": rec.get("name"),
                "gender": None, "age": rec.get("age_at_death"),
                "generation": rec.get("generation"),
                "relation_role": "parent", "alive": False}
        if child_id not in nodes and \
                isinstance((records.get("entries") or {}).get(child_id),
                           dict):
            rec = records["entries"][child_id]
            nodes[child_id] = {
                "person_id": child_id, "name": rec.get("name"),
                "gender": None, "age": rec.get("age_at_death"),
                "generation": rec.get("generation"),
                "relation_role": "child", "alive": False}
        if parent_id in nodes and child_id in nodes:
            edges.append({"parent_id": parent_id,
                          "child_id": child_id,
                          "kind": edge.get("role", "biological")})

    # -- propagate generations along parentage to fixpoint -----------
    # Codex R1: propagation must cross MULTIPLE edges. Anchors:
    # RECORDED life generations + the player's env generation. Derived
    # generations re-propagate (a derived parent's children still get
    # parent+1); RECORDED anchors and the player are never
    # overwritten. Relaxation: parent = min(child gens) - 1, child =
    # max(parent gens) + 1, iterating to fixpoint.
    recorded = {pid for pid, rec in
                (records.get("entries") or {}).items()
                if pid in nodes and isinstance(rec.get("generation"),
                                               int)}
    recorded.add(player.person_id)
    known = {pid: nodes[pid]["generation"]
             for pid in nodes if nodes[pid]["generation"] is not None}
    for _ in range(len(parentage) + 2):
        changed = False
        for edge in edges:
            if not isinstance(edge, dict):
                continue
            parent_id = edge["parent_id"]
            child_id = edge["child_id"]
            cgen = known.get(child_id)
            pgen = known.get(parent_id)
            if cgen is not None and parent_id not in recorded:
                want = cgen - 1
                if pgen is None or pgen > want:
                    known[parent_id] = want
                    changed = True
            if pgen is not None and child_id not in recorded:
                want = pgen + 1
                if cgen is None or cgen < want:
                    known[child_id] = want
                    changed = True
        if not changed:
            break
    for pid, gen in known.items():
        nodes[pid]["generation"] = gen

    # remaining unassigned nodes default to the current generation
    for node in nodes.values():
        if node["generation"] is None:
            node["generation"] = env.get("generation", 1)

    # partner edges among known nodes
    for person in [player] + list(env.get("archive") or []):
        partner = getattr(person, "partner", None)
        if partner is not None:
            pid = getattr(person, "person_id", None)
            prid = getattr(partner, "person_id", None)
            if pid in nodes and prid in nodes \
                    and (pid, prid) not in edges \
                    and (prid, pid) not in edges:
                edges.append((pid, prid))
    return {"nodes": list(nodes.values()),
            "edges": edges}
