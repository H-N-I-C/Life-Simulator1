# Kimi C — M11 fix round 2 (#3 remainder, #5, #6)

Scope: Claude's round-2 task — (a) Codex #3 exhaustion parity on the busk spec and
`m11_mus_busking_day`, (b) #5 exhausted posting specs, (c) #6 music event gig
options. All use A's `fame.gig_eligibility()` and `fame.small_sums_remaining()`
seams. No commit. Edited C-owned files: `src/menus/rule_actions.py`,
`src/game/events.py`, `tests/test_rules_fame_actions.py`, plus C's status row and
this report. No catalogue or event JSON changes were needed.

## Changes
- **(a) #3 cap exhaustion parity** (`src/menus/rule_actions.py`,
  `src/game/events.py`): `play_gig` specs now call
  `engine.gig_eligibility(env, p, gig_id)` (fallback to `_music_gate` only if
  absent), so an exhausted minor small-sums budget disables `busk_corner` with
  A's exact `SMALL_SUMS_EXHAUSTED_REASON` (backed by `small_sums_remaining`).
  In `EventEngine.instantiate3`, every choice whose materialised `_fame_op` is a
  `gig` is gated at serve time through `fame_mod.gig_eligibility` — an
  ineligible gig disables the option with A's reason without touching free
  alternatives. `m11_mus_busking_day`'s `walk_past` stays enabled. Dispatch also
  agrees: A's concurrent round-2 update to `music.play_gig` raises the same
  `SMALL_SUMS_EXHAUSTED_REASON` (PermissionError -> typed `not_allowed`
  RuleError in `cmd_play_gig`), which is what Claude's R2 ruling and A's
  `gig_eligibility` docstring specify ("Claude R2 ruling: no unpaid practice").
- **(b) #5 posting cadence parity** (`fame_specs`): for opened platforms, counts
  `env["fame"]["year_posts"][turn_id][platform_id]` against
  `engine.POSTS_PER_PLATFORM_PER_YEAR` (the exact counter and constant A's
  `accounts.post` checks under the same `_turn` key). At the cap all of that
  platform's post specs emit `enabled: False` with A's exact refusal text
  (`you've posted enough this year — audiences need space`), and revert to
  enabled when the turn rolls over.
- **(c) #6 event gig eligibility + recheck**:
  - Serve time (the same `instantiate3` hook above): `m11_mus_showcase`
    `play_straight` (festival_stage, skill 60) and `m11_mus_open_mic` `play`
    (open_mic_night, skill 15) now disable with `gig_eligibility`'s reason when
    instrument skill is short; free alternatives (`overdo`, `watch`) stay
    enabled. Resolves #6 as well as (a).
  - Resolve time (`resolve_choice`, `_fame_op` op `gig` in
    `src/menus/rule_actions.py`): re-checks `engine.gig_eligibility` right
    before `engine.play_gig` and raises typed `not_allowed` with A's reason, so
    a stale/stored enabled option cannot play a gig the player no longer
    qualifies for.

## Verification
- PASS `python3 -m unittest tests.test_rules_fame_actions tests.test_game_m11_fame tests.test_fame_content tests.test_rules_v3_loader tests.test_rules_event_loader` — **83 tests OK**.
  - `test_busk_cap_exhaustion_disables_spec_event_and_command`: age 15 with
    `small_sums_remaining == 0`; asserts `busk_corner` spec disabled with
    `SMALL_SUMS_EXHAUSTED_REASON`, busking-day `play` disabled with same reason
    and `walk_past` enabled, public `play_gig` refuses `not_allowed` with exact
    reason, and `resolve_choice` on the play option raises `not_allowed`.
    (Without the fix: spec and option were both `enabled: True, reason: None`.)
  - `test_post_specs_track_yearly_cadence_cap`: 4 real `post` commands disable
    every chatterbox post spec with the cap reason and a 5th command refuses
    `not_allowed`; then a real `age_up` + public `resolve_decision` drain loop
    through the turn rollover restores enabled specs with `reason: None`.
    (Without the fix: post specs were hard-coded `enabled: True` after 4 posts.)
  - `test_music_event_options_gate_and_recheck_gig_eligibility`: Codex #6
    fixture (followers 1000, reputation 60, baseline instrument) disables
    showcase `play_straight` with a reason and keeps `overdo` enabled; low-skill
    16-year-old fixture disables open-mic `play` with A's exact
    `gig_eligibility` reason and keeps `watch` enabled; and an option served
    enabled after high-skill training refuses at `resolve_choice` (`not_allowed`)
    after the skill is removed. (Without the fix: serve-time options were
    enabled and the recheck did not exist.)
- PASS `tests.test_rules_fame_actions` (20 tests) under `PYTHONHASHSEED` 0, 1, 42.
- PASS `git diff --check`.
- WARN (unrelated, outside C scope): `tests.test_rules_v3_dispatch` reports 2
  failures in `E6SharedConditionPathTests.test_drama_engine_conditions_gate_eligibility`
  and `V3ConditionTests.test_knowledge_leaves` — drama / reputation-knowledge
  leaves in A's area (present before this round's edits as well).
- Browser journey: PENDING — server-side serve/resolve/command routes verified
  through real GameService/EventEngine; B's UI renders disabled options from
  the same `enabled`/`reason` fields (per #7's landed Occupation tiles).

## Self-check (00-SELF-CHECK.md)
- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (pre-fix enabled/reason values asserted opposite; see per-test notes above).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Gate reads are pure; no RNG added.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (Exhausted busking now cannot reach the money path at all.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (Reads existing `year_posts` / `busked_this_year` keys; no schema change.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (Spec, event option, recheck and A's `play_gig`/`post` dispatch all share A's gates/reasons.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. (`option.enabled` is checked by `resolve_choice` and the gig `gig_eligibility` recheck plus A's `play_gig` re-check inside dispatch.)
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (`walk_past`, `overdo`, `watch` verified enabled when gig options are disabled.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. (`src/game/events.py` loader/instantiate3 is C-owned per the 2026-11-16 rebalance.)
- [x] No probability or balance changes beyond the agreed bug fixes. (No catalogue numbers touched.)
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — C backend rules/specs only.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place. (Cap and skill states set deterministically; earlier #2 advance tests still pass in the same file.)
