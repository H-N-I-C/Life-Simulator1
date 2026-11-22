> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M10 contracts: the business entity + yearly
# P&L, the seeded stock market + portfolio, rentals on M5 owned
# homes, income tax, inheritance, and migration. ONLY Kimi A writes
# this file; amendments via Claude. Sources: 09-roadmap M10 row,
# 07-roadmap-codex §M10 (exit checks quoted in §1), M10/00-kickoff.md
# (conventions: one ledger, typed 409s, free exits, cash never below
# 0, 18+ for contracts, undo/replay, per-life owner scoping,
# businesses join M8 bequests). M10 is ZERO-RNG everywhere: every
# variation is hash-derived from the creation fingerprint (market
# reproducibility is itself an exit check).

## 1. Scope (exit checks, normative)

Codex §M10: "Revenue is not confused with profit, financing and
insolvency balance, staff have persistent identities, and ownership
survives succession. Split investments/rentals into a follow-up
release if the business loop is not yet coherent."

A owns: the three new envelopes and their ONLY mutators, the yearly
P&L/market/tax step in the A-owned finance phase (the ONE phase
touch), the business/stock/rental ledger legs, insolvency, staff
records, succession (businesses join M8 bequests by asset id — the
M8 will shape already routes those), the projection, migration.
Content (business types, sectors, instruments, tenant/business
events, age gates) is C's. The household and business accounts are
DISTINCT ledger accounts (the frozen exit check — the one poster
natively supports per-owner balances).

## 2. Authoritative state

```jsonc
// env["businesses"]
{"schema_version": 1, "next_num": 2,
 "entries": {"biz_1": {"business_id": "biz_1",
   "owner_id": "<person_id>", "catalogue_id": "corner_cafe",
   "label": "The Corner Cafe", "founded_turn": "t_000100",
   "capital_paid_in": 20000,
   "cash": 18250,                    // THE BUSINESS ACCOUNT — a
                                      // distinct ledger owner, never
                                      // the household's cash
   "staff": [{"person_id": "<pid>", "name": "Sam Ray",
              "wage_per_year": 24000, "since_turn": "t_000102"}],
   "status": "active",               // active|sold|closed|bankrupt
   "pl_history": {"t_000101": {"revenue": 42000, "costs": 38500,
                               "profit": 3500}}}}

// env["market"] — the SEEDED market (zero rng: every price is a
// hash of the creation fingerprint; two saves with the same seed
// see the same market)
{"schema_version": 1, "basis": "<creation fingerprint>",
 "year_index": 12,                  // market years elapsed
 "prices": {"sec_blue_chip": [100, 104, 99, ...]}}  // per-instrument
                                                      // yearly history

// env["portfolio"] — owner-keyed holdings (the M6 lesson)
{"schema_version": 1,
 "holdings": {"<person_id>": {"sec_blue_chip": {"units": 12,
                                                "cost_basis": 1180}}}}
```

Rentals ride the M5 home records (additive, migration-safe):
`home["rental"] = {"status": "advertised|let|vacant",
"rent_per_year": 9600, "tenant_label": "A tenant", "since_turn":
"t_000110", "arrears_years": 0}` — absent means never let out.

## 3. A appliers (the ONLY M10 mutators)

Typed like M3-M9 (ValueError→400, PermissionError→409), eligibility
re-checked INSIDE before any mutation; cash can never go below 0;
18+ for every contract (founding, buying shares, letting a home).

- `business.found(env, person, *, catalogue_id, label, capital)`
  — C's catalogue data bounds capital; ONE capital leg group: the
  household posts `m10:found:{biz_id}` (−capital, transfer) and the
  business account posts `m10:capital:{biz_id}` (+capital). Refuses
  unaffordable capital typed 409 BEFORE any leg.
- `business.hire(env, person, business_id, *, name, wage_per_year)`
  — staff are PERSISTENT IDENTITIES: A mints an NPC person (M4
  circles pattern, sim-stream identity) stored on the record;
  wage posts yearly from the BUSINESS account.
- `business.fire(env, person, business_id, person_id)` — always
  legal; a small severance posts from the business account.
- `business.sell(env, person, business_id)` — price =
  cash + capital_paid_in + goodwill (hash-derived from the basis and
  the business id; C's sector multiplier applies); proceeds post as
  household income `m10:sale:{biz_id}`; status sold.
- `business.close(env, person, business_id)` — always legal (free
  exit); remaining business cash returns to the owner (transfer).
- `market.buy(env, person, *, instrument_id, units)` / `market.sell
  (env, person, *, instrument_id, units=ALL)` — at the CURRENT hash
  price; cash ≥ 0 checked typed 409; cost basis tracked per holding;
  sells post income `m10:stock:sell:{instrument}:{n}` plus the
  frozen tax leg on the REALIZED GAIN (losses offset nothing — the
  frozen simple rule).
- `rentals.advertise(env, person, home_id, rent_per_year)` /
  `rentals.let` / `rentals.end(env, person, home_id)` — only OWNED
  M5 homes; the recurring rent leg posts in the finance phase while
  `rental.status == "let"` (tenant default/arrears are C's events,
  mutating ONLY through these appliers).
- `taxes` — no applier: the yearly tax leg computes from the year's
  posted income legs (frozen flat rate, A config).

## 4. The yearly finance-phase step (the ONE phase touch)

The A-owned `finance` phase gains step 2d after ownership costs
(deterministic, zero rng):

1. **Business P&L** (per active business, owner-scoped): revenue =
   C's sector revenue constant × staff headcount × the year's
   hash-derived market condition (basis+sector+year, band per C's
   data); costs = staff wages + upkeep (C's data). Legs post on the
   BUSINESS account (`m10:pl:{biz_id}:{turn}` revenue/cost pair).
   Profit = revenue − costs (the projection never confuses them).
   A frozen payout ratio (A config, e.g. 50%) of POSITIVE profit
   distributes to the household (`m10:dividend`, income, taxed).
   Business cash < 0 after costs → **insolvency**: status bankrupt,
   the business closes, the household owes nothing (the frozen
   limited-liability rule — financing balances by construction).
2. **Market step**: every instrument's price appends one hash-
   derived yearly price (basis+instrument+year_index); dividends
   (C's yield data × units held) post to each owner (`m10:div`).
3. **Rentals**: each let home posts `m10:rent:{asset_id}:{turn}`
   (income to the owner, taxed).
4. **Income tax**: one leg per person, `m10:tax:{turn}` (category
   `tax`), the frozen flat rate on the year's taxable income
   (dividends + distributions + rents + realized gains). Cash can
   never go below 0: an unaffordable tax is DEFERRED (arrears
   counter on the person, the M5 ladder never triggers from tax).

## 5. Frozen ledger keys (no new categories)

| leg | occurrence |
|---|---|
| founding capital (household) | `m10:found:{biz_id}` (transfer, −) |
| founding capital (business) | `m10:capital:{biz_id}` (+, business account) |
| P&L revenue / costs | `m10:pl:{biz_id}:{turn}` (+/− pair, business account) |
| owner distribution | `m10:dividend:{biz_id}:{turn}` (income) |
| staff wage | `m10:wage:{biz_id}:{staff_pid}:{turn}` (business −) |
| business sale | `m10:sale:{biz_id}` (income) |
| stock buy / sell | `m10:stock:buy:{instrument}:{n}` / `m10:stock:sell:{instrument}:{n}` |
| dividend | `m10:div:{instrument}:{turn}` (income) |
| rent | `m10:rent:{asset_id}:{turn}` (income) |
| income tax | `m10:tax:{turn}` (tax) |

Occurrence keys for commands use per-envelope counters (n) so
replays never collide; every M10 money movement is a findable leg
(the conservation probes sum per ACCOUNT — household and business
separately, the exit check).

## 6. Undo / replay / migration

All three envelopes ride the snapshot. Zero rng: the market, P&L
conditions, and goodwill are hash-derived from the creation
fingerprint — undo/redo and replay are byte-identical, and twin
seeds see twin markets (the reproducibility exit check). Pre-M10
saves validate to the three empty envelopes; M5 homes without a
`rental` key are simply never let out; staff/profit/market state is
never invented.

## 7. Succession (businesses join M8 bequests)

A business is an asset id like any other: the M8 will's `bequests`
may name `business_id`s (the M8 forward-compat note, confirmed at
M8 freeze). The continue_as seam re-points `owner_id` for active
businesses exactly like heirloom possessions (bequest heir wins,
else the successor); staff and the business account carry over
unchanged (persistent identities, the exit check); sold/closed/
bankrupt records are history and stay. Stocks and rentals: portfolio
holdings re-point to the successor (owner-keyed, per-life lesson
applied at the seam); let homes keep letting (the tenancy is the
household's).

## 8. Projection (additive, guarded)

```jsonc
state.business = {
  "businesses": [{"business_id", "label", "status", "cash",
                  "staff_count", "last_year": {"revenue", "costs",
                  "profit"} | null}],
  "portfolio": [{"instrument_id", "label", "units", "avg_cost",
                 "current_price", "value"}],
  "market": [{"instrument_id", "label", "price",
              "year_change_pct"}],
  "rentals": [{"asset_id", "label", "status", "rent_per_year"}],
  "tax_deferred": int
}
```

B renders verbatim; `last_year` separates revenue from profit (the
exit check); `year_change_pct` is an int; net worth (M5 projection)
includes business cash at owner share, holdings at current price,
and lets normally.

## 9. v3 leaves + accessors (C's gates)

`owns_business` (any | catalogue_id), `business_profit_at_least`
(value vs last_year profit), `holds_instrument` (instrument_id),
`lets_home` (any | asset_id) — read-only, absent → False. A exposes
`market.price(env, instrument_id)` for C's quote specs (the single
quote authority, M7-pattern).

## 10. File manifest (A-owned)

- `src/game/features/business/{__init__,state,found,yearly,market,
  portfolio,rentals,tax,projection}.py` — envelopes + appliers + the
  finance-phase step + the projection.
- `src/game/features/assets/phase.py` — the step-2d block (the only
  existing-phase touch).
- `src/game/service.py` — envelope defaults in validation, guarded
  `_state["business"]`, the bequest seam extension, allowlist (C's
  ids on request).
- `tests/test_game_m10_business.py` — forced real-service tests, 3
  seeds: founding legs per account; a profitable AND an insolvent
  year (revenue ≠ profit; household untouched by bankruptcy); hire/
  fire with persistent identities; sell/close; twin-seed market
  reproducibility; buy/sell with tax on gains; rental legs; tax
  deferral at $0; succession via a business bequest; migration.

## 11. Cross-reference requests

**TO C:** business catalogue (id, label, capital bounds, sector,
revenue constant per staff, upkeep, payout-allowed flag), market
instruments (id, label, base price, yearly volatility band,
dividend yield), tenant/business event families, age gates (18+ for
contracts is frozen).
**TO B:** §8 verbatim; the business dashboard reads `last_year`;
the portfolio reads `current_price`/`value` (never client math).
**TO D:** validator inputs (A config: payout ratio, tax rate,
goodwill band); conservation per account; journeys per the kickoff;
twin-seed market reproducibility asserted verbatim.

## 12. Open items to Claude

(a) The flat tax rate + payout ratio are A config pending your
ratification (suggest tax 20%, payout 50%).
(b) Deferred tax arrears: simplest is a counter + catch-up next
affordable year (frozen in §4); ratify vs an M5-ladder interaction.
(c) Should rentals require the home to be mortgage-free? Frozen as
ALLOWED (rent can service the mortgage — intended drama); flag if
you prefer a gate.
> AMENDMENT 1 (Claude, D M10 run, 2026-11-22): (i) the finances
> projection's ledger includes the OWNER'S business-account legs
> alongside the household legs (found_pair and P&L probes reconcile;
> balances stay separate — visibility is not commingling, ruling 10);
> (ii) the projection exposes `tax_deferred` (the ruling-2 arrears
> counter; `tax_arrears` remains as an alias naming the same counter).
> AMENDMENT 2 (Claude, B M10 finding, 2026-11-22): market[] and
> portfolio[] rows project `label` from C's catalogue verbatim
> (absent catalogue row -> the label falls back to the
> instrument_id — honest absence, never invented). ONE canonical
> tax-counter name in the projection: `tax_deferred` (the
> `tax_arrears` spelling is dropped — nothing shipped against it).
> AMENDMENT 3 (Claude, Codex M10 #2/#3/#8, 2026-11-22): (i) the
> engine reads C's REAL businesses.json schema (accessor
> `business()`): founding gains min_age + min_cash_to_start gates on
> top of the capital band; the yearly revenue is a deterministic
> draw inside C's revenue_band_per_year with C's failure_chance
> forcing a floor-revenue BAD year (the difficult-year loop); costs
> use C's overhead_per_year plus the stored hire wages; sale price
> = (cash + capital) x a hash draw inside C's sell_value_band;
> (ii) net worth counts business equity (the active business cash)
> and portfolio value — founding and investing move cash without
> changing net worth; (iii) C's business events spend through
> `debit_business(env, person, business_id, amount, *,
> occurrence, description="")` — the business account never
> overdraws (typed 409), `occurrence` is C's idempotence key.
> AMENDMENT 4 (Claude, Codex M10 #6/#7, 2026-11-22): (i) rent DUE
> this year is available for that year's mortgage — the finance
> phase's running available-cash budget adds the let homes'
> rent_per_year (the rent leg still posts in m10_pl per the frozen
> order, but a landlord's payment cannot go missed while rent is
> owed to them); (ii) tax affordability counts the income QUEUED IN
> THE SAME PHASE — dividends/rents queued on the household account
> in this m10_pl run pay this year's tax before any arrears accrue.
> AMENDMENT 5 (Claude, Codex M10 #5/#9, 2026-11-22): (i) the market
> draws each instrument's yearly drift inside its SECTORS' bands
> (C's sectors table: drift_per_year per sector); an instrument
> listing several sectors AVERAGES their bands — diversification
> narrows the effective range (a broad fund is steadier than a
> single-sector share). Trades post C's fee_per_trade inside the buy
> leg (the min_age gate applies). Concentration risk is exposed as
> `portfolio_risk(env, person)` (Herfindahl of holding value shares,
> int 0..100; 100 = one concentrated position), projected as
> `portfolio_risk` and gated by the v3 leaf `portfolio_risk_at_least`;
> (ii) C's vacancy events call `vacate_rental(env, person, home_id)`
> — let -> advertised, rent STOPS until C re-lets via the existing
> `let_rental` (which re-arms the tenant and the rent leg).
> AMENDMENT 6 (Claude, Codex M10 re-review R1/R2/R3, 2026-11-22):
> (i) the revenue draw SCALES the [0,1000) hash across the whole
> catalogue band (lo + roll*(hi-lo+1)//1000) — the band's upper
> range is reachable; (ii) founding validates capital against the
> local_price-QUOTED band (C quotes startup through local_price —
> tier x city multiplier; the quoted min/max bound the validation,
> so a cheaper city's quoted startup validates there); (iii)
> unaffordable overhead stays a REAL cost: it lands in pl_history
> costs in full (no phantom profit or dividend), the payable part
> posts as a leg, and the shortfall becomes business
> `overhead_arrears` — repaid from business cash FIRST in a later
> year (its own leg) before wages and dividends; cash never below 0.
> AMENDMENT 7 (Claude, Codex M10 re-review R5, 2026-11-22): the
> overhead-arrears REPAYMENT is a debt settlement, not a new expense
> — the cash leg and the counter clearance stay, but the repayment
> no longer adds to the repayment year's pl_history costs (the
> expense was recognised in the shortfall year; double-expensing
> understated profit and the dividend).
> AMENDMENT 8 (Claude, Codex M10 re-review R6, 2026-11-22): the
> dividend can never overdraw the business account — NO dividend is
> paid while overhead arrears are outstanding, and the payout is
> capped at min(50% of profit, business cash after this year's bills
> and the arrears catch-up). The household dividend tax is computed
> on the amount ACTUALLY paid. Profit itself stays the R5-corrected
> figure.
