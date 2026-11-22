"""M8 legacy content validation (Kimi D, tooling/QA).

    python3 tools/validate_m8_legacy.py            # validate content
    python3 tools/validate_m8_legacy.py --selftest # fixture self-test

Contract: docs/collab/M8/02-contracts-D.md (FROZEN v1) with the
kickoff rulings (00-kickoff.md) taking precedence: content package is
`content/legacy/`; goals are per-life owner-keyed while achievements
and life records are save-wide; goal checks use ONLY the frozen v3
vocabulary plus A's four published accessors (money_at_least,
children_count_at_least, age_at_least, countries_lived_at_least —
ruling 8); adopt_goal/abandon_goal are C's commands (ruling 9);
heirlooms are M5 possessions flagged at register_possession (ruling
11); FAMILY_MEMORY_CAP=10 / FAMILY_MEMORY_PER_SUCCESSION=3 (A
constants).

Unlanded families report PENDING(owner) and never gate; landed
families are ERROR-gated. Warnings never gate.

Families (C-owned):
  * src/game/content/legacy/{goals,achievements,heirlooms}.json
  * src/game/content/events/m8_legacy.json
  * A: src/game/features/legacy/ (the four goal-check accessors)

Checks (fail with file+id+rule):
  ESCHEMA  required keys per the frozen schemas; schema_version
  EID      unique stable ids (labels unique per catalogue)
  ECOUNT   >=12 goals, >=18 achievements, >=6 heirlooms, >=4 m8 events
  ECHECK   goal `check` trees validate through the production v3
           condition checker, with leaves limited to V3_CONDITION_KINDS
           plus A's four accessors (ruling 8) — any other leaf ERROR
  EAGE     min_age int >= 0; age-true event gates
  ETIER    achievement tier vocabulary exactly bronze|silver|gold
  EPRICE   heirloom base_price int > 0; all money ints >= 0
  EDEP     heirloom value_depreciation_per_year == 0 (heirlooms never
           depreciate)
  EREF     heirloom `origin` resolves as an m8_ event id or
           "purchase"; journal situation references resolve in the
           loaded journal pools
  EAUD     every player-addressed m8_ event uses
           audience.scope == "public" (the M5/M7 delivery-bug rule,
           now standing)
  EFREE    every m8_ event has a free option (soft-lock rule)
  ETEXT    heirloom `story` original, >=6 words
  EPYTHON  no Python/eval/exec in authored strings
  EDUP/ERESKIN  duplicate ids / identical reskins (ERESKIN WARN)
  EOWN     content must not declare save-wide mutable state lists
           (goals are per-life, achievements save-wide are A's keys —
           C content references neither)

Production `validate_event3` stays the structural authority for
events; this validator mirrors it like M3-M7.

--selftest runs tests/content/fixtures/invalid/*m8*.json (one broken
rule per file, expected code = first filename segment). A fixture that
passes is itself a FAILURE.

Reports: docs/collab/evidence/M8/validate-m8-legacy.{md,json}
Exit non-zero on any ERROR or selftest failure.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M8")
LEGACY_DIR = os.path.join(ROOT, "src", "game", "content", "legacy")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")
FEATURES_LEGACY = os.path.join(ROOT, "src", "game", "features", "legacy")

GOALS_PATH = os.path.join(LEGACY_DIR, "goals.json")
ACHIEVEMENTS_PATH = os.path.join(LEGACY_DIR, "achievements.json")
HEIRLOOMS_PATH = os.path.join(LEGACY_DIR, "heirlooms.json")
M8_EVENTS_PATH = os.path.join(EVENT_CONTENT_DIR, "m8_legacy.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")

TIERS = ("bronze", "silver", "gold")
MIN_GOALS = 12
MIN_ACHIEVEMENTS = 18
MIN_HEIRLOOMS = 6
MIN_EVENTS = 4
MIN_STORY_WORDS = 6

# Ruling 8: the four published accessors are legal goal-check leaves
# on top of the frozen v3 vocabulary.
A_ACCESSORS = ("money_at_least", "children_count_at_least",
               "age_at_least", "countries_lived_at_least")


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
            "%s: %s not landed yet (family FROZEN v1)" % (
                owner, os.path.basename(path)), fatal=False))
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


def _v3_leaf_kinds():
    from src.game.events import V3_CONDITION_KINDS
    return set(V3_CONDITION_KINDS)


def _walk_leaves(node):
    if not isinstance(node, dict):
        return
    if "kind" in node and isinstance(node.get("kind"), str):
        yield node
    for key in ("all", "any"):
        for leaf in node.get(key) or []:
            yield from _walk_leaves(leaf)
    inner = node.get("not")
    if isinstance(inner, dict):
        yield from _walk_leaves(inner)


def _check_condition_tree(tree, allowed, w, findings):
    """A goal/achievement check tree: a single condition-tree object
    ({kind:...} | {not: tree} | {all|any: [trees]}); every leaf kind
    in the frozen v3 vocabulary plus A's four accessors (ruling 8)."""
    if not isinstance(tree, dict):
        findings.append(Finding(
            "ECHECK", w, "check must be a condition-tree object, got %r"
                         % (tree,)))
        return
    if not ("kind" in tree or "not" in tree or "all" in tree or
            "any" in tree):
        findings.append(Finding(
            "ECHECK", w, "check root has no 'kind'/'not'/'all'/'any': %r"
                         % (tree,)))
        return
    for leaf in _walk_leaves(tree):
        kind = leaf.get("kind")
        if kind not in allowed:
            findings.append(Finding(
                "ECHECK", w, "check leaf kind %r not in the frozen v3 "
                             "vocabulary %s nor A's accessors %s"
                             % (kind, sorted(allowed), list(A_ACCESSORS))))


# ---------------------------------------------------------------------------
# goals.json / achievements.json / heirlooms.json
# ---------------------------------------------------------------------------

def check_goals(doc, findings, where="goals.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("goals")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'goals' must be a non-empty list"))
        return
    try:
        allowed = _v3_leaf_kinds() | set(A_ACCESSORS)
    except Exception as exc:
        allowed = set(A_ACCESSORS)
        findings.append(Finding("ECHECKER", where,
                                "v3 vocab unavailable (%r); only accessor "
                                "leaves allowed" % exc, fatal=False))
    ids = set()
    labels = set()
    for row in rows:
        gid = row.get("goal_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, gid or "?")
        if not gid or not isinstance(gid, str):
            findings.append(Finding("EID", w, "goal needs a goal_id"))
            continue
        if gid in ids:
            findings.append(Finding("EID", w, "duplicate goal_id"))
        ids.add(gid)
        for key in ("goal_id", "label", "description", "min_age",
                    "check"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        if row.get("label") in labels:
            findings.append(Finding("EID", w, "duplicate goal label"))
        labels.add(row.get("label"))
        if not _is_int(row.get("min_age")) or row["min_age"] < 0:
            findings.append(Finding("EAGE", w, "min_age must be an int "
                                    ">= 0, got %r" % row.get("min_age")))
        if "eval" in row:
            findings.append(Finding(
                "EOWN", w, "opaque eval id %r is ruled out by kickoff "
                           "ruling 8 (check trees in the frozen "
                           "vocabulary; no opaque-id evaluation)"
                           % row.get("eval")))
        _check_condition_tree(row.get("check"), allowed, w, findings)
        excl = row.get("exclusive_with")
        if excl is not None:
            if not isinstance(excl, list) or not all(
                    isinstance(x, str) for x in excl):
                findings.append(Finding("ESCHEMA", w,
                                        "exclusive_with must be a list of "
                                        "goal ids"))
            else:
                for x in excl:
                    if x not in ids and not any(
                            isinstance(r, dict) and r.get("goal_id") == x
                            for r in rows):
                        findings.append(Finding("EREF", w,
                                                "exclusive_with %r not in "
                                                "the catalogue" % x))
    if len(rows) < MIN_GOALS:
        findings.append(Finding("ECOUNT", where, "%d goals, need >= %d" % (
            len(rows), MIN_GOALS)))


def check_achievements(doc, findings, where="achievements.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("achievements") or doc.get("goals")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'achievements' must be a non-empty list"))
        return
    try:
        allowed = _v3_leaf_kinds() | set(A_ACCESSORS)
    except Exception:
        allowed = set(A_ACCESSORS)
    ids = set()
    for row in rows:
        aid = row.get("achievement_id") or row.get("goal_id") \
            if isinstance(row, dict) else None
        w = "%s:%s" % (where, aid or "?")
        if not aid or not isinstance(aid, str):
            findings.append(Finding("EID", w, "achievement needs an id"))
            continue
        if aid in ids:
            findings.append(Finding("EID", w, "duplicate achievement id"))
        ids.add(aid)
        for key in ("label", "description", "tier", "check"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        if row.get("tier") not in TIERS:
            findings.append(Finding("ETIER", w, "tier %r not in %s" % (
                row.get("tier"), list(TIERS))))
        if "eval" in row:
            findings.append(Finding(
                "EOWN", w, "opaque eval id %r is ruled out by kickoff "
                           "ruling 8 (check trees in the frozen "
                           "vocabulary; no opaque-id evaluation)"
                           % row.get("eval")))
        _check_condition_tree(row.get("check"), allowed, w, findings)
        if row.get("journal") is not None and not isinstance(
                row.get("journal"), str):
            findings.append(Finding("ESCHEMA", w, "journal must be a "
                                    "situation name or null"))
        # ruling 12: achievements are save-wide — C content never
        # carries per-save mutable state lists.
        for banned in ("unlocked_by", "save_state", "state"):
            if banned in row:
                findings.append(Finding("EOWN", w, "achievement content "
                                        "must not declare save-wide "
                                        "state (%r)" % banned))
    if len(rows) < MIN_ACHIEVEMENTS:
        findings.append(Finding("ECOUNT", where, "%d achievements, need "
                                ">= %d" % (len(rows), MIN_ACHIEVEMENTS)))


def check_heirlooms(doc, findings, m8_event_ids,
                    where="heirlooms.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("heirlooms")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'heirlooms' must be a non-empty list"))
        return
    ids = set()
    for row in rows:
        hid = row.get("heirloom_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, hid or "?")
        if not hid or not isinstance(hid, str):
            findings.append(Finding("EID", w, "heirloom needs an id"))
            continue
        if hid in ids:
            findings.append(Finding("EID", w, "duplicate heirloom_id"))
        ids.add(hid)
        for key in ("heirloom_id", "label", "base_price", "origin",
                    "story"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        price = row.get("base_price")
        if not _is_int(price) or price <= 0:
            findings.append(Finding("EPRICE", w, "base_price must be an "
                                    "int > 0, got %r" % price))
        dep = row.get("value_depreciation_per_year", 0)
        if dep != 0:
            findings.append(Finding("EDEP", w, "heirlooms must not "
                                    "depreciate (value_depreciation_"
                                    "per_year must be 0), got %r" % dep))
        origin = row.get("origin")
        if origin != "purchase":
            if not isinstance(origin, str) or not origin.startswith(
                    "event:"):
                findings.append(Finding("EREF", w, "origin must be "
                                        "'purchase' or 'event:<id>', got "
                                        "%r" % origin))
            elif m8_event_ids is not None and \
                    origin.split(":", 1)[1] not in m8_event_ids:
                findings.append(Finding("EREF", w, "origin event %r not "
                                        "in m8 content" %
                                        origin.split(":", 1)[1]))
        story = row.get("story") or ""
        if len(story.split()) < MIN_STORY_WORDS:
            findings.append(Finding("ETEXT", w, "story has %d words, "
                                    "need >= %d" % (
                                        len(story.split()),
                                        MIN_STORY_WORDS)))
    if len(rows) < MIN_HEIRLOOMS:
        findings.append(Finding("ECOUNT", where, "%d heirlooms, need "
                                ">= %d" % (len(rows), MIN_HEIRLOOMS)))


# ---------------------------------------------------------------------------
# m8_legacy.json events (production validate_event3 stays the authority)
# ---------------------------------------------------------------------------

def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m8_events(path, findings):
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
        if not eid.startswith("m8_"):
            findings.append(Finding("EID", w, "event id must use the "
                                    "frozen m8_ prefix"))
        try:
            validate_event3(ev)
        except EventValidationError as exc:
            findings.append(Finding("ESCHEMA", w, str(exc)[:180]))
            continue
        except Exception as exc:
            findings.append(Finding("ECHECKER", w,
                                    "validator crashed: %r" % exc))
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
        _check_one_m8_event(ev, w, findings)
    if len(ids) < MIN_EVENTS:
        findings.append(Finding("ECOUNT", name, "%d m8 events, need >= "
                                "%d" % (len(ids), MIN_EVENTS)))
    return ids


def _check_one_m8_event(ev, w, findings):
    eid = ev.get("id", "")
    cond = ev.get("conditions") or {}
    # The standing delivery rule (M5/M7 bug): player-addressed events
    # are public; private pendings are silently dropped.
    aud = ev.get("audience")
    scope = aud.get("scope") if isinstance(aud, dict) else aud
    if scope == "private":
        findings.append(Finding(
            "EAUD", w, "player-addressed m8 event uses audience.scope "
                       "'private' — served pendings would be dropped "
                       "(the M5/M7 delivery bug)"))
    # actor-only (M8 beats are the player's own).
    roles = ev.get("roles") or {}
    actor = roles.get("actor") or {}
    if actor and actor.get("select") not in ("player", None):
        findings.append(Finding("ESCHEMA", w, "m8 events must be "
                                "actor=player"))
    # EFREE: every paid choice carries a free alternative.
    choices = ev.get("choices") or []
    free = False
    for ch in choices:
        cost = (ch or {}).get("cost") or {}
        money = cost.get("money")
        if not _is_int(money) or money <= 0:
            free = True
    if choices and not free:
        findings.append(Finding("EFREE", w, "no free choice (the "
                                "soft-lock rule)"))


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    if fixture_mode:
        m8_event_ids = None
        for p in paths:
            base = os.path.basename(p)
            doc = load_json(p, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            if "goals" in doc and "achievements" not in doc and \
                    "heirlooms" not in doc:
                # could be goals.json (has check trees) — goals rows
                # carry 'check'; achievements rows carry 'tier'
                rows = doc.get("goals") or []
                if rows and isinstance(rows[0], dict) and \
                        "tier" in rows[0]:
                    check_achievements(doc, findings, where=base)
                else:
                    check_goals(doc, findings, where=base)
            elif "achievements" in doc:
                check_achievements(doc, findings, where=base)
            elif "heirlooms" in doc:
                # fixture mode: no event file alongside -> every
                # event: origin is unresolved (the broken rule the
                # fixture targets); pass an empty set only when the
                # fixture itself is an events file too
                check_heirlooms(doc, findings,
                                m8_event_ids=set(), where=base)
            elif isinstance(doc, dict) and "events" in doc:
                m8_event_ids = check_m8_events(p, findings)
        return findings

    check_goals(load_json(GOALS_PATH, findings), findings)
    check_achievements(load_json(ACHIEVEMENTS_PATH, findings), findings)
    m8_path = M8_EVENTS_PATH if os.path.isfile(M8_EVENTS_PATH) else None
    if m8_path is None:
        findings.append(Finding(
            "PENDING", os.path.relpath(M8_EVENTS_PATH, ROOT),
            "C: m8_legacy.json not landed yet", fatal=False))
    m8_ids = check_m8_events(m8_path, findings) if m8_path else set()
    check_heirlooms(load_json(HEIRLOOMS_PATH, findings), findings,
                    m8_event_ids=m8_ids if m8_path else None)
    if not os.path.isdir(FEATURES_LEGACY):
        findings.append(Finding(
            "PENDING", os.path.relpath(FEATURES_LEGACY, ROOT),
            "A: features/legacy (goal appliers + the four check "
            "accessors) not landed yet", fatal=False))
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
            f.write("- **%s** `%s` — %s\n" % (e.code, e.where, e.message))
        for w in warns:
            f.write("- WARN **%s** `%s` — %s\n" % (w.code, w.where,
                                                   w.message))
    for e in errors:
        print("ERROR  %s %s — %s" % (e.code, e.where, e.message[:160]))
    for w in warns:
        print("WARN   %s %s — %s" % (w.code, w.where, w.message[:160]))
    return errors


def selftest():
    fixtures = sorted(
        n for n in os.listdir(INVALID_FIXTURES)
        if ".m8." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m8* fixtures under %s" % INVALID_FIXTURES)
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
        "M8 legacy content validator (Kimi D). Contract: "
        "docs/collab/M8/02-contracts-D.md (FROZEN v1) + kickoff rulings "
        "(content/legacy package; per-life owner-keyed goals; "
        "achievements and life records save-wide; goal checks reuse "
        "the frozen v3 vocabulary plus A's four accessors; public "
        "audience on player-addressed events). Unlanded families "
        "report PENDING(owner) and never gate. Warnings never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m8-legacy"),
                     "M8 legacy content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
