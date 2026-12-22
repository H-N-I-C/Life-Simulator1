# Kimi C — M12 Batch 1 (identity): C report

Scope: **only the three released C items** — (1) kingdom/house catalogues,
(2) royal-born origin + household-visit encounter adapters, (3) title/relationship
specs incl. `royal_designate_heir` Option A. Contracts FROZEN v1 read (`01`–`03`,
`freeze-notes.md`, `claude-stage1-rulings.md` items 1–15). No commit.

Files touched (C-owned only):
- `src/game/content/royalty/__init__.py` (new)
- `src/game/content/royalty/kingdoms.json` (new)
- `src/game/content/royalty/houses.json` (new)
- `src/menus/rule_actions.py` (`ACTION_IDS`, `action_specs` both branches,
  `apply_action` dispatch branch, Batch 1 royalty block after `fame_specs`)
- `tests/test_rules_royalty_b1.py` (new, C's `tests/test_rules_*.py`)
- `docs/collab/00-STATUS.md` (my row) and this report.

## 1. Kingdom / house catalogues (ruling 15 mapping)

3 original kingdoms and houses (approved labels Aldenreach/House Vaelen,
Norvale/House Orveth, Caelmere/House Sorelle). Each kingdom row maps to **one
existing country key and that country's existing default/capital city id** —
specifically the first city of that country in `places.cities()`, the exact rule
`src/game/features/places/state.py` `creator_country_city` uses for the existing
default residence:

| `kingdom_id` | `label` / `realm_label` | House (`house_label`) | `country` (existing key) | `capital_city_id` (existing default city) |
| --- | --- | --- | --- | --- |
| `aldenreach` | Aldenreach / Kingdom of Aldenreach | `vaelen` / House Vaelen | `Norway` | `northern_capital` |
| `norvale` | Norvale / Kingdom of Norvale | `orveth` / House Orveth | `Switzerland` | `alpine_town` |
| `caelmere` | Caelmere / Kingdom of Caelmere | `sorelle` / House Sorelle | `Australia` | `harbour_city` |

No new city ids created; `country` values are existing M5 `economy_tiers`-valid
city country strings, and kingdom labels never overwrite `country`. Each row
also carries `custom` (household custom), `scrutiny_pressure`, `summary`
(narrative identity) and `house_label` (verified consistent with `houses.json`
by the loader — A's `features/royalty/catalogue.py` reads `row["house_label"]`
and `row["house_id"]` and `capital_city_id` directly from C's `kingdom()`).
`houses.json` rows carry `label`, `surname`, a 8-name authored `name_pool` and
`house_note`. Loader checks schema_version 1, unique ids/surnames, house FK
uniqueness (one house per kingdom), non-empty display strings, country == city
country, capital == default city, and rejects real royal-house names via a
blocklist (`RoyaltyDataError`, a `ValueError`).

Published read functions for A and B:
- `kingdom(kid)`, `kingdoms()`, `house(hid)`, `houses()` — A's `catalogue.py`
  already calls `kingdom(kid)` and interoperates cleanly (verified live).
- `creator_kingdom_options()` -> `[{"kingdom_id", "label" (realm_label),
  "house_label", "summary"}]` for B's pregame `GET /api/royalty-kingdoms`
  (B adds the route and the `web/server.py` `royal_origin` POST whitelist).
- `validate_origin_payload(payload) -> kid` and `origin_blueprint(kid)` (item 2).

## 2. Royal-born origin + household-visit adapters

- **Royal-born origin:** A owns `_new_game` creation (`lifecycle.validate_royal_origin`
  + `initialize_royal_origin`), consuming C's `kingdom()` row via A's
  `catalogue.py`. C supplies `validate_origin_payload` (strict `{kingdom_id}`)
  and `origin_blueprint(kid)` (returns kingdom/house labels, surname,
  `country`, `capital_city_id`, custom, copy of `name_pool`) for A's origin
  blueprint/naming use if desired. Verified through REAL `GameService.new_game`:
  `{"royal_origin": {"kingdom_id": "norvale"}}` creates birth membership
  (`entry_route == "birth"`, `birthright == True`, `is_sovereign == False`),
  non-null `state.royalty`; retry with the same `request_id` returns the same
  game with no duplicate relatives/members; ordinary default saves stay
  ordinary (`membership None`, `state.royalty None`); unknown `kingdom_id` is
  `GameError invalid_input` status **400** (A's `_validate_profile` hook).
  Note for A: A's origin keeps player `country` as the profile `country` key
  (e.g. `Australia`); C never writes a kingdom label into `country`.
- **Household visit command `cmd_royal_household_visit`** (payload strict
  `{kingdom_id}`): validates `kingdom_id` exists in C's catalogue -> calls
  `A.eligibility(env, p, "royal_household_visit", {"kingdom_id": kid})` (if not
  enabled -> `RuleError("not_allowed", el.reason)` -> **409**) -> calls frozen
  `A.visit_household(env, p, kid)` (translates `PermissionError`->`not_allowed`,
  `ValueError`->`invalid_input`). **Residence-agnostic:** C adds NO residence
  check anywhere in handler or spec (ruling 15). **Free decline / non-coercive
  entry:** A's frozen `visit_household` is a one-step non-pending applier
  returning `{person_id, created, visit_occurrence}` — there is no pending
  modal to leave stranded. C's command posts **zero `money_entries`**, writes
  one honest first-person journal line (with the introduced NPC's `person_id`
  appended to event `person_ids` for People navigation, and never a raw id in
  the text), forces no romance/marriage, and states in both journal text and
  spec `description` that the introduction carries no courtship obligation —
  walking away / not pursuing is free and courtship continues only through
  ordinary consensual relationship commands. The optional spec itself costs
  $0 and is never forced on the player. **Dependency:** runs end-to-end once A
  exports `eligibility` and `visit_household` (see §4 below).
- **Visit specs:** `royalty_specs` emits one `royal_household_visit` spec per
  kingdom for ordinary (non-member) lives (and members generally via A's gate),
  `category: "royalty"`, inline `kingdom_id`, `inputs: []`, `known_costs` from
  A, `enabled`/`reason` verbatim from A's `eligibility`, article-free label
  (`"Visit Aldenreach's royal household"`) and free-visit description including
  custom flavour.

## 3. Title / relationship specs — `royal_designate_heir` Option A + command

- **`royalty_specs` (pure read)** is appended to BOTH school and adult branches
  of `action_specs` (per frozen C pinned text) and returns `[]` cleanly if A's
  royalty module or required read seams aren't published yet (never breaks
  `get_state` on pre-A or partial-A trees; never turns a missing authority into
  enabled).
- **Option A designation specs** (only emitted when `membership.is_sovereign`
  and `kingdom_id` — non-sovereigns get no irrelevant member-only tiles):
  - Candidate pool: `A.designation_candidates(env, kid)`, keeping ONLY rows
    with `eligible is True` (Claude ruling / freeze-notes: C filters `eligible`;
    marriage-only spouses excluded by A).
  - Current designee OMITTED: reads current designated `person_id` from
    `A.royalty_view(env)["designation"]` (`person_id` when non-null — works
    even if `valid` is currently False) and skips that candidate.
  - One spec per remaining candidate: repeated `id: "royal_designate_heir"`,
    inline **`person_id: <pid>` and `confirmed: True`** (top-level spec keys for
    B's action-id payload branch), `inputs: []`, `known_costs: []`,
    `enabled`/`reason` from `A.eligibility(..., {"person_id": pid, "confirmed": True})`,
    and authored `description` (Claude ruling 3: free/change/revoke, crown +
    office + crown estates together at succession if still eligible else
    primogeniture, private will/playable heir untouched).
  - Revoke spec: added ONLY when a designation exists (`current_pid is not None`),
    same command `id: "royal_designate_heir"`, inline **`"person_id": None`
    explicitly present as a key** plus `confirmed: True`, `inputs: []`,
    `known_costs: []`, `enabled`/`reason` from `A.eligibility` with explicit
    `person_id: None`, and `description` explaining return to birth-order
    primogeniture without removing birthright. No second command id and no
    candidate list in A's projection (ruling 2).
- **`cmd_royal_designate_heir` strict boundary (matches frozen C codes):**
  - Payload must have EXACT keys `{"person_id", "confirmed"}` -> missing
    `person_id` is **400 `invalid_input`** (never a revoke) and extra keys 400.
  - Missing/non-bool `confirmed` -> **400 `invalid_input`**; explicit
    `confirmed: False` -> **409 `not_allowed`**.
  - `person_id` must be non-empty string or `None` -> else **400 `invalid_input`**.
  - Non-null `person_id` looked up via `_find_person` -> unknown person raises
    `RuleError("not_found")` -> **404**.
  - Pre-checks `A.eligibility(..., confirmed=True)` (False -> **409
    `not_allowed`** with A's reason) then calls frozen
    `A.designate_heir(env, p, person_id=pid, confirmed=True)` (omits `occurrence`
    so A mints its undo-safe `next_num` counter per ruling 8), translating
    `PermissionError`/`ValueError` to typed `not_allowed`/`invalid_input`.
    Posts NO C money legs. Returns first-person journal text stating the real
    crown/private distinction; `person_ids` includes target pid for navigation.

## Batch scope guard (ruling 14 advertised = executable)
Only Batch 1's TWO command ids (`royal_household_visit`, `royal_designate_heir`)
were added to `rule_actions.ACTION_IDS` and `_ROYALTY_SELF_ACTIONS`, and
`royalty_specs` only advertises those two. `royal_duty`, `royal_rest`,
`royal_abdicate`, `royal_request_return` are NOT advertised here — they belong to
Batch 2 duty/finance adapters and Batch 3 exit/return specs (ruling 6 payloads
noted for then: `royal_rest` calls A's distinct `rest` seam, abdicate/return take
inline `{kingdom_id, confirmed: true}`). `events.py` domain/leaf/input plumbing
and event families are likewise NOT in Batch 1 and untouched.

## 4. A dependencies & notes for A (files A owns — C did NOT edit them)
1. **Seams C consumes on `src.game.features.royalty` package namespace:** at
   report time A's package exports `membership`, `succession_order`,
   `designation_candidates`, `effective_successor`, `royalty_view`,
   `validate_royal_origin`, `initialize_royal_origin`, `reconcile_membership`,
   etc., and A's real `_new_game` origin creation + real `initialize_royal_origin`
   already run against C's catalogue. **Not yet exported (grep at report time):**
   `eligibility`, `visit_household`, `designate_heir`. C's `royalty_specs`
   requires `eligibility` plus `membership`/`designation_candidates`/
   `royalty_view` and returns `[]` until present; C's visit/designate handlers
   require `eligibility` + `visit_household`/`designate_heir` and raise typed
   `not_available` until A exports them. Once A exports those names on the
   package `__init__.py`, the 3 skip-gated integration tests in
   `tests/test_rules_royalty_b1.py` automatically run without edits.
2. **Determinism flag for A (`src/game/features/royalty/lifecycle.py`):** A's
   `initialize_royal_origin` currently draws sovereign/consort ages via
   `from random import randint` (process-global `random`) — flagging for A to
   switch to the saved/seeded creation stream so byte-identical undo/replay and
   creator determinism (ruling 15) hold. C did not touch A's file.
3. **Catalogue interop verified:** A's `validate_royal_origin` and real
   `initialize_royal_origin` ran cleanly against C's live JSON and `kingdom()`,
   and A's `membership`/`royalty_view`/`designation_candidates` return keys
   match C's spec field reads (`is_sovereign`, `kingdom_id`, candidate
   `person_id/label/relationship_label/eligible`, `designation.person_id`).
4. **B integration reminders (B's files, per B frozen contract):** B's
   action-id-keyed payload builder for `royal_designate_heir` must preserve
   `person_id` by key presence so explicit `null` survives, plus `confirmed:
   true`; render `spec.description` in the confirm panel and A's
   `designation.reason_line` as card intro; single `category: "royalty"` keeps
   tiles out of generic Activities dispatch (B's frozen plan handles both).

## Verification (PASS / PENDING honest status)
- **PASS** `python3 -m unittest tests.test_rules_royalty_b1` — **10 tests: 7 PASS,
  3 SKIPPED** (skipped only because A's `eligibility`/`visit_household`/
  `designate_heir` package exports haven't landed; PENDING on A export, then
  must run PASS — not counted as passed here). Same 10 tests (7 pass/3 skip)
  under `PYTHONHASHSEED` 0, 1, 42.
  - Real tests passing now: 3 catalogue/ruling-15/blueprint tests, 2 real
    `GameService.command` boundary tests (400/404/409 codes, missing vs null
    `person_id`, non-bool/explicit-false `confirmed`, extra keys, unknown
    person, bad kingdom), 2 real creator `new_game` origin tests (birth
    membership, `state.royalty` projection, idempotent retry, ordinary
    default, unknown origin 400).
- **PASS** surrounding regressions `tests.test_rules_fame_actions` (22 OK with
  Batch 1 block loaded), `tests.test_rules_menus` (7 OK).
- **PASS** in-process C-only spec smoke (throwaway process, temporary
  `ra._royalty_engine` swap, nothing committed): Option A filtering of
  `eligible: False`, current-designee omission, revoke presence/null key and
  `confirmed` inline keys all verified. Also A's real `initialize_royal_origin`
  + `membership` verified directly on C's live catalogue.
- **PASS** `python3 -m py_compile` on all touched Python files and
  `git diff --check` (clean). No commit made.

## Self-check (00-SELF-CHECK.md)
- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock). (Committed tests stub nothing; one throwaway shell check used an in-memory spec-gate stub only to sanity-check pure formatting pre-A-export and is not part of the suite.)
- [x] Each fix has a test that FAILS without the fix (boundary codes, missing-vs-null `person_id`, Option A omission/eligibility filter and ruling-15 city mapping asserted directly; live A-engine flows PENDING A exports).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (C adds zero RNG draws; flagged A's lifecycle global `randint` for A.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. (Strict key sets, bool type checks, unknown kingdom 400, unknown person 404.)
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (Visit and designation post no C money entries — both free per rulings; A posts any own legs.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id(). (Spec `person_id` inline ids; names only for display labels/text.)
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (No C state fields; C pure catalogue + specs; A's envelope backfill exercised on every test save/load.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (`known_costs` from A on visit; `[]` on free designation; `enabled`/`reason` from A `eligibility` and re-checked in handlers before A appliers.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. (A `eligibility` pre-check + A applier recheck + C sovereign filter.)
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (Visit is optional $0 non-pending command; free decline = walk away / not pursuing; revocation free.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing. (`rule_actions.py` C regions only; A files untouched.)
- [x] No probability or balance changes beyond the agreed bug fixes. (Catalogue text/labels/mapping only; numbers come from A's constants/rulings.)
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — C backend Batch 1; B consumes C specs/`creator_kingdom_options()`.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
