"""M6 time commitments & remembered consequences (A-owned).

Contract: docs/collab/M6/02-contracts-A.md (FROZEN v1) + the rulings in
00-kickoff.md (the rulings override the draft where they differ). Two
additive envelopes (`env["projects"]`, `env["consequences"]`), the ONLY
mutating appliers, the yearly `projects` phase, the projection, and the
`record_consequence` v3 domain applier C's chain events call at resolve
time. No new ledger categories; consequence money legs use the frozen
occurrence keys through the one poster.
"""

from src.game.features.projects.state import (  # noqa: F401
    SCHEMA_VERSION,
    TIME_BUDGET_HOURS_PER_WEEK,
    WEEKS_PER_YEAR,
    DEFAULT_POINTS_PER_HOUR,
    new_projects_state,
    new_consequences_state,
    ensure,
    ensure_consequences,
    committed_hours,
    free_hours,
    start_project,
    add_hours,
    abandon_project,
)
from src.game.features.projects.consequences import (  # noqa: F401
    record_consequence,
    record,
    apply_due,
)
from src.game.features.projects.projection import projects_view  # noqa: F401

# C's dispatcher allowlist (M3/M4/M5 pattern; service.command reads this)
ACTION_IDS = ("start_project", "add_hours", "abandon_project")
