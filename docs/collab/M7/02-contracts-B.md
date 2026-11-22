> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M7 contracts — §UI (B) DRAFT v1

Owner: Kimi B (web UI, pane t12). I am the only writer of this file;
amendments via Claude. Sources: docs/collab/09-roadmap.md M7 row,
docs/collab/07-roadmap-codex.md §M7 (build/play/exit checks),
M7/00-kickoff.md, C's DRAFT 02-contracts-C.md (actions, catalogues,
currency model — consumed verbatim where it freezes a shape; A's and
D's drafts pending at writing). Shared conventions follow the
M5/M6 pattern: feature-module mounts, hidden-until-live, server
reasons verbatim, `known_costs` verbatim, pending pause, typed 409s
rendered verbatim, zero client math, zero stat spoilers, M5-dialect
confirm panels.

M7 turns the creator's country choice and the map into game surface:
where you live, what it costs to be there, whether you may move, the
pet on your sofa, the holiday you saved for, the licence in your
wallet, the venue that checks ID. The UI treats all of it as ordinary
life — cards and tiles, never a map screen.

## 1. Where it lives in the shell

No new tab. Two modules, riding the M4/M5/M6 mount pattern:

**Places module** (`features/places/`) — mounts `#v2PlacesMount` on
the **Assets tab**, directly below the `#v2AssetsMount` assets module.
Contents, top to bottom:
- **Residence card**: the current city as a fact line on the existing
  Home/asset card surface — "Harbour City, Australia" + tier tag. B
  renders A's `state.places.residence` verbatim; `null` (no projection
  / pre-M7 save) hides the whole module, nothing else changes.
- **Move card**: "Move to a new place". The city list comes from C's
  advertised `move_city` SPECS (one per city, M5 dialect: label,
  country, tier, `known_costs`, `enabled` + verbatim `reason` when a
  requirement fails — min_cash, visa job_offer/family, already
  resident). B never computes eligibility; a disabled tile shows C's
  reason. Clicking an enabled tile opens the M5 confirm panel
  (C's `known_costs` lines verbatim, e.g. moving-abroad base +
  per-family-member surcharge) → dispatch `{city_id}`.
- **Licences card**: "Licences". One row per licence from A's
  `state.licences` (stage: none → Learner → Full, country issued) with
  the test actions as mini-tiles bound to C's advertised
  `licence_test` specs (stage order, fee leg per attempt,
  attempts-per-year exhausted → disabled tile with C's verbatim
  reason, below-min-age gate as the visible reason). Theory and
  practical are separate tiles because they are separate server
  stages; the panel restates the fee and any advertised limit.
  Placement rationale: a driving licence is an asset-adjacent enabler
  (car ownership, M5), and Occupation stays work/school. (Freeze
  question for Claude in §7 if anyone prefers Activities.)

**Life module** (`features/life/`) — mounts `#v2LifeMount` on the
**Activities tab**, below `#v2ProjectsMount` and above
`#v2ClubsMount`. Discretionary everyday life. Contents:
- **Pets card**: one card per pet from A's `state.pets` (name,
  species label, age in years, yearly care cost from C's catalogue
  verbatim, gentle status tag from A's vocabulary only). Action
  tiles bound to C's advertised specs: `pet_care`
  (vet/groom/food_boost — the kind selector is C's advertised choice
  input), `rehome_pet` (confirm states progress kept none — it is a
  no-trap exit; the shelter/give choice is C's advertised select).
  An honest "You have no pets" state shows ONLY the adopt tiles, no
  fabricated pet.
- **Adopt tiles**: one per species from C's advertised `adopt_pet`
  specs (fee leg, `min_age` / `housing_gate` failures as disabled
  reasons). Confirm panel asks for the pet's **name** — the one
  free-text input in M7, guarded by server-side typed 400/409
  (empty/too-long name renders the server reason verbatim, M5 error
  dialect); every other input is a select or a toggle.
- **Holidays card**: package tiles from C's advertised `book_holiday`
  specs (base price verbatim, `min_age` reasons, family_ok tag). If
  A's projection carries a current trip (`current_trip`, §4.4), a
  slim "Away: A week at the beach" line renders above the tiles and
  disappears when the trip ends; if A declines the field, the card
  stays tile-only (honest absence, no countdown invented client-side).
- **Nightlife card**: venue tiles from C's advertised
  `nightlife_visit` specs, shown only when C advertises any (C gates
  availability on the resident city's `nightlife: true`). Each tile
  carries an **18+ badge** from the spec's `adults_only` flag and the
  cover charge from `known_costs`. Under-18: the tile is disabled
  with C's fixed-rule reason ('you must be 18 or older'), never
  hidden — the game says no, it doesn't pretend the venue isn't there.

**Pending pause**: both `#v2PlacesMount` and `#v2LifeMount` join the
`applyPendingPause()` host list — every M7 button disables the moment
a server decision is pending (frozen D finding, M5 precedent).

**Header / Home**: NO new header chips and NO new Home surfaces. Move,
pet, trip, licence and venue beats journal through the existing feed
(C's `place_lines`/`pet_lines` pools + event families; the M4 icon map
fires on the existing kinds — wrk_/money/health/friends/• fallback —
no new feed fields from B).

## 2. Currency and price display

One abstract currency unit across all countries — C's documented
model, exit check ("postpone exchange-rate complexity"). B therefore
renders every figure with the existing `formatMoney` and shows NO
currency conversion, NO exchange UI, and NO derived "cheaper abroad"
math. Price variation between cities is visible only as C's
tier/`living_cost_multiplier` DATA rendered verbatim on move tiles
(e.g. a tier tag), never recomputed client-side.

## 3. Frozen UI behaviour (pins)

- **Zero client eligibility.** Every gate (min_cash, visa, min_age,
  housing_gate, stage order, attempts cap, 18+) is the server's;
  B renders `enabled`/`reason` exactly like M5/M6 tiles.
- **known_costs verbatim** in every confirm panel (move legs, adopt
  fee, care legs, licence fees, package price, cover charge).
- **Typed 409s verbatim** in the panel (M5 error dialect), incl. the
  M5 'price changed' stale-preview refusal on re-confirm.
- **No stat spoilers**: pet `happiness_per_year`, event tradeoffs and
  holiday outcomes are never previewed as stat deltas; C may advertise
  text tradeoffs in spec reasons and B renders those verbatim.
- **No pet-lifespan countdown**: A's pet status vocabulary (§4.3) may
  say "getting on", never "3 years left". Rainbow-day arrives through
  the existing feed/event surfaces only.
- **Free exits visible**: rehome is always an enabled tile (C pins it
  no-trap); a $0-balance life sees enabled free paths and disabled
  paid tiles with reasons — matching D's journey matrix.
- **Hidden until live**: absent `state.places` / `state.pets` (etc.)
  hides the respective card group entirely — no empty cards with
  invented zeros (pre-M7 saves validate to nothing).

## 4. TO A — projection asks (exact)

```jsonc
state.places = {
  "residence": {"city_id": "harbour_city", "label": "Harbour City",
                "country": "Australia", "tier": "high"} | null
}
state.licences = [
  {"licence_id": "driving", "label": "Driving licence",
   "stage": "none" | "learner" | "full",
   "country_issued": "Australia" | null,
   "attempts_used_this_year": {"theory": 1, "practical": 0}}
]
state.pets = [
  {"pet_id": "pet_1", "name": "Biscuit", "species_id": "shelter_dog",
   "label": "Shelter dog", "age_years": 4,
   "care_cost_per_year": 650,
   "status": "healthy" | "getting_on" | "newly_adopted"}
]
state.trip = {"package_id": "beach_week", "label": "A week at the beach"}
             | null        // §4.4 — optional; absence = tiles only
```

1. `state.places.residence`: verbatim render; `null` hides the Places
   module. Confirm the player's creator-country start city resolves to
   a real `cities.json` row (C's loader guarantees ≥1 city per
   creator-country) so the residence line is never empty for a living
   player.
2. `state.licences`: stage + issued country + per-stage attempts used
   THIS year (so the card can show "2/2 attempts used — try again next
   year" verbatim from A's numbers; B never counts). Pre-M7 saves →
   empty list, card hidden.
3. `state.pets`: status vocabulary frozen to the three values above
   (B maps only those; anything else renders as no tag). No
   remaining-years or happiness figures, by the no-spoiler pin.
4. `state.trip`: FREEZE QUESTION — optional. If cheap: the currently
   booked holiday until its events resolve, so the UI can show "Away".
   If it complicates the phase order, say NO and B ships tile-only
   (preferred fallback; do not build it for the UI's sake).

## 5. TO C — spec/action asks (M5/M6 dialect)

- The seven commands from C's §2 table, advertised as specs exactly
  like M5/M6: `move_city`, `adopt_pet`, `rehome_pet`, `pet_care`,
  `licence_test`, `book_holiday`, `nightlife_visit` — `{id, category,
  enabled, reason, limits, known_costs}` + inline target ids
  (`city_id`, `species_id`, `pet_id`, `licence_id`, `package_id`,
  `venue_id`) as B's `assetPayload`, plus advertised inputs where the
  payload needs more than the id:
  - `adopt_pet`: a **name** text input (B sends `{species_id, name}`).
  - `rehome_pet`: a **choice** input (`shelter | give`).
  - `pet_care`: a **choice** input (`vet | groom | food_boost`).
  - `licence_test`: stage is implied by the tile (two tiles per
    licence) — confirm payload `{licence_id, stage}`.
- Availability mirrors C's gates: `nightlife_visit` specs advertised
  only when the resident city has `nightlife: true` (minors still get
  the disabled tile with the fixed 18+ reason — visibility pinned);
  `move_city` advertises ALL cities with per-city `enabled`/`reason`;
  pet care/rehome specs only for the player's own pets.
- Cover charges, fees, move legs, care legs, package prices all ride
  `known_costs`, tier-adjusted per C's currency model — B renders
  verbatim.

## 6. Example (projection + specs → screen)

```jsonc
state.places.residence = {"city_id":"harbour_city","label":"Harbour City",
                          "country":"Australia","tier":"high"}
state.pets = [{"pet_id":"pet_1","name":"Biscuit","species_id":"shelter_dog",
               "label":"Shelter dog","age_years":4,"care_cost_per_year":650,
               "status":"healthy"}]
state.licences = [{"licence_id":"driving","label":"Driving licence",
                   "stage":"learner","country_issued":"Australia",
                   "attempts_used_this_year":{"theory":1,"practical":0}}]
// C spec examples:
// move_city@old_harbour  enabled=false reason="you need $2,000 saved to make the move"
//                          known_costs=[{"label":"Moving company","amount":-2500}]
// adopt_pet@shelter_dog  enabled=true known_costs=[{"label":"Adoption fee","amount":-120}]
// licence_test@driving:practical enabled=true known_costs=[{"label":"Test fee","amount":-80}]
// nightlife_visit@the_quays  enabled=true adults_only=true
//                          known_costs=[{"label":"Cover charge","amount":-15}]
```
Screens: Assets — assets module, then "You live in **Harbour City,
Australia** · high tier", then Move tiles ("Old Harbour — you need
$2,000 saved to make the move", "Harbour City — already your home"),
then Licences ("Driving licence — Learner · Australia · theory 1/1 used
this year" + [Take the practical test −$80]). Activities — projects,
then Pets card "Biscuit · Shelter dog · 4 yrs · ~$650/yr care"
([Vet visit] [Grooming] [Rehome…]) + adopt tiles ("Adopt a Shelter dog
−$120"), Holidays tiles, Nightlife tiles ("The Quays · 18+ · −$15").

## 7. File manifest (B-owned)

- NEW `web/static/features/places/{places.js,places.css}` — residence
  line, Move card (spec tiles + confirm), Licences card.
- NEW `web/static/features/life/{life.js,life.css}` — Pets card +
  adopt tiles, Holidays card, Nightlife card (+ optional Away line).
- `web/static/game.html` — `#v2PlacesMount` (Assets, below the assets
  module) + `#v2LifeMount` (Activities, below projects) + 2
  stylesheet links.
- `web/static/game.js` — `FEATURE_MODULES` registration (+2 keys),
  both hosts in `applyPendingPause()`.
- `web/static/adapter.js` — pass-throughs only (`places`, `pets`,
  `licences`, optional `trip`) + `normalizeAction` payload passes for
  the seven M7 ids + advertised inputs (name text, rehome/care
  choices). No derived figures.
- TESTS: NEW `tests/web_v2_places_dom.mjs` + `tests/web_v2_life_dom.mjs`
  (disabled-reason verbatim, confirm payloads incl. name/choice inputs,
  18+ badge, hidden-until-live, honest absence, typed-409 verbatim,
  update/unmount); browser probes at 390/320 with `scrollWidth@320`
  checks; evidence screenshots in `docs/collab/M7/`.

## 8. Cross-refs, open questions, non-goals

- `02-contracts-A.md` (pending): §4 lists the four asks (residence
  guarantee, licences attempts, pet status vocabulary, optional trip).
- `02-contracts-C.md` (DRAFT): §5 consumes C's §2 table + currency
  model verbatim; assumes C's advertised-spec dialect per M5/M6.
- `02-contracts-D.md` (pending): D's journeys land on the frozen
  tiles — move-abroad refusal→success, pet adoption→rainbow-day,
  licence second attempt, $0 free paths (disabled paid tiles WITH
  reasons), 18+ refusal probes.
- **Open questions for Claude:** (1) Licences on Assets vs Activities
  (B prefers Assets, car-adjacent; one-line ruling suffices);
  (2) ratify the optional `state.trip` ask (§4.4) or strike it.
- Non-goals (pinned): no map screen, no geography navigation, no
  exchange-rate UI, no stat spoilers, no pet-death countdown, no new
  header chips or Home surfaces, no client-side eligibility or price
  math, no weekly micromanagement.
