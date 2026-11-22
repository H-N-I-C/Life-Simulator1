"""M10 business content validation (Kimi D, tooling/QA).

    python3 tools/validate_m10_business.py            # validate
    python3 tools/validate_m10_business.py --selftest # fixtures

Contract: docs/collab/M10/02-contracts-D.md (FROZEN v1) with the
kickoff rulings (00-kickoff.md) taking precedence: ONE active
business per life (ruling 9); accounts never mixed (10 — engine,
D asserts per-account in journeys); flat 20% tax + 50% payout
(ruling 1, A config — read, never redefined); no charts (7 — B);
finance < m10_pl < m5_events (8); 18+ for every contract (11);
twin-seed market reproducibility (12).

Unlanded families report PENDING(owner) and never gate. Warnings
never gate.

Families:
  * C: src/game/content/business/{businesses,market,rentals}.json
  * C: src/game/content/events/m10_*.json
  * A: src/game/features/business/ (config: tax rate, payout ratio)

Checks: ESCHEMA EID ECOUNT EPRICE ENOPROFIT EBAND EVOL EAGE EKIND
EREF EAUD EFREE EFX EPYTHON EDUP/ERESKIN (WARN) EREACH.
Production validate_event3 stays the structural authority.

Reports: docs/collab/evidence/M10/validate-m10-business.{md,json}
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M10")
BIZ_DIR = os.path.join(ROOT, "src", "game", "content", "business")
EVENT_CONTENT_DIR = os.path.join(ROOT, "src", "game", "content", "events")
INVALID_FIXTURES = os.path.join(ROOT, "tests", "content", "fixtures",
                                "invalid")
FEATURES_BUSINESS = os.path.join(ROOT, "src", "game", "features",
                                 "business")

BUSINESSES_PATH = os.path.join(BIZ_DIR, "businesses.json")
MARKET_PATH = os.path.join(BIZ_DIR, "market.json")
RENTALS_PATH = os.path.join(BIZ_DIR, "rentals.json")

PYTHONY = re.compile(r"\b(eval|exec|__import__|compile|globals|locals)\s*\(")

MIN_BUSINESSES = 6
MIN_INSTRUMENTS = 3
DRIFT_LO, DRIFT_HI = -0.5, 0.5
SELL_BAND = (0.1, 3.0)
INSTRUMENT_KINDS = ("fund", "shares")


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


def check_businesses(doc, findings, sectors,
                     where="businesses.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    rows = doc.get("businesses")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'businesses' must be a non-empty list"))
        return
    ids = set()
    seen_sectors = set()
    for row in rows:
        bid = row.get("business_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, bid or "?")
        if not bid or not isinstance(bid, str):
            findings.append(Finding("EID", w, "business needs a "
                                    "business_id"))
            continue
        if bid in ids:
            findings.append(Finding("EID", w, "duplicate business_id"))
        ids.add(bid)
        for key in ("business_id", "label", "description", "sector",
                    "startup_cost", "staff_min", "staff_max",
                    "wage_per_staff_per_year", "overhead_per_year",
                    "revenue_band_per_year", "failure_chance",
                    "sell_value_band", "min_cash_to_start",
                    "min_age"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        sector = row.get("sector")
        seen_sectors.add(sector)
        if sectors is not None and sector not in sectors:
            findings.append(Finding("EREF", w, "sector %r not in the "
                                    "market sector table" % sector))
        startup = row.get("startup_cost")
        if not _is_int(startup) or startup <= 0:
            findings.append(Finding("EPRICE", w, "startup_cost must be "
                                    "an int > 0, got %r" % startup))
        for key in ("staff_min", "staff_max"):
            if not _is_int(row.get(key)) or row[key] < 0:
                findings.append(Finding("ESCHEMA", w, "%s must be an "
                                        "int >= 0" % key))
        if _is_int(row.get("staff_min")) and \
                _is_int(row.get("staff_max")) and \
                row["staff_min"] > row["staff_max"]:
            findings.append(Finding("EBAND", w, "staff_min %s > "
                                    "staff_max %s" % (
                                        row["staff_min"],
                                        row["staff_max"])))
        wage = row.get("wage_per_staff_per_year")
        overhead = row.get("overhead_per_year")
        if not _is_int(wage) or wage < 0:
            findings.append(Finding("EPRICE", w, "wage must be an int "
                                    ">= 0, got %r" % wage))
        if not _is_int(overhead) or overhead < 0:
            findings.append(Finding("EPRICE", w, "overhead must be an "
                                    "int >= 0, got %r" % overhead))
        band = row.get("revenue_band_per_year")
        if not (isinstance(band, list) and len(band) == 2 and
                all(_is_int(x) for x in band)):
            findings.append(Finding("EBAND", w, "revenue_band_per_year "
                                    "must be [int, int], got %r" % band))
        else:
            lo, hi = band
            if lo < 0 or lo >= hi:
                findings.append(Finding("EBAND", w, "revenue band "
                                        "[%s, %s] not ordered" % (lo, hi)))
            # the well-run-year rule (C's loader rule): with MINIMUM
            # staffing, costs must fit under the band hi
            if _is_int(wage) and _is_int(overhead) and \
                    _is_int(row.get("staff_min")):
                costs = overhead + wage * max(row["staff_min"], 0)
                if hi <= costs:
                    findings.append(Finding(
                        "ENOPROFIT", w,
                        "well-run-year rule: overhead + min wages "
                        "(%s) >= revenue hi (%s) — a well-run year "
                        "can never profit" % (costs, hi)))
        chance = row.get("failure_chance")
        if not _is_num(chance) or isinstance(chance, bool) or not \
                (0 < chance < 0.3):
            findings.append(Finding("EODDS", w, "failure_chance must be "
                                    "in (0, 0.3), got %r" % chance))
        svb = row.get("sell_value_band")
        if not (isinstance(svb, list) and len(svb) == 2 and
                all(_is_num(x) for x in svb)):
            findings.append(Finding("EBAND", w, "sell_value_band must "
                                    "be [num, num], got %r" % svb))
        else:
            lo, hi = svb
            if lo <= 0 or lo > hi or lo < SELL_BAND[0] or \
                    hi > SELL_BAND[1]:
                findings.append(Finding("EBAND", w, "sell_value_band "
                                        "[%s, %s] outside the data-bound "
                                        "%s" % (lo, hi, SELL_BAND)))
        min_cash = row.get("min_cash_to_start")
        if not _is_int(min_cash) or min_cash < (startup or 0):
            findings.append(Finding("EGATE", w, "min_cash_to_start %r "
                                    "must be an int >= startup_cost "
                                    "(the no-debt-trap guard)" % min_cash))
        if row.get("min_age") != 18:
            findings.append(Finding("EAGE", w, "min_age %r != 18 — the "
                                    "18+ contract rule is frozen "
                                    "(ruling 11)" % row.get("min_age")))
    if len(rows) < MIN_BUSINESSES:
        findings.append(Finding("ECOUNT", where, "%d businesses, need "
                                ">= %d" % (len(rows), MIN_BUSINESSES)))
    if len(seen_sectors) < 3:
        findings.append(Finding("EREACH", where, "businesses span %d "
                                "sectors, need >= 3" % len(seen_sectors)))


def check_market(doc, findings, where="market.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    sectors = doc.get("sectors")
    out = None
    if not isinstance(sectors, dict) or not sectors:
        findings.append(Finding("ESCHEMA", where,
                                "'sectors' must be a non-empty object"))
    else:
        out = set(sectors.keys())
        for name, spec in sectors.items():
            w = "%s:sectors:%s" % (where, name)
            band = (spec or {}).get("drift_per_year")
            if not (isinstance(band, list) and len(band) == 2 and
                    all(_is_num(x) for x in band)):
                findings.append(Finding("EVOL", w, "drift_per_year must "
                                        "be [num, num], got %r" % band))
            else:
                lo, hi = band
                if lo > hi or lo < DRIFT_LO or hi > DRIFT_HI:
                    findings.append(Finding("EVOL", w, "drift band "
                                            "[%s, %s] outside the "
                                            "data-bound [%s, %s]" % (
                                                lo, hi, DRIFT_LO,
                                                DRIFT_HI)))
    rows = doc.get("instruments")
    if not isinstance(rows, list) or not rows:
        findings.append(Finding("ESCHEMA", where,
                                "'instruments' must be a non-empty list"))
        return out
    ids = set()
    diversified = 0
    for row in rows:
        iid = row.get("instrument_id") if isinstance(row, dict) else None
        w = "%s:%s" % (where, iid or "?")
        if not iid or not isinstance(iid, str):
            findings.append(Finding("EID", w, "instrument needs an "
                                    "instrument_id"))
            continue
        if iid in ids:
            findings.append(Finding("EID", w, "duplicate instrument_id"))
        ids.add(iid)
        for key in ("instrument_id", "label", "kind", "sectors",
                    "fee_per_trade", "min_age"):
            if key not in row:
                findings.append(Finding("ESCHEMA", w,
                                        "missing required key %r" % key))
        if row.get("kind") not in INSTRUMENT_KINDS:
            findings.append(Finding("EKIND", w, "kind %r not in the "
                                    "frozen vocab %s" % (
                                        row.get("kind"),
                                        list(INSTRUMENT_KINDS))))
        secs = row.get("sectors") or []
        if out is not None:
            for s in secs:
                if s not in out:
                    findings.append(Finding("EREF", w, "instrument "
                                            "sector %r not in the sector "
                                            "table" % s))
        if len(secs) >= 3:
            diversified += 1
        fee = row.get("fee_per_trade")
        if not _is_int(fee) or fee < 0:
            findings.append(Finding("EPRICE", w, "fee_per_trade must be "
                                    "an int >= 0, got %r" % fee))
        if row.get("min_age") != 18:
            findings.append(Finding("EAGE", w, "min_age %r != 18 "
                                    "(ruling 11)" % row.get("min_age")))
    if len(rows) < MIN_INSTRUMENTS:
        findings.append(Finding("ECOUNT", where, "%d instruments, need "
                                ">= %d" % (len(rows), MIN_INSTRUMENTS)))
    if diversified < 1:
        findings.append(Finding("EREACH", where, "no diversified "
                                "instrument (>= 3 sectors) — a poor life "
                                "must be able to save without a casino"))
    return out


def check_rentals(doc, findings, where="rentals.json"):
    if doc is None:
        return
    if not _is_int(doc.get("schema_version")):
        findings.append(Finding("ESCHEMA", where,
                                "schema_version must be an int"))
    names = doc.get("tenant_names")
    if not isinstance(names, list) or not names:
        findings.append(Finding("ESCHEMA", where,
                                "'tenant_names' must be a non-empty "
                                "list"))
    mult = doc.get("rent_multiplier_of_upkeep")
    if not _is_num(mult) or isinstance(mult, bool) or mult <= 0:
        findings.append(Finding("EPRICE", where,
                                "rent_multiplier_of_upkeep must be a "
                                "positive number, got %r" % mult))
    vac = doc.get("vacancy_chance")
    if not _is_num(vac) or isinstance(vac, bool) or not (0 <= vac < 1):
        findings.append(Finding("EODDS", where, "vacancy_chance must be "
                                "in [0, 1), got %r" % vac))
    lease = doc.get("default_lease_years")
    if not _is_int(lease) or lease <= 0:
        findings.append(Finding("ESCHEMA", where,
                                "default_lease_years must be an int > 0,"
                                " got %r" % lease))


def _event_file_events(doc):
    if isinstance(doc, dict) and isinstance(doc.get("events"), list):
        return doc["events"]
    if isinstance(doc, dict) and "id" in doc:
        return [doc]
    return None


def check_m10_events(paths, findings):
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
        for ev in events:
            if not isinstance(ev, dict):
                findings.append(Finding("EFILE", name,
                                        "event entry not an object"))
                continue
            eid = ev.get("id")
            w = "%s:%s" % (name, eid or "?")
            if not eid or not isinstance(eid, str):
                findings.append(Finding("EID", w, "event needs a string "
                                        "id"))
                continue
            if not eid.startswith("m10_"):
                findings.append(Finding("EID", w, "event id must use the "
                                        "frozen m10_ prefix"))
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
                    "EAUD", w, "player-addressed m10 event uses "
                               "audience.scope 'private' — served "
                               "pendings would be dropped"))
            roles = ev.get("roles") or {}
            actor = roles.get("actor") or {}
            if actor and actor.get("select") not in ("player", None):
                findings.append(Finding("ESCHEMA", w, "m10 events must "
                                        "be actor=player"))
            choices = ev.get("choices") or []
            free = False
            for ch in choices:
                cost = (ch or {}).get("cost") or {}
                money = cost.get("money")
                if not _is_int(money) or money <= 0:
                    free = True
                fx = (ch or {}).get("effects") or {}
                for banned in ("business", "businesses", "market",
                               "portfolio", "rental", "rentals",
                               "holding"):
                    if banned in fx:
                        findings.append(Finding(
                            "EFX", "%s:choice:%s" % (w, (ch or {}).get(
                                "id")),
                            "effects write the %r envelope field "
                            "directly — transitions stay in domain "
                            "commands" % banned))
            if choices and not free:
                findings.append(Finding("EFREE", w, "no free choice "
                                        "(the standing soft-lock rule)"))
    return ids


def _m10_event_paths():
    if not os.path.isdir(EVENT_CONTENT_DIR):
        return []
    return [os.path.join(EVENT_CONTENT_DIR, n)
            for n in sorted(os.listdir(EVENT_CONTENT_DIR))
            if n.startswith("m10_") and n.endswith(".json")]


def validate(paths=None):
    findings = []
    fixture_mode = paths is not None
    if fixture_mode:
        sectors = None
        event_paths = []
        for pth in paths:
            base = os.path.basename(pth)
            doc = load_json(pth, findings)
            if doc is None:
                continue
            check_python_free(doc, base, findings)
            if "businesses" in doc:
                check_businesses(doc, findings, sectors, where=base)
            elif "instruments" in doc or "sectors" in doc:
                sectors = check_market(doc, findings, where=base)
            elif "tenant_names" in doc:
                check_rentals(doc, findings, where=base)
            elif isinstance(doc, dict) and "events" in doc:
                event_paths.append(pth)
        if event_paths:
            check_m10_events(event_paths, findings)
        return findings

    market_doc = load_json(MARKET_PATH, findings)
    sectors = check_market(market_doc, findings)
    check_businesses(load_json(BUSINESSES_PATH, findings), findings,
                     sectors)
    check_rentals(load_json(RENTALS_PATH, findings), findings)
    event_paths = _m10_event_paths()
    if not event_paths:
        findings.append(Finding(
            "PENDING", os.path.relpath(EVENT_CONTENT_DIR, ROOT),
            "C: no m10_*.json business event files landed yet",
            fatal=False))
    else:
        check_m10_events(event_paths, findings)
    if not os.path.isdir(FEATURES_BUSINESS) or not any(
            f.endswith(".py") for f in os.listdir(FEATURES_BUSINESS)
            if f != "__init__.py"):
        findings.append(Finding(
            "PENDING", os.path.relpath(FEATURES_BUSINESS, ROOT),
            "A: features/business (envelopes + tax/payout config) not "
            "landed yet", fatal=False))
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
        if ".m10." in n and n.endswith(".json"))
    if not fixtures:
        print("FAIL: no *m10* fixtures under %s" % INVALID_FIXTURES)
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
        "M10 business content validator (Kimi D). Contract: "
        "docs/collab/M10/02-contracts-D.md (FROZEN v1) + kickoff "
        "rulings (one business per life; accounts never mixed; 20% "
        "tax / 50% payout are A config; 18+ contracts; finance < "
        "m10_pl < m5_events; twin-seed reproducibility). Unlanded "
        "families report PENDING(owner) and never gate. Warnings "
        "never gate.")
    errors = _report(findings, os.path.join(EVIDENCE,
                                            "validate-m10-business"),
                     "M10 business content validation", header)
    print("evidence: %s" % EVIDENCE)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
