# M8 browser journeys (Kimi D QA, 2026-11-22, seed 8309)

Harness: tools/m8_journeys.py + tests/browser/m8_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m8_j1
- **PASS** `surface` — state.legacy present (goals/achievements/heirlooms)
- **PASS** `adopt_duplicate` — adopted homeowner, duplicate refused typed 409 before mutation, abandon legal
- **PASS** `exclusive` — exclusive_with refused typed 409 (globetrotter after homeowner)

## m8_j2
- **PENDING** `acquire` — C: no heirloom-flagged possession rows in assets/possessions.json yet (ruling 11 additive rows; m8 acquire events also C)
- **SKIP** `inheritance` — no heirloom acquired (acquire step did not land)
- **SKIP** `second_succession` — no inherited heirloom (first succession did not land)

## m8_j3
- **PENDING** `will_cycle` — C: write_will not landed

## m8_j4
- **PASS** `records` — life_records survive succession (1 records), successor_id stamped
- **PASS** `tree` — tree invariants hold (2 nodes, 1 edges)

## m8_j5
- **PASS** `conservation` — delta 23879 == sum of 3 leg(s)
- **PASS** `migration` — pre-M8 save -> empty legacy envelopes, ageing legal

## m8_j6
- **PASS** `memory_cap` — family_memory slice 0 line(s) <= 3 with uncover_count
- **PASS** `ui_surface` — Legacy screen opens from the header menu at 390+320

Counts: {"PASS": 9, "PENDING": 2, "SKIP": 2}
