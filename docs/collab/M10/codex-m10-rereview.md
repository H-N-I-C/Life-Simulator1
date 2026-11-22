# M10 re-review

Verdict: **changes requested** — four remaining findings (two P1, two P2).

Reviewed the 2026-11-22 working tree against the original nine findings, kickoff rulings, and A Amendments 3–5. The fee, account ownership, bequest, mortgage timing, tax affordability, market-band, net-worth, and basic vacancy-transition repros now behave correctly. The business-loop and rental fixes expose the remaining cases below.

## Ranked findings

### R1. P1 — [Owner A] Revenue cannot reach the profitable part of the catalogue band

Location: `src/game/features/business/pl.py:63–75`; `src/game/features/business/state.py:det_hash`.

The new catalogue path computes `lo + roll % (hi - lo + 1)`, but `det_hash` already reduces its output to **0–999**. Every shipped revenue band is wider than $1,000. Consequently revenue is always between the lower bound and lower bound + $999; the upper range is mathematically unreachable. The explicit failure roll further forces some years to the floor, but ordinary years are also effectively floor years. This defeats the profitable/difficult/recovery loop promised by Amendment 3.

**Repro:** create Ada Lee/female/Australia/seed 7 with adult age and $100,000; dispatch `start_business {business_id: "corner_bakery"}` and `hire_staff {}`. Run/post `run_m10_pl_phase` for 100 distinct turn ids. Observed revenue range: **$30,000–$30,990**, against the real **$30,000–$65,000** band. With one employee, annual costs are $30,000, so meaningful good years are impossible; with two employees the intended upper range can never cover payroll.

Use a deterministic draw that spans the full monetary band. The new `test_real_catalogue_bands_and_failure_loop` only asserts that values lie inside the band and vary; those assertions pass for this broken distribution. Include an explicit upper-range/good-year fixture and a supported difficult-year/recovery scenario.

### R2. P1 — [Owner A; coordinate C] Real catalogue validation rejects the locally quoted startup capital

Location: `src/game/features/business/business.py:71–75`; C's startup quote/spec in `src/menus/rule_actions.py`.

The fixed catalogue lookup now compares the **locally priced** capital passed by C against **unadjusted base** `capital_min`/`capital_max`. This newly breaks advertised founding actions after residence changes. M10 C §1 explicitly uses the M7 local-price authority.

**Repro:** adult Australian life with $100,000; dispatch `move_city {city_id: "delta_town"}`. The bakery startup spec is enabled and advertises capital **$880**. Dispatch `start_business {business_id: "corner_bakery"}`. Actual: `GameError: capital outside the band for corner_bakery`, because A compares $880 with base bounds **$8,000–$12,000**. Expected: the advertised locally quoted purchase succeeds when affordable.

Validate capital and its bounds in the same pricing units through the shared authority, and keep the displayed requirements and dispatch gates consistent.

### R3. P2 — [Owner A] Unaffordable overhead disappears from costs and becomes a positive dividend

Location: `src/game/features/business/pl.py:108–135`.

If payroll is affordable but overhead is not, the overhead branch simply does nothing. `unpaid` remains false, the business stays active, and the omitted expense inflates profit. A loss-making business then distributes cash to its owner while failing to cover its operating costs. The real catalogue now makes this reachable through ordinary founding/hiring commands, independently of the revenue-range correction.

**Repro:** same adult/seed-7 fixture; start `bike_repair_shop`, hire one employee, then run/post successive P&L years with distinct turn ids. At zero-based year **4**, the stored result is revenue **$24,130**, costs **$22,000**, profit **$2,130**, status **active**, cash **$1,989** after a **$1,065** household dividend. The catalogue's **$3,500** overhead has vanished. True revenue less wages and overhead is **−$1,370**.

Handle an unpaid operating bill explicitly under the insolvency/liability rules, keep revenue/cost/profit honest, and do not distribute a fabricated profit. This must not be fixed by debiting the household or overdrawing the business.

### R4. P2 — [Owner C] Vacating a rental removes its free exit

Locations: `src/menus/rule_actions.py:7075–7078` and the rental loops in `business_specs`.

The new vacancy transition correctly changes `let` to `advertised`, but the command/spec layer only allows `end_rental` for `let`. It also suppresses `rent_out_home` whenever any rental record exists. After accepting the tenant's notice, there is no rental action for that home, and direct dispatch refuses cancellation. A's `end_rental` already supports advertised rentals; the public layer prevents reaching it.

**Repro:** acquire and let a home; instantiate `m10_ten_vacancy` and resolve `accept`. Confirm its rental status is `advertised`. `business_specs` returns **no actions for that asset id**. Dispatch `end_rental {asset_id: HOME}`: `GameError: that home has no tenancy to end`. The player must wait for a new-tenant event before being able to end the rental through the Business surface.

Advertise and permit the free withdrawal/end action for an owned advertised rental as well as a let rental. Expected: remove the listing and return the home to owner use without needing another tenant or event.

## Original finding disposition

| Original | Re-review result |
|---|---|
| #1 investment fee | Closed: $100 purchase attempt refuses without overdrawing; A includes the fee in the trade leg. |
| #2 real business catalogue | Lookup and overhead field fixed; R1–R3 remain in the real business loop. |
| #3 business repair account | Closed: repair debits $350 from business cash ($8,000 → $7,650), with no household cost leg. |
| #4 business bequests | Closed: actual `write_will` command accepts `biz_1`; actual succession preserves the account and staff and changes owner correctly. |
| #5 market bands | Closed against Amendment 5: sector-derived effective bands are consumed; original 30-year food-band repro has no violations. |
| #6 rent/mortgage timing | Closed: original $0-cash/$10,000-rent fixture makes the $800 payment, leaves zero misses, and reduces principal to $7,200. |
| #7 same-phase tax affordability | Closed: original rent fixture ends at $8,000 cash with zero tax arrears. |
| #8 net worth | Closed: original $1,000 investment leaves net worth $99,990, reflecting only the $10 fee as a loss. |
| #9 vacancy/re-let | State and rent transitions fixed: accepting notice stops rent; the new-tenant event restores the $10,000 rent leg. Free-exit gap remains as R4. |

## Verification

- **118 focused Python tests passed** (M10 engine/commands/content, M9 engine/commands/content, free exits).
- Business DOM **51 checks passed**; justice DOM **32 checks passed**.
- Read-only M10 validator returned no findings; selftest **9/9**. D's evidence was not overwritten.
- Independently reran all nine original repro areas, updating the vacancy choice from the removed `wait` option to `accept`. Verified the new-tenant event through the real event resolver.
- Real-service business bequest → death → succession passed, including staff/account preservation.
- Real-service age-up with business, employee, and stock holding → resolve pending choices → undo restored all three M10 envelopes; redo reproduced those envelopes exactly.
- Repro scripts: `/tmp/m10_review_probes.py`, `/tmp/m10_rereview_probes.py`, `/tmp/m10_rereview_undo.py`. The original event-only script uses the obsolete vacancy option; the re-review script tests the current options and transitions.

Green structural/DOM tests do not establish the corrected economic distribution or advertised action parity. The checked-in D summary still describes an older implementation; this verdict rests on the current code and independent probes above. No production files were changed by this review.

## Round 3 — 2026-11-22

Verdict: **changes requested** — R1–R4 are closed; one P2 accounting regression remains in the R3 arrears repayment path.

### R5. P2 — [Owner A] Overhead arrears are expensed twice, understating recovery-year profit and dividends

Location: `src/game/features/business/pl.py:94–103`, specifically the addition of the arrears repayment to current `pl_history.costs` at line 102.

The new shortfall path correctly recognizes the **full** overhead expense in the year it is incurred. Paying that liability in a later year also adds the payment to that later year's costs, so the same overhead is deducted twice across the two P&Ls. The arrears payment must reduce cash and the liability; it must not become another operating expense after it was already recognized. The dividend uses this understated profit and consequently underpays the owner.

**Repro (real catalogue and appliers, no patched revenue):**

1. Create Ada Lee/female/Australia/seed 7, adult with $100,000. Dispatch `start_business {business_id: "bike_repair_shop"}` and `hire_staff {}` (real annual wage $22,000, overhead $3,500).
2. Spend the business's $5,000 float through `debit_business(..., amount=5000, occurrence="rr:operating-expense")`, leaving both its cash and ledger balance zero. Select stored market `year_index = 13`, the first index for this profile whose real services hash triggers a floor-revenue year.
3. Run/post P&L with a fresh turn id. Correct result: revenue **$24,000**, costs **$25,500**, profit **−$1,500**, overhead arrears **$1,500**, business cash **$0**, no dividend.
4. Run/post the next year with another turn id. Actual: revenue **$42,504**, costs **$27,000**, profit **$15,504**, dividend **$7,752**, and arrears cleared. The $1,500 repayment is included in costs in addition to current wages and overhead. Correct current operating costs are **$25,500**, profit **$17,004**, and the 50% dividend is **$8,502**; cash after settling the old arrears is sufficient to pay it.

Across these two years the engine reports $52,500 of costs for $51,000 of incurred wages/overhead. Preserve the cash repayment leg and arrears clearance, but recognize the expense only once. Add a two-year assertion for costs/profit/dividend as well as the arrears-counter assertions already present.

### Prior finding closure evidence

| Finding | Round 3 result |
|---|---|
| R1 revenue range | Closed: the original 100-year bakery probe now reaches **$64,650** (minimum $30,000), inside the $30,000–$65,000 band. |
| R2 local startup bounds | Closed: real move to Delta Town followed by `start_business` succeeds with advertised capital **$880**. |
| R3 omitted overhead | Original defect closed: forced real floor year records full costs, a loss, $1,500 arrears, zero business cash, and no dividend. Repayment exposes R5 above. |
| R4 vacant rental exit | Closed: after the real vacancy event, specs advertise `end_rental` for the advertised home and the actual command succeeds without a new tenant/event. |

### Round 3 verification

- **122 focused Python tests passed** (same M10/M9/free-exit suite selection as round 2).
- Business DOM **51 checks passed**. Read-only M10 validator: **zero findings**; selftest **9/9**.
- Re-ran vacancy → rent stops → new-tenant event → rent resumes; public will → business succession with preserved staff/account; all passed.
- Real-service business/stock year undo and redo again restored/reproduced the three M10 envelopes exactly.
- Repro scripts: `/tmp/m10_rereview_probes.py`, `/tmp/m10_round3_probe.py`, `/tmp/m10_rereview_undo.py`. The new round-3 script reproduces R5 and checks Delta Town founding; phase results are posted through the actual rule adapter.

Only this review document was changed. D's evidence was not overwritten.

## Round 4 — 2026-11-22

Verdict: **changes requested** — R5 is closed; one P1 regression remains in dividend liquidity after arrears repayment.

The exact R5 two-year fixture now reports recovery-year costs **$25,500**, profit **$17,004**, dividend **$8,502**, cleared arrears, and remaining business cash **$7,002**. The repayment cash leg remains present without expensing the overhead twice.

### R6. P1 — [Owner A] Dividend after arrears repayment can overdraw the business account

Location: `src/game/features/business/pl.py`, positive-profit dividend branch (lines 161–174 in the reviewed tree).

Removing the duplicate expense correctly separates current profit from settlement of an old liability. However, the dividend still unconditionally pays 50% of positive profit, without checking the cash remaining after repayment and current bills. A modest recovery can show positive operating profit while having no distributable cash. The code transfers the dividend anyway, making both business cash and the actual business ledger balance negative, contrary to the frozen no-overdraft rule.

**Repro:**

1. Create Ada Lee/female/Australia/seed 7, adult with $100,000. Dispatch `start_business {business_id: "bike_repair_shop"}` and `hire_staff {}`. Spend the initial $5,000 business float through A's `debit_business` with a unique occurrence key.
2. Set the stored market `year_index` to **70**, then run/post two consecutive P&L phases with distinct turn ids. This uses unmodified real catalogue data and real deterministic hashes: services rolls **89**, then **107**. Post returned entries through `rule_adapter.post_money_entries`.
3. First year: revenue **$24,000**, costs **$25,500**, profit **−$1,500**, arrears **$1,500**, business cash **$0**, no dividend.
4. Next year: revenue **$26,568**. The engine pays old arrears $1,500, wages $22,000, and the remaining $3,068 toward current overhead, leaving **$432** new arrears and **$0** cash. Correct current P&L is costs **$25,500**, profit **$1,068**.
5. Actual: the engine then pays a **$534** dividend. Both `businesses.entries.biz_1.cash` and `balances.biz_1` become **−$534**, and this negative state survives save/reload.

Preserve the corrected profit calculation, but make distributions respect available business cash and the agreed arrears policy. The zero-cash fixture must pay no cash dividend. Keep household/business legs balanced and compute household dividend tax from the amount actually distributed. Do not restore the duplicate expense to suppress the dividend.

### Round 4 verification

- **123 focused Python tests passed** (M10/M9/free-exit selection); business DOM **51 checks passed**.
- Read-only M10 validator: **zero findings**; selftest **9/9**.
- Re-ran the original R5 fixture, Delta Town founding, full revenue-range probe, vacancy/re-let and vacant-listing exit, public business bequest succession, and real-year M10 undo/replay: passed.
- New independent liquidity/save-reload repro: `/tmp/m10_round4_liquidity_probe.py`. The passing strong-recovery fixture is `/tmp/m10_round3_probe.py`; it does not cover the weaker recovery above.

Only this review document was changed. D's evidence was not overwritten.

## Round 5 — 2026-11-22

Verdict: **PASS** — R6 is closed. All findings from the initial review and rounds 2–4 are closed; no new blocking regression was found in the checks below.

The dividend branch now withholds distributions while overhead arrears remain and otherwise caps the 50% payout at business cash after bills and repayments. Household taxable income uses the actual distributed amount. The repayment remains excluded from current-year operating costs, preserving the R5 correction.

### Independent closure evidence

- **Exact R6 fixture, market years 70/71:** the first year records a $1,500 loss and $1,500 arrears. The recovery year retains the correct **$1,068 profit** and **$432 arrears**, pays **no dividend**, and leaves both business cash and its ledger balance at **$0**. Save/reload preserves both zero balances. The old script's assertion expecting −$534 is obsolete; the round-5 version asserts the corrected result.
- **Cash cap with cleared arrears:** same real seed-7 bike-shop setup, using consecutive deterministic market years **286/287**. After the $1,500 arrears repayment, recovery profit is **$2,196**; the nominal half-profit payout is $1,098, but only **$696** is available. Actual dividend is **$696**, household dividend tax is **$139**, arrears are cleared, and both business cash and its ledger balance finish at **$0**. This exercises the cap separately from the outstanding-arrears guard.
- **Strong recovery/R5 fixture:** costs **$25,500**, profit **$17,004**, dividend **$8,502**, business cash **$7,002**; no duplicate overhead expense.
- Re-ran Delta Town founding ($880), the full revenue-range probe ($30,000–$64,650), vacancy → rent stops → re-let → rent resumes, the vacant rental's free exit, and public business-bequest succession with account/staff preservation: passed.
- Real-service year undo and redo again restored/reproduced the business, market, and portfolio envelopes exactly.

### Round 5 verification

- **125 focused Python tests passed** (M10/M9/free-exit selection).
- Business DOM **51 checks passed**.
- Read-only M10 validator: **zero findings**; selftest **9/9**.
- Independent probes: `/tmp/m10_round5_liquidity_probe.py`, `/tmp/m10_round5_capped_dividend_probe.py`, `/tmp/m10_round3_probe.py`, `/tmp/m10_rereview_probes.py`, `/tmp/m10_rereview_undo.py`.

This PASS covers the reviewed implementation and targeted regressions. It does not replace D's whole-journey evidence; that evidence was not overwritten. Only this review document was changed.
