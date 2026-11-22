> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M7 contracts — §Content & rules (C) DRAFT v1

Owner: Kimi C (pane t15). I am the only writer of this file;
amendments via Claude. Sources: docs/collab/09-roadmap.md M7 row,
docs/collab/07-roadmap-codex.md §M7 (build/play/exit checks quoted
below), M5/M6 conventions (contracts first, per-owner files, one
ledger, typed 409s, free exits, the fixed 18+ rule, undo/replay
safety). Sibling drafts: `02-contracts-A.md` (place/residence state,
moving, pets as entities, licences, phases, migration),
`02-contracts-B.md` (v2 shell surfaces), `02-contracts-D.md`
(validator + journeys).

Exit checks (Codex §M7, normative for my content): moving updates
costs/opportunities without deleting people/assets; recurring costs
use the ledger; pets and travel have events and tradeoffs rather than
repeatable happiness buttons; ONE documented currency model,
exchange-rate complexity postponed.

**Currency model (C proposal, freeze item):** one abstract currency
unit across all countries (exchange rates postponed per the exit
check). Price variation between places comes ONLY from the M5
economy-tier multiplier (`assets_content.quote`) applied to a place's
`base_*` catalogue figures — a city in a low-tier country is cheaper
because its catalogue multipliers are, not because of a conversion.
Documented here so D can pin it.

---

## 1. Data — `src/game/content/places/`

Loud-validating loaders (M5/M6 pattern), original names, no real
brands, money ints ≥ 0.

### 1.1 `cities.json` — the place catalogue

A small curated set (Codex: "a small set of distinct locations"),
each city tied to a REAL country from the frozen COUNTRIES list so
the creator's country choice becomes meaningful.

```json
{
  "schema_version": 1,
  "cities": [
    {
      "city_id": "harbour_city",
      "label": "Harbour City",
      "country": "Australia",
      "tier": "high",
      "living_cost_multiplier": 1.0,
      "job_tags": ["office", "trades", "tourism"],
      "nightlife": true,
      "move_requirements": {"min_cash": 2000, "visa": "none"},
      "home_country_gate": null
    }
  ]
}
```

Fields: `city_id` unique slug; `label` original; `country` ∈
COUNTRIES; `tier` one of the M5 tier names (loader cross-checks
`assets_content.tier_for_country(country)` — a city's tier must MATCH
its country's M5 tier, no invented economics); `living_cost_multiplier`
float 0.5–1.5 applied by A to recurring costs (rent/upkeep/care) when
the player resides there; `job_tags` non-empty subset of the CAREERS ROLE
PATH NAMES VERBATIM (ruling: A's work-visa check matches
role["path"] against a city's tags; the loader cross-checks
against the live careers data — no invented tag vocab); `nightlife`
bool (18+ venues exist); `move_requirements.min_cash` int (typed 409
"you need $N saved to make the move"); `move_requirements.visa` one of
`none | job_offer | family` (`job_offer`: requires an active named
assignment tagged with one of the city's job_tags; `family`: requires
a living relation in that city — A resolves).

Loader rules: ≥10 cities spanning all three tiers and ≥6 distinct
countries; the player's creator-country gets ≥1 city (the life starts
meaningfully at home); move costs ride `moving.json` below. Prices in
`homes.json`/`cars.json` (M5) do NOT duplicate per city — A applies
the residence multiplier at quote time.

### 1.2 `moving.json` — move cost table

```json
{"schema_version": 1,
 "same_country": {"base": 800},
 "abroad": {"base": 2500, "per_family_member": 400}}
```

One ledger leg at command time (occurrence `m7:move:{city_id}`,
category `expenses`), charged by C's command AFTER A's eligibility
check, tier-adjusted like everything else.

### 1.3 `pets.json` — the pet catalogue

```json
{
  "schema_version": 1,
  "species": [
    {
      "species_id": "shelter_dog",
      "label": "Shelter dog",
      "species": "dog",
      "adoption_fee": 120,
      "care_cost_per_year": 650,
      "lifespan_years": [10, 15],
      "happiness_per_year": 3,
      "min_age": 16,
      "housing_gate": "no_rental_ban"
    }
  ]
}
```

Loader rules: ≥6 species across dog/cat/small/bird; at least 2 with
`adoption_fee` 0 (shelter seniors — no life priced out of a pet);
`care_cost_per_year` int > 0 (A posts it yearly through the finance
phase — recurring costs use the ledger, exit check); `lifespan_years`
[int, int] band, A draws the individual lifespan at adoption through
the SIMULATION stream (stored on the pet entity, reproducible under
test seeds); `housing_gate`: `null` (any home) or `no_rental_ban`
(typed 409 when renting a place whose listing bans pets — C reads the
M5 home listing field below); min_age 16 to adopt solo, 8 with a
parent in the household (A resolves household).

M5 schema addition (C-owned homes.json, additive): optional
`pets_allowed` bool per listing (default true). Loader default keeps
old rows valid.

### 1.4 `licences.json` — driving licence

```json
{
  "schema_version": 1,
  "licences": [
    {
      "licence_id": "driving",
      "label": "Driving licence",
      "learner_min_age": 16,
      "full_min_age": 17,
      "theory": {"fee": 40, "min_smarts": 20},
      "practical": {"fee": 80, "attempts_per_year": 2},
      "overseas_conversion": {"fee": 60}
    }
  ]
}
```

Two-step REAL tests through the command boundary (ruling pattern from
M5: no stored-affordability pending; each attempt re-checks cash and
refuses typed 409 'price changed' if the preview is stale): theory
(pass = deterministic draw stored at attempt, influenced by
`min_smarts` gate → 409 below the floor) then practical (small fail
chance, two attempts/year cap, fail journals a flavour line, retry
next year). A stores the licence state
(learner/full/none + country issued). One licence in M7 scope;
motorcycle/boat postponed.

### 1.5 `holidays.json` — holiday packages

```json
{
  "schema_version": 1,
  "packages": [
    {
      "package_id": "beach_week",
      "label": "A week at the beach",
      "base_price": 900,
      "min_age": 0,
      "weeks": 1,
      "family_ok": true,
      "events_while_away": ["m7_hol_food_poisoning",
                            "m7_hol_lost_passport"]
    }
  ]
}
```

Loader: ≥5 packages (beach, city break, camping, relatives-visit,
backpacking) across price bands with ≥1 under 300 base; each names
1–3 `m7_hol_*` event ids that A's holiday phase may serve DURING the
trip (tradeoffs, not happiness buttons: every package also posts its
cost once, occurrence `m7:holiday:{package_id}`). Holidays pause the
M6 project accrual for that year? NO — A's phase owns time; C only
notes the tradeoff in content (freeze question for A in §5).

## 2. Rule actions (C-owned, `src/menus/rule_actions.py`)

M5/M6 dialect: `{action, ...}` via the shared dispatcher, `ACTION_IDS`,
typed 400/404/409 BEFORE any mutation, single-source gates shared with
`place_specs`, money only through the one poster, journal via the
`place_lines`/`pet_lines` pools (cosmetic stream). School gate: none
of the M7 commands are school-blocked; age gates are per-catalogue
(and the 18+ nightlife rule is absolute).

| action | payload | gate (409 reason) | money |
|---|---|---|---|
| `move_city` | `{city_id}` | unknown city; already resident; below min_cash; visa unmet (job_offer/family) | one leg `m7:move:{city_id}` (+ per-member abroad surcharge) |
| `adopt_pet` | `{species_id, name}` | under min_age (no parent in household); species unknown; `housing_gate` fail (rental bans pets); cannot afford fee | one leg `m7:pet:adopt:{species_id}` |
| `rehome_pet` | `{pet_id, reason: "shelter"\|"give"}` | not your pet; always legal (no trap) | none (give) or small refund never (shelter) |
| `pet_care` | `{pet_id, kind: "vet"\|"groom"\|"food_boost"}` | not your pet | one leg per call `m7:pet:care:{pet_id}:{year}` |
| `licence_test` | `{licence_id, stage: "theory"\|"practical"}` | under min_age; wrong stage order; attempts_per_year exhausted; cannot afford fee | one leg per attempt `m7:licence:{licence_id}:{stage}:{n}` |
| `book_holiday` | `{package_id}` | under min_age (unaccompanied); cannot afford | one leg `m7:holiday:{package_id}` |
| `nightlife_visit` | `{venue_id}` | under 18 (the fixed rule — typed 409 'you must be 18 or older', adults_only pattern from M4) | one leg `m7:night:{venue_id}` |

`nightlife_visit` availability additionally requires the resident
city's `nightlife: true`. Venues live in `venues.json` (≥5 original
venues: pub, bar, club, live-music den, late-night café; each
`city_gate` list + `cover_charge` + `adults_only: true` enforced by
the loader — M4 Amendment 1 pattern).

All state mutations go through A's appliers (`places.adopt_pet`,
`places.move_residence`, `places.record_licence`, … — A §3 names
them); C commands price, validate, post legs, journal.

## 3. v3 event families + leaves (C-owned `events.py`, additive)

Families (`src/game/content/events/m7_*.json`, all actor-only, free
exit on every paid choice, M3c outcome context):

- `m7_pet_*` (≥8): vet emergency, chewed shoes, park friendship,
  lost-pet scare, neighbour complaint (rental), old-age slowing,
  rainbow-day (grief, handled gently, free support options), found
  kitten (adopt-or-shelter choice → can record a pet).
- `m7_hol_*` (≥8): food poisoning, lost passport, delayed flight,
  best meal ever, holiday romance (18+), sunburn, souvenir scam,
  home-sweet-home return.
- `m7_night_*` (≥6): ID check at the door, designated driver choice
  (free exit), cover-charge shock, karaoke dare, bar fight avoided,
  last train home.
- `m7_move_*` (≥6): culture shock, homesickness, new-city job lead
  (job_tags flavour), language mix-up, visa renewal (abroad only),
  flatwarming.
- `m7_lic_*` (≥4): theory-test nerves, examiner smalltalk, first
  solo drive (licence-gated), overseas conversion letter.

New condition leaves (read-only probes of A's envelopes, absent →
False, load-validated):

```json
{"kind": "residence", "city_id": "harbour_city"}   // or tier/abroad flags
{"kind": "has_licence", "licence_id": "driving", "level": "full"}
{"kind": "owns_pet", "species": "dog"}             // or any: true
{"kind": "has_pet_housing"}                        // owns home or pet-friendly rental
```

## 4. Journal pools

`place_lines.py` (moved/abroad-year/returned/home-sick lines) and
`pet_lines.py` (adopted/vet-year/grew-old/goodbye lines) — same
id/band/text shape, child..elder bands where age-true (pet goodbye
lines carry no false claims; the pool colours the beat, A supplies
the fact), cosmetic-stream draws with persisted no-repeat windows.

## 5. Age gates (summary) + open items

- Pets: adopt 16 solo / 8 with a household parent; pet events
  age-true to the species, not the owner.
- Nightlife: 18+ fixed rule (loader enforces adults_only on venues;
  dispatch re-checks; minors get `m7_night_*` never served — leaf
  gate `min_stat`/age in conditions).
- Licence: learner 16, full 17; driving events min_age 15.
- Holidays: any age with family, 16+ solo backpacking packages.
- Moving: 18+ (a minor moves when the family does — A owns household
  moves; C's command is the adult self-move).

**Open items for A:** (1) applier names + envelopes (`env["places"]`
shape: residence city, licences, pets list); (2) holiday-during-
projects time tradeoff (freeze question: does a holiday week pause
M6 accrual? C content assumes NOT); (3) job posting filtering by
city job_tags (careers seam); (4) household detection for the pet
min_age and family moves; (5) pet lifespan draw at adoption (sim
stream) + yearly care-cost leg in the finance phase.

**Open items for B:** surfaces for places/pets/licences/holidays per
B's file; C provides `place_specs` (M5/M6 dialect, `known_costs`
tier-adjusted) + `assets_content.quote` as the only price variation.

**Open items for D:** validator matrix from §1 loader rules + §3
invariants; journeys: move abroad (visa path), own a pet from
adoption to rainbow-day, pass the driving licence on the second
attempt, $0 liveness (pet seniors free, volunteering, stay home).

**Open items for Claude:** freeze pass; currency-model ratification
(§ header); nightlife-as-command vs nightlife-as-event (C proposes
command + events, mirroring M5 car ownership).

## 6. File manifest (C)

- `src/game/content/places/{cities,moving,pets,licences,holidays,
  venues}.json` + `__init__.py` (loaders + accessors)
- `src/game/content/events/m7_{pet,hol,night,move,lic}.json`
- `src/game/events.py` — 4 new condition leaves (additive)
- `src/menus/rule_actions.py` — 7 commands, gates, `place_specs`,
  journal hooks
- `src/game/content/journal/{place_lines,pet_lines}.py`
- M5 additive: `homes.json` `pets_allowed` (default true)
- Tests: `tests/test_places_content.py`, `tests/test_rules_place_
  actions.py`, `tests/test_rules_m7_events.py` (typed errors, move
  visa paths, licence two-step, 18+ nightlife refusal, pet lifecycle,
  free-exit sweep ×3 seeds)
