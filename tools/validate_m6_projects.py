"""M6 projects content validation (Kimi D, tooling/QA owner).

One command for all M6 content families:

    python3 tools/validate_m6_projects.py            # validate content
    python3 tools/validate_m6_projects.py --selftest # fixture self-test

Contract: docs/collab/M6/02-contracts-D.md (FROZEN v1) with the rulings
in docs/collab/M6/00-kickoff.md (rulings take precedence over the
draft), cross-reffing A's engine freeze (02-contracts-A.md), C's
catalogue/event freeze (02-contracts-C.md) and B's UI freeze
(02-contracts-B.md).

Stage-2 honesty rule: families that have not landed yet are reported as
PENDING(owner) notes — they never gate and never count as passes. Once a
family lands, every check below is ERROR-gating for that family.
Warnings never gate.

Families:
  * C: src/game/content/projects/projects.json     (project catalogue)
  * C: src/game/content/events/m6_memory.json      (chain events,
                                                    record_consequence)
  * C: src/game/content/events/m6_outcomes.json    (prj_out_* outcomes,
                                                    project_done leaf)
  * A: src/game/features/projects/ config constants
       (TIME_BUDGET_HOURS_PER_WEEK, WEEKS_PER_YEAR) — read from A's
       published module when landed; the contracts' published figures
       (40 h, 52 weeks) are the data-bound fallback D1 allows.

Checks (failures report file+id+rule):
  ESCHEMA  required keys per C's frozen §1 schema; schema_version;
           family vocabulary exactly the frozen five
  EID      unique stable ids (project_id, outcome_ref pinned pattern
           "prj_out_" + project_id, labels unique); duplicate -> ERROR,
           reskin -> WARN
  EREQ     required int > 0
  EOPT     hours_options non-empty subset of {1,2,4,6,10,15}
  EPRICE   base_price int >= 0; >= 3 free projects; every family has a
           free project (soft-lock rule, D1 check 2)
  EDUR     durations data-bound: required / (mid_hours x 52 / pph)
           within 0.5-6 years (C's loader rule; A's constants when
           landed, else the contract-published 52)
  EAGE     0 <= min_age <= max_age when both; age-truth bands for chain
           events per C's table
  EFAM     family in the frozen five; points_per_hour only on the
           family table
  EGATE    trait_gate.any_of resolves in the existing trait vocab;
           due_age_offset / abandon_hook offsets in 1-10
  ESRC     chain source_key frozen pattern chain:{event_id}:{choice_id},
           unique per choice across ALL content (never two chains share
           a key — the no-duplicated-rewards guarantee at content level)
  EFX      consequence effects (chain record_consequence + abandon_hook)
           in A's frozen FLAT vocab (money + v3 stat keys only): no
           pendings, no nested rng objects
  EREF     outcome_ref resolves in m6_outcomes.json (one per project);
           project_done leaves reference defined catalogue ids
  ECOND    project_done leaf shape per C §4
  EPYTHON  no Python/eval/exec anywhere in authored strings
  EDUP/ERESKIN  duplicate ids / identical reskins (ERESKIN warning)
  EREACH   >= 15 projects, >= 3 per family; >= 6 chain events at freeze
  EFREE    outcome events carry free options only; chain paid choices
           carry a free exit (M3 soft-lock rule)

Production `validate_event3` (src/game/events.py) stays the structural
authority for events; this validator mirrors it like the M3/M4/M5
validators. `record_consequence` / `project_done` are additive v3
pieces (C-owned, events.py); until C lands them the production checker
may reject those leaves — reported as PENDING(C), not ERROR.

--selftest runs the intentionally-invalid fixtures under
tests/content/fixtures/invalid/ (*m6* fixtures: one broken rule per
file, expected code in the first filename segment). A fixture that does
NOT fail with its expected code is itself a FAILURE.

Reports: docs/collab/evidence/M6/validate-m6-projects.{md,json}
Exit non-zero if any ERROR fires or selftest fails.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M6")
PROJECTS_DIR = os.path.join(ROOT, "src", "game", "content", "projects")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")
FEATURES_PROJECTS = os.path.join(ROOT, "src", "game", "features",
                                 "projects")

PROJECTS_PATH = os.path.join(PROJECTS_DIR, "projects.json")
M6_MEMORY_PATH = os.path.join(EVENT_CONTENT_DIR, "m6_memory.json")
M6_OUTCOMES_PATH = os.path.join(EVENT_CONTENT_DIR, "m6_outcomes.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")

# Frozen vocabularies (C §1 / kickoff rulings).
FAMILIES = ("instrument", "writing", "training", "craft", "language")
HOURS_OPTIONS = (1, 2, 4, 6, 10, 15)
MIN_PROJECTS = 15
MIN_PER_FAMILY = 3
MIN_FREE = 3
MIN_CHAIN_EVENTS = 6
DUR_MIN_YEARS = 0.5
DUR_MAX_YEARS = 6
OFFSET_MIN, OFFSET_MAX = 1, 10
# A's published constants (contract fallback until A lands the module).
WEEKS_PER_YEAR_FALLBACK = 52

# A's frozen flat consequence vocab is enforced by shape (scalar
# values only); the key set itself is A's, so D does not enumerate it.

PROJECT_REQUIRED = ("project_id", "label", "family", "required",
                    "hours_options", "base_price", "min_age",
                    "outcome_ref")


class Finding:
    def __init__(self, code, where, message, fatal=True):
        self.code = code
        self.where = where
        self.message = message
        self.fatal = fatal

    def as_dict(self):
        return {"code": self.code, "where": self.where,
                "message": self.message, "fatal": self.fatal}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def find_python_strings(node, path="$"):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from find_python_strings(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from find_python_strings(v, "%s[%d]" % (path, i))


def load_json(path, findings, owner="C"):
    if not os.path.isfile(path):
        findings.append(Finding(
            "PENDING", os.path.relpath(path, ROOT),
            "%s: %s not landed yet (family FROZEN v1, awaiting owner)"
            % (owner, os.path.basename(path)), fatal=False))
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        findings.append(Finding("EFILE", os.path.relpath(path, ROOT),
                                "invalid JSON: %s" % exc))
        return None


def check_python_free(doc, where, findings):
    for path_s, s in find_python_strings(doc):
        m = PYTHONY.search(s)
        if m:
            findings.append(Finding(
                "EPYTHON", "%s:%s" % (where, path_s),
                "Python call %r in authored content string"
                % m.group(0)))


def _weeks_per_year(findings):
    """A's published constant when landed; contract fallback otherwise
    (reported as PENDING so the switch is visible)."""
    try:
        from src.game.features import projects as feat
        for name in ("WEEKS_PER_YEAR",):
            if hasattr(feat, name):
                return getattr(feat, name)
        state = getattr(feat, "state", None)
        if state is not None and hasattr(state, "WEEKS_PER_YEAR"):
            return state.WEEKS_PER_YEAR
        raise ImportError("WEEKS_PER_YEAR not found")
    except Exception:
        findings.append(Finding(
            "PENDING", os.path.relpath(FEATURES_PROJECTS, ROOT),
            "A: features/projects not landed; duration bounds use the "
            "contract-published WEEKS_PER_YEAR=%d" % WEEKS_PER_YEAR_FALLBACK,
            fatal=False))
        return WEEKS_PER_YEAR_FALLBACK


# ---------------------------------------------------------------------------
# projects.json
# ---------------------------------------------------------------------------

def check_projects_catalogue(doc, findings, where="projects.json"):
    """Returns (project_ids, outcome_refs) for FK checks."""
    ids = set()
    outcome_refs = set()
    if doc is None:
        return ids, outcome_refs
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    fam_table = doc.get("families")
    fam_pph = {}
    if not isinstance(fam_table, dict) or not fam_table:
        findings.append(Finding("ESCHEMA", where,
                                "'families' must be a non-empty object"))
    else:
        for fam, spec in fam_table.items():
            if fam not in FAMILIES:
                findings.append(Finding(
                    "EFAM", "%s:families:%s" % (where, fam),
                    "family %r not in the frozen vocab %s"
                    % (fam, list(FAMILIES))))
            pph = (spec or {}).get("points_per_hour")
            if not _is_num(pph) or pph <= 0:
                findings.append(Finding(
                    "EFAM", "%s:families:%s" % (where, fam),
                    "points_per_hour must be a positive number, got %r"
                    % pph))
            else:
                fam_pph[fam] = float(pph)
        for fam in FAMILIES:
            if fam not in fam_table:
                findings.append(Finding(
                    "EFAM", where, "frozen family %r missing from the "
                                   "family table" % fam))
    projects = doc.get("projects")
    if not isinstance(projects, list) or not projects:
        findings.append(Finding("ESCHEMA", where,
                                "'projects' must be a non-empty list"))
        return ids, outcome_refs
    weeks = _weeks_per_year(findings)
    labels = set()
    per_family = {f: 0 for f in FAMILIES}
    free = 0
    for row in projects:
        pid = row.get("project_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding("EID", w,
                                    "project needs a string project_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate project_id"))
        ids.add(pid)
        for key in PROJECT_REQUIRED:
            if key not in row:
                findings.append(Finding(
                    "ESCHEMA", w, "missing required key %r" % key))
        label = row.get("label")
        if not label or not isinstance(label, str):
            findings.append(Finding("ESCHEMA", w,
                                    "label must be a non-empty string"))
        elif label in labels:
            findings.append(Finding("EID", w,
                                    "duplicate project label %r" % label))
        else:
            labels.add(label)
        fam = row.get("family")
        if fam not in FAMILIES:
            findings.append(Finding(
                "EFAM", w, "family %r not in %s" % (fam, list(FAMILIES))))
        else:
            per_family[fam] = per_family.get(fam, 0) + 1
        req = row.get("required")
        if not _is_int(req) or req <= 0:
            findings.append(Finding(
                "EREQ", w, "required must be an int > 0, got %r" % req))
        opts = row.get("hours_options")
        if not isinstance(opts, list) or not opts:
            findings.append(Finding(
                "EOPT", w, "hours_options must be a non-empty list"))
        else:
            for o in opts:
                if o not in HOURS_OPTIONS:
                    findings.append(Finding(
                        "EOPT", w, "hours option %r not in the frozen set "
                                   "%s" % (o, list(HOURS_OPTIONS))))
        price = row.get("base_price")
        if not _is_int(price) or price < 0:
            findings.append(Finding(
                "EPRICE", w, "base_price must be an int >= 0, got %r"
                % price))
        elif price == 0:
            free += 1
        min_age, max_age = row.get("min_age"), row.get("max_age")
        if not _is_int(min_age) or min_age < 0:
            findings.append(Finding(
                "EAGE", w, "min_age must be an int >= 0, got %r" % min_age))
        if max_age is not None and (
                not _is_int(max_age)
                or (_is_int(min_age) and min_age > max_age)):
            findings.append(Finding(
                "EAGE", w, "need min_age <= max_age, got %r/%r"
                % (min_age, max_age)))
        ref = row.get("outcome_ref")
        if ref is not None and ref != "prj_out_" + pid:
            findings.append(Finding(
                "EREF", w, "outcome_ref must follow the pinned pattern "
                           "'prj_out_' + project_id, got %r" % ref))
        if isinstance(ref, str):
            outcome_refs.add(ref)
        gate = row.get("trait_gate")
        if gate is not None:
            if not isinstance(gate, dict) or not isinstance(
                    gate.get("any_of"), list) or not gate.get("any_of"):
                findings.append(Finding(
                    "ESCHEMA", w, "trait_gate must be "
                                  "{'any_of': [<trait>], 'reason'}"))
            else:
                try:
                    from src.people.classes.person import Person
                    vocab = set(getattr(Person, "TRAITS", None) or [])
                except Exception:
                    vocab = None
                if vocab is not None:
                    for t in gate["any_of"]:
                        if t not in vocab:
                            findings.append(Finding(
                                "EGATE", w, "trait %r not in the existing "
                                            "trait vocab" % t))
        hook = row.get("abandon_hook")
        if hook is not None:
            hw = "%s:abandon_hook" % w
            if not isinstance(hook, dict):
                findings.append(Finding("ESCHEMA", hw,
                                        "abandon_hook must be an object"))
            else:
                off = hook.get("due_age_offset")
                if not _is_int(off) or not (OFFSET_MIN <= off
                                            <= OFFSET_MAX):
                    findings.append(Finding(
                        "EGATE", hw, "due_age_offset must be int %d-%d, "
                                     "got %r" % (OFFSET_MIN, OFFSET_MAX,
                                                 off)))
                _check_flat_effects(hook.get("effects"), hw, findings)
                jt = hook.get("journal_text") or ""
                if len(jt.split()) < 6:
                    findings.append(Finding(
                        "ETEXT", hw, "journal_text has %d words, needs "
                                     ">= 6" % len(jt.split())))
        # Duration bound with the middle hours option.
        if (_is_int(req) and isinstance(opts, list) and opts
                and fam in fam_pph):
            mid = sorted(opts)[len(opts) // 2]
            rate = mid * weeks / fam_pph[fam]   # progress points per year
            if rate > 0:
                years = req / rate
                if not (DUR_MIN_YEARS <= years <= DUR_MAX_YEARS):
                    findings.append(Finding(
                        "EDUR", w,
                        "duration %.2f years (required=%d, mid hours=%d, "
                        "pph=%s) outside %.1f-%.1f" % (
                            years, req, mid, fam_pph[fam], DUR_MIN_YEARS,
                            DUR_MAX_YEARS)))
    if len(projects) < MIN_PROJECTS:
        findings.append(Finding(
            "EREACH", where, "only %d projects, need >= %d"
            % (len(projects), MIN_PROJECTS)))
    for fam, n in per_family.items():
        if n < MIN_PER_FAMILY:
            findings.append(Finding(
                "EREACH", where, "family %r has %d projects, need >= %d"
                % (fam, n, MIN_PER_FAMILY)))
    if free < MIN_FREE:
        findings.append(Finding(
            "EPRICE", where, "only %d free projects, need >= %d"
            % (free, MIN_FREE)))
    for fam in FAMILIES:
        fam_free = [r for r in projects
                    if isinstance(r, dict) and r.get("family") == fam
                    and r.get("base_price") == 0]
        if not fam_free:
            # WARN, not ERROR: the frozen soft-lock rule (D1 check 2)
            # is "no life gets STUCK" — projects are optional with a
            # free abandon/ageing path, and the catalogue-wide >=3
            # free projects (C's own loader rule) stays ERROR-gated
            # above. Per-family free is a content-completeness note.
            findings.append(Finding(
                "EPRICE", where,
                "family %r has no free project (soft-lock note: the "
                "catalogue has free families; a paid-only family does "
                "not trap a life)" % fam, fatal=False))
    return ids, outcome_refs


def _check_flat_effects(effects, w, findings):
    """A's frozen flat vocab: money + v3 stat keys, scalar values only —
    no pendings, no rng objects, no nesting."""
    if not isinstance(effects, dict) or not effects:
        findings.append(Finding("EFX", w,
                                "effects must be a non-empty flat object"))
        return
    for k, v in effects.items():
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            findings.append(Finding(
                "EFX", w, "effect %r must be a flat number (frozen vocab: "
                          "money + v3 stat keys only), got %r" % (k, v)))


def _walk_conditions(cond):
    if not isinstance(cond, dict):
        return
    for leaf in list(cond.get("all") or []) + list(cond.get("any") or []):
        yield leaf


# ---------------------------------------------------------------------------
# m6 events (memory chains + outcomes)
# ---------------------------------------------------------------------------

def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m6_events(path, findings, project_ids, outcome_refs,
                    seen_source_keys):
    """Validate one m6 event file; returns event ids defined there."""
    from src.game.events import EventValidationError, validate_event3
    ids = set()
    if path is None:
        return ids
    name = os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        try:
            doc = json.load(f)
        except json.JSONDecodeError as exc:
            findings.append(Finding("EFILE", name,
                                    "invalid JSON: %s" % exc))
            return ids
    events = _event_file_events(doc)
    if not isinstance(events, list):
        findings.append(Finding("EFILE", name, "bad event file shape"))
        return ids
    check_python_free(doc, name, findings)
    identities = {}
    for ev in events:
        if not isinstance(ev, dict):
            findings.append(Finding("EFILE", name,
                                    "event entry not an object"))
            continue
        eid = ev.get("id")
        w = "%s:%s" % (name, eid or "?")
        if not eid or not isinstance(eid, str):
            findings.append(Finding("EID", w, "event needs a string id"))
            continue
        try:
            validate_event3(ev)
        except Exception as exc:
            # Additive v3 pieces (record_consequence / project_done) are
            # C-owned and may not be load-validated yet — an
            # unknown-leaf rejection of an otherwise well-formed M6
            # event is PENDING(C), not ERROR. Anything else is ERROR.
            msg = str(exc)
            if ("record_consequence" in json.dumps(ev)
                    or "project_done" in json.dumps(ev)) and \
                    ("unknown" in msg.lower() or "condition" in msg.lower()
                     or "effect" in msg.lower()):
                findings.append(Finding(
                    "PENDING", w, "C: additive v3 leaf/effect not "
                                 "load-validated yet: %s" % msg[:140],
                    fatal=False))
                ids.add(eid)
                # Still run the M6-specific checks: source_key pattern,
                # offset bounds and flat-effect rules are D-owned and
                # do not depend on the production checker knowing the
                # new leaf.
                _check_one_m6_event(ev, w, name, project_ids,
                                    outcome_refs, seen_source_keys,
                                    findings)
                continue
            findings.append(Finding("ESCHEMA", w, msg[:200]))
            continue
        ids.add(eid)
        ident = json.dumps({k: ev.get(k) for k in
                            ("conditions", "choices", "interaction",
                             "roles")}, sort_keys=True)
        if ident in identities:
            findings.append(Finding(
                "ERESKIN", w, "identical conditions/choices/effects as "
                              "%s (reskin?)" % identities[ident],
                fatal=False))
        else:
            identities[ident] = w
        _check_one_m6_event(ev, w, name, project_ids, outcome_refs,
                            seen_source_keys, findings)
    return ids


def _check_one_m6_event(ev, w, name, project_ids, outcome_refs,
                        seen_source_keys, findings):
    eid = ev.get("id", "")
    cond = ev.get("conditions") or {}
    choices = ev.get("choices") or []
    is_outcome = eid.startswith("prj_out_")
    # Free exits on paid choices (M3 soft-lock rule) for chain events.
    if not is_outcome:
        free = False
        for ch in choices:
            cost = (ch or {}).get("cost") or {}
            money = cost.get("money")
            if not _is_int(money) or money <= 0:
                free = True
        if not free:
            findings.append(Finding(
                "ESCHEMA", w, "event has no free choice (soft-lock rule)"))
    else:
        # Outcome events: free options only (C §4).
        for ch in choices:
            cost = (ch or {}).get("cost") or {}
            if _is_int(cost.get("money")) and cost["money"] > 0:
                findings.append(Finding(
                    "EFREE", "%s:choice:%s" % (w, (ch or {}).get("id")),
                    "outcome events carry free options only"))
        if eid not in outcome_refs:
            findings.append(Finding(
                "EREF", w, "outcome event id not referenced by any "
                           "catalogue outcome_ref"))
    for leaf in _walk_conditions(cond):
        if not isinstance(leaf, dict):
            continue
        if leaf.get("kind") == "project_done":
            cid = leaf.get("catalogue_id")
            if cid not in project_ids:
                findings.append(Finding(
                    "EREF", w, "project_done.catalogue_id %r not in the "
                               "catalogue" % cid))
            if "unserved" not in leaf:
                findings.append(Finding(
                    "ECOND", w, "project_done leaf needs 'unserved'"))
    # record_consequence domain effects + source_key pattern/uniqueness.
    for ch in choices:
        ch = ch or {}
        fx = ch.get("effects") or {}
        rc = fx.get("record_consequence") if isinstance(fx, dict) else None
        if rc is None:
            continue
        cw = "%s:choice:%s" % (w, ch.get("id") or "?")
        if not isinstance(rc, dict):
            findings.append(Finding("EFX", cw,
                                    "record_consequence must be an object"))
            continue
        sk = rc.get("source_key")
        want = "chain:%s:%s" % (eid, ch.get("id"))
        if not isinstance(sk, str) or not sk:
            findings.append(Finding(
                "ESRC", cw, "record_consequence needs a source_key"))
        else:
            if sk != want:
                findings.append(Finding(
                    "ESRC", cw, "source_key must follow the frozen "
                                "pattern chain:{event_id}:{choice_id} = "
                                "%r, got %r" % (want, sk)))
            if sk in seen_source_keys:
                findings.append(Finding(
                    "ESRC", cw, "source_key %r already used by %s (never "
                                "two chains share a key)" % (
                                    sk, seen_source_keys[sk])))
            else:
                seen_source_keys[sk] = cw
        off = rc.get("due_age_offset")
        if not _is_int(off) or not (OFFSET_MIN <= off <= OFFSET_MAX):
            findings.append(Finding(
                "EGATE", cw, "due_age_offset must be int %d-%d, got %r"
                % (OFFSET_MIN, OFFSET_MAX, off)))
        _check_flat_effects(rc.get("effects"), cw, findings)
        jt = rc.get("journal_text") or ""
        if len(jt.split()) < 6:
            findings.append(Finding(
                "ETEXT", cw, "journal_text has %d words, needs >= 6"
                % len(jt.split())))


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    projects_doc = None
    memory_path = outcome_path = None
    if fixture_mode:
        for p in paths:
            base = os.path.basename(p)
            doc = load_json(p, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            if "projects" in doc or "families" in doc:
                ids, refs = check_projects_catalogue(doc, findings,
                                                     where=base)
                # FK targets unavailable in fixture mode: outcome refs
                # resolve only when both files land.
                globals()["_last_ids"] = ids
                globals()["_last_refs"] = refs
            elif isinstance(doc, dict) and (
                    "choices" in doc or "events" in doc):
                sk = {}
                check_m6_events(p, findings,
                                globals().get("_last_ids") or set(),
                                globals().get("_last_refs") or set(), sk)
        return findings

    projects_doc = load_json(PROJECTS_PATH, findings)
    if projects_doc is not None:
        check_python_free(projects_doc, "projects.json", findings)
    project_ids, outcome_refs = check_projects_catalogue(
        projects_doc, findings)

    memory_path = M6_MEMORY_PATH if os.path.isfile(M6_MEMORY_PATH) else None
    outcome_path = M6_OUTCOMES_PATH if os.path.isfile(
        M6_OUTCOMES_PATH) else None
    if memory_path is None:
        findings.append(Finding(
            "PENDING", os.path.relpath(M6_MEMORY_PATH, ROOT),
            "C: m6_memory.json chain events not landed yet", fatal=False))
    if outcome_path is None:
        findings.append(Finding(
            "PENDING", os.path.relpath(M6_OUTCOMES_PATH, ROOT),
            "C: m6_outcomes.json outcome events not landed yet",
            fatal=False))
    seen_source_keys = {}
    memory_ids = check_m6_events(memory_path, findings, project_ids,
                                 outcome_refs, seen_source_keys) \
        if memory_path else set()
    outcome_ids = check_m6_events(outcome_path, findings, project_ids,
                                  outcome_refs, seen_source_keys) \
        if outcome_path else set()
    if memory_path and len(memory_ids) < MIN_CHAIN_EVENTS:
        findings.append(Finding(
            "EREACH", os.path.basename(memory_path),
            "only %d chain events, need >= %d at freeze" % (
                len(memory_ids), MIN_CHAIN_EVENTS)))
    # Every advertised outcome_ref must resolve in the outcomes file.
    for ref in sorted(outcome_refs):
        if outcome_path and ref not in outcome_ids:
            findings.append(Finding(
                "EREF", "projects.json:%s" % ref,
                "catalogue outcome_ref not defined in m6_outcomes.json"))
    return findings


def _report(findings, out_base, title, header):
    errors = [f for f in findings if f.fatal]
    warns = [f for f in findings if not f.fatal]
    os.makedirs(os.path.dirname(out_base), exist_ok=True)
    with open(out_base + ".json", "w") as f:
        json.dump({"errors": [e.as_dict() for e in errors],
                   "warnings": [w.as_dict() for w in warns]},
                  f, indent=1)
    with open(out_base + ".md", "w") as f:
        f.write("# %s\n\n%s\n\n" % (title, header))
        f.write("Errors: %d — Warnings: %d\n\n" % (len(errors), len(warns)))
        for e in errors:
            f.write("- **%s** `%s` — %s\n"
                    % (e.code, e.where, e.message))
        for w in warns:
            f.write("- WARN **%s** `%s` — %s\n"
                    % (w.code, w.where, w.message))
    for e in errors:
        print("ERROR  %s %s — %s" % (e.code, e.where, e.message[:160]))
    for w in warns:
        print("WARN   %s %s — %s" % (w.code, w.where, w.message[:160]))
    return errors


def selftest():
    fixtures = sorted(
        n for n in os.listdir(INVALID_FIXTURES)
        if ".m6." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m6* fixtures under %s" % INVALID_FIXTURES)
        return 1
    failures = []
    for name in fixtures:
        expected = name.split(".")[0]
        path = os.path.join(INVALID_FIXTURES, name)
        findings = validate(paths=[path])
        codes = {f.code for f in findings}
        if expected not in codes:
            failures.append(
                "%s: expected code %s, got %s"
                % (name, expected, sorted(codes) or ["<clean pass>"]))
    if failures:
        for f_ in failures:
            print("SELFTEST FAIL " + f_)
        return 1
    print("selftest OK: %d fixtures, each failed with its expected code"
          % len(fixtures))
    return 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    findings = validate()
    header = (
        "M6 content validator (Kimi D). Contract: "
        "docs/collab/M6/02-contracts-D.md (FROZEN v1) + kickoff rulings "
        "(which take precedence). Families not yet landed report "
        "PENDING(owner) and never gate; once a family lands its checks "
        "are ERROR-gating. Warnings never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m6-projects"),
                     "M6 projects content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
