# Kimi A — M11 fix round 2 (Codex #3 residual: busking exhaustion parity)

Scope: Codex M11 re-review R1 left only #3 partially open: the $500/yr
payout cap worked, but exhausted `play_gig` commands and the event busk
op still succeeded as unpaid practice while `gig_eligibility` returned
unavailable. Claude ruled: **once `small_sums_remaining() == 0`,
busking is unavailable (no unpaid practice).** No commit. Edited only
A-owned files (`src/game/features/fame/{music,deals}.py`,
`tests/test_game_m11_fame.py`), A's status row and this report.
`src/menus/**` was not touched (C wires the specs).

## Changes

- `src/game/features/fame/deals.py`: added the single
  `SMALL_SUMS_EXHAUSTED_REASON` constant ("you've busked enough small
  change this year — next year brings a fresh cap"). `busk()` now
  raises `PermissionError(SMALL_SUMS_EXHAUSTED_REASON)` when no budget
  remains (over-cap requests within a partially spent year keep the
  existing "that's more than small-change busking this year" refusal).
- `src/game/features/fame/music.py`:
  - `play_gig` re-checks `person.age < 18 and small_sums_remaining(env)
    <= 0` inside, immediately after the min_age/skill gates and BEFORE
    any pay draw, `gigs_played` increment or ledger posting. It raises
    `PermissionError(SMALL_SUMS_EXHAUSTED_REASON)`, which both
    `cmd_play_gig` and the v3 event resolver translate into a typed
    `not_allowed` (409) refusal.
  - A final gig while budget remains still clamps its payout to the
    remainder (e.g. a $15+ draw with $10 left pays $10 and exhausts
    the year).
  - `gig_eligibility` returns the same `SMALL_SUMS_EXHAUSTED_REASON`
    constant, so the read-only query, the public command and the event
    applier agree verbatim.

## Tests (all in `tests/test_game_m11_fame.py`, seeds 7/4242/90210)

- `CodexM11Case.test_minor_gig_money_shares_the_busking_cap`: drives 50
  public `play_gig {gig_id: "busk_corner"}` attempts from age 13 with
  $1,000. Paid gigs stop at exactly $1,500 cash (unique positive
  `m11:minor_gig:` legs summing to $500); every later command fails
  with `GameError` code `not_allowed` / HTTP 409 and the exact
  `gig_eligibility` reason, leaving revision, cash and `gigs_played`
  unchanged. `busk()` raises the same reason; the next year's turn
  resets the budget and re-opens the gate.
- `CodexM11Case.test_event_busking_clamps_to_remaining_cap_and_keeps_walk_away`:
  a $10 remainder clamps the `m11_mus_busking_day` `play` payout to
  $10; a second busking event at 0 remaining refuses `play` through
  `resolve_choice` with `RuleError("not_allowed", <same reason>)` and
  no gig increment, while the free `walk_past` option stays enabled
  and costs $0.
- `MusicTrackCase.test_join_gig_advance_quit_through_real_careers`:
  the 16-year-old's second batch of 7 busking gigs now starts on a new
  turn year (hash seeds 0/42 had pushed 10 single-year gigs past $500,
  which is now correctly refused).

Negative check: removing only the exhaustion guard from `play_gig`
(restoring R1 unpaid practice) made
`test_minor_gig_money_shares_the_busking_cap` fail immediately with
`AssertionError: GameError not raised`; the fix was then restored.

## End-to-end state with C's landed spec wiring

C has since wired `engine.gig_eligibility` into `fame_specs` and the
v3 event `gig` op (`src/menus/rule_actions.py`). Live probe on seed 7:
27 paid `play_gig` commands bring cash from $1,000 to $1,500; command
28 refuses `not_allowed` with the shared reason; the advertised
`busk_corner` spec is `enabled: False` with that identical reason.

## Verification (`.venv/bin/python`, `TMPDIR=~/.lifesim-tmp`)

- PASS `tests/test_game_m11_fame.py tests/test_careers.py
  tests/test_rules_fame_actions.py` — **55 passed** under
  `PYTHONHASHSEED=0`, `1` and `42`.
- PASS `py_compile` on edited files; PASS `git diff --check`.
- Browser journey: PENDING (UI/browser verification belongs to B/D;
  the public command -> rules -> adapter -> save -> `get_state` route
  and the typed 409 refusal are exercised end-to-end above).

## Self-check (00-SELF-CHECK.md)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (removing the `play_gig` exhaustion guard reproduced unpaid practice and failed `GameError not raised`).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Refusal happens before the hash pay draw.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (Cash caps at exactly $500 earned; refused attempts post nothing and mutate nothing.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (Reuses `fame.busked_this_year` from R1; no schema change.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (`gig_eligibility`, the public command and the event op now share the exact predicate and reason string.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (`walk_past`, `quit_music`, `careers_resign` and `age_up` stay free and legal at $0 budget.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing.
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — A backend only.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
