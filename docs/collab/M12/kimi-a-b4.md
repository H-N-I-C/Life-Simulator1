# Kimi A (t11) — M12 Batch 4 (consolidation): audit & regression report

**Date:** 2026-12-19 · **Scope:** 3 consolidation items — end-to-end lifecycle regressions, undo/reload/RNG determinism audit, and `royalty_view` projection audit. No new features; A-owned files only; no commit.

## 1. End-to-end dynasty lifecycle regressions (`tests/test_game_m12_consolidation.py`)

`run_dynasty_lifecycle(seed)` plays a complete multi-generation royal story through real `GameService` commands (only disclosed fixtures: adult ages/cash and two canonical biological parentage edges for a younger sibling + adult child; exile uses A's authored-consequence applier because no voluntary self-exile command exists):
1. **Born royal** (creator `royal_origin: {kingdom_id: "aldenreach"}`) → 3 public `royal_duty` commands (`open_community_kitchen`, `host_civic_reception`, `visit_harbour_hospital`) exhaust the 3-duty budget (4th refuses 409 with the spec's verbatim reason) → 1 public `royal_rest`.
2. Founding sovereign parent dies → born-royal player accedes (**Transition 1: `death` / `default`**).
3. Reigning player names the younger sibling via public `royal_designate_heir {person_id, confirmed: true}`.
4. Public `surrender` double-confirm → the designee sibling accedes (**Transition 2: `death` / `designated`**); the player continues as their adult child via `continue_as` (playable ≠ crown heir).
5. The reigning designee abdicates via `abdicate` → the player's child inherits (**Transition 3: `abdication` / `default`**).
6. At $0, the reigning player suffers authored exile via `set_exile` (**Transition 4: `exile` / `none`**, vacant crown) with free commoner housing and private property preserved.
7. After a real 1-year `age_up`, public `royal_request_return {kingdom_id, confirmed: true}` restores future claim eligibility without unseating a holder or granting back-pay.

Final state verified across seeds 7/4242/90210: 5 immutable transition rows (founding + 4 transitions), `office_generation == 5`, outgoing designation archived (`None`), `assert_title_uniqueness` holds, and the returned player re-enters `succession_order` as an active royal-born member.

## 2. Undo / reload / RNG determinism audit

- **Twin-run determinism:** running the entire lifecycle twice on the same seed produces identical `(cause, basis, office_generation, new_holder_label)` transition timelines and byte-identical final projections once canonical `uuid4` `person_id`s (the documented `os.urandom` identity exception) are normalized to `person_1/person_2` tokens.
- **Ambient RNG:** `random.getstate()` is byte-identical before and after all public commands and direct transition/exit appliers (fixture constructors that intentionally draw outside `_GameRNG` are isolated before measurement).
- **Undo/redo parity:** snapshotting before the cooldown `age_up` and calling `undo_year` restores the exact pre-age `env["royalty"]` and `env["rng_state"]`; redoing the year reproduces `env["royalty"]` and `env["rng_state"]` byte-for-byte against the first post-age state.
- **Non-royal zero royalty RNG:** on ordinary saves, `_reconcile_royalty_lifecycle`, `reconcile_household_memberships`, `royalty_view`, and `royalty_annual_hook` draw **zero** global RNG and leave the empty `royalty` envelope untouched (`royalty_view is None`, `annual_hook -> ([], [])`).

## 3. `royalty_view` projection audit — defects found & fixed (A-owned)

Documented every field in `projection.py`'s module docstring and pinned the exact frozen schema in `RoyaltyProjectionSchemaAuditTests` (top-level + every nested key set, no competing `candidates` list, and a recursive copy scan for raw uuids / `"House House"` / `"of Kingdom of"` / dangling fragments across active, invalid-designation, exiled and vacant states).

The audit caught and fixed **four A-owned copy/fallback defects**:
1. **Founding history copy:** rendered `"acceded to the crown of Kingdom of Aldenreach (default)."` — fixed by adding `short_label` (`"Aldenreach"`) to `catalogue.kingdom_row` and falling back to the display `_basis_label` (`"Default primogeniture"`) when a pre-Batch-3 founding row lacks `basis_label`.
2. **Fallback history fragment:** rendered a dangling lowercase fragment (`". is currently in exile."`) — now reads `"Designated heir is currently in exile."` (and uses `new_holder_label` if an archived acceding person is no longer in the walk).
3. **Raw-id label fallbacks:** `designation.label`, `succession.order[].name`, and `authority.effective_successor.label` fell back to raw `person_id` strings when a person was unresolvable — now fall back to `"Royal relative"`; `succession.order` candidate lookups now use a single precomputed index instead of rebuilding the candidate list per row.
4. **Former-consort history label:** `exit_status.line` formatted the raw `kingdom_id` (`replace("_", " ").title()`) — now resolves C's catalogue label via `kingdom_row(fm["kingdom_id"])`.

### `royalty_view` field reference (frozen shape)

| Block | Fields | Source / rule |
| --- | --- | --- |
| `identity` | `kingdom_id`, `kingdom_label`, `house_label`, `membership_label`, `title_label`, `style_label`, `line`, `is_sovereign` | C catalogue labels + membership record; birthright vs consort vs courtesy vs exile/renunciation kept distinct. |
| `office` | `holder_person_id`, `holder_label`, `vacant` | Current `kingdoms[kid].sovereign_id` (`"Vacant crown"` when null). |
| `regency` | `active`, `line` | True while the reigning sovereign is under 18; cleared once at 18. |
| `approval` | `value`, `band_label`, `line` | Personal 0–100 approval + Adored/Trusted/Strained/Embattled band; never merged with M11 reputation. |
| `duties` | `remaining`, `budget`, `line`, `conflict_line` | Age-keyed 3 adult / 2 youth budget; `remaining: 0` + paused line for former marriage-only consorts. |
| `allowance` | `entitled`, `amount`, `line`, `last_payment_line`, `next_year_line` | $30k sovereign / $8k active consort; once per age at the yearly seam, no midyear payout. |
| `estates` | `rows[{asset_id, label, tier, current_value, use_line, residence_line}]`, `service_label`, `private_note_line` | `office_held` M5 crown homes only; non-cash service tier (`full`/`reduced`); never in personal net worth. |
| `succession` | `order[{person_id, name, style_label, relation_label, minor, status_label}]`, `excluded[{person_id, name, exclusion_reason}]` | Pure default primogeniture (no designation reordering) + shared-predicate exclusion reasons. |
| `designation` | `active`, `person_id`, `label`, `valid`, `reason_line`, `reign_label` | Current-reign designation + live validity/fallback reason; candidate tiles stay in C's Option A specs only. |
| `effective_successor` | `person_id`, `label`, `basis` (`designated`/`default`/`none`), `basis_label`, `fallback_reason` | Pure shared crown selector; never archives on read. |
| `history` | `[{text}]` (last 10) | Crown accessions, vacancies and designation fallbacks (distinct from private inheritance). |
| `scrutiny_summary` | `lines`, `active_count`, `fame_reputation` | Read-only M11 scandal summary + explicit approval-vs-reputation distinction; no second scandal list. |
| `exit_status` | `state_label`, `line`, `return_line`, `housing_line` | Exile return cooldown/eligibility, permanent abdication status, former consort history, $0 commoner housing note. |

## 4. Cross-owner findings

No new blocking defects in B/C/D files were found during this audit. C's Batch 3 re-review already closed the negative life-scope `royal_arc_flag` check and the abdicated return-copy mismatch; B's `web_v2_royalty_dom.mjs` (80 checks) passes against the audited projection. D's full Chromium journey suite remains D's release evidence track.

## 5. Verification (`TMPDIR=~/.lifesim-tmp`)

- New `tests/test_game_m12_consolidation.py` (4 tests): **4/4 passed on each of `PYTHONHASHSEED=0, 1, 42`**.
- Combined A Batch 1–4 + C Batch 1–3 + B web Python suites: **89 passed** (`PYTHONHASHSEED=0`).
- B's `node tests/web_v2_royalty_dom.mjs`: **80 checks passed**.
- Surrounding regressions (`test_game_phase_resume`, `test_game_v2_undo`, `test_game_m11_fame`, `test_game_m8_legacy`, `test_game_m5_assets`): **75 passed + 3 subtests passed**.
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No commit.
