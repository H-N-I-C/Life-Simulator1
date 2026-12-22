"""M12 royalty envelope (A-owned, FROZEN v1 Frozen shapes).

One additive versioned dict `env["royalty"]`. Ordinary saves normalize
to the empty state with zero kingdoms, titles, NPCs or payouts. All
operation identities mint from `next_num` (undo-safe via the age_up
snapshot); revision/turn ids are never parsed as elapsed years.
"""

SCHEMA_VERSION = 1

# Ratified initial tuning table (claude-stage1-rulings item 14).
APPROVAL_START = 50
APPROVAL_MIN = 0
APPROVAL_MAX = 100
APPROVAL_BANDS = (
    (75, "Adored"),
    (50, "Trusted"),
    (25, "Strained"),
    (0, "Embattled"),
)
DUTY_BUDGET_ADULT = 3
DUTY_BUDGET_YOUTH = 2
REST_STRESS_RELIEF = 8
ALLOWANCE_BY_OFFICE = {"sovereign": 30000, "consort": 8000}
ENCOUNTER_MIN_AGE = 18
ENCOUNTER_COOLDOWN_YEARS = 1
ENCOUNTER_MAX_NPCS = 4
RETURN_COOLDOWN_YEARS = 1

MEMBER_ROUTES = ("birth", "marriage")
ESTATE_SERVICES = ("full", "reduced")


def new_royalty_state():
    return {
        "schema_version": SCHEMA_VERSION,
        "next_num": 1,
        "kingdoms": {},
        "members": {},
        "lives": {},
        "transitions": [],
        "occurrences": {},
    }


def _require_str(value, what):
    if not isinstance(value, str) or not value:
        raise ValueError(f"royalty {what} must be a non-empty string")
    return value


def _require_bool(value, what):
    if not isinstance(value, bool):
        raise ValueError(f"royalty {what} must be a bool")
    return value


def _require_int(value, what, minimum=None):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"royalty {what} must be an int")
    if minimum is not None and value < minimum:
        raise ValueError(f"royalty {what} must be >= {minimum}")
    return value


def _validate_kingdom(kid, row):
    if not isinstance(row, dict) or row.get("kingdom_id") != kid:
        raise ValueError("royalty kingdom id mismatch")
    _require_str(row.get("house_id"), f"kingdom {kid} house_id")
    _require_str(row.get("founder_id"), f"kingdom {kid} founder_id")
    if row.get("sovereign_id") is not None:
        _require_str(row["sovereign_id"], f"kingdom {kid} sovereign_id")
    _require_int(row.get("office_generation"), f"kingdom {kid} generation", 1)
    _require_bool(row.get("regency"), f"kingdom {kid} regency")
    if row.get("regency_cleared_generation") is not None:
        _require_int(row["regency_cleared_generation"],
                     f"kingdom {kid} regency_cleared_generation", 1)
    if row.get("estate_service") not in ESTATE_SERVICES:
        raise ValueError(f"kingdom {kid} estate_service")
    if not isinstance(row.get("arc_flags"), dict):
        raise ValueError(f"kingdom {kid} arc_flags")
    des = row.get("designation")
    if des is not None:
        if not isinstance(des, dict):
            raise ValueError(f"kingdom {kid} designation")
        _require_str(des.get("sovereign_id"), f"kingdom {kid} des.sovereign")
        _require_int(des.get("office_generation"),
                     f"kingdom {kid} des.generation", 1)
        _require_str(des.get("person_id"), f"kingdom {kid} des.person_id")
        _require_str(des.get("set_occurrence"), f"kingdom {kid} des.occurrence")
        _require_int(des.get("set_age"), f"kingdom {kid} des.set_age", 0)
        if not isinstance(des.get("audit"), list):
            raise ValueError(f"kingdom {kid} des.audit")


def _validate_member(pid, row):
    if not isinstance(row, dict) or row.get("person_id") != pid:
        raise ValueError("royalty member id mismatch")
    _require_str(row.get("kingdom_id"), f"member {pid} kingdom_id")
    _require_str(row.get("house_id"), f"member {pid} house_id")
    if row.get("entry_route") not in MEMBER_ROUTES:
        raise ValueError(f"member {pid} entry_route")
    _require_bool(row.get("birthright"), f"member {pid} birthright")
    _require_bool(row.get("renounced"), f"member {pid} renounced")
    _require_bool(row.get("exiled"), f"member {pid} exiled")
    _require_bool(row.get("courtesy_style"), f"member {pid} courtesy_style")
    _require_int(row.get("joined_age"), f"member {pid} joined_age", 0)
    if row.get("exiled_at_age") is not None:
        _require_int(row["exiled_at_age"], f"member {pid} exiled_at_age", 0)
    if row.get("departed_age") is not None:
        _require_int(row["departed_age"], f"member {pid} departed_age", 0)
    if not isinstance(row.get("former_marriages", []), list):
        raise ValueError(f"member {pid} former_marriages")


def _validate_life(pid, row):
    if not isinstance(row, dict):
        raise ValueError(f"royalty life {pid} must be a dict")
    if not APPROVAL_MIN <= _require_int(row.get("approval"), "approval") \
            <= APPROVAL_MAX:
        raise ValueError("royalty approval out of range")
    _require_int(row.get("duty_used"), "duty_used", 0)
    for field in ("duty_age", "rest_age", "encounter_age"):
        if row.get(field) is not None:
            _require_int(row[field], f"life {pid} {field}", 0)
    if not isinstance(row.get("introduced_npc_ids"), list) \
            or not isinstance(row.get("arc_flags"), dict):
        raise ValueError(f"royalty life {pid} shape")


def _validate(st):
    if not isinstance(st, dict) or st.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("royalty envelope has an invalid schema_version")
    _require_int(st.get("next_num"), "next_num", 1)
    for key in ("kingdoms", "members", "lives", "occurrences"):
        if not isinstance(st.get(key), dict):
            raise ValueError(f"royalty.{key} must be a dict")
    if not isinstance(st.get("transitions"), list):
        raise ValueError("royalty.transitions must be a list")
    for kid, row in st["kingdoms"].items():
        _validate_kingdom(kid, row)
    for pid, row in st["members"].items():
        _validate_member(pid, row)
    for pid, row in st["lives"].items():
        _validate_life(pid, row)


def _normalize_row(st):
    """Fill optional v1 keys added during contract freeze without
    inventing members, offices, money or transitions."""
    dirty = False
    for row in st["kingdoms"].values():
        if row.get("regency_cleared_generation") is None \
                and "regency_cleared_generation" not in row:
            row["regency_cleared_generation"] = None
            dirty = True
        if row.get("estate_service") not in ESTATE_SERVICES:
            row["estate_service"] = "full"
            dirty = True
        if not isinstance(row.get("arc_flags"), dict):
            row["arc_flags"] = {}
            dirty = True
        if "designation" not in row:
            row["designation"] = None
            dirty = True
        if not isinstance(row.get("estate_asset_ids"), list):
            row["estate_asset_ids"] = []
            dirty = True
    for row in st["lives"].values():
        if not isinstance(row.get("introduced_npc_ids"), list):
            row["introduced_npc_ids"] = []
            dirty = True
        if not isinstance(row.get("arc_flags"), dict):
            row["arc_flags"] = {}
            dirty = True
    for row in st["members"].values():
        if not isinstance(row.get("former_marriages"), list):
            row["former_marriages"] = []
            dirty = True
    return dirty


def ensure_royalty(env):
    st = env.get("royalty")
    if st is None:
        st = new_royalty_state()
        env["royalty"] = st
    _validate(st)
    _normalize_row(st)
    return st


def backfill_royalty(env):
    """Load-time migration seam: installs the empty envelope on pre-M12
    saves (dirty once) and validates existing state without side effects."""
    if "royalty" not in env:
        env["royalty"] = new_royalty_state()
        return True
    before = repr(env["royalty"])
    st = ensure_royalty(env)
    return repr(st) != before


def next_occurrence(env, prefix="m12:op"):
    """Mint an undo-safe monotonic operation id. Call AFTER validation,
    immediately before the mutation it identifies."""
    st = ensure_royalty(env)
    num = st["next_num"]
    st["next_num"] = num + 1
    return f"{prefix}:{num}"


def approval_band(value):
    for floor, label in APPROVAL_BANDS:
        if value >= floor:
            return label
    return APPROVAL_BANDS[-1][1]
