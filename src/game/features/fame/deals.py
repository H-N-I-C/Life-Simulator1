"""M11 deals, gigs, and busking (A-owned, FROZEN §6 + rulings 3/4).

Deals and gigs are 18+ FLAT (ruling 4); ONE deal per sponsor event —
no re-sign flow (ruling 3). Busking is the minors' path (ruling 4):
small sums, capped per year, parental framing rides C's content.
"""

from src.game.features.fame.state import (
    BUSK_PER_YEAR_CAP, _turn, ensure_fame)

# Claude R2 ruling: once the year's small-sums cap is spent, under-18
# busking is unavailable (no unpaid practice). Dispatch and the
# read-only eligibility query share this exact reason text.
SMALL_SUMS_EXHAUSTED_REASON = (
    "you've busked enough small change this year — next year brings a "
    "fresh cap")


def _post_leg(env, person, occurrence, category, amount,
              description):
    from src.game.finance import Ledger
    Ledger(env).post_many(_turn(env), person.age, [{
        "phase": "m11", "occurrence_id": occurrence,
        "account_owner_id": person.person_id, "category": category,
        "amount": amount, "description": description}])


def _check_adult(person, what):
    if person.age < 18:
        raise PermissionError(
            f"you must be 18 or older to sign {what}")


def sign_deal(env, person, *, payout, sponsor_label):
    """The sponsorship applier (ruling 3: one deal per sponsor
    event — C calls this once per event; no renegotiation)."""
    _check_adult(person, "a sponsorship deal")
    if not isinstance(payout, int) or isinstance(payout, bool) \
            or payout <= 0:
        raise ValueError("payout must be a positive int")
    fm = ensure_fame(env)
    fm["deals_signed"] += 1
    n = fm["deals_signed"]
    _post_leg(env, person, f"m11:sponsor:{n}", "income", payout,
              f"Sponsorship: {sponsor_label}")
    return n


def gig_payout(env, person, *, amount, gig_label):
    """The MUSIC track's gig money seam (ruling 1: one track, in
    Occupation via the careers extension). The occurrence key uses a
    DEDICATED per-life gig counter (undo-safe via the envelope) —
    deals_signed must never key money legs (two paid gigs with no
    deal between them would collide)."""
    _check_adult(person, "a gig contract")
    if not isinstance(amount, int) or amount <= 0:
        raise ValueError("amount must be a positive int")
    fm = ensure_fame(env)
    fm["gig_count"] = fm.get("gig_count", 0) + 1
    _post_leg(env, person, f"m11:gig:{fm['gig_count']}", "income",
              amount, f"Gig: {gig_label}")
    return amount


def small_sums_remaining(env):
    """Read-only remaining small-change budget for this year (Codex
    M11 #3): C's busking specs read this to show cap exhaustion
    honestly; the free walk-away stays legal."""
    fm = ensure_fame(env)
    used = fm.setdefault("busked_this_year", {}).get(_turn(env), 0)
    return max(0, BUSK_PER_YEAR_CAP - used)


def cap_small_sums(env, amount):
    """The SINGLE small-sums authority (Codex M11 #3): clamps any
    under-18 street money to what remains of the year's
    BUSK_PER_YEAR_CAP. Returns the ALLOWED amount. Once the cap is
    spent, the gig/busk appliers refuse before calling here (Claude
    R2 ruling: no unpaid practice); the walk-away stays free."""
    remaining = small_sums_remaining(env)
    allowed = max(0, min(amount, remaining))
    year = _turn(env)
    busked = ensure_fame(env).setdefault("busked_this_year", {})
    busked[year] = busked.get(year, 0) + allowed
    return allowed


def busk(env, person, *, amount):
    """Busking (ruling 4): small sums, capped per year, no contract
    — the under-18 path with parental framing in C's content."""
    if not isinstance(amount, int) or isinstance(amount, bool) \
            or amount <= 0:
        raise ValueError("amount must be a positive int")
    remaining = small_sums_remaining(env)
    if remaining <= 0:
        raise PermissionError(SMALL_SUMS_EXHAUSTED_REASON)
    if amount > remaining:
        raise PermissionError(
            "that's more than small-change busking this year")
    year = _turn(env)
    fm = ensure_fame(env)
    cap_small_sums(env, amount)
    fm["busk_count"] = fm.get("busk_count", 0) + 1
    _post_leg(env, person, f"m11:busk:{year}:{fm['busk_count']}",
              "income", amount, "Busking")
    return amount


def deals_signed(env, person):
    return ensure_fame(env)["deals_signed"]
