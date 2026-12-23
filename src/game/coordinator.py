"""Yearly turn coordinator (A-owned).

Runs the frozen phase order from docs/collab/M2/phase-map.md against the
transaction-local envelope. Phases implemented by C (src/menus/rule_actions.py)
dispatch there; A-owned phases run built-in minimal implementations that
preserve M1 behavior until C's extractions land. Money entries post through
the single ledger authority; events become journal entries; pending choices
and cursors persist at every boundary.
"""

import random as _random
from random import randint

from src.game.context import RuleContext
from src.game import rule_adapter

PHASE_ORDER = [
    "year_start", "relations_age", "player_stats", "mortality",
    "work_income", "education", "workplace_events",
    "social_events", "debt_service", "finance", "m10_pl",
    "m5_events",
    "projects", "m6_outcomes", "m7_events",
    "family_events",
    "parenting_events", "drama_events", "romance_events", "illness",
    "annual_events",
    "decision_offer", "year_close",
]

RULE_PHASES = ("work_income", "education", "debt_service",
               "family_events", "illness",
               "romance_events")  # served by rule_actions._PHASES


def _year_start(env, ctx, service, rng):
    from src.menus import rule_actions
    player = env["player"]
    # §World (M13): the ONE clock move. It happens here, at year_start,
    # and nowhere else; the occurrence is the year's turn_id (stamped
    # with the same formula rule_adapter uses) so a pending/resumed
    # year never advances the world twice. Undo restores via snapshot;
    # succession keeps the envelope.
    turn = env["turn"]
    turn.setdefault("turn_id", f"t_{env['revision'] + 1:06d}")
    from src.game.features.world import advance_year
    advance_year(env, turn["turn_id"])
    player.total_happiness += player.happiness
    rule_actions.increment_age(player)
    # legacy per-year reset (Player.age_up's reset_already_did): annual
    # action flags, date_options and witch_doctor_health — without this,
    # once-per-year actions and dating never become available again
    player.reset_already_did()
    env["year_actions"] = {"spend_time": []}
    # M2.5 weddings: wedding anniversaries (1/5/10...) journal once each
    from src.game.features.weddings import anniversary_check
    for entry in anniversary_check(env, service):
        service._journal(env, entry["kind"], entry["text"],
                         entry.get("person_ids", []))
    env["turn"]["snapshot"] = [
        r.person_id for r in player.relations
        if r.person_id not in env.get("dead_ids", [])]
    env["turn"]["year_start_happiness"] = player.happiness
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "relations_age", "item_cursor": 0},
            "finished_turn": False}


def _relations_age(env, ctx, service, rng):
    from src.menus import rule_actions
    player = env["player"]
    # snapshot walk only: newborns and late additions receive NO yearly
    # update; one primitive call per relation (no composite age_up, so
    # child schooling/income/social cannot double-run in family_events)
    snapshot = env["turn"].get("snapshot") or []
    strongest = None  # (abs_delta, relation, delta) — M3c cap: one line
    for relation in list(player.relations):
        if snapshot and relation.person_id not in snapshot:
            continue
        # §Journal flavour (M3 amendment 5): yearly parent-relationship
        # drift becomes a varied first-person line through C's frozen
        # selector machinery (passed pool + no-repeat recents window);
        # draws ONLY from the cosmetic stream and persists recents in
        # env, so it is undo-safe via the snapshot
        before_rel = getattr(relation, "relationship", None)
        parent = isinstance(relation, Parent)
        rule_actions.relation_year(relation, player.age, rng)
        if parent and before_rel is not None:
            delta = relation.relationship - before_rel
            if delta and (strongest is None
                          or abs(delta) > strongest[0]):
                strongest = (abs(delta), relation, delta)
    # M3c Amendment 5: at most ONE parent-drift flavour line per year —
    # the strongest notable change (|delta| >= 1; strict greater-than
    # keeps the earliest snapshot relation on ties, so the pick is
    # deterministic). The actual deltas still apply to every relation.
    if strongest is not None:
        _, relation, delta = strongest
        text = _relationship_drift_line(env, player, relation, delta)
        service._journal(
            env, "relationship", text,
            [relation.person_id], {"relationship": delta})
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "player_stats", "item_cursor": 0},
            "finished_turn": False}


def _relation_role(relation):
    """The real relation role for C's role-specific drift pools (R7)."""
    from src.people.classes.parent import Parent
    from src.people.classes.partner import Partner
    from src.people.classes.sibling import Sibling
    from src.people.classes.child import Child
    from src.lifesim_lib.lifesim_lib import Gender
    if isinstance(relation, Parent):
        return "father" if relation.gender == Gender.Male else "mother"
    if isinstance(relation, Partner):
        return "partner"
    if isinstance(relation, Sibling):
        return "sibling"
    if isinstance(relation, Child):
        return "child"
    return "sibling"  # unknown role -> C's generic fallback set, never None


def _relationship_drift_line(env, player, relation, delta):
    """R7: role-specific first-person drift line. The pool is C's
    relationship_flavour.lines_for(delta, role) (mother/father get their
    own lines; unknown roles use the generic set), drawn through C's
    frozen cosmetic selector. Recents are a PER-RELATION rolling
    three-pick window (the requested rolling three-year rule: a line may
    recur once three yearly picks have rolled past); they persist in
    env, so they are undo-safe via the snapshot. The plain sentence is
    kept only for pool exhaustion within the window."""
    from src.game.content.journal import relationship_flavour
    from src.game.content.journal.yearly_lines import pick_year_line
    from src.appearance import integration
    recents_all = env.setdefault("relationship_line_recents", {})
    if not isinstance(recents_all, dict):
        # legacy list shape from pre-R7 saves: start the per-relation map
        recents_all = {}
        env["relationship_line_recents"] = recents_all
    recents = recents_all.setdefault(relation.person_id, [])
    pool = relationship_flavour.lines_for(delta, _relation_role(relation))
    # The same sentence has a different ID in each age band. Exclude
    # every alias of recent text so a birthday cannot repeat it early.
    recent_texts = {line["text"] for line in pool
                    if line["id"] in recents}
    excluded = list(recents) + [line["id"] for line in pool
                                if line["text"] in recent_texts]
    picked = pick_year_line(player, None, excluded,
                            integration._APP_RNG,
                            pool=pool)
    if picked:
        line_id, text = picked
        recents.append(line_id)
        del recents[:-3]  # rolling three-year window per relation
        return text.format(name=relation.firstname)
    direction = "improved" if delta > 0 else "worsened"
    return f"My relationship with {relation.firstname} {direction}."


def _player_stats(env, ctx, service, rng):
    from src.menus import rule_actions
    player = env["player"]
    # C's extracted subrules — the single source for player drift and
    # existing-trait modifiers (age itself is year_start's increment_age)
    rule_actions.stat_drift(player, rng)
    rule_actions.apply_yearly_trait_effects(player, rng)
    player.change_karma(randint(-2, 2))  # legacy karma drift
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "work_income", "item_cursor": 0},
            "finished_turn": False}


def _mortality_phase(env, ctx, service, rng):
    """Phase 4 (legacy parity): relation deaths BEFORE income — the
    deceased are not paid. C's sample_relation_death turns each death into
    reason/inheritance/funeral; A performs the graph mutation (removal,
    partner/child clearing, archive). Multiple deaths in one year queue
    their funerals; the turn continues only when the queue is empty."""
    from src.menus import rule_actions
    player = env["player"]
    queue = env["turn"].setdefault("funeral_queue", [])
    pending = None
    for relation in list(player.relations):
        sudden = relation.age >= 6 and _random.randint(1, 1400) == 1
        if not (sudden or relation.death_check()):
            continue
        result = rule_actions.sample_relation_death(
            player, relation, rng, sudden=sudden)
        # A owns the graph mutation (legacy process_relation_death identity
        # semantics), preserving canonical person_id + history
        player.relations.remove(relation)
        env["dead_ids"].append(relation.person_id)
        if relation not in env["archive"]:
            env["archive"].append(relation)
        if type(relation).__name__ == "Partner":
            for c in player.children:
                if c.father is relation:
                    c.father = None
                elif c.mother is relation:
                    c.mother = None
            if player.partner is relation:
                player.partner = None
        elif type(relation).__name__ == "Child":
            if relation in player.children:
                player.children.remove(relation)
        from src.game.features.royalty import reconcile_membership
        from src.game.features.royalty.transition import (
            reconcile_crown_for_deceased)
        reconcile_membership(env, relation.person_id)
        reconcile_crown_for_deceased(env, relation.person_id)
        rule_adapter.post_money_entries(
            env, service, env["turn"]["turn_id"], player.age,
            result.get("money_entries"))
        rule_adapter.journal_events(env, result.get("events"))
        funeral = result.get("pending_decision")
        if funeral is not None:
            funeral["person_ids"] = [relation.person_id]
            queue.append(funeral)
    if queue:
        pending = queue.pop(0)
    result = {"events": [], "money_entries": [],
              "pending_decision": pending,
              "continuation": {"phase_id": "work_income", "item_cursor": 0},
              "finished_turn": False}
    if not queue:
        death = _player_death_check(env, ctx, service, rng)
        if death["finished_turn"]:
            return death
    return result


def _player_death_check(env, ctx, service, rng):
    player = env["player"]
    if player.death_check():
        env["status"] = "dead"
        env["dead_ids"].append(player.person_id)
        service.stamp_death_record(env)
        rule_adapter.journal_events(env, [{
            "kind": "death",
            "text": f"{player.name} passed away at the age of {player.age}.",
            "person_ids": [player.person_id],
            "changes": {},
        }])
        env["pending"] = None
        return {"events": [], "money_entries": [],
                "pending_decision": None,
                "continuation": {"phase_id": "year_close", "item_cursor": 0},
                "finished_turn": True}
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "decision_offer", "item_cursor": 0},
            "finished_turn": False}


def _decision_offer(env, ctx, service, rng):
    """M1-contextual decision_offer phase, served from event DATA FILES via
    the EventEngine (M2c content pipeline). Falls back to the legacy
    in-code templates only when no valid event files are installed."""
    from src.game import events as event_mod
    player = env["player"]
    parent_ids = [p.person_id for p in service._walk_people(player)
                  if isinstance(p, Parent)]
    seq = env["next_decision_num"]
    try:
        engine_events = event_mod.load_event_files()
    except (event_mod.EventValidationError, OSError, ValueError):
        engine_events = []
    if engine_events:
        engine = event_mod.EventEngine(engine_events)
        context = event_mod.GameContext(env, service)
        # BACKLOG fix (A-owned seam): the M1 template pool only runs when
        # the flavor sampler comes up empty, so the childhood new_friend
        # template starved in real play (0/5 lives). At age 5 the
        # guaranteed offer REPLACES event content for that year (the
        # resolve seam mints a real friend via social.mint_friend).
        if player.age == 5 and "new_friend" not in env["used_decisions"]:
            from src.game import decisions
            decisions.validate_templates()
            template = next(t for t in decisions.TEMPLATES
                            if t["id"] == "new_friend")
            env["next_decision_num"] += 1
            env["used_decisions"].append(template["id"])
            pending = decisions.instantiate(
                template, env["next_decision_num"] - 1,
                player.firstname,
                parent_ids if template["person_ids"] == "parents"
                else [])
            return {"events": [], "money_entries": [],
                    "pending_decision": pending,
                    "continuation": {"phase_id": "year_close",
                                     "item_cursor": 0},
                    "finished_turn": False}
        # independent legacy chances (chance_n) execute separately from
        # the flavor pool: roll once per year, serve one queued
        # occurrence per decision_offer invocation so unrelated flavor
        # content can never dilute 1/N rates (Codex #5)
        if not env["turn"]["done"].get("independent_rolled"):
            env["turn"]["independent_rolled"] = True
            passed = engine.sample_independent(
                rng, player.age, env["used_decisions"], context)
            if passed:
                env["turn"]["event_queue"] = [e["id"] for e in passed]
        queue = env["turn"].get("event_queue", [])
        while queue:
            # serve queued AUTO events immediately, in legacy order;
            # only a choice event interrupts the phase (and the phase
            # stays open while occurrences remain — Codex #5)
            queued = next(e for e in engine_events
                          if e["id"] == queue[0])
            if not queued.get("auto"):
                break
            queue.pop(0)
            if not queue:
                env["turn"].pop("event_queue", None)
            bundle = event_mod.EventEngine.instantiate_auto(
                queued, rng, context)
            text = bundle.get("_outcome") or queued.get("text") \
                or queued.get("title", "Something happened.")
            rule_adapter.apply_effects_bundle(
                env, service, player, bundle.get("_effects"),
                occurrence=f"{queued['id']}:auto",
                person_ids=bundle.get("_person_ids_extra") or [],
                journal_kind="death" if bundle["terminal"] else "event",
                outcome_text=text.format(name=player.firstname),
                audience=queued.get("audience") or "public")
            env["used_decisions"].append(queued["id"])
            if bundle["terminal"]:
                env["status"] = "dead"
                env["dead_ids"].append(player.person_id)
                service.stamp_death_record(env)
                env["pending"] = None
                return {"events": [], "money_entries": [],
                        "pending_decision": None,
                        "continuation": {"phase_id": "year_close",
                                         "item_cursor": 0},
                        "finished_turn": True}
        if queue:
            ev = next(e for e in engine_events
                      if e["id"] == queue[0])
            queue.pop(0)
            if not queue:
                env["turn"].pop("event_queue", None)
        else:
            ev = engine.sample_flavor(rng, player.age,
                                      env["used_decisions"], context)
        if ev is None:
            return {"events": [], "money_entries": [],
                    "pending_decision": None,
                    "continuation": {"phase_id": "year_close",
                                     "item_cursor": 0},
                    "finished_turn": False}
        env["next_decision_num"] += 1
        env["used_decisions"].append(ev["id"])
        if ev.get("auto"):
            # v2.1 automatic event: apply the sampled outcome immediately,
            # journal it, no pending (a 1/5000 lightning strike must never
            # 500 the age_up)
            bundle = event_mod.EventEngine.instantiate_auto(ev, rng,
                                                            context)
            text = bundle.get("_outcome") or ev.get("text") \
                or ev.get("title", "Something happened.")
            rule_adapter.apply_effects_bundle(
                env, service, player, bundle.get("_effects"),
                occurrence=f"{ev['id']}:auto",
                person_ids=bundle.get("_person_ids_extra") or [],
                journal_kind="death" if bundle["terminal"] else "event",
                outcome_text=text.format(name=player.firstname))
            if bundle["terminal"]:
                # A performs the actual death
                env["status"] = "dead"
                env["dead_ids"].append(player.person_id)
                service.stamp_death_record(env)
                env["pending"] = None
                return {"events": [], "money_entries": [],
                        "pending_decision": None,
                        "continuation": {"phase_id": "year_close",
                                         "item_cursor": 0},
                        "finished_turn": True}
            return {"events": [], "money_entries": [],
                    "pending_decision": None,
                    "continuation": {"phase_id": "year_close",
                                     "item_cursor": 0},
                    "finished_turn": False}
        needs_parents = any(
            c.get("kind") == "alive" and c.get("role") == "parents"
            for c in ev.get("conditions", {}).get("requires", []))
        pending = event_mod.EventEngine.instantiate(
            ev, seq, player.firstname,
            parent_ids if needs_parents else [],
            rng=rng, context=context)
        # event pre-effects apply ONCE at offer time (Codex #4): real
        # deltas journaled, marker persisted; C's resolver skips them
        # when the marker is present and re-applies only legacy pendings
        if pending.get("pre_effects"):
            rule_adapter.apply_effects_bundle(
                env, service, player, pending["pre_effects"],
                occurrence=f"{ev['id']}:pre",
                person_ids=pending.get("_pre_person_ids_extra") or [],
                journal_kind="event",
                outcome_text=pending["text"],
                audience=pending.get("audience") or "public",
                fact_id=pending.get("fact_id"))
            pending["pre_applied"] = True
        return {"events": [], "money_entries": [],
                "pending_decision": pending,
                "continuation": {"phase_id": "year_close",
                                 "item_cursor": 0},
                "finished_turn": False,
                # the phase is NOT complete while independent occurrences
                # remain queued: resume re-enters decision_offer instead
                # of skipping it as done
                "_keep_phase": bool(env["turn"].get("event_queue"))}
    # legacy fallback: in-code templates
    from src.game import decisions
    decisions.validate_templates()  # soft-lock invariant over all templates
    template = decisions.sample(
        _random, player.age, env["used_decisions"], parent_ids)
    if template is not None and not decisions.has_free_option(template):
        # never offer a decision with no always-available option
        template = None
    if template is None:
        return {"events": [], "money_entries": [],
                "pending_decision": None,
                "continuation": {"phase_id": "year_close", "item_cursor": 0},
                "finished_turn": False}
    env["next_decision_num"] += 1
    env["used_decisions"].append(template["id"])
    pending = decisions.instantiate(template, seq, player.firstname,
                                    parent_ids if template["person_ids"] == "parents" else [])
    return {"events": [], "money_entries": [], "pending_decision": pending,
            "continuation": {"phase_id": "year_close", "item_cursor": 0},
            "finished_turn": False}


def _m5_events_phase(env, ctx, service, rng):
    """C's M5 money-events phase (M5 Amendment 2): delegates to C's rule
    registration once it lands; a pass-through noop until then. The
    _keep_phase re-run resumes from the persisted cursor, so the
    delegation must live here, not in a captured lambda. C's phase is
    ctx-served (m5_events_phase(context, rng)), like romance_events."""
    from src.menus import rule_actions
    fn = getattr(rule_actions, "_PHASES", {}).get("m5_events")
    if fn is not None:
        return fn(ctx, rng)
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "projects",
                             "item_cursor": 0},
            "finished_turn": False}


def _m7_events_phase(env, ctx, service, rng):
    """C's M7 everyday-life events phase (FROZEN ruling 9): delegates
    to C's rule registration once it lands; a pass-through noop until
    then. C's phase is ctx-served, like m5_events/m6_outcomes."""
    from src.menus import rule_actions
    fn = getattr(rule_actions, "_PHASES", {}).get("m7_events")
    if fn is not None:
        return fn(ctx, rng)
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "family_events",
                             "item_cursor": 0},
            "finished_turn": False}


def _m6_outcomes_phase(env, ctx, service, rng):
    """C's outcome-serving phase (M6 C §4): delegates to C's rule
    registration once it lands; a pass-through noop until then so the
    frozen order holds in every intermediate state of the tree. C's
    phase is ctx-served (m6_outcomes_phase(context, rng))."""
    from src.menus import rule_actions
    fn = getattr(rule_actions, "_PHASES", {}).get("m6_outcomes")
    if fn is not None:
        return fn(ctx, rng)
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": {"phase_id": "family_events",
                             "item_cursor": 0},
            "finished_turn": False}


def _year_close(env, ctx, service, rng):
    return {"events": [], "money_entries": [], "pending_decision": None,
            "continuation": None, "finished_turn": True}


def _hook_legacy(env, service, rng):
    from src.game.features.legacy import evaluate as legacy_evaluate
    return legacy_evaluate.annual_hook(env, service, rng)


def _hook_justice(env, service, rng):
    from src.game.features.justice import sentence as justice_sentence
    return justice_sentence.annual_hook(env, service, rng)


def _hook_fame(env, service, rng):
    from src.game.features.fame import growth as fame_growth
    return fame_growth.annual_hook(env, service, rng)


# Ordered post-phase hooks (M8 legacy -> M9 justice -> M11 fame in the
# existing m7_events slot; NO phase reorder). Completion is persisted
# in env["turn"]["phase_hooks"][phase_id] so a hook that interrupts the
# year with a pending resumes the REMAINING hooks on the next pass
# instead of marking the whole phase done and skipping them for the year.
def _hook_royalty(env, service, rng):
    from src.game.features.royalty import yearly as royalty_yearly
    return royalty_yearly.annual_hook(env, service, rng)


_PHASE_HOOKS = {
    "m7_events": (
        ("legacy", _hook_legacy),
        ("justice", _hook_justice),
        ("fame", _hook_fame),
        ("royalty", _hook_royalty),
    ),
}


def _run_phase_hooks(env, service, rng, phase_id, state,
                     stop_on_pending=True):
    """Run the registered post-hooks for phase_id in frozen order,
    skipping any already recorded in state['done']. Each hook's events
    and money ride the one journal/ledger poster. When stop_on_pending
    is set (the phase body itself did not open a choice), returns False
    as soon as a hook opens a pending decision, leaving the remaining
    hooks for the post-resolve resume pass; True when every hook has
    completed."""
    for name, fn in _PHASE_HOOKS.get(phase_id, ()):
        if name in state["done"]:
            continue
        events, money = fn(env, service, rng)
        rule_adapter.post_money_entries(
            env, service, env["turn"]["turn_id"], env["player"].age,
            money)
        rule_adapter.journal_events(env, events)
        state["done"].append(name)
        if stop_on_pending and env.get("pending"):
            return False
    return True


_DEFAULT_IMPLS = {
    "year_start": _year_start,
    "relations_age": _relations_age,
    "player_stats": _player_stats,
    "mortality": _mortality_phase,
    "parenting_events": lambda env, ctx, service, rng: __import__(
        "src.game.features.parenting.engine", fromlist=["engine"]
    ).advance_parenting_phase(env, ctx, service, rng),
    # §M5 (02-contracts-A.md): the ONE new phase, after debt_service,
    # before family_events (frozen order; no existing phase moves)
    "finance": lambda env, ctx, service, rng: __import__(
        "src.game.features.assets.phase", fromlist=["phase"]
    ).run_finance_phase(env, ctx, service, rng),
    # §M10 (ruling 8): business P&L, market step, rentals, tax —
    # after finance, before m5_events
    "m10_pl": lambda env, ctx, service, rng: __import__(
        "src.game.features.business.pl", fromlist=["pl"]
    ).run_m10_pl_phase(env, ctx, service, rng),
    # §M5 Amendment 2: C's money-events phase after finance
    "m5_events": _m5_events_phase,
    # §M6 (02-contracts-A.md + ruling 9): after finance, before
    # family_events; C's outcome-serving phase wires directly after
    "projects": lambda env, ctx, service, rng: __import__(
        "src.game.features.projects.phase", fromlist=["phase"]
    ).run_projects_phase(env, ctx, service, rng),
    "m6_outcomes": _m6_outcomes_phase,
    "m7_events": _m7_events_phase,
    "drama_events": lambda env, ctx, service, rng: __import__(
        "src.game.features.knowledge.engine", fromlist=["engine"]
    ).advance_drama_phase(env, ctx, service, rng),
    "workplace_events": lambda env, ctx, service, rng: __import__(
        "src.game.features.workplace.engine", fromlist=["engine"]
    ).advance_workplace_phase(env, ctx, service, rng),
    "social_events": lambda env, ctx, service, rng: __import__(
        "src.game.features.social.events_route", fromlist=["events_route"]
    ).advance_social_events_phase(env, ctx, service, rng),
    "decision_offer": _decision_offer,
    "year_close": _year_close,
}

from src.people.classes.parent import Parent  # noqa: E402


def _noop_phase(next_phase):
    def run(env, ctx, service, rng):
        return {"events": [], "money_entries": [],
                "pending_decision": None,
                "continuation": {"phase_id": next_phase, "item_cursor": 0},
                "finished_turn": False}
    return run


_NOOP_NEXT = {
    "debt_service": "finance",
    "finance": "m10_pl",
    "m10_pl": "m5_events",
    "m5_events": "projects",
    "projects": "m6_outcomes",
    "m6_outcomes": "m7_events",
    # C serves m7_events through rule_actions._PHASES once its content
    # lands; until then this default passes through to family_events
    "m7_events": "family_events",
    "family_events": "illness",
    "drama_events": "illness",
    "workplace_events": "debt_service",
    "social_events": "debt_service",
    "illness": "annual_events",
    "annual_events": "decision_offer",
}


def run_turn(env, service, rng):
    """Run yearly phases from the persisted cursor until a pending choice,
    a finished turn, or death.

    Returns True only when the year RAN TO COMPLETION (every phase done,
    no pending choice): callers reset the turn in that case. Returns
    False when interrupted by a stored decision or a terminal outcome —
    the interrupted turn (id, done markers, snapshot, queues) stays
    untouched on the envelope so a later resolve can resume it. The
    funeral queue is served BEFORE continuing (resolve path). Loop-guarded.
    """
    from src.game.service import GameError
    ctx = RuleContext(env, service)
    turn = env["turn"]
    turn.setdefault("done", {})
    done = turn["done"]
    start = turn["cursor"]["phase_id"]
    idx = PHASE_ORDER.index(start) if start in PHASE_ORDER else 0
    year_start_happiness = turn.get("year_start_happiness")

    for _ in range(len(PHASE_ORDER) + 5):  # loop guard
        phase_id = PHASE_ORDER[idx]
        if phase_id in done:
            idx += 1
            if idx >= len(PHASE_ORDER):
                break
            continue
        phase_state = None
        if phase_id in _PHASE_HOOKS:
            phase_state = turn.setdefault("phase_hooks", {}).setdefault(
                phase_id, {"body": False, "done": [], "continuation": None})
        if phase_state is not None and phase_state["body"]:
            # Resuming after a post-phase hook interrupted the year:
            # the phase body already ran once — only its remaining
            # hooks run now, never the body a second time.
            result = {
                "events": [], "money_entries": [], "pending_decision": None,
                "continuation": phase_state["continuation"] or {
                    "phase_id": PHASE_ORDER[idx + 1], "item_cursor": 0},
                "finished_turn": False}
        elif phase_id in RULE_PHASES:
            from src.menus import rule_actions
            born_before = None
            pregnant_before = False
            if phase_id == "family_events":
                # R8: snapshot children so a birth in this phase consumes
                # its recorded conception in the SAME transaction
                born_before = {c.person_id for c in
                               env["player"].children}
                # W2: snapshot pregnancy flags so a pregnancy that ends
                # here WITHOUT a birth (miscarriage) retires its draw
                _pl = env["player"]
                pregnant_before = bool(_pl.is_pregnant) or bool(
                    getattr(_pl.partner, "is_pregnant", False)
                    if _pl.partner is not None else False)
            result = rule_actions.advance_phase(
                ctx, phase_id, rng, turn["turn_id"],
                year_start_happiness=year_start_happiness)
            if born_before is not None:
                from src.game.features.parenting import core as \
                    parenting_core
                newborn_seen = False
                from src.game.features.family_graph.graph import (
                    ensure_child_parentage)
                from src.game.features.royalty import reconcile_membership
                for child in env["player"].children:
                    if child.person_id not in born_before:
                        newborn_seen = True
                        ensure_child_parentage(env, child,
                                               turn=turn["turn_id"])
                        parenting_core.apply_birth_conception(env, child)
                        reconcile_membership(env, child.person_id)
                if pregnant_before and not newborn_seen:
                    _pl = env["player"]
                    still_pregnant = bool(_pl.is_pregnant) or bool(
                        getattr(_pl.partner, "is_pregnant", False)
                        if _pl.partner is not None else False)
                    if not still_pregnant:
                        # the pregnancy ended without a birth: retire the
                        # recorded draw and its active binding
                        parenting_core.terminate_active_conception(env)
        else:
            impl = _DEFAULT_IMPLS.get(phase_id) or _noop_phase(
                _NOOP_NEXT.get(phase_id, "year_close"))
            result = impl(env, ctx, service, rng)
        if phase_state is not None and not phase_state["body"]:
            phase_state["body"] = True
            phase_state["continuation"] = result.get("continuation")
        rule_adapter.post_money_entries(
            env, service, turn["turn_id"], env["player"].age,
            result.get("money_entries"))
        rule_adapter.journal_events(env, result.get("events"))
        if phase_id == "work_income":
            # M3 annual hook registry (A-owned, frozen order): runs after
            # work_income is journaled and BEFORE education. Careers
            # tenure accrues first; C's job-practice skill gain reads the
            # active role declared by careers data. No hook posts money —
            # M2 work_income legs stay the only wage payer.
            from src.game.features.careers import core as careers_core
            from src.game.features.skills import training as skills_training
            careers_core.annual_hook(env, service, rng)
            skills_training.annual_hook(env, rng, service)
        if phase_id == "relations_age":
            # M4 social yearly hook (A-owned, frozen slot after
            # relations_age): closeness drift, kind fall-out, popularity
            # recompute, invite expiry, circle reconciliation. No phase
            # reorder — one registry line.
            from src.game.features.social import drift as social_drift
            social_drift.annual_hook(env, service, rng)
            # M12: clear under-18 sovereign regency ONCE at age 18 (no
            # office re-award, no second allowance)
            from src.game.features.royalty.transition import (
                clear_regency_on_adulthood)
            clear_regency_on_adulthood(env, service)
        if phase_id == "education":
            # §Education (M3): B's annual progress hook runs after the
            # legacy education phase result is journaled (frozen order:
            # work_income < careers/skills < education < education hook).
            # Tuition/fee legs return through the same one poster; the
            # hook never posts wage legs.
            from src.game.features.education import core as education_core
            edu_result = education_core.annual_hook(env, service, rng)
            rule_adapter.post_money_entries(
                env, service, turn["turn_id"], env["player"].age,
                edu_result.get("money_entries"))
            rule_adapter.journal_events(env, edu_result.get("events"))
        if phase_state is not None:
            if result.get("pending_decision"):
                # The phase body itself served a choice: run the year's
                # post-hooks now (historical order / RNG stability)
                # before the stored pending pauses the turn.
                _run_phase_hooks(env, service, rng, phase_id, phase_state,
                                 stop_on_pending=False)
            elif not _run_phase_hooks(env, service, rng, phase_id,
                                      phase_state):
                # A post-phase hook opened the pending. Keep the cursor
                # on THIS phase with the body marked done so the resume
                # runs only the remaining hooks (never skip them or
                # re-run the body); apply_cursor_update is bypassed so
                # the hook's pending is not cleared by result's None.
                env["turn"]["cursor"] = {"phase_id": phase_id,
                                         "item_cursor": 0}
                env["turn"]["interrupted"] = True
                pending_out = env["pending"]
                if "id" not in pending_out:
                    pending_out["id"] = f"d_{env['next_decision_num']}"
                    env["next_decision_num"] += 1
                return False
        finished = rule_adapter.apply_cursor_update(env, result)
        from src.game.features.knowledge.core import pending_visible
        if env.get("pending") and not pending_visible(env, env["pending"]):
            # Never ask the player to choose a private NPC outcome.
            env["pending"] = None
        if env.get("pending") and "id" not in env["pending"]:
            env["pending"]["id"] = f"d_{env['next_decision_num']}"
            env["next_decision_num"] += 1
        if env.get("pending"):
            # phase interrupted by a choice: keep the ENTIRE turn (id,
            # done markers, snapshot, queues) and remember where to
            # resume; the resolve path continues from here
            if result.get("_keep_phase"):
                # phase incomplete (queued occurrences remain): resume
                # re-enters THIS phase, not the continuation
                env["turn"]["cursor"] = {"phase_id": phase_id,
                                         "item_cursor": 0}
                if phase_state is not None:
                    turn["phase_hooks"].pop(phase_id, None)
            else:
                env["turn"]["cursor"] = result.get("continuation") or {
                    "phase_id": PHASE_ORDER[idx + 1], "item_cursor": 0}
            env["turn"]["interrupted"] = True
            if not result.get("_keep_phase"):
                done[phase_id] = True
            return False
        done[phase_id] = True
        if phase_state is not None:
            turn["phase_hooks"].pop(phase_id, None)
        idx += 1
        if finished or idx >= len(PHASE_ORDER):
            break
    return not env.get("pending") and env["status"] != "dead"
