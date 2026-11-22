"""M11 fame journal flavour pools (Kimi C).

Original first-person lines for the fame beats: opened_account,
first_post, posted, audience_milestone, sponsor_win, sponsor_regret,
scandal_blowback, apology, recovery, gig_good, gig_bad, tour_grind.
The facts come from A's fame envelope and the ledger (the line
colours the beat and never claims a figure the record does not
carry). Adult/elder bands.
"""

BANDS = ("adult", "elder")

_TEXTS = {
    "opened_account": [
        "I opened an account on {label} this year and typed my name "
        "into the little box like it was a door.",
        "This year I joined {label}, where a stranger can know my "
        "face before I know theirs.",
        "I made a {label} account and posted nothing for a week, "
        "just listening at the wall.",
    ],
    "first_post": [
        "I made my first post on {label} and checked the numbers "
        "more often than I will ever admit.",
        "My first post on {label} went up quietly. The internet "
        "did not notice, which was somehow both relief and itch.",
    ],
    "posted": [
        "I posted on {label} again this year, feeding the little "
        "audience that keeps growing hungrier.",
        "Another year, another careful handful of posts on {label}."
        " Attention is a garden that wilts the day you stop.",
    ],
    "audience_milestone": [
        "My {label} audience passed a number this year that would "
        "have sounded like a joke five years ago.",
        "Somewhere this year the counter on {label} rolled over "
        "into a crowd. I took a screenshot like a tourist.",
    ],
    "sponsor_win": [
        "I signed with {label} this year. The money was real, and "
        "so was the small print I actually read this time.",
        "{label} put my face on their product this year. Seeing "
        "it on a shelf felt like meeting myself at work.",
    ],
    "sponsor_regret": [
        "The {label} deal taught me its price this year — the "
        "money was quick and the obligations were not.",
        "I honoured every word of the {label} contract and counted "
        "the days. Some money you earn twice.",
    ],
    "scandal_blowback": [
        "The story about me ran faster than any true one this "
        "year, and I watched it from my own doorstep.",
        "This year I learned how loud it gets when the crowd "
        "turns. I kept my name and waited for the noise to spend "
        "itself.",
    ],
    "apology": [
        "I said sorry in plain words this year, no lawyer's "
        "shape on them. It cost less than the silence was "
        "charging.",
        "My apology went up this year and sat there being honest "
        "in public, which is the hardest kind of sitting.",
    ],
    "recovery": [
        "The audience came back slower than it left, which is how "
        "you can tell the ones who stayed meant it.",
        "This year the comments turned kind again, cautiously, "
        "like a cat re-entering a room.",
    ],
    "gig_good": [
        "I played {label} this year and the room sang the last "
        "chorus back at me. That sound is the whole wage, "
        "whatever the envelope says.",
        "The {label} set went better than my nerves had any "
        "right to expect. I floated home slightly flat on every "
        "third note.",
    ],
    "gig_bad": [
        "I played {label} this year to a room of five, two of "
        "them staff. I played every note anyway, and the five "
        "clapped like fifty.",
        "The {label} gig was a lesson in humility with a sound "
        "system. I finished the set and bought myself chips.",
    ],
    "tour_grind": [
        "Another year of vans, maps and bad coffee for the sake "
        "of two loud hours a night. I would not swap it, but my "
        "back files objections.",
        "The road kept me this year — same songs, new ceilings. "
        "Fame, it turns out, is mostly folding seats.",
    ],
    "track_joined": [
        "This year I stopped calling the music a hobby and started "
        "calling it {label}, mostly so I would show up on time.",
        "I joined the long ladder as {label} this year. The first "
        "rung is a floor, but it is my floor.",
    ],
    "track_quit": [
        "I stepped off the music track this year and closed the "
        "case on the songs. They keep fine in the dark.",
        "Leaving {label} behind was quieter than joining ever was. "
        "The silence afterwards is mine again.",
    ],
    "manager_hired": [
        "I signed a manager this year — someone to say no so I can "
        "keep saying yes to the songs.",
        "A manager now answers the shiny envelopes for me. The fee "
        "stung once; the Sundays it bought keep paying.",
    ],
    "manager_fired": [
        "I ended the management agreement this year and took my "
        "envelopes back unopened. No hard feelings; fewer hands.",
        "Firing my manager was a contract conversation and a "
        "relief in that order. The songs sound the same, which "
        "told me plenty.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": "fmln_%s_%s_%d" % (prefix, band, i),
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _fame_line. Caller formats
    {label} from the real record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown fame journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
