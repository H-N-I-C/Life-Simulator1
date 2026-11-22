"""M9 justice journal flavour pools (Kimi C).

Original first-person lines for the justice beats: arrested,
got_away, lawyer_hired, court_day, verdict_guilty_fine,
verdict_guilty_prison, verdict_not_guilty, prison_year, paroled,
released, fine_paid, rehab_step, record_shadow. The tone contract
applies: consequence-led, non-glamorising, no how-to. The COMMAND
supplies the truth ({label}/{years}/{amount} are real case facts);
the line colours the beat. Bands teen..elder.
"""

BANDS = ("teen", "adult", "elder")

_TEXTS = {
    "arrested": [
        "The police came for me over {label} this year, and the walk "
        "to the car was the longest of my life.",
        "I was arrested over {label} this year. The handcuffs are "
        "colder than anyone tells you.",
        "This year, {label} stopped being an idea and became a case "
        "with my name on it.",
    ],
    "got_away": [
        "I got away with {label} this year, and the money felt "
        "heavier than it should.",
        "{label} went unpunished this year. The silence afterwards "
        "was not the same as innocence.",
        "I was not caught for {label}. I keep waiting for the "
        "relief to arrive; it has not.",
    ],
    "lawyer_hired": [
        "I hired a lawyer for {label} this year. Expensive, and "
        "worth every cent of the worry it removed.",
        "A defence lawyer now holds {label} in their folder. It is "
        "the first organised thing about this mess.",
        "This year I paid a professional to say the things I could "
        "not say about {label}.",
    ],
    "court_day": [
        "Court day for {label} arrived this year. The building was "
        "ordinary, which somehow made it worse.",
        "I stood in court over {label} this year and learned that "
        "justice moves at the speed of paperwork.",
        "The hearing for {label} came and went this year like a "
        "very slow, very public tide.",
    ],
    "verdict_guilty_fine": [
        "The verdict on {label} was guilty, with a fine of ${amount}. "
        "The number is pinned to the fridge like a lesson.",
        "I was found guilty over {label} and fined ${amount}. I am "
        "paying it in instalments and in full.",
        "Guilty on {label}, fined ${amount}. The ledger of bad "
        "decisions gained an official line this year.",
    ],
    "verdict_guilty_prison": [
        "The verdict on {label} was guilty: {years} year(s). The "
        "courtroom sound went out like a light.",
        "I was sentenced over {label} to {years} year(s) inside. "
        "Time now comes in two kinds: before and after.",
        "Guilty on {label}, {years} year(s). I am writing this from "
        "the first chapter of my sentence.",
    ],
    "verdict_not_guilty": [
        "The verdict on {label} came back not guilty. My knees "
        "forgave me on the courthouse steps.",
        "I walked free from {label} this year, acquitted. The "
        "relief is enormous and the year was not.",
        "Not guilty on {label}. The word took four seconds to say "
        "and a year to earn.",
    ],
    "prison_year": [
        "Another year inside for {label}. I counted it in library "
        "books and visitors' days.",
        "A year of my sentence passed this year. {label} gets "
        "older; so do I, faster.",
        "Inside, this year was {label} plus twelve months. The "
        "workshop helped. So did the letters.",
    ],
    "paroled": [
        "Parole came through this year. Freedom with conditions is "
        "still freedom, and I am holding it carefully.",
        "I was paroled this year. The gate opened a crack and I "
        "slipped through it with both hands visible.",
        "Parole this year: I sleep in my own bed and report to "
        "someone who believes I can do this.",
    ],
    "released": [
        "I was released this year after {label}. The world had "
        "kept moving; I am catching up one ordinary day at a time.",
        "Release day for {label} came this year. The gate opened "
        "and the street looked brand new.",
        "I finished my sentence this year and walked out carrying a "
        "plastic bag and a plan.",
    ],
    "fine_paid": [
        "I paid the fine on {label} this year. The receipt is "
        "boring, and I have never loved boring more.",
        "The last instalment on {label} went through this year. "
        "One official debt closed, others older and less official "
        "remain.",
        "This year I paid off the fine from {label} in full. "
        "Expensive tuition, that.",
    ],
    "rehab_step": [
        "I took another rehabilitation step this year. The record "
        "shrinks slower than the effort, but it shrinks.",
        "Another honest year logged against the record. I am "
        "building a mountain of uneventful days.",
        "This year added one more lawful line to my story. Repetition "
        "is the whole technique.",
    ],
    "record_shadow": [
        "The record surfaced again this year, in a form, in an "
        "interview, in a look. It is quieter than it was.",
        "My record cost me an opportunity this year and I took the "
        "loss standing. The shadow shortens a little each honest "
        "year.",
        "Another year of the record fading. It never fully leaves, "
        "but it stops being the loudest thing about me.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"jscl_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _justice_line. Caller formats
    {label}/{years}/{amount} from the real case record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown justice journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
