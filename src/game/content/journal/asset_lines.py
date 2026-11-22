"""M5 asset-beat journal flavour pools (Kimi C).

Original first-person lines for the money actions C's rule_actions
journal on completion (rented/bought/sold home, loan taken/repaid,
car bought/sold/insured, possession bought/sold). Same entry shape as
the other pools (id/band/text) for the frozen pick_year_line via its
`pool=` argument, drawn on the cosmetic stream by rule_actions'
`_asset_line` helper.

Texts are original and never assert unrecorded facts — the COMMAND
supplies the truth (label/amount are real state formatted by the
caller); the line only colours the beat. Asset beats serve
child..elder (possessions are pocket-money legal for any age).
"""

BANDS = ("child", "teen", "adult", "elder")

_TEXTS = {
    "rented_home": [
        "I signed the lease on {label} and carried my whole life "
        "over in boxes.",
        "The keys to {label} were cold and new in my hand, and the "
        "place was finally mine to make a mess of.",
        "I moved into {label} this year. My name on the lease felt "
        "like a small coronation.",
    ],
    "bought_home": [
        "I bought {label} — my name on the deed, my debt to the bank, "
        "my very own front door.",
        "After all the paperwork, {label} was mine. I walked around "
        "it twice just because I could.",
        "This year I became a homeowner: {label}, one oversized "
        "mortgage, and zero regrets so far.",
    ],
    "sold_home": [
        "I sold {label} for ${amount} and handed over the keys with "
        "only a small lump in my throat.",
        "The sale of {label} went through for ${amount}. Empty rooms, "
        "full bank balance.",
        "Saying goodbye to {label} was easier with ${amount} landing "
        "in my account.",
    ],
    "took_loan": [
        "I signed for a {label} of ${amount}. The money helped "
        "immediately; the fine print waits.",
        "A {label} for ${amount} hit my account this year. I have a "
        "plan, and the plan has a schedule.",
        "I borrowed ${amount} on a {label}. Useful money, solemn "
        "signature.",
    ],
    "repaid_loan": [
        "I paid ${amount} off my {label}, and the number on the "
        "statement finally moved the right way.",
        "Another ${amount} gone to the {label}. Each repayment feels "
        "like buying back a slice of my future.",
        "I chipped ${amount} off the {label} balance this year. Slow, "
        "unglamorous, real progress.",
    ],
    "bought_car": [
        "I bought {label} for ${amount}. It is not glamorous, but it "
        "is mine and it starts.",
        "{label} joined my life this year for ${amount}. I have "
        "already named it something ridiculous.",
        "I handed over ${amount} for {label} and drove home the long "
        "way on purpose.",
    ],
    "sold_car": [
        "I sold {label} for ${amount} and watched it leave with the "
        "new owner's grin.",
        "{label} went for ${amount}. I kept the good road-trip "
        "stories for free.",
        "Parting with {label} brought in ${amount} and freed up a "
        "very satisfying parking space.",
    ],
    "insured_car": [
        "I insured {label} this year. Boring paperwork, enormous "
        "peace of mind.",
        "{label} got its policy, and I stopped holding my breath "
        "every time I parked.",
        "One signature later and {label} was covered. Cheap sleep, "
        "that insurance.",
    ],
    "bought_possession": [
        "I bought {label} for ${amount}, a small luxury that paid me "
        "back in daily use.",
        "{label} came home with me for ${amount}. Sometimes joy has "
        "a receipt.",
        "I treated myself to {label} for ${amount}. No regrets, only "
        "the faintest dent in the savings.",
    ],
    "sold_possession": [
        "I sold {label} for ${amount}. One less thing to dust, one "
        "more thing in the wallet.",
        "{label} found a new owner and left me ${amount} richer in "
        "the exchange.",
        "Turning {label} into ${amount} felt like alchemy with a "
        "listing fee.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"asln_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _asset_line: situation one of
    rented_home, bought_home, sold_home, took_loan, repaid_loan,
    bought_car, sold_car, insured_car, bought_possession,
    sold_possession. Returns the (id/band/text) pool for
    pick_year_line's `pool=` argument; the caller formats {label}
    and {amount} from real state."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown asset journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
