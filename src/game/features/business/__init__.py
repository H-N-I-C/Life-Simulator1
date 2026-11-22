"""M10 business & investing (A-owned, FROZEN v1 + kickoff rulings).

Three additive envelopes — `env["businesses"]` (ONE active business
per life, ruling 9; the business account is a DISTINCT ledger owner,
ruling 10), `env["market"]` (the seeded market: stored per-instrument
price history, drift hash-derived from the creation fingerprint —
twin seeds and undo/replay byte-identical, ruling 12), and
`env["portfolio"]` (owner-keyed holdings) — plus an additive `rental`
sub-record on M5 owned homes. A flat 20% tax on business profit and
investment income with a 50% dividend payout (ruling 1, A config),
arrears as a counter with catch-up (ruling 2). Zero rng everywhere.
"""

from src.game.features.business.state import (  # noqa: F401
    SCHEMA_VERSION,
    TAX_RATE_BP,
    PAYOUT_NUM,
    PAYOUT_DEN,
    new_businesses_state,
    new_market_state,
    new_portfolio_state,
    ensure_businesses,
    ensure_market,
    ensure_portfolio,
)
from src.game.features.business.business import (  # noqa: F401
    debit_business,
    found_business,
    hire_staff,
    fire_staff,
    sell_business,
    close_business,
    active_business,
    owns_business,
)
from src.game.features.business.market import (  # noqa: F401
    market_price,
    buy_stock,
    sell_stock,
    holds_instrument,
    year_change_pct,
    portfolio_risk,
)
from src.game.features.business.rentals import (  # noqa: F401
    advertise_rental,
    let_rental,
    vacate_rental,
    end_rental,
    lets_home,
)
from src.game.features.business.pl import run_m10_pl_phase  # noqa: F401
from src.game.features.business.accessors import (  # noqa: F401
    business_profit_at_least,
)
from src.game.features.business.projection import business_view  # noqa: F401

# C's dispatcher allowlist (M3-M9 pattern; C's commands call these
# appliers)
ACTION_IDS = ("found_business", "hire_staff", "fire_staff",
              "sell_business", "close_business", "buy_stock",
              "sell_stock", "advertise_rental", "let_rental",
              "end_rental")
