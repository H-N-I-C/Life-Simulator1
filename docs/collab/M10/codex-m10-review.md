# M10 review + post-PASS M9 fixes

Verdict: **changes requested** — 9 findings, ranked below. Reviewed the working tree on 2026-11-22 against the M10 kickoff rulings and frozen A/B/C/D contracts, including amendments.

## Findings

### 1. P1 — [Owner C] Investment affordability excludes the broker fee and saves negative cash

Location: `src/menus/rule_actions.py:6919–6929`.

`cmd_invest` checks only units × price, lets A debit that amount, then returns an unchecked fee leg. The command succeeds even when that last leg overdraws the household. Disabled advertised specs do not protect direct dispatch.

**Repro:** create an adult Australian life, set both player money and its ledger balance to $100, then dispatch `invest {instrument_id: "broad_index_fund", amount: 100}` with the current revision and a fresh request id. Reload: one unit is owned and cash is **−$10**. Expected: typed refusal before any purchase/fee leg or holding mutation. Check the full locally quoted trade price before calling A.

### 2. P1 — [Owner A; coordinate C schema] Real business catalogue is silently bypassed, defeating the difficult-year loop

Locations: `src/game/features/business/business.py:21`, `src/game/features/business/pl.py:22`, `:54–73`.

Both helpers call nonexistent `content.business_type`; the shipped accessor is `content.business`. Broad exception handling silently substitutes defaults. Even fixing that name leaves field mismatches: the engine reads `revenue_per_staff`/`upkeep_per_year`, whereas the real rows define `revenue_band_per_year`/`overhead_per_year`. Founding bounds are likewise skipped today. Normal staffing commands cannot produce the promised lean/insolvent business: minimum revenue per effective staff is $33,600, above every shipped staff wage, with only $6,000 fallback upkeep. The synthetic high-wage insolvency test does not exercise this real catalogue loop.

**Repro:** start `bike_repair_shop` through the real command, then run `run_m10_pl_phase` and post its returned money entries. With profile Ada Lee/female/Australia/seed 7, the first result is revenue **$42,000**, costs **$6,000**, profit **$36,000**, with zero staff. The actual row specifies overhead **$3,500**, revenue band **$24,000–$48,000**, staff minimum 1, and wage $22,000. `_catalogue_business("bike_repair_shop")` returns `None` despite that row existing. Consume one agreed real schema and test profitable AND difficult/insolvent years through supported commands.

### 3. P1 — [Owner C; A for account applier] Business repair events debit household money

Location: `src/game/content/events/m10_biz.json:241` and the generic v3 choice resolver.

The machinery repair uses ordinary `cost.money`, which posts against the actor's household. It never touches the business account. This violates frozen ruling 10 and lets business expenses bypass the business's liquidity and insolvency rules.

**Repro:** start a bakery (business cash $8,000), instantiate `m10_biz_breakdown` with `EventEngine.instantiate3`, and resolve its `repair` option through `resolve_choice`. The result contains an expenses leg **−$350** owned by the player's person id; business cash remains **$8,000**. Expected: an explicit business-account applier with the appropriate affordability/free-exit handling, and no household repair debit.

### 4. P1 — [Owner C] Business bequests cannot be written through the public command

Location: `src/menus/rule_actions.py:6106–6137`.

The succession seam supports business ids, but `_owned_asset_ids` includes only homes, cars, and possessions. `write_will` rejects every business bequest before it can reach A. Directly setting a will in an engine test misses the public failure.

**Repro:** start a bakery (`biz_1`), add an eligible living child, then dispatch `write_will {heir_id: CHILD, bequests: [{asset_id: "biz_1", heir_id: CHILD}]}`. Actual: `GameError: bequests can only name assets you own`. Expected: accept the owned active business and route it at succession, preserving account and staff.

### 5. P2 — [Owner A; coordinate C] Market ignores sector bands and diversification

Location: `src/game/features/business/market.py:49–60`.

The engine reads absent `drift_band_pct` and independently hashes each instrument into a symmetric ±10% band. It never consumes the shipped sector drift bands or the instrument's sector list. Thus a broad fund has no sector-mean relationship to the concentrated funds. Hashing instead of drawing is consistent with the zero-RNG ruling; discarding the economic schema is not.

**Repro:** with Ada Lee/female/Australia/seed 7, initialize `market_price(env, "food_sector_fund")`, then call `market_step` six times. Year 6 projects **−9%**, although food's configured band is **−5% to +8%**. Compare instruments' steps: their sectors never enter the calculation. Derive/store sector returns deterministically and apply the agreed aggregation to instruments, allowing for integer-price rounding.

### 6. P2 — [Owner A] Current-year rent cannot service its mortgage

Locations: `src/game/features/assets/phase.py:39–54`, `src/game/features/business/pl.py:137–150`.

Finance decides missed payments before M10 posts rent. A solvent rental therefore incurs arrears/fees, and potentially repossession, despite rent sufficient for that year's payment. This contradicts the explicit mortgaged-rental ruling.

**Repro:** acquire a $10,000 home with $8,000 principal, zero interest, 10-year term, $800 annual payment; let it for $10,000/year. Set household money and ledger balance to zero. Run/post finance followed by M10 P&L in frozen order. Actual: mortgage `missed_years == 1`, principal still **$8,000**, and cash ends **$6,150** after rent; the payment was missed even though the rental could fund it. Reserve or settle rent in the liability budget without double-posting or changing the frozen phase order.

### 7. P2 — [Owner A] Tax affordability ignores income queued by the same phase

Location: `src/game/features/business/pl.py:155–164`.

Rent/distributions/dividends are only queued when `payable` reads `player.money`. The phase creates tax arrears even when its own income makes the tax immediately affordable, and under-collects catch-up balances for the same reason.

**Repro:** adult with $0 household cash and an owned let home at $10,000/year; run M10 P&L and post the returned entries. Actual: cash **$10,000**, tax arrears **$2,000**, no tax leg. Expected: cash **$8,000**, zero arrears. Calculate available cash including the ordered pending household legs before deciding what must defer.

### 8. P2 — [Owner A] Net worth drops by the full investment/founding amount

Location: `src/game/features/assets/projection.py:80–87`.

M5 net worth still totals only household cash, traditional assets, and loans. It excludes both portfolio market value and owner business cash, despite A §8 explicitly requiring them. The UI correctly rendering a separate portfolio value does not correct the contradictory net-worth figure.

**Repro:** adult with $100,000 and no assets/debt buys $1,000 of the broad fund (10 units at $100, $10 fee). Actual net worth becomes **$98,990**; expected **$99,990** including the $1,000 holding. Founding similarly removes capital from net worth even though it remains in the owned business account. Add owner-scoped business/portfolio values once, using server quote authorities.

### 9. P2 — [Owner C; A for tenancy transitions] Vacancy events leave the home fully let and paying full rent

Locations: `src/game/content/events/m10_ten.json:144`, `src/game/features/business/pl.py:137–150`.

The vacancy choices are generic stat/cost effects; no rental transition or vacancy duration is applied. The yearly engine also never consumes `vacancy_chance` or lease duration. Consequently the promised vacancy → re-let loop is narrative only, and lease/rent-rise stories likewise do not change the recorded rent.

**Repro:** let an owned home to Mara for $10,000/year, instantiate `m10_ten_vacancy`, and resolve `wait`. The story describes an empty home, but the record remains `{status: "let", tenant_label: "Mara", rent_per_year: 10000, arrears_years: 0}`. The next P&L pays the full $10,000. Wire the event to an owner-scoped rental transition and a supported re-let path, with rent reflecting actual occupancy.

## Validation and M9 disposition

- **98 Python tests passed:** M10 engine, business command/content suites, M9 engine/commands/content, and free-exit checks. The proposed `test_rules_m10_events.py` is absent; discovery found no tests under that pattern.
- Business DOM **51 checks passed**; justice DOM **32 checks passed**.
- Read-only `validate_m10_business.validate()` returned no findings; validator selftest **9/9**. Did not overwrite D's evidence.
- Independent probes reproduced all findings above. Scripts retained at `/tmp/m10_review_probes.py` and `/tmp/m10_event_review_probe.py`; they use fresh GameService saves and actual commands/appliers, not replacement economic implementations. Phase probes post the actual returned legs through `rule_adapter.post_money_entries`.
- **Post-PASS M9 fixes: no new blocking finding.** Reviewed the court resolver dispatch/stale-hearing handling, court-None guard, pension suspension/restoration, and career custody restrictions. The focused suites include those regressions. Re-ran real-catalogue career rejection, fine/community versus completed-prison release gates, custody succession, prison-year undo, and replay equality: all passed.
- D's checked-in M10 summary still reports the older founding-pair/tax-projection failures; those two issues are fixed in the reviewed implementation and are not repeated here. Its summary does not yet establish the completed difficult-year, tenancy, or succession journeys required by this review.

Production files were not changed by this review.
