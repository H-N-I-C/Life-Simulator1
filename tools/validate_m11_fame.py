"""M11 fame content validation (Kimi D, tooling/QA).

    python3 tools/validate_m11_fame.py            # validate
    python3 tools/validate_m11_fame.py --selftest # fixtures

Contract: docs/collab/M11/02-contracts-D.md (FROZEN v1) with the
kickoff rulings (00-kickoff.md) taking precedence: MUSIC only, one
track (1); growth constants ratified as drafted (2); one deal per
sponsor event, no re-sign (3); under-18s busk/post with parental
framing, NO contracts — deals/management/record are 18+ flat (4);
fame does NOT pass on inheritance (5); originality (10); the usual
rules (11). Unlanded families report PENDING(owner) and never gate.
Warnings never gate.

Families:
  * C: src/game/content/fame/{platforms,post_types}.json
  * C: the specialist (music) rows in src/game/content/careers/careers.json
  * C: src/game/content/events/m11_*.json
  * A: src/game/features/fame/ (the growth constants)

Checks: ESCHEMA EID ECOUNT EPRICE EBAND EAGE EREF EAUD EFREE EFX
EPYTHON EDUP/ERESKIN (WARN) ETONE (WARN) EREACH EFREEPOST.
Production validate_event3 stays the structural authority.

Reports: docs/collab/evidence/M11/validate-m11-fame.{md,json}
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M11")
FAME_DIR = os.path.join(ROOT, "src", "game", "content", "fame")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")
CAREERS_PATH = os.path.join(ROOT, "src", "game", "content", "careers",
                            "careers.json")
FEATURES_FAME = os.path.join(ROOT, "src", "game", "features", "fame")

PLATFORMS_PATH = os.path.join(FAME_DIR, "platforms.json")
POST_TYPES_PATH = os.path.join(FAME_DIR, "post_types.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")
BRANDY = re.compile(r"\b(instagram|tiktok|youtube|twitter|facebook|"
                    r"spotify|snapchat|twitch)\b", re.I)

MIN_PLATFORMS = 3
FAME_BANDS = ("unknown", "local", "known", "recognisable", "famous")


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
        m = BRANDY.search(s)
        if m:
            findings.append(Finding(
                "ETONE", "%s:%s" % (where, path_s),
                "real platform/brand name %r — the originality rule "
                "(WARN only)" % m.group(0), fatal=False))


def check_platforms(doc, findings, where="platforms.json"):
    if doc is None:
        return set()
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("platforms")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'platforms' must be a non-empty list"))
        return set()
    ids = set()
    for row in rows:
        pid = row.get("platform_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, pid or "?")
        if not pid or not isinstance(pid, str):
            findings.append(Finding("EID", w, "platform needs a "
                                    "platform_id"))
            continue
        if pid in ids:
            findings.append(Finding("EID", w, "duplicate platform_id"))
        ids.add(pid)
        for key in ("platform_id", "label", "kind", "post_types",
                    "reach_band", "stress_per_post", "min_age"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        if row.get("kind") not in ("text", "visual", "essay"):
            findings.append(Finding("ESCHEMA", w, "kind %r not in "
                                    "text|visual|essay" % row.get("kind")))
        band = row.get("reach_band")
        if not (isinstance(band, list) and len(band) == 2 and
                all(_is_int(x) for x in band)) or band[0] < 0 or \
                band[0] >= band[1]:
            findings.append(Finding("EBAND", w, "reach_band must be "
                                    "ordered ints [lo, hi], got %r" % band))
        stress = row.get("stress_per_post")
        if not _is_int(stress) or stress < 0:
            findings.append(Finding("ESTRESS", w, "stress_per_post must "
                                    "be an int >= 0 (fame must cost), got "
                                    "%r" % stress))
        min_age = row.get("min_age")
        if not _is_int(min_age) or not (13 <= min_age < 18):
            findings.append(Finding("EAGE", w, "min_age %r outside the "
                                    "13-17 parental-framing window "
                                    "(ruling 4)" % min_age))
    if len(rows) < MIN_PLATFORMS:
        findings.append(Finding("ECOUNT", where, "%d platforms, need "
                                ">= %d" % (len(rows), MIN_PLATFORMS)))
    return ids


def check_post_types(doc, findings, platform_ids,
                     where="post_types.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("post_types")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'post_types' must be a non-empty list"))
        return
    ids = set()
    free_by_platform = {}
    for row in rows:
        tid = row.get("post_type_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, tid or "?")
        if not tid or not isinstance(tid, str):
            findings.append(Finding("EID", w, "post type needs a "
                                    "post_type_id"))
            continue
        if tid in ids:
            findings.append(Finding("EID", w, "duplicate post_type_id"))
        ids.add(tid)
        for key in ("post_type_id", "label", "platform_fit",
                    "effects_hint"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        fit = row.get("platform_fit") or []
        for p in fit:
            if platform_ids is not None and p not in platform_ids:
                findings.append(Finding("EREF", w, "platform_fit %r not "
                                        "in the platform table" % p))
        hint = row.get("effects_hint") or {}
        band = hint.get("fame_delta_band")
        if band is not None and (not (isinstance(band, list) and
                                      len(band) == 2) or
                                 band[0] > band[1]):
            findings.append(Finding("EBAND", w, "fame_delta_band must be "
                                    "an ordered [lo, hi], got %r" % band))
        if _is_int(hint.get("stress")) and hint["stress"] < 0:
            findings.append(Finding("ESTRESS", w, "effects_hint.stress "
                                    "must be >= 0, got %r" %
                                    hint.get("stress")))
        money = hint.get("money_band")
        if money is not None and (not (isinstance(money, list) and
                                       len(money) == 2) or
                                  money[0] > money[1]):
            findings.append(Finding("EBAND", w, "money_band must be an "
                                    "ordered [lo, hi], got %r" % money))
        if not money or money == [0, 0] or money is None:
            for p in fit:
                free_by_platform[p] = free_by_platform.get(p, 0) + 1
    if "apology_post" not in ids:
        findings.append(Finding("EREACH", where, "no apology_post — "
                                "scandal recovery needs the content hook"))
    if platform_ids is not None:
        for p in platform_ids:
            if not free_by_platform.get(p):
                findings.append(Finding("EFREEPOST", where,
                                        "no free post type fits platform "
                                        "%r (posting is free — the "
                                        "soft-lock data rule)" % p))


def check_specialist(doc, findings, where="careers.json"):
    """The music track rows in the careers catalogue (ruling 1:
    MUSIC only, one track)."""
    if doc is None:
        return
    rows = [r for r in (doc.get("roles") or [])
            if isinstance(r, dict) and r.get("specialist")]
    if not rows:
        findings.append(Finding(
            "PENDING", where, "C: no specialist rows in the careers "
            "catalogue yet (the music track data)", fatal=False))
        return
    if len(rows) < 1:
        return
    reqs = []
    for row in rows:
        rid = row.get("id") or "?"
        w = "%s:%s" % (where, rid)
        fr = row.get("fame_requirement")
        if not isinstance(fr, dict):
            findings.append(Finding("ESCHEMA", w, "specialist row needs "
                                    "a fame_requirement object"))
            continue
        followers = fr.get("followers")
        if not _is_int(followers) or followers < 0:
            findings.append(Finding("EBAND", w, "fame_requirement."
                                    "followers must be an int >= 0, got "
                                    "%r" % followers))
        band = fr.get("fame_level")
        if band is not None and band not in FAME_BANDS:
            findings.append(Finding("EREF", w, "fame_level %r not in the "
                                    "frozen bands %s" % (band,
                                                         FAME_BANDS)))
        rep = fr.get("reputation_min")
        if rep is not None and (not _is_int(rep) or not (0 <= rep <= 100)):
            findings.append(Finding("EBAND", w, "reputation_min must be "
                                    "0-100, got %r" % rep))
        if _is_int(followers):
            reqs.append(followers)
        if row.get("payout_band") is not None:
            pb = row["payout_band"]
            if not (isinstance(pb, list) and len(pb) == 2 and
                    all(_is_int(x) for x in pb)) or pb[0] < 0 or \
                    pb[0] > pb[1]:
                findings.append(Finding("EPRICE", w, "payout_band must "
                                        "be ordered ints, got %r" % pb))
    if reqs and min(reqs) > 0:
        findings.append(Finding("ENOGATE", where, "every specialist gig "
                                "requires fame (min %s) — no zero-entry "
                                "way onto the track" % min(reqs)))
    if reqs and max(reqs) == 0:
        findings.append(Finding("EREACH", where, "no fame-gated rung — "
                                "the track never gates on the audience "
                                "(depth beyond reskinned promotions)"))
    if reqs and reqs != sorted(reqs):
        findings.append(Finding("EBAND", where, "the gig ladder is not "
                                "monotonic (career progression data)"))


def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m11_events(paths, findings):
    from src.game.events import EventValidationError, validate_event3
    ids = set()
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
            if not eid.startswith("m11_"):
                findings.append(Finding("EID", w, "event id must use the "
                                        "frozen m11_ prefix"))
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
                    "ERESKIN", w, "identical conditions/choices/effects "
                                  "as %s (reskin?)" % identities[ident],
                    fatal=False))
            else:
                identities[ident] = w
            aud = ev.get("audience")
            scope = aud.get("scope") if isinstance(aud, dict) else aud
            if scope == "private":
                findings.append(Finding(
                    "EAUD", w, "player-addressed m11 event uses "
                               "audience.scope 'private' — served "
                               "pendings would be dropped"))
            roles = ev.get("roles") or {}
            actor = roles.get("actor") or {}
            if actor and actor.get("select") not in ("player", None):
                findings.append(Finding("ESCHEMA", w, "m11 events must "
                                        "be actor=player"))
            choices = ev.get("choices") or []
            free = False
            for ch in choices:
                cost = (ch or {}).get("cost") or {}
                money = cost.get("money")
                if not _is_int(money) or money <= 0:
                    free = True
                else:
                    cond = ev.get("conditions") or {}
                    if _is_int(cond.get("min_age")) and \
                            cond["min_age"] < 18:
                        findings.append(Finding(
                            "EAGE", "%s:choice:%s" % (w, (ch or {}).get(
                                "id")),
                            "a PAID choice is routable by minors — the "
                            "18+ contract rule is absolute (ruling 4)"))
                fx = (ch or {}).get("effects") or {}
                for banned in ("fame", "followers", "reputation",
                               "scandal"):
                    if banned in fx:
                        findings.append(Finding(
                            "EFX", "%s:choice:%s" % (w, (ch or {}).get(
                                "id")),
                            "effects write the %r envelope field "
                            "directly — transitions stay in domain "
                            "commands" % banned))
            if choices and not free:
                findings.append(Finding("EFREE", w, "no free choice — "
                                        "scandals always have a free "
                                        "recovery path (ruling 9)"))
    return ids


def _m11_event_paths():
    if not os.path.isdir(EVENT_CONTENT_DIR):
        return []
    return [os.path.join(EVENT_CONTENT_DIR, n)
            for n in sorted(os.listdir(EVENT_CONTENT_DIR))
            if n.startswith("m11_") and n.endswith(".json")]


def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    if fixture_mode:
        platform_ids = None
        event_paths = []
        for pth in paths:
            base = os.path.basename(pth)
            doc = load_json(pth, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            check_tone(doc, base, findings)
            if "platforms" in doc:
                platform_ids = check_platforms(doc, findings, where=base)
            if "post_types" in doc:
                check_post_types(doc, findings, platform_ids, where=base)
            if "roles" in doc and "platforms" not in doc:
                check_specialist(doc, findings, where=base)
            if isinstance(doc, dict) and "events" in doc:
                event_paths.append(pth)
        if event_paths:
            check_m11_events(event_paths, findings)
        return findings

    platform_ids = check_platforms(load_json(PLATFORMS_PATH, findings),
                                   findings)
    check_post_types(load_json(POST_TYPES_PATH, findings), findings,
                     platform_ids)
    careers = load_json(CAREERS_PATH, findings)
    if careers is not None:
        check_specialist(careers, findings)
    event_paths = _m11_event_paths()
    if not event_paths:
        findings.append(Finding(
            "PENDING", os.path.relpath(EVENT_CONTENT_DIR, ROOT),
            "C: no m11_*.json fame event files landed yet", fatal=False))
    else:
        check_m11_events(event_paths, findings)
    if not os.path.isdir(FEATURES_FAME):
        findings.append(Finding(
            "PENDING", os.path.relpath(FEATURES_FAME, ROOT),
            "A: features/fame (the growth constants) not landed yet",
            fatal=False))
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
        if ".m11." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m11* fixtures under %s" % INVALID_FIXTURES)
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
        "M11 fame content validator (Kimi D). Contract: "
        "docs/collab/M11/02-contracts-D.md (FROZEN v1) + kickoff "
        "rulings (music only; one deal per sponsor; under-18s "
        "parental-framing and no contracts; fame does not pass on "
        "inheritance; originality). Unlanded families report "
        "PENDING(owner) and never gate. Warnings never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m11-fame"),
                     "M11 fame content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
