"""M8 envelopes (A-owned, FROZEN §2 + rulings 6/12).

Goals are PER-LIFE and owner-keyed (ruling 12, the M6 lesson);
achievements and life records are SAVE-WIDE; family_memory is the
bounded text-only cross-generation memory (ruling 6: numeric
reputation carry-over is M14). Heirlooms are a flag on M5 possession
records (ruling 11) — no separate envelope.
"""

SCHEMA_VERSION = 1
FAMILY_MEMORY_CAP = 10
FAMILY_MEMORY_PER_SUCCESSION = 3   # a new life SEES at most the newest
                                   # 3; the rest ride uncover_count
GOAL_STATUSES = ("active", "completed", "abandoned")


def new_goals_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {}}


def new_achievements_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {}}


def new_wills_state():
    return {"schema_version": SCHEMA_VERSION, "entries": {}}


def new_life_records_state():
    return {"schema_version": SCHEMA_VERSION, "entries": {}}


def new_family_memory_state():
    return {"schema_version": SCHEMA_VERSION, "entries": []}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure_goals(env):
    st = env.get("goals")
    if st is None:
        st = new_goals_state()
        env["goals"] = st
    _validate(st, "goals")
    for gid, e in st["entries"].items():
        if e.get("status") not in GOAL_STATUSES:
            raise ValueError("goal status")
    return st


def ensure_achievements(env):
    st = env.get("achievements")
    if st is None:
        st = new_achievements_state()
        env["achievements"] = st
    _validate(st, "achievements")
    return st


def ensure_wills(env):
    st = env.get("wills")
    if st is None:
        st = new_wills_state()
        env["wills"] = st
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("entries"), dict):
        raise ValueError("wills envelope has an invalid shape")
    return st


def ensure_life_records(env):
    st = env.get("life_records")
    if st is None:
        st = new_life_records_state()
        env["life_records"] = st
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("entries"), dict):
        raise ValueError("life_records envelope has an invalid shape")
    _backfill_legacy_records(env, st)
    return st


def ensure_family_memory(env):
    st = env.get("family_memory")
    if st is None:
        st = new_family_memory_state()
        env["family_memory"] = st
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("entries"), list):
        raise ValueError("family_memory envelope has an invalid shape")
    return st


def _validate(st, name):
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("next_num"), int) \
            or not isinstance(st.get("entries"), dict):
        raise ValueError(f"{name} envelope has an invalid shape")
    for key, e in st["entries"].items():
        if not isinstance(e, dict) \
                or not isinstance(e.get("catalogue_id"), str):
            raise ValueError(f"{name}.entries record")


def _backfill_legacy_records(env, st):
    """Migration (FROZEN §8): M2's shallow env['completed_lives'] is
    cross-copied into life_records LAZILY on first load — only the
    fields the legacy list actually has; M8-only fields default honest
    nulls/empties, nothing invented."""
    legacy = env.get("completed_lives") or []
    for row in legacy:
        pid = row.get("person_id")
        if not isinstance(pid, str) or pid in st["entries"]:
            continue
        st["entries"][pid] = {
            "person_id": pid,
            "generation": row.get("generation"),
            "name": row.get("name"),
            "born_turn": None,
            "died_turn": None,
            "age_at_death": row.get("age_at_death"),
            "money_at_death": row.get("net_worth_at_death"),
            "net_worth_at_death": None,
            "goals_completed": [],
            "achievements": [],
            "cause": None,
            "successor_id": None,
        }
