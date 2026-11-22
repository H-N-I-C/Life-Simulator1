"""M10 envelopes (A-owned, FROZEN §2 + rulings 1/2/9/12).

`env["businesses"]` also carries the per-person tax_arrears counter
(ruling 2) and pending realized gains (taxed at the next m10_pl).
Zero rng: every variation is hash-derived from the creation
fingerprint (stored market history, ruling 12).
"""

import hashlib

SCHEMA_VERSION = 1
TAX_RATE_BP = 2000            # ruling 1: flat 20% on business profit
                              # and investment income (A config)
PAYOUT_NUM, PAYOUT_DEN = 1, 2   # ruling 1: 50% dividend payout
BUSINESS_STATUSES = ("active", "sold", "closed", "bankrupt")


def new_businesses_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {}, "tax_arrears": {}, "pending_gains": {}}


def new_market_state(env):
    return {"schema_version": SCHEMA_VERSION,
            "basis": env.get("creation", {}).get("fingerprint", ""),
            "year_index": 0, "prices": {}}


def new_portfolio_state():
    return {"schema_version": SCHEMA_VERSION, "holdings": {}}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure_businesses(env):
    st = env.get("businesses")
    if st is None:
        st = new_businesses_state()
        env["businesses"] = st
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("entries"), dict) \
            or not isinstance(st.get("tax_arrears"), dict) \
            or not isinstance(st.get("pending_gains"), dict):
        raise ValueError("businesses envelope has an invalid shape")
    for bid, b in st["entries"].items():
        if not isinstance(b, dict) or b.get("business_id") != bid:
            raise ValueError("businesses.entries record")
        if b.get("status") not in BUSINESS_STATUSES:
            raise ValueError("business status")
        for field in ("capital_paid_in", "cash"):
            if not isinstance(b.get(field), int):
                raise ValueError(f"business {field}")
    return st


def ensure_market(env):
    mk = env.get("market")
    if mk is None:
        mk = new_market_state(env)
        env["market"] = mk
    if not isinstance(mk, dict) \
            or mk.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(mk.get("prices"), dict) \
            or not isinstance(mk.get("year_index"), int):
        raise ValueError("market envelope has an invalid shape")
    return mk


def ensure_portfolio(env):
    pf = env.get("portfolio")
    if pf is None:
        pf = new_portfolio_state()
        env["portfolio"] = pf
    if not isinstance(pf, dict) \
            or pf.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(pf.get("holdings"), dict):
        raise ValueError("portfolio envelope has an invalid shape")
    return pf


def det_hash(basis, *parts):
    """The M10 determinism core: hash(basis:parts) -> [0, 1000)."""
    seed = ":".join([str(basis)] + [str(p) for p in parts]).encode(
        "utf-8")
    return int.from_bytes(hashlib.sha256(seed).digest()[:4],
                          "big") % 1000
