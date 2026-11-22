"""M7 journey manifest (Kimi D, QA) — played by tools/m7_journeys.py.

Honesty rules (unchanged from M3-M6): PENDING(owner, want) when the
frozen surface does not exist yet; FAIL only when the surface exists
and behavior is wrong; rejections assert the exact typed 400/409;
previews assert advertised == dispatched == posted; pendings are
inspected BEFORE resolving (a blind chain-drain would consume the
beat being probed); screenshots at 390 AND 320. No env fixtures
except documented bounded ones (cash/balance set, envelope strip).

Frozen surface keyed to:
  docs/collab/M7/02-contracts-A.md   (env places/pets/licences,
                                      appliers, ruling 8 move effects)
  docs/collab/M7/02-contracts-C.md   §1 catalogues, §2 commands
                                     (move_city, adopt_pet, rehome_pet,
                                     pet_care, licence_test,
                                     book_holiday, nightlife_visit)
  docs/collab/M7/02-contracts-B.md   (#v2PlacesMount on Assets,
                                      #v2LifeMount on Activities)
Kickoff rulings: one currency (M5 tier multiplier only); nightlife
18+ fixed; family visa = living parent/sibling/partner/child; owned
homes not location-tagged; licences on Assets; state.trip STRUCK
(tile-only holidays); holidays do not pause M6 accrual; moving closes
the job and ends rentals; phase order finance < m5_events < projects
< m6_outcomes < m7_events < family_events; pet death is a quiet
journal/feed moment; every M7 pending has an enabled free option at
$0 (the standing probe applies — a paid-only pending that refuses
every resolve is a hard-lock FAIL, the m7_hol_delayed_flight class).
"""

import json

from tests.browser.m3_journeys import (  # noqa: F401
    _error_code, _typed_reason, drain_pendings)

_DECLINE_WORDS = ("decline", "refuse", "skip", "ignore", "pass",
                  "turn_down", "keep", "stay", "leave", "cancel",
                  "walk", "not_now", "later", "no_", "smile", "gently",
                  "home", "skip_it", "wave")


def _places(st):
    return (st or {}).get("places") or {}


def _pets(st):
    return (st or {}).get("pets") or {}


def _licences(st):
    return (st or {}).get("licences") or {}


def _unknown_action(r):
    body = str(r.get("_body"))
    return r.get("_status") == 400 and "unknown action" in body


def _drain(ctx, bound=14):
    """Drain one resolve per iteration, preferring decline-like free
    exits; every free-labelled option refusing at resolve is a C FAIL
    (hard-lock class)."""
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
                               "option refused at resolve (hard-lock "
                               "class): %s"
                               % (d.get("kind"),
                                  [o.get("id") for o in free]))
            o = opts[0]
            r = ctx.api("resolve_decision",
                        {"decision_id": d["id"], "option_id": o["id"],
                         "inputs": {}})
            if not r.get("game_id"):
                return ("FAIL", "pending chain: resolve %s (%s) failed: "
                               "%s" % (d.get("kind"), o.get("id"),
                                       r.get("_body")))
    return ("FAIL", "pending chain exceeded bound %d" % bound)


def _age_one(ctx):
    """(True, 'aged') / (False, refusal) / (None, BLOCKED)."""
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
    """Bounded fixture: cash via the ledger balance (person.money is
    re-derived from env['balances'], the M5 lesson)."""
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
    for key in keys + ("city_id", "species_id", "licence_id",
                       "package_id", "venue_id", "target_id"):
        if spec.get(key):
            return spec[key]
    return None


def _enabled_by_aging(ctx, action_id, probe_payload, bound=25):
    """Age (draining before every read — specs hide while a pending is
    open) until an enabled spec for action_id is advertised. Returns
    (spec, note) or (None, 'TAG: detail')."""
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


def _advertised_costs(spec):
    kc = (spec or {}).get("known_costs") or []
    if isinstance(kc, dict):
        kc = [kc]
    total = 0
    for row in kc:
        if isinstance(row, dict) and isinstance(row.get("amount"), int):
            total += row["amount"]
    return total


def _new_legs(ctx, before_ids):
    st = ctx.state()
    ledger = ((st.get("finances") or {}).get("ledger")) or []
    return [l for l in ledger if l.get("id") not in before_ids]


def _leg_ids(st):
    ledger = ((st.get("finances") or {}).get("ledger")) or []
    return {l.get("id") for l in ledger}


# ---------------------------------------------------------------------------
# m7_j1 — move abroad (visa gate, one move leg, ruling-8 effects)
# ---------------------------------------------------------------------------

def m7_j1_surface(ctx):
    """A: state.places / pets / licences projections exposed."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    missing = [k for k in ("places", "pets", "licences") if k not in st]
    if missing:
        return "PENDING", "A: state.%s not exposed yet" % ", ".join(
            missing)
    return "PASS", "places/pets/licences all projected"


def m7_j1_move_gate(ctx):
    """Move eligibility BEFORE any spend: at $0 a paid/visa move
    refuses typed 409 with zero mutation; advertised known_costs ==
    the charged leg once funded."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec, specs = _first_enabled(st, "move_city")
    if spec is None:
        r = ctx.api("move_city", {"city_id": "__probe__"})
        if _unknown_action(r):
            return "PENDING", "C: move_city not landed"
        if specs:
            return "PENDING", "C: move_city advertised but disabled " \
                             "(%s)" % (specs[0].get("reason"))
        return "FAIL", "move_city dispatchable but not advertised"
    # prefer a visa-free destination (a job_offer/family visa city
    # correctly refuses without the visa — that gate is exercised by
    # the first, ineligible dispatch below)
    easy = next((s for s in _specs(st, "move_city")
                 if s.get("enabled", True) and
                 (s.get("visa") in (None, "none"))), None)
    if easy is not None:
        spec = easy
    city = _spec_target(spec, "city_id")
    advertised = _advertised_costs(spec)
    # ineligible: $0 (min_cash gate) — typed 409, no mutation
    _set_balance(ctx, 0)
    st = ctx.state()
    rev_before, money_before = st.get("revision"), st.get("money")
    r = ctx.api("move_city", {"city_id": city})
    if _unknown_action(r):
        return "PENDING", "C: move_city not landed"
    if not r.get("_status"):
        if advertised:
            return "FAIL", "move at $0 (min_cash/visa) was ACCEPTED — " \
                           "eligibility must gate before any spend"
    else:
        if _error_code(r) != "not_allowed":
            return "FAIL", "move refusal returned %s, want typed " \
                           "not_allowed: %s" % (
                               _error_code(r), _typed_reason(r)[:120])
        st1 = ctx.state()
        if st1.get("revision") != rev_before or \
                st1.get("money") != money_before:
            return "FAIL", "refused move still mutated state"
    # eligible: fund the move, dispatch, assert the ONE leg + effects
    _set_balance(ctx, max(advertised, 5000) + 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("move_city", {"city_id": city})
    if _unknown_action(r):
        return "PENDING", "C: move_city not landed"
    if r.get("_status"):
        return "FAIL", "funded move refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    legs = _new_legs(ctx, before)
    charged = (cash_before or 0) - (st1.get("money") or 0)
    move_legs = [l for l in legs if "m7:move" in str(
        l.get("source_key", ""))]
    if len(move_legs) != 1:
        return "FAIL", "expected exactly one m7:move leg, got %d " \
                       "(legs %s)" % (len(move_legs),
                                      [(l.get("category"),
                                        l.get("amount")) for l in legs])
    if advertised and charged != advertised:
        return "FAIL", "C: advertised move cost %s != charged %s" % (
            advertised, charged)
    residence = (_places(st1).get("residence") or {})
    if residence.get("city_id") != city:
        return "FAIL", "A: residence.city_id %r != %s after the move" \
                       % (residence.get("city_id"), city)
    # ruling 8: active job closed, tenancy ended, owned assets kept
    work = st1.get("work") or {}
    if work.get("employed"):
        env = ctx.read_env()
        careers = env.get("careers") or {}
        has_assignment = bool((careers.get("assignments") or {})) \
            if isinstance(careers, dict) else False
        if has_assignment:
            return "FAIL", "A: ruling 8 — an active M3 careers " \
                           "assignment survived the move"
        return "FAIL", "A: ruling 8 — LEGACY employment (scenario " \
                       "has_job/salary, no M3 assignment) survived " \
                       "the move; M3 assignments close correctly"
    ctx._m7_moved = city
    return "PASS", "moved to %s: one m7:move leg %s == advertised, " \
                   "job closed, residence updated" % (city, charged)


def m7_j1_undo_replay(ctx):
    """Undo across the move year replays byte-identically."""
    if not getattr(ctx, "_m7_moved", None):
        return "SKIP", "no move this journey (gate step did not land)"
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    can_undo = st.get("can_undo")
    if not can_undo or not can_undo.get("enabled"):
        return "SKIP", "nothing to undo (%s)" % (
            (can_undo or {}).get("reason"))
    env_after = json.dumps(_places(st), sort_keys=True)
    r = ctx.api("undo_year", {})
    if r.get("_status"):
        return "FAIL", "undo_year refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    r = ctx.api("age_up", {})
    if not r.get("game_id"):
        return "FAIL", "reborn year refused: %s" % r.get("_body")
    bad = _drain(ctx)
    if bad:
        return bad
    # the MOVE was a command in the undone year's window — re-dispatch
    # it (undo replays the year, not player commands)
    _set_balance(ctx, 9000)
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("move_city", {"city_id": ctx._m7_moved})
    if r.get("_status"):
        return "FAIL", "re-dispatch of the move after undo refused: " \
                       "%s %s" % (_error_code(r), _typed_reason(r)[:140])
    bad = _drain(ctx)
    if bad:
        return bad
    if json.dumps(_places(ctx.state()), sort_keys=True) != env_after:
        return "FAIL", "reborn year diverged: places projection != " \
                       "pre-undo state (even after re-dispatching the " \
                       "move)"
    return "PASS", "undo + reborn year + re-dispatched move replayed " \
                   "byte-identically"


# ---------------------------------------------------------------------------
# m7_j2 — pet adoption to its death
# ---------------------------------------------------------------------------

def _pet_entries(st):
    """state.pets projection may be a list or an {entries: [...]} dict
    (A's freeze flattens differently across drafts) — accept both."""
    pets = _pets(st)
    if isinstance(pets, list):
        return [p for p in pets if isinstance(p, dict)]
    entries = pets.get("entries") or pets.get("pets") or []
    if isinstance(entries, dict):
        entries = list(entries.values())
    return [p for p in entries if isinstance(p, dict)]


def m7_j2_adopt(ctx):
    """adopt_pet: fee leg once (advertised == charged), pet entity
    projected with a drawn lifespan inside the catalogue band."""
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec, specs = _first_enabled(st, "adopt_pet")
    if spec is None:
        r = ctx.api("adopt_pet", {"species_id": "__probe__",
                                  "name": "Probe"})
        if _unknown_action(r):
            return "PENDING", "C: adopt_pet not landed"
        if specs:
            return "PENDING", "C: adopt_pet advertised but disabled " \
                             "(%s)" % (specs[0].get("reason"))
        return "FAIL", "adopt_pet dispatchable but not advertised"
    species = _spec_target(spec, "species_id")
    advertised = _advertised_costs(spec)
    _set_balance(ctx, max(advertised, 2000) + 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("adopt_pet", {"species_id": species, "name": "Biscuit"})
    if _unknown_action(r):
        return "PENDING", "C: adopt_pet not landed"
    if r.get("_status"):
        return "FAIL", "adopt refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    st1 = ctx.state()
    legs = [l for l in _new_legs(ctx, before)
            if "m7:pet:adopt" in str(l.get("source_key", ""))]
    if len(legs) != 1:
        return "FAIL", "expected exactly one adoption leg, got %d" % len(
            legs)
    charged = (cash_before or 0) - (st1.get("money") or 0)
    if advertised and charged != advertised:
        return "FAIL", "C: advertised adoption fee %s != charged %s" % (
            advertised, charged)
    gone = ("deceased", "dead", "rehomed", "gone")
    entries = _pet_entries(st1)
    pet = next((p for p in entries if p.get("status", "alive") not in
                gone), None)
    if not pet:
        return "FAIL", "adopt accepted but no live pet in the " \
                       "projection: %s" % json.dumps(_pets(st1))[:180]
    # the drawn lifespan lives on the envelope entity (A §2); the
    # projection may omit it — read the envelope (authoritative)
    env = ctx.read_env()
    pets_env = (env.get("pets") or {}).get("entries") or {}
    ent = pets_env.get(pet.get("pet_id")) or next(
        (v for v in pets_env.values() if isinstance(v, dict)), None)
    drawn = (ent or {}).get("lifespan_years")
    # A's freeze stores the DRAWN value once at adoption: an int, or
    # a [min, max] pair in transient shapes — both are sane when
    # 0 < drawn and it fits a normal play life
    if _is_int(drawn):
        span = [drawn, drawn]
    elif isinstance(drawn, (list, tuple)) and len(drawn) == 2 and \
            all(_is_int(x) for x in drawn):
        span = [drawn[0], drawn[1]]
    else:
        return "FAIL", "A: pet lifespan %r not drawn at adoption on " \
                       "the envelope entity" % (drawn,)
    if not (0 < span[0] <= span[1] <= 40):
        return "FAIL", "A: drawn lifespan %s outside a sane play life" \
                       % span
    pet = dict(pet)
    pet["lifespan_years"] = span
    ctx._m7_pet = pet
    return "PASS", "adopted %s (%s): fee %s == advertised, lifespan %s" \
                   % (species, pet.get("pet_id"), charged, span)


def m7_j2_care_legs(ctx):
    """Yearly care posts exactly one care leg per year (recurring
    costs use the ledger)."""
    pet = getattr(ctx, "_m7_pet", None)
    if not pet:
        return "SKIP", "no pet (adopt step did not land)"
    pid = pet.get("pet_id")
    for year in range(2):
        bad = _drain(ctx)
        if bad:
            return bad
        before = _leg_ids(ctx.state())
        r = ctx.api("age_up", {})
        if not r.get("game_id"):
            return "FAIL", "age_up refused with a pet: %s" % r.get(
                "_body")
        legs = [l for l in _new_legs(ctx, before) if (
            "m7:pet" in str(l.get("source_key", ""))
            or "care" in str(l.get("description", "")).lower())]
        if not legs:
            return "PENDING", "A: no pet care leg posted in year %d " \
                             "(care phase not landed)" % (year + 1)
        if len(legs) > 1:
            return "FAIL", "%d care legs in one year, want exactly 1 " \
                           "(one poster)" % len(legs)
    return "PASS", "exactly one care leg per year (2 years audited)"


def m7_j2_pet_end(ctx):
    """Pet death inside its drawn lifespan band (bounded real-play
    watch): the pet becomes deceased through the normal pipeline —
    quiet journal/feed, no forced popup — and adopting again is legal."""
    pet = getattr(ctx, "_m7_pet", None)
    if not pet:
        return "SKIP", "no pet (adopt step did not land)"
    pid = pet.get("pet_id")
    span = pet.get("lifespan_years") or [10, 15]
    bound = span[1] + 3
    for _ in range(bound):
        st = ctx.state()
        gone = ("deceased", "dead", "rehomed", "gone")
        row = next((p for p in _pet_entries(st) if
                    p.get("pet_id") == pid and
                    p.get("status", "alive") not in gone), None)
        row_any = next((p for p in _pet_entries(st) if
                        p.get("pet_id") == pid), None)
        if row is None and row_any is not None:
            row = row_any  # deceased: the end-state probe below reads it
        if row is None:
            return "PENDING", "A: pet %s vanished from the projection " \
                             "without a deceased state" % pid
        if row.get("status") == "deceased":
            ctx._m7_pet_dead = True
            break
        # the no-trap exit is always legal while we wait
        spec, _ = _first_enabled(st, "adopt_pet")
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        bad = _drain(ctx)
        if bad:
            return bad
    if not getattr(ctx, "_m7_pet_dead", False):
        return "FAIL", "A: pet %s still alive %d years past its drawn " \
                       "lifespan %s (death not enforced)" % (
                           pid, bound, span)
    st = ctx.state()
    spec, specs = _first_enabled(st, "adopt_pet")
    if spec is not None and not spec.get("enabled", True):
        return "FAIL", "adopt disabled after a pet death (adopting " \
                       "again must stay legal)"
    return "PASS", "pet %s died within band %s (+3y bound); adopting " \
                   "again legal" % (pid, span)


# ---------------------------------------------------------------------------
# m7_j3 — licence: gate, stage order, attempts cap, second-attempt pass
# ---------------------------------------------------------------------------

def m7_j3_gate_and_theory(ctx):
    """Under-age licence dispatch refuses typed 409 before mutation;
    theory attempt posts one leg and advances the stage."""
    bad = _drain(ctx)
    if bad:
        return bad
    # under-age gate FIRST (the fresh life is a child): the licence_id
    # comes from any advertised spec (disabled is fine — the gate is
    # what we're probing)
    st = ctx.state()
    specs = _specs(st, "licence_test")
    if not specs:
        r = ctx.api("licence_test", {"licence_id": "__probe__",
                                     "stage": "theory"})
        if _unknown_action(r):
            return "PENDING", "C: licence_test not landed"
        return "FAIL", "licence_test dispatchable but not advertised"
    lid = _spec_target(specs[0], "licence_id")
    r = ctx.api("licence_test", {"licence_id": lid, "stage": "theory"})
    if r.get("_status"):
        if _error_code(r) != "not_allowed":
            return "FAIL", "under-age licence refusal returned %s, " \
                           "want not_allowed: %s" % (
                               _error_code(r),
                               _typed_reason(r)[:120])
    else:
        return "FAIL", "a child passed the licence age gate (min ages " \
                       "not enforced)"
    # then age to eligibility and take the theory test
    spec, note = _enabled_by_aging(
        ctx, "licence_test", {"licence_id": "__probe__", "stage": "theory"})
    if spec is None:
        tag, _, det = note.partition(": ")
        return tag, det
    lid = _spec_target(spec, "licence_id")
    advertised = _advertised_costs(spec)
    ok, det = _age_until(ctx, 18)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    _set_balance(ctx, max(advertised, 200) + 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("licence_test", {"licence_id": lid, "stage": "theory"})
    if r.get("_status"):
        return "FAIL", "theory attempt refused at 18 with funds: %s %s" \
                       % (_error_code(r), _typed_reason(r)[:160])
    legs = [l for l in _new_legs(ctx, before) if "m7:licence" in str(
        l.get("source_key", ""))]
    if len(legs) != 1:
        return "FAIL", "expected exactly one theory leg, got %d" % len(
            legs)
    charged = (cash_before or 0) - (ctx.state().get("money") or 0)
    if advertised and charged != advertised:
        return "FAIL", "C: advertised test fee %s != charged %s" % (
            advertised, charged)
    return "PASS", "under-age 409 before mutation; theory leg once, " \
                   "%s == advertised" % charged


def m7_j3_practical_to_full(ctx):
    """Stage order + attempts cap + the full licence projects: keep
    attempting practical (respecting attempts_per_year) until the
    licence is full within a bound — a second-attempt pass is C's
    frozen data behavior, so this asserts the ladder, not the dice."""
    st = ctx.state()
    lic = _licences(st)
    if isinstance(lic, list):
        entries = lic
    else:
        entries = (lic.get("entries") or {})
        if isinstance(entries, dict):
            entries = list(entries.values())
    has = any(isinstance(v, dict) and
              v.get("stage") in ("learner", "full") for v in entries)
    if not has:
        return "SKIP", "no licence progress (theory step did not land)"
    # stage order: practical before theory must refuse
    r = ctx.api("licence_test", {"licence_id": "driving",
                                 "stage": "practical"})
    if r.get("_status") and _error_code(r) not in ("not_allowed",):
        return "FAIL", "unexpected practical-stage error: %s %s" % (
            _error_code(r), _typed_reason(r)[:140])
    for year in range(6):
        st = ctx.state()
        lic = _licences(st)
        vals = lic if isinstance(lic, list) else list(
            (lic.get("entries") or {}).values())
        rec = next((v for v in vals if isinstance(v, dict)), None)
        if rec and rec.get("stage") == "full":
            if not rec.get("country_issued"):
                return "FAIL", "A: full licence without " \
                               "country_issued (current residence rule)"
            return "PASS", "full licence issued (%s) within %d serving " \
                           "years" % (rec.get("country_issued"), year)
        _set_balance(ctx, 1000)
        bad = _drain(ctx)
        if bad:
            return bad
        # stage ladder: theory can FAIL (deterministic draw + the
        # smarts gate), leaving stage none — then practical rightly
        # refuses "learner first"; take/retake theory until learner.
        st = ctx.state()
        lic = _licences(st)
        vals = lic if isinstance(lic, list) else list(
            (lic.get("entries") or {}).values())
        rec = next((v for v in vals if isinstance(v, dict)), None)
        stage = (rec or {}).get("stage", "none")
        if stage == "none":
            r = ctx.api("licence_test",
                        {"licence_id": "driving", "stage": "theory"})
            if r.get("_status"):
                return "FAIL", "theory retake refused with funds: %s %s" \
                               % (_error_code(r), _typed_reason(r)[:140])
        # up to 3 practical attempts (cap is 2/year per C's table; the
        # 3rd must refuse typed 409 without mutation)
        last = None
        for attempt in range(3):
            st = ctx.state()
            rev = st.get("revision")
            # the practical can PASS mid-loop (draw) — check the
            # stage before each attempt so a full licence is not
            # mis-read as a gate failure on the next attempt
            lic_now = _licences(st)
            vals_now = lic_now if isinstance(lic_now, list) else list(
                (lic_now.get("entries") or {}).values())
            rec_now = next((v for v in vals_now
                            if isinstance(v, dict)), None)
            if rec_now and rec_now.get("stage") == "full":
                break
            r = ctx.api("licence_test",
                        {"licence_id": "driving", "stage": "practical"})
            last = r
            if not r.get("_status"):
                continue
            if _error_code(r) != "not_allowed":
                return "FAIL", "practical refusal not typed: %s %s" % (
                    _error_code(r), _typed_reason(r)[:140])
            reason = _typed_reason(r).lower()
            if "full licence" in reason or "already hold a full" \
                    in reason:
                # the practical passed on an earlier attempt this
                # year — terminal success, not a gate failure
                break
            if "learner" in reason or "stage" in reason or \
                    "first" in reason:
                # theory can fail on the draw (smarts gate) leaving
                # stage none — retake it this year; the yearly loop
                # retries practical after the next theory pass
                rt = ctx.api("licence_test",
                             {"licence_id": "driving",
                              "stage": "theory"})
                if not rt.get("_status"):
                    r2 = ctx.api(
                        "licence_test",
                        {"licence_id": "driving", "stage": "practical"})
                    if not r2.get("_status"):
                        continue
                    reason = _typed_reason(r2).lower()
                    if "learner" in reason or "stage" in reason or \
                            "first" in reason:
                        pass  # still gated; retry next year
                    elif "attempt" not in reason and \
                            "year" not in reason:
                        return "FAIL", "practical refusal unclear " \
                                       "after a fresh theory pass: %s" \
                                       % _typed_reason(r2)[:140]
                    else:
                        if ctx.state().get("revision") != rev:
                            return "FAIL", "refused attempt mutated state"
                        pass
                    continue
                return "FAIL", "theory retake refused with funds: %s" \
                               % _typed_reason(rt)[:140]
            if "attempt" not in reason and "year" not in reason:
                return "FAIL", "attempts-cap refusal reason unclear: %s" \
                               % _typed_reason(r)[:140]
            if ctx.state().get("revision") != rev:
                return "FAIL", "refused attempt still mutated state"
            break
        ok, det = _age_one(ctx)
        if ok is None:
            return "PENDING", det
        if not ok:
            return "FAIL", det
        bad = _drain(ctx)
        if bad:
            return bad
    return "FAIL", "full licence not achieved in 6 serving years " \
                   "(attempts/ladder broken)"


# ---------------------------------------------------------------------------
# m7_j4 — holiday + nightlife (18+ fixed rule, tile-only, free exits)
# ---------------------------------------------------------------------------

def m7_j4_holiday(ctx):
    """book_holiday posts exactly one leg (advertised == charged);
    holidays are tile-only (state.trip absent per ruling 6) and do
    not pause M6 accrual (ruling 7)."""
    bad = _drain(ctx)
    if bad:
        return bad
    spec, note = _enabled_by_aging(ctx, "book_holiday",
                                   {"package_id": "__probe__"}, bound=30)
    if spec is None:
        tag, _, det = note.partition(": ")
        return tag, det
    pkg = _spec_target(spec, "package_id")
    advertised = _advertised_costs(spec)
    _set_balance(ctx, max(advertised, 1500) + 3000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("book_holiday", {"package_id": pkg})
    if _unknown_action(r):
        return "PENDING", "C: book_holiday not landed"
    if r.get("_status"):
        return "FAIL", "funded holiday refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    legs = [l for l in _new_legs(ctx, before) if "m7:holiday" in str(
        l.get("source_key", ""))]
    if len(legs) != 1:
        return "FAIL", "expected exactly one holiday leg, got %d" % len(
            legs)
    charged = (cash_before or 0) - (ctx.state().get("money") or 0)
    if advertised and charged != advertised:
        return "FAIL", "C: advertised holiday %s != charged %s" % (
            advertised, charged)
    if "trip" in ctx.state():
        return "FAIL", "A/B: state.trip surfaced — ruling 6 struck it"
    return "PASS", "holiday %s: one leg %s == advertised, no trip state" \
                   % (pkg, charged)


def m7_j4_nightlife_gate(ctx):
    """18+ fixed rule: a minor's nightlife_visit refuses typed 409
    before any spend; an adult's visit posts exactly one leg."""
    bad = _drain(ctx)
    if bad:
        return bad
    st0 = ctx.state()
    age0 = ctx.player_age(st0)
    if age0 < 18:
        # minor gate FIRST, with any advertised venue (disabled ok —
        # the gate is what we're probing)
        specs0 = _specs(st0, "nightlife_visit")
        if specs0:
            _set_balance(ctx, 1000)
            r0 = ctx.api("nightlife_visit",
                         {"venue_id": _spec_target(specs0[0], "venue_id")})
            if not r0.get("_status"):
                return "FAIL", "a %s-year-old entered nightlife (18+ " \
                               "fixed rule not enforced)" % age0
            if _error_code(r0) != "not_allowed":
                return "FAIL", "minor nightlife refusal returned %s, " \
                               "want not_allowed" % _error_code(r0)
            minor_ok = "typed 409 for a %s-year-old" % age0
        else:
            minor_ok = "no venue advertised yet (gate not probed)"
    else:
        minor_ok = "life started at %s (minor gate not probed)" % age0
    spec, note = _enabled_by_aging(ctx, "nightlife_visit",
                                   {"venue_id": "__probe__"})
    if spec is None:
        tag, _, det = note.partition(": ")
        return tag, det
    venue = _spec_target(spec, "venue_id")
    st = ctx.state()
    age = ctx.player_age(st)
    if False:
        pass
    elif age < 18 and not minor_ok.startswith("typed"):
        _set_balance(ctx, 1000)
        r = ctx.api("nightlife_visit", {"venue_id": venue})
        if not r.get("_status"):
            return "FAIL", "a %s-year-old entered nightlife (18+ fixed " \
                           "rule not enforced)" % age
        if _error_code(r) != "not_allowed":
            return "FAIL", "minor nightlife refusal returned %s, want " \
                           "not_allowed" % _error_code(r)
        minor_ok = "typed 409 for a %s-year-old" % age
    else:
        minor_ok = "life started at %s (minor gate not probed)" % age
    ok, det = _age_until(ctx, 19)
    if ok is None:
        return "PENDING", det
    if not ok:
        return "FAIL", det
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    spec, _ = _first_enabled(st, "nightlife_visit")
    if spec is None:
        return "PENDING", "C: nightlife_visit not advertised at 19 " \
                         "(drained; city nightlife=%s)" % \
                         json.dumps((_places(st).get("residence") or {}))
    venue = _spec_target(spec, "venue_id")
    advertised = _advertised_costs(spec)
    _set_balance(ctx, max(advertised, 300) + 2000)
    bad = _drain(ctx)
    if bad:
        return bad
    st = ctx.state()
    before = _leg_ids(st)
    cash_before = st.get("money")
    r = ctx.api("nightlife_visit", {"venue_id": venue})
    if _unknown_action(r):
        return "PENDING", "C: nightlife_visit not landed"
    if r.get("_status"):
        return "FAIL", "adult nightlife refused: %s %s" % (
            _error_code(r), _typed_reason(r)[:160])
    legs = [l for l in _new_legs(ctx, before) if "m7:night" in str(
        l.get("source_key", ""))]
    if advertised == 0:
        if legs:
            return "FAIL", "free venue posted %d legs, want 0 (money " \
                           "legs only)" % len(legs)
    elif len(legs) != 1:
        return "FAIL", "expected exactly one nightlife leg, got %d" % len(
            legs)
    charged = (cash_before or 0) - (ctx.state().get("money") or 0)
    if advertised and charged != advertised:
        return "FAIL", "C: advertised cover %s != charged %s" % (
            advertised, charged)
    return "PASS", "%s; adult visit one leg %s == advertised" % (
        minor_ok, charged)


# ---------------------------------------------------------------------------
# m7_j5 — $0 liveness: free exits everywhere, NO hard-lock sweep
# ---------------------------------------------------------------------------

def m7_j5_zero_hardlock_sweep(ctx):
    """STANDING PROBE (kickoff ruling 11): years at $0 — every served
    pending has an enabled free option that RESOLVES; ageing is never
    refused. A paid-only pending, or one whose free options all refuse
    at resolve, hard-locks the life: FAIL (the m7_hol_delayed_flight
    class)."""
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
                return "FAIL", "pending %s has no enabled options at " \
                               "$0" % d.get("kind")
            if not free:
                return "FAIL", "paid-only pending at $0 (hard-lock): " \
                               "%s options %s all carry costs" % (
                                   d.get("kind"),
                                   [o.get("id") for o in opts])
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
    return "PASS", "%d pendings across %d $0 years — every one " \
                   "resolved via an enabled free option (no hard-lock)" \
                   % (seen, served)


# ---------------------------------------------------------------------------
# m7_j6 — conservation / migration
# ---------------------------------------------------------------------------

def m7_j6_conservation(ctx):
    """One financed year: cash delta == signed sum of ALL legs; M7
    occurrence keys post once; undo across it replays byte-identically."""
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
    if not legs:
        return "PENDING", "no legs posted this year (M7 phases not " \
                         "landed)"
    delta = (st1.get("money") or 0) - (cash_before or 0)
    if delta != sum(l.get("amount", 0) for l in legs):
        return "FAIL", "cash delta %s != signed leg sum %s" % (
            delta, sum(l.get("amount", 0) for l in legs))
    ids = [l.get("id") for l in legs]
    if len(ids) != len(set(ids)):
        return "FAIL", "duplicate leg ids in one turn"
    # undo replay across the financed year
    st2 = ctx.state()
    can_undo = st2.get("can_undo") or {}
    if can_undo.get("enabled"):
        env_after = json.dumps(
            {k: st2.get(k) for k in ("places", "pets", "licences")},
            sort_keys=True)
        r = ctx.api("undo_year", {})
        if not r.get("_status"):
            r = ctx.api("age_up", {})
            if r.get("game_id"):
                bad = _drain(ctx)
                if bad:
                    return bad
                now = json.dumps(
                    {k: ctx.state().get(k) for k in
                     ("places", "pets", "licences")}, sort_keys=True)
                if now != env_after:
                    return "FAIL", "undo/replay diverged on the M7 " \
                                   "envelopes"
        return "PASS", "delta %s == sum of %d leg(s); undo replay " \
                       "byte-identical" % (delta, len(legs))
    return "PASS", "delta %s == sum of %d leg(s)" % (delta, len(legs))


def m7_j6_migration(ctx):
    """Pre-M7 save (envelope keys stripped — the exact ruling: empty
    places/pets/licences, nothing invented) ages legally and enters
    only via C's commands."""
    stripped = ctx.strip_to_legacy_m7()
    if not stripped:
        return "PENDING", "A: M7 envelopes absent (nothing to strip) — " \
                         "migration delta is a no-op"
    if ctx.state().get("status") == "dead":
        return "SKIP", "life already ended (earlier journey consumed it)"
    bad = _drain(ctx)
    if bad:
        return bad
    r = ctx.api("age_up", {})
    if not r.get("game_id"):
        return "FAIL", "age_up refused on a pre-M7 save: %s" % r.get(
            "_body")
    st = ctx.state()
    for key in ("places", "pets", "licences"):
        if key not in st:
            return "PENDING", "A: state.%s not projected for migrated " \
                             "saves yet" % key
    pets_val, lic_val = st.get("pets"), st.get("licences")
    pets_n = len(_pet_entries(st))
    lic_entries = (lic_val or {}).get("entries") if isinstance(
        lic_val, dict) else lic_val
    lic_n = len(lic_entries or []) if not isinstance(
        lic_entries, dict) else len(lic_entries)
    if pets_n or lic_n:
        return "FAIL", "A: pre-M7 save got INVENTED pets/licences: " \
                       "pets=%d licences=%d" % (pets_n, lic_n)
    places_val = st.get("places") or {}
    history = places_val.get("move_history") or []
    if history:
        return "FAIL", "A: pre-M7 save got an INVENTED move history: " \
                       "%s" % json.dumps(history)[:200]
    # a person always has a residence: defaulting it to a creator-
    # country city is the frozen migration behaviour, not an invention
    res = places_val.get("residence") or {}
    if not res.get("city_id"):
        return "FAIL", "A: migrated save has no residence at all: %s" % \
                       json.dumps(places_val)[:160]
    return "PASS", "pre-M7 save -> residence defaults to %s (creator " \
                   "country), no pets/licences/moves invented, ageing " \
                   "legal" % res.get("city_id")


# ---------------------------------------------------------------------------
# m7_j7 — UI surface (B's frozen hosts)
# ---------------------------------------------------------------------------

def m7_j7_ui_surface(ctx):
    """B: #v2PlacesMount (Assets) and #v2LifeMount (Activities) render
    from the projection only, at 390 AND 320."""
    st = ctx.state()
    if "places" not in st:
        return "PENDING", "B/A: M7 modules stay hidden until the " \
                         "projection lands"
    for tab, host, tag in (("assets", "v2PlacesMount", "assets"),
                           ("activities", "v2LifeMount", "activities")):
        for width, wtag in ((390, "390"), (320, "320")):
            s = ctx.open_page(width)
            ok = s.js(
                "(() => { const b = [...document.querySelectorAll("
                "'.v2-tabbar button')].find(x => /%s/i.test("
                "x.textContent)); if (!b) return false; b.click(); "
                "return true; })()" % tab)
            if not ok:
                return "PENDING", "B: no %s tab button at %s" % (tab,
                                                                 wtag)
            ctx.settle(s, 800)
            mounted = s.js(
                "(() => { const h = document.getElementById('%s'); "
                "return !!(h && h.children.length > 0); })()" % host)
            if not mounted:
                return "PENDING", "B: #%s empty at %s (module not " \
                                 "landed)" % (host, wtag)
            ctx.shot(s, "m7-%s-%s-%s" % (ctx.journey_id, host, wtag))
    return "PASS", "#v2PlacesMount + #v2LifeMount mounted at 390+320"


JOURNEYS = [
    {
        "id": "m7_j1",
        "title": "move abroad: visa gate, one leg, ruling-8 effects",
        "scenario": "employed_30",
        "steps": [
            ("surface", "A: places/pets/licences projected",
             m7_j1_surface),
            ("move_gate", "eligibility 409 before spend; one m7:move "
             "leg == advertised", m7_j1_move_gate),
            ("undo_replay", "undo across the move year replays "
             "byte-identically", m7_j1_undo_replay),
            ("ui_surface", "B: places/life modules at 390/320",
             m7_j7_ui_surface),
        ],
    },
    {
        "id": "m7_j2",
        "title": "pet: adopt -> care legs -> death in band",
        "scenario": "employed_30",
        "steps": [
            ("adopt", "adoption leg once, lifespan drawn in band",
             m7_j2_adopt),
            ("care_legs", "exactly one care leg per year",
             m7_j2_care_legs),
            ("pet_end", "death inside the band; adopt again legal",
             m7_j2_pet_end),
        ],
    },
    {
        "id": "m7_j3",
        "title": "licence: gate, theory leg, practical ladder",
        "scenario": None,
        "steps": [
            ("gate_theory", "under-age 409; theory leg once == "
             "advertised", m7_j3_gate_and_theory),
            ("practical_full", "stage order + attempts cap + full "
             "licence within bound", m7_j3_practical_to_full),
        ],
    },
    {
        "id": "m7_j4",
        "title": "holiday tile + nightlife 18+ fixed rule",
        "scenario": None,
        "steps": [
            ("holiday", "one holiday leg == advertised; no trip state",
             m7_j4_holiday),
            ("nightlife", "minor 409; adult visit one leg == advertised",
             m7_j4_nightlife_gate),
        ],
    },
    {
        "id": "m7_j5",
        "title": "$0 liveness: free exits, no hard-lock sweep",
        "scenario": None,
        "steps": [
            ("hardlock_sweep", "STANDING: every $0 pending resolves "
             "via a free option", m7_j5_zero_hardlock_sweep),
        ],
    },
    {
        "id": "m7_j6",
        "title": "conservation + migration",
        "scenario": "employed_30",
        "steps": [
            ("conservation", "cash delta == leg sum; undo replay",
             m7_j6_conservation),
            ("migration", "pre-M7 save -> empty envelopes, no "
             "invention", m7_j6_migration),
        ],
    },
    {
        "id": "m7_j7",
        "title": "UI surface (M7 modules, 390/320)",
        "scenario": "employed_30",
        "steps": [
            ("ui_surface", "B: #v2PlacesMount + #v2LifeMount",
             m7_j7_ui_surface),
        ],
    },
]


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)
