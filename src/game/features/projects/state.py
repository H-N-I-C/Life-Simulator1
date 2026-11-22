"""M6 envelopes + budget + project appliers (A-owned, FROZEN §2/§3).

`env["projects"]` / `env["consequences"]` are validated versioned
dicts. The appliers here are the ONLY mutators; typed errors like
M3/M4/M5 (ValueError -> 400, PermissionError -> 409). The budget rule
(00-kickoff ruling 5/8): the appliers re-check the time budget inside
and raise a typed 409 BEFORE any mutation; the tradeoff toggle is the
only over-budget path; `committed_hours(env, person)` is the accessor
C's specs read.
"""

SCHEMA_VERSION = 1
# Amendment 1 (Claude, BACKLOG): the budget is FREE time — the base
# pool minus fixed obligations (school/university hours by stage, job
# hours from careers state). Rounded frozen constants, D validator
# input. Targets: child in school ~12 h, student ~15, full-time worker
# ~18, unemployed adult/retiree 40.
TIME_BUDGET_HOURS_PER_WEEK = 40       # base pool (no obligations)
SCHOOL_HOURS_PER_WEEK = 28            # any school stage -> 12 h free
UNIVERSITY_HOURS_PER_WEEK = 25        # active enrolment -> 15 h free
JOB_FULLTIME_HOURS_PER_WEEK = 22      # assignment hours >= 30 -> 18 h
JOB_PARTTIME_HOURS_PER_WEEK = 20      # assignment hours < 30 -> 20 h
JOB_FULLTIME_THRESHOLD = 30
WEEKS_PER_YEAR = 52
DEFAULT_POINTS_PER_HOUR = 6        # engine fallback when C's catalogue
                                   # is absent (multiplies, never invents)
PROJECT_STATUSES = ("active", "completed", "abandoned")
CONSEQUENCE_STATUSES = ("pending", "applied", "expired")
# frozen flat vocab: money + the v3 stat keys only
EFFECT_KEYS = ("money", "happiness", "health", "smarts", "looks",
               "stress", "karma", "performance")
HOURS_OPTION_SET = (1, 2, 4, 6, 10, 15)


def new_projects_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {},
            "overcommit": {"active": False, "since_turn": None}}


def new_consequences_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "entries": {}}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure(env):
    """Validated projects envelope; absent -> empty (pre-M6 migration,
    ruling 11: nothing invented)."""
    st = env.get("projects")
    if st is None:
        st = new_projects_state()
        env["projects"] = st
    _validate_projects(st)
    return st


def ensure_consequences(env):
    cs = env.get("consequences")
    if cs is None:
        cs = new_consequences_state()
        env["consequences"] = cs
    _validate_consequences(cs)
    return cs


def _validate_projects(st):
    if not isinstance(st, dict) \
            or st.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(st.get("next_num"), int) \
            or not isinstance(st.get("entries"), dict) \
            or not isinstance(st.get("overcommit"), dict):
        raise ValueError("projects envelope has an invalid shape")
    for pid, e in st["entries"].items():
        if not isinstance(e, dict) or e.get("project_id") != pid:
            raise ValueError("projects.entries record")
        if e.get("status") not in PROJECT_STATUSES:
            raise ValueError("project status")
        for field in ("required", "progress", "hours_per_week"):
            if not isinstance(e.get(field), int) \
                    or isinstance(e[field], bool):
                raise ValueError(f"project {field}")


def _validate_consequences(cs):
    if not isinstance(cs, dict) \
            or cs.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(cs.get("next_num"), int) \
            or not isinstance(cs.get("entries"), dict):
        raise ValueError("consequences envelope has an invalid shape")
    for cid, e in cs["entries"].items():
        if not isinstance(e, dict) or e.get("consequence_id") != cid:
            raise ValueError("consequences.entries record")
        if e.get("status") not in CONSEQUENCE_STATUSES:
            raise ValueError("consequence status")


def _catalogue_project(catalogue_id):
    """C's catalogue accessor when the content package has landed;
    None otherwise (engine stays usable standalone)."""
    try:
        from src.game.content import projects as content
        return content.project(catalogue_id)
    except Exception:
        return None


def _advertised_hours(catalogue_id):
    project = _catalogue_project(catalogue_id)
    if project is None:
        return None
    try:
        from src.game.content import projects as content
        return list(content.hours_options(project))
    except Exception:
        return None


def _family_points_per_hour(catalogue_id, family=None):
    project = _catalogue_project(catalogue_id)
    if project is not None:
        try:
            from src.game.content import projects as content
            fam = content.family(project.get("family"))
            if isinstance(fam, dict) \
                    and isinstance(fam.get("points_per_hour"), int):
                return fam["points_per_hour"], project.get("family")
        except Exception:
            pass
    return DEFAULT_POINTS_PER_HOUR, family


# -- budget (ruling 8: C's specs read this accessor, never the client) -------

def committed_hours(env, person):
    """Σ hours_per_week of the person's ACTIVE projects — the single
    budget figure shared by specs and dispatch."""
    st = ensure(env)
    return sum(e["hours_per_week"] for e in st["entries"].values()
               if e["status"] == "active"
               and e.get("owner_id") in (None, person.person_id))


def free_hours(env, person):
    """Amendment 1: the person's weekly FREE-time budget — the base
    pool minus fixed obligations (never below zero). Read-only probe of
    the M3 careers/education envelopes; every consumer of the budget
    rule (appliers, phase, projection) reads THIS, never the constant.
    """
    hours = TIME_BUDGET_HOURS_PER_WEEK
    if getattr(person, "is_in_school", None) and person.is_in_school():
        hours -= SCHOOL_HOURS_PER_WEEK
    else:
        try:
            from src.game.features.education import core as education_core
            if education_core.active_enrollment(env, person.person_id) \
                    is not None or getattr(person, "uv_years", 0) > 0:
                hours -= UNIVERSITY_HOURS_PER_WEEK
        except Exception:
            pass
    try:
        from src.game.features.careers import core as careers_core
        assignment = careers_core.active_assignment(env, person.person_id)
        if assignment is not None:
            if assignment.get("hours", 0) >= JOB_FULLTIME_THRESHOLD:
                hours -= JOB_FULLTIME_HOURS_PER_WEEK
            else:
                hours -= JOB_PARTTIME_HOURS_PER_WEEK
    except Exception:
        pass
    return max(0, hours)


def _check_budget(env, person, added_hours, tradeoff):
    st = ensure(env)
    budget = free_hours(env, person)
    total = committed_hours(env, person) + added_hours
    if total <= budget:
        return
    if not tradeoff:
        raise PermissionError(
            f"that commits {total} h/week against {budget} h of free "
            "time — confirm the tradeoff (costs health and stress "
            "every year until back within budget)")
    _arm_overcommit(env)


def _arm_overcommit(env):
    st = ensure(env)
    if not st["overcommit"].get("active"):
        st["overcommit"] = {"active": True, "since_turn": _turn(env)}


def _check_hours_option(catalogue_id, hours_per_week):
    if not isinstance(hours_per_week, int) or isinstance(hours_per_week,
                                                         bool) \
            or hours_per_week <= 0:
        raise ValueError("hours_per_week must be a positive int")
    options = _advertised_hours(catalogue_id)
    if options is not None and hours_per_week not in options:
        raise ValueError(
            f"{hours_per_week} h/week is not an advertised option for "
            f"{catalogue_id}")


# -- project appliers (the ONLY project mutators) -----------------------------

def start_project(env, person, *, catalogue_id, label, required,
                  hours_per_week, tradeoff=False, owner_check=True):
    """Begin a project. Budget re-check runs INSIDE (typed 409 before any
    mutation, ruling 5); hours must be an advertised catalogue option
    when the catalogue is available (ruling 3 — A never trusts the
    client). tradeoff=True is the only over-budget path and arms
    overcommit. No money legs here (C's command posts the price).
    Codex #5: restarting an ABANDONED project of this owner reactivates
    the old record — progress is kept and the restart resumes it."""
    st = ensure(env)
    if not isinstance(catalogue_id, str) or not catalogue_id:
        raise ValueError("catalogue_id must be a non-empty string")
    if not isinstance(label, str) or not label:
        raise ValueError("label must be a non-empty string")
    if not isinstance(required, int) or isinstance(required, bool) \
            or required <= 0:
        raise ValueError("required must be a positive int")
    _check_hours_option(catalogue_id, hours_per_week)
    prior = None
    for e in st["entries"].values():
        if e.get("catalogue_id") != catalogue_id \
                or e.get("owner_id") not in (None, person.person_id):
            continue
        if e["status"] == "active":
            raise PermissionError("that project is already active")
        if e["status"] == "abandoned" and prior is None:
            prior = e
    _check_budget(env, person, hours_per_week, tradeoff)
    if prior is not None:
        # resume the old record: progress kept, hours re-budgeted
        prior["status"] = "active"
        prior["hours_per_week"] = hours_per_week
        prior["tradeoff"] = bool(tradeoff) or prior["tradeoff"]
        return prior["project_id"]
    pph, family = _family_points_per_hour(catalogue_id)
    project_id = f"pr_{st['next_num']}"
    st["next_num"] += 1
    st["entries"][project_id] = {
        "project_id": project_id, "catalogue_id": catalogue_id,
        "label": label, "status": "active", "progress": 0,
        "required": required, "hours_per_week": hours_per_week,
        "points_per_hour": pph, "family": family,
        "started_turn": _turn(env), "tradeoff": bool(tradeoff),
        "outcome_ref": None, "owner_id": person.person_id}
    # overcommit arming is centralised in _check_budget (tradeoff path)
    return project_id


def add_hours(env, person, project_id, hours_per_week, tradeoff=False):
    """Re-budget an active project (same tradeoff rule, re-checked
    inside before any mutation)."""
    st = ensure(env)
    entry = st["entries"].get(project_id)
    if entry is None or entry.get("owner_id") not in (
            None, person.person_id):
        raise ValueError("no such project")
    if entry["status"] != "active":
        raise PermissionError("that project is not active")
    _check_hours_option(entry["catalogue_id"], hours_per_week)
    _check_budget(env, person,
                  hours_per_week - entry["hours_per_week"], tradeoff)
    entry["hours_per_week"] = hours_per_week
    entry["tradeoff"] = bool(tradeoff) or entry["tradeoff"]
    if committed_hours(env, person) > free_hours(env, person):
        _arm_overcommit(env)
    return entry


def abandon_project(env, person, project_id):
    """ALWAYS legal (no-trap rule); progress is kept so a restart
    resumes. C records the optional abandon_hook consequence via
    consequences.record — the engine never invents one."""
    st = ensure(env)
    entry = st["entries"].get(project_id)
    if entry is None or entry.get("owner_id") not in (
            None, person.person_id):
        raise ValueError("no such project")
    if entry["status"] != "active":
        raise PermissionError("that project is not active")
    entry["status"] = "abandoned"
    return entry


def progress(env, person, project_id, points):
    """Internal accrual (yearly phase); clamps at required."""
    st = ensure(env)
    entry = st["entries"][project_id]
    entry["progress"] = min(entry["required"],
                            entry["progress"] + points)
    return entry["progress"]


def complete_project(env, person, project_id, outcome_ref=None):
    """Internal: status completed; outcome_ref recorded for C's v3
    outcome event (serving stays C-side, ruling 7)."""
    st = ensure(env)
    entry = st["entries"][project_id]
    if entry["status"] != "active":
        return entry
    entry["status"] = "completed"
    entry["outcome_ref"] = outcome_ref
    return entry
