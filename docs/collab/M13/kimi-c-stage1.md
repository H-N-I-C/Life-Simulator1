# M13 Stage 1 report — Kimi C (pane t15)

Scope checked: contract §C against the real code. No code written.

## A. Exact seams (verified with file:line)

### A.1 Home/rent NEW quotes (must go through `offer_price`)
Today home/rent quotes go through the **assets content tier quote**, NOT
`local_price` and not any places accessor. All of these are C-owned and
must call `offer_price(env, person, base, kind)`:

- `src/menus/rule_actions.py:4394-4395` — `_rent_gate`: `home_deposit` + `home_rent`
- `src/menus/rule_actions.py:4410` — `_buy_home_gate`: `home_price` (also drives the mortgage deposit/principal math at 4415 and 4423)
- `src/menus/rule_actions.py:4490,4493` — `cmd_rent_home`: rent passed to `engine.rent_home(rent_per_year=...)`, deposit money entry
- `src/menus/rule_actions.py:4525-4530` — `cmd_buy_home`: price → deposit/principal/rate/payment → `engine.acquire_home(price=..., funding=mortgage...)`
- `src/menus/rule_actions.py:4766-4767` — `asset_specs` rent advertisement (Deposit / Rent per year known_costs)
- `src/menus/rule_actions.py:4778-4783` — `asset_specs` buy advertisement (price + fees known_costs)

The underlying accessors are `src/game/content/assets/__init__.py:89-98`
(`home_price`, `home_rent`, `home_deposit` = rent × deposit_months/12 —
deposit scales with rent, so quote the rent first and derive the deposit
from the quoted rent, never re-quote).

### A.2 EXISTING home/rent billing (must NOT change)
- `src/game/features/assets/phase.py:100` — yearly rent billed via `local_price`
- `src/game/features/assets/phase.py:91` — home upkeep via `local_price`
- `src/game/features/assets/phase.py:114,139` — other possession costs via `local_price`
- `src/game/features/business/rentals.py:15,80` — landlord rent records
- Mortgage/loan repayments: `src/game/features/assets/state.py` (`_scheduled_payment`, loans dict)

This matches ruling 6: `places.local_price` (`src/game/features/places/residence.py:46`) stays as-is; `offer_price` is the separate new-quote authority.

### A.3 Other quote paths NOT in §C scope (flagging so nobody "helpfully" adds them)
- Pets: `src/game/features/places/pets.py:144` (new purchase, via local_price)
- Business startup: `src/game/features/business/business.py:74-77` (via local_price)
- Cars/possessions: `rule_actions.py:4473,4797,4808` (tier quote only)
- New loans: `cmd_take_loan` (`rule_actions.py:4554`) — amount is **player-chosen** between product min/max (4563); there is no fixed "quote" to multiply. Contract's "new loans" effect needs a ruling: recommend skipping personal loans in M13 (out of §C scope) or capping the max by the multiplier. Default: skip, note in history reason only.

### A.4 Job salary — contract misses one call site
Contract §A names `careers/core._sample_salary` (`src/game/features/careers/core.py:567`, call sites 642 and 694). But the legacy "Find a Job" flow samples its own salary:
- `src/menus/rule_actions.py:216-219` — `sample_job_offer` (C-owned), used at `rule_actions.py:1145` to build the stored `job_offer` decision.

Downturn must scale BOTH, or the advertised job market won't change in the
legacy path. This is C's seam; A handles the careers feature's two sites.

### A.5 Events: loading + condition leaf
- File drop-in works: `load_event_files` (`src/game/events.py:120-160`) loads every `.json` in `src/game/content/events/`; `schema_version: 3` files are validated by `validate_event3`. No registration change needed for `m13_world.json`. Contract correct here.
- v3 condition dispatch: `src/game/events.py:1790` (`_v3_node`); the allowed-kind set is `V3_CONDITION_KINDS` at `events.py:203-255`. A `world_state` leaf must be added to that set AND handled in `_v3_node`.
- Do NOT add it to the legacy `requires` clause evaluator (`events.py:920-975`) — legacy conditions stay untouched; `m13_world.json` is v3-only.

### A.6 Content package
`src/game/content/world/` needs an `__init__.py` with strict loaders in the
house style (see `src/game/content/assets/__init__.py:26-42`: cached `_load`,
schema_version check, raising a `WorldDataError`). Contract says "strict
loaders" but doesn't name the error type or the schema_version convention;
use `schema_version: 1` and a `WorldDataError`, mirroring `AssetsDataError`.

## B. Contract §C: wrong or missing

1. **Missing: `sample_job_offer` seam** (see A.4).
2. **Missing: reason-line surfacing from C's specs.** §B says B renders `reason_line` where jobs/homes are quoted, but C's `asset_specs` produces the `known_costs` B renders. We need a agreed accessor, e.g. `price_note(env) -> str | None` in the world package, which C's specs attach (new field, e.g. `condition_note`) and B renders verbatim. Proposal, needs freeze.
3. **Ambiguous: "new loans"** (see A.3). Recommend: no personal-loan multiplier in M13.
4. **Under-specified: `offer_price` signature vs tier quote.** §A says `offer_price(env, person, base, kind)` = `local_price × snapshot`. Today home quotes are tier-quoted (`assets_content.quote`) and do NOT include the city multiplier at all. If `offer_price` multiplies the current `home_price(h, country)` result by the snapshot, the snapshot applies on top of the tier quote — city multiplier still absent (unchanged from today). That is the least invasive reading and keeps spec/dispatch parity trivially; confirm at freeze.
5. **`world_state` leaf shape not specified.** Proposal: `{kind: "world_state", "state": "downturn"}` or `{kind: "world_state", "in": ["downturn", "recovery"]}`, read from `env["world"]["state"]`, absent env → False (never creates). Mirrors `residence` (`events.py:1998`) / `asset_state` leaves.
6. Event count/coverage in §C is fine, but add: every `m13_world.json` event must set `min_age` AND `once_per_lifetime` deliberately (kickoff ruling 11) — make the loader test assert both keys exist per event, not just validate.

## C. Open question 2 (A/C): new quotes vs existing billing

New quotes: `rule_actions.py:4394,4395,4410,4490,4493,4525,4766,4767,4778` (homes/rent/deposit; §C owns), `careers/core.py:642,694` + `rule_actions.py:216/1145` (salaries), business demand/market drift `src/game/features/business/market.py:74-86` (A owns).
Existing billing: `assets/phase.py:91,100,114,139`, `business/rentals.py:15,80`, loan schedules in `assets/state.py`, `assets/loans.py:144`. Do not touch.

## D. Open question 3 (C): condition leaves `world_state` should copy

Copy the **read-only single-value probe** pattern, two nearest models:
- `residence` leaf — `events.py:1998`, delegates to A's read-only accessor, absent → False (`residence_matches`, `residence.py:28`).
- `asset_state` / `owns_business` (M10) — read envelope, compare field, absent → False.

Implementation shape: leaf handler in `_v3_node` doing
`state = (env.get("world") or {}).get("state")` then equality/`in` check;
no RNG, no writes, no `ensure_world` (selector runs before the clock hook
on old saves — creating state at read time would violate migration-once).
Add `"world_state"` to `V3_CONDITION_KINDS` (`events.py:203-255`).

## E. Build order (small batches, each test-covered)

1. **Content**: `src/game/content/world/__init__.py` + `start_years.json` + `conditions.json`, strict loaders; tests `tests/test_rules_world_content.py` (schema, bounds 0.80–1.25, weights sum, durations).
2. **Leaf**: `world_state` in `V3_CONDITION_KINDS` + `_v3_node` + tests (each state matches/doesn't, absent env → False, no write).
3. **Events**: `m13_world.json` (≥16: downturn layoff/cut-hours/family worries, recovery, boom rival-offer/overpriced-home, under-13 child's-eye); tests: loaders, every option resolves at $0, `min_age`/`once_per_lifetime` present, age-true text.
4. **Quote adoption**: `offer_price` in the 8 home/rent seam sites (gates, cmds, specs) with deposit derived from quoted rent; add `condition_note` to specs per agreed accessor; parity tests spec==dispatch across all four states plus neutral.
5. **Salary + layoff**: downturn scaling in `sample_job_offer` (stored offers unchanged), layoff event resolves with a free path; regression test that an existing salary/tenancy is untouched across a downturn.

Waiting for the Stage 2 release from t7 before touching code.
