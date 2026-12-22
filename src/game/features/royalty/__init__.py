"""M12 Royalty & Dynasties (A-owned engine package, FROZEN v1)."""

from src.game.features.royalty.state import (  # noqa: F401
    SCHEMA_VERSION,
    APPROVAL_START,
    APPROVAL_MIN,
    APPROVAL_MAX,
    DUTY_BUDGET_ADULT,
    DUTY_BUDGET_YOUTH,
    REST_STRESS_RELIEF,
    ALLOWANCE_BY_OFFICE,
    ENCOUNTER_MIN_AGE,
    ENCOUNTER_COOLDOWN_YEARS,
    ENCOUNTER_MAX_NPCS,
    RETURN_COOLDOWN_YEARS,
    new_royalty_state,
    ensure_royalty,
    backfill_royalty,
    next_occurrence,
)
from src.game.features.royalty.authority import (  # noqa: F401
    membership,
    is_active_household_member,
    succession_order,
    designation_candidates,
    effective_successor,
    assert_title_uniqueness,
)
from src.game.features.royalty.lifecycle import (  # noqa: F401
    validate_royal_origin,
    initialize_royal_origin,
    reconcile_membership,
    reconcile_household_memberships,
)
from src.game.features.royalty.eligibility import eligibility  # noqa: F401
from src.game.features.royalty.appliers import (  # noqa: F401
    designate_heir,
    visit_household,
    abdicate,
    set_exile,
    exile_occurrence,
    request_return,
)
from src.game.features.royalty.transition import (  # noqa: F401
    reconcile_crown,
    reconcile_crown_for_deceased,
    clear_regency_on_adulthood,
)
from src.game.features.royalty.duties import (  # noqa: F401
    duty_budget,
    duty_used_this_year,
    perform_duty,
    decline_duty,
    rest,
    apply_event_approval,
)
from src.game.features.royalty.estates import (  # noqa: F401
    ensure_crown_estate,
    sync_catalogue_estates,
    crown_estate_rows,
)
from src.game.features.royalty.scrutiny import (  # noqa: F401
    start_royal_scrutiny,
    royal_scrutiny_scandal_id,
    scrutiny_summary,
)
from src.game.features.royalty.arcs import (  # noqa: F401
    set_arc_flag,
    arc_flag,
)
from src.game.features.royalty.yearly import annual_hook  # noqa: F401
from src.game.features.royalty.projection import royalty_view  # noqa: F401
