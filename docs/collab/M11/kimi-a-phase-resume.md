# Kimi A — M11 phase post-hook resume fix (D's m11_j8 finding)

Scope: D's `docs/collab/M11/kimi-d-r1.md` finding on Codex #4 — when an
earlier post-phase hook in `m7_events` (legacy/justice) interrupts the
year with a pending decision, the turn must resume the REMAINING
post-phase hooks (including the M11 fame growth/scandal seam) in the
SAME year after the resolve, rather than marking `m7_events` done and
skipping them for the year. General fix in `src/game/coordinator.py`,
not fame-specific. No commit.

## Root cause

- `run_turn` executed the `m7_events` post-hooks (M8 legacy → M9
  justice → M11 fame) as one uninterruptible inline block after the
  phase body, then folded the body's `continuation` (`family_events`)
  via `rule_adapter.apply_cursor_update`.
- If a hook interrupted the year with a pending, the old code either
  advanced the cursor to the next phase and marked `done["m7_events"]
  = True` (skipping any unrun tail of the phase on resume), or — when
  the phase body itself had no pending — `apply_cursor_update`
  overwrote the hook's pending with the body's `"pending_decision":
  None`. There was no persisted record of which post-phase hooks had
  already run, so resuming mid-chain either skipped the tail or would
  have had to re-run the phase body and earlier hooks.

## Changes (`src/game/coordinator.py`)

- Added a general ordered post-phase hook registry `_PHASE_HOOKS` and
  `_run_phase_hooks(env, service, rng, phase_id, state)`. `m7_events`
  registers its existing three hooks in frozen order (`legacy`,
  `justice`, `fame`); no phase reorder and no new phase.
- The persisted turn now tracks `env["turn"]["phase_hooks"][phase_id]
  = {"body": bool, "done": [hook names], "continuation": ...}`:
  - Once the phase body has run, `body=True` and its continuation are
    recorded. A resume pass skips the body entirely — it never runs
    twice — and runs only the hooks not yet in `done`.
  - When the phase body itself returns a pending (the common case),
    the hooks still run in the same pass before the pending is stored
    (`stop_on_pending=False`), preserving the historical journal order
    and year-RNG draw sequence.
  - When a hook opens a pending (`env["pending"]`) and the body did
    not (`stop_on_pending=True`), `_run_phase_hooks` stops after that
    hook. `run_turn` keeps the cursor on `m7_events`, leaves
    `done["m7_events"]` unset, assigns the pending decision id, and
    returns without calling `apply_cursor_update` (so the hook's
    pending is never cleared by the body's `None`). After the player
    resolves the choice — including across a fresh-service reload —
    `run_turn` re-enters `m7_events`, runs the remaining hooks once,
    cleans up `turn["phase_hooks"]`, and continues to `family_events`.
  - `_keep_phase` re-runs (queued occurrences) clear the phase's hook
    state so the phase body and hooks restart cleanly together; normal
    phase completion also removes the temporary `phase_hooks` entry.

## Regression test (`tests/test_game_phase_resume.py`)

`PhaseHookResumeCase.test_interrupted_m7_hook_resumes_remaining_hooks_same_year`
(seeds 7/4242/90210):
- Real `GameService` life aged into the `25 → 26` advance, with an
  account and a scandal backdated (`age_at_start = 22`) so THIS year's
  real `fame_growth` hook must fade the scandal if it runs on time.
- Spies at the real domain boundaries (`justice_sentence.annual_hook`,
  `fame_growth.annual_hook`) wrap the real legacy/justice/fame hooks;
  the justice hook opens a real `m11_mus_busking_day` v3 pending after
  running. The `m7_events` body is wrapped with a deterministic
  pass-through so the justice hook is unambiguously the interrupter.
- Drains any earlier organic pendings (e.g. `m5_events`), then asserts:
  the turn pauses on the justice interruption; the fame hook has NOT
  run yet; `cursor.phase_id == "m7_events"`; `m7_events` is NOT marked
  done; and `phase_hooks["m7_events"]` records `body=True` with
  `done == ["legacy", "justice"]` while the scandal is still active.
- Reloads a FRESH `GameService(svc.save_dir)`, resolves `walk_past`
  through public `resolve_decision`, and drains the rest of the year.
  Asserts the fame hook ran EXACTLY ONCE after the resolve (in the same
  age-26 year, fading the scandal), the phase body ran only ONCE, and
  the completed year cleaned up `phase_hooks`.
- Negative check: restoring HEAD's `src/game/coordinator.py` makes the
  test fail on all 3 seeds (the old `apply_cursor_update` cleared the
  hook's pending instead of pausing for resume).

## Verification (`.venv/bin/python`, `TMPDIR=~/.lifesim-tmp`)

- PASS `tests/test_game_phase_resume.py` under `PYTHONHASHSEED=0`, `1`,
  `42` (1 test + 3 seed subtests each).
- PASS combined year-flow/M11 suites (`test_game_phase_resume.py`,
  `test_game_m11_fame.py`, `test_careers.py`,
  `test_rules_fame_actions.py`, `test_game_v2_undo.py`) — **73 passed,
  3 subtests passed** under each of `PYTHONHASHSEED=0`, `1`, `42`.
- Combined 6-suite run including `test_game_service.py` across all 3
  hash seeds: 110 passed, 1 skipped, 3 subtests passed, with the SAME 4
  pre-existing `test_game_service.py` failures reproduced on pristine
  HEAD `coordinator.py` (`CreationTests` ×2, `RNGIsolationTests`,
  `M1FixRound1Tests.test_paid_decision_gated_at_zero_and_journal_honest`).
- PASS `py_compile` and `git diff --check`.
- Browser journeys (`tools/m11_journeys.py`): pre-fix baseline and the
  post-fix seed-8101 run both reported
  `['active', 'active', 'active', 'faded']` on `m11_j8`. Real-service
  tracing isolated why (see below); the redundant 8203/8309 Chromium
  passes were stopped once the sampling-order cause was proven, and
  D's `journeys.{md,json}` backup was restored.

## Why `m11_j8` still reports the 4th advance (real-service trace)

The engine's 3-year age clock is exact on every seed tested (8101,
8108, 8203, 8210, 8309, 8316). Two journey-side details produce the
apparent one-year lag:

1. `employed_30` starts the player at **age 30**, so `_age_until(ctx,
   25)` is a no-op and `start_scandal` stamps `age_at_start = 30`.
2. On the 3rd advance (age 33), `age_up` pauses at the year's first
   pending in **`m5_events`** (`cursor={'phase_id': 'projects'}`),
   BEFORE the year has executed `m7_events`. `m11_j8_scandal_years`
   reads `state.fame.scandals` immediately after `_age_one(ctx)` and
   only calls `_drain_no_recovery()` at the top of the NEXT loop
   iteration — after recording `"active"` for age 33.

Direct real-service probe on seed 8101 (started at 30):
- `yr0 BEFORE/AFTER drain: age=31 status=active`
- `yr1 BEFORE/AFTER drain: age=32 status=active`
- `yr2 BEFORE drain: age=33 status=active cursor=projects` →
  `yr2 AFTER drain: age=33 status=faded cursor=year_start`

**Request to D (one-line ordering fix in `tests/browser/m11_journeys.py`):**
in `m11_j8_scandal_years`, call `_drain_no_recovery()` right after
`_age_one(ctx)` and BEFORE reading `scandals` for that advance (so the
year finishes through `m7_events` before the status is sampled). With
that ordering, the 3rd advance observes `faded` on schedule.

## Self-check (00-SELF-CHECK.md)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock). (Boundary spies wrap the real justice/fame hooks and call through.)
- [x] Each fix has a test that FAILS without the fix (verified by swapping in HEAD's coordinator.py: all 3 seed subtests fail).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Body-pending hook order and RNG sequence unchanged.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. (Additive turn-state defaults via `setdefault`.)
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (Hook money/events still route through the single poster/journal helpers; completed hooks are never re-run.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (Resume verified from a fresh GameService instance on the saved envelope; `turn["phase_hooks"]` is cleaned up at phase end and resets with the turn.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (Unchanged.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. (Unchanged.)
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (Interrupted turn resumes from the same cursor and always reaches `year_close`.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing.
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — A coordinator only; D's Chromium journeys exercise the real browser flow.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
