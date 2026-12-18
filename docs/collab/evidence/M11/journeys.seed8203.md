# M11 browser journeys (Kimi D QA, 2026-12-19, seed 8203)

Harness: tools/m11_journeys.py + tests/browser/m11_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m11_j1
- **PASS** `surface` — state.fame projected
- **PASS** `open_cadence` — opened chatterbox at 22 (parental_safety=False); 4 post(s), cap refused typed 409, zero money legs
- **PASS** `growth_decay` — followers 0 -> peak 128 -> 78 after a quiet year (decayed=True)

## m11_j2
- **PASS** `join_busk` — on the track: busking legal at 13 (small sums), the 18+ gig refuses typed 409 for a minor
- **PENDING** `the_break` — C: no play_gig specs at 19

## m11_j3
- **PENDING** `scandal_recovery` — C: no m11 scandal/sponsorship pending served in 14 years (content odds)
- **PASS** `no_inherit` — fame died with the life (parent reached 31 followers; the heir starts unfamous)

## m11_j4
- **PASS** `conservation` — delta 16943 == sum of 3 leg(s)
- **PASS** `ui_surface` — Fame screen opens; the chip follows the famous-only rule

## m11_j5
- **PASS** `careers_resign` — the music assignment is labelled (Bedroom Musician @ The music circuit) and careers_resign exits cleanly

## m11_j6
- **PASS** `the_break` — next_step open_mic_regular was ready; advance_track advertised and promoted to it

## m11_j7
- **PASS** `busk_cap` — 50 busking commands in one year paid 500 total (cap $500, 33 refused)

## m11_j8
- **FAIL** `scandal_years` — scandal measured ['active', 'faded', 'faded'] after 1/2 yearly advances (4 posts each year) — the duration tracks command revisions, not years

## m11_j9
- **PASS** `post_parity` — all 5 post specs disabled with a reason after 4 post(s); the year refused typed 409

## m11_j10
- **PASS** `gig_option_gate` — play_straight gated at serve time: your playing isn't ready for that gig yet

## m11_j11
- **PASS** `occupation_controls` — track controls live on Occupation at 390 and 320; the Fame screen keeps the summary + shortcut

Counts: {"PASS": 13, "PENDING": 2, "FAIL": 1}
