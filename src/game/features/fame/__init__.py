"""M11 fame (A-owned, FROZEN v1 + kickoff rulings).

One additive per-life envelope (`env["fame"]`): platform accounts,
a capped post history, reputation, scandals, cadence counters, deal
count. The M11 specialist path is MUSIC with ONE track (ruling 1),
gated in the COMMON careers authority (an M3 extension, the M9
pattern — Occupation owns the surfaces, ruling 8). Fame does NOT
pass on inheritance (ruling 5). Under-18s post with parental framing
and busk for small sums; contracts are 18+ flat (ruling 4). Zero
rng: growth/decay/engagement are hash-derived from the creation
fingerprint — undo/replay byte-identical, twin seeds twin audiences.
"""

from src.game.features.fame.state import (  # noqa: F401
    SCHEMA_VERSION,
    POSTS_PER_PLATFORM_PER_YEAR,
    POST_HISTORY_CAP,
    SCANDAL_FADE_YEARS,
    GROWTH_BASE_PCT,
    POST_BONUS_PCT,
    INACTIVITY_DECAY_PCT,
    GROWTH_VARIANCE,
    BUSK_PER_YEAR_CAP,
    FAME_BANDS,
    new_fame_state,
    ensure_fame,
    fame_band,
    total_followers,
)
from src.game.features.fame.accounts import (  # noqa: F401
    open_account,
    post,
    has_account,
    account_row,
)
from src.game.features.fame.growth import annual_hook  # noqa: F401
from src.game.features.fame.reputation import (  # noqa: F401
    reputation,
    start_scandal,
    good_press,
    resolve_scandal,
    has_active_scandal,
)
from src.game.features.fame.deals import (  # noqa: F401
    sign_deal,
    gig_payout,
    busk,
    deals_signed,
    small_sums_remaining,
)
from src.game.features.fame.accessors import (  # noqa: F401
    fame_level_at_least,
    followers_at_least,
    reputation_at_least,
    deals_signed_at_least,
)
from src.game.features.fame.projection import fame_view  # noqa: F401
from src.game.features.fame.music import (  # noqa: F401
    join_track,
    advance_track,
    quit_track,
    play_gig,
    hire_manager,
    fire_manager,
    track_state,
    next_step_ready,
    gig_eligibility,
)

# C's dispatcher allowlist (M3-M10 pattern; C's commands call these
# appliers)
ACTION_IDS = ("open_account", "post_update", "sign_deal",
              "busk", "release_track", "join_track",
              "advance_track", "quit_track", "play_gig",
              "hire_manager", "fire_manager")
