"""M7 place-beat journal flavour pools (Kimi C).

Original first-person lines for the place situations rule_actions
journals (moves, licences, holidays, nights out). Same id/band/text
shape for the frozen pick_year_line via `pool=`, drawn on the
cosmetic stream. The COMMAND supplies the truth ({label} is the real
city/venue/package); the line only colours the beat. Bands child..
elder where age-true (nightlife lines adult/elder only — the 18+
rule keeps minors out of the content).
"""

BANDS = ("child", "teen", "adult", "elder")
ADULT_BANDS = ("adult", "elder")

_TEXTS = {
    "moved": [
        "I moved to {label} this year, boxes and all, and the new "
        "key felt heavy with possibility.",
        "The move to {label} happened in a single exhausting day "
        "that rearranged my whole life.",
        "I packed up and moved to {label}. New streets, same me, "
        "for better or worse.",
    ],
    "abroad_year": [
        "Living in {label}, I caught myself thinking in two "
        "languages and belonging to neither.",
        "Another year abroad in {label}: the homesickness comes and "
        "goes, but the postcard views stay.",
        "{label} stopped feeling like a visit this year and started "
        "feeling like a life.",
    ],
    "returned": [
        "I came home from {label} with more luggage than I left "
        "with, most of it invisible.",
        "Returning from {label}, the old streets looked smaller and "
        "I looked at them differently.",
        "Home again after {label}: the kettle works the same and "
        "everything else feels shifted.",
    ],
    "licence_passed": [
        "I passed my {label} this year and walked out of the test "
        "centre a slightly different person.",
        "The {label} is finally mine after more attempts than I "
        "will admit at parties.",
        "Passed the {label}. The certificate is ugly and I have "
        "never been prouder of anything.",
    ],
    "licence_failed": [
        "I failed my {label} this year. The examiner used the word "
        "'unfortunately' with real skill.",
        "The {label} did not go my way. I paid for the lesson in "
        "both senses.",
        "I failed the {label} and spent the evening replaying every "
        "mistake in high definition.",
    ],
    "holiday_booked": [
        "I booked {label} this year and spent the waiting weeks "
        "researching restaurants like it was a second job.",
        "{label} is officially on the calendar, and the countdown "
        "has begun.",
        "I treated myself to {label}. The bank balance winced; I "
        "did not.",
    ],
    "night_out": [
        "I had a night out at {label} that ended with chips at "
        "midnight and absolutely no regrets.",
        "A night at {label}: good music, better company, and a "
        "story I will be telling for years.",
        "I went out to {label} and danced badly with total "
        "commitment, which is the only way to dance.",
    ],
}

_BAND_MAP = {
    "moved": BANDS,
    "abroad_year": BANDS,
    "returned": BANDS,
    "licence_passed": ("teen", "adult", "elder"),
    "licence_failed": ("teen", "adult", "elder"),
    "holiday_booked": BANDS,
    "night_out": ADULT_BANDS,
}


def _build(texts, prefix, bands):
    out = []
    for i, text in enumerate(texts):
        for band in bands:
            out.append({"id": f"plln_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name, _BAND_MAP[name])
         for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _place_line: moved, abroad_year,
    returned, licence_passed, holiday_booked, night_out. Caller
    formats {label} from real state."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown place journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
