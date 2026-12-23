"""Event data-file engine (loader for the M2c content pipeline; C-owned
per 00-TEAM.md 2026-11-16, schema v2.1).

Loads event definitions from src/game/events/*.json (bundled fit-proof)
and src/game/content/events/*.json (C content) per the frozen
event-schema.json (v2.1: auto events, sign, branches field_refs,
sampled_at_offer, chance_n), validates the structural invariants
(including the soft-lock rule for non-auto events), evaluates conditions
against the transaction-local context, and instantiates pending decisions
with the same shape the service resolver consumes. All randomness is
sampled once at offer creation; resolve never rerolls.
"""

import json
import os
import random

EVENTS_DIR = os.path.join(os.path.dirname(__file__), "events")
CONTENT_DIR = os.path.join(os.path.dirname(__file__), "content", "events")

# Declared legacy order for independent annual checks (finding-round #5):
# the order the gates appear in Player.age_up/random_events. chance_n
# events are evaluated in THIS order, separately from the flavor pool.
LEGACY_CHANCE_ORDER = [
    "lightning_strike",
    "partner_breakup_offer",
    "partner_divorce_offer",
    "partner_kidnapping",
    "dating_offer",
    "thanatophobia_worry",
    "vaccination_age2",
]

STAT_KEYS = ("happiness", "health", "smarts", "looks", "karma", "stress")
CONDITION_KINDS = {
    "alive", "has_illness", "employed", "in_school", "min_stat",
    "min_money", "flag", "no_partner", "partner_status",
    "min_age_sampled", "max_age_sampled", "partner_relationship_below",
    "karma_gate",
}


class EventValidationError(Exception):
    """An event file violates the schema invariants."""


def validate_event(ev):
    """Structural invariants per event-schema.json v2.1."""
    for key in ("id", "title", "text"):
        if key not in ev:
            raise EventValidationError(f"event missing {key!r}")
    if not isinstance(ev["id"], str) or not ev["id"]:
        raise EventValidationError("event id must be a non-empty string")
    if not isinstance(ev.get("weight", 1), int) or ev.get("weight", 1) < 1:
        raise EventValidationError(f"{ev['id']}: weight must be int >= 1")
    chance_n = ev.get("chance_n")
    if chance_n is not None             and (not isinstance(chance_n, int) or chance_n < 1):
        raise EventValidationError(f"{ev['id']}: chance_n must be int >= 1")
    if ev.get("auto"):
        # v2.1 automatic event: no choices; effects (possibly outcomes)
        # apply immediately at offer time and are journaled.
        if "effects" not in ev and "outcomes" not in ev:
            raise EventValidationError(
                f"{ev['id']}: auto event needs effects or outcomes")
        if ev.get("choices"):
            raise EventValidationError(
                f"{ev['id']}: auto event must not carry choices")
    else:
        choices = ev.get("choices")
        if not isinstance(choices, list) or len(choices) < 2:
            raise EventValidationError(
                f"{ev['id']}: at least 2 choices required")
        free = 0
        for choice in choices:
            for key in ("id", "label"):
                if key not in choice:
                    raise EventValidationError(
                        f"{ev['id']}:{choice.get('id')}: missing {key!r}")
            if "branches" not in choice and "outcomes" not in choice:
                for key in ("effects", "outcome_text"):
                    if key not in choice:
                        raise EventValidationError(
                            f"{ev['id']}:{choice.get('id')}: missing "
                            f"{key!r}")
            cost = choice.get("cost", {})
            if cost.get("money", 0) == 0 and "money_sampled" not in cost:
                free += 1
        if free < 1:
            # SOFT-LOCK RULE: every decision keeps an always-available option
            raise EventValidationError(
                f"{ev['id']}: no free option (soft-lock rule)")
    cond = ev.get("conditions", {})
    for clause in cond.get("requires", []):
        if clause.get("kind") not in CONDITION_KINDS:
            raise EventValidationError(
                f"{ev['id']}: unknown condition kind "
                f"{clause.get('kind')!r}")

    def _check_weights(outcomes, where):
        # _pick_outcome does rng.randrange(sum(weights)): any weight < 1
        # (or a non-int) can zero the total and crash the sampler.
        for o in outcomes:
            w = o.get("weight", 1)
            if not isinstance(w, int) or isinstance(w, bool) or w < 1:
                raise EventValidationError(
                    f"{ev['id']}:{where}: outcome weight must be int >= 1")

    for where, outcomes in (("auto", ev.get("outcomes") or []),):
        _check_weights(outcomes, where)
    if not ev.get("auto"):
        for c in ev.get("choices") or []:
            _check_weights(c.get("outcomes") or [], c.get("id", "?"))
            br = c.get("branches")
            if br:
                for side in ("then", "else"):
                    _check_weights(br.get(side, {}).get("outcomes") or [],
                                   f"{c.get('id', '?')}.{side}")


def load_event_files(directory=None):
    """Load and validate every event file. Returns [EventDef].

    Default loads BOTH the bundled fit-proof dir (src/game/events) and the
    content dir (src/game/content/events). Pass an explicit directory to
    load only that one (tests). v2 (schema_version 2, default) and v3
    (schema_version 3, M2.5) files coexist; each is validated against its
    own schema and keeps its dialect marker.
    """
    if directory is not None:
        directories = [directory]
    else:
        directories = [EVENTS_DIR, CONTENT_DIR]
    events = []
    for directory in directories:
        if not os.path.isdir(directory):
            continue
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".json"):
                continue
            with open(os.path.join(directory, name),
                      encoding="utf-8") as f:
                doc = json.load(f)
            if not isinstance(doc, dict) \
                    or not isinstance(doc.get("events"), list):
                raise EventValidationError(f"{name}: bad event file shape")
            if not isinstance(doc.get("schema_version", 2), int):
                raise EventValidationError(
                    f"{name}: schema_version must be an int")
            for ev in doc["events"]:
                if doc.get("schema_version", 2) == 3:
                    validate_event3(ev)
                    ev = dict(ev)
                    ev["schema_version"] = 3
                else:
                    validate_event(ev)
                events.append(ev)
    ids = [ev["id"] for ev in events]
    if len(ids) != len(set(ids)):
        raise EventValidationError("duplicate event ids")
    return events


# ==================================================================== v3
# Event schema v3 (M2.5, frozen contracts/event-schema-v3.md): explicit
# role bindings, bounded all/any/not conditions, interaction kinds with
# the immutable romantic adult guard, typed domain effects, audience
# projection. C owns predicates/bindings/typed effects/audience.

V3_INTERACTION_KINDS = {
    "flirt", "date", "propose_courtship", "propose_union",
    "propose_plural_union", "convert_request", "repair_attempt",
    "parenting_request",  # nonromantic
    "social",             # M4 nonromantic social (C schema; B sign-off
                          # requested via the M4 contracts open item)
    "social_invite",      # M4 nonromantic social record (C schema)
}
V3_ROLE_KINDS = {"person", "relationship", "union", "household"}
V3_DOMAIN_EFFECTS = {
    "offer", "respond", "end_relationship", "end_union", "reveal_fact",
    "reputation", "chemistry", "convert_profile", "set_personal_tenet",
    "reproject_recognition", "milestone", "sample_conception",
    # M4 social transitions (applied by A's resolve appliers / C's rule
    # actions through the frozen applier set — never raw content writes)
    "bullying_response",
    # M6 remembered-consequence chains (A's record_consequence applier,
    # features/projects/consequences.py; due_age computed at record time)
    "record_consequence",
    # M8 heirloom acquisition at resolve: C's resolver registers the
    # heirloom-flagged possession through A's register_possession
    # seam (ruling 11); value = {possession_id}
    "acquire_possession",
    # M9 justice: a police/juvenile event advances the player's
    # reported case through A's phase machine; value = {steps: [...]}
    "case_phase",
    # M9 juvenile events open a REAL juvenile case through A's
    # open_case applier (juvenile computed from age; never prison);
    # value = {crime_id, label}
    "open_case",
    # M12 royalty: duty/rest/decline and M11-bridged scrutiny ops routed
    # to A's royalty appliers (C's _royalty_domain in rule_actions).
    "royalty",
}
V3_CONDITION_KINDS = CONDITION_KINDS | {
    "relationship_state", "union_state", "expectation",
    "recognition_status", "tenet_stance", "faith_id", "jurisdiction_id",
    "attraction_band", "openness_band", "monogamy_band", "known_fact",
    "reputation_at_least", "kinship", "milestone", "bound",
    # M3 feature gates (read-only envelope probes through A/B accessors)
    "active_assignment", "active_enrollment",
    # M4 social gates (read-only probes of A's env["social_state"])
    "social_kind", "min_closeness", "in_circle", "popularity_band",
    "social_arc", "in_club",
    # M5 money gates (read-only probe of A's env["assets"])
    "asset_state",
    # M6 project gates (read-only probe of A's env["projects"])
    "project_done",
    # M7 place gates (read-only probes of A's env["places"]/
    # env["pets"]/env["licences"], A §11 accessors; absent -> False)
    "residence", "has_licence", "owns_pet", "has_pet_housing",
    # M7 holiday gate (C's own trip content state, ruling 6)
    "booked_holiday",
    # M8 goal gates (read-only probes of A's accessors, ruling 8;
    # absent -> False)
    "money_at_least", "children_count_at_least", "age_at_least",
    "countries_lived_at_least",
    # M9 justice gates (read-only probes of A's env["justice"], A
    # section 11; absent -> False)
    "justice_state", "has_record", "conviction_count_at_least",
    # M8 save-wide achievement gate (a completed life exists)
    "life_completed",
    # M8 ruling-8 extension (Amendment): save-wide achievement probes
    # as frozen-vocabulary leaves (C's check trees replace the opaque
    # a:* eval ids)
    "holiday_ever_booked", "friend_made",
    "homeowning_generations_at_least", "pet_inherited",
    "save_net_worth_at_least", "pets_remembered_count_at_least",
    # M8 Codex #6: the SAVE-WIDE travel aggregation (per-life goals
    # use countries_lived_at_least, owner-keyed)
    "save_countries_lived_at_least",
    # M9 justice gates (read-only probes of A's env["justice"])
    "justice_state", "justice_custody", "has_record",
    "conviction_count_at_least", "completed_custodial_term",
    # M10 gates (read-only probes of A's business envelopes)
    "owns_business", "holds_instrument", "lets_home",
    "business_profit_at_least", "portfolio_risk_at_least",
    # M11 fame gates (read-only probes of A's env["fame"])
    "fame_level_at_least", "followers_at_least",
    "reputation_at_least", "has_active_scandal", "has_account",
    "deals_signed_at_least", "music_next_step_ready",
    # M10 Codex #9: an owned home sitting ADVERTISED (vacated, awaiting
    # a tenant) — the re-let gate; read locally off the home record
    "rental_vacant",
    # generic stat floor for the v3 tree (legacy requires-clause parity)
    "min_stat",
    # M13 world cycle gate: reads env["world"]["state"] through A's
    # read-only matches_state probe (freeze 8); absent -> False
    "world_state",
}
# M12 Batch 3 C2 pinned royal condition leaves (valid|stale|none for
# royal_designation per reconciled contract §03 line 15).
ROYAL_CONDITION_KINDS = frozenset({
    "royal_member", "royal_office", "royal_birthright", "royal_regency",
    "royal_approval_at_least", "royal_duty_available", "royal_exiled",
    "royal_arc_flag", "royal_sovereign", "royal_designation",
    "royal_is_designated_heir",
})
V3_CONDITION_KINDS |= ROYAL_CONDITION_KINDS
V3_AUDIENCE_SCOPES = {"public", "player_known", "private"}
V3_SELECTS = {"player", "predicate"}

# Role selection predicate registry (C-owned allowlist; A's read-only
# graph queries and B's policy reads back these once their domains land —
# re-registering replaces the duck-typed defaults below).
PREDICATES = {}


def register_predicate(name, fn):
    """Bind a role-selection predicate (name -> fn(actor_id, context))."""
    PREDICATES[name] = fn


def _v3_person_id(context):
    pid = getattr(context, "player_id", None)
    if pid is None:
        player = getattr(context, "player", None) or getattr(context, "_player", None)
        pid = getattr(player, "person_id", None)
    return pid


def _v3_people(context):
    by_id = getattr(context, "people_by_id", None)
    if by_id is not None:
        return by_id
    people = {}
    player = getattr(context, "player", None) or getattr(context, "_player", None)
    if player is not None:
        stack, seen = [player], set()
        while stack:
            person = stack.pop()
            if id(person) in seen or person is None:
                continue
            seen.add(id(person))
            if hasattr(person, "person_id"):
                people[person.person_id] = person
            stack.extend(getattr(person, "relations", None) or [])
            for attr in ("mother", "father", "partner"):
                stack.append(getattr(person, attr, None))
    return people


def guard_event_adults(event, context, bindings=None):
    from src.game.features.family_graph.graph import assert_interaction_adults
    interaction = event.get("interaction")
    if event.get("id") == "dating_offer":
        interaction = {"kind": "date"}
    people = _v3_people(context)
    ids = [_v3_person_id(context)] + [pid for role, pid in (bindings or {}).items()
                                     if role != "witness"]
    participants = [people[pid] for pid in ids if pid in people]
    assert_interaction_adults(interaction, participants)


def _v3_predicate_default_adult(allow_partner=False, require=None):
    def fn(actor_id, context):
        people = _v3_people(context)
        for pid, person in people.items():
            if pid == actor_id:
                continue
            if getattr(person, "age", 0) < 18:
                continue
            if getattr(person, "health", 1) <= 0:
                continue
            if not allow_partner and getattr(person, "partner", None) \
                    is getattr(context, "player", None):
                continue
            if require and not require(person, context):
                continue
            return pid
        return None
    return fn


# Duck-typed default predicates for the v3 loader core; the authoritative
# versions (A graph queries / B policy bands) re-register at integration.
register_predicate("adult_non_related_stranger",
                   _v3_predicate_default_adult())
register_predicate("adult_existing_lover", _v3_predicate_default_adult())
register_predicate("adult_engaged_to_actor", _v3_predicate_default_adult())
register_predicate("adult_acquaintance", _v3_predicate_default_adult())
register_predicate("adult_same_household", _v3_predicate_default_adult())
register_predicate("adult_secret_lover_of_actor",
                   _v3_predicate_default_adult())
register_predicate("adult_union_partner_of_actor",
                   _v3_predicate_default_adult())
register_predicate("dependent_child_age_13_17",
                   lambda actor_id, context: next(
                       (pid for pid, p in _v3_people(context).items()
                        if 13 <= getattr(p, "age", 0) <= 17), None))


# ---------------------------------------------------------------------------
# M4 social predicates (C-owned): bind v3 roles to A's social envelope
# (env["social_state"]). Read-only; fall back to None when the envelope
# is empty (A's engine not landed yet / no circles) so events never
# bind wrong people. A re-registers richer versions at integration.
# ---------------------------------------------------------------------------

def _v3_social_state(context):
    env = getattr(context, "_env", None)
    if not isinstance(env, dict):
        return {}
    st = env.get("social_state")
    return st if isinstance(st, dict) else {}


def _v3_social_pick(actor_id, context, *, kinds=None, circle=None,
                    min_closeness=0):
    st = _v3_social_state(context)
    people = st.get("people") or {}
    circles = st.get("circles") or {}
    candidates = []
    if circle == "school":
        candidates = list((circles.get("school") or {})
                          .get("member_ids") or [])
    elif circle == "work":
        for grp in (circles.get("work") or {}).values():
            candidates.extend(grp.get("member_ids") or [])
    else:
        candidates = [pid for pid, rec in people.items()
                      if rec.get("status", "active") == "active"]
    best = None
    best_score = -1
    for pid in candidates:
        if pid == actor_id:
            continue
        rec = people.get(pid) or {}
        if kinds and rec.get("kind") not in kinds:
            continue
        if not kinds and not rec.get("kind"):
            continue
        score = rec.get("closeness") or 0
        if score >= min_closeness and score > best_score:
            best, best_score = pid, score
    return best


def _v3_social_bully(actor_id, context):
    st = _v3_social_state(context)
    people = st.get("people") or {}
    for pid, rec in people.items():
        if pid == actor_id or rec.get("kind") != "bully":
            continue
        if rec.get("status", "active") != "active":
            continue
        if rec.get("arc") in ("ended", "resolving"):
            continue
        return pid
    return None


def _v3_social_host(actor_id, context):
    # the host of the actor's newest open invite, else a close friend —
    # invite content binds WHO is asking
    st = _v3_social_state(context)
    invites = st.get("invites") or {}
    open_invites = [i for i in invites.values()
                    if i.get("status") == "open"
                    and i.get("host_id")]
    if open_invites:
        open_invites.sort(key=lambda i: i.get("offered_turn") or "",
                          reverse=True)
        return open_invites[0]["host_id"]
    return _v3_social_pick(actor_id, context,
                           kinds=("friend", "best_friend"))


register_predicate("social_classmate_of_actor",
                   lambda a, c: _v3_social_pick(a, c, circle="school"))
register_predicate("social_coworker_of_actor",
                   lambda a, c: _v3_social_pick(a, c, circle="work"))
register_predicate("social_friend_of_actor",
                   lambda a, c: _v3_social_pick(
                       a, c, kinds=("friend", "best_friend")))
register_predicate("social_acquaintance_of_actor",
                   lambda a, c: _v3_social_pick(a, c))
register_predicate("school_bully_of_actor", _v3_social_bully)
register_predicate("social_host_of_actor", _v3_social_host)
register_predicate("active_union_between_actor_and_spouse_a",
                   lambda actor_id, context: None)  # union role: A's query


def _v3_royal_designation_candidate(actor_id, context):
    """M12: first ELIGIBLE royal-family candidate from A's
    designation_candidates (canonical preorder) for the actor's own
    kingdom, excluding the current designee. Read-only; None when the
    actor is not a member or nobody eligible remains."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict) or not env.get("royalty"):
        return None
    try:
        from src.game.features import royalty as engine
    except ImportError:
        return None
    if not callable(getattr(engine, "designation_candidates", None)):
        return None
    mem = engine.membership(env, actor_id)
    if mem is None:
        return None
    kingdom = ((env.get("royalty") or {}).get("kingdoms") or {}).get(
        mem.get("kingdom_id")) or {}
    current = (kingdom.get("designation") or {}).get("person_id")
    for row in engine.designation_candidates(env, mem["kingdom_id"]):
        if row.get("eligible") and row.get("person_id") not in (
                current, actor_id):
            return row["person_id"]
    return None


register_predicate("royal_designation_candidate",
                   _v3_royal_designation_candidate)


def royal_designate_value(value, bindings):
    """Serve-time keying of an authored designate op to a concrete
    target: {role} -> {person_id: bound id}; {revoke: true} -> explicit
    {person_id: None}. An unbound role stays {role} so the shared gate
    refuses it (never silently turns into a revoke)."""
    if "revoke" in value:
        return {"op": "designate", "person_id": None}
    bound = (bindings or {}).get(value.get("role"))
    if bound is None:
        return {"op": "designate", "role": value.get("role")}
    return {"op": "designate", "person_id": bound}


def _v3_role_names(ev):
    roles = ev.get("roles") or {}
    if not isinstance(roles, dict):
        raise EventValidationError(f"{ev['id']}: roles must be an object")
    person_roles = {name for name, cfg in roles.items()
                    if isinstance(cfg, dict)
                    and cfg.get("kind", "person") == "person"}
    return roles, person_roles


def _v3_money_negative(money):
    if isinstance(money, int):
        return money < 0
    if isinstance(money, dict):
        return money.get("sign", 1) in (-1, "negative")
    return False


def _v3_check_role_ref(ev, person_roles, ref, where):
    if ref not in person_roles:
        raise EventValidationError(
            f"{ev['id']}:{where}: references role {ref!r} which is not a "
            f"declared person role")


def validate_event3(ev):
    """Structural invariants for schema v3 (frozen event-schema-v3.md)."""
    for key in ("id", "title", "text"):
        if key not in ev:
            raise EventValidationError(f"event missing {key!r}")
    if not isinstance(ev["id"], str) or not ev["id"]:
        raise EventValidationError("event id must be a non-empty string")
    # The fixed-rule guard runs before role checks so a romantic event
    # targeting minors fails with its stated reason.
    interaction = ev.get("interaction")
    if interaction is not None:
        if not isinstance(interaction, dict) \
                or interaction.get("kind") not in V3_INTERACTION_KINDS:
            raise EventValidationError(
                f"{ev['id']}: interaction.kind must be one of "
                f"{sorted(V3_INTERACTION_KINDS)}")
        if not isinstance(interaction.get("romantic"), bool):
            raise EventValidationError(
                f"{ev['id']}: interaction.romantic must be a bool")
        # FIXED RULE: romantic content can never make a minor eligible.
        # Only an EXPLICIT min_age below 18 fails validation; an absent
        # min_age is fine (the engine guard enforces 18+ at offer and
        # resolve regardless, outside content).
        cond0 = ev.get("conditions") or {}
        if interaction["romantic"] \
                and "min_age" in cond0 and cond0["min_age"] < 18:
            raise EventValidationError(
                f"{ev['id']}: romantic interaction with conditions.min_age "
                f"< 18 (fixed rule: content cannot make a minor eligible)")
        # M4 social invites: A's pending/applier consumes these verbatim —
        # fail loud at load when an invite record forgets them.
        if interaction["kind"] == "social_invite":
            if not isinstance(ev.get("venue_label"), str) \
                    or not ev["venue_label"]:
                raise EventValidationError(
                    f"{ev['id']}: social_invite needs a venue_label")
            if not isinstance(ev.get("adults_only"), bool):
                raise EventValidationError(
                    f"{ev['id']}: social_invite needs adults_only (bool)")
    roles, person_roles = _v3_role_names(ev)
    for name, cfg in roles.items():
        if not isinstance(cfg, dict):
            raise EventValidationError(f"{ev['id']}: role {name!r} bad shape")
        if cfg.get("kind", "person") not in V3_ROLE_KINDS:
            raise EventValidationError(
                f"{ev['id']}: role {name!r} kind must be one of "
                f"{sorted(V3_ROLE_KINDS)}")
        select = cfg.get("select", "player" if name == "actor" else None)
        if select not in V3_SELECTS:
            raise EventValidationError(
                f"{ev['id']}: role {name!r} select must be one of "
                f"{sorted(V3_SELECTS)}")
        if select == "predicate":
            pred = cfg.get("predicate")
            if not isinstance(pred, str) or pred not in PREDICATES:
                raise EventValidationError(
                    f"{ev['id']}: role {name!r} unknown predicate {pred!r}")
    import re as _re
    for token in _re.findall(r"\{person:(\w+)\}", ev["text"]):
        _v3_check_role_ref(ev, person_roles, token, "text")

    def _check_cond(node, where):
        if not isinstance(node, dict):
            raise EventValidationError(f"{ev['id']}:{where}: bad condition")
        if "all" in node or "any" in node:
            branch = node.get("all") or node.get("any")
            if not isinstance(branch, list) or not branch:
                raise EventValidationError(
                    f"{ev['id']}:{where}: all/any needs a non-empty list")
            for i, sub in enumerate(branch):
                _check_cond(sub, f"{where}[{i}]")
        elif "not" in node:
            _check_cond(node["not"], f"{where}.not")
        else:
            kind = node.get("kind")
            if kind not in V3_CONDITION_KINDS:
                raise EventValidationError(
                    f"{ev['id']}:{where}: unknown condition kind {kind!r}")
            if kind in ROYAL_CONDITION_KINDS:
                _v3_validate_royal_cond(ev, node, where)
            for ref_key in ("observer", "person", "a", "b"):
                ref = node.get(ref_key)
                if isinstance(ref, str):
                    _v3_check_role_ref(ev, person_roles, ref,
                                       f"{where}.{ref_key}")

    cond = ev.get("conditions") or {}
    for clause in cond.get("requires", []):
        _check_cond(clause, "conditions.requires")
    for key in ("all", "any", "not"):
        if key in cond:
            _check_cond({key: cond[key]} if key != "not" else
                        {"not": cond[key]}, f"conditions.{key}")

    if ev.get("auto"):
        raise EventValidationError(
            f"{ev['id']}: v3 auto events are not part of the v3 core yet")
    choices = ev.get("choices")
    if not isinstance(choices, list) or len(choices) < 2:
        raise EventValidationError(
            f"{ev['id']}: at least 2 choices required")
    free = 0
    for c in choices:
        for key in ("id", "label"):
            if key not in c:
                raise EventValidationError(
                    f"{ev['id']}:{c.get('id')}: missing {key!r}")
        if "branches" not in c and "outcomes" not in c:
            for key in ("effects", "outcome_text"):
                if key not in c:
                    raise EventValidationError(
                        f"{ev['id']}:{c.get('id')}: missing {key!r}")
        effects = c.get("effects")
        if effects is not None:
            if not isinstance(effects, dict):
                raise EventValidationError(
                    f"{ev['id']}:{c.get('id')}: effects must be an object")
            _v3_validate_effects(ev, person_roles, effects,
                                 f"choice:{c.get('id')}")
            cost = c.get("cost", {})
            if cost.get("money", 0) == 0 and "money_sampled" not in cost:
                free += 1
            if "account" in cost:
                # Codex M10 #3: a business-account cost spends from the
                # business's own cash via A's debit_business, never the
                # household (frozen ruling 10)
                if cost.get("account") != "business" or \
                        not isinstance(cost.get("money"), int) or \
                        cost["money"] <= 0:
                    raise EventValidationError(
                        f"{ev['id']}:{c.get('id')}: cost.account must be "
                        f"'business' with a positive int cost.money")
            rt = c.get("rental_transition")
            if rt is not None:
                # Codex M10 #9: a rental transition applied at resolve
                # through A's tenancy appliers (vacate_rental /
                # let_rental); rent follows real occupancy
                if rt not in ("vacate", "let"):
                    raise EventValidationError(
                        f"{ev['id']}:{c.get('id')}: rental_transition "
                        f"must be 'vacate' or 'let'")
            _v3_validate_fame_ops(ev, c)
            if isinstance(cost.get("money"), int) and cost["money"] > 0 \
                    and isinstance(effects.get("money"), (int, dict)) \
                    and _v3_money_negative(effects["money"]):
                raise EventValidationError(
                    f"{ev['id']}:{c.get('id')}: cost gate and effects.money "
                    f"must not both charge (money posts exactly once)")
    if free < 1:
        raise EventValidationError(
            f"{ev['id']}: no free option (soft-lock rule)")

    audience = ev.get("audience")
    if audience is not None:
        if audience.get("scope") not in V3_AUDIENCE_SCOPES:
            raise EventValidationError(
                f"{ev['id']}: audience.scope must be one of "
                f"{sorted(V3_AUDIENCE_SCOPES)}")
        for p in audience.get("participants", []):
            _v3_check_role_ref(ev, person_roles, p, "audience.participants")

    if not isinstance(ev.get("weight", 1), int) or ev.get("weight", 1) < 1:
        raise EventValidationError(f"{ev['id']}: weight must be int >= 1")


_ROYAL_COND_SHAPES = {
    "royal_member": (set(), set()),
    "royal_office": ({"office"}, set()),
    "royal_birthright": (set(), set()),
    "royal_regency": (set(), set()),
    "royal_approval_at_least": ({"value"}, {"value"}),
    "royal_duty_available": ({"duty_id"}, {"duty_id"}),
    "royal_exiled": (set(), set()),
    "royal_arc_flag": ({"flag", "scope", "value", "partner_role"},
                       {"flag"}),
    "royal_sovereign": (set(), set()),
    "royal_designation": ({"state"}, {"state"}),
    "royal_is_designated_heir": (set(), set()),
}


def _v3_validate_royal_cond(ev, node, where):
    kind = node.get("kind")
    opt_keys, req_keys = _ROYAL_COND_SHAPES[kind]
    keys = set(node.keys())
    if not req_keys <= keys or not keys <= ({"kind", "role"} | opt_keys):
        raise EventValidationError(
            f"{ev['id']}:{where}: bad {kind} keys {sorted(keys)}")
    if "role" in node:
        role = node["role"]
        if not isinstance(role, str) or not role or (
                role != "actor" and role not in (ev.get("roles") or {})):
            raise EventValidationError(
                f"{ev['id']}:{where}: unknown condition role {role!r}")
    if kind == "royal_approval_at_least":
        v = node["value"]
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 100:
            raise EventValidationError(
                f"{ev['id']}:{where}: approval value must be int 0..100")
    elif kind == "royal_duty_available":
        from src.game.content import royalty as royalty_content
        did = node["duty_id"]
        if not isinstance(did, str) or royalty_content.duty(did) is None:
            raise EventValidationError(
                f"{ev['id']}:{where}: unknown royal duty {did!r}")
    elif kind == "royal_arc_flag":
        _require_str(node, "flag", f"{ev['id']}:{where}")
        _v3_validate_partner_role(ev, node, where)
        if node.get("scope", "life") not in ("life", "house"):
            raise EventValidationError(
                f"{ev['id']}:{where}: arc_flag scope must be life or house")
        if "value" in node and not isinstance(node["value"], bool):
            raise EventValidationError(
                f"{ev['id']}:{where}: arc_flag value must be a bool")
    elif kind == "royal_office":
        if "office" in node and node["office"] not in ("sovereign", "consort"):
            raise EventValidationError(
                f"{ev['id']}:{where}: office must be sovereign or consort")
    elif kind == "royal_designation":
        if node.get("state") not in ("valid", "stale", "none"):
            raise EventValidationError(
                f"{ev['id']}:{where}: designation state must be valid, "
                "stale or none")


def _v3_validate_partner_role(ev, node, where):
    """Optional partner_role on royal arc flags (Codex M12 final #3):
    keys the flag to the BOUND partner (flag@person_id) so an agreement
    with one partner never carries into a different relationship."""
    if "partner_role" not in node:
        return
    role = node["partner_role"]
    cfg = (ev.get("roles") or {}).get(role) if isinstance(role, str) \
        else None
    if not isinstance(cfg, dict) or role == "actor" \
            or cfg.get("kind", "person") != "person" \
            or cfg.get("optional"):
        raise EventValidationError(
            f"{ev['id']}:{where}: partner_role must name a required "
            "person role")


def royal_partner_flag(flag, partner_id):
    """The stored arc-flag key for a partner-scoped flag."""
    return f"{flag}@{partner_id}"


def _v3_validate_royalty_value(ev, value, where):
    if not isinstance(value, dict) or not isinstance(value.get("op"), str):
        raise EventValidationError(
            f"{ev['id']}:{where}: royalty effect must be an object with op")
    op = value["op"]
    shapes = {
        "duty": ({"op", "duty_id", "action_id"}, {"op", "duty_id"}),
        "rest": ({"op", "action_id"}, {"op"}),
        "decline_duty": ({"op", "duty_id"}, {"op"}),
        "scrutiny_start": ({"op", "kind", "label", "severity"},
                           {"op", "kind", "label", "severity"}),
        "scrutiny_recover": ({"op", "occurrence_key"}, {"op"}),
        "approval": ({"op", "delta"}, {"op", "delta"}),
        "arc_flag": ({"op", "flag", "value", "scope", "partner_role"},
                     {"op", "flag"}),
        "exile": ({"op"}, {"op"}),
        "designate": ({"op", "role", "revoke"}, {"op"}),
    }
    if op not in shapes:
        raise EventValidationError(
            f"{ev['id']}:{where}: unknown royalty op {op!r}")
    allowed, required = shapes[op]
    keys = set(value.keys())
    if not required <= keys or not keys <= allowed:
        raise EventValidationError(
            f"{ev['id']}:{where}: bad royalty {op} keys {sorted(keys)}")
    from src.game.content import royalty as royalty_content
    if op in ("duty", "decline_duty") and value.get("duty_id") is not None:
        did = value.get("duty_id")
        if not isinstance(did, str) or not did \
                or royalty_content.duty(did) is None:
            raise EventValidationError(
                f"{ev['id']}:{where}: unknown duty_id {did!r}")
    if "action_id" in value:
        want = "royal_duty" if op == "duty" else "royal_rest"
        if op not in ("duty", "rest") or value["action_id"] != want:
            raise EventValidationError(
                f"{ev['id']}:{where}: royalty {op} action_id must be {want}")
    if op == "scrutiny_start":
        _require_str(value, "kind", f"{ev['id']}:{where}")
        _require_str(value, "label", f"{ev['id']}:{where}")
        sev = value["severity"]
        if not isinstance(sev, int) or isinstance(sev, bool) or not 1 <= sev <= 3:
            raise EventValidationError(
                f"{ev['id']}:{where}: scrutiny severity must be int 1..3")
    if "occurrence_key" in value:
        _require_str(value, "occurrence_key", f"{ev['id']}:{where}")
    if op == "designate":
        if ("role" in value) == ("revoke" in value):
            raise EventValidationError(
                f"{ev['id']}:{where}: royalty designate needs exactly one "
                "of role or revoke")
        if "revoke" in value and value["revoke"] is not True:
            raise EventValidationError(
                f"{ev['id']}:{where}: royalty designate revoke must be true")
        if "role" in value:
            _, person_roles = _v3_role_names(ev)
            if value["role"] not in person_roles:
                raise EventValidationError(
                    f"{ev['id']}:{where}: royalty designate role must be "
                    "a declared person role")
    if op == "approval":
        d = value["delta"]
        if not isinstance(d, int) or isinstance(d, bool) or d == 0 \
                or not -15 <= d <= 15:
            raise EventValidationError(
                f"{ev['id']}:{where}: approval delta must be non-zero int in -15..15")
    if op == "arc_flag":
        _require_str(value, "flag", f"{ev['id']}:{where}")
        _v3_validate_partner_role(ev, value, where)
        if "value" in value and not isinstance(value["value"], bool):
            raise EventValidationError(
                f"{ev['id']}:{where}: arc_flag value must be a bool")
        if value.get("scope", "life") not in ("life", "house"):
            raise EventValidationError(
                f"{ev['id']}:{where}: arc_flag scope must be life or house")


def _v3_validate_effects(ev, person_roles, effects, where):
    # v2 structural keys (frozen v2.1 schema) stay legal inside v3 effects;
    # they ride the option's _structural block like v2 records.
    structural_keys = ("lose_partner", "divorce", "gain_partner",
                       "partner_death", "terminal", "add_illness",
                       "remove_illness", "learn_trait", "lose_trait",
                       "set_flag", "end_job")
    allowed = (set(STAT_KEYS) | {"stats", "money", "relationship"}
               | set(structural_keys) | V3_DOMAIN_EFFECTS)
    # Which effect keys carry role references, and whether they must be
    # person roles (True) or any declared role (False).
    role_fields = {
        "end_relationship": {"between": True},
        "end_union": {"union_role": False},
        "reveal_fact": {"about": True, "to": True},
        "reputation": {"person": True},
        "chemistry": {"between": True},
        "convert_profile": {"person": True},
        "set_personal_tenet": {"person": True},
        "milestone": {"child": True},
        "sample_conception": {"mother": True, "father": True},
        "offer": {"to": True},
        "respond": {"offer_role": False},
    }
    all_roles = set((ev.get("roles") or {}))
    for key, value in effects.items():
        if key not in allowed:
            raise EventValidationError(
                f"{ev['id']}:{where}: unknown effect {key!r}")
        if key == "royalty":
            _v3_validate_royalty_value(ev, value, where)
        for field, person_only in role_fields.get(key, {}).items():
            ref = (value or {}).get(field) if isinstance(value, dict) \
                else None
            if ref is None:
                continue
            refs = ref if isinstance(ref, list) else [ref]
            for r in refs:
                if r not in all_roles or (person_only
                                          and r not in person_roles):
                    want = "person role" if person_only else "declared role"
                    raise EventValidationError(
                        f"{ev['id']}:{where}: effect {key!r}.{field} must "
                        f"reference a {want}, got {r!r}")


def _v3_render_context(context, bindings):
    """Wrapper so v2 text/effect resolution helpers resolve {person:role}
    through the v3 BINDINGS (concrete ids bound once at offer creation),
    never through ambient v2 role queries (which would re-pick)."""
    class _Bound:
        def role_person_ids(self, role):
            bound = bindings.get(role)
            return [bound] if bound is not None else []

        def random_person_id(self, parents_only=False, rng=None):
            return None

        def person_name(self, person_id):
            return context.person_name(person_id)

        def money(self):
            return context.money()

        def field(self, ref):
            return 0

    return _Bound()


class EventEngine:
    """Condition evaluation + sampling over loaded event defs."""

    def __init__(self, events):
        self.events = list(events)

    @staticmethod
    def _conditions_met(ev, age, used_ids, context, rng):
        cond = ev.get("conditions", {})
        if not (cond.get("min_age", 0) <= age <= cond.get("max_age", 200)):
            return False
        if cond.get("once_per_lifetime", True) and ev["id"] in used_ids:
            return False
        for clause in cond.get("requires", []):
            kind = clause.get("kind")
            if kind == "alive":
                if not context.alive_role(clause.get("role")):
                    return False
            elif kind == "has_illness":
                if not context.has_illness(clause.get("illness")):
                    return False
            elif kind == "employed":
                if not context.is_employed():
                    return False
            elif kind == "in_school":
                if not context.is_in_school():
                    return False
            elif kind == "min_stat":
                if context.stat(clause.get("stat")) < clause.get("value", 0):
                    return False
            elif kind == "min_money":
                if context.money() < clause.get("value", 0):
                    return False
            elif kind == "flag":
                if not context.flag(clause.get("name")):
                    return False
            elif kind == "no_partner":
                if context.alive_role("partner"):
                    return False
            elif kind == "partner_status":
                status = context.partner_status()
                if status is None:
                    return False
                if "value" in clause and status != clause["value"]:
                    return False
                if "max" in clause and status > clause["max"]:
                    return False
            elif kind == "min_age_sampled":
                if age < rng.randint(*clause["randint"]):
                    return False
            elif kind == "max_age_sampled":
                if age >= rng.randint(*clause["randint"]):
                    return False
            elif kind == "partner_relationship_below":
                rel = context.partner_relationship()
                if rel is None or rel >= rng.randint(*clause["randint"]):
                    return False
            elif kind == "karma_gate":
                # legacy: passes when NOT x_in_y(karma, value)
                if rng.uniform(0, clause.get("value", 1)) < context.stat(
                        "karma"):
                    return False
        return True

    # ------------------------------------------------------------- v3 path
    # ONE evaluated dispatch/condition path for v3 (M2.5 fix round 2, R7):
    # the same tree is used by offer creation (this selector), the yearly
    # phases (A's engines and C's romance_events_phase) and resolve-time
    # validity. Leaves follow the frozen table in event-schema-v3.md §2;
    # reads go through A's graph/knowledge queries and B's published
    # policy predicates — this file never mints domain truth.

    def sample_v3(self, rng, age, seen_ids, context, prefixes=None,
                  actor_id=None):
        """The single v3 dispatch path: cadence (seen_ids) + age bounds +
        the evaluated condition tree + role bindability, then ONE
        weighted draw. `prefixes` restricts the pool (e.g. ("rom_",)).
        Returns (event, bindings) or (None, None); bindings are the ids
        probed here so offer creation can prebind the SAME people."""
        actor_id = actor_id or _v3_person_id(context)
        pool = []
        for ev in self.events:
            if ev.get("schema_version") != 3:
                continue
            if prefixes and not any(ev["id"].startswith(p)
                                    for p in prefixes):
                continue
            if ev["id"] in seen_ids:
                continue
            cond = ev.get("conditions") or {}
            if not (cond.get("min_age", 0) <= age <=
                    cond.get("max_age", 200)):
                continue
            bindings = v3_bindable(ev, actor_id, context)
            if bindings is None:
                continue
            if not evaluate_v3_conditions(cond, context, bindings,
                                          actor_id):
                continue
            pool.append((ev, bindings))
        if not pool:
            return None, None
        total = sum(ev.get("weight", 1) for ev, _ in pool)
        roll = rng.randrange(total)
        for ev, bindings in pool:
            roll -= ev.get("weight", 1)
            if roll < 0:
                return ev, bindings
        return pool[-1]

    def roll_independent(self, rng, age, used_ids, context):
        """A's coordinator entry point for finding-round #5 (independent
        chance_n events, handled separately from the flavor pool)."""
        return self.sample_independent(rng, age, used_ids, context)

    def sample_independent(self, rng, age, used_ids, context):
        """Findings-round #5: events WITH chance_n carry their own
        independent per-year 1-in-N gate (legacy parity) and are handled
        SEPARATELY from the flavor pool, in declared (file) order, so two
        successful independent events both happen and flavor content can
        never dilute their rates. Returns the list of passed events
        (possibly empty); each occurrence must be handled exactly once by
        the coordinator with a per-occurrence done marker."""
        out = []
        order = {eid: i for i, eid in enumerate(LEGACY_CHANCE_ORDER)}
        eligible = [ev for ev in self.events if ev.get("chance_n")
                    and ev.get("schema_version") != 3]
        eligible.sort(key=lambda ev: order.get(ev["id"], len(order)))
        for ev in eligible:
            if not self._conditions_met(ev, age, used_ids, context, rng):
                continue
            if rng.randrange(ev["chance_n"]) == 0:
                out.append(ev)
        return out

    def sample_flavor(self, rng, age, used_ids, context):
        """A's coordinator entry point for the weighted flavor pool."""
        return self.sample(rng, age, used_ids, context)

    def sample(self, rng, age, used_ids, context):
        """FLAVOR selection only: weighted pool (with the ~1-in-3
        eligible-years gate, M1 template parity) over events WITHOUT
        chance_n. Independent legacy chances run via sample_independent.
        v3 (M2.5) events are NOT sampled here — they enter through C's
        offer creation (romance/family pipeline), not the flavor pool."""
        pool = [ev for ev in self.events
                if not ev.get("chance_n")
                and ev.get("schema_version") != 3
                and self._conditions_met(ev, age, used_ids, context, rng)]
        if not pool:
            return None
        if rng.randrange(3) != 0:
            return None
        total = sum(ev.get("weight", 1) for ev in pool)
        roll = rng.randrange(total)
        for ev in pool:
            roll -= ev.get("weight", 1)
            if roll < 0:
                return ev
        return pool[-1]

    @staticmethod
    def _sign(value, default=1):
        """v2.1 accepts 1/-1 ints and 'positive'/'negative' strings."""
        if value in ("negative", -1):
            return -1
        if value in ("positive", 1):
            return 1
        return default

    @classmethod
    def _money_value(cls, money, rng, context, sampled=None):
        sampled = sampled or {}
        if isinstance(money, int):
            return money
        if isinstance(money, dict) and "money_pct" in money:
            lo, hi = money["money_pct"]
            sign = cls._sign(money.get("sign", 1))
            return sign * round(context.money() * rng.uniform(lo, hi))
        if isinstance(money, dict) and "sampled" in money:
            sign = cls._sign(money.get("sign", 1))
            return sign * sampled[money["sampled"]]
        return 0

    @classmethod
    def _resolve_effects(cls, effects, rng, context, sampled=None):
        """Flatten the schema Effects form to the service's flat _effects
        and sample ALL randomness ONCE (pre-sampled policy): randint ranges
        (and ordered {"sum": [...]} combinations), money_pct (with sign),
        sampled_at_offer references, and relationship role targets.
        Structural keys pass through for the resolver's _structural split.
        """
        import copy
        sampled = sampled or {}
        flat = {}
        extra_ids = []

        def sample_delta(value):
            if isinstance(value, dict) and "randint" in value:
                lo, hi = value["randint"]
                return cls._sign(value.get("sign", 1)) \
                    * rng.randint(lo, hi)
            if isinstance(value, dict) and "sum" in value:
                return sum(sample_delta(v) for v in value["sum"])
            return value

        stats = effects.get("stats", {})
        for key, value in list(stats.items()):
            flat[key] = sample_delta(value)
        # Tolerant lift: stat keys placed at the top level of an effects
        # map (e.g. "karma": -1 beside "stats") are real effects and must
        # not be dropped — fold them in unless already present.
        for key in ("happiness", "health", "smarts", "looks", "karma",
                    "stress"):
            if key in effects and key not in flat:
                flat[key] = sample_delta(effects[key])
        money = effects.get("money")
        if isinstance(money, dict) and "sum" in money:
            flat["money"] = sum(
                cls._money_value(m, rng, context, sampled)
                for m in money["sum"])
        elif money is not None:
            flat["money"] = cls._money_value(money, rng, context, sampled)
        rel = effects.get("relationship")
        if isinstance(rel, dict):
            delta = rel.get("delta")
            delta = sample_delta(delta)
            role = rel.get("role")
            if role in ("random_parent", "random_relation"):
                pid = context.random_person_id(
                    parents_only=(role == "random_parent"), rng=rng)
                if pid:
                    extra_ids.append(pid)
                    flat["relationship"] = delta
            elif role in ("mother", "father", "partner", "child",
                          "all_parents"):
                pids = context.role_person_ids(role)
                extra_ids.extend(pids)
                flat["relationship"] = delta
            else:
                flat["relationship"] = delta
        return flat, extra_ids

    _STRUCTURAL_KEYS = ("lose_partner", "divorce", "gain_partner",
                        "partner_death", "terminal", "add_illness",
                        "remove_illness", "learn_trait", "lose_trait",
                        "set_flag", "end_job")

    @classmethod
    def _split_structural(cls, effects):
        """Structural effects are NOT applied by the legacy money/stats
        resolver; they ride in a separate _structural key so the current
        resolver ignores them safely (A applies them via rule actions)."""
        return {k: v for k, v in effects.items() if k in cls._STRUCTURAL_KEYS}

    @staticmethod
    def _sample_offer_values(ev, rng, context):
        """sampled_at_offer block: drawn once, kept private in the pending."""
        sampled = {}
        for name, spec in (ev.get("sampled_at_offer") or {}).items():
            if isinstance(spec, dict) and "money_pct" in spec:
                lo, hi = spec["money_pct"]
                sign = EventEngine._sign(spec.get("sign", 1))
                sampled[name] = sign * round(
                    context.money() * rng.uniform(lo, hi))
            elif isinstance(spec, dict) and "randint" in spec:
                sampled[name] = rng.randint(*spec["randint"])
            else:
                sampled[name] = spec
        return sampled

    @staticmethod
    def _pick_outcome(outcomes, rng):
        total = sum(o.get("weight", 1) for o in outcomes)
        roll = rng.randrange(total)
        for o in outcomes:
            roll -= o.get("weight", 1)
            if roll < 0:
                return o
        return outcomes[-1]

    @classmethod
    def instantiate(cls, ev, seq, player_name, alive_role_ids=None, rng=None,
                    context=None):
        """Build the service pending record (same shape as M1 templates;
        resolver consumes _effects/_outcome). All randomness is sampled
        HERE, once, per the pre-sampled policy. Event-level pre-effects are
        merged into every option (legacy applies them at offer time)."""
        rng = rng or random.Random()
        context = context or _NullContext()
        if ev.get("auto"):
            raise EventValidationError(
                f"{ev['id']}: auto events use instantiate_auto()")
        guard_event_adults(ev, context)
        person_ids = list(alive_role_ids or [])
        text = cls._render_text(ev["text"], player_name, context)
        sampled = cls._sample_offer_values(ev, rng, context)
        pre = ev.get("effects", {})
        pre_flat, pre_extra = ([], [])
        if pre:
            pre_flat, pre_extra = cls._resolve_effects(pre, rng, context,
                                                       sampled)
        options = []
        for c in ev["choices"]:
            # choice-level effects always apply; outcomes/branches overlay
            base = dict(c.get("effects", {}))
            bundle = {"effects": base,
                      "outcome_text": c.get("outcome_text", "")}
            if c.get("outcomes"):
                picked = cls._pick_outcome(c["outcomes"], rng)
                base.update(picked.get("effects", {}))
                bundle = {"effects": base,
                          "outcome_text": picked.get("outcome_text",
                                                      bundle["outcome_text"])}
            if c.get("branches"):
                br = c["branches"]
                sample = br.get("sample", {})
                x = context.field(sample.get("x")) \
                    if isinstance(sample.get("x"), str) \
                    else sample.get("x", 1)
                y = context.field(sample.get("y")) \
                    if isinstance(sample.get("y"), str) \
                    else sample.get("y", 1)
                draws = sample.get("draws", 1)
                hit = False
                for _ in range(draws):
                    if rng.uniform(0, y) < x:
                        hit = True
                        break
                branch = br["then"] if hit else br["else"]
                base.update(branch.get("effects", {}))
                bundle = {"effects": base,
                          "outcome_text": branch.get(
                              "outcome_text", bundle["outcome_text"])}
            # #4: options carry CHOICE effects only; event pre-effects are
            # sampled once at offer creation and served via the pending's
            # pre_effects (applied at offer time by the coordinator).
            fx, extra = cls._resolve_effects(
                bundle.get("effects", {}), rng, context, sampled)
            structural = cls._split_structural(bundle.get("effects", {}))
            # affordability projection: cost gates only (P6); the resolver
            # still enforces it authoritatively.
            enabled, reason = True, None
            if fx.get("money", 0) < 0 and context is not None \
                    and -fx["money"] > context.money():
                enabled = False
                reason = (f"this choice costs ${-fx['money']} and you have "
                          f"${context.money()}")
            options.append({
                "id": f"d_{seq}_{c['id']}",
                "label": c["label"],
                "known_effects": list(c.get("known_effects", [])),
                "enabled": enabled,
                "reason": reason,
                "inputs": c.get("inputs", []),
                "_outcome": bundle["outcome_text"],
                "_effects": fx,
                "_structural": structural or None,
                "_person_ids_extra": extra or None,
            })
        return {
            "id": f"d_{seq}",
            "kind": ev["id"],
            "event_id": ev["id"],
            "title": ev["title"],
            "text": text,
            "person_ids": person_ids,
            "sampled": sampled or None,
            "pre_effects": pre_flat or None,
            "_pre_person_ids_extra": pre_extra or None,
            "options": options,
        }

    @classmethod
    def instantiate3(cls, ev, seq, rng, context, prebound=None):
        """Build a v3 pending record (frozen event-schema-v3.md §6):
        roles are bound ONCE here to concrete ids and stored; resolve
        never rebinds. `prebound` lets an offer-creation path pin a role
        to a specific id it already chose (e.g. the dating app picked the
        target BEFORE scoring — the pending must bind THAT person, never
        re-pick). The projection is the FROZEN M2 pending_decision
        shape (title/text/options with known_effects, enabled+reason,
        free exit) plus additive v3 fields (schema_dialect, bindings,
        interaction, audience, policy_revision, _domain internals)."""
        rng = rng or random.Random()
        actor_id = _v3_person_id(context)
        if actor_id is None:
            raise EventValidationError(
                f"{ev['id']}: context exposes no player person_id")
        roles, _ = _v3_role_names(ev)
        bindings = {}
        person_ids = []
        prebound = prebound or {}
        for name, cfg in roles.items():
            if name in prebound:
                bound = prebound[name]
            else:
                select = cfg.get(
                    "select", "player" if name == "actor" else None)
                if select == "player":
                    bound = actor_id
                else:
                    bound = PREDICATES[cfg["predicate"]](actor_id, context)
                    if bound is not None and _v3_event_romantic(ev) and \
                            _v3_romance_bind_rejected(
                                bound, actor_id, context,
                                _v3_people(context)):
                        bound = None
                    if bound is None and not cfg.get("optional"):
                        raise EventValidationError(
                            f"{ev['id']}: required role {name!r} "
                            f"did not bind")
            bindings[name] = bound
            if cfg.get("kind", "person") == "person" and bound is not None:
                person_ids.append(bound)
        guard_event_adults(ev, context, {k: v for k, v in bindings.items()
                                       if k in roles and
                                       roles[k].get("kind", "person") == "person"})
        player_name = None
        if context is not None:
            player_name = context.person_name(actor_id)
        bound_ctx = _v3_render_context(context, bindings)
        text = cls._render_text(ev["text"], player_name or "I", bound_ctx)
        sampled = cls._sample_offer_values(ev, rng, bound_ctx)
        pre = ev.get("effects", {})
        pre_flat, pre_extra = ([], [])
        if pre:
            pre_flat, pre_extra = cls._resolve_effects(pre, rng, bound_ctx,
                                                       sampled)
        options = []
        for c in ev["choices"]:
            base = dict(c.get("effects", {}))
            bundle = {"effects": base,
                      "outcome_text": c.get("outcome_text", "")}
            if c.get("outcomes"):
                picked = cls._pick_outcome(c["outcomes"], rng)
                base.update(picked.get("effects", {}))
                bundle = {"effects": base,
                          "outcome_text": picked.get(
                              "outcome_text", bundle["outcome_text"])}
            fx, extra = cls._resolve_effects(
                bundle.get("effects", {}), rng, bound_ctx, sampled)
            domain = {k: v for k, v in bundle.get("effects", {}).items()
                      if k in V3_DOMAIN_EFFECTS}
            roy = domain.get("royalty")
            if isinstance(roy, dict) and "partner_role" in roy:
                # Serve-time keying to the bound partner; the applier
                # receives an ordinary arc_flag op (never re-picks).
                roy = {k: v for k, v in roy.items() if k != "partner_role"}
                roy["flag"] = royal_partner_flag(
                    roy["flag"],
                    bindings.get(domain["royalty"]["partner_role"]))
                domain["royalty"] = roy
            if isinstance(roy, dict) and roy.get("op") == "designate":
                # M12: bind the designate target ONCE at serve time.
                roy = royal_designate_value(roy, bindings)
                domain["royalty"] = roy
            structural = cls._split_structural(bundle.get("effects", {}))
            enabled, reason = True, None
            # AFFORDABILITY gate covers both the declared cost and a
            # negative money effect (either can be the price)...
            gate = 0
            charge = 0
            biz_cost = 0
            cost = c.get("cost") or {}
            if isinstance(cost.get("money"), int):
                if cost.get("account") == "business":
                    # Codex M10 #3: business expenses spend from the
                    # business account (A's debit_business at resolve);
                    # the household affordability/charge paths skip it
                    biz_cost = max(0, cost["money"])
                else:
                    charge = max(0, cost["money"])
            gate = charge
            if fx.get("money", 0) < 0:
                gate = max(gate, -fx["money"])
            if biz_cost:
                cash = _active_business_cash(context, actor_id)
                if cash is None:
                    enabled, reason = False, \
                        "you no longer run that business"
                elif biz_cost > cash:
                    enabled, reason = False, \
                        (f"the business account cannot cover "
                         f"${biz_cost:,} (it holds ${cash:,})")
            elif context is not None and gate > 0 and gate > context.money():
                enabled = False
                reason = (f"this choice costs ${gate:,} and you have "
                          f"${context.money():,}")
            # ...but the CHARGE is only the declared cost.money: a
            # negative money effect posts once through its own path
            # (Codex M8 #1: storing the gate as the charge double-
            # debits effect-only choices)
            fame_op = _v3_fame_op(c, rng)
            if fame_op and fame_op.get("op") == "gig" \
                    and context is not None:
                try:
                    from src.game.features import fame as _fame_mod
                    _env = _v3_env(context)
                    _person = _env.get("player")
                    if _person is not None and hasattr(
                            _fame_mod, "gig_eligibility"):
                        _g_ok, _g_reason = _fame_mod.gig_eligibility(
                            _env, _person, fame_op["gig_id"])
                        if not _g_ok:
                            enabled, reason = False, _g_reason
                except EventValidationError:
                    pass
            if "royalty" in domain and context is not None:
                # M12: serve-time gate shares A's eligibility and royal
                # state with resolve (fail closed, never silently enabled).
                from src.menus import rule_actions as _rule_actions
                _env = _v3_env(context)
                _ok, _why = _rule_actions.royalty_op_eligibility(
                    _env, _env.get("player"), domain["royalty"])
                if not _ok:
                    enabled, reason = False, _why
            options.append({
                "id": f"d_{seq}_{c['id']}",
                "label": cls._render_text(c["label"], player_name or "I", bound_ctx),
                "known_effects": list(c.get("known_effects", [])),
                "enabled": enabled,
                "reason": reason,
                "inputs": c.get("inputs", []),
                "_outcome": bundle["outcome_text"],
                "_effects": fx,
                "_domain": domain or None,
                "_structural": structural or None,
                "_person_ids_extra": extra or None,
                # the resolver charges the DECLARED cost only (Codex
                # M8 #1); effects post separately, exactly once
                "_cost": charge or None,
                "_biz_cost": biz_cost or None,
                "_rental_transition": c.get("rental_transition"),
                "_fame_op": fame_op,
            })
        return {
            "id": f"d_{seq}",
            "kind": ev["id"],
            "event_id": ev["id"],
            "title": ev["title"],
            "text": text,
            "person_ids": person_ids,
            "sampled": sampled or None,
            "pre_effects": pre_flat or None,
            "_pre_person_ids_extra": pre_extra or None,
            "options": options,
            # --- v3 additive fields (frozen contract §6) ---
            "schema_dialect": "v3",
            "bindings": bindings,
            "interaction": ev.get("interaction"),
            "audience": ev.get("audience"),
            "fact_id": ev.get("secret_fact"),
            "policy_revision": getattr(context, "policy_revision", None),
        }

    @staticmethod
    def _merge_effects(pre, choice):
        """Deep-merge choice effects over event pre-effects. Per-stat and
        money entries present in BOTH are combined as an ordered {"sum":
        [...]} so every consequence applies (a choice stats map must not
        replace the whole pre-effect map)."""
        merged = dict(pre)
        for key, value in choice.items():
            if key == "stats":
                stats = dict(merged.get("stats", {}))
                for sk, sv in value.items():
                    if sk in stats:
                        stats[sk] = {"sum": [stats[sk], sv]}
                    else:
                        stats[sk] = sv
                merged["stats"] = stats
            elif key == "money" and key in merged:
                merged["money"] = {"sum": [merged["money"], value]}
            elif key == "relationship" and key in merged \
                    and isinstance(merged[key], dict) \
                    and isinstance(value, dict):
                rel = dict(merged[key])
                if "delta" in rel and "delta" in value:
                    rel["delta"] = {"sum": [rel["delta"], value["delta"]]}
                    for k2, v2 in value.items():
                        rel.setdefault(k2, v2)
                    merged["relationship"] = rel
                else:
                    merged[key] = value
            else:
                merged[key] = value
        return merged

    @staticmethod
    def _render_text(template, player_name, context=None):
        """Resolve {name} and {person:role} refs (engine-resolved to
        canonical names via the context, including archived people).
        Never leak schema syntax to the player."""
        out = template.replace("{name}", player_name)
        if context is None:
            return out

        def sub(match):
            role = match.group(1)
            pids = context.role_person_ids(role)
            if pids:
                name = context.person_name(pids[0])
                if name:
                    return name
            return match.group(0)
        import re as _re
        prev = None
        while prev != out:
            prev = out
            out = _re.sub(r"\{person:(\w+)\}", sub, out)
        return out

    @classmethod
    def instantiate_auto(cls, ev, rng, context):
        """v2.1 auto event: no pending record. Samples the event-level
        effects/outcomes once and returns the resolved bundle for the
        coordinator to apply immediately and journal:
        {"event_id", "_effects" (flat), "_outcome", "terminal"}."""
        rng = rng or random.Random()
        context = context or _NullContext()
        if not ev.get("auto"):
            raise EventValidationError(
                f"{ev['id']}: not an auto event")
        guard_event_adults(ev, context)
        bundle = {"effects": dict(ev.get("effects", {})),
                  "outcome_text": ev.get("outcome_text", "")
                  or ev.get("text", "")}
        if ev.get("outcomes"):
            picked = cls._pick_outcome(ev["outcomes"], rng)
            bundle = {"effects": cls._merge_effects(
                          ev.get("effects", {}),
                          picked.get("effects", {})),
                      "outcome_text": picked.get("outcome_text")
                      or ev.get("text", ""),
                      "terminal": picked.get("terminal", False)}
        merged = bundle.get("effects", {})
        fx, extra = cls._resolve_effects(merged, rng, context)
        return {
            "event_id": ev["id"],
            "_effects": fx,
            "_structural": cls._split_structural(merged) or None,
            "_outcome": bundle.get("outcome_text", ""),
            "terminal": bool(bundle.get("terminal")),
            "_person_ids_extra": extra or None,
        }


def _v3_env(context):
    env = getattr(context, "_env", None)
    if env is None:
        raise EventValidationError(
            "v3 conditions need an envelope-backed context")
    return env


def _v3_validate_fame_ops(ev, choice):
    """M11: a choice may carry AT MOST ONE fame seam (the applier call
    A's frozen contract §3 defines). `scandal` starts one (severity
    1-3), `good_press` repairs reputation, `resolve_scandal` ends the
    active scandal, `deal` signs one sponsor deal (18+ flat, one per
    sponsor event), `gig` pays a music-track gig through the m11:gig
    seam. All are applied at resolve through A's appliers."""
    eid = "%s:%s" % (ev["id"], choice.get("id"))
    present = [k for k in ("scandal", "good_press", "resolve_scandal",
                           "deal", "gig")
               if choice.get(k) is not None]
    if len(present) > 1:
        raise EventValidationError(
            f"{eid}: at most one fame op per choice, got {present}")
    if not present:
        return
    op = present[0]
    data = choice[op]
    if op == "resolve_scandal":
        if data is not True:
            raise EventValidationError(
                f"{eid}: resolve_scandal must be true")
        return
    if not isinstance(data, dict):
        raise EventValidationError(f"{eid}: {op} must be an object")
    if op == "scandal":
        _require_str(data, "kind", eid)
        _require_str(data, "label", eid)
        sev = data.get("severity")
        if not isinstance(sev, int) or not 1 <= sev <= 3:
            raise EventValidationError(
                f"{eid}: scandal severity 1..3")
    elif op == "good_press":
        _require_str(data, "label", eid)
    elif op == "deal":
        _require_str(data, "sponsor_id", eid)
        _require_str(data, "label", eid)
        payout = data.get("payout")
        if not isinstance(payout, int) or payout <= 0:
            raise EventValidationError(
                f"{eid}: deal payout must be a positive int")
    elif op == "gig":
        from src.game.content import fame as fame_content
        if fame_content.gig(data.get("gig_id")) is None:
            raise EventValidationError(
                f"{eid}: unknown gig {data.get('gig_id')!r}")


def _require_str(row, key, where):
    if not isinstance(row.get(key), str) or not row[key]:
        raise EventValidationError("%s: missing %r" % (where, key))


def _v3_fame_op(choice, rng):
    """Serve-time: materialise the choice's fame op into the option's
    stored `_fame_op`. Gig pay is drawn inside the catalogue band NOW
    (stored in the pending — resolve never rolls)."""
    for key in ("scandal", "good_press", "resolve_scandal",
                "deal", "gig"):
        data = choice.get(key)
        if data is None:
            continue
        if key == "resolve_scandal":
            return {"op": "resolve_scandal"}
        if key == "gig":
            from src.game.content import fame as fame_content
            row = fame_content.gig(data["gig_id"])
            return {"op": "gig", "gig_id": row["gig_id"],
                    "label": row["label"],
                    "min_age": row.get("min_age", 18)}
        return {"op": key, **data}
    return None


def _active_business_cash(context, person_id):
    """Cash of the person's ACTIVE business, or None when they run
    none (Codex M10 #3: business-account costs gate on business cash,
    never on the household)."""
    env = getattr(context, "_env", None)
    if not isinstance(env, dict) or not person_id:
        return None
    for b in ((env.get("businesses") or {})
              .get("entries") or {}).values():
        if b.get("owner_id") == person_id \
                and b.get("status") == "active":
            try:
                return int(b.get("cash") or 0)
            except (TypeError, ValueError):
                return None
    return None


def _v3_bound_id(bindings, people, role):
    pid = (bindings or {}).get(role)
    return pid if pid in people else None


def _v3_pair_edge(graph, a_id, b_id, kind):
    for edge in graph.get(kind + "s", []):
        if set(edge.get("person_ids", [])) == {a_id, b_id}:
            return edge
    return None


def _v3_royal_leaf(kind, node, env, context, bindings, people, pid):
    """Read-only actor/role-scoped M12 condition leaves over A's seams.

    Never mutates env (never calls ensure_royalty) and fails closed
    (False) whenever royalty/A authority is absent — even for
    royal_designation state='none' or royal_exiled on non-members."""
    try:
        from src.game.features import royalty as engine
    except ImportError:
        return False
    role = node.get("role")
    target_pid = pid if role in (None, "actor") \
        else (bindings or {}).get(role)
    if not target_pid or not callable(getattr(engine, "membership", None)):
        return False
    mem = engine.membership(env, target_pid)
    st = env.get("royalty") or {}

    if kind == "royal_member":
        return mem is not None
    if kind == "royal_birthright":
        return mem is not None and bool(mem.get("birthright"))
    if kind == "royal_exiled":
        return mem is not None and bool(mem.get("exiled"))
    if kind == "royal_sovereign":
        return mem is not None and bool(mem.get("is_sovereign"))
    if kind == "royal_office":
        if mem is None:
            return False
        office = node.get("office")
        if office is None:
            return mem.get("office") in ("sovereign", "consort")
        return mem.get("office") == office
    if kind == "royal_approval_at_least":
        if mem is None:
            return False
        life = (st.get("lives") or {}).get(target_pid) or {}
        val = life.get("approval", getattr(engine, "APPROVAL_START", 50))
        return isinstance(val, int) and not isinstance(val, bool) \
            and val >= node["value"]
    if kind == "royal_regency":
        # True iff the target person is the reigning sovereign in a
        # kingdom under A's regency flag (not merely related to one).
        if mem is None or mem.get("office") != "sovereign":
            return False
        kid = mem.get("kingdom_id")
        kingdom = (st.get("kingdoms") or {}).get(kid) or {}
        return bool(kingdom.get("regency"))

    kingdom = None
    if mem is not None:
        kingdom = (st.get("kingdoms") or {}).get(mem.get("kingdom_id"))

    if kind == "royal_designation":
        # Pinned states: valid | stale | none (royalty absence -> False
        # for all three, including 'none'). Uses A's pure
        # effective_successor read to judge current eligibility just as
        # A's own projection does.
        if mem is None or not kingdom or not callable(
                getattr(engine, "effective_successor", None)):
            return False
        des = kingdom.get("designation")
        active = isinstance(des, dict) and des.get("person_id") is not None
        state = node["state"]
        if state == "none":
            return not active
        if not active:
            return False
        eff = engine.effective_successor(env, mem["kingdom_id"])
        valid = (eff.get("basis") == "designated"
                 and eff.get("person_id") == des.get("person_id"))
        return bool(valid) if state == "valid" else (not valid)
    if kind == "royal_is_designated_heir":
        if mem is None or not kingdom:
            return False
        des = kingdom.get("designation")
        return (isinstance(des, dict)
                and des.get("person_id") is not None
                and des.get("person_id") == target_pid)
    if kind == "royal_duty_available":
        p_obj = (people or {}).get(target_pid)
        if p_obj is None:
            pl = env.get("player")
            if pl is not None and getattr(pl, "person_id", None) == target_pid:
                p_obj = pl
        if p_obj is None or not callable(getattr(engine, "eligibility", None)):
            return False
        try:
            el = engine.eligibility(env, p_obj, "royal_duty",
                                    {"duty_id": node["duty_id"]})
        except ValueError:
            return False
        return bool(el.get("enabled"))
    if kind == "royal_arc_flag":
        # Fail closed for non-members before EITHER scope — otherwise
        # an absent flag defaults to False and satisfies value=False on
        # an ordinary non-royal life. Real members keep absent=False.
        if not mem:
            return False
        scope = node.get("scope", "life")
        if scope == "life":
            life = (st.get("lives") or {}).get(target_pid) or {}
            flags = life.get("arc_flags") or {}
        else:
            if not kingdom:
                return False
            flags = kingdom.get("arc_flags") or {}
        flag = node["flag"]
        if "partner_role" in node:
            partner_id = (bindings or {}).get(node["partner_role"])
            if not partner_id:
                return False
            flag = royal_partner_flag(flag, partner_id)
        return flags.get(flag, False) == node.get("value", True)
    return False


def _v3_node(node, context, bindings, people, pid):
    if not isinstance(node, dict):
        return False
    if "all" in node:
        return all(_v3_node(n, context, bindings, people, pid)
                   for n in node["all"])
    if "any" in node:
        return any(_v3_node(n, context, bindings, people, pid)
                   for n in node["any"])
    if "not" in node:
        return not _v3_node(node["not"], context, bindings, people, pid)
    kind = node.get("kind")
    env = _v3_env(context)
    graph = env["graph"]
    if kind in ROYAL_CONDITION_KINDS:
        return _v3_royal_leaf(kind, node, env, context, bindings, people, pid)

    if kind == "bound":
        return (bindings or {}).get(node.get("role")) is not None

    if kind == "world_state":
        # M13 (freeze 8): {"kind": "world_state", "in": [...]} — read
        # env["world"]["state"] through A's read-only probe; absent
        # world -> False; never writes, never draws RNG.
        try:
            from src.game.features.world import matches_state
        except ImportError:
            return False
        return matches_state(env, node.get("in") or ())

    if kind == "employed":
        # Base-kind parity for the v3 tree: the legacy requires clause
        # probes only the flat has_job flag, but M13's layoff content
        # must also see A's careers assignments — a person is employed
        # when EITHER job type is active.
        person = people.get(pid)
        if person is not None and getattr(person, "has_job", False):
            return True
        try:
            from src.game.features.careers import core as _careers_core
            return _careers_core.active_assignment(env, pid) is not None
        except Exception:
            return False

    if kind == "active_assignment":
        # M3 workplace events: gated by an ACTIVE named-career assignment
        # through A's frozen envelope accessor (read-only). Optional
        # role_id / role_ids narrows to specific roles.
        from src.game.features.careers import core as careers_core
        asn = careers_core.active_assignment(env, pid)
        if asn is None:
            return False
        want = node.get("role_ids", node.get("role_id"))
        if want is None:
            return True
        if isinstance(want, str):
            want = [want]
        return asn.get("role_id") in want

    if kind == "active_enrollment":
        # M3 study events: gated by an ACTIVE education enrollment
        # through B's frozen envelope accessor (read-only). Optional
        # program_id / program_ids narrows to specific programs.
        from src.game.features.education import core as education_core
        enr = education_core.active_enrollment(env, pid)
        if enr is None:
            return False
        want = node.get("program_ids", node.get("program_id"))
        if want is None:
            return True
        if isinstance(want, str):
            want = [want]
        return enr.get("program_id") in want

    if kind in ("social_kind", "min_closeness", "social_arc"):
        # M4 social gates: read-only probes of A's env["social_state"]
        # people records (player-centric: keyed by the OTHER person's
        # id). role_b defaults to the bound role, else the actor.
        st = env.get("social_state") or {}
        people = st.get("people") or {}
        role_b = node.get("role_b")
        b_id = (bindings or {}).get(role_b) if role_b else pid
        rec = people.get(b_id) or {}
        active = rec.get("status", "active") == "active"
        if kind == "social_kind":
            want = node.get("kinds", node.get("kind_names"))
            if isinstance(want, str):
                want = [want]
            return active and rec.get("kind") in (want or [])
        if kind == "min_closeness":
            floor = node.get("min", 0)
            if role_b:
                return active and (rec.get("closeness") or 0) >= floor
            return any(r.get("status", "active") == "active"
                       and (r.get("closeness") or 0) >= floor
                       for r in people.values())
        # social_arc: bullying arc stage; A's arcs store is authoritative
        # when landed, with the implicit "a live bully edge is targeted"
        # fallback for envelopes that only carry kind records
        arc = None
        try:
            from src.game.features.social import state as _social_state
            arc = _social_state.arc_stage(env, pid, b_id)
        except Exception:
            arc = None
        if arc is None:
            arc = rec.get("arc")
        if arc is None:
            arc = "targeted" if rec.get("kind") == "bully" else None
        if arc is None:
            return False
        want = node.get("stages", node.get("stage"))
        if isinstance(want, str):
            want = [want]
        return arc in (want or [])

    if kind == "in_circle":
        # M4 circle presence. A's circles hold the PEOPLE AROUND the
        # actor (never the actor's own id), so presence = a non-empty
        # circle — delegate to A's frozen group buckets (its docstring
        # names this leaf as the consumer). "clubs" stays local: club
        # membership DOES include the actor's id.
        st = env.get("social_state") or {}
        circle = node.get("circle")
        if circle == "clubs":
            clubs = (st.get("circles") or {}).get("clubs") or {}
            return any(pid in (c.get("member_ids") or [])
                       for c in clubs.values())
        try:
            from src.game.features.social import circles as circles_mod
            group = {"school": "classmates", "classmates": "classmates",
                     "work": "coworkers", "coworkers": "coworkers",
                     "friends": "friends"}.get(circle, circle)
            return bool(circles_mod.group_member_ids(env, group))
        except Exception:
            return False

    if kind == "popularity_band":
        st = env.get("social_state") or {}
        score = (st.get("popularity") or {}).get("score") or 0
        return node.get("lo", 0) <= score <= node.get("hi", 100)

    if kind == "in_club":
        st = env.get("social_state") or {}
        clubs = (st.get("circles") or {}).get("clubs") or {}
        want = node.get("club_ids", node.get("club_id"))
        if isinstance(want, str):
            want = [want]
        for cid in want or []:
            if pid in (clubs.get(cid) or {}).get("member_ids", []):
                return True
        return False

    if kind == "min_stat":
        person = people.get(pid) or {}
        value = getattr(person, node.get("stat"), None)
        if not isinstance(value, (int, float)):
            return False
        return value >= node.get("value", 0)

    if kind == "asset_state":
        # M5 money gates (read-only probe of A's env["assets"], whose
        # shape is frozen in M5/02-contracts-A.md; absent -> False).
        assets_env = env.get("assets")
        if not isinstance(assets_env, dict):
            return False
        want = node.get("state", "has_any")
        atype = node.get("asset_type")
        if atype == "home" or atype is None:
            homes = assets_env.get("homes") or {}
            if want in ("has_any", "owned"):
                if any(h.get("status") == "owned" for h in homes.values()):
                    return True
            if want in ("has_any", "renting"):
                if any(h.get("status") == "rented" or h.get("tenancy")
                       for h in homes.values()):
                    return True
        if atype == "car" or atype is None:
            cars = assets_env.get("cars") or {}
            policies = assets_env.get("policies") or {}
            if want in ("has_any", "owned"):
                if cars:
                    return True
            if want == "insured":
                insured_ids = {p.get("asset_id")
                               for p in policies.values()}
                if any(c.get("asset_id") in insured_ids
                       for c in cars.values()):
                    return True
        if atype == "possession" or atype is None:
            if want in ("has_any", "owned"):
                if assets_env.get("possessions"):
                    return True
        if atype == "loan" or atype is None:
            loans = assets_env.get("loans") or {}
            active = [l for l in loans.values()
                      if l.get("status") == "active"]
            if want in ("has_any", "owned"):
                if active:
                    return True
            if want == "in_arrears":
                if any(l.get("missed_years", 0) > 0 for l in active):
                    return True
        return False

    if kind == "project_done":
        # M6 completion-outcome gate (read-only probe of A's
        # env["projects"] plus C's served marking, M6 ruling 7; Codex
        # R2: completions and served markers are per LIFE — only the
        # acting player's completed records count, and the served list
        # is keyed by person_id). Absent -> False.
        projects_env = env.get("projects")
        if not isinstance(projects_env, dict):
            return False
        served_env = env.get("m6_outcomes_served")
        if isinstance(served_env, dict):
            served = served_env.get(pid) or []
        else:
            served = []
        cid = node.get("catalogue_id")
        for entry in (projects_env.get("entries") or {}).values():
            if entry.get("status") != "completed" \
                    or entry.get("catalogue_id") != cid:
                continue
            if entry.get("owner_id") not in (None, pid):
                continue
            ref = entry.get("outcome_ref") or ("prj_out_%s" % cid)
            if node.get("unserved", True) and ref in served:
                continue
            return True
        return False

    if kind == "residence":
        # M7: residence matches city/tier/abroad via A's accessor
        try:
            from src.game.features import places as places_mod
        except ImportError:
            return False
        try:
            return bool(places_mod.residence_matches(
                env, city_id=node.get("city_id"),
                tier=node.get("tier"), abroad=node.get("abroad")))
        except Exception:
            return False

    if kind == "has_licence":
        try:
            from src.game.features import places as places_mod
        except ImportError:
            return False
        # A's accessor: licence_stage(env, person, licence_id,
        # level=None) -> bool (level=None means "any stage past
        # none"; a level means stage == level exactly)
        want = node.get("level", node.get("stage"))
        person = people.get(pid)
        if person is None:
            return False
        try:
            return bool(places_mod.licence_stage(
                env, person, node.get("licence_id"), level=want))
        except Exception:
            return False

    if kind == "owns_pet":
        try:
            from src.game.features import places as places_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            if node.get("any_species") or not node.get("species"):
                return bool(places_mod.owns_pet(env, person,
                                                any_pet=True))
            # content gates on the species KIND (dog/cat/small/bird);
            # A's accessor compares catalogue species_ids, so the leaf
            # translates kind -> ids through C's catalogue
            from src.game.content import places as places_content
            ids = [sp["species_id"] for sp in
                   places_content.species()
                   if sp.get("species") == node.get("species")]
            return any(places_mod.owns_pet(env, person, species=sid)
                       for sid in ids)
        except Exception:
            return False

    if kind == "booked_holiday":
        # True while a holiday package booking is OPEN (C's
        # env["m7_trip"], written by cmd_book_holiday; cleared when
        # every events_while_away id is served). Holiday events must
        # never fire without a real trip (the $0 hard-lock blocker) —
        # and leftover trip events stay servable in later years until
        # the booking is done. Codex #7: the booking is owned by one
        # life — a successor never sees the predecessor's holiday.
        trip = env.get("m7_trip")
        if not isinstance(trip, dict):
            return False
        person = people.get(pid)
        owner = trip.get("owner_id")
        if owner is None:
            return True  # legacy owner-less record (wildcard)
        return person is not None \
            and owner == getattr(person, "person_id", None)

    if kind in ("money_at_least", "children_count_at_least",
                "age_at_least", "countries_lived_at_least"):
        # M8 ruling 8: delegate to A's read-only accessors; the leaf
        # vocabulary exists so C's goal check trees stay in the
        # frozen condition language even before A lands
        accessor = {"money_at_least": "money_at_least",
                    "children_count_at_least":
                        "children_count_at_least",
                    "age_at_least": "age_at_least",
                    "countries_lived_at_least":
                        "countries_lived_at_least"}[kind]
        try:
            from src.game.features import legacy as legacy_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        fn = getattr(legacy_mod, accessor, None)
        if fn is None:
            return False
        try:
            return bool(fn(env, person, node.get("value", 0)))
        except Exception:
            return False

    if kind == "life_completed":
        # M8 achievement gate: at least one completed-life record
        # exists in the SAVE (save-wide per ruling 12)
        records = env.get("life_records") or {}
        return bool(isinstance(records, dict)
                    and records.get("entries"))

    if kind in ("holiday_ever_booked", "friend_made",
                "homeowning_generations_at_least", "pet_inherited",
                "save_net_worth_at_least",
                "pets_remembered_count_at_least",
                "save_countries_lived_at_least"):
        # M8 ruling-8 extension (Amendment): save-wide achievement
        # probes delegate to A's read-only accessors, same pattern as
        # the ruling-8 goal gates; absent -> False
        try:
            from src.game.features import legacy as legacy_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        fn = getattr(legacy_mod, kind, None)
        if fn is None:
            return False
        try:
            return bool(fn(env, person, node.get("value", 0)))
        except Exception:
            return False

    if kind in ("justice_state", "has_record",
                "conviction_count_at_least"):
        try:
            from src.game.features import justice as justice_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            if kind == "justice_state":
                return bool(justice_mod.justice_state(
                    env, person, node.get("phase")))
            if kind == "has_record":
                return bool(justice_mod.has_record(env, person))
            return bool(justice_mod.conviction_count(
                env, person, node.get("value", 1)))
        except Exception:
            return False

    if kind in ("justice_state", "justice_custody", "has_record",
                "conviction_count_at_least",
                "completed_custodial_term"):
        # M9: delegate to A's read-only justice probes; absent ->
        # False. justice_state takes the FULL case-phase vocabulary
        # (pending probe when phase is absent); justice_custody takes
        # free/serving/paroled/released (Codex #5 reconciliation)
        try:
            from src.game.features import justice as justice_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            if kind == "justice_state":
                return justice_mod.justice_state(
                    env, person, phase=node.get("phase"))
            if kind == "justice_custody":
                return justice_mod.justice_custody(
                    env, person, state=node.get("state"))
            if kind == "has_record":
                return justice_mod.has_record(env, person)
            if kind == "completed_custodial_term":
                return justice_mod.completed_custodial_term(
                    env, person)
            return justice_mod.conviction_count(
                env, person, node.get("value", 1))
        except Exception:
            return False

    if kind in ("fame_level_at_least", "followers_at_least",
                "reputation_at_least", "has_active_scandal",
                "has_account", "deals_signed_at_least",
                "music_next_step_ready") and not (
            kind == "reputation_at_least"
            and any(k in node for k in ("observer", "role", "scope"))):
        # M11: delegate to A's read-only fame probes; absent ->
        # False. The knowledge-scoped reputation dialect (observer/
        # role/scope fields, M2.5 drama design) falls through to the
        # knowledge handler below — presence of those fields decides,
        # so fame cannot shadow scoped reputation (Codex BUG 2).
        try:
            from src.game.features import fame as fame_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            if kind == "has_active_scandal":
                return fame_mod.has_active_scandal(env, person)
            if kind == "has_account":
                return fame_mod.has_account(env, person,
                                            node.get("platform_id"))
            if kind == "music_next_step_ready":
                return fame_mod.next_step_ready(env, person)
            if kind == "fame_level_at_least":
                return fame_mod.fame_level_at_least(
                    env, person, node.get("value", 1))
            if kind == "followers_at_least":
                return fame_mod.followers_at_least(
                    env, person, node.get("value", 0))
            if kind == "reputation_at_least":
                return fame_mod.reputation_at_least(
                    env, person, node.get("value", 0))
            return fame_mod.deals_signed_at_least(
                env, person, node.get("value", 1))
        except Exception:
            return False

    if kind in ("owns_business", "holds_instrument", "lets_home",
                "business_profit_at_least", "portfolio_risk_at_least"):
        # M10: delegate to A's read-only business probes; absent ->
        # False
        try:
            from src.game.features import business as business_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            if kind == "owns_business":
                return business_mod.owns_business(
                    env, person, node.get("catalogue_id"))
            if kind == "holds_instrument":
                return business_mod.holds_instrument(
                    env, person, node.get("instrument_id"))
            if kind == "lets_home":
                return business_mod.lets_home(
                    env, person, node.get("asset_id"))
            if kind == "business_profit_at_least":
                return business_mod.business_profit_at_least(
                    env, person, node.get("value", 0))
            return business_mod.portfolio_risk(
                env, person) >= int(node.get("value", 0))
        except Exception:
            return False

    if kind == "rental_vacant":
        # Codex M10 #9: true when one of the person's owned homes is
        # advertised-but-not-let (vacated, awaiting a tenant). A has no
        # probe for this state; the record is on the M5 home itself.
        homes = ((env.get("assets") or {}).get("homes") or {})
        for home in homes.values():
            if home.get("owner_id") != pid \
                    or home.get("status") != "owned":
                continue
            rental = home.get("rental") or {}
            if rental.get("status") == "advertised":
                return True
        return False

    if kind == "has_pet_housing":
        try:
            from src.game.features import places as places_mod
        except ImportError:
            return False
        person = people.get(pid)
        if person is None:
            return False
        try:
            return bool(places_mod.has_pet_housing(env, person))
        except Exception:
            return False

    if kind in ("relationship_state", "union_state", "expectation"):
        a_id = _v3_bound_id(bindings, people, node.get("role_a", "actor"))
        b_id = _v3_bound_id(bindings, people, node.get("role_b"))
        if not a_id or not b_id:
            return False
        if kind == "relationship_state":
            edge = _v3_pair_edge(graph, a_id, b_id, "relationship")
            if not edge or edge.get("status") != "active":
                return False
            if node.get("kinds") and edge.get("kind") not in node["kinds"]:
                return False
            for metric in ("chemistry", "trust", "satisfaction"):
                if metric in node and \
                        float(edge.get(metric, 0)) < node[metric]:
                    return False
            return True
        if kind == "union_state":
            edge = _v3_pair_edge(graph, a_id, b_id, "union")
            if not edge:
                return False
            if node.get("status") and \
                    edge.get("status") not in node["status"]:
                return False
            if node.get("kinds") and edge.get("kind") not in node["kinds"]:
                return False
            return True
        # expectation: the pair's exclusivity agreement; absent agreement
        # defaults to exclusive (affairs = violating an exclusive one;
        # consensual plural is recorded explicitly, never inferred).
        edge = _v3_pair_edge(graph, a_id, b_id, "relationship")
        agreement = ((edge or {}).get("exclusivity") or {}).get(
            "agreement") or (edge or {}).get("expectation") or "exclusive"
        want = node.get("value", node.get("values"))
        if isinstance(want, list):
            return agreement in want
        return agreement == want

    if kind == "recognition_status":
        union_id = (bindings or {}).get(node.get("role", node.get("union_role")))
        for union in graph.get("unions", []):
            if union.get("union_id") == union_id:
                status = (union.get("recognition") or {}).get("status")
                want = node.get("status", node.get("values"))
                return status in want if isinstance(want, list) \
                    else status == want
        return False

    if kind == "kinship":
        from src.game.features.family_graph import graph as graph_mod
        a_id = _v3_bound_id(bindings, people, node.get("role_a", "actor"))
        b_id = _v3_bound_id(bindings, people, node.get("role_b"))
        if not a_id or not b_id:
            return False
        category = graph_mod.graph_relatedness(graph, a_id, b_id, people)[
            "category"]
        want = node.get("categories", node.get("category"))
        return category in want if isinstance(want, list) \
            else category == want

    if kind == "milestone":
        from src.game.features.parenting import core as parenting_core
        child_id = (bindings or {}).get(node.get("role"))
        if child_id is None:
            return False
        milestones = (env.get("parenting", {}).get("milestones", {})
                      .get(child_id, {}))
        return node.get("id") in milestones

    if kind in ("known_fact", "reputation_at_least"):
        from src.game.features.knowledge import core as knowledge
        observer = node.get("observer", "actor")
        observer_id = pid if observer == "actor" else \
            (bindings or {}).get(observer)
        if observer_id is None:
            return False
        # knowledge core normalizes the reserved 'player' observer itself
        if kind == "known_fact":
            for fact_id in knowledge.known_facts(env, observer_id):
                fact = knowledge.get_fact(env, fact_id)
                if node.get("fact_id") and \
                        fact_id != node["fact_id"]:
                    continue
                if node.get("fact_kind") and \
                        fact.get("kind") != node["fact_kind"]:
                    continue
                if not knowledge.knows(
                        env, observer_id, fact_id,
                        confidence_at_least=node.get("confidence", 0.0)):
                    continue
                return True
            return False
        target_id = (bindings or {}).get(node.get("role"))
        if target_id is None:
            return False
        scope = node.get("scope", "global")
        return knowledge.reputation_as_known(
            env, target_id, scope, observer_id) >= node.get("value", 0)

    # B's published policy predicates (frozen names, evaluator.py)
    if kind in ("tenet_stance", "faith_id", "jurisdiction_id",
                "attraction_band", "openness_band", "monogamy_band"):
        from src.game.features.family_graph.service_view import \
            ServicePolicyView
        from src.game.features.relationship_policy import evaluator as \
            policy_eval
        policy = ServicePolicyView(env)
        if kind == "jurisdiction_id":
            current = policy_eval.predicate_jurisdiction_id(policy)
            want = node.get("value", node.get("values"))
            return current in want if isinstance(want, list) \
                else current == want
        target_id = pid if node.get("role", "actor") == "actor" else \
            (bindings or {}).get(node.get("role"))
        if target_id is None:
            return False
        profile = policy.profile(target_id)
        if kind == "tenet_stance":
            stance = policy_eval.predicate_tenet_stance(
                policy.catalog, policy.overrides,
                profile.get("faith_id"), node.get("tenet_id"),
                profile.get("overrides") or None)
            want = node.get("stance", node.get("value"))
            return stance in want if isinstance(want, list) \
                else stance == want
        if kind == "faith_id":
            current = policy_eval.predicate_faith_id(profile)
            want = node.get("value", node.get("values"))
            return current in want if isinstance(want, list) \
                else current == want
        band_fn = {"attraction_band": policy_eval.predicate_attraction_band,
                   "openness_band": policy_eval.predicate_openness_band,
                   "monogamy_band":
                       policy_eval.predicate_monogamy_band}[kind]
        current = band_fn(profile)
        want = node.get("band", node.get("value"))
        return current in want if isinstance(want, list) \
            else current == want

    raise EventValidationError(
        f"unknown v3 condition kind {kind!r}")


def evaluate_v3_conditions(conditions, context, bindings=None, actor_id=None):
    """Evaluate one v3 condition tree (frozen event-schema-v3.md §2).
    Scalar bounds (min_age/max_age) compose with all/any/not trees of the
    frozen policy/graph/knowledge leaves. Used by the single dispatch
    path (sample_v3) and available for resolve-time validity checks."""
    conditions = conditions or {}
    bindings = bindings or {}
    people = _v3_people(context)
    pid = actor_id or bindings.get("actor") or _v3_person_id(context)
    person = people.get(pid)
    age = getattr(person, "age", 0)
    if not (conditions.get("min_age", 0) <= age <=
            conditions.get("max_age", 200)):
        return False
    tree = {k: v for k, v in conditions.items() if k not in (
        "min_age", "max_age", "once_per_lifetime", "requires", "chance_n")}
    if not tree:
        return True
    return _v3_node(tree, context, bindings, people, pid)


def _v3_event_romantic(ev):
    interaction = ev.get("interaction") or {}
    if interaction.get("romantic"):
        return True
    # repair_attempt is deliberately excluded: it can be non-romantic
    # (family estrangement repair), and kin may be its whole point.
    return interaction.get("kind") in (
        "flirt", "date", "propose_courtship", "propose_union",
        "propose_plural_union", "convert_request")


def _v3_close_kin(graph, a_id, b_id):
    """True when a and b are close family: parent/child, grandparent/
    grandchild, sibling, aunt/uncle/niece/nephew, first cousin — counted
    over ALL parentage roles (biological/adoptive/step/guardian/social),
    unlike graph_relatedness which is biological only."""
    if a_id == b_id:
        return True
    parentage = graph.get("parentage") or []

    def parents(pid):
        return {e["parent_id"] for e in parentage
                if e["child_id"] == pid}

    def ancestors(pid, depth):
        found = {}
        frontier = [(pid, 0)]
        while frontier:
            cur, d = frontier.pop()
            if d >= depth:
                continue
            for par in parents(cur):
                if par not in found:
                    found[par] = d + 1
                    frontier.append((par, d + 1))
        return found

    anc_a = ancestors(a_id, 2)
    anc_b = ancestors(b_id, 2)
    if b_id in anc_a or a_id in anc_b:
        return True
    # shared ancestor within two generations each way: sibling (2),
    # aunt/uncle/niece/nephew (3), first cousin (4)
    return any(anc_a[s] + anc_b[s] <= 4 for s in set(anc_a) & set(anc_b))


def _v3_romance_bind_rejected(bound_id, actor_id, context, people):
    """Auto-served romance must never bind close kin or a minor. Kinship
    is a modifier for choices the PLAYER makes (explicit dating/proposal
    actions, the editor) — romance-tagged events the game serves itself
    bind neither family nor minors."""
    if bound_id is None:
        return False
    person = people.get(bound_id)
    if person is not None and getattr(person, "age", 0) < 18:
        return True
    env = getattr(context, "_env", None)
    graph = env.get("graph") if isinstance(env, dict) else None
    if not isinstance(graph, dict) or not actor_id or bound_id == actor_id:
        return False
    return _v3_close_kin(graph, actor_id, bound_id)


def v3_bindable(ev, actor_id, context):
    """Probe every required role once against THIS envelope (read-only).
    Returns the bindings dict, or None when a required role cannot bind.
    The returned ids can prebind instantiate3 so the pending names the
    same people the selector validated — never a resolve-time re-pick."""
    roles, _ = _v3_role_names(ev)
    romantic = _v3_event_romantic(ev)
    people = _v3_people(context)
    bindings = {}
    for name, cfg in roles.items():
        select = cfg.get("select", "player" if name == "actor" else None)
        if select == "player":
            bound = actor_id
        else:
            fn = PREDICATES.get(cfg.get("predicate"))
            if fn is None:
                return None
            bound = fn(actor_id, context)
            if romantic and _v3_romance_bind_rejected(
                    bound, actor_id, context, people):
                bound = None
            if bound is None and not cfg.get("optional"):
                return None
        bindings[name] = bound
    return bindings


class _NullContext:
    """Minimal context for standalone loader use (tests)."""
    def alive_role(self, role):
        return False

    def has_illness(self, illness):
        return False

    def is_employed(self):
        return False

    def is_in_school(self):
        return False

    def stat(self, name):
        return 0

    def money(self):
        return 0

    def flag(self, name):
        return False

    def partner_status(self):
        return None

    def partner_relationship(self):
        return None

    def field(self, ref):
        return 0

    def person_name(self, person_id):
        dead = self._env.get("dead_ids", [])
        for p in self._service._walk_people(self._player):
            if p.person_id == person_id:
                return p.name
        for p in self._env.get("archive", []):
            if getattr(p, "person_id", None) == person_id:
                return p.name
        return None

    def role_person_ids(self, role):
        return []

    def random_person_id(self, parents_only=False, rng=None):
        return None


class GameContext:
    """Condition context over the service envelope (duck-typed for C)."""

    def __init__(self, env, service):
        self._env = env
        self._service = service
        self._player = env["player"]

    @property
    def people_by_id(self):
        by_id = {}
        for person in self._service._walk_people(self._player):
            by_id[person.person_id] = person
        for person in self._env.get("archive", []):
            if person.person_id not in by_id:
                by_id[person.person_id] = person
        return by_id

    def alive_role(self, role):
        from src.lifesim_lib.lifesim_lib import Gender
        dead = self._env.get("dead_ids", [])
        if role in ("mother", "father", "parents"):
            parents = [p for p in self._service._walk_people(self._player)
                       if type(p).__name__ == "Parent"
                       and p.person_id not in dead]
            if role == "parents":
                return bool(parents)
            want = Gender.Female if role == "mother" else Gender.Male
            return any(p.gender == want for p in parents)
        if role == "partner":
            p = self._player.partner
            return p is not None and p.person_id not in dead
        if role == "child":
            return any(c.person_id not in dead
                       for c in self._player.children)
        return False

    def has_illness(self, illness):
        return any(str(i) == illness for i in self._player.illnesses)

    def is_employed(self):
        return self._player.has_job

    def is_in_school(self):
        return self._player.is_in_school() or self._player.uv_years > 0

    def stat(self, name):
        return getattr(self._player, name, 0)

    def money(self):
        return self._player.money

    def flag(self, name):
        return bool(self._env.setdefault("flags", {}).get(name))

    def partner_status(self):
        p = self._player.partner
        return p.status if p is not None else None

    def partner_relationship(self):
        p = self._player.partner
        return p.relationship if p is not None else None

    def person_name(self, person_id):
        dead = self._env.get("dead_ids", [])
        for p in self._service._walk_people(self._player):
            if p.person_id == person_id:
                return p.name
        for p in self._env.get("archive", []):
            if getattr(p, "person_id", None) == person_id:
                return p.name
        return None

    def role_person_ids(self, role):
        dead = self._env.get("dead_ids", [])
        people = self._service._walk_people(self._player)
        if role in ("mother", "father"):
            from src.lifesim_lib.lifesim_lib import Gender
            want = Gender.Female if role == "mother" else Gender.Male
            return [p.person_id for p in people
                    if type(p).__name__ == "Parent"
                    and p.gender == want and p.person_id not in dead]
        if role == "partner":
            p = self._player.partner
            return [p.person_id] if p is not None \
                and p.person_id not in dead else []
        if role == "child":
            return [c.person_id for c in self._player.children
                    if c.person_id not in dead]
        if role == "all_parents":
            return [p.person_id for p in people
                    if type(p).__name__ == "Parent"
                    and p.person_id not in dead]
        return []

    def field(self, ref):
        """field_ref: player.<attr> | partner.<attr> (+ partner.compatibility
        = the one-draw compatibility check, 100 or 0); unknown -> 0."""
        if not isinstance(ref, str) or "." not in ref:
            return 0
        owner, attr = ref.split(".", 1)
        if owner == "partner" and attr == "compatibility":
            partner = self._player.partner
            if partner is None:
                return 0
            return 100 if partner.compatibility_check(self._player) else 0
        obj = self._player if owner == "player" else \
            getattr(self._player, "partner", None) if owner == "partner" \
            else None
        value = getattr(obj, attr, 0) if obj is not None else 0
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    def random_person_id(self, parents_only=False, rng=None):
        dead = self._env.get("dead_ids", [])
        people = [p for p in self._service._walk_people(self._player)
                  if p is not self._player and p.person_id not in dead]
        if parents_only:
            people = [p for p in people
                      if type(p).__name__ == "Parent"]
        if not people:
            return None
        if rng is not None:
            return people[rng.randrange(len(people))].person_id
        return people[0].person_id
