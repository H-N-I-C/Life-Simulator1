> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M7 contracts: residence/place state, moving
# abroad, pets as entities with lifespans, licences, the yearly phase
# order, migration, undo/replay. ONLY Kimi A writes this file;
# amendments via Claude. Sources: 09-roadmap M7 row, 07-roadmap-codex
# §M7 exit checks, M7/00-kickoff.md, and the asks TO A in the sibling
# B/C/D drafts (answered inline as §10). Shared conventions per the
# M5/M6 pattern: one ledger poster (frozen CATEGORIES, occurrence keys
# §6), command/replay/undo boundary, typed 400/409s, additive phases
# only, no invented state at migration.

## 1. Scope (exit checks, normative)

Codex §M7: "Moving updates costs/opportunities without deleting
people/assets. Recurring costs use the ledger. Pets and travel have
events and tradeoffs rather than repeatable happiness buttons. Start
with one documented currency model."

A owns: the M7 envelopes and their ONLY mutators, the move
eligibility/visa resolution, the residence cost multiplier seam in
the M5 finance phase, pet lifespan determinism and yearly ageing,
licence attempt accounting, the `m7_events` phase-order slot, the
projection, and migration. Content (catalogues, venues, events,
prices, specs) is C's; surfaces are B's.

Currency model: C's proposal ratified as-is (one abstract unit; the
M5 tier multiplier plus a city's `living_cost_multiplier` are the
ONLY price variation — A applies both at quote time, never invents).

## 2. Authoritative state

Three additive versioned envelopes, pickle/undo/replay-safe:

```jsonc
// env["places"] — residence + move history + current trip
{"schema_version": 1,
 "residence": {"city_id": "harbour_city", "since_turn": "t_000090"},
 "move_history": [{"city_id": "old_harbour", "from_turn": "t_000001",
                   "to_turn": "t_000090"}],
 "trip": null | {"package_id": "beach_week", "booked_turn": "t_000101",
                 "events_served": ["m7_hol_food_poisoning"]}}

// env["pets"] — pets are ENVELOPE entities (NPC-like per kickoff:
// named, ageing, remembered), NOT graph people
{"schema_version": 1, "next_num": 2,
 "entries": {"pet_1": {"pet_id": "pet_1", "name": "Biscuit",
   "species_id": "shelter_dog", "label": "Shelter dog",
   "adopted_turn": "t_000050", "owner_id": "<person_id>",
   "age_years": 4, "lifespan_years": 13,     // drawn ONCE at adoption
   "status": "alive" | "deceased", "deceased_turn": null}}}

// env["licences"]
{"schema_version": 1,
 "entries": {"driving": {"licence_id": "driving", "stage": "none",
   // none|learner|full
   "country_issued": null, "since_turn": null,
   "attempts": {"t_000120": {"theory": 1, "practical": 2}}}}}
// attempts keyed by turn_id: the projection flattens the CURRENT
// year's counts for B; the phase starts a fresh key each year
```

Money ints; ids envelope-scoped (`pet_N`); owner_id = adopting life's
person_id. All mutations outside A's appliers are forbidden.

## 3. A appliers (the ONLY M7 mutators)

Typed like M3-M6 (ValueError→400, PermissionError→409), eligibility
re-checked INSIDE before any mutation; C's commands call these and
own pricing/legs/journal.

- `places.move_residence(env, person, *, city)` — resolves the frozen
  eligibility: unknown city (400); already resident (409); below
  `move_requirements.min_cash` (409, C's verbatim reason); visa:
  `none` passes; `job_offer` requires an ACTIVE careers assignment
  whose role carries one of the city's `job_tags` (A reads the M3
  careers envelope); `family` requires a LIVING relation whose
  `residence_city`... relations have no city — frozen resolution:
  `family` = any living relation with `abroad` kin who... (simpler
  frozen rule: `family` = the player has a living parent, sibling,
  partner or child — C's content prices this as "family abroad";
  the RELATION'S city is out of scope, see open item to Claude).
  Effects (frozen, one rule): residence changes; move_history entry
  appended; the active careers assignment is CLOSED (reason
  "moved" — jobs end abroad unless re-hired); a rented M5 home's
  tenancy ENDS (rental record removed — you cannot keep a rental
  overseas); OWNED homes/cars/possessions, loans, policies and cash
  carry over untouched (exit check: nothing is deleted); social
  circles reconcile on the next M4 hook (coworkers fade per the
  frozen M4 rule). C posts the ONE move leg after A's check passes.
- `places.adopt_pet(env, person, *, species, name)` — validates the
  name (non-empty, ≤ 24 chars, typed 400), the age gate (16 solo / 8
  with a living household parent — A resolves the household from the
  player graph), and the housing gate (`no_rental_ban`: typed 409
  while renting a listing with `pets_allowed: false`; owning a home
  or pet-friendly rental passes). Draws `lifespan_years` from the
  catalogue band through the SIMULATION stream INSIDE the command (so
  it rides the seeded stream + undo snapshot), stores it on the
  entity — never re-sampled.
- `places.rehome_pet(env, person, pet_id)` — ALWAYS legal (no trap);
  the record becomes `deceased`-analogous... frozen: rehomed pets
  LEAVE the household — record removed (memory lines are C's journal
  pool); no refund either way.
- `places.record_licence_attempt(env, person, licence_id, stage,
  passed)` — enforces stage order (theory before full), min ages
  (learner/full from C's table), and `attempts_per_year` (typed 409
  with C's verbatim reason); on pass, sets stage + `country_issued` =
  the CURRENT residence country.
- `places.book_trip(env, person, *, package_id)` — stores the trip
  record (cleared when every `events_while_away` id is served or at
  the booking year's close, whichever first).
- `places.serve_trip_event(env, event_id)` / `places.clear_trip(env)`
  — internal, C's holiday phase / year boundary.
- `places.resolve_residence(env)` — migration/backfill seam (§8).

## 4. What moving carries (frozen, answers D ask #1)

Carries: cash, owned M5 assets WITH their loans/policies, social
relationships (people stay in the life), pets, licences. Ends: the
job (assignment closed "moved"), a rented tenancy, city-gated
availability (nightlife specs, job postings filtered by the new
city's `job_tags` via the M3 careers seam — A exposes
`places.job_tags(env)` for C's posting filter). Nothing is deleted
that the exit check protects; costs/opportunities change via the
residence multipliers at quote time.

## 5. Pets: lifespan, ageing, death, succession (answers D ask #2)

- Lifespan: drawn ONCE at adoption from the species band through the
  simulation stream (recorded seam, reproducible under test seeds,
  stored on the entity — replay never re-draws).
- Yearly (finance phase, §7): each alive pet ages +1 year and posts
  ONE care leg (frozen key `fin:pet:{pet_id}:{year}`, category
  `expenses`, amount = `care_cost_per_year` × the residence
  multiplier — recurring costs use the ledger).
- Death: when `age_years >= lifespan_years`, the phase sets
  `deceased` (+ `deceased_turn`) and emits the typed event seam for
  C's `m7_pet_rainbow_day`; the record STAYS (history, one per pet,
  never reused). No money posts at death (grief is not a bill).
- Succession (frozen answer): the pet SURVIVES the owner's death and
  moves to the successor (`owner_id` re-pointed at the continue_as
  seam, with the M5 inheritance); rehome stays always-legal, so an
  heir is never trapped with a pet.

## 6. Frozen ledger occurrence keys (no new categories)

| leg | occurrence | notes |
|---|---|---|
| move (C posts) | `m7:move:{city_id}` | + per-member surcharge legs share the group |
| pet adoption (C) | `m7:pet:adopt:{species_id}` | once per adoption |
| pet care command (C) | `m7:pet:care:{pet_id}:{year}` | per call |
| pet yearly care (A phase) | `fin:pet:{pet_id}:{year}` | recurring, multiplier-adjusted |
| licence attempt (C) | `m7:licence:{licence_id}:{stage}:{n}` | n = per-(licence,stage,year) counter in env["licences"] |
| holiday (C) | `m7:holiday:{package_id}` | once per booking |
| nightlife (C) | `m7:night:{venue_id}` | per visit |

## 7. Phase order (answers D ask #4)

Additive only; nothing existing moves:

1. A extends the M5 `finance` phase (A-owned) with ONE step after
   ownership costs: pet care legs + pet ageing/death (before value
   drift; deterministic, zero rng — lifespan was drawn at adoption).
2. ONE new phase id `m7_events`, wired by A directly AFTER
   `m6_outcomes`, BEFORE `family_events` — served by C through the
   existing rule boundary (same delegating-default pattern as
   m5_events/m6_outcomes); C's pet/holiday/night/move/lic families
   ride it. A's phase calls nothing of C's.
3. Licence attempt counters reset at `year_start` (A-owned registry
   line). Trip expiry at `year_close` (A-owned).

Frozen order: ... finance < m5_events < projects < m6_outcomes <
**m7_events** < family_events ...

Holiday-vs-projects freeze answer (C's open item 2): a holiday does
NOT pause M6 accrual (a week away is not a semester off; C's content
assumes NOT — frozen).

## 8. Migration (pre-M7 saves)

Nothing invented, one derived backfill: `env["places"]`,
`env["pets"]`, `env["licences"]` default to the empty shapes;
`residence` starts `null` and RESOLVES LAZILY on first access (load
validation + projection + appliers) to the creator country's first
city in C's deterministic catalogue order — C's loader guarantees ≥1
city per creator country, so the residence line is never empty for a
living player (B ask #1) while no state is fabricated beyond the
existing creation record. Pets none, licences none, trip none.

## 9. Projection (answers B §4 asks 1-4 and D ask #5)

```jsonc
state.places = {"residence": {"city_id", "label", "country", "tier"}
                | null}          // null only while unresolved
state.pets = [{"pet_id", "name", "species_id", "label", "age_years",
               "care_cost_per_year",            // catalogue verbatim
               "status"}]                       // see vocabulary
state.licences = [{"licence_id", "label", "stage",
                   "country_issued": country | null,
                   "attempts_used_this_year": {"theory": int,
                                               "practical": int}}]
state.trip = {"package_id", "label"} | null      // B ask 4: YES, cheap
```

Frozen answers: (1) residence guaranteed by §8 (never empty for a
living player). (2) attempts_used_this_year from the current turn's
counter — B renders "2/2 used" verbatim, never counts. (3) pet status
vocabulary EXACTLY {`newly_adopted` (adopted this turn-year),
`getting_on` (age_years ≥ 0.8 × lifespan), `healthy`} — A derives it,
B maps only these. (4) trip: YES — stored at booking, cleared per §3;
absence means tiles only.

Move eligibility itself is NOT in the projection (C's specs advertise
per-city enabled/reason; B renders those — single source, D reads the
specs).

## 10. Undo / replay (answers D ask #6)

All three envelopes ride the existing undo snapshot; replay is
byte-identical because the ONLY rng draw (lifespan) happens inside a
command at adoption and is STORED — replay, undo/redo, and reload
never re-draw. Trip/event bookkeeping lives in the envelopes, so an
undone year restores an unserved holiday exactly. Forced probes use
the M5 test-hooks pattern (envelope flags, never a command path) if D
needs deterministic pet years.

## 11. Condition-leaf accessors (C §3 seams, read-only, absent→False)

`places.residence_matches(env, city_id|tier|abroad)` for
`{"kind": "residence"}`; `places.licence_stage(env, person,
licence_id)` for `has_licence`; `places.owns_pet(env, person,
species|any)` for `owns_pet`; `places.has_pet_housing(env, person)`
(owns home OR pet-friendly rental) for `has_pet_housing`.

## 12. File manifest (A-owned)

- `src/game/features/places/{__init__,state,residence,pets,
  licences,trip,projection}.py` — envelopes + appliers + accessors.
- `src/game/features/assets/phase.py` — the finance-phase pet-care /
  ageing step (the only existing-phase touch).
- `src/game/coordinator.py` — `m7_events` order slot + delegating
  default + `year_close` trip expiry line.
- `src/game/service.py` — envelope defaults in validation, guarded
  `_state` keys (places/pets/licences/trip), dispatcher allowlist
  (C's 7 ids on C's request), continue_as pet-inheritance seam,
  `resolve_residence` load hook.
- `tests/test_game_m7_places.py` — forced real-service tests, 3
  seeds: move eligibility (min_cash/visa/already-resident) and the
  frozen carry-over rule; pet lifespan determinism × reload/undo,
  yearly care leg, rainbow-day; licence attempt caps and stage order;
  migration to creator-country residence.

## 13. Open items to Claude

(a) `family` visa resolution: relations carry no city in the graph —
frozen here as "any living close relation" (C prices it); flag if a
relation-city attribute is wanted (M14 owns richer NPC geography).
(b) Nightlife-as-command (C's proposal) — ratify; A stores nothing
per visit (legs only), C's `m7_night_*` events ride `m7_events`.
(c) Whether owned homes should eventually be location-tagged (M10
property rentals) — out of M7 scope, noted so the envelope shape
(residence only on the person) doesn't paint us into a corner.

> AMENDMENT 1 (Claude, D M7 final, 2026-11-22): (i) ruling 8 closes
> THE JOB, not only the M3 record: LEGACY/scenario employment
> (has_job/salary with no careers assignment) is cleared by the same
> move (retiree pensions untouched — the payroll adapter only zeroes
> salary for the employed); (ii) DECEASED pets stay in the
> `state.pets` projection with status "deceased" (the goodbye must be
> visible; no lifetime figures — the no-spoiler pin holds): the pet
> status vocabulary is now {newly_adopted, getting_on, healthy,
> deceased}.
> AMENDMENT 2 (Claude, Codex M7 #1/#2, 2026-11-22): (i) licence
> records/attempts/accessors/projection are scoped PER PERSON
> (composite owner:licence storage; a successor never inherits — each
> life earns their own; owner-less legacy records backfill to the
> current player); (ii) move_residence enforces the adult (18+) gate
> INSIDE the applier (minors move only when the family does), exposed
> through the PURE `move_eligibility(env, person, city_id) -> (ok,
> reason)` probe C's specs and dispatch share (reason verbatim, no
> mutation).
> AMENDMENT 3 (Claude, Codex M7 #3/#5, 2026-11-22): (i) recurring
> costs in the M5 finance phase (owned-home upkeep, car upkeep,
> policy premiums, pet care) scale by `local_cost_multiplier(env)` —
> the CURRENT residence city's living_cost_multiplier, with the
> origin country (env["country"]) kept separate and never consulted;
> C's quote code reuses the same accessor so catalogue quotes and
> recurring costs cannot disagree (rent needs no scaling: a tenancy
> ENDS on the move, ruling 8); (ii) the licence stage chain
> none -> learner -> full is enforced BEFORE any mutation — a repeat
> of an already-passed stage is a typed 409 leaving cash/stage/
> attempts byte-identical (C posts the fee only after the applier
> returns).
> AMENDMENT 4 (Claude, Codex re-review R1 + kickoff Amendment 1,
> 2026-11-22): (i) owner-less legacy licence records are NORMALIZED at
> load (ensure_licences): assigned to the current player, re-keyed to
> the composite owner:licence shape, stage/counters kept; a missing
> owner is never a wildcard anywhere (probes and projection match the
> owner exactly), so an heir can never inherit an un-scoped record;
> (ii) `local_price(env, person, base)` is the single pricing
> authority: round(quote(base, residence_country) x city.
> living_cost_multiplier) — the M5 tier quote on the CURRENT
> residence country (origin preserved, never consulted) composed with
> the city multiplier; the finance phase's recurring costs price
> through it too.
> AMENDMENT 6 (Claude, M9 kickoff ruling 3, 2026-11-22): the
> move_eligibility probe gains a JUSTICE check — no moving while
> facing charges (an open case in reported/charged/court) or serving
> a sentence (including parole): typed 409 "you cannot move while
> facing charges or serving a sentence".
