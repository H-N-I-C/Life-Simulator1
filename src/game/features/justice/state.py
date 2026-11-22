"""M9 justice envelope (A-owned, FROZEN §2). One additive versioned
dict, pickle/undo/replay-safe, per-life owner_id on every case."""

SCHEMA_VERSION = 1
CASE_PHASES = ("reported", "charged", "court", "sentenced",
               "dismissed", "acquitted", "closed")
SENTENCE_STATUSES = ("serving", "paroled", "released")


def new_justice_state():
    return {"schema_version": SCHEMA_VERSION, "next_num": 1,
            "cases": {}, "record": {}}


def _turn(env):
    return env.get("turn", {}).get("turn_id") or f"rev{env['revision']}"


def ensure_justice(env):
    js = env.get("justice")
    if js is None:
        js = new_justice_state()
        env["justice"] = js
    if not isinstance(js, dict) \
            or js.get("schema_version") != SCHEMA_VERSION \
            or not isinstance(js.get("next_num"), int) \
            or not isinstance(js.get("cases"), dict) \
            or not isinstance(js.get("record"), dict):
        raise ValueError("justice envelope has an invalid shape")
    for cid, case in js["cases"].items():
        if not isinstance(case, dict) or case.get("case_id") != cid:
            raise ValueError("justice.cases record")
        if case.get("phase") not in CASE_PHASES:
            raise ValueError("case phase")
        outcome = (case.get("court") or {}).get("outcome")
        if outcome is not None:
            sentence = outcome.get("sentence") or {}
            if sentence.get("status") not in SENTENCE_STATUSES:
                raise ValueError("sentence status")
    return js


def record_for(env, person):
    js = ensure_justice(env)
    rec = js["record"].setdefault(person.person_id, {
        "convictions": 0, "juvenile": 0, "last_label": None})
    return rec
