"""Compatibility shim: C's contract (02-contracts-C.md §7) asks for
`features/assets/core.py` with the published appliers. The canonical
implementations live in state.py / loans.py / inheritance.py
(02-contracts-A.md file manifest); this module re-exports them so specs
and dispatch share one implementation.
"""

from src.game.features.assets.state import (  # noqa: F401
    affordable, quote, purchase_fee,
    acquire_home, take_loan, repay_loan, sell_asset,
    rent_home, end_tenancy, insure, cancel_policy,
    register_car, register_possession,
)
from src.game.features.assets.loans import repossess  # noqa: F401
from src.game.features.assets.projection import assets_view  # noqa: F401
