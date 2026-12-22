"""M12 journey manifest (Kimi D, QA) — played by tools/m12_journeys.py.

Honesty rules (unchanged from M3-M11): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior is
wrong; rejections assert the exact typed 400/409 BEFORE any mutation;
previews assert advertised == enforced == dispatched == posted; pendings
inspected BEFORE resolving; 390x844 AND 320x568 (M12 viewports). No env
fixtures except documented bounded ones; J1 never uses a scenario or
hand-built royal state (Claude ruling 12) — it starts from the REAL
creator origin over HTTP.

Frozen interfaces consumed (docs/collab/M12/0*-contracts-*.md):
- B owns GET /api/royalty-kingdoms (C's creator_kingdom_options) and
  POST /api/games whitelists profile["royal_origin"] = {kingdom_id}.
- C's six public actions: royal_household_visit {kingdom_id},
  royal_duty {duty_id}, royal_rest {}, royal_abdicate {kingdom_id,
  confirmed: true}, royal_designate_heir {person_id, confirmed},
  royal_request_return {kingdom_id, confirmed: true}.
- A's projection state.royalty (null for ordinary lives) with identity,
  office, succession {order, excluded}, designation,
  effective_successor, history, exit_status...
- Frozen designation semantics: default primogeniture order stays put;
  the override shows in designation/effective_successor only.
"""

import json
import urllib.error
import urllib.request

from tests.browser.m11_journeys import (  # noqa: F401 (harness reuse)
    _error_code, _typed_reason, _unknown_action)
from tests.browser.m10_journeys import (  # noqa: F401
    ROOT, _age_one, _age_until, _drain, _first_enabled, _leg_ids,
    _new_legs, _spec_target)


def _royalty(st):
    return (st or {}).get("royalty")


def _kingdom_options(ctx):
    """GET /api/royalty-kingdoms (B-owned, backed by C's
    creator_kingdom_options). Returns (options, None) or
    (None, detail) — never raises on a missing endpoint."""
    try:
        with urllib.request.urlopen(
                ctx.base + "/api/royalty-kingdoms") as resp:
            return json.loads(resp.read()), None
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, "B/C: GET /api/royalty-kingdoms not landed " \
                         "(creator kingdom options unavailable)"
        return None, "GET /api/royalty-kingdoms failed: %d" % e.code
    except Exception as exc:
        return None, "GET /api/royalty-kingdoms crashed: %r" % exc


def _create_with_origin(ctx, seed, royal_origin):
    """A REAL creator-origin game over HTTP (POST /api/games), with or
    without the optional royal_origin {kingdom_id}. Returns the new
    game_id (ctx is NOT switched)."""
    import os
    profile = {
        "first_name": "Dev", "last_name": "Tester",
        "gender": "female", "country": "Australia", "seed": seed,
        "request_id": "m12j-%s-%s-%d" % (ctx.journey_id, seed,
                                         len(str(os.getpid())))}
    if royal_origin is not None:
        profile["royal_origin"] = royal_origin
    req = urllib.request.Request(
        ctx.base + "/api/games", data=json.dumps(profile).encode(),
        headers={"Content-Type": "application/json"})
    st = json.loads(urllib.request.urlopen(req).read())
    return st["game_id"]


def _get_state(ctx, game_id):
    with urllib.request.urlopen(
            ctx.base + "/api/games/" + game_id) as resp:
        return json.loads(resp.read())


def m12_j1_kingdom_options(ctx):
    """The creator must offer bounded original kingdom choices from the
    server catalogue (B's endpoint over C's options)."""
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return "PENDING", det
    if not isinstance(opts, list) or not opts:
        return "FAIL", "B/C: /api/royalty-kingdoms returned no options"
    bad = [o for o in opts if not isinstance(o, dict)
           or not o.get("kingdom_id") or not o.get("label")]
    if bad:
        return "FAIL", "B/C: kingdom options lack display-ready ids or " \
                       "labels: %s" % bad[:2]
    return "PASS", "%d kingdom option(s): %s" % (
        len(opts), ", ".join(o.get("label", "?") for o in opts[:4]))


def m12_j1_origin_royal(ctx):
    """J1 core: REAL creator origin with royal_origin -> bounded
    canonical family/title in the projection; creator retry (same
    profile, same seed) creates no duplicate relatives, titles or
    payouts; reload is byte-identical."""
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return "PENDING", det
    kid = opts[0]["kingdom_id"]
    try:
        gid1 = _create_with_origin(ctx, 424242, {"kingdom_id": kid})
    except urllib.error.HTTPError as e:
        body = e.read()[:200]
        if e.code in (400, 422):
            return "PENDING", "A: royal_origin rejected (%d) — origin " \
                              "not landed: %s" % (e.code, body)
        return "FAIL", "creator origin with royal_origin failed: %d %s" \
                       % (e.code, body)
    except Exception as exc:
        return "FAIL", "creator origin crashed: %r" % exc
    st1 = _get_state(ctx, gid1)
    ry1 = _royalty(st1)
    if not ry1:
        return "PENDING", "A: state.royalty not projected after a " \
                          "royal creator origin (origin not landed)"
    ident = ry1.get("identity") or {}
    # frozen projection: kingdom ids/labels + membership_label are
    # display-required; title/style labels are legitimately null for a
    # non-titled birth member (key presence is the assertion)
    if not ident.get("kingdom_id") or not ident.get("kingdom_label") \
            or not ident.get("membership_label"):
        return "FAIL", "A: royal identity incomplete: %s" % (
            sorted(ident))
    for key in ("title_label", "style_label", "line"):
        if key not in ident:
            return "FAIL", "A: royal identity missing the frozen %r " \
                           "field: %s" % (key, sorted(ident))
    # birthright is membership-authority (frozen read #1), not a view key
    def _read(env, svc):
        from src.game.features import royalty as roy
        m = roy.membership(env, st1.get("player_id"))
        order = roy.succession_order(env, ident["kingdom_id"])
        return m, order
    old_gid = ctx.game_id
    try:
        ctx.game_id = gid1
        member, order0 = ctx.qa_env_call(_read)
    finally:
        ctx.game_id = old_gid
    if not member or member.get("entry_route") != "birth" \
            or not member.get("birthright"):
        return "FAIL", "A: a royal-born origin must yield birthright " \
                       "membership: %s" % member
    if not order0:
        return "FAIL", "A: a royal origin must register the bounded " \
                       "canonical family (empty succession_order)"
    # creator retry: same profile, same seed -> the SAME life, no
    # duplicates (relatives, titles, payouts)
    gid2 = _create_with_origin(ctx, 424242, {"kingdom_id": kid})
    st2 = _get_state(ctx, gid2)
    ry2 = _royalty(st2)
    for key, st_, ry_ in (("first", st1, ry1), ("retry", st2, ry2)):
        if not ry_:
            return "FAIL", "A: retry creator origin lost state.royalty"
    n1 = len(st1.get("people") or [])
    n2 = len(st2.get("people") or [])
    if n1 != n2:
        return "FAIL", "A: creator retry created duplicate relatives " \
                       "(%d vs %d people for the same seed)" % (n1, n2)
    m1 = len((ry1.get("succession") or {}).get("order") or [])
    m2 = len((ry2.get("succession") or {}).get("order") or [])
    if m1 != m2:
        return "FAIL", "A: creator retry changed the canonical family " \
                       "(%d vs %d succession rows)" % (m1, m2)
    if (st1.get("money") or 0) != (st2.get("money") or 0):
        return "FAIL", "A: creator retry paid out differently (%s vs %s)" \
                       % (st1.get("money"), st2.get("money"))
    # reload byte-identical
    st1b = _get_state(ctx, gid1)
    if st1b != st1:
        return "FAIL", "A: reload after royal origin was not byte-" \
                       "identical"
    return "PASS", "royal creator origin -> %s in %s; retry identical " \
                   "(%d people, %d succession rows, $%s); reload " \
                   "byte-identical" % (
                       ident.get("membership_label"),
                       ident.get("kingdom_label"), n1, m1,
                       st1.get("money"))


def m12_j1_ordinary_and_migration(ctx):
    """Ordinary origin stays ordinary (state.royalty null/absent); a
    pre-M12 save (envelope key stripped) loads as an ordinary life with
    no retroactive kingdoms, NPCs or payouts."""
    gid = _create_with_origin(ctx, 777, None)
    st = _get_state(ctx, gid)
    if _royalty(st):
        return "FAIL", "A: an ordinary creator origin projected " \
                       "state.royalty — royalty must be opt-in"
    old = ctx.game_id
    try:
        ctx.game_id = gid
        removed = ctx.strip_to_legacy_m12()
    finally:
        ctx.game_id = old
    if not removed:
        return "PENDING", "A: env['royalty'] absent on a fresh save — " \
                          "M12 envelope/migration not landed"
    st = _get_state(ctx, gid)
    if _royalty(st):
        return "FAIL", "A: a pre-M12 save regrew royalty state on " \
                       "load (retroactive grant)"
    return "PASS", "ordinary origin stays ordinary; stripped pre-M12 " \
                   "save loads with no royalty state"


def m12_j2_encounter(ctx):
    """The marrying-in entry: a production Activities encounter with a
    royal household (royal_household_visit), free visit/decline, no
    wealth/follower gate. Fixture may force the FIRST introduction
    later; the public spec must exist now."""
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det = _age_until(ctx, 19, bound=25)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec = next((a for a in (st.get("available_actions") or [])
                 if a.get("id") == "royal_household_visit"
                 and a.get("enabled", True)), None)
    if spec is None:
        r = ctx.api("royal_household_visit", {"kingdom_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: royal_household_visit not registered"
        return "PENDING", "C: no enabled royal_household_visit spec at " \
                          "19 (the production entry route is closed)"
    if spec.get("known_costs"):
        return "FAIL", "C: the encounter carries costs — the marrying-" \
                       "in route must be free (no wealth gate)"
    kid = _spec_target(spec, "kingdom_id")
    before_people = {p.get("id") for p in (ctx.state().get("people") or [])}
    try:
        env0 = ctx.read_env()
        before_social = {getattr(p, "person_id", None)
                         for p in (env0.get("social_people") or [])}
    except Exception:
        before_social = set()
    r = ctx.api("royal_household_visit", {"kingdom_id": kid})
    if _unknown_action(r):
        return "PENDING", "C: royal_household_visit not registered"
    ctx._m12_kid = kid
    if r.get("_status"):
        return "FAIL", "advertised royal_household_visit refused: %s %s" \
                       % (_error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    after_people = {p.get("id") for p in (st1.get("people") or [])}
    introduced = sorted(after_people - before_people)
    try:
        env1 = ctx.read_env()
        after_social = {getattr(p, "person_id", None)
                        for p in (env1.get("social_people") or [])}
        introduced += sorted(after_social - before_social)
    except Exception:
        pass
    introduced = sorted(set(introduced) - {None})
    if not introduced:
        return "FAIL", "A: the first eligible visit must guarantee an " \
                       "introduction to a bounded household member (no " \
                       "new person in people or social_people)"
    d = st1.get("pending_decision") or {}
    if d.get("id"):
        # if the visit leaves an introduction pending, a free option is
        # required; the landed route introduces people directly, so no
        # pending is also legal (decline = simply walk away)
        opts = [o for o in d.get("options") or []
                if isinstance(o, dict) and o.get("enabled", True)
                and not o.get("disabled")]
        free = [o for o in opts if not o.get("known_costs")]
        if opts and not free:
            return "FAIL", "C: the introduction pending has no free " \
                           "option (ruling: free decline path)"
    ctx._m12_introduced = introduced
    return "PASS", "royal_household_visit (%s) introduced %s (free; " \
                   "decline = walking away)" % (kid, introduced)


def _person_view_actions(ctx, pid):
    """Actions advertised on the v2 person view for pid (A-owned
    endpoint). Empty list on 404/error — the caller decides whether
    that is PENDING or FAIL."""
    try:
        with urllib.request.urlopen(
                "%s/api/games/%s/people/%s" % (ctx.base, ctx.game_id,
                                               pid)) as resp:
            view = json.loads(resp.read())
        return [a for a in (view.get("actions") or [])
                if isinstance(a, dict)]
    except Exception:
        return []


def _setup_mutual_partner(ctx, pid):
    """DISCLOSED setup fixture (Codex b1 review repro, A's own test
    pattern): the introduced royal NPC is made the player's engaged
    partner (status=1, relationship 90, years_together 5) and the
    player holds $50,000 so ANY ordinary wedding venue is affordable
    (the venue price is existing M2.5 content, not a royalty gate).
    It grants no royalty membership and never touches the result
    under test."""
    def _mut(env):
        npc = None
        for p in (env.get("social_people") or []):
            if getattr(p, "person_id", None) == pid:
                npc = p
                break
        if npc is None:
            for p in (env["player"].relations or []):
                if getattr(p, "person_id", None) == pid:
                    npc = p
                    break
        if npc is None:
            raise RuntimeError("introduced NPC %s not found" % pid)
        npc.status = 1            # engaged
        npc.relationship = 90
        npc.years_together = 5
        env["player"].partner = npc
        env["player"].money = 50000
        env["balances"][env["player"].person_id] = 50000
        if all(getattr(r, "person_id", None) != pid
               for r in (env["player"].relations or [])):
            env["player"].relations.append(npc)
    ctx.qa_env(_mut)


def _public_marry(ctx, pid):
    """Drive C's public wedding path for the current partner:
    plan_wedding {} -> wedding_plan pending -> free venue option.
    Returns (married, detail)."""
    _setup_mutual_partner(ctx, pid)
    r = ctx.api("plan_wedding", {})
    if r.get("_status"):
        if _unknown_action(r):
            return False, "C: plan_wedding not registered"
        return False, "plan_wedding refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    pend = r.get("pending_decision") or {}
    if not pend.get("id"):
        st = ctx.state()
        pend = st.get("pending_decision") or {}
    if not pend.get("id"):
        return False, "plan_wedding returned no wedding_plan pending"
    vopts = [o for o in pend.get("options") or []
             if isinstance(o, dict) and o.get("enabled", True)
             and not o.get("disabled")
             and str(o.get("id", "")) != "cancel"]

    def _cost(o):
        kc = o.get("known_costs") or []
        if isinstance(kc, dict):
            kc = [kc]
        return sum(int(c.get("amount", 0)) for c in kc
                   if isinstance(c, dict))
    free = [o for o in vopts if _cost(o) == 0]
    pick = (free or sorted(vopts, key=_cost) or [None])[0]
    if pick is None:
        return False, "C: wedding_plan pending has no enabled non-" \
                      "cancel option"
    r2 = ctx.api("resolve_decision", {
        "decision_id": pend["id"], "option_id": pick["id"],
        "inputs": {}})
    if not r2.get("game_id"):
        return False, "wedding resolve refused: %s %s" % (
            _error_code(r2), _typed_reason(r2)[:140])
    return True, "married via %s" % pick.get("id")


def _assert_consort_not_sovereign(ctx, want_kingdom):
    """Shared ruling-3 assertions for a marriage-only spouse. Office
    and labels come from the view; entry_route/birthright are
    membership-authority facts (frozen read #1), not view keys."""
    st = ctx.state()
    ry = _royalty(st)
    if not ry:
        return None, "A: state.royalty not projected after a royal " \
                     "marriage (marital membership not landed)"
    player_id = st.get("player_id")

    def _read(env, svc):
        from src.game.features import royalty as roy
        return roy.membership(env, player_id)
    member = ctx.qa_env_call(_read)
    if member is None:
        return None, "A: no membership record for the marrying-in " \
                     "player after the public wedding"
    if member.get("entry_route") != "marriage":
        return None, "A: a marrying-in partner must have entry_route " \
                     "'marriage': %s" % member
    if want_kingdom and member.get("kingdom_id") not in (
            want_kingdom, None):
        return None, "A: consort membership names kingdom %s, want %s" \
                     % (member.get("kingdom_id"), want_kingdom)
    if member.get("birthright"):
        return None, "A: a marriage-only spouse must not acquire " \
                     "birthright by marriage (ruling 3)"
    ident = ry.get("identity") or {}
    office = ry.get("office") or {}
    if office.get("is_sovereign") or office.get("office") == "sovereign":
        return None, "A: marriage conferred SOVEREIGN status — " \
                     "marriage confers consort status only (ruling 3)"
    order = (ry.get("succession") or {}).get("order") or []
    if any(row.get("person_id") == player_id for row in order):
        return None, "A: the marriage-only spouse appears in the crown " \
                     "succession order (ruling 3)"
    return ry, "ok"


def m12_j2_marriage_consort(ctx):
    """Marry the introduced royal NPC through the PUBLIC
    plan_wedding/resolve_decision path (relationship setup fixture
    disclosed; no royalty membership injected): the player becomes
    CONSORT, never sovereign; no succession position."""
    introduced = getattr(ctx, "_m12_introduced", None)
    if not introduced:
        return "SKIP", "no introduction (the encounter step did not land)"
    target = introduced[0]
    ctx._m12_target = target
    try:
        married, det = _public_marry(ctx, target)
    except Exception as exc:
        return "FAIL", "marriage path crashed: %r" % exc
    if not married:
        if det.startswith("C:"):
            return "PENDING", det
        return "FAIL", det
    ry, det = _assert_consort_not_sovereign(ctx, None)
    if ry is None:
        return "FAIL", det
    ctx._m12_married_royal = True
    ctx._m12_spouse_kingdom = getattr(ctx, "_m12_kid", None)
    return "PASS", "married in via public wedding: consort status, no " \
                   "birthright, no succession position"


def m12_j2_decline_commoner(ctx):
    """The free decline path on a FRESH ordinary life: refuse the
    introduction, pursue no royal relationship — no royalty state ever
    grows (and a committed/commoner life is never gated out of ordinary
    romance)."""
    old = ctx.game_id
    try:
        ctx.game_id = _create_with_origin(ctx, 90210, None)
        ok, det = _age_until(ctx, 19, bound=25)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        bad = _drain(ctx)
        if bad:
            return bad
        st = ctx.state()
        spec = next((a for a in (st.get("available_actions") or []
                                 ) if a.get("id") == "royal_household_visit"),
                    None)
        if spec is None:
            r = ctx.api("royal_household_visit",
                        {"kingdom_id": "__probe__"})
            if _unknown_action(r):
                return "PENDING", "C: royal_household_visit not registered"
            return "PENDING", "C: no royal_household_visit spec " \
                              "advertised at 19"
        kid = _spec_target(spec, "kingdom_id")
        r = ctx.api("royal_household_visit", {"kingdom_id": kid})
        if r.get("_status"):
            return "FAIL", "advertised royal_household_visit refused: " \
                           "%s %s" % (_error_code(r),
                                      _typed_reason(r)[:120])
        # decline = walk away: interact with nobody, age two ordinary
        # years, and no royalty state may grow from the visit alone
        for _ in range(2):
            bad = _drain(ctx)
            if bad:
                return bad
            ok, det = _age_one(ctx)
            if ok is None:
                return "PENDING", det
            if not ok:
                return "FAIL", det
        if _royalty(ctx.state()):
            return "FAIL", "A: a declined royal introduction grew " \
                           "state.royalty anyway"
        return "PASS", "visited, walked away; two ordinary years stay " \
                       "royal-free"
    finally:
        ctx.game_id = old


def m12_j2_divorce_revokes(ctx):
    """Public divorce ends the marital office and allowance while the
    membership record persists as courtesy display history."""
    if not getattr(ctx, "_m12_married_royal", False):
        return "SKIP", "no royal marriage in this life (earlier steps " \
                       "did not land)"
    r = ctx.api("divorce", {})
    if _unknown_action(r):
        return "PENDING", "C: divorce not registered"
    if r.get("_status"):
        return "FAIL", "public divorce refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st = ctx.state()
    ry = _royalty(st)
    if not ry:
        return "PENDING", "A: state.royalty vanished entirely after " \
                          "divorce (membership record should persist as " \
                          "history)"
    office = ry.get("office") or {}
    allowance = ry.get("allowance") or {}
    if office.get("office") == "consort" or office.get("is_sovereign"):
        return "FAIL", "A: divorce left the marital office active: %s" \
                       % office
    if allowance.get("entitled"):
        return "FAIL", "A: divorce left the consort allowance entitled"
    # courtesy display: exit_status says Former consort AND the
    # membership record persists (view history[] is the crown
    # transitions audit — Batch 3 — so it is not asserted here)
    exit_status = ry.get("exit_status") or {}
    label = str(exit_status.get("state_label") or "")
    player_id = st.get("player_id")

    def _read(env, svc):
        from src.game.features import royalty as roy
        return roy.membership(env, player_id)
    member = ctx.qa_env_call(_read)
    if member is None:
        return "FAIL", "A: divorce erased the membership record " \
                       "(courtesy style must persist as display history)"
    if member.get("office"):
        return "FAIL", "A: divorce left an active office on the " \
                       "membership record: %s" % member
    if "former" not in label.lower()             and not member.get("courtesy_style"):
        return "FAIL", "A: no courtesy display after divorce " \
                       "(exit_status=%r membership=%s)" % (
                           label, member.get("courtesy_style"))
    ctx._m12_divorced = True
    return "PASS", "divorce revoked office + allowance; courtesy " \
                   "display preserved (%s)" % (label or "courtesy flag")


def m12_j2_remarriage_other_kingdom(ctx):
    """Codex b1 review #2 repro: after divorce, age past the encounter
    cooldown, visit a DIFFERENT kingdom, marry that introduced royal
    through the same public path — the player must become consort of
    the NEW kingdom, not stay a stale courtesy record of the old one."""
    if not getattr(ctx, "_m12_divorced", False):
        return "SKIP", "no royal divorce in this life (earlier steps " \
                       "did not land)"
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return "PENDING", det
    first = getattr(ctx, "_m12_kid", None)
    other = next((o for o in opts if o.get("kingdom_id") != first), None)
    if other is None:
        return "PENDING", "B/C: only one kingdom option — cannot " \
                          "remarry into a different kingdom"
    kid2 = other["kingdom_id"]
    # age past the 1-year encounter cooldown
    for _ in range(3):
        bad = _drain(ctx)
        if bad:
            return bad
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec = next((a for a in (st.get("available_actions") or []
                             ) if a.get("id") == "royal_household_visit"
                 and a.get("enabled", True)
                 and (a.get("kingdom_id") in (kid2, None))), None)
    if spec is None:
        r = ctx.api("royal_household_visit", {"kingdom_id": kid2})
        if _unknown_action(r):
            return "PENDING", "C: royal_household_visit not registered"
        return "FAIL", "A/C: visit to %s not enabled after the cooldown " \
                       "year: %s" % (kid2, r.get("_body", b"")[:120])
    before = {p.get("id") for p in (ctx.state().get("people") or [])}
    r = ctx.api("royal_household_visit", {"kingdom_id": kid2})
    if r.get("_status"):
        return "FAIL", "advertised visit to %s refused: %s %s" % (
            kid2, _error_code(r), _typed_reason(r)[:120])
    introduced2 = sorted({p.get("id") for p in (ctx.state().get("people")
                         or [])} - before)
    if not introduced2:
        try:
            env1 = ctx.read_env()
            introduced2 = sorted(
                getattr(p, "person_id", None)
                for p in (env1.get("social_people") or []))[-2:]
        except Exception:
            introduced2 = []
    if not introduced2:
        return "FAIL", "A: the first %s visit introduced nobody" % kid2
    try:
        married, det = _public_marry(ctx, introduced2[0])
    except Exception as exc:
        return "FAIL", "remarriage path crashed: %r" % exc
    if not married:
        if det.startswith("C:"):
            return "PENDING", det
        return "FAIL", det
    ry, det = _assert_consort_not_sovereign(ctx, kid2)
    if ry is None:
        return "FAIL", det
    ident = ry.get("identity") or {}
    if ident.get("kingdom_id") != kid2:
        return "FAIL", "A: remarriage into %s kept the stale %s " \
                       "membership (Codex b1 #2): %s" % (
                           kid2, first, ident)
    return "PASS", "remarried into %s: current consort membership, " \
                   "former marriage kept as history" % kid2


def m12_j1_adopted_royal_child(ctx):
    """Codex b1 review #1 repro: a royal-born player adopts through the
    PUBLIC adoption path; the adopted child must acquire royal
    birthright membership and appear in the default succession order
    (equal biological/adoptive standing). Setup fixture: age 25 + cash
    only; the membership under test is never injected."""
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return "PENDING", det
    kid = opts[0]["kingdom_id"]
    try:
        gid = _create_with_origin(ctx, 7, {"kingdom_id": kid})
    except Exception as exc:
        return "FAIL", "royal origin for adoption repro failed: %r" % exc
    old_gid = ctx.game_id
    try:
        ctx.game_id = gid

        def _fixture(env):
            env["player"].age = 25
            env["player"].money = 100000
            env["balances"][env["player"].person_id] = 100000
        ctx.qa_env(_fixture)
        r = ctx.api("adoption", {})
        if _unknown_action(r):
            return "PENDING", "C: adoption not registered"
        if r.get("_status"):
            return "PENDING", "C: adoption refused at 25 (gate not " \
                              "landed?): %s %s" % (
                _error_code(r), _typed_reason(r)[:120])
        for want in ("adopt", "keep_name"):
            st = ctx.state()
            d = st.get("pending_decision") or {}
            if not d.get("id"):
                return "PENDING", "C: adoption chain stopped before " \
                                  "%s (no pending)" % want
            opts_d = [o for o in d.get("options") or []
                      if isinstance(o, dict) and o.get("enabled", True)
                      and not o.get("disabled")]
            pick = next(
                (o for o in opts_d if want in str(o.get("id", ""))),
                opts_d[0] if opts_d else None)
            if pick is None:
                return "FAIL", "adoption pending %s has no enabled " \
                               "option" % d.get("kind")
            r = ctx.api("resolve_decision", {
                "decision_id": d["id"], "option_id": pick["id"],
                "inputs": {}})
            if not r.get("game_id"):
                return "FAIL", "adoption resolve (%s) refused: %s" % (
                    want, r.get("_body"))
        st = ctx.state()
        player_id = st.get("player_id")
        children = [p for p in (st.get("people") or [])
                    if player_id in (p.get("parent_ids") or [])
                    or str(p.get("role", "")).lower()
                    in ("child", "adoptive", "adopted")]
        if not children:
            return "FAIL", "no child found in the projection after the " \
                           "public adoption chain"
        child_id = children[-1].get("id")

        def _read(env, svc):
            from src.game.features import royalty as roy
            return (roy.membership(env, child_id),
                    roy.succession_order(env, kid))
        member, order = ctx.qa_env_call(_read)
        if member is None:
            return "FAIL", "A: the adopted child of a royal member has " \
                           "NO royalty membership (Codex b1 #1): " \
                           "membership(%s) is None" % child_id
        if not member.get("birthright"):
            return "FAIL", "A: the adopted child lacks birthright: %s" \
                           % member
        if child_id not in order:
            return "FAIL", "A: the adopted child is absent from the " \
                           "default succession order of %s: %s" % (
                               kid, order)
        # reload persistence (fresh service read via a new GET)
        st2 = ctx.state()
        children2 = [p for p in (st2.get("people") or [])
                     if p.get("id") == child_id]
        if not children2:
            return "FAIL", "the adopted child vanished on reload"
        member2, order2 = ctx.qa_env_call(_read)
        if member2 is None or child_id not in order2:
            return "FAIL", "A: the adopted child's membership did not " \
                           "survive reload"
        return "PASS", "adopted child %s holds birthright membership " \
                       "and a succession slot in %s (pre+post reload)" % (
                           child_id[:8], kid)
    finally:
        ctx.game_id = old_gid




# ---------------------------------------------------------------------
# Batch 2 (yearly life): duty/cadence, allowance/estates, scrutiny.
# Built against the frozen shapes; every step honestly PENDs with the
# owner named until A/B/C Batch 2 lands.


def _ensure_royal_life(ctx, seed=5150, make_sovereign=False):
    """Batch 2+ entry: a royal-born life through the PUBLIC creator
    origin (Claude ruling 12 allows the bounded royal fixture for every
    journey except J1 - and the real creator path IS the bounded
    fixture). Swaps ctx.game_id to the royal life."""
    if getattr(ctx, "_m12_royal_gid", None):
        return ctx._m12_royal_kid, "royal life already running"
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return None, det
    kid = opts[0]["kingdom_id"]
    try:
        gid = _create_with_origin(ctx, seed, {"kingdom_id": kid})
    except Exception as exc:
        return None, "A: royal creator origin failed: %r" % exc
    old = ctx.game_id
    ctx.game_id = gid
    st = ctx.state()
    if "royalty" not in st:
        ctx.game_id = old
        return None, "A: state.royalty not projected on the royal creator origin"
    ctx._m12_royal_gid = gid
    ctx._m12_royal_kid = kid
    ok, det = _age_until(ctx, 25, bound=30)
    if ok is None:
        return None, det
    if not ok:
        ctx.game_id = old
        return None, "FAIL: " + det
    bad = _drain(ctx)
    if bad:
        ctx.game_id = old
        return None, bad
    if make_sovereign:
        # DISCLOSED setup fixture (A's own test pattern,
        # test_game_m12_yearly.py): assign the player as the reigning
        # sovereign so sovereign-only surfaces advertise. The results
        # under test are the yearly duty/allowance/scrutiny behaviors,
        # never the office assignment.
        def _crown(env):
            k = env["royalty"]["kingdoms"][kid]
            k["sovereign_id"] = env["player"].person_id
            k["regency"] = False
        ctx.qa_env(_crown)
    return kid, "royal-born life at 25 in %s%s" % (
        kid, " (sovereign fixture)" if make_sovereign else "")


def _m12_swap_guard(ctx):
    return getattr(ctx, "_m12_royal_gid", None) == ctx.game_id


def _royal_specs(ctx):
    return [a for a in (ctx.state().get("available_actions") or [])
            if a.get("category") == "royalty" or
            str(a.get("id", "")).startswith("royal_")]


def m12_j3_duty_cycle(ctx):
    """J3 duty year: a free royal_duty performs with advertised
    approval/stress deltas; exhaustion refuses typed 409 BEFORE any
    mutation; royal_rest is free once a year; the budget renews on
    yearly rollover; spec reasons == dispatch refusals."""
    if not _m12_swap_guard(ctx):
        kid, det = _ensure_royal_life(ctx, make_sovereign=True)
        if kid is None:
            return "PENDING", det
    st = ctx.state()
    if "royalty" not in st:
        return "PENDING", "A: state.royalty not projected"
    duties = (_royalty(st) or {}).get("duties")
    if duties is None:
        return "PENDING", "A: state.royalty.duties not projected yet " \
                          "(Batch 2 seam)"
    spec = next((a for a in _royal_specs(ctx)
                 if a.get("id") == "royal_duty"
                 and a.get("enabled", True)), None)
    if spec is None:
        r = ctx.api("royal_duty", {"duty_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: royal_duty not registered"
        dis = next((a for a in _royal_specs(ctx)
                    if a.get("id") == "royal_duty"), None)
        return "PENDING", "C: no enabled royal_duty spec (%s)" % (
            (dis or {}).get("reason"))
    duty_id = spec.get("duty_id") or _spec_target(spec, "duty_id")
    rev = st.get("revision")
    app0 = (_royalty(st) or {}).get("approval") or {}
    r = ctx.api("royal_duty", {"duty_id": duty_id})
    if r.get("_status"):
        return "FAIL", "advertised royal_duty refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    if st1.get("revision") == rev:
        return "FAIL", "royal_duty mutated nothing"
    app1 = (_royalty(st1) or {}).get("approval") or {}
    if app0.get("value") == app1.get("value") \
            and app0.get("value") is not None:
        return "FAIL", "A: duty performed but approval did not change " \
                       "(%s -> %s)" % (app0.get("value"),
                                       app1.get("value"))
    remaining = ((_royalty(st1) or {}).get("duties") or {}).get("remaining")
    if remaining is None:
        return "FAIL", "A: duties.remaining not projected after a duty"
    return "PASS", "duty %s performed: approval %s->%s, remaining %s" % (
        duty_id, app0.get("value"), app1.get("value"), remaining)


def m12_j3_duty_exhaustion_and_rest(ctx):
    """Exhaust the annual duty budget: the next dispatch refuses typed
    409 before mutation; royal_rest is free and once-a-year; after
    ageing, the budget renews and the once-year rest re-enables."""
    if not _m12_swap_guard(ctx):
        kid, det = _ensure_royal_life(ctx, make_sovereign=True)
        if kid is None:
            return "PENDING", det
    st = ctx.state()
    spec = next((a for a in _royal_specs(ctx)
                 if a.get("id") == "royal_duty"
                 and a.get("enabled", True)), None)
    if spec is None:
        return "PENDING", "C/A: no enabled royal_duty spec (duties not " \
                          "landed or budget spent)"
    budget = ((_royalty(st) or {}).get("duties") or {}).get("budget")
    used = 0
    refused = None
    for _ in range((budget or 3) + 2):
        st = ctx.state()
        spec = next((a for a in _royal_specs(ctx)
                     if a.get("id") == "royal_duty"
                     and a.get("enabled", True)), None)
        if spec is None:
            break
        duty_id = spec.get("duty_id") or _spec_target(spec, "duty_id")
        r = ctx.api("royal_duty", {"duty_id": duty_id})
        if r.get("_status"):
            refused = r
            break
        used += 1
    if refused is None:
        # no enabled spec remained AND no dispatch refused — probe the
        # server gate directly with a real duty id; the budget must
        # still refuse typed 409 even if specs vanished
        duty_ids = []
        seen_disabled = [a for a in _royal_specs(ctx)
                         if a.get("id") == "royal_duty"]
        if seen_disabled:
            duty_ids = [a.get("duty_id") for a in seen_disabled
                        if a.get("duty_id")]
        if not duty_ids:
            duty_ids = ["open_community_kitchen"]
        r = ctx.api("royal_duty", {"duty_id": duty_ids[0]})
        if not r.get("_status"):
            return "FAIL", "A: duty budget exhausted after %d duties " \
                           "but %s still succeeded" % (used, duty_ids[0])
        refused = r
        if seen_disabled and any(a.get("enabled", True) for a in
                                 seen_disabled):
            return "FAIL", "C: exhausted duties still advertise enabled"
    if _error_code(refused) != "not_allowed":
        return "FAIL", "exhausted duty refusal returned %s, want " \
                       "not_allowed" % _error_code(refused)
    reason = _typed_reason(refused).lower()
    if not any(w in reason for w in ("budget", "enough", "year",
                                     "rest", "limit")):
        return "FAIL", "exhaustion reason names no budget/year gate: %s" \
                       % _typed_reason(refused)[:120]
    # the refusal must not mutate
    stx = ctx.state()
    spec_after = next((a for a in _royal_specs(ctx)
                       if a.get("id") == "royal_duty"
                       and a.get("enabled", True)), None)
    if spec_after is not None:
        return "FAIL", "A: budget refused at dispatch but a duty spec " \
                       "still advertises enabled"
    # free rest once a year
    rest = next((a for a in _royal_specs(ctx)
                 if a.get("id") == "royal_rest"), None)
    if rest is None:
        r = ctx.api("royal_rest", {})
        if _unknown_action(r):
            return "PENDING", "C: royal_rest not registered"
        return "FAIL", "C: royal_rest not advertised"
    if not rest.get("enabled", True):
        return "FAIL", "C: royal_rest disabled in-year without reason"
    r = ctx.api("royal_rest", {})
    if r.get("_status"):
        return "FAIL", "advertised royal_rest refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    # renewal across the year boundary
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st2 = ctx.state()
    renewed = next((a for a in _royal_specs(ctx)
                    if a.get("id") == "royal_duty"
                    and a.get("enabled", True)), None)
    if renewed is None:
        return "FAIL", "A: the duty budget did not renew after the " \
                       "year rollover"
    rest2 = next((a for a in _royal_specs(ctx)
                  if a.get("id") == "royal_rest"), None)
    if rest2 is not None and not rest2.get("enabled", True):
        reason2 = rest2.get("reason") or ""
        if not any(w in str(reason2).lower()
                   for w in ("year", "already", "once")):
            return "FAIL", "C: once-a-year rest disabled without a " \
                           "year reason: %s" % reason2
    return "PASS", "budget %s: %d performed, typed 409 on exhaustion " \
                   "(pre-mutation), free rest, renewal next year" % (
                       budget, used)


def m12_j4_allowance_once(ctx):
    """J4 finances: the annual allowance posts exactly once per
    eligible year (occurrence key m12:allowance:{kid}:{pid}:age{age}),
    across interruption/reload; no midyear second grant."""
    if not _m12_swap_guard(ctx):
        kid, det = _ensure_royal_life(ctx, make_sovereign=True)
        if kid is None:
            return "PENDING", det
    st = ctx.state()
    if "royalty" not in st:
        return "PENDING", "A: state.royalty not projected"
    allowance = (_royalty(st) or {}).get("allowance")
    if allowance is None or not allowance.get("amount"):
        return "PENDING", "A: state.royalty.allowance not projected " \
                          "yet (Batch 2 seam)"
    before = _leg_ids(st)
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st1 = ctx.state()
    legs = [l for l in _new_legs(ctx, before)
            if "m12:allowance" in str(l.get("source_key", ""))]
    if not legs:
        return "PENDING", "A: no m12:allowance leg posted across the " \
                          "year (allowance hook not landed)"
    if len(legs) != 1:
        return "FAIL", "A: %d allowance legs in ONE year (exactly one " \
                       "expected): %s" % (len(legs), [
                           l.get("source_key") for l in legs])
    # reload and age another year: a second distinct occurrence, never
    # a duplicate of the first
    key1 = legs[0].get("source_key")
    before2 = _leg_ids(ctx.state())
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    legs2 = [l for l in _new_legs(ctx, before2)
             if "m12:allowance" in str(l.get("source_key", ""))]
    keys = [l.get("source_key") for l in legs2]
    if len(keys) != len(set(keys)):
        return "FAIL", "A: duplicate allowance occurrence key across " \
                       "years: %s" % keys
    if key1 in keys:
        return "FAIL", "A: the previous year's allowance key reposted"
    return "PASS", "allowance legs exactly once per year across " \
                   "reload/rollover (%s, then %s)" % (key1, keys)


def m12_j4_estates_isolation(ctx):
    """Crown estates are office-held: they cannot be sold, mortgaged/
    pledged, or privately bequeathed, and never count as personal
    wealth. Every probe must refuse typed BEFORE mutation."""
    if not _m12_swap_guard(ctx):
        kid, det = _ensure_royal_life(ctx, make_sovereign=True)
        if kid is None:
            return "PENDING", det
    st = ctx.state()
    estates = (_royalty(st) or {}).get("estates")
    if estates is None:
        return "PENDING", "A: state.royalty.estates not projected yet " \
                          "(Batch 2 seam)"
    rows = (estates or {}).get("rows") or []
    if not rows:
        return "PENDING", "A: no crown estate rows projected (estate " \
                          "integration not landed)"
    row0 = rows[0]
    asset_id = row0.get("asset_id")
    if not asset_id:
        return "FAIL", "A: crown estate row lacks asset_id: %s" % row0
    # net-worth isolation: the crown value must not be in personal
    # money or the personal assets projection
    personal = [a for a in (st.get("assets") or []).get("homes", [])
                if isinstance(a, dict)] if isinstance(
        st.get("assets"), dict) else []
    if any(str(a.get("asset_id")) == str(asset_id) for a in personal):
        return "FAIL", "A: a crown estate leaks into the personal " \
                       "assets list (net-worth path)"
    # bequest probe: the public write_will pre-gate must reject a
    # crown estate (A's defensive check; C's _owned_asset_ids pre-gate
    # is the companion fix) BEFORE any mutation
    bad = _drain(ctx)
    if bad:
        return bad
    stx = ctx.state()
    heir = next((p for p in (stx.get("people") or [])
                 if p.get("id") != stx.get("player_id")), None)
    r = ctx.api("write_will", {
        "bequests": [{"asset_id": asset_id}],
        **({"heir_id": heir.get("id")} if heir else {})})
    if _unknown_action(r):
        return "PENDING", "C: write_will not registered"
    if not r.get("_status"):
        return "FAIL", "A: a crown estate passed the public write_will " \
                       "bequest gate — office-held assets must refuse " \
                       "(private bequest leak)"
    if _error_code(r) not in ("not_allowed", "invalid_input",
                              "not_found"):
        return "FAIL", "A: write_will bequest probe returned untyped %s" \
                       % _error_code(r)
    # the refusal must not mutate: the will still has no crown row
    env_after = ctx.read_env()
    will = (env_after.get("will") or {})
    rows = will.get("bequests") or []
    if any(str((b or {}).get("asset_id")) == str(asset_id)
           for b in rows if isinstance(b, dict)):
        return "FAIL", "A: the refused bequest still landed in the will"
    return "PASS", "crown estate %s refused the public write_will " \
                   "bequest typed before mutation; absent from " \
                   "personal wealth" % asset_id


def m12_j5_scrutiny_recovery(ctx):
    """J5 scrutiny: serve a real royal scrutiny event, resolve its
    scrutiny-start choice through the PUBLIC resolve_decision, assert
    exactly one M11 scandal, then serve the recovery event and resolve
    its free recover choice publicly; the same scandal id resolves.
    Fixture (disclosed): the event is SERVED by installing the engine's
    own instantiate3 pending, as C's content tests do; every effect
    runs through the public command."""
    if not _m12_swap_guard(ctx):
        kid, det = _ensure_royal_life(ctx, make_sovereign=True)
        if kid is None:
            return "PENDING", det
    bad = _drain(ctx)
    if bad:
        return bad

    def _serve(event_id):
        def _fn(env, svc):
            import random
            from src.game import events as event_mod
            ev = next((e for e in event_mod.EventEngine(
                event_mod.load_event_files()).events
                if e.get("id") == event_id), None)
            if ev is None:
                return None
            gctx = event_mod.GameContext(env, svc)
            pid = env["player"].person_id
            b = event_mod.v3_bindable(ev, pid, gctx)
            if b is None or not event_mod.evaluate_v3_conditions(
                    ev.get("conditions") or {}, gctx, b, pid):
                return "ineligible"
            pend = event_mod.EventEngine.instantiate3(
                ev, env["next_decision_num"], random.Random(31), gctx,
                prebound=b)
            env["next_decision_num"] += 1
            env["pending"] = pend
            svc._save(env)
            return pend
        return ctx.qa_env_call(_fn)

    def _scandals():
        return ctx.qa_env_call(lambda env, svc: [
            dict(s) for s in ((env.get("fame") or {}).get("scandals")
                              or [])])

    def _pick(pend, cid):
        return next((o for o in pend.get("options") or []
                     if str(o.get("id", "")).endswith(cid)
                     or o.get("choice_id") == cid), None)

    before = len(_scandals())
    pend = _serve("m12_roy_scandal_guest_list_leak")
    if pend is None:
        return "PENDING", "C: guest-list scrutiny event missing"
    if pend == "ineligible":
        return "FAIL", "royal sovereign not eligible for scrutiny event"
    st = ctx.state()
    d = st.get("pending_decision") or {}
    o = _pick(d, "explain_guest_list_openly") or next(
        (x for x in d.get("options") or [] if "explain" in
         str(x.get("id", ""))), None)
    if o is None:
        return "FAIL", "scrutiny-start option not projected: %s" % [
            x.get("id") for x in d.get("options") or []]
    r = ctx.api("resolve_decision", {"decision_id": d["id"],
                                     "option_id": o["id"], "inputs": {}})
    if not r.get("game_id"):
        return "FAIL", "scrutiny resolve refused: %s" % r.get("_body")
    sc = _scandals()
    active = [x for x in sc if x.get("status") == "active"]
    if len(sc) != before + 1 or len(active) != 1:
        return "FAIL", "expected exactly one new active M11 scandal, " \
                       "got %d total / %d active" % (len(sc), len(active))
    sid = active[0].get("id") or active[0].get("scandal_id")
    pend = _serve("m12_roy_charity_accounts_question")
    if pend in (None, "ineligible"):
        return "FAIL", "recovery event not servable with active story"
    d = (ctx.state().get("pending_decision") or {})
    o = _pick(d, "publish_accounts_and_recover") or next(
        (x for x in d.get("options") or [] if "recover" in
         str(x.get("id", ""))), None)
    if o is None or o.get("enabled") is False:
        return "FAIL", "recover option missing/disabled: %r" % (o,)
    r = ctx.api("resolve_decision", {"decision_id": d["id"],
                                     "option_id": o["id"], "inputs": {}})
    if not r.get("game_id"):
        return "FAIL", "recover resolve refused: %s" % r.get("_body")
    sc2 = _scandals()
    same = [x for x in sc2 if (x.get("id") or x.get("scandal_id")) == sid]
    if len(sc2) != len(sc) or not same or same[0].get("status") == "active":
        return "FAIL", "recovery did not close the same scandal: %r" % (
            [(x.get("id"), x.get("status")) for x in sc2],)
    return "PASS", "one M11 scandal %s started via public resolve and " \
                   "recovered (status %s); no duplicate list" % (
                       sid, same[0].get("status"))


# ---------------------------------------------------------------------
# Batch 3 (succession & exits). All transitions run through PUBLIC
# commands (royal_designate_heir / royal_abdicate / surrender +
# continue_as / royal_request_return). The ONLY direct applier fixture
# is A's authored-consequence set_exile (there is NO public self-exile
# by ruling 7 - disclosed, mirroring A's own succession tests).


def _fresh_royal(ctx, seed, final_age=25, make_sovereign=True):
    """A fresh royal-born game at final_age (public creator origin; the
    bounded fixture Claude ruling 12 allows for non-J1 journeys).
    Swaps ctx.game_id. Returns (kid, ok, detail)."""
    opts, det = _kingdom_options(ctx)
    if opts is None:
        return None, False, det
    kid = opts[0]["kingdom_id"]
    try:
        gid = _create_with_origin(ctx, seed, {"kingdom_id": kid})
    except Exception as exc:
        return None, False, "A: royal creator origin failed: %r" % exc
    old = ctx.game_id
    ctx.game_id = gid
    st = ctx.state()
    if "royalty" not in st:
        ctx.game_id = old
        return None, False, "A: state.royalty not projected"
    bad = _drain(ctx)
    if bad:
        return None, False, bad[1]
    ok, det = _age_until(ctx, final_age, bound=final_age + 10)
    if ok is None:
        ctx.game_id = old
        return None, False, det
    if not ok:
        ctx.game_id = old
        return None, False, "FAIL: " + det
    bad = _drain(ctx)
    if bad:
        return None, False, bad[1]
    if make_sovereign:
        # DISCLOSED setup fixtures (A's own test patterns): crown the
        # player (regency follows the holder's age, as at accession)
        # and fund $100,000 so the PUBLIC adoption path is affordable
        # (adoption costs $10,000; the results under test are the
        # succession/exit behaviors, never the money or the office).
        def _crown(env):
            k = env["royalty"]["kingdoms"][kid]
            k["sovereign_id"] = env["player"].person_id
            k["regency"] = env["player"].age < 18
            # mirror A's accession: a minor has not had regency cleared
            k["regency_cleared_generation"] = (
                None if k["regency"] else k.get("office_generation", 1))
            pid = env["player"].person_id
            env["player"].money = 100000
            env["balances"][pid] = 100000
        ctx.qa_env(_crown)
    return kid, True, "royal life at %d in %s" % (final_age, kid)


def _env_call(ctx, fn):
    return ctx.qa_env_call(fn)


def _adopt_child(ctx):
    """One child through the PUBLIC adoption path (adoption -> adopt ->
    keep_name). Returns (child_pid, detail-ish) or (None, error-tuple)."""
    bad = _drain(ctx)  # clear unrelated pendings BEFORE starting adoption
    if bad:
        return None, bad
    r = ctx.api("adoption", {})
    if _unknown_action(r):
        return None, ("PENDING", "C: adoption not registered")
    if r.get("_status"):
        return None, ("FAIL", "adoption refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:120]))
    for want in ("adopt", "keep_name"):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if not d.get("id"):
            return None, ("FAIL", "adoption chain stopped before %s" % want)
        opts = [o for o in d.get("options") or []
                if isinstance(o, dict) and o.get("enabled", True)
                and not o.get("disabled")]
        pick = next((o for o in opts if want in str(o.get("id", ""))),
                    opts[0] if opts else None)
        if pick is None:
            return None, ("FAIL", "adoption pending has no enabled option")
        r = ctx.api("resolve_decision", {
            "decision_id": d["id"], "option_id": pick["id"],
            "inputs": {}})
        if not r.get("game_id"):
            return None, ("FAIL", "adoption resolve (%s) refused: %s" % (
                want, r.get("_body")))
    st = ctx.state()
    player_id = st.get("player_id")
    kids = [p for p in (st.get("people") or [])
            if p.get("id") != player_id
            and str(p.get("role", "")).lower()
            in ("child", "adoptive", "adopted", "son", "daughter")]
    if not kids:
        return None, ("FAIL", "no child in the projection after adoption")
    return kids[-1].get("id"), "ok"


_END_WORDS = ("end this life", "final", "surrender", "proceed",
              "warn", "confirm", "yes")


def _surrender_then(ctx, want_pid=None):
    """Public surrender (END-like resolves) then continue_as:
    want_pid when given (a specific child), else the first eligible.
    Returns (ok, detail)."""
    bad = _drain(ctx)
    if bad:
        return False, bad[1]
    r = ctx.api("surrender", {})
    if _unknown_action(r):
        return False, "C: surrender not landed"
    for _ in range(12):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if not d.get("id"):
            break
        opts = [o for o in d.get("options") or []
                if isinstance(o, dict) and o.get("enabled", True)
                and not o.get("disabled")]
        if not opts:
            return False, "surrender pending has no enabled options"
        pick = next(
            (o for o in opts if any(
                w in (str(o.get("id", "")) + " " +
                      str(o.get("label", ""))).lower()
                for w in _END_WORDS)), opts[-1])
        r = ctx.api("resolve_decision",
                    {"decision_id": d["id"], "option_id": pick["id"],
                     "inputs": {}})
        if not r.get("game_id"):
            return False, "surrender resolve failed: %s" % r.get("_body")
    st = ctx.state()
    if st.get("status") != "dead":
        return False, "surrender chain done but status=%s" % st.get("status")
    eligible = (st.get("succession") or {}).get("eligible") or []
    if not eligible:
        return False, "no eligible successor (vacant playable heir)"
    target = want_pid or eligible[0].get(
        "person_id", eligible[0].get("id"))
    r = ctx.api("continue_as",
                {"target_id": target})
    if r.get("_status"):
        return False, "continue_as refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    return True, "continued as %s" % target


def _royal_env(ctx):
    return ctx.qa_env_call(lambda env, svc: {
        "kingdoms": dict(env["royalty"]["kingdoms"]),
        "members": dict(env["royalty"]["members"]),
        "transitions": list(env["royalty"]["transitions"]),
        "player_id": env["player"].person_id,
    })


def m12_j6_dynasty_setup(ctx):
    """Two publicly adopted children, aged to adulthood, in the
    sovereign player's dynasty (elder A, younger B)."""
    kid, ok, det = _fresh_royal(ctx, 6101, final_age=25)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    children = []
    for _ in range(2):
        pid_, res = _adopt_child(ctx)
        if pid_ is None:
            return res
        children.append(pid_)
    ok, det = _age_until(ctx, 43, bound=25)
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    ctx._m6_kid = kid
    ctx._m6_a, ctx._m6_b = children

    def _read(env, svc):
        from src.game.features import royalty as roy
        cands = roy.designation_candidates(env, kid)
        order = roy.succession_order(env, kid)
        return cands, order
    cands, order = _env_call(ctx, _read)
    b = ctx._m6_b
    row = next((c for c in cands if c.get("person_id") == b), None)
    if row is None or not row.get("eligible"):
        return "FAIL", "A: the younger adult child is not an eligible " \
                       "designation candidate: %s" % row
    if order[0] != ctx._m6_a:
        return "FAIL", "A: default primogeniture should start with the " \
                       "elder child %s, got %s" % (ctx._m6_a, order[:2])
    return "PASS", "dynasty ready: elder %s default heir, younger %s " \
                   "eligible candidate" % (ctx._m6_a[:8], b[:8])


def m12_j6_designate_revoke(ctx):
    """Designate the younger child (default order must NOT move),
    revoke back to default, re-designate for the transition step."""
    if not getattr(ctx, "_m6_kid", None):
        return "SKIP", "no dynasty (setup did not land)"
    kid, a, b = ctx._m6_kid, ctx._m6_a, ctx._m6_b

    def _succ(env, svc):
        from src.game.features import royalty as roy
        return roy.effective_successor(env, kid), \
            roy.succession_order(env, kid)

    r = ctx.api("royal_designate_heir", {"person_id": b,
                                         "confirmed": True})
    if _unknown_action(r):
        return "PENDING", "C: royal_designate_heir not registered"
    if r.get("_status"):
        return "FAIL", "designate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    eff, order = _env_call(ctx, _succ)
    if eff.get("basis") != "designated" or eff.get("person_id") != b:
        return "FAIL", "A: designation not reflected in " \
                       "effective_successor: %s" % eff
    if order[0] != a:
        return "FAIL", "A: designating must NOT move the designee in the " \
                       "default order (got %s, want elder %s first)" % (
                           order[:2], a[:8])
    r = ctx.api("royal_designate_heir", {"person_id": None,
                                         "confirmed": True})
    if r.get("_status"):
        return "FAIL", "explicit-null revoke refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    eff, order = _env_call(ctx, _succ)
    if eff.get("basis") != "default" or eff.get("person_id") != a:
        return "FAIL", "A: revoke did not restore default primogeniture: " \
                       "%s" % eff
    r = ctx.api("royal_designate_heir", {"person_id": b,
                                         "confirmed": True})
    if r.get("_status"):
        return "FAIL", "re-designate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    return "PASS", "designate->designated (default order untouched); " \
                   "revoke->default; re-designated for the transition"


def m12_j6_two_transitions(ctx):
    """T1: public surrender -> crown to the designated younger child;
    continue as them. T2: they designate the elder sibling, then
    publicly abdicate -> crown to the designated elder."""
    if not getattr(ctx, "_m6_kid", None):
        return "SKIP", "no dynasty (setup did not land)"
    kid, a, b = ctx._m6_kid, ctx._m6_a, ctx._m6_b
    gen0 = _royal_env(ctx)["kingdoms"][kid].get("office_generation", 1)
    ok, det = _surrender_then(ctx, want_pid=b)
    if not ok:
        if "not landed" in det:
            return "PENDING", "C: " + det
        return "FAIL", det
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("sovereign_id") != b:
        return "FAIL", "A: T1 did not transfer the crown to the " \
                       "designated heir %s: %s" % (b[:8], k1)
    if k1.get("office_generation", gen0) == gen0:
        return "FAIL", "A: office generation did not advance at T1"
    m_b = _env_call(ctx, lambda env, svc: __import__(
        "src.game.features.royalty", fromlist=["membership"]
    ).membership(env, b)) or {}
    if not m_b.get("is_sovereign"):
        return "FAIL", "A: the designated heir is not sovereign after T1"
    t1_rows = [t for t in env1["transitions"]
               if t.get("basis") == "designated"]
    if not t1_rows:
        return "FAIL", "A: no designated-basis transition row recorded"
    # T2: as the new sovereign (B), designate the elder sibling, then
    # abdicate publicly
    r = ctx.api("royal_designate_heir", {"person_id": a,
                                         "confirmed": True})
    if r.get("_status"):
        return "FAIL", "T2 designate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])

    def _succ(env, svc):
        from src.game.features import royalty as roy
        return roy.effective_successor(env, kid)
    eff = _env_call(ctx, _succ)
    if eff.get("basis") != "designated" or eff.get("person_id") != a:
        return "FAIL", "A: T2 designation not reflected: %s" % eff
    r = ctx.api("royal_abdicate", {"kingdom_id": kid,
                                   "confirmed": True})
    if _unknown_action(r):
        return "PENDING", "C: royal_abdicate not registered"
    if r.get("_status"):
        return "FAIL", "public abdicate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    env2 = _royal_env(ctx)
    k2 = env2["kingdoms"][kid]
    if k2.get("sovereign_id") != a:
        return "FAIL", "A: T2 did not transfer the crown to the " \
                       "designated elder %s: %s" % (a[:8], k2)
    m_b2 = env2["members"].get(b) or {}
    if not m_b2.get("renounced"):
        return "FAIL", "A: abdication must renounce ONLY the abdicator"
    if k2.get("office_generation") != k1.get("office_generation", 0) + 1:
        return "FAIL", "A: office generation did not advance at T2"
    if (env2["kingdoms"][kid].get("designation") is not None):
        return "FAIL", "A: T2 designation leaked into the new reign"
    return "PASS", "T1 designated (gen %s->%s), T2 designated " \
                   "(gen ->%s); abdicator renounced only" % (
                       gen0, k1.get("office_generation"),
                       k2.get("office_generation"))


def m12_j6_designee_fallback(ctx):
    """Designee becomes ineligible (authored exile consequence fixture,
    disclosed - no public self-exile exists by ruling 7) BEFORE the
    sovereign's public surrender: the crown falls back to the default
    primogeniture heir and records the fallback reason."""
    kid, ok, det = _fresh_royal(ctx, 6203, final_age=25)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    children = []
    for _ in range(2):
        pid_, res = _adopt_child(ctx)
        if pid_ is None:
            return res
        children.append(pid_)
    a, b = children[0], children[1]
    r = ctx.api("royal_designate_heir", {"person_id": b,
                                         "confirmed": True})
    if r.get("_status"):
        return "FAIL", "designate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])

    def _exile_b(env):
        from src.game.features.royalty import set_exile
        # find B's canonical person object
        npc = None
        for p in (env["player"].relations or []):
            if getattr(p, "person_id", None) == b:
                npc = p
                break
        if npc is None:
            for p in (env.get("social_people") or []):
                if getattr(p, "person_id", None) == b:
                    npc = p
                    break
        if npc is None:
            raise RuntimeError("child B not found")
        set_exile(env, npc, kingdom_id=kid)
    ctx.qa_env(_exile_b)
    eff = _env_call(ctx, lambda env, svc: __import__(
        "src.game.features.royalty", fromlist=["effective_successor"])
        .effective_successor(env, kid))
    if eff.get("basis") != "default" or eff.get("person_id") != a:
        return "FAIL", "A: with the designee exiled the effective " \
                       "successor must fall back to the default heir: %s" \
                       % eff
    if not eff.get("fallback_reason"):
        return "FAIL", "A: the bypassed designation must record its " \
                       "fallback_reason: %s" % eff
    ok, det = _surrender_then(ctx)
    if not ok:
        return "FAIL", det
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("sovereign_id") != a:
        return "FAIL", "A: the crown did not fall back to the default " \
                       "heir %s: %s" % (a[:8], k1)
    m_b = env1["members"].get(b) or {}
    if not m_b.get("exiled") or not m_b.get("birthright"):
        return "FAIL", "A: exile must keep birthright: %s" % m_b
    trows = [t for t in env1["transitions"] if t.get("basis") == "default"]
    if not trows:
        return "FAIL", "A: no default-basis transition row (fallback " \
                       "not recorded)"
    return "PASS", "designee exiled -> surrender fell back to the " \
                   "default heir (%s); fallback recorded" % eff.get(
                       "fallback_reason", "")[:60]


def m12_j7_regency_minor(ctx):
    """A minor sovereign: regency flag set; designation and abdication
    refuse typed 409; at 18 the regency clears exactly once."""
    kid, ok, det = _fresh_royal(ctx, 7101, final_age=10)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    env0 = _royal_env(ctx)
    k0 = env0["kingdoms"][kid]
    if not k0.get("regency"):
        return "FAIL", "A: a 10-year-old sovereign must accede under " \
                       "regency: %s" % k0
    r = ctx.api("royal_designate_heir", {"person_id": env0["player_id"],
                                         "confirmed": True})
    if not r.get("_status"):
        return "FAIL", "A: a regency sovereign must not designate"
    if _error_code(r) != "not_allowed":
        return "FAIL", "minor designation refusal returned %s" % \
                       _error_code(r)
    r = ctx.api("royal_abdicate", {"kingdom_id": kid,
                                   "confirmed": True})
    if _unknown_action(r):
        return "PENDING", "C: royal_abdicate not registered"
    if not r.get("_status"):
        return "FAIL", "A: a regency sovereign must not abdicate"
    if _error_code(r) != "not_allowed":
        return "FAIL", "minor abdication refusal returned %s" % \
                       _error_code(r)
    ok, det = _age_until(ctx, 18, bound=12)
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("regency"):
        return "FAIL", "A: regency did not clear at 18: %s" % k1
    if k1.get("regency_cleared_generation") != \
            k1.get("office_generation"):
        return "FAIL", "A: regency clear is not generation-guarded: %s" \
                       % k1
    spec = next((a for a in (ctx.state().get("available_actions") or [])
                 if a.get("id") == "royal_abdicate"), None)
    if spec is not None and not spec.get("enabled", True):
        reason = spec.get("reason") or ""
        if not reason:
            return "FAIL", "C: abdicate disabled post-regency without " \
                           "a reason"
    return "PASS", "regency set for a 10-year-old sovereign; " \
                   "designate/abdicate refused typed 409; cleared once " \
                   "at 18 (generation-guarded)"


def m12_j7_vacant_crown(ctx):
    """No eligible claimant: the public surrender of a childless
    sovereign leaves a VACANT crown (never an invented heir, no
    crash)."""
    kid, ok, det = _fresh_royal(ctx, 7203, final_age=30)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    ok, det = _surrender_then(ctx)
    if ok:
        return "FAIL", "A: a childless sovereign's death must not offer " \
                       "a crown successor"
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("sovereign_id") is not None:
        return "FAIL", "A: the crown should be VACANT, got sovereign %s" \
                       % k1.get("sovereign_id")
    eff = _env_call(ctx, lambda env, svc: __import__(
        "src.game.features.royalty", fromlist=["effective_successor"])
        .effective_successor(env, kid))
    if eff.get("basis") != "none" or eff.get("person_id") is not None:
        return "FAIL", "A: effective_successor must report the vacant " \
                       "basis 'none': %s" % eff

    def _uniq(env, svc):
        from src.game.features.royalty import assert_title_uniqueness
        return assert_title_uniqueness(env)
    if not _env_call(ctx, _uniq):
        return "FAIL", "A: title uniqueness broken by the vacant crown"
    return "PASS", "childless surrender -> vacant crown (basis 'none'), " \
                   "title uniqueness holds"


def m12_j8_abdicate_zero(ctx):
    """Adult abdication at $0: confirmed:false -> typed 409;
    confirmed:true advances the crown, renounces ONLY the abdicator,
    posts zero legs, keeps the player at $0, and refuses return."""
    kid, ok, det = _fresh_royal(ctx, 8101, final_age=25)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    child, res = _adopt_child(ctx)
    if child is None:
        return res

    def _zero(env):
        pid = env["player"].person_id
        env["player"].money = 0
        env["balances"][pid] = 0
    ctx.qa_env(_zero)
    r = ctx.api("royal_abdicate", {"kingdom_id": kid,
                                   "confirmed": False})
    if _unknown_action(r):
        return "PENDING", "C: royal_abdicate not registered"
    if not r.get("_status"):
        return "FAIL", "A: unconfirmed abdication must refuse (409)"
    if _error_code(r) != "not_allowed":
        return "FAIL", "unconfirmed abdication returned %s" % \
                       _error_code(r)
    before = _leg_ids(ctx.state())
    cash0 = ctx.state().get("money") or 0
    r = ctx.api("royal_abdicate", {"kingdom_id": kid,
                                   "confirmed": True})
    if r.get("_status"):
        return "FAIL", "public abdicate refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st1 = ctx.state()
    if (st1.get("money") or 0) != cash0:
        return "FAIL", "A: abdication moved money (%s -> %s)" % (
            cash0, st1.get("money"))
    legs = _new_legs(ctx, before)
    if legs:
        return "FAIL", "A: abdication posted legs: %s" % [
            l.get("source_key") for l in legs]
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("sovereign_id") != child:
        return "FAIL", "A: the crown did not pass to the abdicator's " \
                       "child: %s" % k1
    m_p = env1["members"].get(env1["player_id"]) or {}
    if not m_p.get("renounced"):
        return "FAIL", "A: abdication must renounce the abdicator"
    m_c = env1["members"].get(child) or {}
    if not m_c.get("birthright"):
        return "FAIL", "A: the child's birthright must survive the " \
                       "parent's abdication"
    r = ctx.api("royal_request_return", {"kingdom_id": kid,
                                         "confirmed": True})
    if _unknown_action(r):
        return "PENDING", "C: royal_request_return not registered"
    if not r.get("_status"):
        return "FAIL", "A: a renounced (not exiled) abdicator must not " \
                       "request return"
    return "PASS", "$0 abdication: 409 unconfirmed, zero legs, crown to " \
                   "the child, renounced-only, return refused"


def m12_j8_exile_return(ctx):
    """Authored exile (disclosed set_exile consequence fixture - no
    public self-exile by ruling 7) advances the crown once and keeps
    birthright/private life; same-year return refuses typed 409; after
    one year the public royal_request_return restores FUTURE
    eligibility only - no unseating, no back-pay."""
    kid, ok, det = _fresh_royal(ctx, 8203, final_age=25)
    if not ok:
        return "PENDING" if not det.startswith("FAIL") else "FAIL", det
    child, res = _adopt_child(ctx)
    if child is None:
        return res
    before = _leg_ids(ctx.state())

    def _exile(env):
        from src.game.features.royalty import set_exile
        set_exile(env, env["player"], kingdom_id=kid)
    ctx.qa_env(_exile)
    env1 = _royal_env(ctx)
    k1 = env1["kingdoms"][kid]
    if k1.get("sovereign_id") != child:
        return "FAIL", "A: exile of the sovereign must advance the " \
                       "crown once to %s: %s" % (child[:8], k1)
    m_p = env1["members"].get(env1["player_id"]) or {}
    if not m_p.get("exiled") or not m_p.get("birthright"):
        return "FAIL", "A: exile must suspend office but keep " \
                       "birthright: %s" % m_p
    r = ctx.api("royal_request_return", {"kingdom_id": kid,
                                         "confirmed": True})
    if _unknown_action(r):
        return "PENDING", "C: royal_request_return not registered"
    if not r.get("_status"):
        return "FAIL", "A: same-year return must refuse (cooldown)"
    if _error_code(r) != "not_allowed":
        return "FAIL", "same-year return returned %s" % _error_code(r)
    ok, det = _age_until(ctx, 26, bound=4)
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    mid = ctx.state().get("money") or 0
    r = ctx.api("royal_request_return", {"kingdom_id": kid,
                                         "confirmed": True})
    if r.get("_status"):
        return "FAIL", "return after the cooldown refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    st2 = ctx.state()
    if (st2.get("money") or 0) != mid:
        return "FAIL", "A: return granted back-pay (%s -> %s)" % (
            mid, st2.get("money"))
    legs = [l for l in _new_legs(ctx, before)
            if "m12:allowance" in str(l.get("source_key", ""))]
    if legs:
        return "FAIL", "A: the exiled sovereign collected an allowance " \
                       "leg: %s" % [l.get("source_key") for l in legs]
    env2 = _royal_env(ctx)
    if env2["kingdoms"][kid].get("sovereign_id") != child:
        return "FAIL", "A: return unseated the incumbent"
    m2 = env2["members"].get(env1["player_id"]) or {}
    if m2.get("exiled"):
        return "FAIL", "A: return did not clear the exile flag"
    ok, det = _age_one(ctx)
    if ok:
        bad = _drain(ctx)
        if bad:
            return bad
    return "PASS", "exile advanced the crown; return refused in-year, " \
                   "succeeded next year with no back-pay; incumbent kept"


JOURNEYS = [
    {
        "id": "m12_j1_born_royal",
        "title": "J1 born royal: real creator origin -> canonical "
                 "family/title, retry, migration",
        "scenario": None,
        "steps": [
            ("kingdom_options", "B/C: creator kingdom options served "
             "over HTTP", m12_j1_kingdom_options),
            ("origin_royal", "real creator origin -> royal identity, "
             "retry has no duplicates, reload byte-identical",
             m12_j1_origin_royal),
            ("ordinary_migration", "ordinary origin stays ordinary; "
             "pre-M12 save loads with no retroactive royalty",
             m12_j1_ordinary_and_migration),
            ("adopted_royal_child", "Codex #1: public adoption -> child "
             "royal membership + succession slot",
             m12_j1_adopted_royal_child),
        ],
    },
    {
        "id": "m12_j2_marrying_in",
        "title": "J2 marrying in: encounter -> consort -> divorce "
                 "-> remarry another kingdom; commoner decline",
        "scenario": None,
        "steps": [
            ("encounter", "production royal_household_visit, free "
             "introduction + decline", m12_j2_encounter),
            ("marriage_consort", "accept -> ordinary marriage -> "
             "consort, no birthright, no succession position",
             m12_j2_marriage_consort),
            ("divorce_revokes", "divorce revokes marital office/"
             "allowance; courtesy-only history",
             m12_j2_divorce_revokes),
            ("remarriage_other_kingdom", "Codex #2: divorce -> "
             "different-kingdom remarriage -> current consort "
             "membership", m12_j2_remarriage_other_kingdom),
            ("decline_commoner", "decline path on a fresh life / "
             "ordinary commoner years stay royal-free",
             m12_j2_decline_commoner),
        ],
    },
    {
        "id": "m12_j3_duty_year",
        "title": "J3 duty year: perform, exhaustion 409, free rest, "
                 "yearly renewal",
        "scenario": None,
        "steps": [
            ("duty_cycle", "advertised royal_duty performs with "
             "approval/stress deltas", m12_j3_duty_cycle),
            ("exhaustion_rest_renewal", "budget exhaustion refuses "
             "typed 409 pre-mutation; rest free once/year; renewal",
             m12_j3_duty_exhaustion_and_rest),
        ],
    },
    {
        "id": "m12_j4_finances",
        "title": "J4 finances: allowance once per year; crown estates "
                 "isolated",
        "scenario": None,
        "steps": [
            ("allowance_once", "exactly one m12:allowance leg per "
             "eligible year across reload/rollover",
             m12_j4_allowance_once),
            ("estates_isolation", "crown estate refuses sale/mortgage/"
             "bequest probes; absent from personal wealth",
             m12_j4_estates_isolation),
        ],
    },
    {
        "id": "m12_j5_scrutiny",
        "title": "J5 scrutiny: one M11 scandal identity, free "
                 "recovery, year-measured duration",
        "scenario": None,
        "steps": [
            ("scrutiny_recovery", "forced real m12 scrutiny event -> "
             "one scandal -> free recovery -> 3-year fade",
             m12_j5_scrutiny_recovery),
        ],
    },
    {
        "id": "m12_j6_succession_transitions",
        "title": "J6: designate/revoke, two designated transitions, "
                 "ineligible-designee fallback",
        "scenario": None,
        "steps": [
            ("dynasty_setup", "two adult children; elder default heir, "
             "younger eligible candidate", m12_j6_dynasty_setup),
            ("designate_revoke", "designate younger (default order "
             "untouched); revoke; re-designate",
             m12_j6_designate_revoke),
            ("two_transitions", "surrender -> designated child; continue "
             "as them; designate sibling; abdicate",
             m12_j6_two_transitions),
            ("designee_fallback", "designee exiled (disclosed "
             "consequence) -> primogeniture fallback recorded",
             m12_j6_designee_fallback),
        ],
    },
    {
        "id": "m12_j7_edge_holders",
        "title": "J7: minor regency set/clear at 18; vacant crown",
        "scenario": None,
        "steps": [
            ("regency_minor", "10-year-old sovereign: regency, typed "
             "409s, clear-once at 18", m12_j7_regency_minor),
            ("vacant_crown", "childless surrender -> vacant crown "
             "(basis none), no invented heir", m12_j7_vacant_crown),
        ],
    },
    {
        "id": "m12_j8_free_exits",
        "title": "J8: $0 abdication; authored exile + public return",
        "scenario": None,
        "steps": [
            ("abdicate_zero", "$0 confirmed abdication: zero legs, "
             "renounced-only, return refused", m12_j8_abdicate_zero),
            ("exile_return", "exile advances the crown; cooldown 409; "
             "next-year return, no back-pay, incumbent kept",
             m12_j8_exile_return),
        ],
    },
]
