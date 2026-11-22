"""M9 projection (A-owned, FROZEN §10 + rulings 4/5).

state.justice, guarded; B renders verbatim. Ruling 5 RATIFIED: the
`consequences` lines are SERVER TEXT, verbatim, with no odds — honest
consequence sentences for the active case, never stat spoilers.
"""

from src.game.features.justice.sentence import (
    _active_sentence, custody_state)
from src.game.features.justice.state import ensure_justice


def _consequences(case, sentence):
    """Ruling 5: consequence lines the Justice screen lists under
    the active case — engine-authored, honest, no odds."""
    if case is None:
        return []
    lines = []
    phase = case["phase"]
    if phase == "reported":
        lines.append("The police are investigating.")
    elif phase == "charged":
        lines.append("I have been charged; a court date will come.")
    elif phase == "court":
        lines.append("The case is before the court.")
    elif sentence is not None:
        if sentence["status"] in ("serving", "paroled"):
            left = max(0, sentence["years_total"]
                       - sentence["years_served"])
            if sentence["status"] == "paroled":
                lines.append(f"On parole; {left} year(s) remain on "
                             "the sentence.")
            else:
                lines.append(f"Serving {sentence['years_total']} "
                             f"year(s); {left} to go.")
        elif sentence["status"] == "released":
            lines.append("The sentence is served.")
    return lines


def justice_view(env):
    player = env["player"]
    js = ensure_justice(env)
    case, sentence = _active_sentence(env, player)
    active = None
    if case is not None:
        active = {"case_id": case["case_id"], "label": case["label"],
                  "phase": case["phase"]}
    pending = next(
        (c for c in js["cases"].values()
         if c.get("owner_id") == player.person_id
         and c["phase"] in ("reported", "charged", "court")), None)
    if active is None and pending is not None:
        active = {"case_id": pending["case_id"],
                  "label": pending["label"], "phase": pending["phase"]}
    rec = js["record"].get(player.person_id) or {}
    years_left = None
    if sentence is not None and sentence["status"] in ("serving",
                                                       "paroled"):
        years_left = max(0, sentence["years_total"]
                         - sentence["years_served"])
    from src.game.features.justice.fines import fine_owed
    return {
        "custody": custody_state(env, player),
        "active_case": active,
        "record": {"convictions": rec.get("convictions", 0),
                   "juvenile": rec.get("juvenile", 0),
                   "last_label": rec.get("last_label")},
        "years_left": years_left,
        # unpaid fines across the person's cases (sentence.amount -
        # case.fines_paid; records without `amount` read as 0)
        "fine_owed": fine_owed(env, player),
        "consequences": _consequences(pending or case, sentence),
    }
