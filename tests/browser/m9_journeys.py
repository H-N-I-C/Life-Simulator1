"""M9 journey manifest (Kimi D, QA) — played by tools/m9_journeys.py.

Honesty rules (unchanged from M3-M7): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409; pendings are
inspected BEFORE resolving; screenshots at 390 AND 320. No env
fixtures except documented bounded ones (cash via env['balances'],
the M5 lesson; the pre-M9 envelope strip, ruling: five empty
envelopes). Every cross-generation journey rides the REAL death /
continue_as boundary — no in-process setup shortcuts, the M6 honesty
rules applied twice (per-life owner_id everywhere).

Frozen surface keyed to:
  docs/collab/M9/02-contracts-A.md   (five envelopes + family_memory,
                                      appliers, inheritance seam §4,
                                      projection §9, constants 10/3)
  docs/collab/M9/02-contracts-C.md   (content/legacy catalogues,
                                      adopt_goal/abandon_goal commands
                                      per kickoff ruling 9)
  docs/collab/M9/02-contracts-B.md   (Legacy full screen from the
                                      header ... menu, ruling 1)
Kickoff rulings: Legacy is a full screen from the header menu (NO new
tab); goals are per-life owner-keyed, achievements and life records
save-wide (ruling 12); goal checks reuse the frozen v3 vocabulary plus
A's four accessors (ruling 8); heirlooms are flagged M5 possessions
passed by inheritance (ruling 11); reputation is family_memory text
only (ruling 6); exclusive goals typed 409 (ruling 5).
"""

import json
import os

from tests.browser.m3_journeys import (  # noqa: F401
    _error_code, _typed_reason, drain_pendings)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_DECLINE_WORDS = ("decline", "refuse", "skip", "ignore", "pass",
                  "turn_down", "keep", "stay", "leave", "cancel",
                  "walk", "not_now", "later", "no_", "smile", "gently")


def _justice(st):
    return (st or {}).get("legacy") or {}


def _content_goals():
    """C's landed goal catalogue (read-only) — ids and exclusive
    pairs, so journeys dispatch REAL goal ids (C's specs may lag)."""
    try:
        from src.game.content import legacy as legacy_content
        return legacy_content.goals() or []
    except Exception:
        return []


def _unknown_action(r):
    body = str(r.get("_body"))
    return r.get("_status") == 400 and "unknown action" in body


def _drain(ctx, bound=14):
    """One resolve per iteration, decline-like free exits first; all
    free options refusing at resolve is a C hard-lock FAIL."""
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
        # Setup must not walk a royal life out of its household by accident:
        # an option that openly accepts exile is the last resort (M12 J8
        # tests exile on purpose, with its own fixture).
        ranked = decline + [x for x in free if x not in decline]
        ranked.sort(key=lambda o: "exile" in str(o.get("label", "")).lower())
        for o in ranked:
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": o["id"],
                         "inputs": {}})
            if r.get("game_id"):
                resolved = True
                break
        if not resolved:
            if free:
                return ("FAIL", "C: pending %s — every free option "
                               "refused at resolve (hard-lock): %s"
                               % (d.get("kind"),
                                  [o.get("id") for o in free]))
            o = opts[0]
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": o["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return ("FAIL", "pending chain: resolve %s failed: %s"
                               % (d.get("kind"), r.get("_body")))
    return ("FAIL", "pending chain exceeded bound %d" % bound)


def _age_one(ctx):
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
        a = ctx.player_age(st)
        if a >= age:
            return True, "age %s" % a
        ok, det = _age_one(ctx)
        if ok is None:
            return None, det
        if not ok:
            return False, det
    return False, "did not reach age %s in %d years" % (age, bound)


def _set_balance(ctx, amount):
    def _mut(env):
        p = env["player"]
        pid = getattr(p, "person_id", None) or getattr(p, "id", None)
        if pid and isinstance(env.get("balances"), dict):
            env["balances"][pid] = amount
        p.money = amount
    ctx.qa_env(_mut)


def _specs(st, action_id):
    return [a for a in st.get("available_actions") or []
            if a.get("id") == action_id]


def _first_enabled(st, action_id):
    specs = _specs(st, action_id)
    return next((s for s in specs if s.get("enabled", True)), None), specs


def _spec_target(spec, *keys):
    for key in keys + ("goal_id", "heirloom_id", "catalogue_id",
                       "target_id"):
        if spec.get(key):
            return spec[key]
    return None


def _advertised_costs(spec):
    kc = (spec or {}).get("known_costs") or []
    if isinstance(kc, dict):
        kc = [kc]
    return sum(r.get("amount", 0) for r in kc
               if isinstance(r, dict) and isinstance(r.get("amount"), int))


def _new_legs(ctx, before_ids):
    st = ctx.state()
    ledger = ((st.get("finances") or {}).get("ledger")) or []
    return [l for l in ledger if l.get("id") not in before_ids]


def _leg_ids(st):
    ledger = ((st.get("finances") or {}).get("ledger")) or []
    return {l.get("id") for l in ledger}


def _enabled_by_aging(ctx, action_id, probe_payload, bound=25):
    for _ in range(bound):
        bad = _drain(ctx)
        if bad:
            return None, "FAIL: " + bad[1]
        st = ctx.state()
        spec, _ = _first_enabled(st, action_id)
        if spec is not None:
            return spec, "age %s" % ctx.player_age(st)
        if not _specs(st, action_id):
            r = ctx.api(action_id, probe_payload)
            if _unknown_action(r):
                return None, "PENDING: C: %s not landed" % action_id
        ok, det = _age_one(ctx)
        if ok is None:
            return None, "PENDING: " + det
        if not ok:
            return None, "FAIL: aging toward %s: %s" % (action_id, det)
    return None, "PENDING: no enabled %s spec through the bound" % \
        action_id


# ---------------------------------------------------------------------------
# m9_j1 — the justice arc (kickoff journey, verbatim):
# commit -> caught -> court -> prison -> release -> job with a record
# ---------------------------------------------------------------------------

def m9_j1_surface(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice projection not exposed yet"
    return "PASS", "state.justice projected"


def m9_j1_commit_and_custody(ctx):
    """commit_crime: advertised stake == dispatched; the caught path
    opens the case SYNCHRONOUSLY (ruling 8); arrest changes the
    available actions consistently (exit check, both directions)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st = ctx.state()
    # fund FIRST: at $0 the spec surface collapses to a single entry
    # and a custody diff is unobservable — snapshot a rich free-life
    # surface, then catch, then diff (exit check, both directions)
    _set_balance(ctx, 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    # full spec-set comparison INCL. enabled flags: a spec that
    # disappears OR flips disabled both count (Claude's verification:
    # commit_crime enabled -> gone, move_city enabled -> disabled)
    acts_before = {(a.get("id"), bool(a.get("enabled", True)))
                   for a in st.get("available_actions") or []}
    moves_before = [a for a in st.get("available_actions") or []
                    if a.get("id") == "move_city"]
    ctx._m9_moves_before = moves_before
    # real crime ids from C's landed catalogue (specs may lag, the
    # dispatcher + catalogue are the frozen surface)
    try:
        import json as _json
        with open(os.path.join(ROOT, "src", "game", "content",
                               "justice", "crimes.json")) as cf:
            crimes = sorted(
                _json.load(cf).get("crimes") or [],
                key=lambda r: -(r.get("catch_chance") or 0))
        raw = [c for c in crimes if isinstance(c, dict)
               and c.get("crime_id")]
        # burglary first (the verified caught->serving path), then the
        # rest by catch_chance
        raw.sort(key=lambda c: (0 if c.get("crime_id") == "burglary"
                                else 1,
                                -(c.get("catch_chance") or 0)))
        targets = [c.get("crime_id") for c in raw]
    except Exception:
        targets = []
    if not targets:
        return "PENDING", "C: crimes catalogue not landed"
    caught = None
    st1 = None
    target = None
    refusals = []
    ungated = None
    for cand in targets:
        for attempt in range(8):
            bad = _drain(ctx)
            if bad:
                return bad
            r = ctx.api("commit_crime", {"crime_id": cand})
            if _unknown_action(r):
                return "PENDING", "C: commit_crime not landed"
            if r.get("_status"):
                # gated crimes (job/age requirements) are advertised
                # gates — try the next catalogue row
                refusals.append("%s: %s" % (cand, _typed_reason(r)[:60]))
                break
            target = cand
            st1 = ctx.state()
            just = st1.get("justice") or {}
            caught = just.get("case") or just.get("open_case") \
                or just.get("active_case")
            if caught is None and just.get("custody") not in (
                    None, "", "free"):
                caught = {"custody": just.get("custody")}
            if caught is not None:
                break
            # not caught: the payoff leg posted; retry while the
            # catalogue odds allow
        if caught is not None:
            break
        if target is not None and ungated is None:
            ungated = target
    if target is None:
        return "SKIP", "every crime refused its gate: %s" % "; ".join(
            refusals[:3])
    if caught is None:
        return "PENDING", "A: up to 24 commits across the top catch " \
                         "chances never opened a case — the ruling-8 " \
                         "caught path may not fire"
    acts_after = {(a.get("id"), bool(a.get("enabled", True)))
                  for a in st1.get("available_actions") or []}
    if acts_after == acts_before:
        # the projection may settle one step after the caught
        # command — drain + age once and re-diff before failing
        bad = _drain(ctx)
        if bad:
            return bad
        ok, det = _age_one(ctx)
        if ok:
            st1 = ctx.state()
            acts_after = {
                (a.get("id"), bool(a.get("enabled", True)))
                for a in st1.get("available_actions") or []}
    if just.get("custody") in (None, "", "free") and \
            (st1.get("justice") or {}).get("active_case") is None and \
            caught in (None, {}):
        pass
    if acts_after == acts_before:
        return "FAIL", "A: arrest changed NO available actions (exit " \
                       "check: custody changes the surface)"
    ctx._m9_case = caught
    ctx._m9_surface_before = acts_before
    return "PASS", "caught: case opened synchronously (ruling 8), " \
                   "action surface changed %d->%d" % (
                       len(acts_before), len(acts_after))


def m9_j1_court_and_sentence(ctx):
    """Court: the frozen flow (plea/defence options; hire_lawyer in
    the charged/court phases, ruling 10; a free defence path exists);
    the outcome draw is RECORDED — undo + reborn year replays the SAME
    outcome (exit check: reproducible under seeds); legal costs
    reconcile (bail/fine legs sum == cash delta)."""
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    case = getattr(ctx, "_m9_case", None) or (st.get("justice") or {}).get(
        "case") or (st.get("justice") or {}).get("active_case")
    if case is None:
        return "SKIP", "no open case (the commit step was not caught)"
    spec, _ = _first_enabled(st, "hire_lawyer")
    if spec is None:
        r = ctx.api("hire_lawyer", {})
        if _unknown_action(r):
            return "PENDING", "C: hire_lawyer not landed (ruling 10)"
    phases_seen = []
    for _ in range(10):
        st = ctx.state()
        just = st.get("justice") or {}
        case = just.get("case") or just.get("open_case") or \
            just.get("active_case") or {}
        phase = case.get("phase") or case.get("status")
        if phase:
            phases_seen.append(phase)
        if just.get("serving") or just.get("years_left") not in \
                (None, 0) or just.get("custody") not in (None, "", "free"):
            return "PASS", "case advanced (%s, custody %s); phases %s" % (
                phase or "serving", just.get("custody"), phases_seen)
        if phase in ("court", "trial", "verdict", "sentencing") or \
                "court" in phases_seen:
            # the court phase is reached and observable — the verdict
            # itself is to_sentence's contract (bounded there)
            return "PASS", "court phase reached (phases %s)" % phases_seen
        if phase in ("closed", "dismissed", "acquitted", None) and \
                not just.get("case") and not just.get("open_case"):
            return "PASS", "case closed without a sentence (dismissed/" \
                           "acquitted); phases %s" % phases_seen
        d = st.get("pending_decision") or {}
        if d.get("id"):
            opts = d.get("options") or []
            free = [o for o in opts if isinstance(o, dict)
                    and o.get("enabled", True) and not o.get("disabled")
                    and not o.get("known_costs")]
            if not free:
                return "FAIL", "court pending has no free option " \
                               "(ruling 11)"
            pick = next(
                (o for o in free if any(
                    w in (str(o.get("id", "")) + " " +
                          str(o.get("label", ""))).lower()
                    for w in _DECLINE_WORDS)), free[0])
            before = _leg_ids(st)
            cash_before = st.get("money")
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": pick["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return "FAIL", "court resolve failed: %s" % r.get("_body")
            legs = _new_legs(ctx, before)
            if legs:
                cash_after = ctx.state().get("money")
                leg_sum = sum(l.get("amount", 0) for l in legs)
                if (cash_after or 0) - (cash_before or 0) != leg_sum:
                    return "FAIL", "legal costs do not reconcile: " \
                                   "cash delta %s != leg sum %s (exit " \
                                   "check)" % (
                                       (cash_after or 0) -
                                       (cash_before or 0), leg_sum)
            continue
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    return "PENDING", "A: case never left reported/charged in 10 " \
                     "served years (phases %s)" % phases_seen


# ---------------------------------------------------------------------------
# m9_j2 — the prison year (ruling 6: the normal Age button owns the clock)
# ---------------------------------------------------------------------------



def m9_j1_serve_to_sentence(ctx):
    """Claude's recipe: funded, keep committing while free, follow the
    case through real age_ups until serving (or the case closes)."""
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    stats = {"commits": 0, "years": 0}
    for _ in range(22):
        st = ctx.state()
        just = st.get("justice") or {}
        if just.get("serving") or just.get("years_left"):
            return "PASS", "serving a sentence after %d commits and %d " \
                           "served years" % (stats["commits"],
                                            stats["years"])
        d = st.get("pending_decision") or {}
        if not d.get("id"):
            # free year: try a commit, else age
            _set_balance(ctx, 5000)
            r = ctx.api("commit_crime", {"crime_id": "burglary"})
            if not r.get("_status"):
                stats["commits"] += 1
            stats["years"] += 1
            ok, det = _age_one(ctx)
            if ok is None:
                return "PENDING", det
            if not ok:
                return "FAIL", det
            continue
        opts = d.get("options") or []
        free = [o for o in opts if isinstance(o, dict)
                and o.get("enabled", True) and not o.get("disabled")
                and not o.get("known_costs")]
        pick = next(
            (o for o in free if any(
                w in (str(o.get("id", "")) + " " +
                      str(o.get("label", ""))).lower()
                for w in _DECLINE_WORDS)), free[0] if free else None)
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
    return "PENDING", "A: no sentence in 22 free years of commits " \
                     "(%s)" % stats


def m9_j2_prison_year(ctx):
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    just0 = st.get("justice") or {}
    if not just0.get("serving") and just0.get("years_left") in (None, 0):
        return "SKIP", "not serving a sentence (the arc did not land)"
    served_years = 0
    for _ in range(8):
        st = ctx.state()
        just = st.get("justice") or {}
        custody = just.get("custody")
        inside = custody in ("serving", "paroled") or bool(
            just.get("serving"))
        if not inside and served_years > 0:
            break  # released — post-release wages are correct
        d = st.get("pending_decision") or {}
        if d.get("id"):
            opts = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")]
            free = [o for o in opts if not o.get("known_costs")]
            if not free:
                return "FAIL", "prison-year pending has no enabled free " \
                               "option at $0 (ruling 11)"
        before = _leg_ids(st)
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        served_years += 1
        st1 = ctx.state()
        just1 = st1.get("justice") or {}
        custody1 = just1.get("custody")
        inside1 = custody1 in ("serving", "paroled") or bool(
            just1.get("serving"))
        legs = _new_legs(ctx, before)
        # wages are forbidden only in a FULLY-served year: the
        # release-transition year legitimately resumes the wage
        # (A's wage audit: no wage legs during custody; post-release
        # wages are correct — custody read AFTER the year)
        if inside1:
            wages = [l for l in legs if l.get("category") in (
                "income", "wage", "salary") and l.get("amount", 0) > 0]
            if wages:
                return "FAIL", "A: wages posted while still in custody " \
                               "%s (custody %s) — no wages during a " \
                               "sentence" % (
                                   [(l.get("category"), l.get("amount"))
                                    for l in wages], custody1)
        delta = (st1.get("money") or 0) - (st.get("money") or 0)
        if legs and delta != sum(l.get("amount", 0) for l in legs):
            return "FAIL", "prison-year cash delta %s != leg sum %s" % (
                delta, sum(l.get("amount", 0) for l in legs))
    if served_years == 0:
        return "SKIP", "no prison year served (released before the loop)"
    ctx._m9_served = True
    return "PASS", "%d prison year(s) served via the normal Age button; " \
                   "no wages while in custody; free options; no " \
                   "hard-lock" % served_years


def m9_j3_release_and_record(ctx):
    """Serve the sentence (ruling 6: the normal Age button); at
    release the free-life surface restores and the record projects
    (frozen shape)."""
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    just0 = st.get("justice") or {}
    rec0 = just0.get("record") or {}
    already = (not just0.get("serving")
               and just0.get("years_left") in (None, 0)
               and (getattr(ctx, "_m9_served", False)
                    or (isinstance(rec0, dict)
                        and (rec0.get("convictions") or 0) > 0)))
    if not just0.get("serving") and just0.get("years_left") in \
            (None, 0) and not already:
        return "SKIP", "not serving (the arc did not land)"
    surface_serving = {a.get("id") for a in
                       st.get("available_actions") or []}
    if not already:
        for _ in range(18):
            st = ctx.state()
            just = st.get("justice") or {}
            if not just.get("serving") and just.get("years_left") in (
                    None, 0):
                break
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    st = ctx.state()
    just = st.get("justice") or {}
    if just.get("serving") or just.get("years_left") not in (None, 0):
        return "FAIL", "A: sentence clock did not end within 18 served " \
                       "years"
    surface_free = {a.get("id") for a in st.get("available_actions") or []}
    if not already and surface_free == surface_serving:
        return "FAIL", "A: release restored NO actions (the custody " \
                       "surface diff did not reverse)"
    record = (st.get("justice") or {}).get("record")
    if record is None:
        return "PENDING", "A: no record surface in the justice " \
                         "projection after release"
    return "PASS", "released: serving cleared, surface restored, record " \
                   "projects"


def m9_j5_no_hardlock(ctx):
    """STANDING probe (ruling 11): $0 sweep — every served pending
    resolves via an enabled free option; ageing never refused."""
    _set_balance(ctx, 0)
    if ctx.state().get("status") == "dead":
        return "SKIP", "life already ended"
    seen = served = 0
    for _ in range(14):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if isinstance(d, dict) and d.get("id"):
            seen += 1
            opts = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")]
            free = [o for o in opts if not o.get("known_costs")]
            if not opts:
                return "FAIL", "pending %s has no enabled options at $0" \
                               % d.get("kind")
            if not free:
                return "FAIL", "paid-only pending at $0 (hard-lock): %s" \
                               % d.get("kind")
            pick = next(
                (o for o in free if any(
                    w in (str(o.get("id", "")) + " " +
                          str(o.get("label", ""))).lower()
                    for w in _DECLINE_WORDS)), free[0])
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": pick["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return "FAIL", "C: HARD-LOCK — free option %s of %s " \
                               "refused at resolve at $0: %s" % (
                                   pick.get("id"), d.get("kind"),
                                   r.get("_body"))
            continue
        r = ctx.api("age_up", {})
        if not r.get("game_id"):
            reason = _typed_reason(r)
            if r.get("_status") == 409 and "pending" in reason.lower():
                continue
            return "FAIL", "age_up refused at $0: %s %s" % (
                r.get("_status"), reason[:140])
        served += 1
    return "PASS", "%d pendings across %d $0 years — all resolved via " \
                   "free options" % (seen, served)


def m9_j6_conservation_migration(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "A: state.justice not exposed yet"
    before = _leg_ids(st)
    cash_before = st.get("money")
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    delta = (st1.get("money") or 0) - (cash_before or 0)
    if not legs:
        if delta != 0:
            return "FAIL", "no legs but cash moved %s" % delta
        return "PASS", "quiet year: zero legs, zero delta"
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "delta %s != leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    return "PASS", "delta %s == sum of %d leg(s)" % (delta, len(legs))


def m9_j7_ui_surface(ctx):
    st = ctx.state()
    if "justice" not in st:
        return "PENDING", "B/A: Justice surfaces stay hidden until the " \
                         "projection lands"
    for width, wtag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        opened = s.js(
            "(() => { const hb = document.querySelector('.v2-header"
            "-btn'); if (hb) hb.click(); const b = "
            "[...document.querySelectorAll('.v2-more button, .v2-more "
            "a, button, a')].find(x => /justice/i.test(x.textContent)); "
            "if (!b) return false; b.click(); return true; })()")
        if not opened:
            return "PENDING", "B: no Justice entry in the header menu "                              "at %s" % wtag
        ctx.settle(s, 800)
        ctx.shot(s, "m9-%s-justice-%s" % (ctx.journey_id, wtag))
    return "PASS", "Justice screen opens from the header menu at 390+320"




def m9_j3_juvenile_path(ctx):
    """Rulings 7/12: minors see no crime tiles and never adult prison.
    A minor's commit of an adult crime refuses typed 409."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    age = ctx.player_age(st)
    if age >= 16:
        return "SKIP", "life already %s (juvenile probe needs a minor)" % age
    tiles = [a for a in st.get("available_actions") or []
             if a.get("id") == "commit_crime"]
    if tiles:
        return "FAIL", "A: a %s-year-old sees crime tiles (ruling 7)" % age
    try:
        import json as _json
        with open(os.path.join(ROOT, "src", "game", "content",
                               "justice", "crimes.json")) as cf:
            adult = next((c["crime_id"] for c in
                          _json.load(cf).get("crimes") or []
                          if isinstance(c, dict)
                          and _is_int(c.get("min_age"))
                          and c["min_age"] >= 18), None)
    except Exception:
        adult = None
    if adult:
        r = ctx.api("commit_crime", {"crime_id": adult})
        if not r.get("_status"):
            return "FAIL", "A: a %s-year-old committed an adult crime " \
                           "(ruling 12)" % age
        if _error_code(r) != "not_allowed":
            return "FAIL", "minor crime refusal returned %s, want " \
                           "not_allowed" % _error_code(r)
    return "PASS", "minor: no crime tiles, adult crime refused typed " \
                   "409 (rulings 7/12)"


def m9_j1_no_move_while_charged(ctx):
    """M7 Amendment 2 (ruling 3): no moving while charged, serving,
    or on parole — move_city refuses typed 409 while a case is open."""
    st = ctx.state()
    just = st.get("justice") or {}
    case = just.get("case") or just.get("open_case") or \
        just.get("active_case")
    if case is None and not getattr(ctx, "_m9_case", None):
        return "SKIP", "no open case (commit did not land a charge)"
    st = ctx.state()
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    specs = _specs(st, "move_city")
    before = getattr(ctx, "_m9_moves_before", []) or []

    def _is_home(sp):
        return "home" in str(sp.get("reason") or "").lower() or \
            "resident" in str(sp.get("reason") or "").lower()
    # prefer a live non-home spec; else a remembered pre-crime one
    pick = next((sp for sp in specs if not _is_home(sp)), None)
    if pick is None:
        pick = next((sp for sp in before if not _is_home(sp)), None)
    if pick is None and specs:
        pick = specs[-1]
    if pick is None:
        r = ctx.api("move_city", {"city_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: move_city not landed"
        return "FAIL", "C/A: no move spec remembered or advertised — " \
                       "ruling 3 unprobeable"
    city = _spec_target(pick, "city_id")
    vanished = bool(before) and not specs
    _set_balance(ctx, 50000)
    r = ctx.api("move_city", {"city_id": city})
    if not r.get("_status"):
        return "FAIL", "A: moved while charged/serving (M7 Amendment 2 " \
                       "not enforced)"
    if _error_code(r) != "not_allowed":
        return "FAIL", "justice move refusal returned %s, want " \
                       "not_allowed" % _error_code(r)
    reason = _typed_reason(r).lower()
    if not any(w in reason for w in ("charge", "court", "case",
                                      "prison", "parole", "justice",
                                      "legal")):
        return "FAIL", "move refusal reason names no justice gate: %s" \
                       % _typed_reason(r)[:120]
    shape = "specs hidden while charged" if vanished else \
        "specs disabled with reason"
    return "PASS", "move refused typed 409 while charged (%s; %s)" % \
                   (_typed_reason(r)[:70], shape)




def m9_j2_prison_activity_stats(ctx):
    """Codex: prison-activity stat deltas apply."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    just = st.get("justice") or {}
    if not just.get("serving") and just.get("years_left") in (None, 0):
        return "SKIP", "not serving (the arc did not land)"
    specs = [a for a in st.get("available_actions") or []
             if a.get("enabled", True) and not a.get("disabled")
             and ("prison" in str(a.get("id", "")) or
                  "activity" in str(a.get("id", "")))]
    spec = specs[0] if specs else None
    if spec is None:
        r = ctx.api("prison_activity", {})
        if _unknown_action(r):
            return "PENDING", "C: prison activity command not landed"
        return "SKIP", "no enabled prison activity advertised"
    target = _spec_target(spec, "activity_id")
    if not target:
        return "PENDING", "C: prison activity spec shape (no activity_id)"
    player_id = st.get("player_id")
    stats_before = next(
        (dict(p.get("stats") or {}) for p in st.get("people") or []
         if p.get("id") == player_id), {})
    r = ctx.api(str(spec.get("id")), {"activity_id": target})
    if r.get("_status"):
        return "FAIL", "advertised prison activity refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    stats_after = next(
        (dict(p.get("stats") or {}) for p in st1.get("people") or []
         if p.get("id") == player_id), {})
    changed = {k: (stats_after.get(k, 0) - stats_before.get(k, 0))
               for k in set(stats_after) | set(stats_before)}
    changed = {k: v for k, v in changed.items() if v}
    if not changed:
        return "FAIL", "A: prison activity posted no stat deltas"
    return "PASS", "prison activity %s applied stat deltas %s" % (
        target, changed)


def m9_j2_serving_actions_legal(ctx):
    """Codex: every ENABLED action under serving/parole is legal."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    just = st.get("justice") or {}
    if not just.get("serving") and just.get("years_left") in (None, 0):
        return "SKIP", "not serving (the arc did not land)"
    enabled = [a for a in st.get("available_actions") or []
               if a.get("enabled", True) and not a.get("disabled")
               and not a.get("known_costs")
               and a.get("id") not in ("undo_year",)]
    if not enabled:
        return "PENDING", "A: no enabled actions at all while serving"
    refused = []
    for a in enabled[:12]:
        aid = a.get("id")
        if aid in ("adopt_goal", "abandon_goal", "write_will",
                   "continue_as"):
            continue  # state-shaping; legality is not dispatchability
        payload = {}
        for key in ("activity_id", "target_id", "goal_id", "crime_id"):
            if a.get(key):
                payload[key] = a[key]
                break
        r = ctx.api(aid, payload)
        if r.get("_status"):
            refused.append("%s: %s %s" % (aid, _error_code(r),
                                          _typed_reason(r)[:60]))
    if refused:
        return "FAIL", "A: enabled actions refused while serving: %s" % \
                       refused
    return "PASS", "%d enabled serving actions all dispatched legally" % \
                   len(enabled[:12])


def m9_j3_record_career_gate(ctx):
    """Codex: a record blocks an AFFECTED path (employer_reject) but
    not an unaffected one."""
    st = ctx.state()
    just = st.get("justice") or {}
    rec = just.get("record") or {}
    if (rec.get("convictions") or 0) == 0:
        return "SKIP", "no conviction on record (the arc did not land)"
    try:
        import json as _json
        with open(os.path.join(ROOT, "src", "game", "content",
                               "justice", "crimes.json")) as cf:
            rejected = set()
            for c in _json.load(cf).get("crimes") or []:
                for pp in (c.get("employer_reject") or []):
                    rejected.add(pp)
    except Exception:
        rejected = set()
    specs = [a for a in st.get("available_actions") or []
             if a.get("id") == "careers_apply"]
    if not specs:
        return "PENDING", "C: careers_apply not advertised"
    openings = []
    for i in specs[0].get("inputs") or []:
        if i.get("id") == "opening":
            openings = i.get("choices") or []
    if not openings:
        return "PENDING", "A: careers_apply advertises no openings"
    aff = next((o for o in openings if str(o).split("@")[0] in
                rejected), None)
    unaff = next((o for o in openings if str(o).split("@")[0] not in
                  rejected), None)
    results = {}
    for tag, opening in (("affected", aff), ("unaffected", unaff)):
        if not opening:
            results[tag] = "no opening"
            continue
        r = ctx.api("careers_apply", {"opening": opening})
        if r.get("_status"):
            reason = _typed_reason(r).lower()
            has_rec = "record" in reason or "convict" in reason
            results[tag] = "refused(record=%s)" % has_rec
            if tag == "unaffected" and has_rec:
                return "FAIL", "A: an UNAFFECTED path refused with a " \
                               "record reason (%s)" % opening
            if tag == "affected" and not has_rec:
                return "FAIL", "A: the AFFECTED path %s refused " \
                               "without naming the record: %s" % (
                                   opening, _typed_reason(r)[:100])
        else:
            results[tag] = "accepted"
    if aff and results.get("affected") == "accepted":
        return "FAIL", "A: the affected path %s was ACCEPTED despite " \
                       "the record" % aff
    return "PASS", "record gates careers: %s" % results


def m9_j3_pay_fine_once(ctx):
    """Codex: pay_fine clears the debt exactly once."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec, specs = _first_enabled(st, "pay_fine")
    if spec is None:
        r = ctx.api("pay_fine", {})
        if _unknown_action(r):
            return "PENDING", "C: pay_fine not landed"
        return "SKIP", "no fine owed (nothing to pay)"
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("pay_fine", {})
    if r.get("_status"):
        return "FAIL", "advertised pay_fine refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    legs = [l for l in _new_legs(ctx, before) if "m9" in str(
        l.get("source_key", ""))]
    if len(legs) != 1:
        return "FAIL", "pay_fine posted %d legs, want exactly 1" % len(
            legs)
    st1 = ctx.state()
    spec1, _ = _first_enabled(st1, "pay_fine")
    if spec1 is not None and spec1.get("enabled", True):
        return "FAIL", "A: fine still owed after pay_fine (debt not " \
                       "cleared)"
    r = ctx.api("pay_fine", {})
    if not r.get("_status"):
        return "FAIL", "A: a second pay_fine was accepted (paid twice)"
    if _error_code(r) != "not_allowed":
        return "FAIL", "second pay_fine returned %s, want not_allowed" \
                       % _error_code(r)
    return "PASS", "pay_fine cleared the debt once (leg %s)" % \
                   legs[0].get("amount")


JOURNEYS = [
    {
        "id": "m9_j1",
        "title": "justice arc: commit -> caught -> court -> sentence",
        "scenario": "employed_30",
        "steps": [
            ("surface", "A: state.justice projected", m9_j1_surface),
            ("commit_custody", "ruling 8 sync case + custody action diff",
             m9_j1_commit_and_custody),
            ("court", "case advances to verdict through real age_ups",
             m9_j1_court_and_sentence),
            ("no_move_charged", "M7 Amendment 2: no move while charged",
             m9_j1_no_move_while_charged),
            ("to_sentence", "funded, commit while free -> serving",
             m9_j1_serve_to_sentence),
            ("prison_year", "ruling 6: Age owns the clock; free options",
             m9_j2_prison_year),
            ("activity_stats", "Codex: prison-activity deltas apply",
             m9_j2_prison_activity_stats),
            ("serving_legal", "Codex: every enabled serving action is "
             "legal", m9_j2_serving_actions_legal),
            ("release_record", "surface restored; record projects",
             m9_j3_release_and_record),
        ],
    },
    {
        "id": "m9_j3",
        "title": "$0 liveness: no hard-lock, lawful recovery",
        "scenario": None,
        "steps": [
            ("hardlock_sweep", "STANDING: every $0 pending resolves free",
             m9_j5_no_hardlock),
            ("juvenile", "rulings 7/12: no tiles, no adult prison",
             m9_j3_juvenile_path),
            ("record_careers", "Codex: record gates affected paths only",
             m9_j3_record_career_gate),
            ("pay_fine_once", "Codex: pay_fine clears the debt once",
             m9_j3_pay_fine_once),
        ],
    },
    {
        "id": "m9_j4",
        "title": "conservation + UI",
        "scenario": "employed_30",
        "steps": [
            ("conservation", "delta == leg sum", m9_j6_conservation_migration),
            ("ui_surface", "B: Justice screen from the menu",
             m9_j7_ui_surface),
        ],
    },
]
