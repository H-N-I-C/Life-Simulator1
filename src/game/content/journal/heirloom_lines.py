"""M8 heirloom journal flavour pools (Kimi C).

Original first-person lines for the heirloom beats: acquired and
passed on. Same id/band/text shape for the frozen pick_year_line via
`pool=`, drawn on the cosmetic stream. {label} is the real heirloom;
the passed-on lines are the cross-generation memory the roadmap asks
for — they mark the handover, never invent its circumstances.
"""

BANDS = ("child", "teen", "adult", "elder")

_TEXTS = {
    "acquired": [
        "{label} came into my care this year, already heavy with "
        "someone else's history.",
        "I became the keeper of {label} this year. Custodian is the "
        "right word; it was never really mine.",
        "This year I inherited the duty of {label}, and the story "
        "that comes attached to it.",
    ],
    "passed": [
        "{label} passed on to the next pair of hands this year. It "
        "ticks on, indifferent and beloved.",
        "I handed {label} down the line this year. Some things you "
        "only ever borrow from the family.",
        "{label} left my keeping for the next generation, carrying "
        "its stories a little further.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"hrll_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for the heirloom moments: acquired, passed. Caller
    formats {label} from the real heirloom record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown heirloom journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
