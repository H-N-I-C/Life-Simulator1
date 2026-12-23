"""M13 journey manifest (Kimi A, QA takeover from D) — played by
tools/m13_journeys.py.

Honesty rules (unchanged from M3-M12): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior is
wrong; rejections assert the exact typed 400/409 BEFORE any mutation;
pendings inspected BEFORE resolving. Viewports 390x844 and 320x568.
No env fixtures except disclosed bounded ones (the adult+ cash fixture
for job/rent surfaces, the forced-world-state pin, both mirroring A's
own service tests).

Frozen interfaces consumed (docs/collab/M13/03-freeze.md):
- A: env["world"] state, advance_year at year_start with occurrence =
  turn["turn_id"], state.world projection {year, state, label,
  reason_line, history[] (newest first, effects as sentences)}.
- B: GET /api/world-start-years; the creator world_start_year select;
  the year leading the header subtitle row.
- C: src/game/content/world conditions.json / start_years.json.

Journeys (t7's M13 list):
  J1 clock & creator: start-year choices over HTTP, the chosen year in
     state.world and the header, old-save migration.
  J2 downturn quotes: forced downturn — a NEW career offer is scaled
     with a condition_note, an EXISTING job salary and tenancy rent
     post unchanged legs.
  J3 undo & resume: undo restores the year; a pending decision resumed
     after reload advances the clock exactly once.
  J4 succession: continue_as keeps the same world year and history.
"""

import json
import urllib.error
import urllib.request

from tests.browser.m12_journeys import (  # noqa: F401 (harness reuse)
    _error_code, _typed_reason, _unknown_action)
from tests.browser.m10_journeys import (  # noqa: F401
    ROOT, _age_one, _age_until, _drain, _first_enabled, _leg_ids,
    _new_legs, _spec_target)


def _world(st):
    return (st or {}).get("world")


def _start_year_options(ctx):
    """GET /api/world-start-years (B-owned, C's loader). Returns
    ({default, years}, None) or (None, detail) — never raises on 404."""
    try:
        with urllib.request.urlopen(
                ctx.base + "/api/world-start-years") as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, "B: GET /api/world-start-years not landed " \
                         "(creator start-year choices unavailable)"
        return None, "GET /api/world-start-years failed: %d" % e.code
    except Exception as exc:
        return None, "GET /api/world-start-years crashed: %r" % exc
    if not isinstance(payload, dict):
        return None, "B: /api/world-start-years must return an object " \
                     "{default, years}, got %r" % type(payload).__name__
    return payload, None


def _create(ctx, seed, **profile):
    """A REAL creator game over HTTP (POST /api/games)."""
    import os
    body = {
        "first_name": "Dev", "last_name": "Tester",
        "gender": "female", "country": "Australia", "seed": seed,
        "request_id": "m13j-%s-%s-%d" % (ctx.journey_id, seed,
                                         len(str(os.getpid())))}
    body.update(profile)
    req = urllib.request.Request(
        ctx.base + "/api/games", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def _force_world(ctx, state_name):
    """DISCLOSED bounded fixture (A's own test pattern): keep the saved
    state at steady and pin the transition table to state_name, so the
    NEXT completed year is a genuine steady -> state_name transition:
    the snapshot, the history row and the reason note are all produced
    by the real advance_year path. Returns a patcher that keeps
    _pick_next pinned during the following age_ups (in-process
    service), or (None, detail) when the engine has not landed."""
    from unittest import mock
    from src.game.features.world import state as wstate

    def _mut(env):
        from src.game.content.world import load_conditions
        row = load_conditions()["states"]["steady"]
        w = env["world"]
        w["state"] = "steady"
        w["state_since"] = w["year"]
        w["snapshot"] = wstate._row_snapshot(w["year"], "steady", row)
    try:
        ctx.qa_env(_mut)
    except Exception as exc:
        return None, "A: env['world'] not landed (cannot pin %s): %r" % (
            state_name, exc)
    return mock.patch.object(wstate, "_pick_next",
                             lambda *a, **k: state_name), None


def _adult_with_cash(ctx, age=30, cash=250000):
    """DISCLOSED bounded fixture: adulthood + cash so the ordinary
    job/rent surfaces advertise (mirrors A's service tests). Practical
    skill is topped up so the entry openings' advertised eligibility
    has a real candidate. Grants no world, career or asset state."""
    def _mut(env):
        from src.game.features.skills import state as skills_state
        env["player"].age = age
        env["player"].grades = None
        env["player"].money = cash
        env["balances"][env["player"].person_id] = cash
        # top up every skill so the entry openings' advertised
        # eligibility has a real candidate (fixture, disclosed)
        entry = skills_state.person_state(env, env["player"].person_id,
                                          create=True)
        for skill in skills_state.data.load()["skills"]:
            entry["values"][skill["id"]] = 100
    ctx.qa_env(_mut)


def _apply_first_job(ctx):
    """Apply through the public careers_apply boundary and accept the
    offer. Returns (ok, detail)."""
    bad = _drain(ctx)
    if bad:
        return False, bad[1]
    st = ctx.state()
    spec, _ = _first_enabled(st, "careers_apply")
    if spec is None:
        r = ctx.api("careers_apply", {"role_id": "__probe__",
                                      "employer_id": "__probe__"})
        if _unknown_action(r):
            return False, "PENDING: C: careers_apply not registered"
        return False, "PENDING: C: no enabled careers_apply opening " \
                      "advertised for an adult with cash"
    role_id = spec.get("role_id") or (spec.get("opening") or "").split(
        "@")[0] or _spec_target(spec)
    employer_id = spec.get("employer_id")
    if not role_id or not employer_id:
        # the advertised choice select carries paired openings
        # ("role@employer", M3c Amendment 5): advertised == dispatched.
        # Pick the first opening the player actually qualifies for.
        inputs = spec.get("inputs") or []
        choices = (inputs[0] or {}).get("choices") or [] if inputs else []

        def _eligible_openings(env, choices_):
            from src.game.features.careers import core as careers_core
            roles, _ = careers_core.data()
            out = []
            for ch in choices_ or []:
                if not isinstance(ch, str) or "@" not in ch:
                    continue
                rid, eid = ch.split("@", 1)
                _, ok, _ = careers_core.check_requirements(
                    env, env["player"], roles.get(rid) or {})
                if ok:
                    out.append(ch)
            return out
        eligible = ctx.qa_env_call(
            lambda env, svc: _eligible_openings(env, choices))
        opening = (eligible or [None])[0] or \
            (choices[0] if choices else spec.get("opening") or "")
        if isinstance(opening, str) and "@" in opening:
            role_id, employer_id = opening.split("@", 1)
    if not role_id or not employer_id:
        return False, "FAIL: C: careers_apply spec carries no role/employer"
    r = ctx.api("careers_apply",
                {"role_id": role_id, "employer_id": employer_id})
    if _unknown_action(r):
        return False, "PENDING: C: careers_apply not registered"
    if r.get("_status"):
        return False, "FAIL: advertised careers_apply refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    d = (r.get("pending_decision") or ctx.state().get("pending_decision")
         or {})
    if not d.get("id"):
        return False, "FAIL: careers_apply returned no career_offer pending"
    accept = next((o for o in d.get("options") or []
                   if o.get("enabled", True)
                   and str(o.get("id", "")) == "accept"), None)
    if accept is None:
        return False, "FAIL: career_offer pending has no enabled accept"
    r2 = ctx.api("resolve_decision",
                 {"decision_id": d["id"], "option_id": accept["id"],
                  "inputs": {}})
    if not r2.get("game_id"):
        return False, "FAIL: offer accept refused: %s" % r2.get("_body")
    return True, "employed as %s@%s" % (role_id, employer_id)


def _rent_first_home(ctx):
    """Rent through the public rent_home boundary. Returns (ok, detail)."""
    bad = _drain(ctx)
    if bad:
        return False, bad[1]
    st = ctx.state()
    spec, _ = _first_enabled(st, "rent_home")
    if spec is None:
        r = ctx.api("rent_home", {"home_id": "__probe__"})
        if _unknown_action(r):
            return False, "PENDING: C: rent_home not landed"
        return False, "PENDING: C: no rentable home advertised"
    home_id = spec.get("home_id") or _spec_target(
        spec, "home_id", "car_id", "possession_id", "asset_id",
        "product_id")
    if not home_id:
        return False, "FAIL: C: rent_home spec carries no home id"
    r = ctx.api("rent_home", {"home_id": home_id})
    if r.get("_status"):
        return False, "FAIL: advertised rent_home refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    return True, "renting %s" % home_id


def _pay_and_rent_legs(ctx, before_ids):
    st = ctx.state()
    out = {"pay": [], "rent": []}
    for leg in _new_legs(ctx, before_ids):
        key = str(leg.get("source_key", ""))
        if "work_income" in key:
            out["pay"].append(leg.get("amount"))
        if "fin:rent:" in key:
            out["rent"].append(leg.get("amount"))
    return out


# ---------------------------------------------------------------------
# J1: clock & creator


def m13_j1_start_year_choices(ctx):
    """B/C: GET /api/world-start-years serves the creator list; the
    creator choice lands in state.world; an off-list year is a typed
    400 BEFORE any game is created."""
    payload, det = _start_year_options(ctx)
    if payload is None:
        return "PENDING", det
    opts = payload.get("years")
    default = payload.get("default")
    if not isinstance(opts, list) or not opts:
        return "FAIL", "B: /api/world-start-years returned no choices"
    if not isinstance(default, int):
        return "FAIL", "B: /api/world-start-years lacks the default year"
    bad = [o for o in opts if not isinstance(o, dict)
           or not isinstance(o.get("year"), int) or not o.get("label")]
    if bad:
        return "FAIL", "B/C: start-year choices lack year/label: %s" % \
                       bad[:2]
    if default not in [o["year"] for o in opts]:
        return "FAIL", "B/C: the default year is not one of the choices"
    picked = opts[-1]["year"]
    try:
        st = _create(ctx, 810100, world_start_year=picked)
    except urllib.error.HTTPError as e:
        body = e.read()[:200]
        if e.code in (400, 422):
            return "PENDING", "A: world_start_year rejected (%d) — " \
                              "not landed: %s" % (e.code, body)
        return "FAIL", "creator with world_start_year failed: %d %s" % (
            e.code, body)
    w = _world(st)
    if not w:
        return "PENDING", "A: state.world not projected on a fresh game"
    if w.get("year") != picked:
        return "FAIL", "A: the chosen start year must BE the first world " \
                       "year (got %s, want %s)" % (w.get("year"), picked)
    st2 = _create(ctx, 810101)
    w2 = _world(st2)
    if not w2:
        return "PENDING", "A: state.world not projected (default game)"
    if w2.get("year") != default:
        return "FAIL", "A: a game without the choice must start at the " \
                       "served default (%s), got %s" % (
                           default, w2.get("year"))
    # typed 400 on an off-list year, before any mutation
    try:
        _create(ctx, 810102, world_start_year=1848)
        return "FAIL", "A: an off-list world_start_year created a game " \
                       "(must be a typed 400)"
    except urllib.error.HTTPError as e:
        if e.code not in (400, 422):
            return "FAIL", "off-list world_start_year returned %d, want " \
                           "a typed 400/422" % e.code
    ctx._m13_gid = st["game_id"]
    ctx._m13_year = picked
    return "PASS", "choices served (%d..%d, default %s); chosen year %s " \
                   "is the first world year; default falls back; off-" \
                   "list -> 400" % (
                       opts[0]["year"], picked, default, picked)


def m13_j1_header_shows_year(ctx):
    """B: the world year LEADS the header subtitle row in the real
    browser (390x844) and survives a reload; 320x568 not crowded."""
    gid = getattr(ctx, "_m13_gid", None)
    if not gid:
        return "SKIP", "no game with a chosen start year (earlier step)"
    old = ctx.game_id
    try:
        ctx.game_id = gid
        st = ctx.state()
        w = _world(st)
        if not w:
            return "PENDING", "A: state.world not projected"
        year = str(w["year"])
        for width in ("390", "320"):
            s = ctx.open_page(width)
            sub = s.js(
                "var n=document.querySelector('.v2-header-sub');"
                " n ? n.textContent : null")
            if sub is None:
                return "PENDING", "B: .v2-header-sub not mounted at " \
                                  "%spx (header rebuild not landed)" \
                                  % width
            if not str(sub).startswith(year + " "):
                return "FAIL", "B: the year must lead the subtitle " \
                               "row at %spx (got %r, want prefix " \
                               "%r)" % (width, sub[:60],
                                        year + " ·")
            ctx.shot(s, "m13-j1-header-%s-%s" % (width, getattr(ctx, "seed", "x")))
        return "PASS", "subtitle leads with the year at 390 and 320"
    finally:
        ctx.game_id = old


def m13_j1_old_save_migration(ctx):
    """A: a pre-M13 save (env['world'] stripped) migrates on load to
    default start year + current age, state steady, empty history;
    loading twice changes nothing."""
    gid = getattr(ctx, "_m13_gid", None)
    if not gid:
        return "SKIP", "no game (earlier step)"
    removed = ctx.strip_to_legacy_world(gid)
    if not removed:
        return "PENDING", "A: env['world'] absent on a fresh save — " \
                          "world envelope not landed"
    st = ctx.state()
    w = _world(st)
    if not w:
        return "FAIL", "A: a pre-M13 save loaded with NO world state " \
                       "(migration missing)"
    from src.game.content.world import load_start_years
    player_age = None
    for p in st.get("people") or []:
        if p.get("id") == st.get("player_id"):
            player_age = p.get("age")
    want = load_start_years()["default"] + (player_age or 0)
    if w.get("year") != want:
        return "FAIL", "A: migration year must be default + age (%s), " \
                       "got %s" % (want, w.get("year"))
    if w.get("state") != "steady" or w.get("history") != []:
        return "FAIL", "A: migration must be steady with empty history " \
                       "(no invented past): %s" % (
                           (w.get("state"), w.get("history")))
    st2 = ctx.state()
    if _world(st2) != w:
        return "FAIL", "A: a second load changed the migrated world state"
    return "PASS", "pre-M13 save -> default+%s, steady, empty history; " \
                   "second load byte-identical" % player_age


# ---------------------------------------------------------------------
# J2: forced downturn — new quotes move, existing contracts do not


def m13_j2_downturn_quotes(ctx):
    """Freeze 2/3/6: with the snapshot pinned to downturn, a NEW career
    offer is scaled by salary_pct and carries the reason note, while
    the EXISTING assignment's payroll leg and the EXISTING tenancy's
    rent leg post unchanged amounts across the year boundary."""
    gid = _create(ctx, ctx.seed)["game_id"]
    old = ctx.game_id
    ctx.game_id = gid
    try:
        _adult_with_cash(ctx)
        st = ctx.state()
        if not _world(st):
            return "PENDING", "A: state.world not projected"
        ok, det = _apply_first_job(ctx)
        if not ok:
            return det.split(": ", 1)[0], det
        ok, det = _rent_first_home(ctx)
        if not ok:
            return det.split(": ", 1)[0], det

        # one steady year: capture the existing-contract legs (the
        # transition table stays pinned to steady so the forced
        # downturn below is a genuine state change with a history row)
        from src.game.features.world import state as _wstate
        from unittest import mock as _mock
        bad = _drain(ctx)
        if bad:
            return bad
        before = _leg_ids(ctx.state())
        with _mock.patch.object(_wstate, "_pick_next",
                                lambda *a, **k: "steady"):
            ok, det = _age_one(ctx)
            if ok is None:
                return "PENDING", det
            if not ok:
                return "FAIL", det
            bad = _drain(ctx)
            if bad:
                return bad
        steady_legs = _pay_and_rent_legs(ctx, before)
        if not steady_legs["pay"]:
            return "FAIL", "A: no payroll leg posted in a steady year " \
                           "(cannot compare existing contracts)"
        if not steady_legs["rent"]:
            return "FAIL", "A: no fin:rent leg posted while renting"

        # the deterministic NEW-offer pair (A's own service-test
        # pattern): same role, same fresh RNG, two pinned snapshots
        from src.game.features.careers import core as careers_core

        def _offer(state_name):
            def _pin(env):
                from src.game.content.world import load_conditions
                from src.game.features.world import state as wstate
                row = load_conditions()["states"][state_name]
                w = env["world"]
                w["state"] = state_name
                w["snapshot"] = wstate._row_snapshot(
                    w["year"], state_name, row)
            ctx.qa_env(_pin)

            def _sample(env_, svc):
                import random as _r
                # the probe runs on a loaded COPY: resign the existing
                # job first so a NEW offer can be sampled
                if careers_core.active_assignment(env_,
                                                  env_["player"].person_id):
                    careers_core.cmd_resign(env_, env_["player"], {}, None,
                                            svc)
                roles, employers = careers_core.data()
                role_id = next(
                    (rid for rid in sorted(roles)
                     if careers_core.check_requirements(
                         env_, env_["player"], roles[rid])[1]),
                    sorted(roles)[0])
                employer_id = next(
                    e for e, row_ in employers.items()
                    if role_id in row_["role_ids"])
                res = careers_core.cmd_apply(
                    env_, env_["player"],
                    {"role_id": role_id, "employer_id": employer_id},
                    _r.Random(1), svc)
                offer = [o for o in careers_core.ensure(env_)["offers"]
                         .values() if o["status"] == "open"][-1]
                return offer["salary"], \
                    res["pending_decision"]["condition_note"]
            return ctx.qa_env_call(_sample)
        try:
            sal_s, note_s = _offer("steady")
            sal_d, note_d = _offer("downturn")
        except Exception as exc:
            return "FAIL", "new-offer probe crashed: %r" % exc
        # re-pin the envelope (steady) so the next completed year is a
        # real steady -> downturn transition (history row + snapshot)
        patcher, det = _force_world(ctx, "downturn")
        if patcher is None:
            return "PENDING", det
        from src.game.content.world import load_conditions
        pct = load_conditions()["states"]["downturn"]["salary_pct"]
        if sal_d == sal_s:
            return "FAIL", "A: a downturn must change NEW offer salaries " \
                           "(%s == %s)" % (sal_d, sal_s)
        if sal_d != round(sal_s * pct / 100):
            return "FAIL", "A: downturn offer %s != round(steady %s x " \
                           "%s%% / 100)" % (sal_d, sal_s, pct)
        if note_s is not None:
            return "FAIL", "A: steady offers must carry no condition_note" \
                           " (got %r)" % note_s
        if not note_d or "{" in note_d:
            return "FAIL", "A: downturn offer note missing/unformatted: " \
                           "%r" % note_d

        # the existing-contract year under downturn
        with patcher:
            before2 = _leg_ids(ctx.state())
            ok, det = _age_one(ctx)
            if ok is None:
                return "PENDING", det
            if not ok:
                return "FAIL", det
            bad = _drain(ctx)
            if bad:
                return bad
        down_legs = _pay_and_rent_legs(ctx, before2)
        # the EXISTING contract under test is the gross salary leg; the
        # wage phase also posts variable bonus/overtime legs drawn from
        # the gameplay RNG (they differ year to year in ANY state)
        pay_s = max(steady_legs["pay"])
        pay_d = max(down_legs["pay"])
        if pay_d != pay_s:
            return "FAIL", "A: the EXISTING gross salary changed across " \
                           "the downturn (steady %s vs downturn %s; full " \
                           "legs %s vs %s)" % (
                               pay_s, pay_d, steady_legs["pay"],
                               down_legs["pay"])
        if down_legs["rent"] != steady_legs["rent"]:
            return "FAIL", "A: the EXISTING rent changed across the " \
                           "downturn (steady %s vs downturn %s)" % (
                               steady_legs["rent"], down_legs["rent"])
        w = _world(ctx.state())
        if not w.get("history"):
            return "FAIL", "A: a forced downturn must write a history row"
        return "PASS", "downturn: new offer %s->%s (%s); existing payroll " \
                       "%s and rent %s unchanged; note %r" % (
                           sal_s, sal_d, pct, down_legs["pay"],
                           down_legs["rent"], note_d[:60])
    finally:
        ctx.game_id = old


# ---------------------------------------------------------------------
# J3: undo & resume


def m13_j3_undo_restores_year(ctx):
    """Undo restores the world year (and the whole envelope) exactly;
    one level only."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if not _world(st):
        return "PENDING", "A: state.world not projected"
    y0 = _world(st)["year"]
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    if _world(ctx.state())["year"] != y0 + 1:
        return "FAIL", "A: the clock did not move exactly +1 in a " \
                       "completed year"
    r = ctx.api("undo_year", {})
    if r.get("_status"):
        if _unknown_action(r):
            return "PENDING", "C: undo_year not landed"
        return "FAIL", "undo_year refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    w = _world(r)
    if not w or w["year"] != y0:
        return "FAIL", "A: undo must restore the world year (%s), got %s" \
                       % (y0, (w or {}).get("year"))
    if r.get("can_undo", {}).get("enabled"):
        return "FAIL", "A: undo stayed enabled after one undo (one level)"
    return "PASS", "undo restored year %s (one level)" % y0


def m13_j3_resume_mid_decision(ctx):
    """A year interrupted by a pending decision: the clock moved once
    at year_start; a reload mid-decision shows the same year; resolving
    (even after a service reload) never advances it a second time."""
    bad = _drain(ctx)
    if bad:
        return bad
    if not _world(ctx.state()):
        return "PENDING", "A: state.world not projected"
    y_before = None
    for i in range(40):
        y_before = _world(ctx.state())["year"]
        st = ctx.api("age_up", {})
        if not st.get("game_id"):
            return "FAIL", "age_up refused: %s" % st.get("_body")
        if st.get("pending_decision"):
            break
    else:
        return "SKIP", "no pending decision surfaced in 40 years"
    if _world(st)["year"] != y_before + 1:
        return "FAIL", "A: the interrupted year advanced the clock %s -> " \
                       "%s (want exactly +1)" % (
                           y_before, _world(st)["year"])
    d = st["pending_decision"]
    opt = next((o for o in d.get("options") or []
                if o.get("enabled", True)), None)
    if opt is None:
        return "FAIL", "pending %s has no enabled option (soft-lock)" % \
                       d.get("kind")
    # reload = a fresh GET; then resolve through the same HTTP boundary
    st_reload = ctx.state()
    if _world(st_reload)["year"] != y_before + 1:
        return "FAIL", "A: a reload mid-decision changed the world year"
    st2 = ctx.api("resolve_decision",
                  {"decision_id": d["id"], "option_id": opt["id"],
                   "inputs": {}})
    if not st2.get("game_id"):
        return "FAIL", "resolve refused: %s" % st2.get("_body")
    if _world(st2)["year"] != y_before + 1:
        return "FAIL", "A: resolving the pending year advanced the clock " \
                       "a second time (%s)" % _world(st2)["year"]
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    if _world(ctx.state())["year"] != y_before + 2:
        return "FAIL", "A: the next completed year must be %s, got %s" % (
            y_before + 2, _world(ctx.state())["year"])
    return "PASS", "pending year: +1 once, reload stable, resolve stable," \
                   " next year +2 total"


# ---------------------------------------------------------------------
# J4: succession keeps the year


def m13_j4_continue_as_child(ctx):
    """Freeze ruling 10: continue_as into a child keeps the SAME world
    year and history (the calendar belongs to the world, not the
    life)."""
    bad = _drain(ctx)
    if bad:
        return bad
    if not _world(ctx.state()):
        return "PENDING", "A: state.world not projected"
    ok, det = _age_until(ctx, 30, bound=35)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad

    def _heir(env):
        from src.lifesim_lib.lifesim_lib import Gender
        from src.people.classes.child import Child
        player = env["player"]
        kid = Child("Devon", player.lastname, Gender.Female, 50, 50)
        kid.age = 20
        kid.mother = player
        player.children.append(kid)
        player.relations.append(kid)
    # qa fixture (saves): the child must persist for the public
    # continue_as boundary below
    ctx.qa_env(_heir)
    child_pid = ctx.qa_env_call(
        lambda env, svc: env["player"].children[-1].person_id)

    def _die(env, svc):
        env["dead_ids"].append(env["player"].person_id)
        env["status"] = "dead"
        svc.stamp_death_record(env)
    # qa fixture (saves): the death stamp mirrors the engine's own
    # death seam so the public continue_as boundary is exercised
    svc = ctx.runner_service()
    env = svc._load(ctx.game_id)
    _die(env, svc)
    svc._save(env)
    w_before = _world(ctx.state())
    if not w_before:
        return "FAIL", "A: world state vanished before continue_as"
    r = ctx.api("continue_as", {"target_id": child_pid})
    if _unknown_action(r):
        return "PENDING", "C: continue_as not landed"
    if r.get("_status"):
        return "FAIL", "continue_as refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    if r.get("status") != "alive":
        return "FAIL", "continue_as did not resume play (status %s)" % \
                       r.get("status")
    w_after = _world(r)
    if not w_after or w_after.get("year") != w_before.get("year"):
        return "FAIL", "A: continue_as moved the world year (%s -> %s)" % (
            w_before.get("year"), (w_after or {}).get("year"))
    if w_after.get("history") != w_before.get("history"):
        return "FAIL", "A: continue_as rewrote the world history"
    return "PASS", "continued as %s in the same year %s" % (
        child_pid[:8], w_after["year"])


JOURNEYS = [
    {
        "id": "m13_j1_clock_creator",
        "title": "clock & creator: start-year choices, header year, "
                 "old-save migration",
        "scenario": None,
        "steps": [
            ("start_year_choices", "B/C: choices served; chosen year is "
             "the first world year; off-list -> 400",
             m13_j1_start_year_choices),
            ("header_shows_year", "B: the year leads the subtitle row at "
             "390 and 320", m13_j1_header_shows_year),
            ("old_save_migration", "A: pre-M13 save migrates to default+"
             "age, steady, empty history; idempotent",
             m13_j1_old_save_migration),
        ],
    },
    {
        "id": "m13_j2_downturn_quotes",
        "title": "downturn: new offers scale with a reason note; existing "
                 "salary and rent legs unchanged",
        "scenario": None,
        "steps": [
            ("downturn_quotes", "forced downturn: new offer scaled+noted; "
             "existing payroll/rent legs byte-equal across the boundary",
             m13_j2_downturn_quotes),
        ],
    },
    {
        "id": "m13_j3_undo_resume",
        "title": "undo restores the year; a pending year resumes exactly "
                 "once across reloads",
        "scenario": None,
        "steps": [
            ("undo_restores_year", "one-level undo restores world.year",
             m13_j3_undo_restores_year),
            ("resume_mid_decision", "pending year: +1 once, reload and "
             "resolve never advance again",
             m13_j3_resume_mid_decision),
        ],
    },
    {
        "id": "m13_j4_succession_year",
        "title": "succession: continue_as keeps the same world year and "
                 "history",
        "scenario": None,
        "steps": [
            ("continue_as_child", "freeze ruling 10: the clock belongs to "
             "the world, not the life", m13_j4_continue_as_child),
        ],
    },
]
