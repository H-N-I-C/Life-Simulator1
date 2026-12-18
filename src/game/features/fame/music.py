"""M11 music specialist track (A-owned, FROZEN §5 + rulings 1/4/8).

The ONE specialist track, wired into the M3 careers system (ruling
8): joining/advancing creates REAL careers assignments so wages,
payroll suspension, and the work view all work unchanged. Every step
requires C's REAL prerequisites (instrument skill + gigs played) —
never time. A "break" promotes via `advance_track` (C's break events
call it after a big gig). Under-18 gigs are small sums with parental
framing (ruling 4); management and the top contracts are 18+ flat.
Zero rng: salary/pay draws are hash-derived from the fingerprint.
"""

from src.game.features.fame.state import det_hash, ensure_fame

# instrument skill lookup keys (C's skills catalogue names the
# instrument skill; the first present wins — flagged to C)
SKILL_KEYS = ("instrument", "music", "instruments", "guitar",
              "piano", "violin")
MANAGER_PAY_MULT_NUM, MANAGER_PAY_MULT_DEN = 5, 4   # +25%


def _track():
    try:
        from src.game.content import fame as content
        data = content.load_music_track()
        if isinstance(data, dict) and data.get("roles"):
            return data
    except Exception:
        pass
    return {"roles": [], "gigs": []}


def _music_state(env):
    fm = ensure_fame(env)
    return fm.setdefault("music", {"role_id": None,
                                   "gigs_played": 0,
                                   "manager": False})


def _skill_value(env, person):
    from src.game.features.careers import core as careers_core
    values = careers_core.skill_values(env, person.person_id)
    for key in SKILL_KEYS:
        if isinstance(values.get(key), (int, float)):
            return int(values[key])
    return 0


def _role(role_id):
    return next((r for r in _track()["roles"]
                 if r["role_id"] == role_id), None)


def _followers(env, person):
    from src.game.features.fame.state import total_followers
    return total_followers(env)


def _check_requirements(env, person, requires, what):
    """Shared gate for roles and gigs: C's requires dict
    ({instrument_skill, gigs_played, followers})."""
    needs = requires or {}
    if needs.get("instrument_skill") \
            and _skill_value(env, person) < int(
                needs["instrument_skill"]):
        raise PermissionError(
            f"your playing isn't ready for {what} yet")
    if needs.get("gigs_played") \
            and _music_state(env)["gigs_played"] < int(
                needs["gigs_played"]):
        raise PermissionError(
            f"you haven't played enough gigs for {what} yet")
    if needs.get("followers") \
            and _followers(env, person) < int(needs["followers"]):
        raise PermissionError(
            f"you need a bigger audience for {what}")


def _band_draw(env, person, band, salt):
    lo, hi = int(band[0]), int(band[1])
    roll = det_hash(env, "music", salt, person.person_id)
    return lo + roll * (hi - lo + 1) // 1000


def _assign(env, person, role):
    """Create the REAL M3 assignment for a track role so payroll
    works through the frozen machinery."""
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    salary = _band_draw(env, person, role["wage_band_per_year"],
                        role["role_id"])
    asn_id = f"ca_{st['next_num']}"
    st["next_num"] += 1
    current = careers_core.active_assignment(env, person.person_id)
    if current is not None:
        careers_core._close_assignment(
            st, person.person_id, current, "promoted",
            careers_core._attempt_bucket(env))
    st["assignments"][person.person_id] = {
        "assignment_id": asn_id, "role_id": role["role_id"],
        "employer_id": "music_track", "salary": salary,
        "hours": 25, "accepted_turn":
            careers_core._attempt_bucket(env),
        "accepted_age": person.age, "role_tenure": 0,
        "status": "active", "specialist": "music"}
    careers_core.apply_adapter(env, person)
    return salary


def join_track(env, person, *, role_id):
    """Enter the track at a level whose requirements are met (C's
    join command calls this; audition events use play_gig)."""
    role = _role(role_id)
    if role is None:
        raise ValueError(f"unknown track role: {role_id}")
    music = _music_state(env)
    if music["role_id"] is not None:
        raise PermissionError("you're already on the track")
    if person.age < int(role.get("min_age") or 0):
        raise PermissionError(
            f"you must be at least {role['min_age']} for that")
    _check_requirements(env, person, role.get("requires"),
                        "that step")
    music["role_id"] = role_id
    salary = _assign(env, person, role)
    return {"role_id": role_id, "salary": salary}


def advance_track(env, person):
    """The BREAK seam: C's break events call this after a big gig.
    Promotes one level when the NEXT role's REAL prerequisites are
    met (typed 409 otherwise); recreates the assignment at the new
    wage band."""
    music = _music_state(env)
    current_id = music["role_id"]
    roles = _track()["roles"]
    index = next((i for i, r in enumerate(roles)
                  if r["role_id"] == current_id), -1)
    if index < 0:
        raise PermissionError("you're not on the track")
    if index + 1 >= len(roles):
        raise PermissionError("you're at the top of the track")
    nxt = roles[index + 1]
    if person.age < int(nxt.get("min_age") or 0):
        raise PermissionError(
            f"you must be at least {nxt['min_age']} for that")
    _check_requirements(env, person, nxt.get("requires"),
                        "that step")
    music["role_id"] = nxt["role_id"]
    salary = _assign(env, person, nxt)
    return {"role_id": nxt["role_id"], "salary": salary}


def quit_track(env, person):
    """ALWAYS legal (free exit): leave the track; the music
    assignment closes and the met level can be rejoined later."""
    music = _music_state(env)
    from src.game.features.careers import core as careers_core
    st = careers_core.ensure(env)
    current = careers_core.active_assignment(env, person.person_id)
    if current is not None and (
            current.get("specialist") == "music"
            or current.get("employer_id") == "music_track"):
        careers_core._close_assignment(
            st, person.person_id, current, "left",
            careers_core._attempt_bucket(env))
        st["assignments"].pop(person.person_id, None)
        careers_core.apply_adapter(env, person)
    music["role_id"] = None
    return music


def clear_track_role(env, role_id):
    """Codex M11 #1: called by the common careers authority when a
    music assignment exits (public resign, dismissal/retirement,
    replacement, or moving away) so the Fame/Occupation summaries
    never disagree with the actual assignment."""
    music = _music_state(env)
    if music["role_id"] is not None and (
            role_id is None or music["role_id"] == role_id):
        music["role_id"] = None
    return music


def play_gig(env, person, *, gig_id):
    """Play a catalogued gig: C's gates re-checked inside (min_age,
    instrument skill, followers for the big stages). The pay is a
    hash draw inside C's pay_band; under-18 gigs are small sums with
    parental framing (ruling 4) — no contract gates the small ones.
    Claude R2 ruling (Codex M11 #3): once the year's BUSK_PER_YEAR_CAP
    is spent, under-18 busking refuses typed not_allowed with the
    exact gig_eligibility reason (no unpaid practice); a partial
    remainder still clamps the final payout. Returns (amount,
    gigs_played)."""
    gig = next((g for g in _track()["gigs"]
                if g["gig_id"] == gig_id), None)
    if gig is None:
        raise ValueError(f"unknown gig: {gig_id}")
    if person.age < int(gig.get("min_age") or 0):
        raise PermissionError(
            f"you must be at least {gig['min_age']} for that gig")
    _check_requirements(env, person, gig.get("requires"),
                        "that gig")
    if person.age < 18:
        from src.game.features.fame.deals import (
            SMALL_SUMS_EXHAUSTED_REASON, small_sums_remaining)
        if small_sums_remaining(env) <= 0:
            raise PermissionError(SMALL_SUMS_EXHAUSTED_REASON)
    music = _music_state(env)
    amount = _band_draw(env, person, gig["pay_band"], gig_id)
    if music.get("manager"):
        amount = amount * MANAGER_PAY_MULT_NUM \
            // MANAGER_PAY_MULT_DEN
    paid = amount
    if amount > 0:
        if person.age >= 18:
            from src.game.features.fame.deals import gig_payout
            gig_payout(env, person, amount=amount,
                       gig_label=gig["label"])
        else:
            paid = _minor_gig_leg(env, person, amount=amount,
                                  gig_label=gig["label"])
    music["gigs_played"] += 1
    return paid, music["gigs_played"]


def _minor_gig_leg(env, person, *, amount, gig_label):
    """Under-18 gig money: small sums, parental framing, no
    contract — its own leg family, dedicated counter, and THE SAME
    small-sums cap as busking (Codex M11 #3). play_gig refuses once
    the cap is exhausted; a final gig inside the cap clamps its payout
    to the remaining budget."""
    from src.game.features.fame.deals import cap_small_sums
    from src.game.finance import Ledger
    from src.game.features.fame.state import _turn
    allowed = cap_small_sums(env, amount)
    if allowed <= 0:
        return 0
    fm = ensure_fame(env)
    fm["minor_gig_count"] = fm.get("minor_gig_count", 0) + 1
    Ledger(env).post_many(_turn(env), person.age, [{
        "phase": "m11",
        "occurrence_id": f"m11:minor_gig:{fm['minor_gig_count']}",
        "account_owner_id": person.person_id, "category": "income",
        "amount": allowed, "description": f"Gig: {gig_label}"}])
    return allowed


def hire_manager(env, person):
    """18+ FLAT (ruling 4). A manager multiplies gig pay by 5/4 and
    opens the big-stage gates C content assumes; C's command prices
    the fee through its own leg."""
    if person.age < 18:
        raise PermissionError(
            "you must be 18 or older to sign a manager")
    music = _music_state(env)
    if music["role_id"] is None:
        raise PermissionError("you're not on the track")
    if music.get("manager"):
        raise PermissionError("you already have a manager")
    music["manager"] = True
    return music


def fire_manager(env, person):
    """ALWAYS legal: end the management agreement."""
    music = _music_state(env)
    if not music.get("manager"):
        raise PermissionError("you don't have a manager")
    music["manager"] = False
    return music


def next_step_ready(env, person):
    """Codex M11 #2 (A side): TRUE when the player is on the track
    and the NEXT music step's REAL prerequisites are met — C's
    showcase resolver gates on this before calling advance_track
    (the v3 leaf is `music_next_step_ready`)."""
    music = _music_state(env)
    current_id = music["role_id"]
    roles = _track()["roles"]
    index = next((i for i, r in enumerate(roles)
                  if r["role_id"] == current_id), -1)
    if index < 0 or index + 1 >= len(roles):
        return False
    nxt = roles[index + 1]
    if person.age < int(nxt.get("min_age") or 0):
        return False
    try:
        _check_requirements(env, person, nxt.get("requires"),
                            "that step")
    except PermissionError:
        return False
    return True


def track_state(env, person):
    music = _music_state(env)
    return {"role_id": music["role_id"],
            "gigs_played": music["gigs_played"],
            "manager": bool(music.get("manager"))}


def gig_eligibility(env, person, gig_id):
    """Read-only gig gate for advertised specs (Codex M11 #3): the
    exact min_age/skill/gigs/followers and under-18 small-sums checks
    play_gig re-checks at dispatch. Returns (ok, reason). Once a
    minor's BUSK_PER_YEAR_CAP is spent, the tile and dispatch both
    refuse with SMALL_SUMS_EXHAUSTED_REASON (Claude R2 ruling: no
    unpaid practice); the free walk-away stays legal."""
    from src.game.features.fame.deals import (
        SMALL_SUMS_EXHAUSTED_REASON, small_sums_remaining)
    gig = next((g for g in _track()["gigs"]
                if g["gig_id"] == gig_id), None)
    if gig is None:
        return False, "that gig isn't available"
    if person.age < int(gig.get("min_age") or 0):
        return False, f"you must be at least {gig['min_age']} for that gig"
    try:
        _check_requirements(env, person, gig.get("requires"),
                            "that gig")
    except PermissionError as e:
        return False, str(e)
    if person.age < 18 and small_sums_remaining(env) <= 0:
        return False, SMALL_SUMS_EXHAUSTED_REASON
    return True, None
