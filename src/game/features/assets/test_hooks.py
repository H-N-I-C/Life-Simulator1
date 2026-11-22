"""M5 TEST HOOKS — tests only, NEVER a player path.

D's journeys need the arrears ladder reachable deterministically
through real play (job loss -> missed payments -> repossession) without
grinding a life into poverty. The hook is ENVELOPE state
(`env["assets"]["test_force_miss"]`), so it rides the undo snapshot,
survives save/reload, and replays byte-identically like every other
envelope key. No command, rule action, or event can set it — only this
module writes it, and only test code imports this module.
"""

_FORCE_MISS_KEY = "test_force_miss"


def force_miss_next_payments(env, person, count=1):
    """TEST HOOK: the next `count` scheduled loan payments for this
    household are treated as unaffordable in the finance phase (the
    payment is missed, missed_years increments, the late-fee leg posts
    exactly as a real cash shortfall would). Cash itself is untouched —
    money conservation probes see the same legs a real arrears life
    produces."""
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise ValueError("count must be a positive int")
    assets = env.setdefault("assets", {})
    flags = assets.setdefault(_FORCE_MISS_KEY, {})
    flags[person.person_id] = flags.get(person.person_id, 0) + count
    return flags[person.person_id]


def consume_forced_miss(env, person):
    """Internal: the finance phase consumes ONE forced miss per
    scheduled payment attempt. Returns True when this payment must be
    treated as unaffordable."""
    assets = env.get("assets") or {}
    flags = assets.get(_FORCE_MISS_KEY) or {}
    left = flags.get(person.person_id, 0)
    if left <= 0:
        return False
    if left == 1:
        flags.pop(person.person_id, None)
        if not flags:
            assets.pop(_FORCE_MISS_KEY, None)
    else:
        flags[person.person_id] = left - 1
    return True
