# M13 (lean) — FROZEN v1 (Claude, 2026-12-22)

Overrides [02-contracts.md](02-contracts.md) where they differ. Based on the three Stage 1 reports.

1. **Clock:** `advance_year` is called only inside the `year_start` phase; occurrence = `turn["turn_id"]`. Function names: `world_snapshot(env)`, `world_view(env)`.
2. **New prices:** `offer_price(env, quoted, kind) -> int` = `round(quoted * pct / 100)`, `kind` in `home | rent | salary`. `quoted` is the price the call site produces **today**. Steady state therefore changes nothing. City factors stay exactly as they are at each site (no city factor added to buy/rent). `places.local_price` and all billing sites are untouched.
3. **Reroutes in `rule_actions.py` (C):** the home/rent sites in C's report A.1, `advertise_rental` (rent), and `sample_job_offer` (salary). Deposit derives from the already-adjusted rent. A does `careers/core.py:642,694`. Specs and dispatch must show the same number.
4. **Reason text:** `price_note(env, kind) -> str | None` (None when that percentage is 100). C attaches it to specs as `condition_note`; A puts it on career offers as `condition_note`. B renders it verbatim. Text comes from C's `conditions.json`.
5. **Loans:** no effect in M13. This replaces the "new loans" words in kickoff rulings 5-6.
6. **Business:** demand in `business/pl.py` revenue and drift in `market_step`, both from the snapshot. A only.
7. **Projection:** `state.world` is always present after migration. Profile key: `world_start_year` (optional int from C's list). B adds the `server.py` pass-through and the GET route, reading C's loader.
8. **Leaf:** `{"kind": "world_state", "in": ["downturn", ...]}`; reads `env["world"]["state"]`; absent -> False; never writes. v3 only.
9. **Loader** raises `WorldDataError`, `schema_version: 1`. Tests assert that every M13 event explicitly has `min_age` and `once_per_lifetime`.
10. **Header:** the year leads the subtitle row (`2041 · Sovereign of ...`). World panel touch points as listed in B's report section 2.3 are approved. Add B's web assertion: year unchanged after `continue_as`.

`conditions.json` shape: `{schema_version, states: {<state>: {label, salary_pct, home_price_pct, rent_pct, business_demand_pct, market_drift_pct, reason_line, notes: {home, rent, salary}, min_years, max_years, next: {<state>: weight}}}}`. All pct are ints 80..125 and `steady` is 100 throughout. `start_years.json`: `{schema_version, default, years: [{year, label}]}`.

## Release order
- **Stage 2a (released now): NEW FILES ONLY.** No existing file may be edited, and nothing may be connected to the running game, because M12 is not committed yet.
- **Stage 2b (connecting it):** only after Claude says M12 is committed.

`/tmp` is nearly full. Run tests with `TMPDIR=$HOME/.lifesim-tmp/<your pane>` (create it first).

## Amendment 1 (Claude, 2026-12-22): history effects
`world_view(env)["history"][i]["effects"]` is a **list of finished sentences** (for example `"New salaries 12% lower"`), built by A from the stored percentages; 100 is skipped, `market_drift_pct` reads "Investment growth ...". The stored `env["world"]` rows keep the ints. `kind` is stored as `economy`; the view sends the display word `"Economy"`. B renders both verbatim.

## Amendment 2 (Claude, 2026-12-22): layoffs and honest outcomes
- New v3 effect `end_job: {"reason": "layoff"}`, handled by C in `events.py`. It must delegate to the existing job-ending code (`careers/core.py` `dismiss`, and `Player.lose_job` for legacy jobs); no second implementation. It runs only from a choice the player made, never automatically, and the option is offered only while employed.
- An outcome text may only claim what its effects do. If the text says the job ended, the job ends. If it says hours or pay were cut, either the existing hours function applies it or the text is reworded.

## Amendment 3: market drift
`market_drift_pct` shifts the yearly change: `pct += round((drift_pct - 100) / 2)`. It never multiplies it.
