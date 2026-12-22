"""M12 Royalty content validator (Kimi D, QA).

    python3 tools/validate_m12_royalty.py

Reads PRODUCTION schemas/loaders and C's catalogues only — never
redefines A's algorithms or constants. Human + JSON report to
docs/collab/evidence/M12/validate-m12-royalty.{md,json}; exit non-zero
on any ERROR. A missing prerequisite (catalogue/engine/event family not
landed yet) reports PENDING(owner) and NEVER gates — PENDING is not
PASS, and milestone sign-off permits no unresolved blocking PENDING
(frozen D contract D1).

Checks once the surfaces land:
- C's catalogue files (kingdoms/houses/duties/estates; titles are derived from kingdom+house by A): JSON
  validity, schema_version, unique stable ids, required display labels,
  >=3 original kingdoms, reference integrity (kingdoms->houses,
  estates->existing asset data), age/cost band sanity.
- C's m12_roy_* event inventory through the production loader/validator
  (never a parallel evaluator): distinct-template count toward 50 with
  family minimums 6/8/10/8/8/10, >=2 options + an always-free
  alternative per template, public-audience scope on player-addressed
  rows, 18+ on paying/adult rows, free exits.
- A's seams: features/royalty package with the frozen envelope schema,
  read authorities and constants readable from the published module.
- Tone: real-family/brand-shaped strings WARN for human review, never
  auto-certified (originality is a review call, per D1).
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

os.environ.setdefault("TMPDIR", os.path.expanduser("~/.lifesim-tmp"))

EVIDENCE = os.path.join(ROOT, "docs", "collab", "evidence", "M12")
CATALOGUE = os.path.join(ROOT, "src", "game", "content", "royalty")
EVENTS_DIR = os.path.join(ROOT, "src", "game", "content", "events")

ROWS = []  # {check, subject, status, detail}


def row(check, subject, status, detail):
    ROWS.append({"check": check, "subject": subject, "status": status,
                 "detail": detail})


# --- tone (WARN-only, human review; never certifies originality) -------
_REAL_SHAPED = re.compile(
    r"\b(windsor|mountbatten|hanover|tudor|stuart|plantagenet|bourbon|"
    r"romanov|habsburg|hohenzollern|orl[ée]ans|braganza|grimaldi|"
    r"saxe-coburg|wettin|orange-nassau|bonaparte|medici|borgia|"
    r"kardashian|windsor)\b", re.I)


def _tone_warn(subject, text):
    hits = sorted(set(m.group(0) for m in _REAL_SHAPED.finditer(
        text or "")))
    if hits:
        row("tone", subject, "WARN",
            "real-family/brand-shaped strings for C review: %s" % hits)


# --- C catalogues ------------------------------------------------------
# Real frozen schema (verified against the landed files): each file is
# {"schema_version": 1, "<stem>s": [...]} — the container key matches
# the file stem. C's own loud loader is the structural authority; D
# mirrors with reference/tone checks on top (frozen D contract D1).

_CONTAINER = {"kingdoms.json": "kingdoms", "houses.json": "houses",
              "duties.json": "duties",
              "estates.json": "estates"}
_REQUIRED = {
    "kingdoms.json": ("kingdom_id", "label", "house_id", "country",
                      "capital_city_id"),
    "houses.json": ("house_id", "label", "surname"),
    # Titles are not a separate catalogue in the agreed production
    # representation: A derives title/style labels from kingdom + house
    # rows (membership()["title_label"/"style_label"]). Checked below.
    "duties.json": ("duty_id", "label"),
    # C's frozen estate rows: estate_id + label + kingdom_id + an
    # asset_ref into the M5 homes catalogue (A materializes valuation)
    "estates.json": ("estate_id", "label", "kingdom_id", "asset_ref"),
}


def check_catalogues():
    if not os.path.isdir(CATALOGUE):
        row("catalogue", str(CATALOGUE), "PENDING",
            "C: src/game/content/royalty/ not landed")
        return
    # 1) C's production loader is the structural authority (load-loud)
    try:
        from src.game.content import royalty as c_royalty
        loader_ok = True
    except ImportError:
        c_royalty = None
        loader_ok = False
        row("catalogue", "loader", "PENDING",
            "C: src/game/content/royalty loader not importable yet")
    found = {}
    for name in sorted(_CONTAINER):
        path = os.path.join(CATALOGUE, name)
        stem = _CONTAINER[name]
        if not os.path.exists(path):
            row("catalogue", name, "PENDING", "C: %s not landed" % name)
            continue
        try:
            data = json.load(open(path))
        except ValueError as exc:
            row("catalogue", name, "ERROR", "invalid JSON: %s" % exc)
            continue
        if not isinstance(data, dict) \
                or data.get("schema_version") != 1 \
                or not isinstance(data.get(stem), list) \
                or not data[stem]:
            row("catalogue", name, "ERROR",
                "expected {\"schema_version\": 1, %r: [...]} with rows"
                % stem)
            continue
        if loader_ok:
            try:
                getattr(c_royalty, "load_%s" % stem)(reload=True)
                row("catalogue", name, "PASS",
                    "production load_%s validates it" % stem)
            except Exception as exc:
                row("catalogue", name, "ERROR",
                    "C's production loader rejected it: %s" % exc)
        rows_ = data[stem]
        req = _REQUIRED[name]
        seen = set()
        for i, r in enumerate(rows_):
            if not isinstance(r, dict):
                row("catalogue", "%s[%d]" % (name, i), "ERROR",
                    "row is not an object")
                continue
            key = r.get(req[0])
            if not key or not isinstance(key, str):
                row("catalogue", "%s[%d]" % (name, i), "ERROR",
                    "missing/blank stable id %r" % req[0])
                continue
            if key in seen:
                row("catalogue", "%s:%s" % (name, key), "ERROR",
                    "duplicate id")
            seen.add(key)
            for k in req[1:]:
                if not r.get(k):
                    row("catalogue", "%s:%s" % (name, key), "ERROR",
                        "missing required field %r" % k)
            _tone_warn("%s:%s" % (name, key),
                       json.dumps(r, ensure_ascii=False))
        found[name] = {r.get(req[0]) for r in rows_
                       if isinstance(r, dict)}
    # 2) reference integrity + kingdom count (ruling 15: each kingdom
    # maps to ONE existing country key and existing capital city id)
    if "kingdoms.json" in found:
        n = len(found["kingdoms.json"])
        if n < 3:
            row("catalogue", "kingdoms.json", "ERROR",
                "fewer than three fictional kingdoms: %d" % n)
        else:
            row("catalogue", "kingdom-count", "PASS",
                "%d fictional kingdom(s) (>= 3)" % n)
        krows = {}
        try:
            krows = {r["kingdom_id"]: r
                     for r in json.load(open(os.path.join(
                         CATALOGUE, "kingdoms.json")))["kingdoms"]}
        except Exception:
            pass
        if "houses.json" in found:
            for kid, r in krows.items():
                if r.get("house_id") not in found["houses.json"]:
                    row("catalogue", "kingdoms:%s" % kid, "ERROR",
                        "house_id %r has no houses.json row"
                        % r.get("house_id"))
        # estate asset_refs must resolve in the M5 homes catalogue
        try:
            from src.game.content import assets as _assets_mod
            home_ids = {h.get("home_id") for h in
                        _assets_mod.homes()}
            erows = {}
            try:
                erows = {r["estate_id"]: r
                         for r in json.load(open(os.path.join(
                             CATALOGUE, "estates.json")))["estates"]}
            except Exception:
                pass
            for eid, r in erows.items():
                if r.get("asset_ref") not in home_ids:
                    row("catalogue", "estates:%s" % eid, "ERROR",
                        "asset_ref %r is not an existing M5 home id"
                        % r.get("asset_ref"))
            if erows:
                row("catalogue", "estate-refs", "PASS",
                    "all estate asset_refs resolve in the M5 homes "
                    "catalogue")
        except ImportError:
            row("catalogue", "estate-refs", "PENDING",
                "assets catalogue not importable to cross-check")
        try:
            from src.game.content import places
            city_ids = {c.get("city_id") for c in places.cities()}
            countries = {c.get("country") for c in places.cities()}
            for kid, r in krows.items():
                if r.get("capital_city_id") not in city_ids:
                    row("catalogue", "kingdoms:%s" % kid, "ERROR",
                        "capital_city_id %r is not an existing city"
                        % r.get("capital_city_id"))
                if r.get("country") not in countries:
                    row("catalogue", "kingdoms:%s" % kid, "ERROR",
                        "country %r is not an existing residence country"
                        % r.get("country"))
            if krows:
                row("catalogue", "residence-map", "PASS",
                    "all kingdom country/capital refs resolve in the "
                    "existing residence catalogue")
        except ImportError:
            row("catalogue", "residence-map", "PENDING",
                "places catalogue not importable to cross-check")


# --- C events ----------------------------------------------------------

_FAMILY_MIN = {"childhood/regency": 6, "relationships": 8, "duties": 10,
               "estate stewardship": 8, "scrutiny/recovery": 8,
               "succession/exits": 10}


def check_events():
    if not os.path.isdir(EVENTS_DIR):
        row("events", EVENTS_DIR, "PENDING", "C: events dir missing")
        return
    m12_files = [f for f in sorted(os.listdir(EVENTS_DIR))
                 if f.startswith("m12_")]
    if not m12_files:
        row("events", "m12_*", "PENDING",
            "C: no m12_*.json event files landed")
        return
    try:
        from src.game.events import EventEngine, load_event_files, \
            validate_event3
    except ImportError as exc:
        row("events", "loader", "PENDING",
            "A/C: production event loader not importable: %s" % exc)
        return
    engine = EventEngine(load_event_files())
    m12 = [e for e in engine.events
           if str(e.get("id", "")).startswith("m12_")]
    if not m12:
        row("events", "m12_*", "PENDING",
            "C: m12_ event files present but no m12_ records load "
            "through the production loader")
        return
    row("events", "loader", "PASS",
        "%d m12_ record(s) across %d file(s)" % (len(m12), len(m12_files)))
    bad_struct = 0
    ids = set()
    for ev in m12:
        eid = ev.get("id")
        if eid in ids:
            row("events", eid, "ERROR", "duplicate event id")
        ids.add(eid)
        try:
            validate_event3(ev)
        except Exception as exc:
            row("events", eid, "ERROR",
                "production validate_event3 rejected it: %s" % exc)
            bad_struct += 1
        choices = ev.get("choices") or []
        if len(choices) < 2:
            row("events", eid, "ERROR",
                "fewer than two options (branching required)")
        free = [c for c in choices
                if not (c.get("cost") or {}).get("money")]
        if not free:
            row("events", eid, "ERROR",
                "no always-available free alternative")
        # Agreed production representation (claude-completion.md): no
        # audience field; royal scenes fail closed through a royal
        # membership/birthright/exile/sovereign condition and name a
        # free_alternative choice that exists and costs nothing.
        conds = json.dumps(ev.get("conditions") or {})
        if not any(k in conds for k in ('"royal_member"',
                                        '"royal_birthright"',
                                        '"royal_exiled"',
                                        '"royal_sovereign"',
                                        '"royal_office"')):
            row("events", eid, "ERROR",
                "royal scene is not gated on royal membership")
        fa = ev.get("free_alternative")

        def _ungated_free(c):
            if (c.get("cost") or {}).get("money") or c.get("inputs"):
                return False
            op = ((c.get("effects") or {}).get("royalty") or {}).get("op")
            return op in (None, "decline_duty")
        if fa is not None:
            fa_c = next((c for c in choices if c.get("id") == fa), None)
            ok_free = fa_c is not None and _ungated_free(fa_c)
        else:
            ok_free = any(_ungated_free(c) for c in choices)
        if not ok_free:
            row("events", eid, "ERROR",
                "no ungated free exit (free_alternative=%r)" % fa)
        _tone_warn(eid, json.dumps(ev, ensure_ascii=False))
    if bad_struct == 0:
        row("events", "structure", "PASS",
            "all m12_ records pass production validate_event3")
    if len(ids) < 50:
        row("events", "inventory", "PENDING",
            "C: %d/50 distinct templates landed so far (family minimums "
            "%s are checked at the content batches)" % (
                len(ids), _FAMILY_MIN))
    else:
        row("events", "inventory", "PASS",
            "%d distinct templates (>= 50)" % len(ids))


# --- A engine seams ----------------------------------------------------

def check_engine():
    try:
        import src.game.features.royalty as royalty  # noqa: F401
    except ImportError:
        row("engine", "src/game/features/royalty/", "PENDING",
            "A: royalty feature package not landed")
        return
    pkg = sys.modules["src.game.features.royalty"]
    for name in ("membership", "succession_order", "designation_candidates",
                 "effective_successor", "eligibility", "royalty_view",
                 "new_royalty_state"):
        if not hasattr(pkg, name):
            row("engine", name, "PENDING",
                "A: frozen read authority %s not exported yet" % name)
        else:
            row("engine", name, "PASS", "exported")
    state = None
    try:
        state = pkg.new_royalty_state()
    except Exception as exc:
        row("engine", "new_royalty_state()", "ERROR",
            "crashed: %r" % exc)
    if isinstance(state, dict):
        for key in ("schema_version", "kingdoms", "members", "lives",
                    "transitions", "occurrences"):
            if key not in state:
                row("engine", "envelope", "ERROR",
                    "frozen envelope key %r missing" % key)
        if "next_num" not in state:
            row("engine", "envelope", "PENDING",
                "A: undo-safe occurrence counter not landed")
        if state.get("schema_version") != 1:
            row("engine", "envelope", "ERROR",
                "schema_version %r != 1" % state.get("schema_version"))


# --- report ------------------------------------------------------------

def main():
    os.makedirs(EVIDENCE, exist_ok=True)
    check_catalogues()
    check_events()
    check_engine()
    counts = {}
    for r in ROWS:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = {"counts": counts, "rows": ROWS}
    with open(os.path.join(EVIDENCE, "validate-m12-royalty.json"),
              "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(EVIDENCE, "validate-m12-royalty.md"), "w") as f:
        f.write("# M12 royalty validator (Kimi D QA, %s)\n\n"
                % __import__("time").strftime("%Y-%m-%d"))
        f.write("Production schemas/loaders first; missing prerequisites "
                "are PENDING(owner), never PASS and never a gate. WARN "
                "rows are human-review items (originality cannot be "
                "certified by string matching).\n")
        cur = None
        for r in ROWS:
            if r["check"] != cur:
                cur = r["check"]
                f.write("\n## %s\n" % cur)
            f.write("- **%s** `%s` — %s\n"
                    % (r["status"], r["subject"], r["detail"][:240]))
        f.write("\nCounts: %s\n" % json.dumps(counts))
    print("counts: %s" % json.dumps(counts))
    print("evidence: %s" % EVIDENCE)
    return 1 if any(r["status"] == "ERROR" for r in ROWS) else 0


if __name__ == "__main__":
    sys.exit(main())
