"""M13 world calendar and economic cycles (A-owned).

Feature state lives at env["world"]:
    {schema_version: 1, start_year, year, basis, state, state_since,
     snapshot, history: [{year, kind, title, line, effects}],
     last_advance}

The clock moves +1 exactly once per completed-or-interrupted year, driven
from the year_start phase with occurrence = turn["turn_id"] (see
docs/collab/M13/03-freeze.md). Reads never write and never draw RNG;
state transitions are hash-derived from the save's own basis, never from
the gameplay RNG.

Content (states, start years) is C's src/game/content/world/; this module
loads it through load_conditions()/load_start_years() and validates the
frozen shapes strictly. Tests and early callers may inject the same shape
directly via the conditions=/start_years= parameters.
"""


class WorldDataError(ValueError):
    """Strict world-content or world-state shape violation."""
