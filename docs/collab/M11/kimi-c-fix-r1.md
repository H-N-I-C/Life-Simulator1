# Kimi C — M11 fix round 1 (Codex finding #2)

Scope: Codex M11 review finding #2 ONLY (reachable music promotion flow).
Findings #5/#6 intentionally deferred until A's eligibility queries.
No commit. Edited only C-owned files: `src/menus/rule_actions.py`,
`tests/test_rules_fame_actions.py`, plus C's status row and this report.

## Changes
- `ACTION_IDS` and `_FAME_SELF_ACTIONS` now admit/dispatch `advance_track`.
- `cmd_advance_track` (`src/menus/rule_actions.py`): validates env context,
  requires an active track and `engine.next_step_ready(env, p)` (typed
  `not_allowed` RuleError otherwise), then calls A's `engine.advance_track`
  seam and journals the new role.
- `fame_specs` (`on_track` branch): advertises `advance_track` (next role's
  label/id) whenever the track has a next level, with `enabled` equal to
  `engine.next_step_ready(env, p)` — the exact check behind
  `state.fame.music.next_step.ready` (instrument skill + gigs_played +
  followers + min_age). Disabled specs carry an honest reason; top level
  omits the spec (next_step is None).
- Break route (`resolve_choice`, `_fame_op` op `gig`): after A's `play_gig`
  and `_music_practice_gain`, if `engine.next_step_ready(env, player)` is
  true it calls `engine.advance_track(env, player)` (Amendment 1 + Amendment 4
  gate-before-advance). This makes `m11_mus_showcase` `play_straight` promote
  the real M3 assignment instead of only paying the festival gig.

## Verification
- PASS `python3 -m unittest tests.test_rules_fame_actions tests.test_game_m11_fame tests.test_fame_content` — 48 tests OK.
  - New `test_advance_track_ready_after_13_busk_gigs`: Codex repro through
    real `GameService.command` (join bedroom_musician -> 13 busk_corner gigs).
    Verifies spec disabled + command `not_allowed` before ready, then
    `next_step.ready == True`, spec enabled with `reason: None`, command
    `advance_track {}` succeeds, `state.fame.music.role_id` and A's active
    careers assignment become `open_mic_regular`, and the spec disables again.
  - New `test_advance_track_requires_track`: typed `not_allowed` and no
    advertised spec off-track.
  - New `test_showcase_break_advances_assignment`: real EventEngine serve of
    `m11_mus_showcase` with skill/follower/reputation/gig fixture ->
    `play_straight` enabled, resolve pays and increments gigs 50 -> 51 AND
    advances role `bedroom_musician` -> `open_mic_regular`.
- PASS `tests.test_rules_fame_actions` under PYTHONHASHSEED 0, 1, 42 (17 tests each).
- PASS `git diff --check`.
- FAIL (pre-existing, unrelated): `tests.test_rules_v3_dispatch` has 2 failures
  in `E6SharedConditionPathTests.test_drama_engine_conditions_gate_eligibility`
  and `V3ConditionTests.test_knowledge_leaves` (drama / reputation-knowledge
  leaves; untouched by this change).
- Browser journey: PENDING (B owns the music controls placement per #7;
  server `command` -> `get_state` route verified end-to-end).

## Self-check (00-SELF-CHECK.md)
- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (pre-fix `advance_track` had no ACTION_IDS entry/handler -> GameError unknown action and no spec; showcase resolve never called advance_track so role stayed bedroom_musician — both asserted directly in the new tests).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use.
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (No new money legs; promotion salary rides A's `_assign`.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (No new envelope fields; reuses A's `fame.music`.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford.
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (Showcase `overdo` untouched; `quit_music` free exit unchanged.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing.
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — C backend only.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
