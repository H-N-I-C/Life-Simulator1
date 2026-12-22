# M12 Batch 2 fix round 2 — Kimi C (Codex rereview-r1 remaining C gaps)

Date: 2026-12-19. Scope: ONLY the two C-owned integration gaps from `docs/collab/M12/codex-b2-rereview-r1.md` (the remaining parts of #2 and #3). C-owned files only (`src/menus/rule_actions.py`, `tests/test_rules_royalty_b2.py`); no A/B files edited; no commit. A's concurrent `decline_duty` alignment landed at 19:05 while C worked and was verified live before final runs.

## Gap 1 — Active-participation gate for official domain ops + ALWAYS-free `decline_duty` exit

**Changes in `royalty_op_eligibility(env, person, value, occurrence=None)` and `_royalty_domain` (`src/menus/rule_actions.py`):**
- **`scrutiny_start` (official scrutiny op):** now calls **A's `engine.is_active_household_member(env, pid)`** (exported on `src.game.features.royalty`) instead of `membership(env, pid) is not None`. A marriage-only former consort gets `(False, "only active royal household members face official royal scrutiny")` — the **exact string A's `start_royal_scrutiny` raises** in `scrutiny.py`. Like A's bridge applier, an already-recorded bridge `occ` (via `royal_scrutiny_scandal_id`) is treated as a completed replay before the active gate. Missing `is_active_household_member` seam fails closed with a typed reason, never enabled.
- **`duty` (official duty op):** still delegates to A's `engine.eligibility(..., "royal_duty", payload)` (A's `_duty_gate` already uses `is_active_household_member` and returns `INACTIVE_DUTY_REASON`), now with replay-aware `occurrence` pass-through (see Gap 2). Former consort -> `(False, INACTIVE_DUTY_REASON)`. `rest` likewise delegates to A's `eligibility` (`INACTIVE_REST_REASON`). Command specs (`royalty_specs`) and command handlers already called `A.eligibility` — unchanged and consistent.
- **`decline_duty` (free decline / let-it-pass exit) — Claude's ruling applied:** `royalty_op_eligibility` now returns **`(True, None)` unconditionally** for `{"op": "decline_duty"}` — ALWAYS enabled, even for a former marriage-only consort (and regardless of active membership), because it is a pure zero-effect no-op exit. In `_royalty_domain`, the branch calls A's aligned `decline_duty(env, player, duty_id=value.get("duty_id"), occurrence=occ)` and returns `([], [])` (zero money, zero stat/approval/budget deltas). A landed its aligned pure no-op `decline_duty` during this fix (`duties.py` 19:05 — returns the zero-delta dict with NO membership gate and no mutation), so C's temporary fallback was removed and C calls A's clean seam directly. Serve and resolve now agree for former consorts.

## Gap 2 — Trusted server occurrence reaches replay-aware authority before fresh gate

- `royalty_op_eligibility` gained optional Python-only keyword **`occurrence=None`** (NOT a key in `value`, NOT an action spec field, NOT a command payload key).
- In `_royalty_domain`, trusted `occ = occurrence_id if isinstance(occurrence_id, str) and occurrence_id else None` is computed **before** the pre-gate and passed as `royalty_op_eligibility(env, player, value, occurrence=occ)`. `occurrence_id` comes from C's server-only domain dispatch (`_resolve_event_v3` supplies `f"{pending['id']}:royalty"`); the `value` effect itself never carries it.
- For `op == "duty"`, `royalty_op_eligibility` puts `"occurrence": occ` into the internal `engine.eligibility(env, person, "royal_duty", {"duty_id": did, "occurrence": occ})` call **only when `occ` is a non-empty server string**. A's `_duty_gate` checks `st["occurrences"][occurrence]` BEFORE the budget/active gates: a matching completed `(kind="duty", person_id, duty_id)` returns `enabled: True`, while a conflicting reuse of that key returns `enabled: False` with A's conflict reason (`"that royal occurrence was already used for a different action"`), which C's pre-gate turns into a typed `RuleError("not_allowed", reason)` before any mutation. Only after this replay-aware pre-gate does `_royalty_domain` call `A.perform_duty(..., occurrence=occ)`, which replays the stored result without touching stress/budget.
- Serve-time gate in `events.py:instantiate3` continues calling `royalty_op_eligibility` with `occurrence=None` (a freshly offered option evaluates fresh-action eligibility — never client-supplied replay keys).
- **Occurrence never exposed in client payloads (verified by existing tests still passing):**
  - Public `cmd_royal_duty` keeps strict `_strict_payload(("duty_id",))` → any client `occurrence` key gets 400 `invalid_input` (tested in `test_strict_payload_400_codes`).
  - `_v3_validate_royalty_value` allowed key sets exclude `"occurrence"` → any `occurrence` inside event `effects.royalty` fails `validate_event3` (tested in `test_royalty_domain_validation_rejects_bad_shapes`).
  - `royalty_specs` duty specs expose `duty_id` inline only; `assetPayloadOf` sends `{duty_id}`.

## Required regression tests (`tests/test_rules_royalty_b2.py`, new class `RoyaltyFixRound2IntegrationTests`)

All on real objects, no mocks/stubs in committed tests:

1. **`test_former_consort_event_serve_and_public_free_decline_resolve`**
   - Public `GameService.new_game` ordinary adult (seed 7, age 25/money disclosed fixture) → **public `royal_household_visit`** `{kingdom_id: "aldenreach"}` → A's real introduced NPC id → disclosed mutual-engagement fixture (same fields as A's `_visit_and_marry`, never royalty membership) → **public `plan_wedding`** → **public `resolve_decision`** on an enabled `venue:` option → real active consort (`is_active_household_member` True).
   - **Public `divorce`** command → **fresh `GameService` reload**: `membership` non-null (historical record kept), `office is None`, `courtesy_style` True, `birthright` False, `is_active_household_member` False.
   - Asserts `royalty_op_eligibility` directly: `decline_duty` → `(True, None)`, `scrutiny_start` → `(False, "only active royal household members face official royal scrutiny")`, `duty` → `(False, INACTIVE_DUTY_REASON)`.
   - Disclosed inline v3 template (3 choices: `royal_duty` duty op, `scrutiny_start` op, `decline_duty` walk-away) validated with `validate_event3` and served via **real `EventEngine.instantiate3`** → options projected exactly `[(False, INACTIVE_DUTY_REASON), (False, scrutiny_reason), (True, None)]` (matches official gates disabled, free exit enabled — unlike pre-fix all-enabled lie).
   - Stores pending, reloads through fresh `GameService`, and calls **public `GameService.command("resolve_decision")` on the free decline option** → succeeds, `env["pending"]` becomes `None`, money/stress/approval/duty_used unchanged (all 0 deltas), and zero scandals created.

2. **`test_domain_duty_replay_after_budget_exhaustion_and_reload`**
   - Applies `open_community_kitchen` once through **`ra._royalty_domain`** with trusted `occurrence_id="srv-duty-occ-1"` (stress 50→54, approval 50→55, `duty_used` 1; disclosed direct domain-boundary calls used because a public pending resolves once by design — same boundary Codex's repro invoked).
   - Consumes the remaining 2 adult duty slots through the same `_royalty_domain` under 2 distinct occurrence keys → `duty_used == 3` (budget exhausted); saved.
   - **Fresh `GameService` reload:** fresh gate with no occurrence returns `(False, DUTY_EXHAUSTED_REASON)`, while gate with `occurrence="srv-duty-occ-1"` returns `(True, None)` (pre-gate replay recognition).
   - Calls `_royalty_domain` again with the **same** `occurrence_id="srv-duty-occ-1"` on the exhausted reloaded envelope → **succeeds** (returns `(events, [])`, `money == []`) instead of refusing with exhaustion; `duty_used` stays 3, stress, approval, money and total `occurrences` count all unchanged; re-saved and reloaded on a second fresh `GameService` to confirm persisted state unchanged.
   - Conflicting reuse of the completed occurrence key with a **different** `duty_id` (`host_civic_reception`) raises typed `RuleError` (`code == "not_allowed"`, message containing `"already used for a different action"`) with zero state/budget/stress change.

Also fixed a test-only `setUp` `request_id` (`self.id() + "-create"` exceeded `service.command`'s request-id length cap for the longer new method names) to a short deterministic sha1 prefix (`create-<10 hex>`) — harness-only string, no production behavior touched.

## Verification

- **Negative check (in-memory monkeypatch of pre-fix `royalty_op_eligibility` ignoring `occurrence` and using `membership is not None`, no files edited):** BOTH new tests **FAIL without the fix**:
  - former-consort test fails on `(True, None) != (False, 'only active royal household members face official royal scrutiny')`;
  - replay test fails on `(False, 'you have completed your royal duties for this year...') != (True, None)`.
- `tests.test_rules_royalty_b2` now **20 tests (0 skipped)**; with `test_rules_royalty_b1` = **30 tests OK on each of `PYTHONHASHSEED=0, 1, 42`**.
- A-side regression bundle after A's 19:08 test-file update settled: `test_game_m12_yearly` (10, including A's own `test_b2_fix_r2_former_consort_free_event_exit_and_occurrence_gate` and replay/conflict test) + `test_game_m12_royalty` + `test_game_phase_resume` + `test_game_v2_undo` = **41 tests, 41 OK**. (One earlier transient `KeyError: 'act'` in A's test at ~19:07 was caused by A editing `test_game_m12_yearly.py` concurrently — A's mtime 19:08:04 — and passes cleanly on the settled file.)
- `py_compile` clean, `git diff --check` clean, no lines > 130 chars in touched files.

## Self-check (`docs/collab/00-SELF-CHECK.md`)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock). — Real `GameService` visit/wedding/divorce/commands and real `EventEngine.instantiate3`/`resolve_decision` + A's appliers; mocks used ONLY in an uncommitted negative-check script.
- [x] Each fix has a test that FAILS without the fix (say how you checked). — Verified both new tests fail under an in-memory pre-fix `royalty_op_eligibility` (exact AssertionErrors recorded above).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. — Gate changes are pure reads with no RNG; domain calls take passed `rng`; `PYTHONHASHSEED` 0/1/42 all green.
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. — Client `occurrence` still rejected at command (400) and event-schema (`EventValidationError`) boundaries; conflicting server occurrence reuse refused with typed `RuleError("not_allowed")` before mutation.
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). — Domain returns `money=[]` always; replayed duty returns A's stored deltas with zero new money/stress/budget legs; decline no-op moves $0 and is asserted unchanged in balance/stress/approval.
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id(). — All membership/active/replay lookups pass `person.person_id` (`pid`); test reads NPC by `introduced_npc_ids[-1]` person_id match, never list index for identity.
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). — No new schema; tests reload via fresh `GameService(self.svc.save_dir)._load` and `get_state` before public resolve and after replay.
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. — Served option `enabled`/`reason` now match exact resolve outcomes for former consorts: official duty/scrutiny disabled with A's exact refusal strings and declined at resolve identically; free `decline_duty` enabled at serve and succeeds at resolve.
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. — Official ops use A's `is_active_household_member` (via A `eligibility` for duty and direct call for scrutiny start); former consort still cannot perform duty or trigger official scrutiny at domain resolve (A's appliers also recheck).
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). — Core fix target: former consort's free `decline_duty` walk-away is always enabled and proven to resolve cleanly via public `resolve_decision`, clearing `pending` at $0 with zero deltas.
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. — Only `src/menus/rule_actions.py`, `tests/test_rules_royalty_b2.py`, and docs/status touched. Re-read A's live `eligibility.py`, `duties.py`, `authority.py`, `scrutiny.py` and `__init__.py` before and after A's 19:05–19:08 concurrent writes; A/B files untouched.
- [x] No probability or balance changes beyond the agreed bug fixes. — Gate/occurrence routing only; duty numbers and budgets unchanged.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values. — 30 B1+B2 tests pass on `PYTHONHASHSEED=0, 1, 42`; 41 A-regression tests pass.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. — Unticked: n/a (C backend domain gates/adapters only; no UI files edited).
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place. — Explicit divorce-to-former-consort and exhausted-budget/same-occurrence states forced deterministically; full B2 suite (including finding #1 private home and copy polish tests) re-run green across 3 seeds.

## Birth journal

Queued polish task (after fix round 2 above; 2026-12-19, no commit, no A files touched by C). **C's copy helper is DONE and PASSING; both birth journal strings themselves are emitted in A-owned files — exact files/lines and drop-in patches below for Claude to route to A (PENDING A edit).**

### Reproduced cause (real `GameService.new_game` with `royal_origin: {"kingdom_id": "aldenreach"}`, country `"Australia"`)

The live envelope has two consecutive birth entries (plus the same snapshot inside `env["creation"]["response"]["journal"]` / `journal_feed`, because creation response is snapshotted right after):
- `journal[0]` (kind `"birth"`): `"I was born into House House Vaelen of Kingdom of Aldenreach."`
- `journal[1]` (kind `"birth"`): `"Ada Lee was born in Australia."`

Why both happen — **both emitters are A-owned**:
1. **`src/game/features/royalty/lifecycle.py:181-185`** (A-owned, inside `initialize_royal_origin`):
   `service._journal(env, "birth", f"I was born into House {cat['house_label']} of {cat['label']}.", ...)`.
   `cat` comes from A's `catalogue.kingdom_row(kid)` reading C's `origin_blueprint`, where `cat['house_label']` is already the full `"House Vaelen"` (so prepending `"House "` doubles it to `"House House"`) and `cat['label']` is `realm_label` = `"Kingdom of Aldenreach"` (so `"of {label}"` becomes `"of Kingdom of"`).
   - C deliberately did **not** rename C's `houses.json`/`kingdoms.json` labels or blueprint `house_label`/`realm_label` to work around A's f-string: `house_label` (`"House Vaelen"`) and `realm_label` (`"Kingdom of Aldenreach"`) are legitimate full display labels consumed by A's `identity.house_label` and C's `creator_kingdom_options()`; mutating them would break other cards.
2. **`src/game/service.py:2312-2316`** (A-owned `_new_game`, runs unconditionally right after the `if profile.get("royal_origin") is not None:` origin block at lines 2299–2306): writes `self._journal(env, "birth", f"{player.name} was born" + (f" in {env['country']}." if env["country"] else "."), ...)`. For royal-born lives the player's economic `country` key is still `"Australia"` by design (Claude ruling 15: kingdom labels never replace economic country keys), which produces the contradictory `"Ada Lee was born in Australia."` narrative line.

### C-side fix landed (PASS now)

Added `royal_birth_journal_line(kingdom_id)` to C-owned `src/game/content/royalty/__init__.py`:
- Builds from `house(k["house_id"])["label"]` (already `"House Vaelen"`; only prepends `"House "` if absent) and the **short** kingdom label `k["label"]` (`"Aldenreach"`, not `realm_label`).
- Returns exact copy: `"I was born into House Vaelen, the royal family of Aldenreach."` (also Norvale/Orveth and Caelmere/Sorelle); raises `ValueError` for unknown kingdom; touches no state or country keys.
- Real test added (`DutyAndEstateCatalogueTests.test_royal_birth_journal_line_clean_single_house_and_kingdom` in `tests/test_rules_royalty_b2.py`): exact strings for all 3 kingdoms, no `"House House"`, no `"of Kingdom of"`, no `"Australia"`, `ValueError` on bad id.

### Route to A — exact two edits (PENDING A; C files untouched outside `content/royalty`)

1. **A edit 1 — `src/game/features/royalty/lifecycle.py:181-185`** (use C's helper so copy stays C-authored):
   ```python
   if service is not None:
       from src.game.content.royalty import royal_birth_journal_line
       service._journal(
           env, "birth",
           royal_birth_journal_line(kid),
           [pid, sovereign.person_id, consort.person_id])
   ```
2. **A edit 2 — `src/game/service.py:2312-2316`** (suppress ordinary country birth line for royal-born lives; `env["creation"]["response"]` is snapshotted after this block so creation journal/journal_feed are automatically clean too):
   ```python
   if profile.get("royal_origin") is None:
       self._journal(
           env, "birth",
           f"{player.name} was born"
           + (f" in {env['country']}." if env["country"] else "."),
           [p.person_id for p in self._walk_people(player)])
   ```
   Note: skipping ONLY this redundant narrative line leaves `env["country"]` / `player.country` economic key `"Australia"` intact per ruling 15, and ordinary non-royal new lives keep their exact existing `"{name} was born in {country}."` line.

Once A applies both edits, expected public verification: royal-born `new_game` has `[e["text"] for e in env["journal"] if e["kind"] == "birth"] == ["I was born into House Vaelen, the royal family of Aldenreach."]` (one birth line total) while ordinary `new_game` still has its single `"… was born in Australia."` birth line. Not asserted in C's suite yet because both emission sites are A-owned and unlanded at report time (honest PENDING, not claimed as end-to-end fixed).

### Birth journal verification (C-side done portion)

- `tests/test_rules_royalty_b2.py` + `tests/test_rules_royalty_b1.py` = **31 tests OK on `PYTHONHASHSEED=0, 1, 42`** (21 B2 incl. new helper test, 10 B1).
- `git diff --check` clean; no lines > 130 chars in touched C files.

### Rest spec stress chip + status re-check (ACTIVE batch with B3 release, 2026-12-19)

- Section `## Birth journal` was already appended above (lines 70–121 of this file; Claude's prompt noted it from an earlier snapshot). Status re-checked just now: A's two file edit sites (`src/game/features/royalty/lifecycle.py:181-185` and `src/game/service.py:2312-2316`) are **still unmodified** (mtimes 18:22 and 17:40 respectively), so the end-to-end journal integration remains **PENDING A** with the exact 2-edit snippets in the section above; C's `royal_birth_journal_line(kid)` helper remains live and tested.
- **Rest spec stress effect exposed like duty chips — DONE (PASS):** `royal_rest` spec in `royalty_specs` (`src/menus/rule_actions.py`) now carries inline structured ints **`stress_delta`** (`-A.REST_STRESS_RELIEF` = `-8`) and **`approval_delta: 0`**, plus verbatim **`effects: ["-8 stress"]`** formatted from `stress_delta` (`"%+d stress"`), on BOTH the enabled and once-year-exhausted disabled rest specs. `description` copy unchanged.
  - Cross-checked with Node against B's real `normalizeAction` + `dutyEffectChips` on a real `GameService.get_state` `royal_rest` spec: returns chip list **`['-8 stress']`** immediately with B's current code (no B edit needed); B also has `stress_delta: -8` available as an int. Verified in `test_specs_members_only_and_nonmember_commands_refused` (`stress_delta == -eng.REST_STRESS_RELIEF`, `approval_delta == 0`, `effects == ["-8 stress"]`) — `test_rules_royalty_b2.py` 21 tests pass.
