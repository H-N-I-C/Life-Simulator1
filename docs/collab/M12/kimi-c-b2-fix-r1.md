# M12 Batch 2 fix round 1 — Kimi C (Codex finding #1, P1)

Date: 2026-12-19. Scope: ONLY Codex finding #1 (`codex-b2-review.md` §1, owner C). Findings #2 and #3 are A-owned and untouched by C (A applied its own engine fixes concurrently; C's adapters already delegate to A's shared `eligibility` and pass `occurrence` through to A's appliers). No commit. A's defensive sink guards are retained (verified still passing).

## Root cause

C's legacy private-home helper `_owned_home(state)` matched any `status == "owned"` home regardless of `office_held` or owner, and `owner_id is None` on crown-estate records (`office_held: True`) passed C's private-owner checks in `cmd_rent_out_home` and `business_specs`. Once A's real annual hook materialized C's two Aldenreach crown homes per kingdom, they appeared first in `assets.homes` dict order and:
- tripped `_buy_home_gate` into `"you already own a home"` (disabling every `buy_home` spec and refusing public `buy_home`);
- produced an enabled `sell_home` offer targeting the first crown record (shadowing any real private home in singleton `cmd_sell_home`);
- produced enabled `rent_out_home` offers whose dispatch fell through C's owner check to A's `invalid_input: no such home`.

## Fix (all in C-owned `src/menus/rule_actions.py`)

1. **`_owned_home(state, person=None)`:** now skips `status != "owned"` and any `h.get("office_held")` record; when `person` is supplied also requires `h.get("owner_id") in (None, person.person_id)` (private-owner check, excludes other owners' homes). `person` is optional so any external 1-arg caller keeps working and still gets `office_held` exclusion.
2. **All three `_owned_home` callers pass the person:**
   - `_buy_home_gate`: `_owned_home(_assets_state(env), person)` — crown estates no longer block `buy_home` specs or dispatch.
   - `cmd_sell_home`: `_owned_home(_assets_state(env), p)` — singleton sell helper can never select a crown record ahead of a private home.
   - `asset_specs`: `owned = _owned_home(state, p)` — `sell_home` spec is emitted only for a real private home.
3. **`cmd_rent_out_home` dispatch pre-check:** now requires `status == "owned" and not home.get("office_held") and home.get("owner_id") in (None, pid)` — crown rentals refuse cleanly at C's gate with typed `not_allowed` (HTTP 409, `"you do not own that home"`) BEFORE A's business engine is called, leaving crown `rental` state untouched.
4. **`business_specs` `rent_out_home` loop:** skips `office_held` records as well as non-`owned`/`rental`/`tenancy` rows and rows not privately owned (`owner_id not in (None, pid)`), so crown estates never get an advertised landlord offer. (`end_rental` specs/dispatch only match homes with `rental.status` `let`/`advertised`, which crown records can never acquire once `rent_out_home` is sealed.)

A's lower sink guards (`assets/state.py:_require_owner`, `rentals.py:_owned_home`, `office_held` net-worth/upkeep/inheritance/will exclusions, and C's `_owned_asset_ids` will pre-gate) are unchanged and still pass.

## Real-object public repro test (no stubs)

Added to `tests/test_rules_royalty_b2.py` (`RoyaltyFinanceEstateTests.test_codex_seed7_crown_estates_never_block_or_pollute_private_homes`):
- Uses the exact **seed-7** `royal_origin: {"kingdom_id": "aldenreach"}` life through real `GameService.new_game`; disclosed initial fixture only sets `age = 25`, `grades = None` (clears school per `Player.is_in_school`) and `money = 1_000_000` — **no asset, office or payout injection**.
- Advances **one real public year** via `GameService.command("age_up", {})` and drains `pending_decision`s through public `resolve_decision` until none remain (same public pattern as A's `test_game_m12_yearly.py` `_drain_year`). A's real coordinator `annual_hook` creates **both** crown estates (`Vaelen Hall`, `Pinewatch Lodge`) from C's live `estates.json`; asserts both `office_held` records are `status == "owned"`, `owner_id is None`, and `_owned_home` returns `None` (no private home).
- Asserts public `available_actions` now has `buy_home` `rural_cottage` **enabled with `reason is None`**, **zero `sell_home` specs** and **zero `rent_out_home` specs** (pre-fix all three fail).
- Public `rent_out_home` command against a crown `asset_id` refuses typed **409 `not_allowed`** and leaves the crown record with no `rental` and unchanged `crown_estate_rows`.
- Public `buy_home {"home_id": "rural_cottage"}` **succeeds** with both crown estates present. Crown records were inserted first into `assets.homes` (so they sit first in dict order), yet `_owned_home` returns the new **private** home (`h_3`), private `assets_view` has 1 owned private home, public state has **exactly 1 enabled `sell_home`** for `Rural cottage` (not Vaelen/Pinewatch) and **exactly 1 enabled `rent_out_home`** whose `asset_id` is the private home's id (none for crown ids).
- Public `sell_home {}` **sells only the private home**: no owned private home remains in `assets_view`, while both crown records still exist with `status == "owned"`, `office_held == True`, original labels and identical `asset_id`s in `crown_estate_rows`.

Negative check (in-memory monkeypatch of only `_owned_home` back to the old `status == "owned"` loop, no files edited): the new test **FAILS immediately** on `_owned_home` returning `{'asset_id': 'h_1', 'label': 'Vaelen Hall', ..., 'office_held': True}` (`AssertionError ... is not None`), and pre-fix gate logic additionally fails the `buy_home` enabled assertion with `"you already own a home"` and the empty `sell_home`/`rent_out_home` list assertions.

## Verification

- `tests.test_rules_royalty_b2` now **18 tests** (0 skips); combined with `test_rules_royalty_b1` = **28 tests PASS on each of `PYTHONHASHSEED=0, 1, 42`** (re-run sequentially after A finished its concurrent 18:57 writes; all 3 seeds clean).
- M5/M10 asset/business regression bundle (`test_assets_content`, `test_business_content`, `test_game_m10_business`, `test_game_m5_arrears`, `test_game_m5_assets`, `test_game_m5_codex_p1`, `test_rules_asset_actions`, `test_rules_business_actions`, `test_rules_m5_events`): **134 tests OK**.
- A's suites after C's fix: `test_game_m12_yearly`, `test_game_m12_royalty`, `test_game_phase_resume` — **24 tests OK**.
- `git diff --check` clean, `py_compile` clean, no lines > 130 chars in touched files.
- Note: one earlier seed-42 batch run transiently failed while A was mid-write at 18:57 (`authority.py`/`duties.py`/`eligibility.py`/`__init__.py` mtimes at 18:57:02–18:57:32); re-run on the settled files passes all 3 seeds cleanly.

## Self-check (`docs/collab/00-SELF-CHECK.md`)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock). — Real `GameService` new_game/age_up/command/get_state and real A asset/royalty engines; mock used ONLY in an uncommitted negative-check script to prove the test fails under the old helper.
- [x] Each fix has a test that FAILS without the fix (say how you checked). — Verified by in-memory monkeypatch of `_owned_home` (fails on crown record returned) plus direct Codex-observed pre-fix failures on the `buy_home` enabled/reason and empty `sell_home`/`rent_out_home` assertions.
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. — Pure read filters only (no RNG); public year drain picks first enabled option deterministically like A's test helper; 3 hash seeds verified.
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. — Crown `rent_out_home` now gives typed `RuleError("not_allowed")` → HTTP 409 with clean message instead of falling through to A's `invalid_input` or KeyError.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). — Buy/sell still route through A's `acquire_home`/`sell_asset` ledger authorities; C posts no extra home legs; crown estates never billed.
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id(). — `person.person_id` used for private-owner checks and `_owned_asset_ids`; test reads asset ids from real engine-returned rows (labels checked only for display-copy assertion).
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). — No schema change; every step reloads envelope via `GameService._load` and public `get_state` after real saves.
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. — `buy_home` spec enabled/reason now match `_buy_home_gate` at dispatch; `sell_home`/`rent_out_home` specs only appear for records whose dispatch succeeds the same ownership rules.
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. — Both spec gates AND `cmd_sell_home`/`cmd_rent_out_home` dispatch gates exclude crown records server-side; A's lower guards retained as second layer.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). — Royal with crown estates is no longer locked out of private housing and never offered a self-refusing sale/rent action; year-drain helper leaves `pending_decision` None.
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. — Only `src/menus/rule_actions.py`, `tests/test_rules_royalty_b2.py`, and `docs/collab/` report/status touched. No A (`src/game/features/**`, `service.py`) or B/D files edited.
- [x] No probability or balance changes beyond the agreed bug fixes. — Ownership/spec filtering only; home prices, mortgage math and existing `"you already own a home"` singleton-private-home rule unchanged.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values. — 28 B1+B2 tests pass on `PYTHONHASHSEED=0, 1, 42` on settled tree.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. — Unticked: n/a, C backend gates/specs only; B's assets/rental DOM checks belong to B.
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place. — Deterministic real-year crown-estate materialization via public `age_up` + fixed-seed 7 profile; verified crown-first dict ordering explicitly; B1 and all 134 M5/M10 tests re-run green confirming earlier fixes intact.

## Copy polish

Queued follow-up from Claude (2026-12-19, after finding #1 fix above; no commit, C-owned files only). Applies to all three polish items.

### (1) Warm one-sentence duty descriptions + structured effect fields

- **`src/game/content/royalty/duties.json`:** all 8 `description` strings rewritten as ONE warm flavour sentence (validated in tests: exactly 1 period at end, no `"Counts as"`, no `"money"` text — the old `"Counts as one yearly duty; no money is spent."` sentence is gone from every row). Mechanical effect/cost text is no longer stuffed into prose.
- **`royalty_specs` (`src/menus/rule_actions.py`):** `royal_duty` spec `description` is now **verbatim `d["description"]`** only (no `"Effects from the duty catalogue: ..."` suffix and no appended youth-note sentence). Every duty spec now also exposes inline structured integer fields **`approval_delta`** and **`stress_delta`** (the catalogue values, int type asserted) plus a verbatim **`effects`** label list `["%+d approval", "+4 stress"]` (`["+5 approval", "+4 stress"]` style, formatted server-side from those same ints).
- **Why both `approval_delta`/`stress_delta` and `effects`:** Claude asked for the structured `approval_delta`/`stress_delta` fields; B's live `web/static/adapter.js:normalizeAction` already forwards `a.effects` and B's `royalty.js:dutyEffectChips` already renders `effects` labels verbatim (never regex-parsing `description`) — while `normalizeAction` builds an explicit literal that would DROP unknown top-level fields like `approval_delta` until B maps them. Supplying both means B's current code renders clean effect chips immediately with zero B edit required, and B also has the raw ints available if it wants to switch `dutyEffectChips`/`normalizeAction` to format chips straight from `approval_delta`/`stress_delta` (and drop `effects` reliance). `known_costs` still comes verbatim from A's `eligibility` (`[]` for $0 duties) and `assetPayloadOf` still sends `{duty_id}` only.
- **Verified cross-language on real specs (no stubs):** generated real `royalty_specs` via `GameService.get_state` for an adult royal member, ran the JSON through B's real `normalizeAction` + `dutyEffectChips` in Node — 5 adult specs returned, e.g. `Open a community kitchen` -> chips `['+5 approval', '+4 stress']`, `description` is the clean single flavour sentence, and `approval_delta: 5, stress_delta: 4` present.

### (2) Youth-only supervised duties hidden from adults (and adult-only hidden from youths)

- **Rule:** `royalty_specs` now filters `content.duties()` by cohort before calling A's `eligibility`: `if (d["min_age"] < 18) != viewer_youth: continue` where `viewer_youth = p.age < 18` and the member branch (`if m:`) is unchanged. So **adults (18+) are offered only the 5 adult duties** (`min_age: 18`, never the 3 supervised youth-only ones), and **youth royal members (<18) are offered only the 3 supervised youth duties** (with A's `enabled`/`reason` per row, so below-`min_age` youth rows still explain `age_reason` and budget-exhausted rows carry A's `DUTY_EXHAUSTED_REASON`). Ordinary non-members still get zero `royal_duty` specs.
- **Contract check / citation (no contract requires otherwise):**
  - `docs/collab/M12/00-kickoff.md` §7: *"Youth duties are optional, supervised and age-appropriate."* Hiding youth-only supervised duties from adults matches age-appropriate cohort presentation rather than offering adults disabled child duties.
  - `docs/collab/M12/03-contracts-C.md` §C2 pins the spec shape (`id/category/label/inputs/enabled/reason/known_costs`), the single A `eligibility` authority for emitted specs, and *"Disabled choices carry the same reason"* for choices C does emit — it does **not** require emitting every catalogue row for every viewer or advertising youth-only rows to adults. Spec visibility is distinct from enforcement: `A.eligibility` and `A.perform_duty` still enforce `min_age`/`supervised` server-side, and C's youth test explicitly confirms a 12-year-old's direct public `GameService.command("royal_duty", {"duty_id": "open_community_kitchen"})` still refuses typed **409** even though that spec is not advertised to youths.

### (3) Repeated estate explanatory lines trimmed to one card-level line

- **C-side (`royalty_finance_lines`):** `estate_lines` previously concatenated `service_label`, each row's `use_line`/`residence_line` (deduped strings) and `private_note_line` — up to four overlapping maintenance/office-ownership notes. It now returns **exactly one card-level explanatory line**: `[view["estates"]["private_note_line"]]` (`"Office-use crown estates never count as personal net worth or inheritables."`, or `[]` when A omits it), with `lines = allowance_lines + estate_lines`. No per-row `use_line`/`residence_line` or duplicate `service_label` is emitted in `estate_lines`. Test asserts exact equality and that `service_label` is not repeated there.
- **Cross-owner note (files untouched):** B's current `royalty.js:financesCard` already renders estate rows as ONLY name, `use_line` and value and puts `service_label` and `private_note_line` once at card level — B's `web_v2_royalty_dom.mjs` asserts `private_note_line` appears exactly once and rows contain no `residence_line` text (confirmed: **60 DOM checks pass**). A's `estates.py:crown_estate_rows` still includes identical per-row `residence_line` (`CROWN_UPKEEP_NOTE`) strings in the `royalty_view.estates.rows` payload; C leaves A's payload untouched (A/B own that projection/render pair — B already hides it). Flagged for A only if A also wants the raw payload slimmed.

### Copy polish verification

- `tests/test_rules_royalty_b2.py` (18 tests, updated assertions for copy/fields/cohort/single-line note, plus youth hidden-but-server-refused 409 check and structured chip label parity): combined B1+B2 = **28 tests OK on `PYTHONHASHSEED=0, 1, 42`**.
- `node tests/web_v2_royalty_dom.mjs` — **60 checks passed** (B's chip-label + card-level estate checks green with C's design).
- Real C specs -> B `normalizeAction`/`dutyEffectChips` cross-check run via Node ESM (output shown above, temporary JSON file in `/tmp` deleted after run).
- `tests.test_rules_m5_events` + `tests.test_rules_menus` pass; `git diff --check` clean; no lines > 130 chars in touched files.
