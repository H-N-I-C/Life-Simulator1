# M12 Batch 3 fix round 1 — Kimi C (Codex finding #2)

Date: 2026-12-19. Scope: Codex Batch 3 finding #2 (`docs/collab/M12/codex-b3-review.md` §2, owner C) plus Codex's nonblocking C-side return-tile copy/visibility correction. C-owned files only (`src/game/events.py`, `src/menus/rule_actions.py`, `tests/test_rules_royalty_b3.py`); finding #1 is A-owned and untouched by C. No commit, no stubs/mocks in committed tests.

## Root cause and fix (finding #2)

In `_v3_royal_leaf` (`src/game/events.py`), the `royal_arc_flag` branch checked `mem`/`kingdom` on `scope == "house"` but **not** on `scope == "life"`. On `life` scope an ordinary non-member read an empty flag dict, defaulted an absent flag to `False` and satisfied `value: false`. Reproduced on current code before editing: exact Codex node `{"kind": "royal_arc_flag", "flag": "palace_arc_seen", "scope": "life", "value": false}` inside `{"all": [...]}` returned **`True`** via real `evaluate_v3_conditions` on a seed-7 ordinary non-royal life.

**Fix:** at the top of the `royal_arc_flag` branch, before computing `scope` or touching either flag map, require `if not mem: return False` — where `mem` is already `engine.membership(env, target_pid)` for the resolved target (`target_pid` = actor by default or `bindings[role]` for role-scoped leaves, resolved once above with no fallback). Only after confirming the **targeted person** is a royal member does it read `lives[target_pid].arc_flags` (`life`) or `kingdoms[kid].arc_flags` (`house` still also requires `kingdom`). It then keeps `flags.get(node["flag"], False) == node.get("value", True)` unchanged — so **legitimate royal members keep absent-flag-false semantics** (`value: false` with an absent flag is still True for a member). No extra membership clause is needed in event conditions for this leaf to fail closed.

## Required tests added (all real objects, real production evaluators, 0 skips)

Added two test methods to `B3ConditionLeavesTests` in `tests/test_rules_royalty_b3.py` (plus a helper building loader-validated inline `m12_roy_` templates):

1. `test_negative_arc_flag_ordinary_sampling_and_role_bound_nonmember`
   - Real ordinary seed-7 `GameService.new_game` with **no royal origin/membership**, age 25, fresh reload: exact Codex `value: false` life-scope node returns **`False`** via `evaluate_v3_conditions({"all": [node]})`; `scope: "house"` also returns `False`.
   - Validated inline `m12_roy_` event gated by that exact condition: **production `EventEngine.sample_v3` returns `(None, None)`** (not selected for the ordinary nonmember).
   - **Role-bound nonmember target:** binds declared `role: "kin"` to a real non-member person id from the graph (and separately to an actor who IS royal on the royal envelope) -> `evaluate_v3_conditions` returns **`False`**, proving the check tests the **targeted person's** membership rather than falling back to or relying on the actor's membership.
2. `test_negative_arc_flag_member_absent_semantics_and_positive_sample` (retained member semantics + positive sampling)
   - Real royal-born member with `"palace_arc_seen"` absent: `value: false` leaf is still **`True`**; a validated `m12_roy_` event gated by that `value: false` condition **IS selected by production `EventEngine.sample_v3`** (positive royal-member sampling case, exact event id asserted).
   - Default `value=True` on the absent member flag is False and unsampled by `sample_v3`.
   - Once the flag is explicitly set `True` (disclosed state fixture on A's `lives[pid].arc_flags` map), `value: false` becomes False for the member.

**Negative check without the fix (uncommitted in-memory patch restoring pre-fix `royal_arc_flag` life branch):** `test_negative_arc_flag_ordinary_sampling_and_role_bound_nonmember` **FAILS immediately** with `AssertionError: True is not False` on the Codex repro assertion. The retained-semantics member test intentionally passes both before and after (member behaviour was already correct and must be preserved).

## Nonblocking copy/visibility correction (Codex lines 45–47) — also applied

C previously emitted a disabled `royal_request_return` spec for any `exiled` **or `renounced`** member with `"Ask to return after exile or renunciation..."`, so a permanently abdicated (`renounced`, non-exiled) person saw a disabled return tile although A's `_return_gate` only ever permits `exiled`. Changed `royalty_specs` in `src/menus/rule_actions.py` to emit `royal_request_return` **only when `m.get("exiled")` is True** (never for a renounced-only permanent abdicator), and trimmed the description to `"Ask to return after exile with ..."`. A's permanence rule is untouched and C's command gate still refuses any non-exiled return with 409. Extended `test_public_adult_abdicate_crown_once_private_life_and_zero_cost` to assert **no `royal_request_return` spec** is advertised after a real public abdication.

## Verification

- `tests/test_rules_royalty_b3.py`: **16 tests, 16 PASS, 0 skipped** (14 prior + 2 new).
- B1+B2+B3 (`test_rules_royalty_b1`, `b2`, `b3`): **47 tests OK on each of `PYTHONHASHSEED=0, 1, 42`** (0 skips).
- A's Batch 3 regression bundle used in Codex's review: `test_game_m12_succession` + `test_game_m12_royalty` + `test_game_m12_yearly` + `test_game_phase_resume` + `test_game_v2_undo` — **49 tests, 49 OK** (A's #1 fix included; C did not touch A's code).
- `node tests/web_v2_royalty_dom.mjs` — **80 checks passed** (matches Codex's count).
- `py_compile` clean, `git diff --check` clean, no lines > 130 chars in touched files.

## Self-check (`docs/collab/00-SELF-CHECK.md`)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock). — Real `GameService` lives and real `evaluate_v3_conditions`/`EventEngine.sample_v3`; mocks only in the uncommitted negative-check script.
- [x] Each fix has a test that FAILS without the fix (say how you checked). — Verified via in-memory pre-fix branch patch: nonmember test fails `True is not False` (and role-bound nonmember pre-fix also returns True by same empty-map logic). Member test intentionally locks retained member semantics.
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. — Pure read leaf; `sample_v3` given `random.Random(1)`; candidate role target selection uses deterministic `next(...)` over list built once with no RNG iteration; 3 hash seeds pass.
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. — Leaf param/key validation unchanged (`validate_event3` still exercised on all test templates); nonmember lookup returns clean `False` rather than KeyError.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). — Read-only condition leaf and spec visibility change; zero money touched. Existing public exit tests still assert money unchanged.
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id(). — Uses `target_pid` (`bindings[role]` or actor `pid`) for `engine.membership(env, target_pid)`; never inspects names.
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). — No schema change; tests reload via fresh `GameService(self.dir)._load` before evaluating leaves.
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. — Return tile now advertised only for `exiled` members whom A's return gate actually serves (subject to cooldown `enabled`/`reason` from A); non-exiled abdicators see neither an enabled nor a misleading disabled offer.
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. — Condition leaf fail-closed at evaluator; return command still gated by A `eligibility` and A applier server-side regardless of spec visibility.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). — Negative arc gate failing closed on nonmembers never removes an option from non-royal lives (it simply scopes royalty-only arc events to royalty); member walk-away options unaffected.
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. — Only `src/game/events.py`, `src/menus/rule_actions.py`, `tests/test_rules_royalty_b3.py` and docs/status touched; A/B files untouched.
- [x] No probability or balance changes beyond the agreed bug fixes. — Gate membership check and spec copy/visibility only; no tuning changes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values. — 47 B1+B2+B3 tests pass on `PYTHONHASHSEED=0, 1, 42`.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. — Unticked: n/a (C condition leaf and spec copy only; B's 80-check DOM suite run green).
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place. — Exact Codex negative-flag node forced deterministically through `evaluate_v3_conditions` and `sample_v3`; full B1–B3 suites and A's 49-test bundle re-run green.
