"""M6 project-beat journal flavour pools (Kimi C).

Original first-person lines for the project situations rule_actions
journals: started, progress_year, completed, abandoned, restarted,
overcommit_year, consequence_landed. Same entry shape as the other
pools (id/band/text) for the frozen pick_year_line via its `pool=`
argument, drawn on the cosmetic stream by rule_actions'
`_project_line` helper.

Texts are original and never assert unrecorded facts — the COMMAND
supplies the truth ({label} is the real project label); the line only
colours the beat. Projects start at age 6, so bands are child..elder
(no baby/toddler lines). overcommit_year carries no figures (A's
engine journals the actual deltas; this pool is flavour beside them).
"""

BANDS = ("child", "teen", "adult", "elder")

_TEXTS = {
    "started": [
        "I began {label} this year, full of the particular hope that "
        "only a fresh start supplies.",
        "{label} started today with the first real session, clumsy "
        "and completely mine.",
        "This year I finally began {label}, and the planning alone "
        "felt like progress.",
    ],
    "progress_year": [
        "{label} kept inching forward this year, slower than I "
        "bragged about, faster than I feared.",
        "Another year of {label}: small gains, sore patience, real "
        "progress if I am honest.",
        "I put the hours into {label} this year and it quietly put "
        "something back into me.",
    ],
    "completed": [
        "I finished {label}. After all those hours, the done-ness "
        "felt almost too quiet, so I celebrated loudly.",
        "{label}: complete. I keep checking it the way you check a "
        "pocket for a new key.",
        "This year I completed {label}, and the thing I made is now "
        "just... a thing I can do.",
    ],
    "abandoned": [
        "I let {label} go this year. The hours I put in are not "
        "wasted; they are just parked.",
        "{label} ended not with a finish but with a shrug and some "
        "saved progress, and that is allowed.",
        "I stopped {label}. Some doors stay open a crack, and this "
        "one kept my place marked.",
    ],
    "restarted": [
        "I picked {label} back up and my old progress was still "
        "there, patient as a bookmark.",
        "Returning to {label} felt less like starting over and more "
        "like answering a letter I never sent.",
        "I restarted {label} this year; the break had done the "
        "project good, and me too.",
    ],
    "overcommit_year": [
        "I pushed too hard this year — too many hours, not enough "
        "rest — and my body filed a complaint.",
        "Running past my limits week after week caught up with me "
        "this year, as it was always going to.",
        "The overcommitted version of my schedule finally sent me "
        "the bill this year: tired, wired, and slower.",
    ],
    "consequence_landed": [
        "Something I chose years ago finally knocked on the door "
        "this year, and I knew exactly what it was.",
        "An old decision came due this year, right on time, and I "
        "answered for it.",
        "The past kept its appointment this year: a choice I made "
        "long ago finally arrived.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"prjl_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _project_line: situation one of
    started, progress_year, completed, abandoned, restarted,
    overcommit_year, consequence_landed. Returns the (id/band/text)
    pool for pick_year_line's `pool=` argument; the caller formats
    {label} from the real project label."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown project journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
