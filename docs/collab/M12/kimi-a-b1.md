# Kimi A (t11) — M12 Batch 1 (identity): implementation report

**Date:** 2026-12-19 · **Scope:** the 3 released Batch 1 items only (state + migration; family/title authority; entry/relationship lifecycle). No commit; no edits to B/C/D-owned files (`src/menus/**`, `src/game/content/**`, `web/**`, `tools/**`).

## 1. Royalty state + migration (`src/game/features/royalty/state.py`)

- `new_royalty_state()` / `ensure_royalty(env)` implement the exact FROZEN v1 shape (`schema_version: 1`, `next_num: 1`, `kingdoms`, `members`, `lives`, `transitions`, `occurrences`, nested per-kingdom `designation`). Structural validation (`_validate`) enforces types, bounds and office/designation invariants with `ValueError`.
- Ratified initial tuning constants (Claude ruling 14) live in `state.py`: `APPROVAL_START = 50` (bands Adored/Trusted/Strained/Embattled), adult/youth duty budgets 3/2, rest −8 stress, allowance `{"sovereign": 30000, "consort": 8000}`, encounter 18+ / 1-year cooldown / max 4 NPCs, return cooldown 1.
- `next_occurrence(env, prefix="m12:op")` mints `m12:op:{n}` from the saved monotonic counter — never from revision/turn ids.
- `service.py` wiring: `_validate_envelope` normalizes pre-M12 saves to the empty envelope; `_read_save` calls `backfill_royalty(env)` (dirty-tracked, persists once). Ordinary saves get zero kingdoms, NPCs, titles or payouts, and `state.royalty is None`.

## 2. Family/title authority (`src/game/features/royalty/authority.py` + `family_graph/graph.py`)

- **Immutable sibling ordinals:** `family_graph/graph.py:add_parentage(..., birth_order=None)` stamps the next distinct-child ordinal on `biological`/`adoptive` edges at creation; `backfill_birth_orders(graph)` (wired into `normalize_envelope`) backfills legacy edges once in recorded order (and aligns duplicate edges) without ever reordering by current age. `ensure_child_parentage(env, child)` records newborn/adopted parentage idempotently.
- **Frozen pure queries:** `membership`, `succession_order` (eligible default-order `person_id`s only; pre-order DFS over biological + adoptive children sorted by `(birth_order, child_id)`; deceased/renounced/exiled branches still traversed; reigning sovereign excluded from their own heir list), `designation_candidates` (living household rows in canonical preorder with shared `_crown_block_reason` diagnostic `eligible: False` rows; reigning sovereign omitted), and `effective_successor` (`basis: "designated" | "default" | "none"` ratified by Claude 13, with `eligible`, `reason`, `fallback_reason`; pure read never archives designation).
- **Title uniqueness:** `assert_title_uniqueness(env)` enforces at most one living, unrenounced, unexiled sovereign per kingdom and no dual-crown holders. Deceased sovereigns never report active office.
- **Kinship labels:** `_relationship_label` computes direct descendant depth (`Son`/`Daughter`, `Grandson`, `Great-granddaughter`, …) plus adoptive/sibling/aunt-nephew/cousin labels from canonical edges, never from client math.
- **`state.royalty` Batch-1 view (`projection.py`):** guarded `_royalty_view` exposes the frozen keys — `identity`, `office`, `regency`, `approval`, `succession: {order, excluded}`, `designation`, `effective_successor`, `history`, and honest zero/empty `duties`/`allowance`/`estates`/`scrutiny_summary`/`exit_status` until their batches land. **No candidate array** (Claude Option A).

## 3. Entry/relationship lifecycle (`src/game/features/royalty/{catalogue,lifecycle}.py` + hooks)

- **Royal-born origin:** `_validate_profile` validates `royal_origin: {kingdom_id}` (unknown/malformed/extra-key payloads → typed 400 `invalid_input`) against C's live catalogue (`origin_blueprint`). `_new_game` calls `initialize_royal_origin` inside `_GameRNG` BEFORE `_stamp_all_profiles` and before the creation response is stored. It creates ONE bounded household — founding sovereign parent + consort parent (one `"Mother"`, one `"Father"` so `Player` death cleanup works) + the royal-born player (heir, not sovereign) — with house surname/names from C's `name_pool`, a canonical union + two `birth_order: 0` parentage edges, the kingdom's existing `capital_city_id` as residence, and zero ledger legs. Same-`request_id` creator retry returns the byte-identical response without duplicating relatives.
- **Marriage-in → consort & divorce/widowhood:** `reconcile_membership` / `reconcile_household_memberships` grant `entry_route: "marriage", birthright: False` on an active union or recorded legacy marriage (`partner.status == 2`), and on divorce/dissolution/widowhood set `departed_age` + display-only `courtesy_style: True` (no active office/allowance). Royal-born birthrights — including cross-house spouses — are never erased. Hooks: `family_graph/transitions.py` (`form_union_op`, `end_union_op`), `service.py` (`_cmd_rule_action`, `_resolve_rule_pending`, `_apply_event_death`) and `coordinator._mortality_phase`.
- **Real bugs caught by the real-object tests and fixed in A-owned seams:**
  1. Legacy `plan_wedding` resolve created no union edge yet, and spouse-side reconciliation didn't see `player.partner` reciprocally — `_active_union_partner_ids` now checks the legacy marriage in both directions.
  2. Legacy `divorce` (`player.lose_partner()`) cleared `player.partner` without ending a `migrate_v2`-recorded union edge, which would resurrect the ex-spouse on the next `sync_legacy_partner` load — `service._end_stale_marriage_union` now ends that stale union edge on command/resolve divorce.
  3. A royal-born spouse of a foreign reigning sovereign was categorically excluded from consort status — `_is_active_consort` now grants consort office to any spouse of a birthright royal (and to a royal-born spouse of the reigning sovereign) across kingdom lines while preserving home birthright.

## 4. Files touched (all A-owned)

- **New:** `src/game/features/royalty/{__init__,state,catalogue,authority,lifecycle,projection}.py`; `tests/test_game_m12_royalty.py`; this report.
- **Edited:** `src/game/features/family_graph/{graph,transitions}.py`; `src/game/coordinator.py` (newborn parentage + relation-death reconcile); `src/game/service.py` (envelope migration, `_validate_profile`, `_new_game` origin, `_state["royalty"]`, post-command/resolve union + membership reconcile); `docs/collab/00-STATUS.md` (my row only).

## 5. Verification (real objects, `TMPDIR=~/.lifesim-tmp`)

- **New suite:** `tests/test_game_m12_royalty.py` — **11 tests, 11 passed on each of `PYTHONHASHSEED=0, 1, 42`**. Covers empty migration, undo-safe counter rollback via the real snapshot seam, validation, F0 primogeniture (biological + adopted + deceased/renounced/exiled branches + age changes never reordering), candidate diagnostics + override/fallback/vacant-crown selector, title-uniqueness corruption, once-only backfill, all 3 catalogue kingdoms + creator retry + typed-400 payloads, public `plan_wedding` → `resolve_decision` → `divorce` consort lifecycle, cross-house union + event-death widowhood, and newborn/adopted ordinals.
- **Cross-owner Batch 1 integration:** `test_rules_royalty_b1.py` + `test_web_m12_royalty.py` + `test_game_m12_royalty.py` → **21 passed, 3 skipped** (C's 3 skips are explicitly guarded Batch 2/3 tests awaiting `eligibility`/`visit_household`/`designate_heir`).
- **Surrounding regressions:** `test_game_m12_royalty` + `test_game_m25_codex_fixes` + `test_game_events` + `test_game_v2_undo` + `test_game_phase_resume` + `test_game_m4_social` + `test_game_m11_fame` → **110 passed, 41 subtests passed, 3 failed subtests** in `CodexFixes::test_v3_offer_creation_guards_both_ages_through_yearly_service` — reproduced **identically on pristine `HEAD`** via a temporary `git archive HEAD` checkout (non-royal parenting offer guard; unrelated to Batch 1).
- `py_compile` and `git diff --check` clean; all new files within the 130-char line limit (`flake8` is not installed in `.venv`).

## 6. Handoffs / next batches

- **B / D:** `state.royalty` and creator `royal_origin` are live on real `GameService`; `royal_origin` still needs B's `web/server.py` POST whitelist entry (Batch 1 B item 1). For Batch 3 tests, note that writing `kingdoms[kid]["designation"]` directly is superseded by the Batch 3 `designate_heir` applier.
- **Later batches (not in Batch 1 scope):** `eligibility`, `visit_household`, `designate_heir`, duties/rest, allowance hook, crown-estate M5 isolation, abdication/exile/return, and crown transition on death remain for Batches 2–3 under Claude's explicit release.

---

## Follow-up — exported frozen seams + live C dispatch (2026-12-19, no commit)

B/C found that C's `royalty_specs` / `apply_action` adapters returned `[]` because three frozen A seams were not yet exported. Implemented exactly those 3 items and verified C's existing `GameService.command` dispatch end to end.

1. **`eligibility(env, person, action_id, payload)`** (`src/game/features/royalty/eligibility.py`, exported from `royalty/__init__.py`):
   - Pure query returning `{enabled, reason, known_costs: []}`; never mutates or mints occurrences; unknown catalogue ids return `enabled: False` rather than raising; unknown `action_id` raises `ValueError`.
   - `royal_household_visit`: 18+ adult gate + 1-age-year cooldown (`VISIT_COOLDOWN_REASON`), residence-agnostic per ruling 15. Specs evaluate with `confirmed: True`; `confirmed: False` returns `CONFIRM_DESIGNATE_REASON`.
   - `royal_designate_heir`: reigning adult sovereign outside regency; explicit-null revoke gated on an existing designation; self-designation refused; candidate checked through the shared `_crown_block_reason`. The 4 later-batch action ids return an honest disabled `"not available yet"` result.
2. **`designate_heir(env, sovereign, *, person_id, confirmed, occurrence=None)`** (`src/game/features/royalty/appliers.py`):
   - Strict bool `confirmed` (`ValueError` → 400 on missing/non-bool; `PermissionError` → 409 on explicit `False`), unknown `person_id` → `ValueError` (C maps unknown ids to 404 at the boundary), and full eligibility/stale-reign recheck before any mutation or counter mint.
   - Free ($0, zero ledger legs); idempotent re-set returns `{changed: False, designation}` without duplicating audit rows; set/change/explicit-null revoke append to the reign's capped `audit` + `designation_history`. Never touches private wills, title holders, assets or allowance.
3. **`visit_household(env, person, kingdom_id, *, occurrence=None)`** (`src/game/features/royalty/appliers.py`):
   - Rechecks `eligibility` (raises `PermissionError` before any mutation/draw), lazily establishes a visited kingdom's single reigning sovereign on first encounter (never on reads/migration; `assert_title_uniqueness` enforced), and introduces ONE bounded adult royal relative (`Partner` with `status=0`, age ≥ 18, stored in canonical `env["social_people"]` so `people_by_id` / `get_person_view` / relationship commands address them without making them the player's blood relative). Parents/children and the reigning host are excluded as romantic introduction targets.
   - Records the age-keyed 1-year cooldown + `introduced_npc_ids` (bounded by `ENCOUNTER_MAX_NPCS = 4`) and `occurrences[occ]`; zero cash, follower or attraction grants.

**End-to-end confirmation via `GameService.command`:**
- C's previously guarded `RoyaltyLiveEngineTests` (`test_visit_specs_and_command_residence_agnostic_and_cooldown`, `test_ordinary_life_gets_visit_specs_not_member_controls`, `test_option_a_designate_specs_and_revoke_flow`) now **run unskipped and PASS**.
- Added 2 multi-seed real-object suites in `tests/test_game_m12_royalty.py::Batch1FollowUpTests`:
  - Ordinary 22-year-old → `royal_household_visit` command → person-view opens the introduced royal NPC → undo rolls back cooldown/introduced list → minor spec/dispatch share the exact 18+ reason → marry the encountered NPC via public `plan_wedding` + `resolve_decision` → player becomes `consort` by marriage; immediate second visit refused 409 with `VISIT_COOLDOWN_REASON`.
  - `royal_designate_heir` command matrix: missing/`1` `confirmed` → 400, `confirmed: False` → 409, unknown person → 404, marriage-only spouse → 409; set → idempotent re-set → change to a 10-year-old niece → stale former-sovereign command → 409 before mutation → explicit-null revoke restores default primogeniture → minor/regency sovereign specs disabled + command 409 with `ADULT_DESIGNATE_REASON`.

**Checks:** `test_game_m12_royalty.py` (13) + `test_rules_royalty_b1.py` (10) + `test_web_m12_royalty.py` (3) → **26 passed, 0 skipped on each of `PYTHONHASHSEED=0, 1, 42`**. Fast regressions (`test_game_phase_resume.py`, `test_game_v2_undo.py`, `test_game_m11_fame.py`) → **37 passed + 3 subtests**. `py_compile`, `git diff --check` and the 130-char line check are clean. Remaining Batch 2/3 work (duties/rest, allowance, crown estates, abdication/exile/return, crown transition on death) is untouched.
