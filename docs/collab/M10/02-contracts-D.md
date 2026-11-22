> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M10/00-kickoff.md, with 09-roadmap.md (M10 row)
and 07-roadmap-codex.md §M10 as the normative build/play/exit
quotes. A/B/C keep their own sections in 02-contracts-A.md / -B.md /
-C.md (all DRAFT v1, 2026-11-22); Claude freezes when cross-refs
agree. Conventions ride the M5-M9 kickoffs: one ledger, typed
400/409, free exits, cash never below 0, 18+ for contracts,
undo/replay byte-identical, per-life owner scoping, businesses join
M8 bequests by asset id.

Codex §M10 (normative): "Revenue is not confused with profit,
financing and insolvency balance, staff have persistent identities,
and ownership survives succession. Split investments/rentals into a
follow-up release if the business loop is not yet coherent."
Play check: "Save startup funds, operate a business through a
difficult year, hire someone and sell or pass ownership onward;
compare it with salaried work."

D owns the M10 content validator, the M10 browser/HTTP journeys,
the exit-check probes, and the evidence under
`docs/collab/evidence/M10/**`. D never edits production data to
make validation pass and never reimplements the seeded market, P&L
or tax math — every assertion reads the frozen projections and
dispatches the frozen commands; expected values are explicit
fixtures or recomputed from the PUBLISHED constants only (A's
config: tax rate, payout ratio, goodwill band — read from A's
module when landed, never redefined).

Fixed gates D pins: one ledger with DISTINCT ACCOUNTS (the
household and the business post to separate ledger owners — every
M10 leg names its account; per-account conservation: each account's
delta == its legs' sum, so revenue is never confused with profit
and household cash is untouched by business P&L); cash never below
0 on ANY account (typed 409 before any leg; an unaffordable tax
DEFERS, never overdraws); free exits everywhere (close is always
legal; a $0 life keeps a lawful path — salaried work is never
gated); 18+ for every contract; undo/replay byte-identical and
TWIN-SEED MARKET REPRODUCIBILITY asserted verbatim (two saves with
the same creation seed see the same price history — the zero-rng
exit check); staff are persistent identities (a minted NPC with a
stable person identity that survives across years, and the
business's succession); ownership survives succession (a business
named in an M8 bequest re-points owner_id to the bequest heir, else
the successor; the business account and staff carry unchanged).

## D1 — M10 content validator (`tools/validate_m10_business.py`)

    python3 tools/validate_m10_business.py
    # human + JSON report -> docs/collab/evidence/M10/validate-m10-business.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only; unlanded families report PENDING(owner) and
never gate).** C's catalogues — `src/game/content/business/
{businesses.json, market.json}` plus C's `m10_*` event families
(production `validate_event3` stays the structural authority; D
mirrors it like M5-M9) — and A's published config constants (tax
rate, payout ratio, goodwill band, volatility band bounds — cross-
ref A §12a).

**Checks (fail with file+id+rule):**
1. Structural: unique stable ids; `schema_version`; required keys
   per the frozen schemas; sector vocabulary exactly as C freezes
   it; instrument kinds exactly as frozen.
2. Economics: all money ints >= 0 (startup_cost > 0); the
   well-run-year data rule (C's own loader rule: wages + overhead <
   revenue band hi — a well-run year CAN profit); revenue bands
   ordered (lo < hi); sell_value_band multipliers ordered, positive,
   data-bound (e.g. 0.1-3.0); failure_chance in [0, 1).
3. Market data: instrument base prices int > 0; yearly volatility
   band within A's frozen bounds; dividend yield >= 0 and
   data-bound (e.g. <= 0.2); at least one LOW-volatility
   instrument (a poor life can save without a casino — the
   soft-lock data check).
4. Age gates: every contract surface (found, stock buy, let) gated
   18+ in the data (the kickoff fixed rule); content never offers a
   contract to a minor.
5. Foreign keys: event ids referenced from catalogues resolve in
   loaded m10 event content; condition kinds within the frozen v3
   vocabulary plus C's M10 additions (`owns_business`,
   `business_profit_at_least`, `holds_instrument`, `lets_home` —
   production checker); effects may not write business/market/
   portfolio/rental envelope fields directly (the M3 event-records
   rule).
6. EPYTHON: no Python/eval/exec in authored strings; EDUP/ERESKIN
   (ERESKIN WARN); EAUD: player-addressed `m10_*` events use
   `audience.scope: "public"` (the standing M5-M9 delivery rule);
   EFREE: every `m10_*` event has a free option (the standing
   soft-lock rule).
7. Reachability: >= N business types (C freezes; propose >=5)
   across sectors; >= N instruments (propose >=5) across volatility
   bands; at least one executable path from a normal new life to
   founding (startup cost reachable on a saved wage within a normal
   lifespan) and to one stock purchase — without a paid gate before
   wage income.

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/`, `*.m10.*` segment, expected code
in the first filename segment (a fixture that passes is a test
failure): `EPRICE.negative.m10.json`, `EBAND.inverted.m10.json`
(revenue band hi < lo), `ENOPROFIT.impossible-year.m10.json` (wages
+ overhead >= revenue hi — the well-run-year rule), `EVOL.band.m10.json`
(volatility outside A's bounds), `EAGE.minor-contract.m10.json`
(found min_age < 18 — the fixed rule), `EREF.unknown-event.m10.json`,
`EAUD.private-audience.m10.json`, `ESCHEMA.missing-free-exit.m10.json`,
...

## D2 — M10 journeys (`tests/browser/m10_journeys.py` + `tools/m10_journeys.py`)

Runner reuses the M3-M9 harness (JourneyCtx, decline-preference
drains, balance-based cash fixtures, TMPDIR=~/.lifesim-tmp, one
headless Chromium, evidence to
`docs/collab/evidence/M10/journeys.{md,json}` + `m10-*.png`).
Honesty rules unchanged: PENDING(owner, want) until the frozen
surface lands; FAIL only when the surface exists and behavior is
wrong; rejections assert the exact typed 400/409 BEFORE any leg;
previews assert advertised == dispatched == posted; 390 AND 320.
All journeys ride the real commands; no in-process business setup.

- **m10_j1_business_loop** (the kickoff's journey): save startup
  funds (fixture income only) -> found via C's advertised spec
  (capital leg pair: household `m10:found:{id}` −, business
  `m10:capital:{id}` + — TWO accounts, the exit check; advertised
  == charged; unaffordable capital refuses typed 409 BEFORE any
  leg) -> operate through a difficult year: the yearly P&L posts on
  the BUSINESS account (`m10:pl:{id}:{turn}` revenue/cost pair);
  assert the projection's `last_year` separates revenue from costs
  and profit (never confused — exit check); a POSITIVE-profit
  distribution posts `m10:dividend` to the household at the frozen
  payout ratio (advertised figure); the household's balance moved
  ONLY by the distribution, never by the business's costs (the
  distinct-accounts exit check, asserted per-account: business
  delta == business legs; household delta == household legs).
- **m10_j2_insolvency_and_exit**: drive a business to business
  cash < 0 (C's hardest sector + a staffed hard year, bounded) ->
  insolvency: status bankrupt, the household owes NOTHING
  (limited-liability rule — no household leg from the failure);
  close/sell are always legal before and after; close returns the
  remaining business cash as ONE transfer leg; sell posts
  `m10:sale:{id}` at the frozen goodwill formula (advertised ==
  charged).
- **m10_j3_staff_identities**: hire via the frozen command (an NPC
  mints with a persistent person identity — name/wage on the
  record); the wage posts yearly from the BUSINESS account under
  `m10:wage:{id}:{pid}:{turn}`; fire is always legal and posts a
  small severance (business account); the staff identity persists
  across years (same pid, the exit check) and does NOT appear as a
  family member (an employee, not a relative — the M4 mint pattern).
- **m10_j4_market_twin_seeds** (the reproducibility exit check,
  verbatim): two saves created with the SAME creation seed see the
  SAME market — buy an instrument in each (current hash price ==
  advertised quote), age both, and assert the projected price
  histories are IDENTICAL lists; undo + replay in one replays the
  same appended prices (zero rng). Sell: income leg + the frozen
  tax leg on the REALIZED GAIN only (a loss posts no tax — the
  frozen simple rule, asserted with a loss sell).
- **m10_j5_rentals**: advertise an OWNED M5 home (typed 409 on a
  rented/never-owned home — advertised == enforced); the let leg
  posts yearly `m10:rent:{asset_id}:{turn}` to the household
  (taxed); end is always legal and stops the legs next year; a let
  home under mortgage keeps letting (A's frozen allowed rule) with
  rent legs and mortgage legs coexisting; tenant default/arrears
  arrive only through C's events with free exits (the standing
  probe).
- **m10_j6_tax_and_zero**: the yearly tax leg computes from the
  year's taxable income at the frozen flat rate (`m10:tax:{turn}`,
  category tax); at $0 the tax DEFERS (tax_deferred counter grows,
  NO overdraft, the M5 ladder never triggers from tax) and catches
  up on the next affordable year; a $0 life keeps salaried work
  ungated (the lawful path); the standing $0 no-hard-lock sweep
  runs across m10 pendings.
- **m10_j7_succession**: a business named in an M8 bequest passes
  to the bequest heir (owner_id re-points; staff and the business
  account unchanged; sold/closed history stays); unnamed ->
  successor; portfolio holdings re-point owner-keyed; let homes
  keep letting across the seam; a second succession keeps the
  staff identities intact.
- **m10_j8_conservation_migration_ui**: per-account conservation
  every audited year (household delta == household legs; business
  delta == business legs); occurrence keys post once (per-envelope
  counters, replay never collides); reload byte-identical; undo
  across a financed year replays byte-identically; pre-M10 save ->
  three empty envelopes, no invented businesses/holdings/prices;
  B's surfaces: the Assets "Business & investing" card and the
  full screen from the ⋯ menu at 390 AND 320, projection verbatim.

## D3 — Exit checks as standing probes

Each Codex §M10 sentence is a named, repeatable probe: (a) revenue
≠ profit (j1 — `last_year` fields and per-account leg sums); (b)
financing/insolvency balance (j2 — limited liability asserted as
ZERO household legs from a bankruptcy; cash never below 0 on any
account); (c) staff persistent identities (j3 — same pid across
years and succession); (d) ownership survives succession (j7 — the
bequest seam). Twin-seed market reproducibility (j4) and the
distinct-account conservation (j1/j8) are standing probes reused by
the M10 liveness sweep (calibrated with Claude after the first run,
the M4 pattern).

## D4 — Standing probes carried forward

- M5 money-conservation family EXTENDED to per-account sums (the
  one poster's per-owner balances are the authority; the household
  account and each business account reconcile separately).
- The M5-M9 free-exit, public-audience and no-hard-lock probes
  extend to `m10_*` events; the $0 sweep serves m10 pendings.
- Per-life owner scoping: portfolio holdings and businesses are
  owner-keyed; the deceased's records stay readable; the successor
  starts with the bequest/succession state only.

## D5 — File manifest (D-owned only)

- `tools/validate_m10_business.py` + `tests/content/fixtures/invalid/*m10*.json`
- `tests/browser/m10_journeys.py`, `tools/m10_journeys.py`
- `docs/collab/evidence/M10/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Config freeze: the flat tax rate + payout ratio + goodwill band
   (A §12a — proposed 20% / 50%) — published module path + names
   for the validator and journeys.
2. Envelope freeze: `env["businesses"]` / `env["market"]` /
   `env["portfolio"]` shapes (A §2) and the business-account ledger
   owner addressing (the per-account posting dialect the one poster
   exposes).
3. The finance-phase step freeze: the 2d block's order (P&L ->
   market -> rentals -> tax) and the insolvency/deferral evaluation
   points; `market.price(env, instrument_id)` accessor name.
4. Projection freeze: `state.business` (A §8) incl. `last_year`'s
   revenue/costs/profit split and `tax_deferred`.
5. Migration freeze: three empty envelopes; homes without a
   `rental` key never let out; nothing invented.
6. Twin-seed reproducibility: the creation fingerprint the market
   hashes from (D asserts two same-seed saves see identical price
   histories — verbatim exit check).

**TO C (content/rules), exact:**
1. Catalogue freeze: `content/business/` paths, the businesses/
   market schemas, the sector + instrument vocabularies, counts,
   and the well-run-year data rule (validator check 2).
2. Command freeze: found / hire / fire / sell / close / market buy/
   sell / advertise / let / end — ids, payload dialects, typed
   400/409 BEFORE any leg, advertised known_costs and the market
   quote accessor wired into the specs (advertised price ==
   dispatched price to the dollar).
3. Event freeze: `m10_*` families (business beats, tenant
   defaults/arrears, market moods) riding the single v3 path;
   `audience.scope: "public"`; free exits; effects never write
   envelopes directly (transitions stay in A's appliers).
4. Age gates: 18+ for every contract surface in the data (fixed
   rule).

**TO B (UI), exact:**
1. Hosts/selectors freeze: the Assets "Business & investing" card
   and the full-screen mounts (business dashboard, portfolio,
   market, rentals, tax card) so D's DOM probes assert the real
   mounted UI at 390/320.
2. Pending-pause coverage for every M10 tile; server figures
   verbatim, zero client math (prices, P&L, tax — all projected).

**FROM D to all:** journeys/validator ship against the frozen
surface only; until `state.business` and the commands land, every
M10 step reports honest PENDING with the owner named — never a
fabricated pass. The business journeys never skip the real
yearly P&L: no in-process revenue injection, no forced market
moves — every figure is the engine's posted leg or published
quote.

## Planning self-check

- [x] Sources read: M10 kickoff, the M10 roadmap row, codex §M10
  (via A §1's quote), A/B/C DRAFTs; owner file only; no code.
- [x] The kickoff's D journey list covered verbatim (start a
  business -> profit/loss -> sell; buy/sell stock over years; rent
  out a home; conservation; $0 paths) plus the Codex exit checks as
  named probes (revenue != profit, insolvency limited liability,
  staff identities, succession) and the twin-seed reproducibility
  check verbatim.
- [x] M5-M9 standing probes carried forward (per-account
  conservation is the new M10-specific extension; public audience,
  free exits, $0 no-hard-lock, 18+ fixed rule).
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
