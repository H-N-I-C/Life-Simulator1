"""M10 business journal flavour pools (Kimi C).

Original first-person lines for the business beats: started,
lean_year, good_year, sold, folded, hired, staff_left, invested,
divested, tenant_moved_in, tenant_moved_out, market_year. The facts
come from the real ledger and A's P&L (the line colours the beat and
never claims a figure the ledger does not carry). Adult/elder bands.
"""

BANDS = ("adult", "elder")

_TEXTS = {
    "started": [
        "I signed the papers and started {label} this year. The "
        "lease smell is still in my coat.",
        "This year I became the owner of {label}, which mostly "
        "means I now worry professionally.",
        "{label} opened its doors this year, and I stood outside "
        "for a minute pretending to be a passerby.",
    ],
    "lean_year": [
        "{label} had a lean year, and I learned the price of "
        "everything I used to ignore.",
        "This year {label} taught me arithmetic with the hard "
        "sums included.",
        "A thin year for {label}: the doors stayed open, the "
        " margins stayed closed.",
    ],
    "good_year": [
        "{label} had a genuinely good year, the kind I will "
        "quietly measure all others against.",
        "This year {label} paid me back a little of what I put "
        "in, in money and in proof.",
        "A good year for {label}. I slept well exactly twice, "
        "but they were excellent sleeps.",
    ],
    "sold": [
        "I sold {label} this year and shook the buyer's hand "
        "with both of mine.",
        "Selling {label} felt like posting a letter I had "
        "written for years. Sealed, delivered, slightly mourned.",
        "This year {label} became someone else's worry, at a "
        "price that made the worry transfer fair.",
    ],
    "folded": [
        "I folded {label} this year before it folded me. Some "
        "doors you close yourself.",
        "{label} ended this year, properly, with no debt and no "
        "delusions. That is not nothing.",
        "Closing {label} was the least glamorous and most "
        "responsible thing I did all year.",
    ],
    "hired": [
        "I hired {label} this year, and the roster gained a "
        "pulse.",
        "{label} joined the payroll this year, which is the "
        "closest thing to adopting an adult.",
        "This year {label} started working for me, or as the "
        "first week taught us, with me.",
    ],
    "staff_left": [
        "{label} moved on this year, and the rota has a "
        "{label}-shaped gap in it.",
        "Saying goodbye to {label} cost me a trained pair of "
        "hands and a favourite laugh.",
        "{label} left for a better offer this year. I signed "
        "the reference and meant every word, mostly.",
    ],
    "invested": [
        "I put money into {label} this year and immediately "
        "stopped checking it daily, which is the entire skill.",
        "This year's investment in {label} is small, boring, "
        "and exactly right.",
        "I bought into {label} with money I did not need and "
        "patience I am still hiring.",
    ],
    "divested": [
        "I sold my stake in {label} this year at a price that "
        "made the paperwork feel worthwhile.",
        "Cashing out of {label} this year turned years of small "
        "numbers into one decent one.",
        "I parted ways with {label} this year. The market and "
        "I remain polite acquaintances.",
    ],
    "tenant_moved_in": [
        "{label} moved into my rental this year with two boxes "
        "and a plant.",
        "A new tenant, {label}, and the rental smells of fresh "
        "paint and possibility again.",
        "{label} took the keys this year. May the boiler "
        "behave; may the rent be prompt.",
    ],
    "tenant_moved_out": [
        "{label} moved out this year leaving the place cleaner "
        "than the inventory photograph.",
        "The tenant's boxes left this year, and the rental went "
        "back to being an equation.",
        "{label} handed back the keys with a card. Good "
        "tenants ruin the average.",
    ],
    "market_year": [
        "The market did what markets do this year, and my "
        "statement and I observed it from a safe emotional "
        "distance.",
        "Another year of owning small pieces of everything and "
        "checking them rarely. The strategy is the not-checking.",
        "This year the numbers wiggled, as numbers will, and I "
        "kept my hands in my pockets.",
    ],
}


def _build(texts, prefix):
    out = []
    for i, text in enumerate(texts):
        for band in BANDS:
            out.append({"id": f"bzln_{prefix}_{band}_{i}",
                        "band": band, "text": text})
    return out


POOLS = {name: _build(texts, name) for name, texts in _TEXTS.items()}


def lines_for(situation):
    """Beat pool for rule_actions' _business_line. Caller formats
    {label} from the real record."""
    pool = POOLS.get(situation)
    if pool is None:
        raise KeyError("unknown business journal situation: %r"
                       % (situation,))
    return pool


def situations():
    return tuple(_TEXTS)
