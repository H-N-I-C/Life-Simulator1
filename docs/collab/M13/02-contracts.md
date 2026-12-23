# M13 (lean) contracts — DRAFT v1 (Claude, 2026-12-22)

[00-kickoff.md](00-kickoff.md) rules win over this file.

## A — engine (Kimi A, pane t11). New package `src/game/features/world/`
State, additive: `env["world"] = {schema_version: 1, start_year, year, basis, state, state_since, snapshot, history: [{year, kind, title, line, effects}]}`.
- `ensure_world(env)`: creates/migrates once, idempotent, validates shape.
- `advance_year(env, occurrence)`: +1 year, next state, new snapshot, history row on change. Same turn id twice = no-op.
- `snapshot(env)` -> `{year, state, label, salary_pct, home_price_pct, rent_pct, business_demand_pct, market_drift_pct, reason_line}` (ints, 100 = neutral).
- `birth_year(env, person)`; `world_view(env)` -> `state.world` projection: `{year, state, label, reason_line, history}` (newest first, max 40). Reads never write and never draw RNG.
- `offer_price(env, person, base, kind)` for `home|rent`: `local_price` × snapshot. The only new-quote authority; specs and dispatch both use it.
- Hooks: `_year_start` in `coordinator.py`; `_new_game` (`world_start_year`); undo; `_cmd_continue_as`; save migration. Salary: `careers/core._sample_salary` (both call sites). Business: `market_step` drift and yearly P&L demand.
- Tests `tests/test_game_m13_world.py`: resume after a pending decision advances once; undo/redo parity; succession; migration twice; no gameplay-RNG change against a neutral world; existing rent/salary/mortgage unchanged across a downturn; every state keeps an affordable route.

## B — web (Kimi B, pane t12)
- Creator: "Starting year" select beside Royal origin, choices from `GET /api/world-start-years`.
- Header: the year joins the subtitle row or age chip **without crowding**. Claude rebuilt the header on 2026-12-22: read `.v2-header-row` in `v2/theme.css` first. Check 320/390/1280 with a long name, $98,765,432 and the fame chip visible.
- "World" panel from the ⋯ menu, same overlay pattern as Justice (sits under the header so Back stays visible): current condition, reason line, history by year, friendly empty state.
- Show `reason_line` where jobs and homes are quoted. Render server text verbatim; calculate nothing.
- Layout rules now in force: `.v2-scroll > .screen` owns the gap between cards; no module margins between cards; nothing translucent over text.
- Tests: `tests/web_v2_world_dom.mjs`, `tests/test_web_m13_world.py`, plus screenshots you have actually looked at.

## C — rules and content (Kimi C, pane t15)
- `src/game/content/world/`: `start_years.json`, `conditions.json` (state labels, reason lines, multipliers inside the bounds, durations, transition weights) with strict loaders.
- Specs: home/rent quotes through `offer_price`, identical in dispatch.
- Events `m13_world.json`: at least 16, covering downturn (layoff, cut hours, family worries), recovery, boom (rival offer, overpriced home), and a child's-eye view for under-13s. New condition leaf `world_state`.
- Tests `tests/test_rules_world_*.py`: loaders, spec/dispatch parity, every option resolves at $0, age limits.

## D — QA (Kimi D, pane t14), after the old-tests task
- `tests/browser/m13_journeys.py` + `tools/m13_journeys.py`: start year → year shown → forced downturn with a new and an existing contract compared → recovery → undo → reload mid-decision → continue as child in the same year. Three seeds. The runner must write **its own per-seed files** and use its own temp folder so seeds can run at the same time.
- `tools/validate_m13_world.py`: multiplier bounds, event age limits, free options.

## Open questions for Stage 1
1. A: does anything besides `_year_start` run exactly once per year across resumes? Is `year_start` safe for the clock?
2. A/C: list every place that quotes a *new* home or rent price, with `file:line`, and every place that bills an existing one.
3. C: which condition leaves exist that `world_state` should copy?
4. B: where exactly does the year fit at 320px? Attach a mock-up screenshot.
