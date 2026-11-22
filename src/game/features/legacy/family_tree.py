"""M8 family tree (A-owned, FROZEN §5).

READ-ONLY derivation from the canonical graph + archive + dead_ids —
never stored. Nodes are stable person_id identities; edges are
parentage (biological/adoptive) plus partner unions. Adoption and
separation are already graph facts; D's exit checks (no self-siblings,
no duplicate relatives) assert against this single view.
"""


def family_tree(env):
    player = env.get("player")
    if player is None:
        return None
    nodes = {}
    edges = []

    def role_of(person):
        if person is player:
            return "self"
        name = type(person).__name__
        return {"Parent": "parent", "Partner": "partner",
                "Child": "child", "Sibling": "sibling"}.get(
                    name, "relation")

    def add_person(person, generation):
        pid = getattr(person, "person_id", None)
        if pid is None or pid in nodes:
            return pid
        nodes[pid] = {
            "person_id": pid, "name": person.name,
            "gender": str(getattr(person, "gender", "")),
            "age": getattr(person, "age", None),
            "generation": generation,
            "relation_role": role_of(person),
            "alive": pid not in (env.get("dead_ids") or []),
        }
        return pid

    def walk(person, generation, seen):
        pid = add_person(person, generation)
        if pid in seen:
            return
        seen.add(pid)
        for rel in getattr(person, "relations", []) or []:
            rid = add_person(rel, generation)
            rrole = role_of(rel)
            child_gen = generation + 1 if rrole == "child" \
                else generation - 1 if rrole == "parent" else generation
            if rid in nodes:
                nodes[rid]["generation"] = min(
                    nodes[rid]["generation"], child_gen)
            walk(rel, nodes[rid]["generation"], seen)
        partner = getattr(person, "partner", None)
        if partner is not None:
            prid = add_person(partner, generation)
            edge = (pid, prid)
            if edge not in edges and (prid, pid) not in edges:
                edges.append(edge)
            walk(partner, generation, seen)

    walk(player, env.get("generation", 1), set())
    # parentage edges from the canonical graph (family_graph)
    graph = env.get("graph")
    if isinstance(graph, dict):
        for edge in graph.get("parentage") or []:
            parent_id = edge.get("parent_id")
            child_id = edge.get("child_id")
            if parent_id in nodes and child_id in nodes:
                edges.append({"parent_id": parent_id,
                              "child_id": child_id,
                              "kind": edge.get("role", "biological")})
    return {"nodes": list(nodes.values()),
            "edges": edges}
