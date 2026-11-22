"""M8 legacy-record journal flavour pools (Kimi C).

Original first-person lines for the legacy-record beats: the will is
written, a life is summarised for the record. Same id/band/text shape
for the frozen pick_year_line via `pool=`, drawn on the cosmetic
stream. The facts come from A's record ({years} is the real length of
the finished life); the line only colours the beat.
"""

BANDS = ("adult", "elder")

_TEXTS = {
    "will_written": [
        "I wrote my will this year, sober as a spreadsheet, and felt "
        "strangely peaceful afterwards.",
        "This year I put my wishes in writing. Nobody was allowed to "
        "joke during the signing.",
        "I signed a will this year. Grown-up paperwork has a quiet "
        "weight to it.",
    ],
    "life_recorded": [
        "{name} lived {years} years, and the record of it opens "
        "here for whoever comes next.",
        "The record of {name}'s {years} years is closed and shelved, "
        "full and ordinary and irreplaceable.",
        "Here ends the record of {name}: {years} years, faithfully "
        "kept.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"lgry_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool: will_written, life_recorded. Caller formats
    {name}/{years} from A's completed-life record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown legacy journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
