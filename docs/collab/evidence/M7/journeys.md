# M7 browser journeys (Kimi D QA, 2026-11-22, seed 7309)

Harness: tools/m7_journeys.py + tests/browser/m7_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m7_j1
- **PASS** `surface` — places/pets/licences all projected
- **PASS** `move_gate` — moved to old_town: one m7:move leg 2500 == advertised, job closed, residence updated
- **PASS** `undo_replay` — undo + reborn year + re-dispatched move replayed byte-identically
- **PASS** `ui_surface` — #v2PlacesMount + #v2LifeMount mounted at 390+320

## m7_j2
- **PASS** `adopt` — adopted rabbit (pet_1): fee 40 == advertised, lifespan [9, 9]
- **PASS** `care_legs` — exactly one care leg per year (2 years audited)
- **PASS** `pet_end` — pet pet_1 died within band [9, 9] (+3y bound); adopting again legal

## m7_j3
- **PASS** `gate_theory` — under-age 409 before mutation; theory leg once, 40 == advertised
- **PASS** `practical_full` — full licence issued (Australia) within 0 serving years

## m7_j4
- **PASS** `holiday` — holiday camping_weekend: one leg 260 == advertised, no trip state
- **PASS** `nightlife` — life started at 18 (minor gate not probed); adult visit one leg 0 == advertised

## m7_j5
- **PASS** `hardlock_sweep` — 6 pendings across 8 $0 years — every one resolved via an enabled free option (no hard-lock)

## m7_j6
- **PASS** `conservation` — delta 50881 == sum of 3 leg(s); undo replay byte-identical
- **PASS** `migration` — pre-M7 save -> residence defaults to harbour_city (creator country), no pets/licences/moves invented, ageing legal

## m7_j7
- **PASS** `ui_surface` — #v2PlacesMount + #v2LifeMount mounted at 390+320

Counts: {"PASS": 15}
