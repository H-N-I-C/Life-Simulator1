> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M10 contracts — §Content & rules (C) DRAFT v1

Owner: Kimi C (pane t15). I am the only writer of this file;
amendments via Claude. Sources: 09-roadmap M10 row, 07-roadmap-codex
§M10 (build/play/exit checks quoted below), M5-M9 conventions
(contracts first, per-owner files, one ledger, typed 409s, free
exits, cash can't go below 0, 18+ for contracts, undo/replay, per-
life owner scoping, businesses join M8 bequests).

Exit checks (Codex §M10, normative for my content): revenue is not
confused with profit; financing and insolvency balance; staff have
persistent identities; ownership survives succession. C's content
carries the first two honestly (P&L-shaped data, never revenue-
as-profit copy); staffing identity and succession are A's.

C owns: business-type catalogue, market sectors/instruments
catalogue, tenant events, business events, age gates. A owns the
business entity + yearly P&L phase, the seeded market, rentals on
M5 owned homes, tenants, taxes, inheritance, migration; B owns the
surfaces; D owns the validator and journeys.

---

## 1. Data — `src/game/content/business/`

Loud loaders (M5-M9 pattern), original names, money ints, the M5
tier quote (Amendment 1 pricing: quote(base, residence_country) ×
city multiplier through A's local_price — M10 quotes go through the
same `_local_quote` helper C already owns).

### 1.1 `businesses.json` — business types (one complete loop each)

```json
{
  "schema_version": 1,
  "businesses": [
    {
      "business_id": "corner_bakery",
      "label": "Corner bakery",
      "description": "Flour, dawn, and a queue that judges me daily.",
      "sector": "food",
      "startup_cost": 8000,
      "staff_min": 1, "staff_max": 4,
      "wage_per_staff_per_year": 24000,
      "overhead_per_year": 6000,
      "revenue_band_per_year": [30000, 65000],
      "failure_chance": 0.12,
      "sell_value_band": [0.5, 1.4],
      "min_cash_to_start": 12000,
      "min_age": 18
    }
  ]
}
```

Field rules: unique id; original label/description (non-glamour,
honest about grind); `sector` from the frozen sector vocab (§1.2);
`startup_cost` int > 0; wage/overhead ints ≥ 0; revenue band
lo < hi with overhead + wages < hi (a well-run year CAN profit —
the exit check "revenue is not profit" is honoured by bands that
make costs real); `failure_chance` in (0, 0.3); sell value band
multipliers on startup_cost; `min_cash_to_start` ≥ startup_cost
(the no-debt-trap guard: a business never forces a loan, loans
remain a choice); min_age 18 (contracts). ≥6 types across sectors:
corner_bakery (food), bike_repair_shop (services), online_craft_store (retail), food_truck (food, cheaper, higher failure), bookkeeping_service (office, needs the office path... no — needs skills? keep sector-only), small_orchard (farming-flavoured, slow, high sell value).

### 1.2 `market.json` — sectors and instruments (the seeded market)

```json
{
  "schema_version": 1,
  "sectors": {
    "food":   {"drift_per_year": [-0.05, 0.08]},
    "services": {"drift_per_year": [-0.03, 0.10]},
    "retail": {"drift_per_year": [-0.08, 0.12]},
    "works":  {"drift_per_year": [-0.10, 0.15]}
  },
  "instruments": [
    {
      "instrument_id": "broad_index_fund",
      "label": "A broad index fund",
      "kind": "fund",
      "sectors": ["food", "services", "retail", "works"],
      "fee_per_trade": 10,
      "min_age": 18
    },
    {
      "instrument_id": "food_sector_fund",
      "label": "A food-sector fund",
      "kind": "fund",
      "sectors": ["food"],
      "fee_per_trade": 10,
      "min_age": 18
    },
    {
      "instrument_id": "works_shares",
      "label": "Works-sector shares",
      "kind": "shares",
      "sectors": ["works"],
      "fee_per_trade": 20,
      "min_age": 18
    }
  ]
}
```

Transparent fictional-market rules (Codex build pin): each sector
has a yearly drift band; A's market engine draws the sector drift
ONCE per year on the seeded stream (stored, replay-stable); an
instrument's return = the mean of its sectors' drifts. No live
feeds, no crypto-flavoured instruments, no options. Loader: sectors
referenced by businesses and instruments must exist; instruments ≥3
spanning diversified vs concentrated; fees ≥ 0.

### 1.3 `rentals.json` — tenant catalogue data (A owns tenancy state)

C's side is small: tenant NAME pools (original given names) and
`rent_pricing`: {" Vacancy months expectation": ...} — no: C owns
only the content constants A's rental engine consumes:

```json
{
  "schema_version": 1,
  "tenant_names": ["Mara", "Theo", "Ines", "Kofi", "June"],
  "rent_multiplier_of_upkeep": 3.0,
  "vacancy_chance": 0.25,
  "default_lease_years": 1
}
```

`rent_multiplier_of_upkeep` × a home's M5 bills/upkeep sets the
yearly rent A charges (one formula, A applies); vacancy_chance is
A's yearly draw (seeded); tenant names feed A's persistent tenant
identities (the exit check). ≥12 names.

## 2. Rule actions (C-owned, M3-M9 dialect)

| action | payload | gate (409 reason) | money |
|---|---|---|---|
| `start_business` | `{business_id}` | under 18; below min_cash_to_start; already own one (ONE business per life in M10 — scope pin, freeze item) | one leg `m10:biz:start:{business_id}` expenses |
| `close_business` | `{reason: "sell"\|"fold"}` | no business; fold always legal (no trap) | sale: one `m10:biz:sell:{business_id}` income leg at A's computed value; fold: none |
| `hire_staff` / `lay_off_staff` | `{n}` | staff bounds (C catalogue) | none here — wages post in A's P&L phase |
| `invest` | `{instrument_id, amount}` | min_age 18; amount ≤ cash; amount ≥ some floor (100) | one leg `m10:invest:{instrument_id}` expenses + A's portfolio record |
| `divest` | `{instrument_id, amount}` | holding ≥ amount | one leg `m10:divest:{instrument_id}` income at A's stored value |
| `rent_out_home` | `{asset_id}` | owns the home; not already rented; not living in it (A resolves occupancy) | none upfront; rent legs post in A's phase `m10:rent:{asset_id}:{year}` |
| `end_tenancy` | `{asset_id}` | tenancy exists | none |

Every paid command re-checks cash BEFORE any mutation (the standing
cash-can't-go-negative rule) and A's appliers re-check inside.
Wages, overhead, revenue, drift, rent, and taxes post ONLY in A's
yearly P&L phase (one phase, ledger-clean); C never posts recurring
legs. Taxes are A's; C's events reference amounts already posted.

## 3. Event families (`m10_*`, single dispatch path)

All actor-only, free exits, public audience, per-life `m10_seen`
cooldown (2-year), gated on A's leaves (`business_state`,
`owns_business`, `has_tenancy`, `portfolio_value_at_least` — new
leaves C registers, delegating to A's accessors, absent → False):

- `m10_biz_*` (≥8): the health inspector, a supplier doubles prices,
  a star review, a quiet month (honest lean times), an employee
  quits (persistent identity named from A's staff record), a
  equipment breakdown (paid repair / ride it out), a buyout offer
  (stored-offer pending via A), tax-season dread (A's number quoted
  verbatim from the projection — never invented).
- `m10_mkt_*` (≥6): the market dips (diversified funds hurt less —
  stated via consequences, not advice), a hot year, the broker's
  fee letter, panic-selling temptation (sell-or-hold choice with
  honest framing), a dividend year, a scam "tip" (the too-good
  tip-off pattern from M5, min_age 18).
- `m10_ten_*` (≥6): the tenant who pays late, the tenant who
  overpays (honest dilemma), a broken boiler at the rental, the
  vacancy month, the lease renewal, a tenant leaves a gift.
- `m10_rent_*` (≥4, the landlord-side mirror): the nightmare tenant
  (eviction path — costs money, takes time, honest), the dream
  tenant, rent-rise letter, selling a rented home (A: tenancy ends
  or transfers per A's rule).

Tone: business is grind-flavoured, non-glamorous, consequence-led
(the M9 contract's honesty rules apply mutatis mutandis). No
get-rich copy; the bands in §1 guarantee work out-earns speculation
on average.

## 4. Age gates

- All business/invest actions 18+ (contracts).
- `rent_out_home`/`end_tenancy` 18+ (M5 ownership is already 18+).
- Events: business/market events 18+; tenant events ride the
  tenancy (implicit age); no child-facing M10 events at all (a
  child life simply never sees this surface — pre-M10 saves and
  young lives stay silent).

## 5. Journal pools

`business_lines.py`: started/opened-the-shop, lean_year, good_year,
sold, folded, hired, staff_left, invested, divested, tenant_moved_in,
tenant_moved_out, rent_received (colour only — A's ledger carries
the truth), market_year. Original, honest, no revenue-as-profit
claims.

## 6. File manifest (C)

- `src/game/content/business/{businesses,market,rentals}.json` +
  `__init__.py`
- `src/game/content/events/m10_{biz,mkt,ten,rent}.json`
- `src/game/events.py` — 4 new leaves (additive, absent → False)
- `src/menus/rule_actions.py` — 7 commands, gates, business_specs,
  `m10_` prefixes in the m7_events slot, journal hooks
- `src/game/content/journal/business_lines.py`
- Tests: `tests/test_business_content.py`, `tests/test_rules_
  business_actions.py`, `tests/test_rules_m10_events.py` (×3 seeds)

## 7. Open items

**A:** business entity + P&L phase order (after finance, before
m5_events? C proposes finance < **m10_pl** < m5_events so a lean
business year lands before personal money events); the seeded
market engine + stored drift; rentals on M5 homes + tenant
identity; the four accessors the leaves delegate to; inheritance
(M8 bequest join).
**B:** surfaces per kickoff (Assets extension vs full screen —
C indifferent, B decides; C's specs carry category "business").
**D:** validator (bands sanity, revenue≠profit probes, journey:
start → lean year → recover → sell; buy/hold/sell stock; rent out
a home → vacancy → re-let; conservation; $0 liveness).
**Claude:** freeze pass; ONE scope pin to ratify: ONE active
business per life in M10 (the Codex build pin promises one complete
loop, not an empire builder) — C's catalogue and A's entity both
assume it.
