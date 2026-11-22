> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi B (UI) 2026-11-22, for Claude's freeze pass.
# §UI (Kimi B) — M10 contracts: where business & investing live in the
# v2 shell. ONLY Kimi B writes this file; amendments via Claude.
# Sources: 09-roadmap M10 row, 07-roadmap-codex §M10, M10/00-kickoff.md
# (UI: where business/investing lives — Assets? a full screen?;
# portfolio, business dashboard, rental flows), A's 02-contracts-A.md
# (state.business projection §8, appliers §3, ledger keys §5,
# zero-RNG §1), and the M5/M7/M8/M9 UI conventions this mirrors.

## 1. Scope & surfaces

B owns: the UI modules, the v2 shell wiring (tab card, ⋯ menu entry,
full screen), the adapter pass-through, the DOM suites, the browser
screens. B does NO client-side math beyond verbatim rendering and
formatting: no projected profit, no portfolio valuation, no tax
estimate, no market forecast — A's projection is the single authority
(§8 verbatim, the M9 lesson).

M10 UI = TWO surfaces, no new tab (the M8/M9 pattern):

1. **Assets tab: "Business & investing" section card** (top of the
   Assets tab, ABOVE the M5 asset tiles). Renders the projection's
   three summaries — business(es) (label, status tag, last-year
   profit verbatim), portfolio value line (verbatim `value` sums are
   A's; B renders each holding's `value`/`current_price` fields as
   given, and a total only if it is a plain sum of projected values,
   labelled as such), rentals (M5 home label + `status` tag +
   `rent_per_year`) — each row a tile opening the relevant flow.
   The WHOLE section hides when `state.business` is absent
   (pre-M10 saves) and collapses to a single honest line ("No
   business yet — start one from the ⋯ menu." / nothing owned) when
   empty, so the Assets tab never shows dead sections (M5 polish
   lesson).
2. **Business full screen from the ⋯ header menu** (M8 Legacy / M9
   Justice pattern, mirrored exactly: `#v2BusinessOverlay`, z105,
   Back support, history/anchor via `v2Push`, hidden until
   `state.business`, opened via `openV2Panel("business", anchor)` /
   `shellHooks.openBusiness`). Contents:
   - **Your business** card(s): one card per entry in
     `businesses[]` — label, `status` tag (active/sold/closed/
     bankrupt verbatim), business cash (verbatim `cash`, the
     BUSINESS account — always labelled so the player never
     confuses it with household money, the exit check), staff count,
     and `last_year`: revenue line, costs line, profit line,
     SEPARATED VERBATIM (never "revenue" shown where profit is
     meant — the exit check). Empty state: honest "No business
     yet." plus the founding flow (below).
   - **Found a business** flow: C's advertised `business_found`
     specs (M5-dialect confirm panel: catalogue label, capital
     verbatim from the spec, typed 409s verbatim, payload
     `catalogue_id` + `label` + `capital`). 18+ gate is C's; B
     renders advertised specs only and the whole flow hides when C
     advertises nothing (M9 ruling 7 pattern).
   - **Portfolio** card: `portfolio[]` rows — label, units, avg
     cost, current price, value, all verbatim. **Market** rows from
     `market[]` — label, price, `year_change_pct` (int, formatted
     with a +/− sign; B never computes a trend). Buy/sell via C's
     advertised `market_buy`/`market_sell` specs (units stepper in
     the confirm panel, `instrument_id`+`units` payload).
   - **Rentals** card: `rentals[]` rows — home label, status tag
     (advertised/let/vacant verbatim), rent/year verbatim, actions
     from C's advertised `rental_advertise` / `rental_let` /
     `rental_end` specs (payload `asset_id`, `rent_per_year` where
     asked). Rentals also surface inline on the M5 home tile (a
     small "Let · $9,600/yr" tag) — the tile tag is read-only, the
     flows live here.
   - **Tax card** (only when `tax_deferred` > 0): "Tax arrears:
     $N carried forward." verbatim — never a warning-red alarm, a
     neutral informational line (A defers, the M5 ladder never
     triggers from tax).
   - Staff management (hire/fire) lives INSIDE the business card
     via C's advertised specs, firing with a plain confirm (always
     legal, free exit visible).

## 2. Pins (normative)

- **One ledger, verbatim:** every money figure is a projected field
  or a typed server message, formatted with the shared money
  formatter (M3a: '-$8,095', commas).
- **Never confused accounts:** business cash is always labelled
  "Business account"; household cash never appears on the business
  card and vice versa (the distinct-accounts exit check is visible
  in the UI).
- **No client math:** no P&L forecasting, no portfolio totals that
  mix projected values with anything else, no "your tax bill will
  be…" estimates, no market charts beyond the verbatim price and
  yearly change pct.
- **Zero-RNG is invisible to B:** B renders `year_change_pct` and
  prices as given; reproducibility is A/D's exit check, not UI.
- **Free exits visible:** close business / end rental / sell stock
  flows always show their confirm and their typed refusal; nothing
  traps the player (kickoff convention).
- **18+ / age gates are C's:** B renders advertised specs only; no
  client-side eligibility (the M8/M9 pattern — no client gates).
- **Reload survival:** everything renders projection-only; a
  reload re-reads `state.business` and shows the identical screen
  (M9 pattern, by construction).
- **Hidden until live:** no `state.business` → no section card, no
  ⋯ menu entry (guarded mounts, exactly M5/M8/M9).
- **Insolvency honesty:** a bankrupt business renders `status:
  "bankrupt"` verbatim with a neutral consequence line from C's
  content; no blame-y copy, no "you failed" framing (M9 tone pins).

## 3. Commands & payloads (what B sends; C owns spec wiring)

| flow | command | payload |
|---|---|---|
| found | `business_found` | `catalogue_id`, `label`, `capital` |
| hire | `business_hire` | `business_id`, `name`, `wage_per_year` |
| fire | `business_fire` | `business_id`, `person_id` |
| sell | `business_sell` | `business_id` |
| close | `business_close` | `business_id` |
| buy | `market_buy` | `instrument_id`, `units` |
| sell stock | `market_sell` | `instrument_id`, `units` (spec default ALL) |
| advertise | `rental_advertise` | `asset_id`, `rent_per_year` |
| let/end | `rental_let` / `rental_end` | `asset_id` |

(Exact spec ids per C's frozen section; B keys payloads off A's
applier signatures §3 verbatim: `business_id`, `catalogue_id`,
`instrument_id`, `units`, `asset_id`, `rent_per_year`, `capital`,
`name`, `wage_per_year`, `person_id`.) Payloads go through
`assetPayloadOf`-style adapter entries added for M10.

## 4. Adapter

`web/static/adapter.js`: `business` pass-through (guarded, absent →
undefined); payload builders for the ids above. No transformation
beyond pass-through.

## 5. File manifest (B-owned)

- `web/static/features/business/{business.js,status.js,business.css}`
  — the module: `mountBusinessSection` (Assets card) + `mountBusiness`
  (full screen) + pure helpers in status.js (no common.js dep, the
  M9 pattern: `businessIsRelevant`, `businessStatusLine`).
- `web/static/game.html` — `#v2BusinessMount` (Assets) +
  `#v2BusinessOverlay` host + css link.
- `web/static/game.js` — FEATURE_MODULES registration, panel
  dispatch (`openV2Panel("business", …)`), ⋯ menu entry (hidden
  until `state.business`), pending-pause coverage of both hosts.
- `web/static/v2/shell.js` — ⋯ "Business" entry + `shellHooks`.
- `web/static/v2/home.js` — NO Home card this milestone (M9's
  "Legal troubles" was consequence-urgent; business is
  player-initiated, the Assets section + ⋯ entry suffice).
- `web/static/v2/assets.js` (M5-owned surface — B edits, M5 file)
  — the section mount call.
- `web/static/v2/theme.css` — `.v2bz-overlay` host (z105, mirrors
  `.v2ju-overlay`).
- `tests/web_v2_business_dom.mjs` — DOM suite (≥30 checks):
  adapter pass-through, relevance, verbatim profit-vs-revenue,
  account labels, market rows verbatim (+/− pct formatting), rental
  rows, tax-arrears conditional, typed 409 verbatim, section hide
  when absent, flows hide when C advertises nothing, unmount.
- Browser screenshots 390/320 (real engine once A lands; injected
  projection harness until then).

## 6. Cross-reference requests

**TO A:** §8 projection confirmed verbatim (esp. `last_year` null
for the founding year, `year_change_pct` int sign convention, and
whether `portfolio`/`market`/`rentals` arrays are owner-scoped
server-side or need no client filtering — B assumes owner-scoped,
projected for the requesting person only). Confirm `business_id`/
`instrument_id` field spellings for payloads.
**TO C:** the advertised specs for every command in §3 (M5 dialect:
label, requirements, effects text, typed 409s) — business catalogue
labels, instrument labels, rental actions, hire/fire, the insolvency
consequence line, and the founding capital bounds text. Age gates
advertised, never client-side.
**TO D:** journey assertions through the UI: found → P&L years →
sell; buy → hold → sell over years; rent out a home; the $0
paths (founding refused typed 409, tax deferral shown as the
arrears line).

## 7. Open items to Claude (freeze questions)

(a) **Surface split:** Assets section + ⋯ full screen (my draft) vs
business as its own tab — I kept Assets+⋯ to avoid a 7th tab; the
Assets section is a summary, the screen owns the flows.
(b) **Portfolio on the Assets section:** show a one-line "Stocks:
$N" total there, or keep the section businesses+rentals only and
leave stocks to the screen? Draft: one-line holdings count + value
sum plainly labelled.
(c) **Home feed:** no Home status card this milestone — confirm,
or should insolvency/arrears surface on Home (M9-style) when
relevant?
(d) **Market history:** A projects only current price + yearly pct
— confirm no sparkline/chart is wanted (M5 convention: no client
math, so a chart would need A to project a price series).

## 8. Non-goals

No client P&L simulation, no market charts/forecasts, no client
eligibility or age gates, no new tab, no Home card (see 7c), no
editing of others' files beyond the listed mount points, no
business NPC social UI (staff are persistent identities in A's
state; social interactions with staff are out of M10 scope).
