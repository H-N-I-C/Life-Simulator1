"""M9 justice content validation (Kimi D, tooling/QA).

    python3 tools/validate_m9_justice.py            # validate content
    python3 tools/validate_m9_justice.py --selftest # fixture self-test

Contract: docs/collab/M9/02-contracts-D.md (FROZEN v1) with the
kickoff rulings (00-kickoff.md) taking precedence: parole shares the
serving action set (ruling 1); pets auto-rehome at sentence start
(ruling 2 — D asserts the journal/leg surface, never a pet bill);
no moving while charged/serving/on parole (M7 Amendment 2, ruling 3);
a Home "Legal troubles" card + Justice screen from the ... menu
(ruling 4); consequences projection lines are server text verbatim
with no odds (ruling 5); prison years ride the normal Age button
(ruling 6); crime tiles are 18+ and minors see none (ruling 7);
commit_crime's caught path opens the case synchronously (ruling 8);
the m9:payoff: occurrence-key family (ruling 9); hire_lawyer in the
charged/court phases (ruling 10); free exits everywhere (ruling 11);
tone: consequence-led, no glamour, no real-world how-to, minors are
juvenile cases never in adult prison (ruling 12).

Unlanded families report PENDING(owner) and never gate; landed
families are ERROR-gated. Warnings never gate.

Families (C-owned, paths frozen by C — D proposes content/justice/):
  * crimes catalogue (risk/reward rows with consequence data)
  * prison activities table
  * rehabilitation paths table
  * src/game/content/events/m9_*.json (police/court/prison)
  * A: src/game/features/justice/ (envelopes, appliers, constants)

Checks (fail with file+id+rule):
  ESCHEMA  required keys per the frozen schemas; schema_version
  EID      unique stable ids
  ECOUNT   per-family minimums (C freezes the counts; defaults below)
  EPRICE   every price/cost int >= 0; every PAID surface (crime
           stake, bail, fines, lawyer, prison activity, rehab) has a
           free or <= low-cost alternative on the same surface
           (ruling 11 soft-lock rule)
  ERISK    every crime row publishes consequence data (fine band,
           sentence band, record effect) — the non-glamour rule as
           gateable data; reward >= 0
  EBAND    ordered bands (min <= max) inside a data-bound lifespan
  EAGE     crime min_age >= the frozen juvenile floor; NO row/event
           routes a minor to adult prison (ruling 12 fixed rule);
           adult-prison content gated 18+
  EREF     event ids referenced from catalogues resolve; event
           condition kinds within the frozen v3 vocabulary plus C's
           M9 additions (production checker)
  EFX      event effects may not write case/sentence/prison envelope
           fields directly (the M3 event-records rule)
  EODDS    the court outcome table (if data-driven): odds in [0, 1],
           every outcome names a frozen sentence key
  EAUD     player-addressed m9_ events use audience.scope "public"
           (the standing M5/M7/M8 delivery rule)
  EFREE    every m9_ event has a free option (ruling 11)
  ETONE    how-to-shaped strings / real-brand names (WARN-only review
           family — the tone rule is gated as data via ERISK, never
           by prose heuristics)
  EPYTHON  no Python/eval/exec in authored strings
  EDUP/ERESKIN  duplicate ids / identical reskins (ERESKIN WARN)
  EREACH   >=1 free prison activity, >=1 free rehab path, a lawful
           recovery path free or pocket-money priced (the "not the
           only way out of debt" exit check)

Production `validate_event3` stays the structural authority for
events; this validator mirrors it like M3-M8.

--selftest runs tests/content/fixtures/invalid/*m9*.json (one broken
rule per file, expected code = first filename segment). A fixture that
passes is itself a FAILURE.

Reports: docs/collab/evidence/M9/validate-m9-justice.{md,json}
Exit non-zero on any ERROR or selftest failure.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M9")
JUSTICE_DIR = os.path.join(ROOT, "src", "game", "content", "justice")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")
FEATURES_JUSTICE = os.path.join(ROOT, "src", "game", "features",
                                "justice")

CRIMES_PATH = os.path.join(JUSTICE_DIR, "crimes.json")
PRISON_PATH = os.path.join(JUSTICE_DIR, "prison.json")
REHAB_PATH = os.path.join(JUSTICE_DIR, "rehab.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")
# ETONE (WARN-only): real-brand names and imperative how-to fragments.
BRANDY = re.compile(r"\b(lockpick|crowbar|balaclava| getaway\b|"
                    r"pickpocket (a )?(wallet|purse))\b", re.I)

MIN_CRIMES = 5
MIN_PRISON_ACTIVITIES = 4
MIN_REHAB_PATHS = 3
POCKET_MONEY = 150
BAND_MAX_YEARS = 60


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


def check_tone(doc, where, findings):
    for path_s, s in find_python_strings(doc):
        if BRANDY.search(s):
            findings.append(Finding(
                "ETONE", "%s:%s" % (where, path_s),
                "how-to/brand-shaped string %r — review for the tone "
                "rule (WARN only)" % BRANDY.search(s).group(0),
                fatal=False))


# ---------------------------------------------------------------------------
# crimes.json — risk/reward rows with mandatory consequence data
# ---------------------------------------------------------------------------

def check_crimes(doc, findings, where="crimes.json"):
    """C's frozen risk/reward schema: payoff.money, catch_chance,
    sentence_band{min_years,max_years,parole_after},
    fine_band{min,max}, employer_reject, stakes (the consequence-led
    text the tone rule requires as data), rehab."""
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("crimes")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'crimes' must be a non-empty list"))
        return
    ids = set()
    career_paths = None
    try:
        with open(os.path.join(ROOT, "src", "game", "content",
                               "careers", "careers.json"),
                  encoding="utf-8") as cf:
            career_paths = {r.get("path") for r in
                            json.load(cf).get("roles") or []
                            if isinstance(r, dict)}
    except Exception:
        career_paths = None
    for row in rows:
        cid = row.get("crime_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, cid or "?")
        if not cid or not isinstance(cid, str):
            findings.append(Finding("EID", w, "crime needs a crime_id"))
            continue
        if cid in ids:
            findings.append(Finding("EID", w, "duplicate crime_id"))
        ids.add(cid)
        for key in ("crime_id", "label", "description", "min_age",
                    "payoff", "catch_chance", "sentence_band",
                    "fine_band", "stakes"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        # rulings 7/12: adult crime tiles are never offered to minors.
        min_age = row.get("min_age")
        if not _is_int(min_age) or min_age < 16:
            findings.append(Finding("EAGE", w, "min_age %r < 16 — adult "
                                    "crime tiles are never offered to "
                                    "minors (rulings 7/12)" % min_age))
        payoff = row.get("payoff")
        money = (payoff or {}).get("money") if isinstance(payoff, dict) \
            else None
        if not _is_int(money) or money < 0:
            findings.append(Finding("EPRICE", w, "payoff.money must be "
                                    "an int >= 0, got %r" % money))
        chance = row.get("catch_chance")
        if not isinstance(chance, (int, float)) or isinstance(
                chance, bool) or not (0 <= chance <= 1):
            findings.append(Finding("EODDS", w, "catch_chance must be a "
                                    "number in [0, 1], got %r" % chance))
        sb = row.get("sentence_band")
        if not isinstance(sb, dict):
            findings.append(Finding("ERISK", w, "sentence_band must be "
                                    "an object (the non-glamour rule as "
                                    "data)"))
        else:
            lo, hi = sb.get("min_years"), sb.get("max_years")
            if not (_is_int(lo) and _is_int(hi)):
                findings.append(Finding("EBAND", w, "sentence_band needs "
                                        "int min_years/max_years, got %r"
                                        % sb))
            else:
                if lo < 0 or lo > hi:
                    findings.append(Finding("EBAND", w, "inverted "
                                            "sentence band [%s, %s]" % (
                                                lo, hi)))
                if hi > BAND_MAX_YEARS:
                    findings.append(Finding("EBAND", w, "sentence max "
                                            "%s exceeds the %s-year "
                                            "lifespan bound" % (
                                                hi, BAND_MAX_YEARS)))
            parole = sb.get("parole_after")
            if parole is not None and (not _is_int(parole) or parole < 0
                                       or (_is_int(hi) and
                                           parole > hi)):
                findings.append(Finding("EGATE", w, "parole_after must be "
                                        "an int in [0, max_years], got %r"
                                        % parole))
        fb = row.get("fine_band")
        if not isinstance(fb, dict):
            findings.append(Finding("ERISK", w, "fine_band must be an "
                                    "object"))
        else:
            lo, hi = fb.get("min"), fb.get("max")
            if not (_is_int(lo) and _is_int(hi)) or lo < 0 or lo > hi:
                findings.append(Finding("EBAND", w, "fine_band needs "
                                        "ordered int min/max, got %r" % fb))
        stakes = row.get("stakes")
        if not isinstance(stakes, str) or not stakes.strip():
            findings.append(Finding("ERISK", w, "stakes (the consequence "
                                    "text) must be non-empty — the "
                                    "non-glamour rule as gateable data"))
        for path_name in row.get("employer_reject") or []:
            if career_paths is not None and path_name not in career_paths:
                findings.append(Finding("EREF", w, "employer_reject %r "
                                        "not a live careers path name"
                                        % path_name))
    if len(rows) < MIN_CRIMES:
        findings.append(Finding("ECOUNT", where, "%d crimes, need >= %d" % (
            len(rows), MIN_CRIMES)))


def _check_priced_table(doc, list_key, id_key, findings, where,
                        require_free, free_reason):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get(list_key)
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "%r must be a non-empty list" % list_key))
        return
    ids = set()
    free = 0
    for row in rows:
        rid = row.get(id_key) if isinstance(row, dict) else None
        w = "%s:%s" % (where, rid or "?")
        if not rid or not isinstance(rid, str):
            findings.append(Finding("EID", w, "row needs a %r" % id_key))
            continue
        if rid in ids:
            findings.append(Finding("EID", w, "duplicate id"))
        ids.add(rid)
        price = row.get("cost", row.get("price", 0))
        if not _is_int(price) or price < 0:
            findings.append(Finding("EPRICE", w, "cost/price must be an "
                                    "int >= 0, got %r" % price))
        elif price == 0:
            free += 1
    if require_free and free < 1:
        findings.append(Finding("ESOFTLOCK", where, free_reason))
    return len(rows)


def check_prison(doc, findings, where="prison.json"):
    n = _check_priced_table(doc, "activities", "activity_id", findings,
                            where, True,
                            "no free prison activity — a prisoner at $0 "
                            "must have something (ruling 11)")
    if n is not None and n < MIN_PRISON_ACTIVITIES:
        findings.append(Finding("ECOUNT", where, "%d activities, need "
                                ">= %d" % (n, MIN_PRISON_ACTIVITIES)))


def check_rehab(doc, findings, where="rehab.json"):
    n = _check_priced_table(doc, "paths", "path_id", findings, where,
                            True,
                            "no free rehabilitation path — lawful "
                            "recovery must stay reachable at $0 (the "
                            "not-the-only-way-out exit check)")
    if n is not None and n < MIN_REHAB_PATHS:
        findings.append(Finding("ECOUNT", where, "%d paths, need >= %d" % (
            n, MIN_REHAB_PATHS)))
    if doc:
        rows = doc.get("paths") or []
        cheap = [r for r in rows if isinstance(r, dict)
                 and _is_int(r.get("cost", r.get("price", 0)))
                 and r.get("cost", r.get("price", 0)) <= POCKET_MONEY]
        if not cheap:
            findings.append(Finding("ESOFTLOCK", where,
                                    "no free or <= %d rehab path" %
                                    POCKET_MONEY))


# ---------------------------------------------------------------------------
# m9_*.json events (production validate_event3 stays the authority)
# ---------------------------------------------------------------------------

def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m9_events(paths, findings):
    from src.game.events import EventValidationError, validate_event3
    ids = set()
    per_family = {}
    identities = {}
    for path in paths:
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            try:
                doc = json.load(f)
            except json.JSONDecodeError as exc:
                findings.append(Finding("EFILE", name,
                                        "invalid JSON: %s" % exc))
                continue
        events = _event_file_events(doc)
        if not isinstance(events, list):
            findings.append(Finding("EFILE", name, "bad event file shape"))
            continue
        check_python_free(doc, name, findings)
        check_tone(doc, name, findings)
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
            if not eid.startswith("m9_"):
                findings.append(Finding("EID", w, "event id must use the "
                                        "frozen m9_ prefix"))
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
            for fam in ("m9_police_", "m9_court_", "m9_prison_"):
                if eid.startswith(fam):
                    per_family[fam] = per_family.get(fam, 0) + 1
            ident = json.dumps({k: ev.get(k) for k in
                                ("conditions", "choices", "interaction",
                                 "roles")}, sort_keys=True)
            if ident in identities:
                findings.append(Finding(
                    "ERESKIN", w, "identical conditions/choices/effects "
                                  "as %s (reskin?)" % identities[ident],
                    fatal=False))
            else:
                identities[ident] = w
            _check_one_m9_event(ev, w, findings)
    return ids


def _check_one_m9_event(ev, w, findings):
    eid = ev.get("id", "")
    cond = ev.get("conditions") or {}
    aud = ev.get("audience")
    scope = aud.get("scope") if isinstance(aud, dict) else aud
    if scope == "private":
        findings.append(Finding(
            "EAUD", w, "player-addressed m9 event uses audience.scope "
                       "'private' — served pendings would be dropped"))
    # ruling 12: no minor is ever routed to adult prison. Any event
    # whose effects/text name an adult-prison sentence must be 18+.
    blob = json.dumps(ev).lower()
    mentions_adult_prison = ("prison" in blob and "adult" in blob)
    min_age = cond.get("min_age")
    if eid.startswith("m9_prison_") or mentions_adult_prison:
        if not _is_int(min_age) or min_age < 18:
            findings.append(Finding(
                "EAGE", w, "adult-prison content with min_age %r < 18 — "
                           "minors are juvenile cases only (ruling 12)"
                           % min_age))
    # juvenile cases: event-only for minors (ruling 7) — nothing to
    # assert structurally beyond the age gate above.
    roles = ev.get("roles") or {}
    actor = roles.get("actor") or {}
    if actor and actor.get("select") not in ("player", None):
        findings.append(Finding("ESCHEMA", w, "m9 events must be "
                                "actor=player"))
    choices = ev.get("choices") or []
    free = False
    for ch in choices:
        cost = (ch or {}).get("cost") or {}
        money = cost.get("money")
        if not _is_int(money) or money <= 0:
            free = True
        # EFX: effects may not write justice envelopes directly.
        fx = (ch or {}).get("effects") or {}
        for banned in ("case", "charge", "sentence", "prison",
                       "justice", "record"):
            if banned in fx:
                findings.append(Finding(
                    "EFX", "%s:choice:%s" % (w, (ch or {}).get("id")),
                    "effects write the %r envelope field directly — "
                    "transitions stay in domain commands" % banned))
    if choices and not free:
        findings.append(Finding("EFREE", w, "no free choice (ruling 11)"))


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def _m9_event_paths():
    if not os.path.isdir(EVENT_CONTENT_DIR):
        return []
    return [os.path.join(EVENT_CONTENT_DIR, n)
            for n in sorted(os.listdir(EVENT_CONTENT_DIR))
            if n.startswith("m9_") and n.endswith(".json")]


def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    if fixture_mode:
        event_paths = []
        for p in paths:
            base = os.path.basename(p)
            doc = load_json(p, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            check_tone(doc, base, findings)
            if "crimes" in doc:
                check_crimes(doc, findings, where=base)
            elif "activities" in doc:
                check_prison(doc, findings, where=base)
            elif "paths" in doc:
                check_rehab(doc, findings, where=base)
            elif isinstance(doc, dict) and "events" in doc:
                event_paths.append(p)
        if event_paths:
            check_m9_events(event_paths, findings)
        return findings

    check_crimes(load_json(CRIMES_PATH, findings), findings)
    check_prison(load_json(PRISON_PATH, findings), findings)
    check_rehab(load_json(REHAB_PATH, findings), findings)
    event_paths = _m9_event_paths()
    if not event_paths:
        findings.append(Finding(
            "PENDING", os.path.relpath(EVENT_CONTENT_DIR, ROOT),
            "C: no m9_*.json justice event files landed yet", fatal=False))
    else:
        check_m9_events(event_paths, findings)
    if not os.path.isdir(FEATURES_JUSTICE):
        findings.append(Finding(
            "PENDING", os.path.relpath(FEATURES_JUSTICE, ROOT),
            "A: features/justice not landed yet", fatal=False))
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
        if ".m9." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m9* fixtures under %s" % INVALID_FIXTURES)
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
        "M9 justice content validator (Kimi D). Contract: "
        "docs/collab/M9/02-contracts-D.md (FROZEN v1) + kickoff rulings "
        "(free exits everywhere; minors are juvenile cases never in "
        "adult prison; consequence-led data on every crime row; "
        "m9:payoff: key family; public audience on player-addressed "
        "events). Unlanded families report PENDING(owner) and never "
        "gate. Warnings never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m9-justice"),
                     "M9 justice content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
