# M11 QA summary (Kimi D, 2026-11-22) — stage 2 first slice

Validator: `python3 tools/validate_m11_fame.py` — selftest **8/8**;
main **exit 0** (platforms/post-types/music-track/events all PENDING
at validation time; the careers specialist rows and m11 events land
mid-run and ride the same checks). Journeys:
`tests/browser/m11_journeys.py` + `tools/m11_journeys.py` per the
frozen D contract and the 11 kickoff rulings (13+ parental framing,
cadence cap, zero posting legs, organic growth + inactive decay,
18+ deals flat, one deal per sponsor, fame does not pass, the
famous-only chip, the read-only own-posts feed).

## Notes from the first runs
- A's engine landed mid-run: `state.fame` projects (accounts,
  total_followers, fame_level, reputation, scandals, deals_signed,
  posts_this_year, feed) — the surface probe PASSes.
- The projection's `accounts` is a LIST — the probes accept both
  list and map shapes (the M7/M8 lesson applied pre-emptively).
- C's mid-landing `fam_mus_busking_day` (`conditions.all: []`)
  broke game creation intermittently — the standing pattern, fixed
  by C within minutes; the sweep re-ran behind a settle delay.

## FINAL counts (seeds 11101/11203/11309, identical)
**3 PASS / 2 PENDING (C) / 1 SKIP / 0 FAIL.**

PASS (all seeds): `state.fame` projected (A's engine live);
conservation (delta == signed leg sum); **B's Fame screen opens from
the header menu at 390 AND 320 with the famous-only chip rule**
(ruling 6 — no chip while unfamous).

PENDING (owner C): the `open_account`/`post` specs (13+ surface) and
the deal commands are not landed yet — the cadence/parental-safety
probe and the 18+/one-deal probe are implemented and skip-wait
honestly; `growth_decay` SKIP-waits behind the account surface.

FAIL history (probe issues, fixed): the account-list shape (A's
`accounts` is a list — both shapes accepted); the menu probe matched
M8's "Family tree" on /fame/ (word-boundary regex now, and the chip
JS is exception-safe).
