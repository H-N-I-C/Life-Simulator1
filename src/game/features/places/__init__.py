"""M7 places & everyday life (A-owned, FROZEN v1 + kickoff rulings).

Envelopes (`env["places"]`, `env["pets"]`, `env["licences"]`), the
ONLY mutating appliers, the finance-phase pet step, the `m7_events`
order slot, and the projection. One ledger poster with the frozen
occurrence keys; typed errors like M3-M6; migration resolves the
creator-country residence lazily (nothing invented). `state.trip` is
STRUCK (ruling 6): the engine keeps no trip projection; holiday
serving rides C's own content state.
"""

from src.game.features.places.state import (  # noqa: F401
    SCHEMA_VERSION,
    new_places_state,
    new_pets_state,
    new_licences_state,
    ensure_places,
    ensure_pets,
    ensure_licences,
    resolve_residence,
)
from src.game.features.places.residence import (  # noqa: F401
    move_residence,
    move_eligibility,
    residence_view,
    residence_matches,
    local_cost_multiplier,
    local_price,
    job_tags,
)
from src.game.features.places.pets import (  # noqa: F401
    adopt_pet,
    rehome_pet,
    owns_pet,
    has_pet_housing,
    pet_status,
    age_pets,
)
from src.game.features.places.licences import (  # noqa: F401
    record_licence_attempt,
    licence_stage,
)
from src.game.features.places.projection import places_views  # noqa: F401

# C's dispatcher allowlist (M5/M6 pattern; service.command reads this)
ACTION_IDS = ("move_city", "adopt_pet", "rehome_pet", "pet_care",
              "licence_test", "book_holiday", "nightlife_visit")
