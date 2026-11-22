# M10 browser journeys (Kimi D QA, 2026-11-22, seed 10309)

Harness: tools/m10_journeys.py + tests/browser/m10_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m10_j1
- **PASS** `surface` — state.business projected (businesses/portfolio/market)
- **PASS** `found_pair` — started online_craft_store: leg pair == advertised 3000, one-business rule enforced
- **PASS** `pl_year` — P&L year: business legs on the business account, last_year {'revenue': 28824, 'costs': 1500, 'profit': 27324}, household delta 37047

## m10_j2
- **PASS** `buy_sell` — invested 1000 in broad_index_fund: charged 913 == fee 10 + 7x129; portfolio projects the holding

## m10_j3
- **PASS** `zero_tax` — $0 years served: balance never below 0, tax_deferred=0, delta == legs

## m10_j4
- **PASS** `conservation` — delta 24917 == sum of 3 leg(s)
- **PASS** `ui_surface` — Business & investing section on Assets at 390+320

## m10_j5
- **PENDING** `rentals` — C: rent-out command id not discoverable

## m10_j6
- **PENDING** `business_bequest` — C: write_will bequest dialect for businesses not accepted: invalid_input bequests can only name assets you own

Counts: {"PASS": 7, "PENDING": 2}
