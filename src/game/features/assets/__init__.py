"""M5 assets/liabilities feature (A-owned).

Contract: docs/collab/M5/02-contracts-A.md (FROZEN v1). Envelope
`env["assets"]`, the ONLY asset/loan mutators (appliers), the yearly
`finance` phase, asset inheritance and the projection. All money
movements post through the one ledger authority with the frozen
occurrence keys; no new ledger categories.
"""

from src.game.features.assets.state import (  # noqa: F401
    SCHEMA_VERSION,
    ensure,
    new_assets_state,
    affordable,
    quote,
    purchase_fee,
    acquire_home,
    take_loan,
    repay_loan,
    sell_asset,
    rent_home,
    end_tenancy,
    insure,
    cancel_policy,
)
from src.game.features.assets.loans import repossess  # noqa: F401
from src.game.features.assets.state import set_heirloom  # noqa: F401
from src.game.features.assets.inheritance import inherit_assets  # noqa: F401
from src.game.features.assets.projection import assets_view  # noqa: F401
