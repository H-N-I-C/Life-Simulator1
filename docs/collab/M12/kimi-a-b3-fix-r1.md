# Kimi A (t11) — M12 Batch 3 Fix Round 1 (Codex finding #1)

**Date:** 2026-12-19 · **Source:** `docs/collab/M12/codex-b3-review.md` (finding #1 is Owner A; finding #2 is Owner C's `events.py` life-scope `royal_arc_flag` fail-closed check). A-owned files only; no commit.

## 1. Finding #1 (P2) — Unchanged vacant crown reconciliation is now a once-only no-op

- **Root cause:** `reconcile_crown` guarded `cause="death"` while a sovereign was still alive, but when the crown was already vacant (`sovereign_id is None`) and `effective_successor.person_id is None`, it still incremented `office_generation` and appended another `transitions` row. It also did not check whether a supplied transition `occurrence` had already been consumed.
- **Fix (`src/game/features/royalty/transition.py:reconcile_crown`):**
  1. **Occurrence dedupe + conflict guard:** if a supplied `occurrence` matches a completed `crown_transition` row in `st["transitions"]`, return that exact row without touching state; if it was already recorded as a `crown_noop` vacancy, return `None`. Reusing an occurrence key belonging to a non-transition operation (e.g. a duty) raises `ValueError` (400).
  2. **Unchanged vacancy no-op:** when `outgoing_id is None` and `effective_successor(env, kid)["person_id"] is None`, return `None` immediately — zero `office_generation` increment, zero `transitions`/`history` rows, zero estate/title changes. When an explicit `occurrence` is supplied, record a lightweight `occurrences[occ] = {"kind": "crown_noop", ...}` marker so that exact occurrence is once-only too.
  3. **Legitimate refill preserved:** if the crown is vacant and an eligible claimant now exists (e.g. an exiled royal relative completed the 1-year return cooldown), an explicit reconciliation occurrence fills the crown ONCE (`previous_sovereign_id: None`, `basis="default"`, `office_generation + 1`) and records `occurrences[occ] = {"kind": "crown_transition", ...}` so replaying that refill occurrence is idempotent.
- New real transitions (death, abdication, sovereign exile) also persist their `occurrence` into `st["occurrences"]` with `kind: "crown_transition"`, keeping transition identity once-only across reloads.

## 2. Real-object repro test

Added `CrownTransitionTests.test_b3_fix1_vacant_reconcile_idempotent_reload_and_explicit_refill` (× 3 simulation seeds) in `tests/test_game_m12_succession.py`:
- Adult sovereign with a permanently renounced parent and an exiled sibling uses public `royal_abdicate {confirmed: true}` → genuine vacant crown (`office_generation == 2`, `len(transitions) == 2`).
- `reconcile_crown(..., cause="death", occurrence="repeat-empty")` called **twice**, then repeated after a **fresh-service reload** (both keyed and unkeyed): all return `None`; generation stays 2, history stays 2 rows, and the crown estate keeps `owner_id=None, office_held=True`.
- Reusing a duty's occurrence key for crown reconciliation raises `ValueError`.
- After the exiled sibling completes the 1-year return cooldown, an explicit `reconcile_crown(..., cause="reconcile", occurrence="refill-1")` fills the crown to the sibling (`basis="default"`, generation 3, 3 rows, `previous_sovereign_id=None`); replaying `"refill-1"` in memory and after reload returns the identical row without advancing generation/history.

## 3. Queued birth-journal polish (already landed)

The queued royal birth-journal fix was completed alongside Batch 3: `initialize_royal_origin` now emits C's verbatim `royal_birth_journal_line(kid)` and `_new_game` suppresses the redundant `"{name} was born in {country}."` line for royal-born lives (creation-response snapshot stays consistent; `env["country"]` economic key preserved). Full details + `RoyalBirthJournalTests` are in `docs/collab/M12/kimi-a-b3.md` under **Birth journal**.

## 4. Verification (`TMPDIR=~/.lifesim-tmp`)

- A Batch 1 (16) + Batch 2 (10) + Batch 3 incl. fix (9) + C Batch 1/2 → **66 passed on each of `PYTHONHASHSEED=0, 1, 42`**.
- C Batch 3 + phase-resume + undo + M11 fame → **53 passed + 3 subtests passed** (`PYTHONHASHSEED=0`).
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No B/C/D files modified; no commit.
