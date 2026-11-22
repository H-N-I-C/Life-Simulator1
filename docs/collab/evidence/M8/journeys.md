# M8 browser journeys (Kimi D QA, 2026-11-22, seed 8309)

Harness: tools/m8_journeys.py + tests/browser/m8_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m8_j1
- **PASS** `surface` — state.legacy present (goals/achievements/heirlooms)
- **PASS** `adopt_duplicate` — adopted homeowner, duplicate refused typed 409 before mutation, abandon legal
- **PASS** `exclusive` — exclusive_with refused typed 409 (globetrotter after homeowner)

## m8_j2
- **PASS** `acquire` — acquired Grandmother's watch (gen None): one purchase path, 300 == advertised
- **FAIL** `inheritance` — A: heirloom provenance missing on the envelope entity after inheritance (origin_life_id null)
- **SKIP** `second_succession` — no eligible successor

## m8_j3
- **PASS** `will_cycle` — will honoured: successor == willed heir; version 2 -> 3
- **SKIP** `will_override` — could not reach two eligible children (try_for_baby chain)

## m8_j4
- **PASS** `records` — life_records survive succession (1 records), successor_id stamped
- **PASS** `achievement_once` — achievements one-shot across the year (4 -> 5)
- **PASS** `record_figures` — record figures captured at death (money 299608, nw 300162)
- **PASS** `tree` — tree invariants hold (5 nodes, 5 edges)

## m8_j5
- **PASS** `conservation` — delta 21066 == sum of 3 leg(s)
- **PASS** `migration` — pre-M8 save -> empty goals/achievements/wills; heirlooms re-derive from surviving M5 possessions

## m8_j6
- **PASS** `memory_cap` — family_memory slice 0 line(s) <= 3 with uncover_count
- **PASS** `paid_once` — paid option charged exactly once for par_school_project (stable across undo/replay)
- **PASS** `ui_surface` — Legacy screen opens from the header menu at 390+320

Counts: {"PASS": 14, "FAIL": 1, "SKIP": 2}
