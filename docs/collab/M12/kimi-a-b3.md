# Kimi A (t11) — M12 Batch 3 (succession & exits): implementation report

**Date:** 2026-12-19 · **Scope:** the 3 released Batch 3 items per FROZEN v1 contracts + the user's designated-heir amendment + Claude's rulings. A-owned files only; no commit.

## 1. Crown / death / continuation transaction (`transition.py` + lifecycle hooks)

- **Shared selector transaction `reconcile_crown(env, kingdom_id, *, cause, occurrence=None)`:**
  1. Revalidates the outgoing reign's `(sovereign_id, office_generation)` designation via the pure `effective_successor` authority: still-eligible designee → `basis="designated"`; otherwise absolute primogeniture → `basis="default"` (with the exact `fallback_reason` when a designation was bypassed because the designee died, renounced or was exiled); no eligible claimant → `basis="none"` (vacant crown, `sovereign_id=None`).
  2. Atomically updates the kingdom: `sovereign_id`, `office_generation + 1`, `regency` (`True` iff the new holder is under 18), and clears `designation` — archiving the outgoing choice into `designation_history` and the immutable `transitions` audit row so the next reign never inherits it. Crown-estate use rights follow the office automatically because crown homes stay institutional (`office_held: True`, `owner_id: None`).
  3. `assert_title_uniqueness` runs before returning; `cause="death"` is idempotent while the sovereign is still alive.
- **Hook points (all A-owned):**
  - Player death (mortality, terminal auto/choice events, and public surrender) funnels through `service.stamp_death_record` — now calls `reconcile_crown_for_deceased` BEFORE `finalize_life` and before the `continue_as` picker.
  - NPC sovereign deaths: both `coordinator._mortality_phase` and `service._apply_event_death` call `reconcile_crown_for_deceased`, backed by a defensive dead-sovereign check in `yearly.annual_hook`.
- **Private will / playable continuation kept strictly separate:** `rule_actions.eligible_successors` (living children) and M8 wills are untouched; the crown never auto-selects the playable heir, and `inherit_assets` never transfers `office_held` crown estates.

## 2. Under-18 regency, cleared once at 18

- When a minor (`age < 18`) accedes, `kingdom["regency"] = True` and `regency_cleared_generation = None` (`royalty_view["regency"]` explains the non-playable supervised regency). The minor sovereign cannot designate/revoke an heir or abdicate (specs disabled + typed 409).
- **`clear_regency_on_adulthood(env, service)`** runs in the `relations_age` annual-hook slot (`coordinator.py`): once the sovereign reaches 18, it clears `regency` ONCE guarded by `regency_cleared_generation == office_generation` and journals the coming-of-age line once — with NO office re-award and NO extra allowance (the age-keyed `m12:allowance:{kid}:{pid}:age18` seam pays at most one grant that year).

## 3. Abdication + authored exile / return (`appliers.py`, `eligibility.py`, `projection.py`)

- **`abdicate(env, person, *, kingdom_id, confirmed, occurrence=None)`:** strict boolean `confirmed` (400 on missing/non-bool, 409 on explicit `False`); rechecks reigning adult sovereign outside regency; permanently sets `renounced=True` on the abdicator ONLY (children's birthrights intact), advances the crown ONCE through the shared selector, and releases office residence at **$0**. Free (zero ledger legs).
- **`set_exile(env, person, *, kingdom_id, occurrence=None)`:** authored-consequence applier ONLY (no voluntary self-exile command). Marks `exiled=True` + `exiled_at_age` (suspending active claim/designee eligibility while retaining birthright and private property); an exiled sovereign advances the crown once (`cause="exile"`).
- **`request_return(env, person, *, kingdom_id, confirmed, occurrence=None)`:** free, confirmed, gated on `exiled` and `age - exiled_at_age >= 1`. Clears `exiled` to restore FUTURE claim/designee eligibility only — never unseats the incumbent, never revives an archived designation, and grants no back-pay. Permanent abdication (`renounced`) is not undone by return (ruling 12).
- **$0-safe housing fallback (`_release_office_residence`):** writes the kingdom's existing default `city_id` directly into `places.residence` when leaving the crown capital — never calling paid `move_residence` (which enforces `$500+` `min_cash` and closes the player's job). Private homes, tenancies, pets, debts and ordinary employment stay intact.
- `eligibility` now serves `royal_abdicate` and `royal_request_return`; C's landed `cmd_royal_abdicate` / `cmd_royal_request_return` adapters and specs consume them directly. `royalty_view` projects transition basis + fallback reason in `history` and exile/abdication `exit_status` (`state_label`, `return_line`, `housing_line`).

## 4. Real-object tests (`tests/test_game_m12_succession.py`, 7 tests × 3 seeds)

- **Two consecutive transitions + vacant crown:** F0 dynasty → K0 designates B → public event-death transfers crown/office/palace to B (`designated`, generation 1→2, designation archived) → B dies → default primogeniture A (2→3) → all branches renounced → vacant crown (`basis="none"`); `assert_title_uniqueness` and institutional estate ownership hold across fresh reloads.
- **Ineligible designee fallback + archived choice:** B exiled before K0's death → crown falls back to A with the exile fallback reason in `history`; B's permitted return after 1 year never unseats A or revives K0's archived designation.
- **Public player surrender + `continue_as`:** adult sovereign with a private will naming their child and a designated sibling → public `surrender` double-confirm moves the crown to the sibling at `stamp_death_record`, while the playable picker lists ONLY the child and `continue_as` transfers private assets separately.
- **`age_up` NPC sovereign death + undo/redo byte parity:** forced K0 mortality during real `age_up` (class-level `Parent.death_check` patch, pickle-safe) transitions to B; fresh-service reload matches, `undo_year` restores K0 + generation 1 + designation, and redo reproduces the post-death projection byte-identically.
- **Minor regency clear-once:** 16-year-old A1 inherits under regency (abdication/designation refused); a real 17→18 `age_up` clears regency once with one journal line and ≤1 age-18 allowance; re-running the clear seam is a no-op.
- **$0 public abdication:** typed 409 on `confirmed: False`; confirmed abdication at $0 posts zero legs, renounces only the abdicator, passes the crown to their child, preserves salary/employment, and refuses `royal_request_return`.
- **Authored exile + return cooldown:** sovereign exile advances the crown once; same-year return spec disabled + 409; after 1 year public `royal_request_return` succeeds with zero back-pay and never unseats the incumbent.

## 5. Verification (`TMPDIR=~/.lifesim-tmp`)

- A Batch 1 (16) + Batch 2 (10) + Batch 3 (7) + C Batch 1/2 + B web suites: **67 passed on each of `PYTHONHASHSEED=0, 1, 42`**.
- Surrounding regressions (`test_game_phase_resume`, `test_game_v2_undo`, `test_game_m11_fame`, `test_game_m8_legacy`, `test_game_m25_birth_replay`): **65 passed + 5 subtests passed**.
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No B/C/D files modified; no commit. Remaining: Batch 4 consolidation + C's narrative event families wiring `set_exile` into authored consequences.

---

## Birth journal — queued polish landed (2026-12-19, no commit)

Applied C's exact two A-side edits from `kimi-c-b2-fix-r2.md` (`## Birth journal`):
1. `src/game/features/royalty/lifecycle.py:initialize_royal_origin` now emits C's verbatim `royal_birth_journal_line(kid)` — e.g. `"I was born into House Vaelen, the royal family of Aldenreach."` — eliminating the doubled `"House House Vaelen of Kingdom of Aldenreach"` prefix.
2. `src/game/service.py:_new_game` now emits the `"{name} was born in {country}."` line only when `profile.get("royal_origin") is None`, removing the contradictory `"born in Australia"` line for royal-born lives while leaving `env["country"]` (the economic country key, ruling 15) untouched. Because `env["creation"]["response"]` is snapshotted after this block, the creation-response `journal` / `journal_feed` automatically carry the same single clean birth entry.

**Test:** added `RoyalBirthJournalTests` in `tests/test_game_m12_succession.py` — verifies the exact single C-authored birth line across all 3 kingdoms (Aldenreach/Vaelen, Norvale/Orveth, Caelmere/Sorelle), consistency with the stored `creation.response` journal, preservation of `env["country"] == "Australia"`, byte-identical creator retry + fresh-service reload, and the unchanged `"Ada Lee was born in Australia."` line for ordinary non-royal lives.

**Checks:** `test_game_m12_succession` (8) + `test_game_m12_yearly` (10) + `test_game_m12_royalty` (16) + `test_rules_royalty_b2` + `test_rules_royalty_b1` → **65 passed on each of `PYTHONHASHSEED=0, 1, 42`**. `py_compile` and `git diff --check` clean.
