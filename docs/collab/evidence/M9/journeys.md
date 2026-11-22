# M9 browser journeys (Kimi D QA, 2026-11-22, seed 9309)

Harness: tools/m9_journeys.py + tests/browser/m9_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m9_j1
- **PASS** `surface` — state.justice projected
- **PASS** `commit_custody` — caught: case opened synchronously (ruling 8), action surface changed 61->59
- **PASS** `court` — court phase reached (phases ['reported', 'reported', 'charged', 'charged', 'charged', 'court'])
- **PASS** `no_move_charged` — move refused typed 409 while charged (you cannot move while facing charges or serving a sentence; specs disabled with reason)
- **PASS** `to_sentence` — serving a sentence after 0 commits and 2 served years
- **PASS** `prison_year` — 2 prison year(s) served via the normal Age button; no wages while in custody; free options; no hard-lock
- **SKIP** `activity_stats` — not serving (the arc did not land)
- **SKIP** `serving_legal` — not serving (the arc did not land)
- **PASS** `release_record` — released: serving cleared, surface restored, record projects

## m9_j3
- **PASS** `hardlock_sweep` — 7 pendings across 7 $0 years — all resolved via free options
- **PASS** `juvenile` — minor: no crime tiles, adult crime refused typed 409 (rulings 7/12)
- **SKIP** `record_careers` — no conviction on record (the arc did not land)
- **SKIP** `pay_fine_once` — no fine owed (nothing to pay)

## m9_j4
- **PASS** `conservation` — delta 40021 == sum of 3 leg(s)
- **PASS** `ui_surface` — Justice screen opens from the header menu at 390+320

Counts: {"PASS": 11, "SKIP": 4}
