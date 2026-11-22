"""M10 read-only accessors (A-owned, FROZEN §9)."""

from src.game.features.business.business import active_business


def business_profit_at_least(env, person, value):
    b = active_business(env, person)
    if b is None or not b.get("pl_history"):
        return False
    last = list(b["pl_history"].values())[-1]
    return last.get("profit", 0) >= int(value)
