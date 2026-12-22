# Kimi A (t11) — M12 Batch 2 Fix Round 1 (Codex findings #2 and #3)

**Date:** 2026-12-19 · **Source:** `docs/collab/M12/codex-b2-review.md` (finding #1 is Owner C's private-home gate/spec selection; findings #2 and #3 are Owner A). A-owned files only; no commit.

## 1. Finding #2 (P2) — Former marriage-only consorts lose active duty/rest participation while keeping history

- **Root cause:** `_duty_gate` and `_rest_gate` (and `perform_duty`/`rest`) accepted any non-null membership record that was not renounced/exiled/dead. Because a divorced marriage-only consort intentionally retains a historical `members` row (`office: None`, `courtesy_style: True`), they could still perform official duties and gain approval.
- **Fix:** added the single shared predicate **`is_active_household_member(env, person_id)`** in `src/game/features/royalty/authority.py`:
  - True for a living, unrenounced, unexiled **royal-born** member (`birthright: True`) OR an **active** sovereign/consort (`office in ("sovereign", "consort")`).
  - False for a former marriage-only consort after divorce/widowhood — they keep their `members` record, `former_marriages`, courtesy style and `state.royalty` history/ordinary-life access, but `royal_duty` and `royal_rest` specs return `enabled: False` with the verbatim `INACTIVE_DUTY_REASON` / `INACTIVE_REST_REASON`, public dispatch refuses 409 before mutation, C's event serve/resolve gate (`royalty_op_eligibility`) returns `(False, reason)`, and `royalty_view["duties"]` projects `remaining: 0` with a paused-duties explanation.
  - A royal-born divorced person keeps `birthright: True` and retains full duty/rest participation; a former consort who legitimately remarries into a royal household regains `office: "consort"` and active participation automatically.
- Wired into `eligibility.py` (`_duty_gate`, `_rest_gate`), `duties.py` (`perform_duty`, `decline_duty`, `rest`), and `scrutiny.py` (`start_royal_scrutiny` official-household gate).

## 2. Finding #3 (P2) — `perform_duty` occurrence dedupe before budget/stress + conflict rejection

- **Root cause:** `perform_duty` recorded its outer occurrence after applying the action but never checked for an already-completed occurrence. A duplicate server delivery re-applied stress and incremented `duty_used` (while the nested approval call deduped), and a replay after the 3-duty cap could fail exhaustion instead of returning the stored result.
- **Fix (`src/game/features/royalty/duties.py:perform_duty`):**
  1. Validate `duty_id` (unknown → `ValueError`).
  2. If a supplied `occurrence` already exists in `royalty.occurrences`: a matching completed `{"kind": "duty", "person_id", "duty_id"}` returns the stored `{duty_id, approval_delta, stress_delta, budget_used, budget_remaining}` verbatim **before** any budget/stress/approval/ledger mutation or fresh-action exhaustion check. Any mismatched kind, person, or duty raises `ValueError` (conflicting reuse → 400 `invalid_input`).
  3. Only for a fresh occurrence: run `eligibility` (including the exhaustion gate), apply cost/approval/stress, and persist the full replayable result (`budget_used` + `budget_remaining`) on the occurrence record.
  4. Also made `eligibility(env, person, "royal_duty", {"duty_id", "occurrence"})` occurrence-aware so callers that pass the server occurrence key get replay-consistent eligibility even after exhaustion.
- **Cross-owner note for C (post-exhaustion domain replay):** C's `_royalty_domain` calls `royalty_op_eligibility` before `perform_duty`, and `royalty_op_eligibility` (`src/menus/rule_actions.py:7895`) currently queries `eligibility` with `{"duty_id": did}` only — so a duplicate domain call arriving *after* the budget is exhausted is refused at C's pre-gate before reaching A's dedupe. Passing `"occurrence": occurrence_id` into that `eligibility` payload (or checking completed occurrences before the fresh-action gate) makes the domain boundary replay post-exhaustion duplicates end to end; A's applier and occurrence-aware query already support it.

## 3. Real-object repro tests (C's live `open_community_kitchen` catalogue)

Added `CodexBatch2FixTests` to `tests/test_game_m12_yearly.py` (2 tests × 3 seeds = 6 runs, **no patched duty table** — uses C's real `open_community_kitchen` +5 approval / +4 stress row):
1. **#2 public former-consort repro:** ordinary adult → public `royal_household_visit` → public wedding → public `divorce` → fresh-service reload. Asserts `office: None` + courtesy style, `is_active_household_member == False`, disabled `royal_duty`/`royal_rest` specs with exact reasons, 409 public dispatch with unchanged revision/approval/budget, direct-applier refusals, C's `royalty_op_eligibility` `(False, reason)` for duty/rest, and retained `state.royalty` history. Also proves a royal-born divorced player keeps participation, and remarrying into Norvale restores active duty eligibility after reload.
2. **#3 occurrence repro:** approval 50 / stress 30 → `perform_duty(..., occurrence="same-server-event")` gives approval 55 / stress 34 / `duty_used=1`; immediate duplicate returns the identical dict with zero extra deltas; after fresh-service reload + 2 more duties (budget exhausted at 3), the duplicate still replays the stored result while a fresh occurrence refuses with `DUTY_EXHAUSTED_REASON`. Conflicting reuse with a different duty or a `rest` occurrence raises `ValueError`. Duplicate `domain.royalty` delivery on a fresh save leaves `duty_used=1` and stress 34.

## 4. Verification (`TMPDIR=~/.lifesim-tmp`)

- `test_game_m12_yearly.py` (9) + `test_game_m12_royalty.py` (16) + `test_rules_royalty_b2.py` (17) + `test_rules_royalty_b1.py` (10) + `test_web_m12_royalty.py` (4): **56 passed on each of `PYTHONHASHSEED=0, 1, 42`**.
- Regressions (`test_game_phase_resume.py`, `test_game_v2_undo.py`, `test_game_m11_fame.py`): **37 passed + 3 subtests passed**.
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No B/C/D files modified; no commit.

---

## Fix r2 — `decline_duty` unconditional free exit + occurrence-gate parity (2026-12-19, no commit)

Per Claude's Batch-2 r2 ruling (and Codex's `codex-b2-rereview-r1.md`):
1. **`decline_duty` always succeeds as a free no-op exit** (`src/game/features/royalty/duties.py`): removed the `is_active_household_member` requirement from `decline_duty` so a former marriage-only consort (or a stale stored prompt after exit) can always take the zero-effect walk-away — zero budget, approval, stress or cash change. Official `royal_duty`/`perform_duty`, `royal_rest`/`rest` and `start_royal_scrutiny` continue to require `is_active_household_member`.
2. **Replay-aware `occurrence` eligibility confirmed:** `eligibility(env, person, "royal_duty", {"duty_id": did, "occurrence": occ})` is live and accepts the exact payload C now forwards from `_royalty_domain` (C's `royalty_op_eligibility` at `rule_actions.py:7898-7908` passes `occurrence`, returns `(True, None)` for `decline_duty`, and gates `scrutiny_start` on `is_active_household_member`). Matching completed occurrences return `enabled: True` even after the 3-duty cap; conflicting reuse returns `enabled: False`.
3. **Test:** added `CodexBatch2FixTests.test_b2_fix_r2_former_consort_free_event_exit_and_occurrence_gate` (× 3 seeds): public visit → wedding → divorce → real inline v3 event serve where the official duty choice is disabled with `INACTIVE_DUTY_REASON` and the free `decline_duty` walk-away resolves cleanly through public `GameService.command(..., "resolve_decision")` with zero deltas and `duty_used == 0`; plus occurrence-gate replay parity after fresh reload + exhaustion and conflict refusal.

**Checks:** A Batch 1 (16) + Batch 2 (10) + C Batch 1/2 incl. C's Fix-R2 integration tests + B web suite → **59 passed on each of `PYTHONHASHSEED=0, 1, 42`**. Phase-resume + undo + M11 fame regressions → **37 passed + 3 subtests**. `py_compile`, `git diff --check` and line-length checks clean.
