"""M8 legacy & goals (A-owned, FROZEN v1 + kickoff rulings).

Envelopes (`env["goals"]` per-LIFE owner-keyed, `env["achievements"]`
save-wide, `env["wills"]`, `env["life_records"]`, `env["family_memory"]`),
the ONLY mutators, the goal/achievement evaluator seam (year_close
registry line), the continue_as seams (finalize_life + will/heirloom
resolution), the family-tree derivation, the four read-only goal-check
accessors (ruling 8), and the projection. Heirlooms are a FLAG on M5
possession records (ruling 11), not a separate envelope. Content lives
in C's `content/legacy/` and is consumed defensively.
"""

from src.game.features.legacy.state import (  # noqa: F401
    SCHEMA_VERSION,
    FAMILY_MEMORY_CAP,
    new_goals_state,
    new_achievements_state,
    new_wills_state,
    new_life_records_state,
    new_family_memory_state,
    ensure_goals,
    ensure_achievements,
    ensure_wills,
    ensure_life_records,
    ensure_family_memory,
)
from src.game.features.legacy.goals import (  # noqa: F401
    adopt_goal,
    abandon_goal,
    active_goal,
    goal_active,
    goal_completed,
)
from src.game.features.legacy.achievements import (  # noqa: F401
    unlock_achievement,
    achievement_unlocked,
)
from src.game.features.legacy.wills import (  # noqa: F401
    write_will,
    resolve_will,
    has_will,
)
from src.game.features.legacy.records import (  # noqa: F401
    finalize_life,
)
from src.game.features.legacy.family_memory import (  # noqa: F401
    record_family_memory,
)
from src.game.features.legacy.accessors import (  # noqa: F401
    money_at_least,
    children_count_at_least,
    age_at_least,
    countries_lived_at_least,
    save_countries_lived_at_least,
    owns_heirloom,
    holiday_ever_booked,
    friend_made,
    homeowning_generations_at_least,
    pet_inherited,
    save_net_worth_at_least,
    pets_remembered_count_at_least,
)
from src.game.features.legacy.family_tree import family_tree  # noqa: F401
from src.game.features.legacy.evaluate import annual_hook  # noqa: F401
from src.game.features.legacy.projection import legacy_views  # noqa: F401

# C's dispatcher allowlist (ruling 9: C owns the commands; they call
# A's appliers — M3-M7 pattern)
ACTION_IDS = ("adopt_goal", "abandon_goal")
