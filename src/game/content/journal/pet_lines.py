"""M7 pet-beat journal flavour pools (Kimi C).

Original first-person lines for the pet situations rule_actions
journals (adopted, vet_year, grew_old, goodbye). Same id/band/text
shape for the frozen pick_year_line via `pool=`, drawn on the
cosmetic stream. The COMMAND supplies the truth ({name} and {label}
are the real pet); the line colours the beat. goodbye lines carry
no false claims about how it happened — they mark the loss only.
"""

BANDS = ("child", "teen", "adult", "elder")

_TEXTS = {
    "adopted": [
        "{name} came home with me this year, and the house has been "
        "happier and slightly chewed ever since.",
        "I adopted {name} this year. The paperwork said 'animal'; "
        "the reality said 'roommate with opinions'.",
        "This year I gained a {label} named {name}, who has "
        "already reorganised my schedule around theirs.",
    ],
    "vet_year": [
        "{name} had their check-up this year and was pronounced "
        "dramatically healthy.",
        "A year of feeding, walking, and vet visits for {name} — "
        "the least negotiable line in my budget.",
        "{name} cost me a fortune at the vet this year and repaid "
        "every cent by existing.",
    ],
    "grew_old": [
        "{name} is getting on now, grey around the muzzle, and "
        "somehow even more beloved.",
        "My old {name} takes the stairs one at a time these days, "
        "and I take them with them.",
        "Age caught up with {name} this year. It has not dimmed "
        "them; it has just slowed the zoomies.",
    ],
    "goodbye": [
        "I said goodbye to {name} this year. The house is quieter, "
        "and so am I.",
        "Losing {name} left a {label}-shaped hole in the routine "
        "that nothing else will fill.",
        "{name} is gone, and I keep catching myself listening for "
        "the paws that are not there.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"ptln_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _pet_line: adopted, vet_year,
    grew_old, goodbye. Caller formats {name}/{label} from the real
    pet record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown pet journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
