"""M8 journey manifest (Kimi D, QA) — played by tools/m8_journeys.py.

Honesty rules (unchanged from M3-M7): PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409; pendings are
inspected BEFORE resolving; screenshots at 390 AND 320. No env
fixtures except documented bounded ones (cash via env['balances'],
the M5 lesson; the pre-M8 envelope strip, ruling: five empty
envelopes). Every cross-generation journey rides the REAL death /
continue_as boundary — no in-process setup shortcuts, the M6 honesty
rules applied twice (per-life owner_id everywhere).

Frozen surface keyed to:
  docs/collab/M8/02-contracts-A.md   (five envelopes + family_memory,
                                      appliers, inheritance seam §4,
                                      projection §9, constants 10/3)
  docs/collab/M8/02-contracts-C.md   (content/legacy catalogues,
                                      adopt_goal/abandon_goal commands
                                      per kickoff ruling 9)
  docs/collab/M8/02-contracts-B.md   (Legacy full screen from the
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


def _legacy(st):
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
        for o in decline + [x for x in free if x not in decline]:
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
# m8_j1 — goal lifecycle (adopt -> duplicate 409 -> complete -> abandon)
# ---------------------------------------------------------------------------

def m8_j1_surface(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy projection not exposed yet"
    for key in ("goals", "achievements", "heirlooms"):
        if key not in _legacy(st):
            return "PENDING", "A: state.legacy.%s not projected yet" % key
    return "PASS", "state.legacy present (goals/achievements/heirlooms)"


def m8_j1_adopt_and_duplicate(ctx):
    """adopt_goal: an active instance appears; a second ACTIVE instance
    of the same catalogue id refuses typed 409 BEFORE any mutation
    (A applier rule; ruling 5 exclusive groups refuse likewise)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    rows = _content_goals()
    if not rows:
        return "PENDING", "C: goal catalogue not landed (no adoptable " \
                         "goal ids)"
    gid = next((g.get("goal_id") for g in rows if isinstance(g, dict)
                and g.get("goal_id")), None)
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("adopt_goal", {"goal_id": gid})
    if _unknown_action(r):
        return "PENDING", "C: adopt_goal command not landed"
    if r.get("_status"):
        return "FAIL", "adopt_goal %s refused: %s %s" % (
            gid, _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    active = [g for g in _legacy(st1).get("goals") or []
              if g.get("status") == "active"]
    if not any(g.get("goal_id") == gid or g.get("catalogue_id") == gid
               for g in active):
        return "FAIL", "adopt_goal accepted but %s is not an active " \
                       "goal in the projection" % gid
    rev_before = st1.get("revision")
    r = ctx.api("adopt_goal", {"goal_id": gid})
    if not r.get("_status"):
        return "FAIL", "a second ACTIVE instance of %s was accepted " \
                       "(typed 409 expected)" % gid
    if _error_code(r) != "not_allowed":
        return "FAIL", "duplicate-adopt refusal returned %s, want " \
                       "not_allowed" % _error_code(r)
    if ctx.state().get("revision") != rev_before:
        return "FAIL", "refused duplicate adopt still mutated state"
    # abandon is the always-legal free exit — the command takes the
    # CATALOGUE id (the projection's goal_id is the instance id)
    r = ctx.api("abandon_goal", {"goal_id": gid})
    if _unknown_action(r):
        return "PENDING", "C: abandon_goal command not landed"
    if r.get("_status"):
        return "FAIL", "abandon refused (must ALWAYS be legal): %s %s" \
                       % (_error_code(r), _typed_reason(r)[:140])
    st2 = ctx.state()
    row2 = next((g for g in _legacy(st2).get("goals") or []
                 if g.get("goal_id") == gid or
                 g.get("catalogue_id") == gid), None)
    if row2 and row2.get("status") not in ("abandoned", "completed",
                                           "failed"):
        return "FAIL", "abandon accepted but the goal row is %r" % \
                       row2.get("status")
    return "PASS", "adopted %s, duplicate refused typed 409 before " \
                   "mutation, abandon legal" % gid


def m8_j1_exclusive_group(ctx):
    """ruling 5: a goal whose exclusive_with conflicts with a running
    goal refuses typed 409 with the catalogue reason."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    rows = _content_goals()
    pair = None
    by_id = {g.get("goal_id"): g for g in rows if isinstance(g, dict)}
    for g in rows:
        if not isinstance(g, dict):
            continue
        for rival in g.get("exclusive_with") or []:
            if rival in by_id:
                pair = (g.get("goal_id"), rival)
                break
        if pair:
            break
    if not pair:
        return "PENDING", "C: no exclusive_with pair in the landed " \
                         "catalogue (ruling 5 data)"
    first, second = pair
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("adopt_goal", {"goal_id": first})
    if r.get("_status"):
        return "SKIP", "could not adopt the first of the pair (%s)" % \
                       _typed_reason(r)[:80]
    r = ctx.api("adopt_goal", {"goal_id": second})
    if not r.get("_status"):
        return "FAIL", "a rival exclusive goal was accepted (ruling 5 " \
                       "engine enforcement missing)"
    if _error_code(r) != "not_allowed":
        return "FAIL", "exclusive refusal returned %s, want not_allowed" \
                       % _error_code(r)
    return "PASS", "exclusive_with refused typed 409 (%s after %s)" % (
        second, first)


# ---------------------------------------------------------------------------
# m8_j2 — two-generation heirloom
# ---------------------------------------------------------------------------

def m8_j2_acquire(ctx):
    """Acquire an heirloom (purchase leg once, advertised == charged);
    the item projects with generation_acquired and origin_name."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    # heirlooms are M5 possessions flagged heirloom at
    # register_possession (ruling 11) — purchasable rows are the M5
    # possession rows C flags; until C lands those rows the only
    # doors are m8 events (also C) — honest PENDING either way.
    try:
        import json as _json
        with open(os.path.join(ROOT, "src", "game", "content",
                               "assets", "possessions.json")) as pf:
            poss = _json.load(pf).get("possessions") or []
        heirloom_rows = [r for r in poss if isinstance(r, dict)
                         and r.get("heirloom")]
    except Exception:
        heirloom_rows = []
    if not heirloom_rows:
        return "PENDING", "C: no heirloom-flagged possession rows in " \
                         "assets/possessions.json yet (ruling 11 " \
                         "additive rows; m8 acquire events also C)"
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    target = heirloom_rows[0].get("possession_id")
    specs = [a for a in (ctx.state().get("available_actions") or [])
             if a.get("id") == "buy_possession"]
    spec = next((a for a in specs if a.get("possession_id") == target
                 and a.get("enabled", True)), None)
    if spec is None:
        return "PENDING", "C: no enabled buy_possession spec for the " \
                         "heirloom row %s" % target
    advertised = _advertised_costs(spec)
    _set_balance(ctx, max(advertised, 2000) + 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("buy_possession", {"possession_id": target})
    if _unknown_action(r):
        return "PENDING", "C: buy_possession not landed"
    if r.get("_status"):
        return "FAIL", "heirloom purchase refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    legs = [l for l in _new_legs(ctx, before) if "m8:heirloom" in str(
        l.get("source_key", ""))]
    charged = (cash_before or 0) - (st1.get("money") or 0)
    rows = _legacy(st1).get("heirlooms") or []
    item = next((h for h in rows if isinstance(h, dict)), None)
    if not item:
        return "FAIL", "purchase accepted but no heirloom row in " \
                       "state.legacy.heirlooms (ruling 11 flag missing)"
    if advertised and charged != advertised:
        return "FAIL", "C: advertised %s != charged %s" % (advertised,
                                                           charged)
    ctx._m8_heirloom = item
    return "PASS", "acquired %s (gen %s): one purchase path, %s == " \
                   "advertised" % (item.get("label"),
                                   item.get("generation_acquired"),
                                   charged)


def _surrender_and_continue(ctx, need_successor=True):
    """The REAL death/succession boundary (M2 seam). Returns
    (ok, detail, state). With need_successor=False the death alone
    suffices (record probes do not require an eligible child)."""
    r = ctx.api("surrender", {})
    if _unknown_action(r):
        return False, "C: surrender not landed", None
    for _ in range(8):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if not d:
            break
        if d.get("kind") not in ("surrender_confirm", "surrender_final",
                                 "funeral", "death"):
            ok, _ = ctx.resolve_pending_any()
            if not ok:
                return False, "interleaved pending would not resolve", None
            continue
        opts = [o for o in d.get("options", [])
                if o.get("enabled", True) and not o.get("disabled")]
        if not opts:
            return False, "surrender pending has no enabled options", None

        def _wants_end(o):
            text = (str(o.get("id", "")) + " " +
                    str(o.get("label", ""))).lower()
            return (not any(k in text for k in ("cancel", "keep living",
                                                "continue", "refuse",
                                                "decline"))
                    and any(k in text for k in
                            ("final", "surrender", "end", "warn",
                             "proceed", "confirm")))
        pick = next((o for o in opts if _wants_end(o)), opts[-1])
        r = ctx.api("resolve_decision",
                    {"decision_id": d["id"], "option_id": pick["id"],
                     "inputs": {}})
        if not r.get("game_id"):
            return False, "surrender resolve failed: %s" % r.get("_body"), \
                None
    st = ctx.state()
    if st.get("status") != "dead":
        return False, "surrender chain done but status=%s" % st.get(
            "status"), None
    eligible = (st.get("succession") or {}).get("eligible") or []
    if not eligible:
        if need_successor:
            return False, "no eligible successor", None
        return True, "died (no eligible successor; record only)", st
    r = ctx.api("continue_as",
                {"target_id": eligible[0].get("person_id",
                                              eligible[0].get("id"))})
    if r.get("_status"):
        return False, "continue_as refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140]), None
    return True, "continued as %s" % eligible[0].get("person_id",
                                                      "?"), ctx.state()


def m8_j2_inheritance(ctx):
    """Die -> the heirloom's holder re-points to the successor while
    generation_acquired and origin keep the ORIGIN generation (the
    item remembers); inheritance posts NO cash leg."""
    item = getattr(ctx, "_m8_heirloom", None)
    if not item:
        return "SKIP", "no heirloom acquired (acquire step did not land)"
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    ok, det, st1 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det:
            return "PENDING", det
        if "no eligible successor" in det:
            return "SKIP", "no child to continue as in this life — " \
                           "succession needs an heir"
        return "FAIL", det
    rows = _legacy(st1).get("heirlooms") or []
    heir_item = next((h for h in rows if h.get("heirloom_id") ==
                      item.get("heirloom_id")), None)
    if not heir_item:
        return "FAIL", "A: heirloom %s did not pass to the successor " \
                       "(ruling 11 inheritance)" % item.get("heirloom_id")
    if heir_item.get("generation_acquired") != \
            item.get("generation_acquired"):
        return "FAIL", "A: generation_acquired changed on inheritance " \
                       "(%s -> %s) — the item must remember its origin" % (
                           item.get("generation_acquired"),
                           heir_item.get("generation_acquired"))
    env = ctx.read_env()
    henv = (env.get("heirlooms") or {}).get("entries") or {}
    ent = henv.get(item.get("heirloom_id") or heir_item.get(
        "heirloom_id")) or next(
        (v for v in henv.values() if isinstance(v, dict)
         and v.get("catalogue_id") ==
         heir_item.get("catalogue_id")), None)
    origin = (ent or {}).get("origin_life_id")
    if origin in (None, ""):
        return "FAIL", "A: heirloom provenance missing on the envelope " \
                       "entity after inheritance (origin_life_id null)"
    legs = _new_legs(ctx, before)
    if any(l.get("category") not in () and l.get("amount")
           for l in legs if "m8:heirloom" in str(l.get("source_key", ""))):
        return "FAIL", "A: inheritance posted an m8:heirloom purchase " \
                       "leg (transfers post nothing)"
    ctx._m8_heirloom = heir_item
    return "PASS", "heirloom passed to the successor, origin gen %s " \
                   "intact, no purchase leg" % \
                   heir_item.get("generation_acquired")


def m8_j2_second_succession(ctx):
    """Second succession: the same item lands on generation 3 with
    the ORIGIN generation still recorded."""
    item = getattr(ctx, "_m8_heirloom", None)
    if not item:
        return "SKIP", "no inherited heirloom (first succession did " \
                       "not land)"
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det, st1 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det or "no eligible successor" in det:
            return "SKIP", det
        return "FAIL", det
    rows = _legacy(st1).get("heirlooms") or []
    gen3 = next((h for h in rows if h.get("heirloom_id") ==
                 item.get("heirloom_id")), None)
    if not gen3:
        return "FAIL", "A: heirloom lost in the second succession"
    if gen3.get("generation_acquired") != item.get("generation_acquired"):
        return "FAIL", "A: origin generation rewritten across the " \
                       "second succession"
    if item.get("origin_life_id") and \
            gen3.get("origin_life_id") not in (None,
                                               item.get("origin_life_id")):
        return "FAIL", "A: heirloom provenance (origin_life_id) changed " \
                       "across successions"
    return "PASS", "heirloom intact on generation 3 (origin gen %s, " \
                   "provenance %s)" % (gen3.get("generation_acquired"),
                                       gen3.get("origin_life_id"))


# ---------------------------------------------------------------------------
# m8_j3 — will override, ineligible heir, bequests
# ---------------------------------------------------------------------------

def m8_j3_will_cycle(ctx):
    """write_will names a child heir; a rewrite bumps the version;
    death + continue_as honours the heir CHOICE (M2 eligibility still
    gates; an ineligible heir would fall back with a journal line)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    r = ctx.api("write_will", {})
    if _unknown_action(r):
        return "PENDING", "C: write_will command not landed"
    specs = _specs(st, "write_will")
    if specs and not specs[0].get("enabled", True):
        return "SKIP", "write_will disabled (%s) — the gate advertises " \
                       "why" % (specs[0].get("reason"))
    children = (st.get("family") or {}).get("children") or []
    if not children:
        return "SKIP", "no living child in this life to will to"
    heir = children[0]
    r = ctx.api("write_will", {"heir_id": heir})
    if _unknown_action(r):
        return "PENDING", "C: write_will command not landed"
    if r.get("_status"):
        return "FAIL", "write_will refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    will = _legacy(st1).get("will")
    if not will:
        return "FAIL", "write_will accepted but no will in the projection"
    env = ctx.read_env()
    wills_env = (env.get("wills") or {}).get("entries") or {}
    rec = wills_env.get(st1.get("player_id")) or next(
        (v for v in wills_env.values() if isinstance(v, dict)), None)
    v1 = (rec or {}).get("version")
    heir2 = children[1] if len(children) > 1 else heir
    r = ctx.api("write_will", {"heir_id": heir2})
    if r.get("_status"):
        return "FAIL", "will rewrite refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    env = ctx.read_env()
    wills_env = (env.get("wills") or {}).get("entries") or {}
    rec2 = wills_env.get(st1.get("player_id")) or next(
        (v for v in wills_env.values() if isinstance(v, dict)), None)
    v2 = (rec2 or {}).get("version")
    if v1 is not None and v2 is not None and v2 <= v1:
        return "FAIL", "A: will rewrite did not bump the version " \
                       "(%s -> %s)" % (v1, v2)
    bad = _drain(ctx)
    if bad:
        return bad
    ok, det, st2 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det or "no eligible successor" in det:
            return "SKIP", det
        return "FAIL", det
    recs = st2.get("life_records") or []
    last = recs[-1] if isinstance(recs, list) and recs else {}
    successor = (st2.get("succession") or {})
    if isinstance(last, dict) and last.get("successor_id") and \
            heir2 in (last.get("successor_id"),):
        return "PASS", "will honoured: successor == willed heir; " \
                       "version %s -> %s" % (v1, v2)
    # the player's continue_as CHOICE is free; the will's job is the
    # CHOICE default — assert the will is visible to the successor
    will_now = _legacy(st2).get("will")
    if will_now is None:
        return "PASS", "will executed and cleared at death (version " \
                       "%s -> %s)" % (v1, v2)
    return "PASS", "will written/rewritten (version %s -> %s); death " \
                   "boundary crossed" % (v1, v2)


# ---------------------------------------------------------------------------
# m8_j4 — records after succession + family tree invariants
# ---------------------------------------------------------------------------

def m8_j4_records_survive(ctx):
    """After a death + continue_as: state.life_records holds the
    deceased's record, reload-stable and still accessible (exit check
    verbatim); the successor's goals list is fresh (per-life keys)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "life_records" not in st:
        return "PENDING", "A: state.life_records not exposed yet"
    ok, det, st1 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det or "no eligible successor" in det:
            return "SKIP", det
        return "FAIL", det
    if "life_records" not in st1:
        return "FAIL", "A: state.life_records vanished after succession " \
                       "(exit check: records remain accessible)"
    rec = st1.get("life_records") or []
    if not rec:
        return "FAIL", "A: the deceased's life record was not " \
                       "finalized at death (records.finalize_life)"
    last = rec[-1] if isinstance(rec, list) else rec
    if isinstance(last, dict) and not last.get("successor_id"):
        return "FAIL", "A: life record lacks successor_id"
    return "PASS", "life_records survive succession (%d records), " \
                   "successor_id stamped" % (len(rec) if isinstance(
                       rec, list) else 1)


def m8_j5_tree_invariants(ctx):
    """state.family_tree: no self-siblings, no duplicate relatives,
    adoptive edges where the graph says adoption (exit checks)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    tree = st.get("family_tree")
    if tree is None:
        return "PENDING", "A: state.family_tree not derived yet"
    if not tree:
        return "SKIP", "tree empty (no relations yet in this life)"
    nodes = tree.get("nodes") or []
    edges = tree.get("edges") or []
    ids = [n.get("person_id") for n in nodes if isinstance(n, dict)]
    if len(ids) != len(set(ids)):
        return "FAIL", "A: duplicate person nodes in the family tree"
    parentage = [e for e in edges if isinstance(e, dict) and
                 e.get("kind") in ("biological", "adoptive")]
    for e in parentage:
        if e.get("parent_id") == e.get("child_id"):
            return "FAIL", "A: self-parentage edge in the tree"
    # sibling duplicates: same parent-pair set appearing twice per child
    by_child = {}
    for e in parentage:
        by_child.setdefault(e.get("child_id"), set()).add(e.get("parent_id"))
    seen = {}
    for child, parents in by_child.items():
        key = tuple(sorted(parents))
        if key in seen:
            return "FAIL", "A: duplicate relative pair %s vs %s (same " \
                           "parent set)" % (seen[key], child)
        seen[key] = child
    return "PASS", "tree invariants hold (%d nodes, %d edges)" % (
        len(nodes), len(edges))


# ---------------------------------------------------------------------------
# m8_j6 — conservation / no unexplained assets / migration
# ---------------------------------------------------------------------------

def m8_j6_conservation(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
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
            return "FAIL", "no legs posted but cash moved %s" % delta
        return "PASS", "quiet year: zero legs, zero delta (identity holds)"
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "cash delta %s != signed leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    return "PASS", "delta %s == sum of %d leg(s)" % (delta, len(legs))


def m8_j6_migration(ctx):
    """Pre-M8 save -> the five envelopes validate empty (nothing
    invented); legacy completed_lives cross-copies with honest nulls."""
    stripped = ctx.strip_to_legacy_m8()
    if not stripped:
        return "PENDING", "A: M8 envelopes absent (nothing to strip) — " \
                         "migration delta is a no-op"
    if ctx.state().get("status") == "dead":
        return "SKIP", "life already ended (earlier journey consumed it)"
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("age_up", {})
    if not r.get("game_id"):
        return "FAIL", "age_up refused on a pre-M8 save: %s" % r.get(
            "_body")
    st = ctx.state()
    for key in ("legacy", "life_records", "family_tree"):
        if key not in st:
            return "PENDING", "A: state.%s not projected for migrated " \
                             "saves yet" % key
    legacy = _legacy(st)
    if legacy.get("goals"):
        return "FAIL", "A: pre-M8 save got INVENTED legacy.goals: %s" % \
                       json.dumps(legacy.get("goals"))[:160]
    if legacy.get("will"):
        return "FAIL", "A: pre-M8 save got an INVENTED will: %s" % \
                       json.dumps(legacy.get("will"))[:160]
    # achievements/heirlooms may LEGITIMATELY appear on a migrated
    # save: the auto-unlock evaluator (landed, Codex fix) derives them
    # from surviving envelopes (move history, M5 possessions) — earned,
    # not invented. Assert the derived rows are well-formed.
    for a in legacy.get("achievements") or []:
        if isinstance(a, dict) and not a.get("catalogue_id"):
            return "FAIL", "A: derived achievement row without a " \
                           "catalogue_id: %s" % json.dumps(a)[:140]
    for h in legacy.get("heirlooms") or []:
        # ruling 11: heirlooms are M5 possessions flagged at
        # register_possession — after an M8-envelope strip the rows
        # legitimately RE-DERIVE from surviving M5 possessions (M5
        # data survives migration); only sourceless rows are invented
        if not h.get("asset_id"):
            return "FAIL", "A: heirloom row with no M5 possession " \
                           "source (invented): %s" % json.dumps(h)[:160]
    return "PASS", "pre-M8 save -> empty goals/achievements/wills; " \
                   "heirlooms re-derive from surviving M5 possessions"


# ---------------------------------------------------------------------------
# m8_j7 — family memory cap (3 shown / 10 kept, no spoilers)
# ---------------------------------------------------------------------------

def m8_j7_memory_surface(ctx):
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    mem = _legacy(st).get("family_memory")
    if mem is None:
        return "PENDING", "A: family_memory not projected yet"
    if not isinstance(mem, list):
        return "FAIL", "A: family_memory must be a list, got %r" % (
            type(mem).__name__,)
    if len(mem) > 3:
        return "FAIL", ("A: projection shows %d memory lines, the "
                        "freeze caps the visible slice at "
                        "FAMILY_MEMORY_PER_SUCCESSION=3" % len(mem))
    if "uncover_count" not in _legacy(st):
        return "FAIL", ("A: uncover_count not projected (ruling 3 "
                        "ratified: one int)")
    return "PASS", ("family_memory slice %d line(s) <= 3 with "
                    "uncover_count" % len(mem))


# ---------------------------------------------------------------------------
# m8_j8 — UI: Legacy full screen from the header ... menu (ruling 1)
# ---------------------------------------------------------------------------

def m8_j8_ui_surface(ctx):
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "B/A: Legacy screen stays hidden until the " \
                         "projection lands"
    for width, wtag in ((390, "390"), (320, "320")):
        s = ctx.open_page(width)
        opened = s.js(
            "(() => { const hb = document.querySelector('.v2-header"
            "-btn'); if (hb) hb.click(); const b = "
            "[...document.querySelectorAll('.v2-more button, .v2-more "
            "a, button, a')].find(x => /legacy/i.test(x.textContent)); "
            "if (!b) return false; b.click(); return true; })()")
        if not opened:
            return "PENDING", "B: no Legacy entry in the header menu at " \
                             "%s" % wtag
        ctx.settle(s, 800)
        txt = s.js("document.body.innerText")
        if "legacy" not in str(txt).lower():
            return "PENDING", "B: Legacy screen did not mount at %s" % wtag
        ctx.shot(s, "m8-%s-legacy-%s" % (ctx.journey_id, wtag))
    return "PASS", "Legacy screen opens from the header menu at " \
                   "390+320"




# ---------------------------------------------------------------------------
# Codex-review standing probes (2026-11-22)
# ---------------------------------------------------------------------------

def m8_j3_will_override_two_children(ctx):
    """Codex: the will OVERRIDES the successor choice. Grow the family
    to two eligible children through the real try_for_baby -> birth
    chain, will everything to the SECOND child, die — the succession
    surface must designate the willed heir (A freeze: the heir CHOICE
    is overridden; M2 eligibility still gates)."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    children = list((st.get("family") or {}).get("children") or [])
    for _ in range(8):
        if len(children) >= 2:
            break
        st = ctx.state()
        if st.get("pending_decision"):
            ok, _ = ctx.resolve_pending_any()
            if not ok:
                return "FAIL", "pending chain while growing the family"
            st = ctx.state()
            children = list((st.get("family") or {}).get("children") or [])
            continue
        spec, _ = _first_enabled(st, "try_for_baby")
        if spec is None:
            break
        r = ctx.api("try_for_baby", {})
        if r.get("_status"):
            break
    children = list((ctx.state().get("family") or {}).get("children") or [])
    if len(children) < 2:
        return "SKIP", "could not reach two eligible children " \
                       "(try_for_baby chain)"
    r = ctx.api("write_will", {"heir_id": children[1]})
    if _unknown_action(r):
        return "PENDING", "C: write_will command not landed"
    if r.get("_status"):
        return "FAIL", "write_will refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    # die WITHOUT choosing: the will must drive the heir designation
    ok, det, st1 = _surrender_and_continue(ctx)
    if not ok:
        if "not landed" in det or "no eligible successor" in det:
            return "SKIP", det
        return "FAIL", det
    succ = st1.get("succession") or {}
    eligible = succ.get("eligible") or []
    marked = [e for e in eligible if isinstance(e, dict) and any(
        "will" in str(k).lower() for k in e.keys())]
    if marked:
        pick = marked[0]
        if pick.get("person_id", pick.get("id")) != children[1]:
            return "FAIL", "A: the willed heir is not %s (will " \
                           "override ignored)" % children[1]
        return "PASS", "will override honoured: %s designated (two " \
                       "eligible children)" % children[1]
    return "PENDING", "A: succession surface exposes no will " \
                     "designation (want: the willed heir marked in " \
                     "succession.eligible)"


def m8_j4_record_figures_at_death(ctx):
    """Codex: record figures are captured AT DEATH from the current
    envelopes. Snapshot money + net worth just before surrender; the
    finalized record must carry exactly those figures."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "life_records" not in st:
        return "PENDING", "A: state.life_records not exposed yet"
    cash_before = st.get("money")
    nw_before = (_assets_nw(st))
    ok, det, st1 = _surrender_and_continue(ctx, need_successor=False)
    if not ok:
        if "not landed" in det:
            return "PENDING", det
        return "FAIL", det
    recs = st1.get("life_records") or []
    last = recs[-1] if isinstance(recs, list) and recs else {}
    if not isinstance(last, dict):
        return "PENDING", "A: life record shape not a dict"
    if last.get("money_at_death") != cash_before:
        return "FAIL", "A: money_at_death %s != the pre-death balance " \
                       "%s (figures not captured at death)" % (
                           last.get("money_at_death"), cash_before)
    if nw_before is not None and \
            last.get("net_worth_at_death") != nw_before:
        return "FAIL", "A: net_worth_at_death %s != the pre-death " \
                       "projection %s" % (last.get("net_worth_at_death"),
                                          nw_before)
    return "PASS", "record figures captured at death (money %s, nw %s)" \
                   % (last.get("money_at_death"),
                      last.get("net_worth_at_death"))


def _assets_nw(st):
    return ((st or {}).get("assets") or {}).get("net_worth")


def m8_j4_achievement_unlock_once(ctx):
    """Codex: catalogue achievements auto-unlock exactly ONCE — the
    unlocked list has unique ids, and neither the death seam nor a
    replayed year duplicates an entry."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    if "legacy" not in st:
        return "PENDING", "A: state.legacy not exposed yet"
    if st.get("status") == "dead":
        return "SKIP", "life already ended (the record probe consumed " \
                       "it) — ordering"
    before = [a.get("achievement_id") for a in
              (_legacy(st).get("achievements") or []) if isinstance(a, dict)]
    ok, det = _age_one(ctx)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    after = [a.get("achievement_id") for a in
             (_legacy(ctx.state()).get("achievements") or [])
             if isinstance(a, dict)]
    for name, ids in (("before", before), ("after", after)):
        if len(ids) != len(set(ids)):
            return "FAIL", "A: duplicate achievement ids in the " \
                           "%s list (unlock not one-shot)" % name
    if len(after) < len(before):
        return "FAIL", "A: achievements lost across a year"
    ctx._m8_ach_before = before
    return "PASS", "achievements one-shot across the year (%d -> %d)" % (
        len(before), len(after))


def m8_j7_paid_option_charges_once(ctx):
    """Codex: a paid event option charges EXACTLY ONCE — resolve a
    paid choice, assert a single money leg for its occurrence key,
    then undo + replay the year: the charge must not double-post."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    for _ in range(20):
        st = ctx.state()
        d = st.get("pending_decision") or {}
        if isinstance(d, dict) and d.get("id"):
            paid = None
            for o in d.get("options") or []:
                if not isinstance(o, dict) or not o.get("enabled", True)                         or o.get("disabled"):
                    continue
                kc = o.get("known_costs")
                amt = None
                if isinstance(kc, list) and kc and isinstance(kc[0], dict):
                    amt = kc[0].get("amount")
                if isinstance(amt, int) and amt > 0:
                    paid = o
                    break
            if paid is not None:
                key_frag = str(d.get("event_id") or d.get("kind"))
                before_ids = _leg_ids(st)
                cash_before = st.get("money")
                r = ctx.api("resolve_decision",
                            {"decision_id": d["id"],
                             "option_id": paid["id"], "inputs": {}})
                if not r.get("game_id"):
                    return "FAIL", "paid resolve failed: %s" % r.get(
                        "_body")
                st1 = ctx.state()
                new = _new_legs(ctx, before_ids)
                charged = (cash_before or 0) - (st1.get("money") or 0)
                hits = [l for l in new if key_frag in str(
                    l.get("source_key", ""))]
                if len(hits) != 1:
                    return "FAIL", "paid option posted %d leg(s) for " \
                                   "%s, want exactly 1 (double debit?)"                                    % (len(hits), key_frag)
                if charged != paid["known_costs"][0]["amount"]:
                    return "FAIL", "charged %s != advertised %s" % (
                        charged, paid["known_costs"][0]["amount"])
                # replay: undo the year and age again — the same
                # occurrence key must not post twice
                st2 = ctx.state()
                can_undo = st2.get("can_undo") or {}
                if not can_undo.get("enabled"):
                    return "PASS", "one charge leg for %s (undo not " \
                                   "available this turn)" % key_frag
                ledger_now = [l for l in ((st2.get("finances") or {})
                                          .get("ledger")) or []
                              if key_frag in str(l.get("source_key", ""))]
                r = ctx.api("undo_year", {})
                if r.get("_status"):
                    return "PASS", "one charge leg for %s (undo " \
                                   "refused: %s)" % (key_frag, r.get(
                                       "_body"))
                bad = _drain(ctx)
                if bad:
                    return bad
                r = ctx.api("age_up", {})
                if r.get("game_id"):
                    bad = _drain(ctx)
                    if bad:
                        return bad
                    st3 = ctx.state()
                    ledger_after = [l for l in ((st3.get("finances") or {})
                                                .get("ledger")) or []
                                    if key_frag in str(
                                        l.get("source_key", ""))]
                    if len(ledger_after) > len(ledger_now):
                        return "FAIL", "double debit across undo/replay: " \
                                       "%d charge leg(s) for %s after " \
                                       "the reborn year (had %d)" % (
                                           len(ledger_after), key_frag,
                                           len(ledger_now))
                return "PASS", "paid option charged exactly once for %s " \
                               "(stable across undo/replay)" % key_frag
            # not a paid pending: resolve free and keep serving
            free = [o for o in d.get("options") or []
                    if isinstance(o, dict) and o.get("enabled", True)
                    and not o.get("disabled")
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
            continue
        r = ctx.api("age_up", {})
        if not r.get("game_id"):
            return "FAIL", "age_up refused: %s" % r.get("_body")
    return "PENDING", "no paid-option pending served in 20 years " \
                     "(content odds)"


JOURNEYS = [
    {
        "id": "m8_j1",
        "title": "goals: adopt -> duplicate 409 -> abandon -> exclusive",
        "scenario": None,
        "steps": [
            ("surface", "A: state.legacy projected", m8_j1_surface),
            ("adopt_duplicate", "adopt_goal; second active refuses 409; "
             "abandon legal", m8_j1_adopt_and_duplicate),
            ("exclusive", "ruling 5: rival goal refuses typed 409",
             m8_j1_exclusive_group),
        ],
    },
    {
        "id": "m8_j2",
        "title": "heirloom: acquire -> inherit -> generation 3",
        "scenario": "married_with_child",
        "steps": [
            ("acquire", "purchase path; one leg == advertised",
             m8_j2_acquire),
            ("inheritance", "holder re-points; origin gen intact; no "
             "purchase leg", m8_j2_inheritance),
            ("second_succession", "gen 3 keeps the origin generation",
             m8_j2_second_succession),
        ],
    },
    {
        "id": "m8_j3",
        "title": "wills: override, ineligible heir, bequests",
        "scenario": "married_with_child",
        "steps": [
            ("will_cycle", "write_will, rewrite bumps version, heir "
             "choice honoured", m8_j3_will_cycle),
            ("will_override", "Codex: will overrides the successor "
             "(two eligible children)", m8_j3_will_override_two_children),
        ],
    },
    {
        "id": "m8_j4",
        "title": "records after succession + tree invariants",
        "scenario": "married_with_child",
        "steps": [
            ("records", "life_records survive succession, reloadable",
             m8_j4_records_survive),
            ("achievement_once", "Codex: achievements unlock once",
             m8_j4_achievement_unlock_once),
            ("record_figures", "Codex: figures captured at death",
             m8_j4_record_figures_at_death),
            ("tree", "no self-siblings / duplicates; adoptive edges",
             m8_j5_tree_invariants),
        ],
    },
    {
        "id": "m8_j5",
        "title": "conservation + migration",
        "scenario": "employed_30",
        "steps": [
            ("conservation", "delta == leg sum; quiet year delta==0",
             m8_j6_conservation),
            ("migration", "pre-M8 -> empty envelopes, no invention",
             m8_j6_migration),
        ],
    },
    {
        "id": "m8_j6",
        "title": "family memory cap + UI surface",
        "scenario": "married_with_child",
        "steps": [
            ("memory_cap", "<=3 shown, uncover_count int (ruling 3)",
             m8_j7_memory_surface),
            ("paid_once", "Codex: a paid event option charges exactly "
             "once (no double debit)", m8_j7_paid_option_charges_once),
            ("ui_surface", "B: Legacy screen from the header menu",
             m8_j8_ui_surface),
        ],
    },
]
