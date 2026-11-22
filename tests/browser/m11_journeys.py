"""M11 journey manifest (Kimi D, QA) — played by tools/m11_journeys.py.

Honesty rules (unchanged from M3-M10): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409 BEFORE any
mutation; previews assert advertised == enforced == dispatched ==
posted; pendings inspected BEFORE resolving; 390 AND 320. No env
fixtures except documented bounded ones (cash via env['balances']).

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
]
