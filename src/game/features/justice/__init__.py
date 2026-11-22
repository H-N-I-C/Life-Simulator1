"""M9 crime & justice (A-owned, FROZEN v1 + kickoff rulings).

The justice envelope (`env["justice"]`) and its ONLY mutators, the
court-outcome storage seam (C draws once on the seeded command rng;
A validates and stores — replay byte-identical), sentence accrual and
the prison-year rule set (rulings 1/2/6), the custody action gate,
record probes for careers, succession and migration rules, the v3
leaves, and the projection (ruling 5: `consequences` lines are server
text verbatim, no odds). Tone: consequence-led, no glamour, no
real-world how-to; minors are juvenile cases and never in adult
prison (ruling 12).
"""

from src.game.features.justice.state import (  # noqa: F401
    SCHEMA_VERSION,
    new_justice_state,
    ensure_justice,
)
from src.game.features.justice.cases import (  # noqa: F401
    open_case,
    advance_case,
    schedule_court,
    dismiss_or_acquit,
    active_case,
    open_case_for,
)
from src.game.features.justice.court import (  # noqa: F401
    store_court_outcome,
    SENTENCE_TYPES,
)
from src.game.features.justice.sentence import (  # noqa: F401
    is_incarcerated,
    custody_state,
    annual_hook,
)
from src.game.features.justice.record import (  # noqa: F401
    has_record,
    conviction_count,
    justice_state,
    justice_custody,
    conviction_crime_ids,
    completed_custodial_term,
)
from src.game.features.justice.fines import (  # noqa: F401
    fine_owed,
    record_fine_payment,
)
from src.game.features.justice.representation import (  # noqa: F401
    set_representation,
    case_representation,
)
from src.game.features.justice.projection import justice_view  # noqa: F401

# C's dispatcher allowlist (rulings 8/10: C owns the commands; they
# call A's appliers — M3-M8 pattern)
ACTION_IDS = ("commit_crime", "hire_lawyer")

# Actions legal while serving/paroled (ruling 1: parole = same set).
# C's prison-phase command ids join via register_custody_action.
CUSTODY_ALLOWED = {"age_up", "resolve_decision", "undo_year",
                   "continue_as"}
_CUSTODY_EXTRA = set()


def register_custody_action(action_id):
    """C's prison-phase commands call this to become legal in
    custody (ruling 1 — the action set is A-owned, one gate)."""
    _CUSTODY_EXTRA.add(action_id)


def custody_allows(action_id):
    return action_id in CUSTODY_ALLOWED or action_id in _CUSTODY_EXTRA
