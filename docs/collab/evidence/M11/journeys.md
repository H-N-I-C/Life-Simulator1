# M11 browser journeys (Kimi D QA, 2026-11-22, seed 11101)

Harness: tools/m11_journeys.py + tests/browser/m11_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen §2; envelopes and phase order per A + kickoff rulings; hosts per B.

## m11_j1
- **PASS** `surface` — state.fame projected
- **PASS** `open_cadence` — opened chatterbox at 22 (parental_safety=False); 4 post(s), cap refused typed 409, zero money legs
- **PASS** `growth_decay` — followers 0 -> peak 56 -> 39 after a quiet year (decayed=True)

## m11_j2
- **PASS** `join_busk` — on the track: busking legal at 13 (small sums), the 18+ gig refuses typed 409 for a minor
- **PENDING** `the_break` — C: no play_gig specs at 19

## m11_j3
- **PENDING** `scandal_recovery` — C: no m11 scandal/sponsorship pending served in 14 years (content odds)
- **PASS** `no_inherit` — fame died with the life (parent reached 20 followers; the heir starts unfamous)

## m11_j4
- **PASS** `conservation` — delta 22852 == sum of 3 leg(s)
- **PASS** `ui_surface` — Fame screen opens; the chip follows the famous-only rule

Counts: {"PASS": 7, "PENDING": 2}
