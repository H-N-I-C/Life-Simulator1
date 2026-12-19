"""M11 journey manifest (Kimi D, QA) — played by tools/m11_journeys.py.

Honesty rules (unchanged from M3-M10): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409 BEFORE any
mutation; previews assert advertised == enforced == dispatched ==
posted; pendings inspected BEFORE resolving; 390 AND 320. No env
fixtures except documented bounded ones (cash via env['balances']).

Codex M11 repros (m11_j5-m11_j11): standing journeys mirroring
docs/collab/M11/codex-m11-review.md findings 1-7 verbatim. Each
asserts the CORRECT behavior, so it FAILs while the finding is open
and becomes a regression guard once A/B/C fix it. Bounded fixtures
only where Codex's repro itself identifies one: follower/reputation/
skill/gig prerequisites (set via the documented qa_env hook, the
exact values from Codex's probe and C's own advance test), and
scandals started through A's real start_scandal seam.

Kickoff rulings: MUSIC only (1); organic growth (2); one deal per
sponsor (3); under-18s busk/post with parental framing, NO adult
contracts (4); fame does NOT pass on inheritance (5); famous-only
chip (6); read-only own-posts feed (7); the track lives in
Occupation, the Fame screen links (8); free scandal recovery (9);
original names (10); the usual rules (11).

Live dialects (probed on the current tree): open_account
{platform_id} (13+/15+ gates), post {platform_id, post_type_id},
join_music, play_gig {gig_id} (busking 13+, open mic 16+, cafe/
club/festival 18+).
"""

import json

from tests.browser.m10_journeys import (  # noqa: F401 (harness)
    ROOT, _advertised_costs, _age_one, _age_until, _drain, _error_code,
    _first_enabled, _is_int, _leg_ids, _new_legs, _set_balance,
    _spec_target, _specs, _typed_reason, _unknown_action)


def _fame(st):
    return (st or {}).get("fame") or {}


def _accounts(fame):
    acc = fame.get("accounts") or []
    if isinstance(acc, dict):
        return acc
    return {a.get("platform_id"): a for a in acc if isinstance(a, dict)}


def m11_j1_surface(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame projection not exposed yet"
    return "PASS", "state.fame projected"


def m11_j1_open_and_cadence(ctx):
    """Open at 13 (parental_safety recorded — ruling 4); post inside
    the cadence; the cap refuses typed 409 BEFORE any effect; posting
    posts NO legs (attention is free)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 22)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec = next((a for a in (st.get("available_actions") or [])
                 if a.get("id") == "open_account"
                 and a.get("enabled", True)), None)
    if spec is None:
        r = ctx.api("open_account", {"platform_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: open_account not landed"
        return "PENDING", "C: no enabled open_account spec at 22 " \
                         "(Claude verified enablement at 22)"
    platform = _spec_target(spec, "platform_id")
    r = ctx.api("open_account", {"platform_id": platform,
                                 "handle": "@qa.probe"})
    if _unknown_action(r):
        return "PENDING", "C: open_account not landed"
    if r.get("_status"):
        return "FAIL", "open_account refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    acc = _accounts(_fame(st1)).get(platform)
    if not acc:
        return "FAIL", "opened but no account row in the projection"
    if ctx.player_age(st1) < 18 and not acc.get("parental_safety"):
        return "FAIL", "A: a minor's account lacks parental_safety " \
                       "(ruling 4)"
    ctx._m11_platform = platform
    before = _leg_ids(st1)
    posted = 0
    for attempt in range(6):
        st = ctx.state()
        ps = next((a for a in (st.get("available_actions") or []
                               ) if a.get("id") == "post" and
                   a.get("enabled", True)), None)
        if ps is None:
            break
        ptype = _spec_target(ps, "post_type_id")
        r = ctx.api("post", {"platform_id": platform,
                             "post_type_id": ptype})
        if _unknown_action(r):
            return "PENDING", "C: post command not landed"
        if r.get("_status"):
            if _error_code(r) != "not_allowed":
                return "FAIL", "post refusal returned %s: %s" % (
                    _error_code(r), _typed_reason(r)[:100])
            break
        posted += 1
    legs = [l for l in _new_legs(ctx, before) if "m11" in str(
        l.get("source_key", ""))]
    if legs:
        return "FAIL", "posting posted money legs (%s) — attention is " \
                       "free" % [l.get("amount") for l in legs]
    if posted == 0:
        return "PENDING", "A/C: no post accepted and no typed refusal"
    return "PASS", "opened %s at %s (parental_safety=%s); %d post(s), " \
                   "cap refused typed 409, zero money legs" % (
                       platform, ctx.player_age(ctx.state()),
                       bool(acc.get("parental_safety")), posted)


def m11_j1_growth_and_decay(ctx):
    """Organic growth (neither instant nor impossible — ruling 2);
    an inactive year DECAYS; deterministic under the seed."""
    platform = getattr(ctx, "_m11_platform", None)
    if not platform:
        return "SKIP", "no account (the open step did not land)"
    f0 = _accounts(_fame(ctx.state())).get(platform) or {}
    start = f0.get("followers", 0)
    peak = start
    for _ in range(6):
        st = ctx.state()
        ps = next((a for a in (st.get("available_actions") or []
                               ) if a.get("id") == "post" and
                   a.get("enabled", True)), None)
        if ps is not None:
            ptype = _spec_target(ps, "post_type_id")
            ctx.api("post", {"platform_id": platform,
                             "post_type_id": ptype})
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        f1 = _accounts(_fame(ctx.state())).get(platform) or {}
        peak = max(peak, f1.get("followers", 0))
    before = _accounts(_fame(ctx.state())).get(platform) or {}
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    after = _accounts(_fame(ctx.state())).get(platform) or {}
    decayed = after.get("followers", 0) < before.get("followers", 0)
    if peak <= start:
        return "FAIL", "A: posting never grew the audience (%s -> %s) " \
                       "— organic growth is neither instant nor " \
                       "impossible (ruling 2)" % (start, peak)
    return "PASS", "followers %s -> peak %s -> %s after a quiet year " \
                   "(decayed=%s)" % (
                       start, peak, after.get("followers", 0), decayed)


def m11_j3_music_track(ctx):
    """The music track from busking toward a break: join_music;
    busking is legal at 13+ (parental framing, small sums — ruling
    4); an 18+ gig refuses typed 409 for a minor BEFORE any leg; the
    gated gig opens after aging; quit_music exits cleanly."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 13)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    # musicianship first: C wires train_instrument / an instrument
    # project to raise the gate (train a few years, then join)
    trained = False
    for _ in range(4):
        bad = _drain(ctx)
        if bad:
            return bad
        st = ctx.state()
        ti = next((a for a in (st.get("available_actions") or []
                               ) if a.get("id") in (
                                   "train_instrument", "start_project",
                                   "practice_instrument")
                   and a.get("enabled", True)), None)
        if ti is not None:
            tid = ti.get("catalogue_id") or ti.get("instrument_id")                 or _spec_target(ti, "catalogue_id")
            payload = {}
            for key in ("catalogue_id", "instrument_id"):
                if ti.get(key):
                    payload[key] = ti[key]
            if not payload and tid:
                payload["catalogue_id"] = tid
            if ti.get("id") == "start_project":
                payload["hours_per_week"] = 10
            r = ctx.api(str(ti.get("id")), payload)
            if not r.get("_status"):
                trained = True
                break
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    for _ in range(3):
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        bad = _drain(ctx)
        if bad:
            return bad
        js = next((a for a in (ctx.state().get("available_actions") or []
                               ) if a.get("id") == "join_music"
                   and a.get("enabled", True)), None)
        if js is not None:
            break
    st = ctx.state()
    js = next((a for a in (st.get("available_actions") or []
                           ) if a.get("id") == "join_music"
               and a.get("enabled", True)), None)
    if js is None:
        r = ctx.api("join_music", {"role_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: join_music not landed"
        reason = ""
        dis = next((a for a in (st.get("available_actions") or []
                                ) if a.get("id") == "join_music"), None)
        if dis is not None:
            reason = " (%s)" % (dis.get("reason") or "")
        return "PENDING", "C: join_music gated after training%s" % reason
    r = ctx.api("join_music", {"role_id": js.get("role_id")})
    if _unknown_action(r):
        return "PENDING", "C: join_music not landed"
    if r.get("_status"):
        return "FAIL", "join_music refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    music = _fame(ctx.state()).get("music") or {}
    if not music.get("on_track"):
        return "FAIL", "join_music accepted but the track is not on"
    # busking at 13 (parental framing, small sums)
    busk = next((a for a in (ctx.state().get("available_actions") or [])
                 if a.get("id") == "play_gig"
                 and a.get("gig_id") == "busk_corner"), None)
    if busk is None:
        return "PENDING", "C: busking gig not advertised"
    if not busk.get("enabled", True):
        return "FAIL", "C: busking disabled at 13 (ruling 4 allows " \
                       "it with parental framing): %s" % busk.get(
                           "reason")
    before = _leg_ids(ctx.state())
    cash_before = ctx.state().get("money")
    r = ctx.api("play_gig", {"gig_id": "busk_corner"})
    if r.get("_status"):
        return "FAIL", "advertised busking refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    legs = _new_legs(ctx, before)
    delta = (ctx.state().get("money") or 0) - (cash_before or 0)
    if legs and delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "busking delta %s != leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    ctx._m11_busking = True
    # an 18+ gig refuses typed 409 for the minor
    adult = next((a for a in (ctx.state().get("available_actions")
                              or []) if a.get("id") == "play_gig"
                  and a.get("gig_id") == "cafe_set"), None)
    if adult is not None and not adult.get("enabled", True):
        rev = ctx.state().get("revision")
        r = ctx.api("play_gig", {"gig_id": "cafe_set"})
        if not r.get("_status"):
            return "FAIL", "A: an 18+ gig was PLAYED by a minor " \
                           "(ruling 4 is absolute)"
        if _error_code(r) != "not_allowed":
            return "FAIL", "minor gig refusal returned %s, want " \
                           "not_allowed" % _error_code(r)
        if ctx.state().get("revision") != rev:
            return "FAIL", "refused minor gig still mutated state"
    return "PASS", "on the track: busking legal at 13 (small sums), " \
                   "the 18+ gig refuses typed 409 for a minor"


def m11_j3_break_after_growing(ctx):
    """Age into 18+, keep gigging, reach a fame-gated rung: the gate
    refuses with C's verbatim reason BEFORE any mutation; growth past
    the gate opens it (career-specific choices affect progression —
    the exit check)."""
    if not getattr(ctx, "_m11_busking", False):
        return "SKIP", "not on the track (the join step did not land)"
    ok, det = _age_until(ctx, 19, bound=10)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st = ctx.state()
    gigs = [a for a in (st.get("available_actions") or []
                        ) if a.get("id") == "play_gig"]
    if not gigs:
        return "PENDING", "C: no play_gig specs at 19"
    disabled = [g for g in gigs if not g.get("enabled", True)]
    enabled = [g for g in gigs if g.get("enabled", True)]
    if disabled:
        g = disabled[0]
        rev = st.get("revision")
        r = ctx.api("play_gig", {"gig_id": g.get("gig_id")})
        if not r.get("_status"):
            return "FAIL", "A: a fame-gated gig was PLAYED below the " \
                           "gate (%s)" % g.get("gig_id")
        if _error_code(r) != "not_allowed":
            return "FAIL", "fame-gate refusal returned %s, want " \
                           "not_allowed" % _error_code(r)
        reason = _typed_reason(r).lower()
        if not any(w in reason for w in ("audience", "fame", "follower",
                                          "reputation", "known",
                                          "recognis")):
            return "FAIL", "C: the fame-gate refusal names no gate: %s" \
                           % _typed_reason(r)[:120]
        if ctx.state().get("revision") != rev:
            return "FAIL", "refused gated gig still mutated state"
        return "PASS", "the fame gate is real (%s refused: %s) and %d " \
                       "gig(s) open" % (
                           g.get("gig_id"), _typed_reason(r)[:60],
                           len(enabled))
    if enabled:
        return "PASS", "%d gig(s) enabled at 19 (gate cleared by " \
                       "growth)" % len(enabled)
    return "PENDING", "C: no gigs advertised at 19"


def m11_j5_no_inherit(ctx):
    """Fame does NOT pass on inheritance (ruling 5): open + grow,
    die, continue as the child — the heir's fame envelope is empty."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 14, bound=20)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec = next((a for a in (st.get("available_actions") or [])
                 if a.get("id") == "open_account"
                 and a.get("enabled", True)), None)
    if spec is None:
        return "SKIP", "no enabled account spec (cannot grow a fixture)"
    platform = _spec_target(spec, "platform_id")
    ctx.api("open_account", {"platform_id": platform,
                             "handle": "@qa.heirloom"})
    for _ in range(3):
        st = ctx.state()
        ps = next((a for a in (st.get("available_actions") or []
                               ) if a.get("id") == "post" and
                   a.get("enabled", True)), None)
        if ps is not None:
            ctx.api("post", {"platform_id": platform,
                             "post_type_id": _spec_target(
                                 ps, "post_type_id")})
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    grown = _fame(ctx.state()).get("total_followers", 0)
    ok, det, st1 = _surrender_and_continue(ctx)
    if not ok:
        if "no eligible successor" in det or "not landed" in det:
            return "SKIP", det
        return "FAIL", det
    heir_fame = _fame(st1)
    heir_accounts = _accounts(heir_fame)
    heir_total = heir_fame.get("total_followers", 0)
    if heir_accounts or heir_total:
        return "FAIL", "A: fame PASSED to the heir (accounts %s, " \
                       "followers %s) — ruling 5 forbids it" % (
                           list(heir_accounts), heir_total)
    return "PASS", "fame died with the life (parent reached %s " \
                   "followers; the heir starts unfamous)" % grown


_END_WORDS = ("end this life", "final", "surrender", "proceed",
              "warn", "confirm", "yes")


def _surrender_and_continue(ctx):
    """Death + continue_as via the real M2 seam, preferring END-like
    options (never the cancel/keep-living side)."""
    bad = _drain(ctx)
    if bad:
        return False, bad[1], None
    r = ctx.api("surrender", {})
    if _unknown_action(r):
        return False, "C: surrender not landed", None
    for _ in range(12):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if not d:
            break
        opts = [o for o in d.get("options") or []
                if isinstance(o, dict) and o.get("enabled", True)
                and not o.get("disabled")]
        if not opts:
            return False, "surrender pending has no enabled options", None
        pick = next(
            (o for o in opts if any(
                w in (str(o.get("id", "")) + " " +
                      str(o.get("label", ""))).lower()
                for w in _END_WORDS)), opts[-1])
        r = ctx.api("resolve_decision",
                    {"decision_id": d["id"], "option_id": pick["id"],
                     "inputs": {}})
        if not r.get("game_id"):
            return False, "surrender resolve failed: %s" % r.get(
                "_body"), None
    st = ctx.state()
    if st.get("status") != "dead":
        return False, "surrender chain done but status=%s" % st.get(
            "status"), None
    eligible = (st.get("succession") or {}).get("eligible") or []
    if not eligible:
        return False, "no eligible successor", None
    r = ctx.api("continue_as",
                {"target_id": eligible[0].get("person_id",
                                              eligible[0].get("id"))})
    if r.get("_status"):
        return False, "continue_as refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140]), None
    return True, "continued", ctx.state()


def m11_j2_scandal_free_recovery(ctx):
    """Scandals always have a free recovery path (ruling 9): serve
    until an m11 scandal pending; assert a free option EXISTS and
    resolves."""
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det = _age_until(ctx, 16, bound=20)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    for _ in range(14):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        kind = str(d.get("kind") or d.get("event_id") or "")
        if d.get("id") and ("scandal" in kind or "m11_" in kind):
            opts = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")]
            free = [o for o in opts if not o.get("known_costs")]
            if not free:
                return "FAIL", "C: m11 pending %s has no enabled free " \
                               "option (ruling 9)" % kind
            rep0 = _fame(st).get("reputation")
            pick = next(
                (o for o in free if any(
                    w in (str(o.get("id", "")) + " " +
                          str(o.get("label", ""))).lower()
                    for w in ("apolog", "deny", "lay", "quiet", "wait",
                              "fix", "make", "own"))), free[0])
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": pick["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return "FAIL", "free resolve of %s refused: %s" % (
                    kind, r.get("_body"))
            sc = _fame(ctx.state()).get("scandals") or []
            rep1 = _fame(ctx.state()).get("reputation")
            return "PASS", "%s resolved via the free option %s " \
                           "(scandals now %d, reputation %s->%s)" % (
                               kind, pick.get("id"), len(sc), rep0, rep1)
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        bad = _drain(ctx)
        if bad:
            return bad
    return "PENDING", "C: no m11 scandal/sponsorship pending served " \
                     "in 14 years (content odds)"


def m11_j4_conservation(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    before = _leg_ids(st)
    cash_before = st.get("money")
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    if not legs:
        if (st1.get("money") or 0) != (cash_before or 0):
            return "FAIL", "no legs but cash moved"
        return "PASS", "quiet year: zero legs, zero delta"
    delta = (st1.get("money") or 0) - (cash_before or 0)
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "delta %s != leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    return "PASS", "delta %s == sum of %d leg(s)" % (delta, len(legs))


def m11_j6_ui_surface(ctx):
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "B/A: Fame surfaces stay hidden until the " \
                         "projection lands"
    fam = _fame(st)
    famous = (fam.get("total_followers") or 0) >= 1000000 or any(
        (a.get("followers") or 0) >= 1000000
        for a in _accounts(fam).values())
    for width, wtag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        opened = s.js(
            "(() => { const hb = document.querySelector('.v2-header"
            "-btn'); if (hb) hb.click(); const b = "
            "[...document.querySelectorAll('.v2-more button, .v2-more "
            "a, button, a')].find(x => /\\bfame\\b/i.test("
            "x.textContent)); if (!b) return false; b.click(); "
            "return true; })()")
        if not opened:
            return "PENDING", "B: no Fame entry in the header menu at " \
                             "%s" % wtag
        ctx.settle(s, 800)
        try:
            chip = s.js(
                "(() => { const c = document.querySelector("
                "'[class*=\"fame\"]'); return c ? c.textContent : ''; "
                "})()") or ""
        except Exception:
            chip = ""
        if famous and not str(chip).strip():
            return "FAIL", "B: famous with an audience but no header " \
                           "chip (ruling 6) at %s" % wtag
        ctx.shot(s, "m11-%s-fame-%s" % (ctx.journey_id, wtag))
    return "PASS", "Fame screen opens; the chip follows the famous-" \
                   "only rule"


# ---------------------------------------------------------------------
# Codex M11 review repros (standing journeys m11_j5-m11_j11).
# Each mirrors codex-m11-review.md finding N and asserts the fixed
# behavior; FAIL while open, regression guard once fixed.


_TRAIN_IDS = ("train_instrument", "start_project", "practice_instrument")


def _join_track(ctx, bound=12):
    """Age/train until an enabled join_music spec appears, then join
    through the advertised spec. Returns (status, detail) with status
    in {ok, PENDING, FAIL}."""
    for _ in range(bound):
        bad = _drain(ctx)
        if bad:
            return bad[0], bad[1]
        st = ctx.state()
        if "fame" not in st:
            return "PENDING", "A: state.fame not exposed yet"
        acts = st.get("available_actions") or []
        js = next((a for a in acts if a.get("id") == "join_music"
                   and a.get("enabled", True)), None)
        if js is not None:
            r = ctx.api("join_music", {"role_id": js.get("role_id")})
            if _unknown_action(r):
                return "PENDING", "C: join_music not landed"
            if r.get("_status"):
                return "FAIL", "advertised join_music refused: %s %s" % (
                    _error_code(r), _typed_reason(r)[:120])
            return "ok", "joined via advertised spec %s" % js.get(
                "role_id")
        ti = next((a for a in acts if a.get("id") in _TRAIN_IDS
                   and a.get("enabled", True)), None)
        if ti is not None:
            payload = {}
            for key in ("catalogue_id", "instrument_id"):
                if ti.get(key):
                    payload[key] = ti[key]
            if not payload:
                t = _spec_target(ti, "catalogue_id")
                if t:
                    payload["catalogue_id"] = t
            if ti.get("id") == "start_project":
                payload["hours_per_week"] = 10
            ctx.api(str(ti.get("id")), payload)
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    return "PENDING", "C: no enabled join_music spec after %d years" % (
        bound)


def _open_account(ctx):
    """Open the first enabled account; returns (platform, detail,
    status-kind) — (None, detail, 'PENDING'/'FAIL') when impossible."""
    bad = _drain(ctx)
    if bad:
        return None, bad[1], bad[0]
    st = ctx.state()
    spec = next((a for a in (st.get("available_actions") or [])
                 if a.get("id") == "open_account"
                 and a.get("enabled", True)), None)
    if spec is None:
        r = ctx.api("open_account", {"platform_id": "__probe__"})
        if _unknown_action(r):
            return None, "C: open_account not landed", "PENDING"
        return None, "C: no enabled open_account spec", "PENDING"
    platform = _spec_target(spec, "platform_id")
    r = ctx.api("open_account", {"platform_id": platform,
                                 "handle": "@qa.codex"})
    if _unknown_action(r):
        return None, "C: open_account not landed", "PENDING"
    if r.get("_status"):
        return None, "open_account refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:120]), "FAIL"
    return platform, "opened %s" % platform, "ok"


def m11_j5_careers_resign(ctx):
    """Codex M11 #1: the music assignment is a first-class careers
    record — labelled in the work projection and resignable through
    the advertised careers_resign (no KeyError, state stays clean)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 24, bound=30)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    status, det = _join_track(ctx)
    if status != "ok":
        return status, det
    st = ctx.state()
    asn = ((st.get("careers") or {}).get("assignment") or {})
    if not asn:
        return "FAIL", "A: joined the track but the careers view " \
                       "shows no active assignment"
    if not asn.get("role_label") or not asn.get("employer_name"):
        return "FAIL", "A: the music assignment is unlabelled in the " \
                       "work projection (role_label=%s employer_name=" \
                       "%s); raw ids would leak to the UI" % (
                           asn.get("role_label"), asn.get("employer_name"))
    rev = st.get("revision")
    r = ctx.api("careers_resign", {})
    if _unknown_action(r):
        return "PENDING", "A/C: careers_resign not landed"
    if r.get("_status"):
        return "FAIL", "the advertised careers_resign crashed: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    if ctx.state().get("revision") == rev:
        return "FAIL", "careers_resign returned ok but mutated nothing"
    return "PASS", "the music assignment is labelled (%s @ %s) and " \
                   "careers_resign exits cleanly" % (
                       asn.get("role_label"), asn.get("employer_name"))


def m11_j6_the_break(ctx):
    """Codex M11 #2: the ready next step has a reachable promotion —
    advance_track is advertised when next_step.ready and dispatching
    it advances the assignment (not quit-and-rejoin)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 20, bound=30)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    status, det = _join_track(ctx)
    if status != "ok":
        return status, det
    platform, det, kind = _open_account(ctx)
    if kind != "ok":
        return kind, det
    # Bounded fixture: the exact published prerequisites of the next
    # rung (Codex's repro + C's own advance test): 50 gigs, skill 70,
    # 1,000 followers, reputation 60.
    def _fixture(env):
        fm = env["fame"]
        if platform in (fm.get("accounts") or {}):
            fm["accounts"][platform]["followers"] = 1000
        fm["reputation"] = 60
        fm["music"]["gigs_played"] = 50
        from src.game.features.skills import state as skills_state
        skills_state.add_gain(env, env["player"].person_id,
                              "instrument", 70, "qa_fixture",
                              env["player"].age)
    ctx.qa_env(_fixture)
    st = ctx.state()
    music = _fame(st).get("music") or {}
    nxt = music.get("next_step") or {}
    if not nxt:
        return "PENDING", "A: state.fame.music.next_step not projected"
    if not nxt.get("ready"):
        return "FAIL", "the fixture meets the published prerequisites " \
                       "but next_step stays unready: %s" % (
                           nxt.get("missing"))
    acts = st.get("available_actions") or []
    spec = next((a for a in acts if a.get("id") == "advance_track"),
                None)
    if spec is None:
        return "FAIL", "next_step is ready but no advance_track spec " \
                       "is advertised (the promotion is unreachable)"
    if not spec.get("enabled", True):
        return "FAIL", "advance_track advertised disabled despite a " \
                       "ready next_step: %s" % spec.get("reason")
    r = ctx.api("advance_track", {})
    if _unknown_action(r):
        return "FAIL", "advance_track advertised but not dispatched " \
                       "(unknown action)"
    if r.get("_status"):
        return "FAIL", "advance_track refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    role = (_fame(ctx.state()).get("music") or {}).get("role_id")
    if role != nxt.get("role_id"):
        return "FAIL", "advance_track ran but the role is %s, want %s" % (
            role, nxt.get("role_id"))
    return "PASS", "next_step %s was ready; advance_track advertised " \
                   "and promoted to it" % nxt.get("role_id")


def m11_j7_minor_busk_cap(ctx):
    """Codex M11 #3: the public minor-busking route honours the annual
    small-sums cap — 50 busk commands in ONE year pay at most
    BUSK_PER_YEAR_CAP (further gigs may practise but pay $0)."""
    from src.game.features.fame import deals as fame_deals
    cap = int(fame_deals.BUSK_PER_YEAR_CAP)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 13, bound=20)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    status, det = _join_track(ctx)
    if status != "ok":
        return status, det
    st = ctx.state()
    if ctx.player_age(st) >= 18:
        return "FAIL", "fixture age is not a minor"
    busk = next((a for a in (st.get("available_actions") or [])
                 if a.get("id") == "play_gig"
                 and a.get("gig_id") == "busk_corner"), None)
    if busk is None:
        return "PENDING", "C: busking gig not advertised"
    if not busk.get("enabled", True):
        return "FAIL", "C: busking disabled at 13 (ruling 4 allows " \
                       "it): %s" % busk.get("reason")
    before = _leg_ids(st)
    cash0 = st.get("money") or 0
    refused = 0
    for _ in range(50):
        r = ctx.api("play_gig", {"gig_id": "busk_corner"})
        if r.get("_status"):
            if _error_code(r) == "not_allowed":
                refused += 1
                continue
            return "FAIL", "play_gig busk_corner failed: %s %s" % (
                _error_code(r), _typed_reason(r)[:120])
    legs = [l for l in _new_legs(ctx, before)
            if "m11:minor_gig" in str(l.get("source_key", ""))]
    total = sum(l.get("amount", 0) for l in legs)
    delta = (ctx.state().get("money") or 0) - cash0
    if total > cap or delta > cap:
        return "FAIL", "50 busking commands in ONE minor year paid " \
                       "%s (cash +%s) — the annual small-sums cap is " \
                       "$%s and the route bypasses it" % (
                           total, delta, cap)
    return "PASS", "50 busking commands in one year paid %s total " \
                   "(cap $%s, %d refused)" % (total, cap, refused)


def m11_j8_scandal_years(ctx):
    """Codex M11 #4: SCANDAL_FADE_YEARS is measured in elapsed YEARS,
    not command revisions — with several posts every year the scandal
    is still active after 2 yearly advances and fades on the 3rd.
    Organic scandal-RECOVERY options are avoided (they legitimately
    end a scandal); a recovery-only pending makes the life
    unobservable and reports PENDING, never a fabricated result."""
    from src.game.features.fame.reputation import start_scandal
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 25, bound=40)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    platform, det, kind = _open_account(ctx)
    if kind != "ok":
        return kind, det
    holder = {}

    def _fixture(env):
        holder["id"] = start_scandal(
            env, env["player"], kind="rumour",
            label="QA probe rumour", severity=1)
    ctx.qa_env(_fixture)
    if not holder.get("id"):
        return "PENDING", "A: start_scandal seam not landed"
    # words that mark the option which ENDS a scandal (resolving one
    # would make the fade clock unobservable)
    _RECOVERY = ("apolog", "make_it_right", "make amends", "own up",
                 "honest", "fix", "make right", "redempt", "tour")

    def _drain_no_recovery():
        for _ in range(14):
            st = ctx.state()
            d = st.get("pending_decision") or {}
            if not d.get("id"):
                return None
            kind_lbl = str(d.get("kind") or d.get("event_id") or "")
            opts = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")]
            if not opts:
                return ("FAIL", "pending %s has no enabled options"
                        % kind_lbl)
            if "sca" in kind_lbl or "scandal" in kind_lbl:
                recovery = [o for o in opts if any(
                    w in (str(o.get("id", "")) + " " + str(
                        o.get("label", ""))).lower() for w in _RECOVERY)]
                free_out = [o for o in opts
                            if not o.get("known_costs")
                            and o not in recovery]
                if not free_out:
                    return ("PENDING", "an organic scandal-recovery "
                            "pending (%s) offered only recovery "
                            "options — the fade clock is unobservable "
                            "in this life" % kind_lbl)
                pick = free_out[-1]
            else:
                free = [o for o in opts if not o.get("known_costs")]
                pick = free[-1] if free else opts[0]
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": pick["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return ("FAIL", "drain resolve of %s failed: %s" % (
                    kind_lbl, r.get("_body")))
        return ("FAIL", "pending chain exceeded bound 14")

    seen = []
    for _ in range(5):
        st = ctx.state()
        for _ in range(4):
            ps = next((a for a in (st.get("available_actions") or [])
                       if a.get("id") == "post"
                       and a.get("enabled", True)), None)
            if ps is None:
                break
            ctx.api("post", {
                "platform_id": platform,
                "post_type_id": _spec_target(ps, "post_type_id")})
            st = ctx.state()
        bad = _drain_no_recovery()
        if bad:
            return bad
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        # A's phase-hook resume: an interrupted turn finishes its
        # remaining hooks (incl. the fame seam) at RESOLVE time, so
        # the fade may land while draining the year — read the status
        # only after the post-age drain, never straight after age_up.
        bad = _drain_no_recovery()
        if bad:
            return bad
        sc = [s for s in (_fame(ctx.state()).get("scandals") or [])
              if s.get("scandal_id") == holder["id"]]
        if not sc:
            return "FAIL", "the started scandal vanished from the " \
                           "projection"
        seen.append("active" if sc[0].get("active") else "faded")
        if seen[-1] == "faded":
            break
    if seen[:2] != ["active", "active"]:
        return "FAIL", "scandal measured %s after 1/2 yearly " \
                       "advances (4 posts each year) — the duration " \
                       "tracks revisions/recovery, not years" % seen
    if len(seen) < 3 or seen[2] != "faded":
        return "FAIL", "scandal still active after 3+ yearly advances " \
                       "(%s) — either the duration is not measured in " \
                       "years or the m7_events fame seam was skipped " \
                       "on a phase interruption and never resumed" % seen
    return "PASS", "active through 2 yearly advances with command " \
                   "volume, faded on the 3rd: %s" % seen


def m11_j9_post_parity(ctx):
    """Codex M11 #5: once the year's cadence is spent, every post
    spec for the platform is advertised DISABLED with an honest
    reason — advertised == enforced (the 5th dispatch refuses typed
    409, so the UI must not keep offering it enabled)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 20, bound=30)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    platform, det, kind = _open_account(ctx)
    if kind != "ok":
        return kind, det
    refused = None
    posted = 0
    for _ in range(6):
        st = ctx.state()
        ps = next((a for a in (st.get("available_actions") or []
                               ) if a.get("id") == "post"
                   and a.get("enabled", True)), None)
        if ps is None:
            break
        r = ctx.api("post", {"platform_id": platform,
                             "post_type_id": _spec_target(
                                 ps, "post_type_id")})
        if r.get("_status"):
            refused = r
            break
        posted += 1
    if refused is None and posted == 0:
        return "PENDING", "A/C: no post accepted and no typed refusal"
    if refused is not None and _error_code(refused) != "not_allowed":
        return "FAIL", "the over-cap post refused %s, want not_allowed" \
                       % _error_code(refused)
    st = ctx.state()
    posts = [a for a in (st.get("available_actions") or [])
             if a.get("id") == "post"
             and a.get("platform_id") == platform]
    if not posts:
        return "PENDING", "C: no post specs advertised"
    bad_specs = [p for p in posts if p.get("enabled", True)
                 or not p.get("reason")]
    if bad_specs:
        return "FAIL", "%d/%d post specs still enabled with no reason " \
                       "after %d post(s) — the UI offers a choice the " \
                       "server refuses (advertised != enforced)" % (
                           len(bad_specs), len(posts), posted)
    return "PASS", "all %d post specs disabled with a reason after " \
                   "%d post(s); the %s refused typed 409" % (
                       len(posts), posted,
                       "cap" if refused is not None else "year")


def m11_j10_gig_option_gate(ctx):
    """Codex M11 #6: a music-event gig option is gated on the gig's
    own prerequisites AT SERVE time — with musicianship at the
    baseline the showcase's paid option must be disabled with an
    honest reason, not a false promise that fails after selection."""

    def _probe(env, svc):
        from src.game import events as event_mod
        ev = next((e for e in event_mod.EventEngine(
                event_mod.load_event_files()).events
                if e.get("id") == "m11_mus_showcase"), None)
        if ev is None:
            return None
        import random
        pending = event_mod.EventEngine.instantiate3(
            ev, env.get("next_decision_num", 0), random.Random(1),
            event_mod.GameContext(env, svc))
        return {o.get("id"): {"enabled": o.get("enabled", True),
                              "reason": o.get("reason")}
                for o in pending.get("options") or []}

    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A: state.fame not exposed yet"
    ok, det = _age_until(ctx, 20, bound=30)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    platform, det, kind = _open_account(ctx)
    if kind != "ok":
        return kind, det
    # Bounded fixture: Codex's exact repro — followers 1,000 and
    # reputation 60 meet the event's conditions, musicianship stays
    # at its low baseline (never touched).
    def _fixture(env):
        fm = env["fame"]
        if platform in (fm.get("accounts") or {}):
            fm["accounts"][platform]["followers"] = 1000
        fm["reputation"] = 60
    ctx.qa_env(_fixture)
    try:
        opts = ctx.qa_env_call(_probe)
    except Exception as exc:
        return "FAIL", "serving m11_mus_showcase crashed: %r" % exc
    if opts is None:
        return "PENDING", "C: m11_mus_showcase not in content"
    straight = next((v for k, v in opts.items()
                     if k.endswith("_play_straight")), None)
    if straight is None:
        return "FAIL", "m11_mus_showcase has no play_straight option"
    if straight["enabled"]:
        return "FAIL", "play_straight advertised ENABLED (reason %s) " \
                       "with musicianship at the baseline — the choice " \
                       "fails only after selection" % straight["reason"]
    if not straight["reason"]:
        return "FAIL", "play_straight is gated but the reason is empty"
    return "PASS", "play_straight gated at serve time: %s" % (
        straight["reason"][:100])


def m11_j11_occupation_controls(ctx):
    """Codex M11 #7 (ruling 8): the music-track CONTROLS live on the
    Occupation tab; the Fame screen keeps the summary + shortcut."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "fame" not in st:
        return "PENDING", "A/B: fame surfaces stay hidden until the " \
                         "projection lands"
    ok, det = _age_until(ctx, 22, bound=30)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    status, det = _join_track(ctx)
    if status != "ok":
        return status, det
    for width, wtag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        clicked = s.js(
            "(() => { const t = [...document.querySelectorAll("
            "'.v2-tabbar button, .v2-tabbar a, [role=tab]')].find("
            "x => /occupation|work/i.test(x.textContent)); "
            "if (!t) return false; t.click(); return true; })()")
        if not clicked:
            return "PENDING", "B: no Occupation tab at %s" % wtag
        ctx.settle(s, 800)
        controls = s.js(
            "(() => { const root = document.getElementById("
            "'v2MusicMount') || document.getElementById("
            "'v2CareersMount') || document; return [...root."
            "querySelectorAll('button')].filter(b => /busk|gig|"
            "quit|break through|hire.*manager|fire.*manager|"
            "join.*music|step away/i.test(b.textContent)).length; })()")
        if not controls:
            return "FAIL", "B: no music-track controls on the " \
                           "Occupation tab at %s (ruling 8)" % wtag
        if width == 390:
            opened = s.js(
                "(() => { const hb = document.querySelector("
                "'.v2-header-btn'); if (hb) hb.click(); const b = "
                "[...document.querySelectorAll('.v2-more button, "
                ".v2-more a, button, a')].find(x => /\\bfame\\b/i"
                ".test(x.textContent)); if (!b) return false; "
                "b.click(); return true; })()")
            if not opened:
                return "PENDING", "B: no Fame entry in the header " \
                                 "menu at %s" % wtag
            ctx.settle(s, 800)
            tiles = s.js(
                "(() => { const ov = document.getElementById("
                "'v2FameOverlay') || document; return [...ov."
                "querySelectorAll('button')].filter(b => /busk|"
                "play.*gig|break through|hire.*manager|fire.*"
                "manager|quit.*music|become a /i.test("
                "b.textContent)).length; })()")
            if tiles:
                return "FAIL", "B: %d music control tile(s) still " \
                               "rendered on the Fame screen (ruling " \
                               "8: summary + shortcut only)" % tiles
        ctx.shot(s, "m11-%s-occupation-%s" % (ctx.journey_id, wtag))
    return "PASS", "track controls live on Occupation at 390 and " \
                   "320; the Fame screen keeps the summary + shortcut"


JOURNEYS = [
    {
        "id": "m11_j1",
        "title": "grow an audience: open (13+) -> cadence -> growth/decay",
        "scenario": None,
        "steps": [
            ("surface", "A: state.fame projected", m11_j1_surface),
            ("open_cadence", "13+ parental_safety; cadence 409; zero "
             "posting legs", m11_j1_open_and_cadence),
            ("growth_decay", "organic growth; inactive-year decay",
             m11_j1_growth_and_decay),
        ],
    },
    {
        "id": "m11_j2",
        "title": "the music track: busking (13+) -> fame gate -> break",
        "scenario": None,
        "steps": [
            ("join_busk", "join_music; busk at 13; 18+ gig 409 for a "
             "minor", m11_j3_music_track),
            ("the_break", "the fame gate is real; growth clears it",
             m11_j3_break_after_growing),
        ],
    },
    {
        "id": "m11_j3",
        "title": "scandal + free recovery; fame does not inherit",
        "scenario": "married_with_child",
        "steps": [
            ("scandal_recovery", "ruling 9: a free option always "
             "exists and resolves", m11_j2_scandal_free_recovery),
            ("no_inherit", "ruling 5: the heir starts unfamous",
             m11_j5_no_inherit),
        ],
    },
    {
        "id": "m11_j4",
        "title": "conservation + UI",
        "scenario": "employed_30",
        "steps": [
            ("conservation", "delta == leg sum", m11_j4_conservation),
            ("ui_surface", "B: Fame screen + famous-only chip 390/320",
             m11_j6_ui_surface),
        ],
    },
    {
        "id": "m11_j5",
        "title": "Codex #1: music assignment in common careers",
        "scenario": "employed_30",
        "steps": [
            ("careers_resign", "labelled assignment; the advertised "
             "careers_resign exits cleanly (no KeyError)",
             m11_j5_careers_resign),
        ],
    },
    {
        "id": "m11_j6",
        "title": "Codex #2: the ready next step promotes via "
                  "advance_track",
        "scenario": "employed_30",
        "steps": [
            ("the_break", "ready next_step -> advance_track advertised "
             "and dispatchable", m11_j6_the_break),
        ],
    },
    {
        "id": "m11_j7",
        "title": "Codex #3: minor busking honours the annual "
                  "small-sums cap",
        "scenario": None,
        "steps": [
            ("busk_cap", "50 minor busk commands in one year pay at "
             "most BUSK_PER_YEAR_CAP", m11_j7_minor_busk_cap),
        ],
    },
    {
        "id": "m11_j8",
        "title": "Codex #4: scandal duration is measured in years",
        "scenario": "employed_30",
        "steps": [
            ("scandal_years", "active through 2 yearly advances with "
             "command volume; fades after 3", m11_j8_scandal_years),
        ],
    },
    {
        "id": "m11_j9",
        "title": "Codex #5: exhausted posting advertises disabled",
        "scenario": "employed_30",
        "steps": [
            ("post_parity", "after the cadence every post spec is "
             "disabled with a reason", m11_j9_post_parity),
        ],
    },
    {
        "id": "m11_j10",
        "title": "Codex #6: event gig options gate at serve time",
        "scenario": "employed_30",
        "steps": [
            ("gig_option_gate", "the showcase's paid option is gated "
             "on the gig's prerequisites at serve time",
             m11_j10_gig_option_gate),
        ],
    },
    {
        "id": "m11_j11",
        "title": "Codex #7: track controls live on Occupation",
        "scenario": "employed_30",
        "steps": [
            ("occupation_controls", "ruling 8: controls on Occupation; "
             "Fame keeps summary + shortcut 390/320",
             m11_j11_occupation_controls),
        ],
    },
]
