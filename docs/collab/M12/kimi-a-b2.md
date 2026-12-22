# Kimi A (t11) — M12 Batch 2 (yearly life): implementation report

**Date:** 2026-12-19 · **Scope:** the 3 released Batch 2 items using the FROZEN v1 contracts + `claude-stage1-rulings.md` item 14 numbers. A-owned files only; no commit.

## 1. Duties, approval (0–100 bands) and once-a-year rest (`duties.py`, `eligibility.py`, `coordinator.py`)

- **`perform_duty(env, person, *, duty_id, occurrence=None)`** (`src/game/features/royalty/duties.py`): rechecks the shared `eligibility` gate before any mutation or counter mint; enforces the annual duty-count budget (**3 adult / 2 youth**) keyed by `(person_id, person.age)`, youth `supervised: True` + `min_age` gates, and optional catalogue `money_cost` (posted ONCE inside A via the single `Ledger` poster under `m12:duty:{pid}:{occ}` — never also returned as `money_entries`, avoiding a second `#request_id` leg). Returns `{duty_id, approval_delta, stress_delta, budget_used, budget_remaining}` with ACTUAL clamped deltas.
  - **Unemployed-stress trap fixed:** `Player.change_stress()` is a no-op when `has_job` is False (`player.py:748-750`). `_apply_stress` clamps `person.stress` directly (0–100) so unemployed royals/sovereigns get the real duty/rest stress delta.
- **Approval & estate service:** `apply_event_approval` clamps 0–100, dedupes by occurrence, and returns the real delta. Bands: 0–24 Embattled, 25–49 Strained, 50–74 Trusted, 75–100 Adored. When the **reigning sovereign's** approval drops below 25, `kingdom["estate_service"]` becomes `"reduced"` (non-cash household service consequence only — never auto-abdication, succession-law change or cash underflow); at ≥25 it returns to `"full"`.
- **`rest(env, person, *, occurrence=None)`** applies `-8` stress (clamped at 0) once per age year (`rest_age`); a second rest in the same year refuses `PermissionError` with `REST_EXHAUSTED_REASON`, and `eligibility` returns `enabled: False` with the identical reason. **`decline_duty`** is always free with zero deltas/budget cost.
- **`eligibility`** now drives `royal_duty` and `royal_rest` (removing them from the later-batch placeholder list).
- **Annual reset hook:** registered `("royalty", _hook_royalty)` in `coordinator._PHASE_HOOKS["m7_events"]` **after `"fame"`** (resumable hook chain preserved). `royalty/yearly.py:annual_hook` resets stale `duty_used` counters on the new age year, refreshes crown-estate service from the sovereign's approval, and reconciles household membership.

## 2. Annual allowance + crown estates as isolated `office_held` M5 records

- **Allowance (`royalty/yearly.py`):** at the `m7_events` seam, an active, living, unrenounced/unexiled player sovereign receives **$30,000** and ANY active consort (commoner marrying in OR royal-born spouse of the sovereign) receives **$8,000**, returned as a single `category: "income"` money entry keyed `m12:allowance:{kid}:{pid}:age{age}` and posted by the coordinator's existing `rule_adapter.post_money_entries` (the ONE poster). `occurrences` + `lives[pid].last_allowance_age/amount` record the grant. **No midyear payout:** midyear marriage/accession pays nothing until the next yearly seam; divorce before the seam pays $0; undo/redo rolls back and replays the exact single leg.
- **Crown estates (`royalty/estates.py`):** `ensure_crown_estate` creates idempotent M5 home records (`office_held: True`, `kingdom_id`, `owner_id: None`, `status: "owned"`, `mortgage_id: None`, `tenancy: None`) with zero ledger legs; `sync_catalogue_estates` materializes any C `estates.json` rows referencing M5 `homes.json` valuation (no-op until C lands the file; never invents rows). `royalty_view["estates"]` projects office-use rows + service label separately from private Assets.
- **Every private sink sealed (A-owned files):**
  - `assets/state.py:_require_owner`: rejects `office_held` **before** the `owner_id in (None, pid)` wildcard → blocks `sell_asset`, `take_loan(secured_by=...)` and `insure`.
  - `assets/phase.py`: skips `office_held` homes in BOTH the yearly upkeep/insurance billing loop and the market-drift loop (zero personal cash debit).
  - `assets/projection.py:assets_view`: excludes `office_held` from personal `homes` and `net_worth` (even if an owner_id were ever populated).
  - `assets/inheritance.py:inherit_assets`: never sweeps `office_held` records into private inheritance.
  - `legacy/records.py:finalize_life`: `owned_home_at_death` counts private homes only (`net_worth_at_death` uses the cleaned `assets_view`).
  - `legacy/wills.py:write_will`: rejects bequests naming an `office_held` M5 asset (409 `PermissionError`).
  - *Handoff to C (1 line):* `src/menus/rule_actions.py:6251 _owned_asset_ids` also checks `rec.get("owner_id") in (None, pid)` — add `and not rec.get("office_held")` so the public `write_will` spec pre-gate rejects crown estates before reaching A's defensive check.

## 3. M11 royal-scrutiny bridge (`scrutiny.py`)

- **`start_royal_scrutiny(env, person, *, kind, label, severity=1, occurrence=None)`** delegates to `fame.start_scandal` and persists ONLY `royalty.occurrences[occ] = {"kind": "scrutiny", "scandal_id": sid, ...}`. Replaying the same occurrence returns the same `scandal_id` without a second scandal or double reputation hit; zero social accounts/followers are created.
- **`royal_scrutiny_scandal_id(env, occurrence_key)`** gives C's recovery options the exact M11 id for free `fame.resolve_scandal` (works at $0 with zero accounts). Duration stays on M11's `age_at_start` + `SCANDAL_FADE_YEARS = 3` elapsed-age clock.
- `royalty_view["scrutiny_summary"]` reads the existing `env["fame"]["scandals"]` (no second list) and explicitly distinguishes public approval from M11 reputation.
- **M11 edge case observed for C (not a royalty defect):** when an active scandal reaches its natural 3-year fade on the same year `m7_events` serves `m11_sca_apology_tour`, the `fame` post-hook fades the scandal before the player resolves the already-served apology, and C's resolve gate (`rule_actions.py:3203`) then refuses `"there is no active scandal to put to rest"`. Flagging for C to make that stale recovery option gracefully decline/no-op when the mapped scandal has already faded.

## 4. Projection & exports

`state.royalty` now serves live `duties` (`remaining`, `budget`, `line`), `allowance` (`last_payment_line`), `estates` (`rows`, `service_label`), `approval` (band + label) and `scrutiny_summary`. All Batch 2 appliers/constants are exported from `src/game/features/royalty/__init__.py`.

## 5. Verification (`TMPDIR=~/.lifesim-tmp`)

- **New suite `tests/test_game_m12_yearly.py` (7 tests):** **7/7 passed on each of `PYTHONHASHSEED=0, 1, 42`**. Covers adult 3-duty exhaustion + paid-duty single ledger leg + unemployed stress deltas + free decline, once-a-year rest (floor-0 clamp + disabled parity) + minor supervised 2-duty budget, approval clamp + Embattled service threshold, sovereign $30k allowance once/year + duty reset + fresh reload + undo/redo single-leg parity, public-route consort $8k allowance + zero after divorce + zero midyear payout, crown-estate exclusion across net worth/upkeep/drift/sale/collateral/insurance/rental/will/private inheritance, and scrutiny occurrence dedupe + $0 account-free recovery + exact 1/2/3-year fade boundary + public `age_up` natural-fade check.
  - *Disclosed fixture:* C's `duties.json` / `estates.json` loaders have not landed yet; duty tests patch the two `duty_row` adapter references with a minimal 4-row duty table while all state, budgets, stress, ledger legs and commands run on real objects. Crown-estate tests use the real `ensure_crown_estate` applier against M5 records.
- **Combined A Batch 1 + Batch 2 + B/C + M5/M11/phase-resume run:** **70 passed + 3 subtests passed**.
- **M8 Legacy/will + M5 arrears run:** **35 passed**.
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No B/C/D files modified; no commit.
