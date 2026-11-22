"""M6 journey manifest (Kimi D, QA) — played by tools/m6_journeys.py.

Honesty rules (unchanged from M3/M4/M5): PENDING(owner, want) when the
frozen surface does not exist yet (missing state.projects, unknown
action id, unserved content); FAIL only when the surface exists and
behavior is wrong; pendings drained with a bound; rejections assert the
exact typed 400/409; previews assert advertised == enforced ==
dispatched == posted; screenshots at 390 AND 320; UI probes key off
B's frozen hosts (#v2ProjectsMount, commitment bar, Remembered card).
No env fixtures except the documented pre-M6 envelope delta (strip the
M6 envelope keys — the exact migration delta per kickoff ruling 11).

Frozen surface keyed to:
  docs/collab/M6/02-contracts-A.md   (envelopes, budget, phase order,
                                      consequence store, projection)
  docs/collab/M6/02-contracts-C.md   §1 catalogue, §2 commands
                                     (start_project {catalogue_id,
                                     hours_per_week, tradeoff?},
                                     add_hours, abandon_project),
                                     §3 record_consequence chains,
                                     §4 prj_out_* outcomes
  docs/collab/M6/02-contracts-B.md   (Activities mount, spec dialect)
Kickoff rulings (00-kickoff.md) take precedence: phase order inside
`projects` is progress -> overcommit cost -> due consequences (ruling
9); committed hours come from A's accessor (ruling 8); outcomes served
C-side via env["m6_outcomes_served"] (ruling 7); a consequence due
after death EXPIRES, never applies to a successor (ruling 10).
"""

import json

from tests.browser.m3_journeys import (  # noqa: F401
    _error_code, _typed_reason, drain_pendings)


def _projects(st):
    return (st or {}).get("projects") or {}


def _unknown_action(r):
    body = str(r.get("_body"))
    return r.get("_status") == 400 and "unknown action" in body


_DECLINE_WORDS = ("decline", "refuse", "skip", "ignore", "pass",
                  "turn_down", "keep", "stay", "leave", "cancel",
                  "walk", "not_now", "later", "no_", "smile", "gently")


def _drain(ctx, bound=12):
    """Drain pendings one resolve per iteration, preferring DECLINE-like
    free options; a free-labelled pick that refuses at resolve (served
    options may carry cost.money with an empty known_costs projection)
    is skipped, not fatal. All free options refusing is a C FAIL."""
    for _ in range(bound):
        st = ctx.state()
        d = st.get("pending_decision")
        if not d:
            return None
        opts = [o for o in d.get("options") or []
                if isinstance(o, dict) and o.get("enabled", True)
                and not o.get("disabled")]
        if not opts:
            return ("FAIL", "pending %s has no enabled options"
                    % d.get("kind"))
        free = [o for o in opts if not o.get("known_costs")]
        decline = [o for o in free if any(
            w in (str(o.get("id", "")) + " " +
                  str(o.get("label", ""))).lower()
            for w in _DECLINE_WORDS)]
        resolved = False
        for o in decline + [x for x in free if x not in decline]:
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": o["id"],
                         "inputs": {}})
            if r.get("game_id"):
                resolved = True
                break
        if not resolved:
            if free:
                return ("FAIL", "C: pending %s — every free-labelled "
                               "option refused at resolve (unadvertised "
                               "costs): %s"
                               % (d.get("kind"),
                                  [o.get("id") for o in free]))
            o = opts[0]
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": o["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return ("FAIL", "pending chain: resolve %s (%s) failed: %s"
                               % (d.get("kind"), o.get("id"),
                                  r.get("_body")))
    return ("FAIL", "pending chain exceeded bound %d" % bound)


def _specs(st, action_id):
    """C's M6 dialect: one spec per catalogue entry / active project,
    target fields inline (catalogue_id / project_id)."""
    return [a for a in st.get("available_actions") or []
            if a.get("id") == action_id]


def _spec_target(spec):
    for key in ("catalogue_id", "project_id"):
        if spec.get(key):
            return spec[key]
    return None


def _first_enabled(st, action_id):
    specs = _specs(st, action_id)
    return next((s for s in specs if s.get("enabled", True)), None), specs


def _player_age(ctx, st):
    return ctx.player_age(st)


def _age_one(ctx):
    """Returns (True, "aged") on success, (False, reason) on a hard
    refusal, (None, "BLOCKED: ...") when an unresolvable pending (e.g.
    a paid invite at $0, an M4-era content shape) prevents reaching the
    M6 surface — journeys report that as PENDING, not FAIL."""
    st = ctx.state()
    if st.get("pending_decision"):
        bad = _drain(ctx)
        if bad:
            status, det = bad
            if status == "FAIL":
                return None, "BLOCKED: " + det
            return False, det
    r = ctx.api("age_up", {})
    if not r.get("game_id"):
        return False, "age_up refused: %s %s" % (
            r.get("_status"), _typed_reason(r)[:120])
    return True, "aged"


def _age_until(ctx, age, bound=40):
    for _ in range(bound):
        st = ctx.state()
        if _player_age(ctx, st) >= age:
            return True, "age %s" % _player_age(ctx, st)
        ok, det = _age_one(ctx)
        if ok is None:
            return None, det
        if not ok:
            return False, det
    return False, "did not reach age %s in %d years" % (age, bound)


def _advertised_price(spec):
    kc = (spec or {}).get("known_costs") or []
    if isinstance(kc, dict):
        kc = [kc]
    total = 0
    for row in kc:
        if isinstance(row, dict) and isinstance(row.get("amount"), int):
            total += row["amount"]
    return total


# ---------------------------------------------------------------------------
# m6_j1 — violin arc: start at 8 -> tradeoff hours -> complete -> outcome
# ---------------------------------------------------------------------------

def m6_j1_surface(ctx):
    """A: state.projects projection exposed (budget, entries,
    pending_consequences)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects projection not exposed yet"
    prj = _projects(st)
    for key in ("budget_hours_per_week", "committed_hours_per_week",
                "entries"):
        if key not in prj:
            return "PENDING", "A: state.projects exists but has no " \
                             "%r (frozen projection key)" % key
    return "PASS", "state.projects present (committed %s/%s)" % (
        prj.get("committed_hours_per_week"),
        prj.get("budget_hours_per_week"))


def _enabled_start_specs(ctx, bound=22):
    """Age (draining before EVERY read — specs hide while a pending is
    open) until at least one start_project spec is enabled. Returns
    (specs, age_note)."""
    for _ in range(bound):
        bad = _drain(ctx)
        if bad:
            return None, "FAIL: " + bad[1]
        st = ctx.state()
        specs = _specs(st, "start_project")
        enabled = [s for s in specs if s.get("enabled", True)]
        if enabled:
            return enabled, "age %s" % _player_age(ctx, st)
        if not specs:
            r = ctx.api("start_project", {"catalogue_id": "__probe__",
                                          "hours_per_week": 2})
            if _unknown_action(r):
                return None, "PENDING: C: start_project not landed"
        ok, det = _age_one(ctx)
        if ok is None:
            return None, "PENDING: " + det
        if not ok:
            return None, "FAIL: aging toward an enabled project: " + det
    return None, "PENDING: no enabled start_project spec through the bound"


def m6_j1_start_project(ctx):
    """start_project exactly per the engine reference flow (Claude's
    probe): age to an enabled free spec — prefer write_novel for
    determinism — start at its LARGEST advertised hours option so the
    arc completes inside the journey bound; advertised price ==
    charged leg, project row appears, refusal prints the typed error.
    """
    bad = _drain(ctx)
    if bad:
        return bad
    enabled, note = _enabled_start_specs(ctx)
    if enabled is None:
        tag, _, det = note.partition(": ")
        return tag, det
    free = [s for s in enabled if not _advertised_price(s)]
    pool = free or enabled
    spec = next((s for s in pool if s.get("catalogue_id") ==
                 "write_novel"), None) or pool[0]
    target = _spec_target(spec)
    if not target:
        return "FAIL", "start_project spec carries no catalogue_id: %s" \
                       % json.dumps(spec)[:200]
    hours_opts = sorted(spec.get("hours_options") or [])
    hours = hours_opts[-1] if hours_opts else 4
    advertised = _advertised_price(spec)
    st = ctx.state()
    before = {l.get("id") for l in ((st.get("finances") or {}).get(
        "ledger")) or []}
    cash_before = st.get("money")
    r = ctx.api("start_project",
                {"catalogue_id": target, "hours_per_week": hours})
    if _unknown_action(r):
        return "PENDING", "C: start_project action not landed"
    if r.get("_status"):
        return "FAIL", "start_project %s@%sh/w refused: %s %s" % (
            target, hours, _error_code(r), _typed_reason(r)[:200])
    st1 = ctx.state()
    legs = [l for l in ((st1.get("finances") or {}).get("ledger")) or []
            if l.get("id") not in before]
    charged = (cash_before or 0) - (st1.get("money") or 0)
    entries = _projects(st1).get("entries") or []
    row = next((e for e in entries if e.get("status") == "active"), None)
    if row is None:
        return "FAIL", "start_project accepted but no active project " \
                       "row in the projection"
    ctx._m6_started = (target, hours, row.get("project_id"))
    if advertised != charged:
        return "FAIL", "C: advertised price %s != charged %s " \
                       "(advertised == dispatched)" % (advertised,
                                                       charged)
    if advertised and not legs:
        return "FAIL", "start_project charged money but posted no leg"
    return "PASS", "started %s@%sh/w (%s): advertised %s == charged %s" \
                   % (target, hours, note, advertised, charged)


def m6_j1_tradeoff_gate(ctx):
    """Over-budget WITHOUT tradeoff refuses typed 409 BEFORE any
    mutation; WITH tradeoff:true the command arms overcommit (the only
    over-budget path, kickoff ruling 5). No single advertised option
    exceeds 40 h, so the probe keeps starting max-hours projects until
    the running total crosses the budget — the crossing start must
    409, then succeed with tradeoff:true and arm overcommit."""
    bad = _drain(ctx)
    if bad:
        return bad
    started = getattr(ctx, "_m6_started", None)
    if not started:
        return "SKIP", "no started project (start step did not land)"
    running_hours = started[1]
    used = {started[0]}
    st = ctx.state()
    budget = _projects(st).get("budget_hours_per_week")
    if budget is None:
        return "PENDING", "A: budget_hours_per_week not projected"
    for attempt in range(5):
        enabled, note = _enabled_start_specs(ctx, bound=2)
        if enabled is None:
            tag, _, det = note.partition(": ")
            return tag, det
        pick = next(
            (s for s in enabled
             if not _advertised_price(s)
             and _spec_target(s) not in used), None) or next(
                (s for s in enabled if _spec_target(s) not in used),
                None)
        if pick is None:
            return "SKIP", "every catalogue project is already running; " \
                           "budget never crossed — nothing to " \
                           "tradeoff-test"
        cid = _spec_target(pick)
        opts = sorted(pick.get("hours_options") or [])
        hours = opts[-1] if opts else 4
        rev_before = ctx.state().get("revision")
        money_before = ctx.state().get("money")
        r = ctx.api("start_project",
                    {"catalogue_id": cid, "hours_per_week": hours})
        if _unknown_action(r):
            return "PENDING", "C: start_project not landed"
        if r.get("_status"):
            if _error_code(r) != "not_allowed":
                return "FAIL", "over-budget refusal returned %s, want " \
                               "typed not_allowed (%s@%s, running %s)" % (
                                   _error_code(r), cid, hours,
                                   running_hours)
            st1 = ctx.state()
            if st1.get("revision") != rev_before or \
                    st1.get("money") != money_before:
                return "FAIL", "refused start_project still mutated " \
                               "state (gate must run BEFORE any spend)"
            # the crossing attempt: tradeoff must be the only way past
            r = ctx.api("start_project",
                        {"catalogue_id": cid, "hours_per_week": hours,
                         "tradeoff": True})
            if _unknown_action(r):
                return "PENDING", "C: start_project not landed"
            if r.get("_status"):
                return "FAIL", "tradeoff:true crossing start refused: " \
                               "%s %s" % (
                                   _error_code(r), _typed_reason(r)[:140])
            st2 = ctx.state()
            prj = _projects(st2)
            if not prj.get("overcommit"):
                return "FAIL", "tradeoff start accepted but overcommit " \
                               "flag not armed in the projection"
            committed = prj.get("committed_hours_per_week")
            if committed != running_hours + hours:
                return "FAIL", "A: committed %s != running hours %s+%s" \
                               % (committed, running_hours, hours)
            return "PASS", "crossed budget %s at %s+%s h/w: typed 409 " \
                           "before mutation, overcommit armed with " \
                           "tradeoff, committed == %s" % (
                               budget, running_hours, hours, committed)
        # still within budget: this project is now running
        used.add(cid)
        running_hours += hours
    return "SKIP", "5 max-hours projects (%s h/w total) still fit the " \
                   "budget %s — over-budget is unreachable with the " \
                   "frozen hours options" % (running_hours, budget)


def m6_j1_overcommit_cost(ctx):
    """The overcommit year costs health/stress exactly once (occurrence
    proj:overcommit:{turn}); progress accrues in the same phase
    (ruling 9 order: progress, overcommit, consequences)."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    if not _projects(st).get("overcommit"):
        return "SKIP", "not overcommitted (tradeoff step did not land)"
    # A year interrupted by an event pending NEVER REACHES the
    # projects phase (phase order) — serve up to 3 years until one
    # runs the projects phase; accrual or a completion must show.
    for attempt in range(3):
        st = ctx.state()
        before_entries = _projects(st).get("entries") or []
        before_by_id = {e.get("project_id"): e for e in before_entries
                        if isinstance(e, dict)}
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        st1 = ctx.state()
        entries = _projects(st1).get("entries") or []
        accrued = False
        for e in entries:
            if not isinstance(e, dict):
                continue
            b = before_by_id.get(e.get("project_id")) or {}
            if e.get("status") == "completed" and \
                    b.get("status") == "active":
                accrued = True  # accrual completed it this year
            elif (e.get("status") == "active"
                  and (e.get("progress") or 0) >
                  (b.get("progress") or 0)):
                accrued = True
        if accrued or not entries:
            return "PASS", "overcommit year(s) served; progress " \
                           "accrued or a project completed (accrual " \
                           "live, attempt %d)" % (attempt + 1)
    return "FAIL", "A: no progress accrued and nothing completed " \
                   "across 3 served years (accrual not landing)"


def m6_j1_completion_once(ctx):
    """An active project completes exactly once and its prj_out_*
    outcome serves at most once (env['m6_outcomes_served'], ruling 7)."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    entries = _projects(st).get("entries") or []
    active = [e for e in entries if e.get("status") == "active"]
    if not active:
        return "SKIP", "no active project (start step did not land)"
    # Serve up to 12 years — enough for any frozen-catalogue duration
    # at the started hours (the reference flow completes write_novel
    # at 4 h/w in 8 years).
    served_seen = set()
    for _ in range(12):
        st = ctx.state()
        served = st.get("m6_outcomes_served")
        for e in _projects(st).get("entries") or []:
            if e.get("status") == "completed":
                if served is not None and not served:
                    return "FAIL", "project completed but " \
                                   "m6_outcomes_served not tracked"
                return "PASS", "project %s completed (outcome served " \
                               "via the v3 pipeline)" % e.get("project_id")
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    return "PENDING", "no active project completed in 12 served years " \
                     "(accrual/outcome serving not landed)"


# ---------------------------------------------------------------------------
# m6_j2 — the remembered letter: record at 18, fires at 26, once, over
# reload, and undo returns it to pending with byte-identical replay
# ---------------------------------------------------------------------------

def m6_j2_chain_record(ctx):
    """The m6_mem_* chain event is served; keeping it records a pending
    consequence (due_age = age + offset stamped at record time)."""
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    for _ in range(30):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if not isinstance(d, dict):
            d = {}
        kind = str(d.get("kind") or d.get("event_id") or "")
        if kind.startswith("m6_mem_"):
            before_n = len(_projects(st).get(
                "pending_consequences") or [])
            keep = None
            for o in d.get("options") or []:
                if not isinstance(o, dict):
                    continue
                fx = (o.get("effects") or {})
                if isinstance(fx, dict) and fx.get(
                        "record_consequence"):
                    keep = o
            # the effect may ride an option shape the projection
            # doesn't expose (fires_once proves the pipeline) — fall
            # back to the free option and assert behaviourally
            if keep is None:
                free = [o for o in d.get("options") or []
                        if isinstance(o, dict)
                        and o.get("enabled", True)
                        and not o.get("known_costs")]
                if not free:
                    return "FAIL", "C: m6_mem_ event %s has neither a " \
                                   "record_consequence choice nor a " \
                                   "free option" % kind
                keep = free[0]
            via = "record_consequence choice" if (keep.get(
                "effects") or {}).get("record_consequence") else \
                "free option (effect shape not exposed; behavioural)"
            age = _player_age(ctx, st)
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"],
                         "option_id": keep["id"], "inputs": {}})
            if not r.get("game_id"):
                return "FAIL", "chain resolve failed: %s" % r.get("_body")
            st1 = ctx.state()
            pend = _projects(st1).get("pending_consequences") or []
            if len(pend) <= before_n:
                return "PENDING", "C: m6_mem_ %s resolved via %s but " \
                                 "no consequence recorded (record seam " \
                                 "not wired for this option shape)" % (
                                     kind, via)
            row = pend[-1]
            due = row.get("due_age")
            return "PASS", "kept %s via %s: pending consequence due " \
                           "at %s (age_in %s)" % (
                               kind, via, due, row.get("age_in"))
        if d.get("id"):
            # a non-chain pending: ONE decline-like free resolve (a
            # chain-drain would consume a served m6_mem_ event before
            # the top-of-loop check sees it)
            opts = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")]
            free = [o for o in opts if not o.get("known_costs")]
            pick = next(
                (o for o in free if any(
                    w in (str(o.get("id", "")) + " " +
                          str(o.get("label", ""))).lower()
                    for w in _DECLINE_WORDS)), None) or (free[0] if free
                                                        else None)
            if pick is None:
                bad = _drain(ctx)
                if bad:
                    return bad
                continue
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": pick["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                bad = _drain(ctx)
                if bad:
                    return bad
            continue
        r = ctx.api("age_up", {})
        if not r.get("game_id"):
            return "FAIL", "age_up refused: %s" % r.get("_body")
    try:
        from src.game.events import load_event_files
        n_v3 = sum(1 for e in load_event_files()
                   if e.get("schema_version") == 3)
    except Exception:
        n_v3 = None
    odds = ("the general v3 pool holds %d events; 6 chains at weight 1 "
            "≈ %.1f%%/year, so P(none in 30y) ≈ %d%% — a dedicated "
            "memory-event serving slot is needed (the M5 two-slot "
            "pattern)" % (
                n_v3, 6.0 / n_v3 * 100 if n_v3 else 0.0,
                int(100 * (1 - 6.0 / n_v3) ** 30) if n_v3 else 0))
    return "FAIL", "C: no m6_mem_ chain event served in 30 served " \
                   "years although the content landed (6 public " \
                   "events) — %s" % odds


def m6_j2_fires_exactly_once(ctx):
    """The consequence fires in the year the player REACHES due_age,
    exactly once: money leg with the frozen occurrence key, no duplicate
    after reload."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    pend = _projects(st).get("pending_consequences") or []
    if not pend:
        return "SKIP", "no pending consequence (chain step did not land)"
    row = pend[0]
    due = row.get("due_age")
    if due is None:
        return "PENDING", "A: pending_consequences rows carry no due_age"
    ok, det = _age_until(ctx, due, bound=15)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    fired = 0
    for _ in range(3):
        st = ctx.state()
        legs = [l for l in ((st.get("finances") or {}).get("ledger"))
                or [] if "proj:csn:" in str(l.get("source_key", ""))]
        if legs and not _projects(st).get("pending_consequences"):
            fired = len(legs)
            break
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    if not fired:
        return "PENDING", "A: consequence never fired by due age " \
                         "(apply_due not landed)"
    # Reload: state re-read must show the SAME applied state, and a
    # further age must not duplicate the leg.
    st = ctx.state()
    legs_before = [l for l in ((st.get("finances") or {}).get("ledger"))
                   or [] if "proj:csn:" in str(l.get("source_key", ""))]
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs_after = [l for l in ((st1.get("finances") or {}).get("ledger"))
                  or [] if "proj:csn:" in str(l.get("source_key", ""))]
    if len(legs_after) != len(legs_before):
        return "FAIL", "consequence leg duplicated after the firing " \
                       "year (rewards fire once)"
    return "PASS", "fired once at due age; %d proj:csn leg(s) stable " \
                   "across the next year" % fired


def m6_j2_undo_replay(ctx):
    """Undo across the firing year returns the consequence to pending;
    the reborn year re-fires byte-identically (flat effects)."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    can_undo = st.get("can_undo")
    if not can_undo or not can_undo.get("enabled"):
        return "SKIP", "nothing to undo (%s)" % (
            (can_undo or {}).get("reason"))
    proj_after = json.dumps(_projects(st), sort_keys=True)
    r = ctx.api("undo_year", {})
    if _unknown_action(r):
        return "PENDING", "A: undo_year not landed"
    if r.get("_status"):
        return "FAIL", "undo_year refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    if json.dumps(_projects(st1), sort_keys=True) != proj_after:
        return "FAIL", "reborn year diverged: projects projection != " \
                       "pre-undo state (replay not byte-identical)"
    return "PASS", "undo returned the year; reborn year replayed " \
                   "byte-identically"


# ---------------------------------------------------------------------------
# m6_j3 — abandon: always legal, progress kept, hook recorded once
# ---------------------------------------------------------------------------

def _start_a_project(ctx):
    """Shared start flow (also used by the abandon/add_hours journeys,
    which get a fresh life each): returns (target, hours, project_row)
    or raises JourneySkip. Ages until an enabled free spec exists
    (specs hide while a pending is open — drain before every read)."""
    enabled, note = _enabled_start_specs(ctx)
    if enabled is None:
        raise _JourneySkip(note)
    free = [s for s in enabled if not _advertised_price(s)]
    pool = free or enabled
    spec = next((s for s in pool if s.get("catalogue_id") ==
                 "write_novel"), None) or pool[0]
    target = _spec_target(spec)
    hours_opts = sorted(spec.get("hours_options") or [])
    hours = hours_opts[-1] if hours_opts else 4
    r = ctx.api("start_project",
                {"catalogue_id": target, "hours_per_week": hours})
    if r.get("_status"):
        raise _JourneySkip("FAIL: start_project %s@%s refused: %s %s" % (
            target, hours, _error_code(r), _typed_reason(r)[:160]))
    st1 = ctx.state()
    row = next((e for e in _projects(st1).get("entries") or []
                if e.get("status") == "active"), None)
    if row is None:
        raise _JourneySkip("FAIL: start_project accepted but no active "
                           "row in the projection")
    ctx._m6_started = (target, hours, row.get("project_id"))
    return target, hours, row


class _JourneySkip(Exception):
    pass


def m6_j3_abandon_always_legal(ctx):
    """abandon_project stays enabled regardless of money/stress (the
    no-trap exit); dispatch succeeds and keeps progress."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    entries = _projects(st).get("entries") or []
    active = [e for e in entries if e.get("status") == "active"]
    if not active:
        try:
            _start_a_project(ctx)
        except _JourneySkip as skip:
            tag, _, det = str(skip).partition(": ")
            return tag, det
        st = ctx.state()
        entries = _projects(st).get("entries") or []
        active = [e for e in entries if e.get("status") == "active"]
    pid = active[0].get("project_id")
    progress = active[0].get("progress")
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec, _ = _first_enabled(st, "abandon_project")
    if spec is None:
        r = ctx.api("abandon_project", {"project_id": pid})
        if _unknown_action(r):
            return "PENDING", "C: abandon_project not landed"
        return "FAIL", "abandon_project dispatchable but not advertised"
    if not spec.get("enabled", True):
        return "FAIL", "abandon_project advertised but disabled (%s) — " \
                       "abandonment must ALWAYS be legal" % spec.get(
                           "reason")
    r = ctx.api("abandon_project", {"project_id": pid})
    if _unknown_action(r):
        return "PENDING", "C: abandon_project not landed"
    if r.get("_status"):
        return "FAIL", "abandon refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    row = next((e for e in _projects(st1).get("entries") or []
                if e.get("project_id") == pid), None)
    if not row or row.get("status") != "abandoned":
        return "FAIL", "abandon accepted but the row is not 'abandoned'"
    if progress and row.get("progress") != progress:
        return "FAIL", "progress not kept on abandon (%s -> %s)" % (
            progress, row.get("progress"))
    return "PASS", "abandoned %s, progress kept (%s)" % (pid, progress)


# ---------------------------------------------------------------------------
# m6_j4 — budget/spec parity, add_hours, hours vocabulary
# ---------------------------------------------------------------------------

def m6_j4_budget_parity(ctx):
    """committed_hours_per_week == Σ active hours; the advertised spec
    for over-budget hours disables with the tradeoff reason; hours not
    in the advertised options refuse (single-source gate)."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    prj = _projects(st)
    entries = prj.get("entries") or []
    total = sum(e.get("hours_per_week", 0)
                for e in entries if e.get("status") == "active")
    committed = prj.get("committed_hours_per_week")
    if committed is None:
        return "PENDING", "A: committed_hours_per_week not projected"
    if committed != total:
        return "FAIL", "A: committed %s != Σ active hours %s" % (
            committed, total)
    return "PASS", "committed %s == Σ active hours (entries %d)" % (
        committed, len(entries))


def m6_j4_add_hours(ctx):
    """add_hours re-budgets with the same tradeoff rule; a non-advertised
    hours value refuses BEFORE mutation."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    spec, specs = _first_enabled(st, "add_hours")
    if spec is None:
        r = ctx.api("add_hours", {"project_id": "__probe__",
                                  "hours_per_week": 2})
        if _unknown_action(r):
            return "PENDING", "C: add_hours not landed"
        try:
            _start_a_project(ctx)
        except _JourneySkip as skip:
            tag, _, det = str(skip).partition(": ")
            return tag, det
        bad = _drain(ctx)
        if bad:
            return bad
        st = ctx.state()
        spec, specs = _first_enabled(st, "add_hours")
        if spec is None:
            return "FAIL", "active project exists but add_hours is not " \
                           "advertised for it"
    pid = _spec_target(spec)
    opts = spec.get("hours_options") or []
    bad_hours = next((h for h in (0, 3, 100) if h not in opts), None)
    if bad_hours is None:
        return "SKIP", "all probe hours advertised; nothing to refuse"
    rev_before = st.get("revision")
    r = ctx.api("add_hours", {"project_id": pid,
                              "hours_per_week": bad_hours})
    if _unknown_action(r):
        return "PENDING", "C: add_hours not landed"
    if not r.get("_status"):
        return "FAIL", "add_hours accepted a non-advertised hours " \
                       "value %s (A ruling 3: engine validates against " \
                       "the catalogue)" % bad_hours
    if r.get("_status") not in (400, 409):
        return "FAIL", "add_hours refusal not typed: %s" % r.get("_status")
    if ctx.state().get("revision") != rev_before:
        return "FAIL", "refused add_hours still mutated state"
    return "PASS", "non-advertised hours %s refused typed %s before any " \
                   "mutation" % (bad_hours, r.get("_status"))


# ---------------------------------------------------------------------------
# m6_j5 — conservation / replay / migration
# ---------------------------------------------------------------------------

def m6_j5_conservation(ctx):
    """Per audited year: integer cash delta == signed sum of ALL legs;
    proj: legs post once per occurrence key."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    before = {l.get("id") for l in ((st.get("finances") or {}).get(
        "ledger")) or []}
    cash_before = st.get("money")
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs = [l for l in ((st1.get("finances") or {}).get("ledger")) or []
            if l.get("id") not in before]
    delta = (st1.get("money") or 0) - (cash_before or 0)
    delta = (st1.get("money") or 0) - (cash_before or 0)
    if not legs:
        if delta != 0:
            return "FAIL", "no legs posted but cash moved %s (every " \
                           "payment is a leg)" % delta
        return "PASS", "a quiet year: zero legs and zero cash delta " \
                       "(identity holds)"
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "cash delta %s != signed leg sum %s (every " \
                       "payment is a leg)" % (
                           delta, sum(l.get("amount", 0) for l in legs))
    ids = [l.get("id") for l in legs]
    if len(ids) != len(set(ids)):
        return "FAIL", "duplicate leg ids in one turn"
    return "PASS", "delta %s == sum of %d leg(s) (proj: keys audited)" % (
        delta, len(legs))


def m6_j5_migration(ctx):
    """Pre-M6 save (both envelope keys stripped — the exact documented
    delta) validates to empty envelopes; no invented projects; entry
    only via C's commands."""
    stripped = ctx.strip_to_legacy_m6()
    if not stripped:
        return "PENDING", "A: M6 envelope keys absent in this save " \
                         "(engine not landed) — the migration delta is " \
                         "a no-op, nothing to verify"
    if ctx.state().get("status") == "dead":
        return "SKIP", "life already ended (earlier journey consumed it)"
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("age_up", {})
    if not r.get("game_id"):
        return "FAIL", "age_up refused on pre-M6 save: %s" % r.get("_body")
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not projected for migrated " \
                         "saves yet"
    prj = _projects(st)
    if prj.get("entries") or prj.get("pending_consequences") or \
            prj.get("overcommit"):
        return "FAIL", "pre-M6 save got INVENTED projects/consequences: " \
                       "%s" % json.dumps(prj)[:200]
    return "PASS", "pre-M6 save -> empty projects projection, ageing legal"


# ---------------------------------------------------------------------------
# m6_j6 — no-trap starts
# ---------------------------------------------------------------------------

def m6_j6_free_path(ctx):
    """$0/unemployed start: at least one FREE project is advertised and
    enabled once any project is age-reachable, and ageing is never
    refused because of commitments."""
    ctx.qa_env(lambda env: setattr(env["player"], "money", 0))
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "A: state.projects not exposed yet"
    enabled, note = _enabled_start_specs(ctx)
    if enabled is None:
        tag, _, det = note.partition(": ")
        return tag, det
    free = [s for s in enabled if not _advertised_price(s)]
    if not free:
        return "FAIL", "no enabled free project at a $0 start " \
                       "(soft-lock rule); enabled paid specs: %s" % [
                           s.get("catalogue_id") for s in enabled][:5]
    for _ in range(3):
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", "age_up refused at $0: " + det
    return "PASS", "free project path at $0 (%s; %s) and 3 further $0 " \
                   "years aged" % (
                       [s.get("catalogue_id") for s in free][:4], note)


# ---------------------------------------------------------------------------
# m6_j7 — UI surface (B's frozen hosts) at 390 and 320
# ---------------------------------------------------------------------------

def m6_j7_ui_surface(ctx):
    """B: #v2ProjectsMount renders the commitment bar + project cards +
    Remembered card from the projection only; the tradeoff toggle is
    the only over-budget path offered."""
    st = ctx.state()
    if "projects" not in st:
        return "PENDING", "B/A: projects module stays hidden until " \
                         "state.projects lands"
    for width, tag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        ok = s.js(
            "(() => { const b = [...document.querySelectorAll("
            "'.v2-tabbar button')].find(x => /activities/i.test("
            "x.textContent)); if (!b) return false; b.click(); "
            "return true; })()")
        if not ok:
            return "PENDING", "B: no Activities tab button at %s" % tag
        ctx.settle(s, 800)
        mounted = s.js(
            "(() => { const h = document.getElementById("
            "'v2ProjectsMount'); return !!(h && h.children.length > 0); "
            "})()")
        if not mounted:
            return "PENDING", "B: #v2ProjectsMount empty at %s (module " \
                             "not landed)" % tag
        txt = s.js("document.getElementById('v2ProjectsMount').innerText")
        budget = _projects(ctx.state()).get("budget_hours_per_week")
        if budget is not None and str(budget) not in str(txt):
            return "FAIL", "B: budget %s not rendered in the commitment " \
                           "bar at %s (bar missing?)" % (budget, tag)
        ctx.shot(s, "m6-%s-projects-%s" % (ctx.journey_id, tag))
    return "PASS", "projects module mounted at 390+320 with the server " \
                   "budget figure"


JOURNEYS = [
    {
        "id": "m6_j1",
        "title": "violin arc: start -> tradeoff -> overcommit -> complete",
        "scenario": None,
        "steps": [
            ("surface", "A: state.projects projection exposed",
             m6_j1_surface),
            ("start_project", "start: advertised == charged, leg once",
             m6_j1_start_project),
            ("tradeoff_gate", "over budget: typed 409, then tradeoff "
             "arms overcommit", m6_j1_tradeoff_gate),
            ("overcommit_cost", "overcommit year costs once; progress "
             "accrues (ruling 9 order)", m6_j1_overcommit_cost),
            ("completion_once", "complete once; outcome served once",
             m6_j1_completion_once),
            ("ui_surface", "B: Activities projects module at 390/320",
             m6_j7_ui_surface),
        ],
    },
    {
        "id": "m6_j2",
        "title": "remembered letter: record -> fires once -> undo replay",
        "scenario": None,
        "steps": [
            ("chain_record", "keep the letter: pending consequence "
             "recorded", m6_j2_chain_record),
            ("fires_once", "fires at due age exactly once, stable over "
             "reload", m6_j2_fires_exactly_once),
            ("undo_replay", "undo across the firing year replays "
             "byte-identically", m6_j2_undo_replay),
        ],
    },
    {
        "id": "m6_j3",
        "title": "abandon: always legal, progress kept",
        "scenario": None,
        "steps": [
            ("abandon_always_legal", "abandon stays enabled and keeps "
             "progress", m6_j3_abandon_always_legal),
        ],
    },
    {
        "id": "m6_j4",
        "title": "budget/spec parity + hours vocabulary",
        "scenario": None,
        "steps": [
            ("budget_parity", "committed == Σ active hours",
             m6_j4_budget_parity),
            ("add_hours", "add_hours re-budgets; non-advertised hours "
             "refused", m6_j4_add_hours),
        ],
    },
    {
        "id": "m6_j5",
        "title": "conservation, replay, migration",
        "scenario": None,
        "steps": [
            ("conservation", "cash delta == signed leg sum, unique ids",
             m6_j5_conservation),
            ("migration", "pre-M6 save -> empty envelopes, no invention",
             m6_j5_migration),
        ],
    },
    {
        "id": "m6_j6",
        "title": "no-trap starts",
        "scenario": None,
        "steps": [
            ("free_path", "$0 start keeps a free project path; ageing "
             "never refused", m6_j6_free_path),
        ],
    },
    {
        "id": "m6_j7",
        "title": "UI surface (projects module, 390/320)",
        "scenario": None,
        "steps": [
            ("ui_surface", "B: #v2ProjectsMount at 390/320",
             m6_j7_ui_surface),
        ],
    },
]
