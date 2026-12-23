# M13 Stage 1 — Kimi A (engine) contract check. 2026-12-22

No code written. Contract §A checked against the real tree. Line numbers on
current `dev` (pre-M12-commit state).

## Answer to open question 1 — is `year_start` a safe clock seam?

**Yes.** `year_start` is the only phase that is guaranteed to execute exactly
once per completed-or-interrupted year:

- `coordinator.py:17-27` — `PHASE_ORDER` starts with `year_start`;
  `run_turn` (coordinator.py:605+) walks it from the persisted cursor and
  **skips any phase in `turn["done"]`** (coordinator.py:627-631). The done
  marker is written even when a pending interrupts the year
  (coordinator.py:776-778), so a mid-year reload + resolve never re-enters
  earlier phases.
- The only phase that re-runs on resume is `decision_offer` via
  `_keep_phase` (coordinator.py:765-771) — it is queue-draining only, and
  `year_start` never sets `_keep_phase`.
- Turn identity: `rule_adapter.apply_cursor_update` lazily stamps
  `turn["turn_id"] = f"t_{revision+1:06d}"` (rule_adapter.py:50). One
  `turn_id` per year, stable across resumes — the right `occurrence` for
  `advance_year` dedupe (same turn id twice = no-op, exactly as drafted).
- Caveat to keep: `_cmd_age_up` resets `env["turn"]` to a bare cursor
  **only when `run_turn` returned `completed=True`** (service.py:2661-2666).
  So `advance_year` must be called from inside the phase (or from
  `run_turn` when `year_start` completes), never from the command layer, or
  an interrupted year would advance the clock while its phases are still
  resumable.
- Succession does NOT re-run `year_start` — `_cmd_continue_as`
  (service.py:2993+) keeps `env["turn"]` state as-is; fine for the "clock
  survives succession" ruling.

Other once-per-year seams already exist and are safe to hang readers off:
the post-phase hook registries (coordinator.py:697-730) all key on the same
done-marker mechanism.

## Answer to open question 2 — home/rent quote vs billing sites

**New quotes (these MAY see the snapshot via `offer_price`):**

| site | file:line | path |
|---|---|---|
| buy-home eligibility/affordability gate (must stay in parity with dispatch!) | src/menus/rule_actions.py:4410 | `assets_content.home_price(home, _country(env))` |
| rent_home dispatch (rent + deposit) | src/menus/rule_actions.py:4492, :4496 | `home_rent` / `home_deposit` |
| buy_home dispatch (price, deposit, principal) | src/menus/rule_actions.py:4525 | `home_price` |
| sell/valuation quote | src/menus/rule_actions.py:4778 | `home_price` |
| advertise_rental (landlord new rent) | src/menus/rule_actions.py:7190 | `_local_quote` → `local_price` |
| raw content arithmetic (all the above delegate here) | src/game/content/assets/__init__.py:66 (:89 home_price, :93 home_rent, :97 home_deposit) | `quote(base, country)` — tier multiplier only, no city factor |

**Existing-contract billing (must NOT change — ruling 6):**

| site | file:line |
|---|---|
| owned-home upkeep | src/game/features/assets/phase.py:91 |
| rented-home rent (`tenancy.rent_per_year`) | src/game/features/assets/phase.py:100 |
| car upkeep | src/game/features/assets/phase.py:114 |
| insurance premium | src/game/features/assets/phase.py:139 |
| pet care | src/game/features/places/pets.py:144 |

All five bill through `places.local_price` (residence.py:46-77), which stays
untouched. Contract's plan (leave `local_price` alone, add `offer_price` for
new quotes) is consistent with the code.

**Contract gap found here (flag to Claude):** §A says `offer_price` will be
"the only new-quote authority; specs and dispatch both use it" — but today
home/rent quotes do **not** go through `local_price` at all; they go through
`assets_content.home_price/home_rent` directly in C's `rule_actions.py`
(4410/4492/4525/4778). Making `offer_price` real therefore requires rerouting
those four C-owned call sites (and the 7190 rental path) to
`offer_price(env, person, base, kind)` — a Kimi C edit, or A-owned wrapper
that C's specs call. Suggest the contract explicitly assign: "C reroutes the
four quote sites in rule_actions.py to `world.offer_price`; the raw
`content.assets.quote` stays the base arithmetic." Also note
`advertise_rental` (7190) currently prices through `local_price` (city
factor included) while buy/rent quotes do NOT apply the city multiplier —
an existing inconsistency; `offer_price` should decide one behaviour and the
spec/dispatch parity tests should pin it.

## Salary / business seams (§A hooks)

- `_sample_salary(rng, role)` — src/game/features/careers/core.py:567;
  exactly two call sites, core.py:642 (`cmd_apply`) and core.py:694
  (`cmd_promote`). Matches contract. Both sample at offer creation and store
  `offer["salary"]` — good: new-offer-only ruling holds naturally; the
  snapshot multiplier is applied at sampling time and existing offers keep
  their stored salary.
- Business drift: `market_step` — src/game/features/business/market.py:74-87,
  drawn from `det_hash(mk["basis"], "mkt", instrument_id, year_index)`
  (business/state.py:84) — NOT the gameplay RNG. Contract's "det_hash
  pattern in business/market.py" is right; the basis lives in
  `ensure_market`, so `world.basis` can reuse the same mechanism.
- Business demand: yearly P&L is `run_m10_pl_phase` in
  src/game/features/business/pl.py (revenue rolls at pl.py:64, :81 via
  det_hash; `market_step` called at pl.py:190). The demand multiplier hooks
  into the revenue computation there. Note pl.py is under
  `src/game/features/` = A-owned, so no cross-team edit needed.

## Other seams verified

- **Undo**: `_snapshot_for_undo` (service.py:2585-2591) pickles the whole
  env minus `_undo_snapshot`. `env["world"]` rides along free — undo/redo
  parity for the clock, snapshot and history comes automatically. Contract
  is correct; no extra work.
- **Migration**: the per-feature `env.setdefault(...)` block in `_load`
  (service.py:588-599, careers/skills pattern) is the right place for
  `ensure_world(env)`. Idempotency marker + shape validation matches how
  `ensure_places`-style features already land. Migration-twice test is
  meaningful because `_read_save` → `_load` runs it on every read
  (service.py:280-300).
- **`_new_game`**: service.py:2202; the M0 profile is validated at
  service.py:2113 — `world_start_year` should be validated there (optional,
  from C's allowed list) and stamped via `ensure_world` at creation.
- **`_cmd_continue_as`**: service.py:2993 — pops undo state, keeps the
  envelope; clock and history survive by default. Correct per ruling.
- **`world_view` projection**: fits the existing per-feature `_x_view`
  pattern (service.py:886-1029); wire it into `get_state`'s view bundle next
  to `_royalty_view` (service.py:952).
- **Reads never write**: `get_state` / views are read-only today; the
  `snapshot(env)` accessor must not be named `snapshot` *and* also used as
  the env key reader confusingly — recommend `world_snapshot(env)` for the
  function to avoid shadowing `env["world"]["snapshot"]` (minor naming).

## Answers to open questions (summary)

1. `year_start` is the unique once-per-year seam; `turn_id`
   (`t_{revision+1:06d}`, rule_adapter.py:50) is the right occurrence key.
   Advance the clock inside the phase only.
2. Table above; plus the contract must assign the four C-owned quote
   reroutes to `offer_price`.

## Build order (small batches, Stage 2)

1. **Skeleton**: `src/game/features/world/` — `state.py`
   (`ensure_world`, schema_version 1, validation, migration of missing key),
   content-load hooks left as stubs behind strict loader errors; wire
   `ensure_world` into `_load` (service.py:588 block) and `_new_game`.
   Test: migration twice, fresh game shape.
2. **Clock**: `advance_year` + call at top of `_year_start`
   (coordinator.py:34), occurrence = `turn["turn_id"]`; deterministic state
   machine reading multipliers/weights from C's content (contract fields);
   `world_view` projection into `get_state`. Test: resume-after-pending
   advances once; undo restores year (and state/history).
3. **Snapshot + salary**: `world_snapshot(env)`; apply `salary_pct` in the
   two `_sample_salary` call sites (careers/core.py:642, :694), reason line
   carried onto the pending offer text. Test: neutral world = byte-identical
   RNG/ledger vs baseline; downturn lowers only new offers.
4. **Offers**: `offer_price(env, person, base, kind)`; request C reroute
   (rule_actions.py:4410/4492/4525/4778/7190); business demand multiplier in
   pl.py revenue + market drift band shift. Test: existing rent/upkeep/
   mortgage legs unchanged across a forced downturn (assets/phase.py billing
   sites).
5. **Events support + succession test**: condition leaf read helper for C's
   `world_state` (read-only accessor in world/state.py); succession keeps
   year/history test via `_cmd_continue_as`. Full
   `tests/test_game_m13_world.py` suite green under three hash seeds.

Waiting for Claude's Stage 2 release.
