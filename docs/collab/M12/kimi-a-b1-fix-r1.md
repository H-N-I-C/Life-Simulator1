# Kimi A (t11) — M12 Batch 1 Fix Round 1 (Codex review)

**Date:** 2026-12-19 · **Source:** `docs/collab/M12/codex-b1-review.md` (CHANGES REQUESTED, findings #1 P1, #2 P2, #3 P2 — all Owner A). **Scope:** only the 3 findings; A-owned files only; no commit.

## 1. P1 — Royal children (birth + adoption) now derive birthright from canonical parentage

- **Root cause:** `_reconcile_royalty_lifecycle` stamped parentage edges/ordinals for new children, but `reconcile_membership` only reconciled marital status, leaving adopted/born royal children with `membership == None` and omitted from `succession_order`.
- **Fix (`src/game/features/royalty/lifecycle.py`, `coordinator.py`):**
  - `reconcile_membership` now checks canonical `biological`/`adoptive` parentage edges first: a living person with a birthright royal parent gains a `"birth"` member row (`birthright: True`, parent's `kingdom_id`/`house_id`) plus their own fresh `lives[pid]` counters (`APPROVAL_START = 50`). Marriage-only spouses never confer inherited birthright, and existing birthright records are never overwritten.
  - `reconcile_household_memberships` now sweeps all reachable family members (not only the player + partners + existing rows), covering NPC royal grandchildren as well.
  - `coordinator.run_turn` calls `reconcile_membership(env, child.person_id)` at the `newborn_seen` birth step, so biological newborns receive membership in the same year phase; public adoption/adoption-rename resolves reconcile through `_reconcile_royalty_lifecycle`.

## 2. P2 — Cross-kingdom remarriage moves a former marriage-only consort and preserves history

- **Root cause:** `reconcile_membership` only reactivated an existing marriage-entry record when `rec["kingdom_id"]` matched the new spouse's kingdom, leaving a divorced Aldenreach consort stuck as `"Former consort"` after marrying a Norvale royal.
- **Fix (`src/game/features/royalty/lifecycle.py`, `state.py`, `projection.py`):**
  - A non-birthright member whose prior consort marriage has ended (`departed_age` set, or no longer an active consort) and who now has an active union with a birthright royal of a different kingdom moves to the new spouse's `kingdom_id`/`house_id`, resets `joined_age`, clears `departed_age`/`courtesy_style`, and appends the prior marriage to `rec["former_marriages"]` (`{kingdom_id, house_id, entry_route, joined_age, departed_age}`).
  - `state.py` validates/normalizes `former_marriages` (default `[]`), and `royalty_view["exit_status"]["line"]` surfaces prior courtesy marriages in display copy. Independent royal birthrights are untouched.

## 3. P2 — Royal origin initializes ONE coherent parental household

- **Root cause:** `Player.__init__` always creates a default ordinary Mother/Father pair (`player.py:80-103`). `initialize_royal_origin` overwrote `player.parents` and appended the royal pair without removing the default pair from `player.relations`, yielding 5 people with duplicate mother/father roles in People and the Legacy tree.
- **Fix (`src/game/features/royalty/lifecycle.py:initialize_royal_origin`):** before adding the royal sovereign + consort, remove the just-generated default `Parent` objects from `player.relations` and reset `player.parents = {}`. No graph edges, journal entries or policy profiles ever reference the discarded pair (creation runs before `_stamp_all_profiles` and before the stored creation response), and no extra RNG draws are consumed. People roles, `player.parents`, canonical parentage, and `family_tree` all agree on exactly 3 people (player + royal mother + royal father); creator retry stays byte-identical.

## Public repro tests (real objects + fresh-service reload)

Added `CodexFixRound1Tests` (3 tests × 3 simulation seeds = 9 runs) in `tests/test_game_m12_royalty.py`:
1. **#1 public adoption + real birth:** Aldenreach royal life (age 25, $100k, school cleared) dispatches `adoption {}` → resolves `adopt` → resolves `keep_name` via `GameService.command`. After a **fresh `GameService` reload**, the adopted child has `birthright=True`, `entry_route="birth"`, default approval 50, the canonical adoptive edge with `birth_order=0`, `succession_order == [player, child]`, and an eligible designation candidate row; the marriage-only consort remains excluded. Also verifies a real coordinator `family_events` birth (`is_pregnant` fixture) grants the newborn birthright + succession place after reload.
2. **#2 divorce → cross-kingdom remarriage:** ordinary adult visits Aldenreach → public `plan_wedding`/`resolve_decision` → public `divorce` → disclosed age-23 advance → visits Norvale → public wedding to the introduced Norvale royal. After reload, `membership` projects **Norvale / House Orveth, `office="consort"`**, `former_marriages` holds the exact Aldenreach record (`joined_age: 22, departed_age: 22`), and `exit_status.line` notes the former Aldenreach consort marriage.
3. **#3 single parental household:** seed-7 Aldenreach origin returns exactly **3 people** with roles `["father", "mother", "player"]`; `player.relations`, `player.parents`, the 2 parentage edges and `family_tree` nodes (`self` + 2 `parent`) all agree after fresh reload, and same-request creator retry is byte-identical.

## Verification (`TMPDIR=~/.lifesim-tmp`)

- `test_game_m12_royalty.py` (16) + `test_rules_royalty_b1.py` (10) + `test_web_m12_royalty.py` (3): **29 passed on each of `PYTHONHASHSEED=0, 1, 42`**.
- Surrounding batch (`test_game_phase_resume`, `test_game_v2_undo`, `test_game_m11_fame`, `test_game_m25_birth_replay`, `test_game_m25_conception`, `test_game_m25_partner_sync`): **58 passed + 5 subtests passed** — identical to pristine `HEAD`. (One earlier run hit a transient year-end `decision_offer` pending after `baby_naming` in `test_n2_reconsume_never_steals_next_pregnancy_draw`; the test passes standalone and the full batch re-run matched HEAD 58/58. Non-royal saves perform zero royalty RNG draws.)
- `py_compile`, `git diff --check`, and the 130-char line check are clean. No B/C/D files modified; no commit.
