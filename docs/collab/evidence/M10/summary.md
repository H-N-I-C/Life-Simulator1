# M10 QA summary (Kimi D, 2026-11-22) — stage 2 first slice

Validator: `python3 tools/validate_m10_business.py` — selftest **9/9**;
main **exit 0** against C's landed `businesses/market/rentals.json`
(well-run-year rule, ordered bands, drift bounds, the 18+ fixed rule,
sector/kind FKs, a diversified instrument required). `m10_*` events
+ A's engine were PENDING at validation time and landed mid-run (one
creation-breaking event shape — `m10_mkt_first_investment` <2
choices — was caught and fixed by C within minutes, the standing
pattern).

Journeys: `tests/browser/m10_journeys.py` + `tools/m10_journeys.py`
per the frozen D contract and the 12 kickoff rulings (one business
per life; per-account leg pairs; 20% tax / 50% payout read-only;
finance < m10_pl < m5_events; 18+; twin-seed reproducibility).

## FINAL counts (all 9 Codex fixes landed, seeds 10101/10203/10309,
identical)
**7 PASS / 0 FAIL / 2 PENDING (C + A/C).**

PASS (all seeds): `state.business` projected; conservation; the
Assets section at 390+320; **the market loop: `invest {instrument_id,
amount}` charges exactly fee + units x the projected quote to the
dollar (e.g. 970 == 10 + 8x120; 982 == 10 + 12x81) and the portfolio
projects units/avg_cost/current_price/value**; the founding
household leg == advertised capital and the business entity's cash
== capital (the spec-match and business-cash halves of the founding
probe).

PASS (all seeds, new): **found_pair** — the founding PAIR posts
(household `m10:found` + business `m10:capital`), advertised ==
charged, the one-business rule enforced (A fixed the missing leg).
**pl_year** — business legs on the BUSINESS account, `last_year`
separates revenue/costs/profit (12647 / 1500 / 11147 on 10101),
household delta == household legs (per-account conservation, ruling
10). **zero_tax** — `tax_deferred` projected (0), balance never
below 0 across the $0 years. **buy_sell** — 962 == 10 + 7x136.

Codex standing probes: the $0 invest gate (broker fee + cash >= 0,
typed 409 BEFORE any leg) passes inside buy_sell; the
expenses-hit-only-the-business-account check passes inside pl_year.

PENDING (owner named): C — rent-out commands not landed (the
rent-services-the-mortgage + vacancy-stops probe is implemented and
discovers the command id at runtime); A/C — `write_will` refuses a
business bequest: "bequests can only name assets you own" — the will
asset space does not yet recognize business ids (the M8
forward-compat note); exact error quoted in journeys.json.

FAIL history (probe issues, fixed): the $0 bound; the spec-vs-row
mismatch (probe read another row's spec); the invest amount semantics
(an investment SUM with a 100 floor — units = amount // price).

## Next
C's command surface (found / hire / fire / sell / close / market
buy/sell / advertise / let / end) flips every PENDING above into a
real verdict; A's m10_pl phase step + tax deferral complete the
conservation/tax probes; twin-seed reproducibility gets its own
two-save runner pass once the market accessor lands.
