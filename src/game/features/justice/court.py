"""M9 court outcome storage (A-owned, FROZEN §4 + ruling 12).

C's court resolver DRAWS the verdict/sentence once on the command's
seeded rng and calls here; A validates against C's band data BEFORE
any mutation and stores the outcome (drawn_at_turn) — replay, undo
and reload reproduce it byte-identically. On guilty, the record
updates (adult convictions vs juvenile counts — juveniles are never
in adult record probes).
"""

from src.game.features.justice.cases import advance_case
from src.game.features.justice.state import (
    SENTENCE_STATUSES, _turn, ensure_justice, record_for)

SENTENCE_TYPES = ("prison", "community_service", "fine", "suspended")


def _band(crime_id):
    """C's sentence band data when the catalogue has landed; None
    otherwise (validation then only enforces the absolute rules)."""
    try:
        from src.game.content import justice as content
        crime = content.crime(crime_id)
        if isinstance(crime, dict):
            return crime.get("sentence_band") or {}
    except Exception:
        pass
    return None


def store_court_outcome(env, person, case_id, *, verdict,
                        sentence=None):
    """Store the drawn court outcome. typed 409 before ANY mutation:
    verdict shape, sentence type, juvenile-never-prison (ruling 12),
    and C's band bounds when the catalogue is present."""
    if verdict not in ("guilty", "acquitted"):
        raise ValueError("verdict must be guilty or acquitted")
    if verdict == "acquitted":
        return dismiss_or_acquit(env, person, case_id, "acquitted")
    js = ensure_justice(env)
    case = js["cases"].get(case_id)
    if case is None or case.get("owner_id") != person.person_id:
        raise ValueError("no such case")
    if case["phase"] != "court":
        raise PermissionError("that case is not before the court")
    clean = None
    if sentence is not None:
        stype = sentence.get("type")
        if stype not in SENTENCE_TYPES:
            raise ValueError(f"unknown sentence type: {stype}")
        if case.get("juvenile") and stype == "prison":
            raise PermissionError(
                "juvenile cases never carry a prison sentence")
        total = int(sentence.get("years_total") or 0)
        parole = int(sentence.get("parole_after") or 0)
        if stype == "prison":
            if total < 1:
                raise ValueError("a prison term is at least 1 year")
            if parole >= total:
                raise ValueError("parole must come before release")
        band = _band(case["crime_id"])
        amount = 0
        if stype == "fine":
            amount = int(sentence.get("amount") or 0)
            if amount < 0:
                raise ValueError("a fine cannot be negative")
            if not amount and band:
                amount = int(band.get("fine") or 0)
        if band and stype == "prison":
            lo = int(band.get("min_years") or 1)
            hi = int(band.get("max_years") or lo)
            if not lo <= total <= hi:
                raise ValueError(
                    f"sentence outside the band for {case['crime_id']}")
        clean = {"type": stype, "years_total": total,
                 "years_served": 0, "parole_after": parole,
                 "status": "serving" if stype == "prison"
                 else "released"}
        if stype == "fine":
            # C's pay_fine reads the amount from THIS envelope record
            # (not a ledger workaround); migration-safe: older
            # records simply lack the key and read as 0
            clean["amount"] = amount
    advance_case(env, person, case_id, "sentenced")
    # the court record may be ABSENT on direct paths (plea/juvenile
    # flows that reach 'court' without schedule_court — D's crash:
    # case['court'] was None). Create it rather than assume it
    # (setdefault alone keeps an EXISTING None, so guard explicitly).
    court = case.get("court")
    if not isinstance(court, dict):
        court = case["court"] = {}
    court.setdefault("scheduled_turn", _turn(env))
    court["outcome"] = {"verdict": "guilty",
                        "sentence": clean}
    court["drawn_at_turn"] = _turn(env)
    rec = record_for(env, person)
    if case.get("juvenile"):
        rec["juvenile"] += 1
    else:
        rec["convictions"] += 1
        rec["last_label"] = case["label"]
        # owner-scoped adult conviction CRIME IDS — the careers
        # eligibility authority consults these (Codex #7)
        ids = rec.setdefault("crime_ids", [])
        if case["crime_id"] not in ids:
            ids.append(case["crime_id"])
    if clean is not None and clean["type"] == "prison":
        from src.game.features.justice import sentence as \
            sentence_mod
        sentence_mod.begin_sentence(env, person, case)
    return case


from src.game.features.justice.cases import dismiss_or_acquit  # noqa: E402,F401
