"""M8 goal/legacy-beat journal flavour pools (Kimi C).

Original first-person lines for the goal situations rule_actions
journals: adopted, completed, abandoned. Same id/band/text shape for
the frozen pick_year_line via `pool=`, drawn on the cosmetic stream.
The COMMAND/ENGINE supplies the truth ({label} is the real goal, the
completed line only celebrates — no invented figures).
"""

BANDS = ("child", "teen", "adult", "elder")

_TEXTS = {
    "adopted": [
        "I set myself a new goal this year: {label}. Saying it out "
        "loud made it real.",
        "This year I committed to {label}. The list of things I mean "
        "to do got one entry shorter.",
        "I chose {label} as my goal. Wish me persistence.",
    ],
    "completed": [
        "I did it: {label}. The goal I set is now a thing I have "
        "done, and the feeling is enormous.",
        "This year I completed {label}. Every small step I took "
        "towards it suddenly counted double.",
        "{label}: complete. I keep checking, and yes, it really "
        "happened.",
    ],
    "abandoned": [
        "I let go of the goal to {label} this year. Not every flag "
        "has to be planted.",
        "I quietly abandoned {label}. The reasons were real, and I "
        "am allowed.",
        "The goal of {label} stopped fitting who I am becoming, so I "
        "set it down.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"lgcl_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _legacy_line: adopted, completed,
    abandoned. Caller formats {label} from the real goal."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown goal journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
