> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M7/00-kickoff.md, with docs/collab/09-roadmap.md
(M7 row) and docs/collab/07-roadmap-codex.md §M7 as the normative
build/play quotes. A/B/C keep their own sections in
02-contracts-A.md / -B.md / -C.md; Claude freezes when cross-refs
agree. Conventions ride the M5/M6 kickoffs: one ledger, typed 409s,
free exits on every paid surface, the 18+ fixed rule, undo/replay
safety, honest PENDING until a frozen surface lands.

Codex §M7 (normative): "A small set of distinct locations with jobs,
living costs and move eligibility; migration with transparent
requirements. Add holidays, driving/licences, volunteering and
age-appropriate nightlife. Add pets with identity, care costs,
relationships and lifespans. Country selection from the creator
becomes meaningful here."
Play check: "Qualify to move, compare costs, relocate with family,
adopt a pet and plan a holiday around commitments."

D owns the M7 content validator, the M7 browser/HTTP journeys, the
exit-check probes, the money-conservation/ledger probes extended to
M7 legs, and the evidence under `docs/collab/evidence/M7/**`. D never
edits production data to make validation pass and never reimplements
eligibility/quote math — every assertion reads the frozen projections
and dispatches the frozen commands; expected values are explicit
fixtures or recomputed from the PUBLISHED terms only.

Fixed gates D pins (kickoff conventions + M7 specifics):
- one ledger: every M7 money movement (move fees, pet care/adoption,
  holiday, licence test, nightlife cover) is a findable leg with a
  frozen occurrence key; per-turn cash delta == signed leg sum;
- advertised == enforced == dispatched == posted (affordability
  previews before moving, adopting, licensing, holidaying);
- free exits everywhere: a $0 life can always decline/leave/skip;
  nightlife is adult-only (18+ fixed rule) with a free
  stay-home path;
- undo/replay: moving abroad, pet lifespan state and licences survive
  reload byte-identically; undo across an M7 year replays
  byte-identically; nothing applies across a generation boundary
  unless A freezes it (pets: A's call — succession or not, D asserts
  whatever A freezes verbatim);
- no traps: move eligibility never bricks a life (staying put is
  always legal); a pet never soft-locks (care always has a free
  low-cost path); licences are optional;
- pets are long-lived state: adopt -> years of care legs ->
  death/mourning handled through the normal pipeline; no invented
  pets for old saves (migration to empty).

## D1 — M7 content validator (`tools/validate_m7_places.py`)

    python3 tools/validate_m7_places.py
    # human + JSON report -> docs/collab/evidence/M7/validate-m7-places.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only; unlanded families report PENDING(owner) and
never gate).** C's catalogues — exact paths are C's to freeze
(propose: `src/game/content/places/` with `cities.json` (or
per-country locations), `pets.json`, `holidays.json` or holiday
options inside an activities table, `licences.json`; cross-ref C-1) —
and C's v3 events for M7 (holiday/nightlife/pet events; propose
prefix `m7_`, cross-ref C-4). A's phase/config data if A authors any
(cross-ref A-6). Production `validate_event3` stays the structural
authority for events; D mirrors it like the M3–M6 validators.

**Checks (fail with file+id+rule):**
1. Structural: unique stable string ids; `schema_version`; required
   keys per the frozen catalogue schemas; kind vocabularies exactly
   as C freezes them (city/pet/licence/holiday kinds — cross-ref
   C-1).
2. Economics: all prices/costs ints >= 0; every PAID surface (adopt,
   care upgrade, holiday, licence test, move fees, nightlife) has a
   free or <= low-cost alternative on the same surface (soft-lock
   rule); pet care costs data-bound (a cheap pet's yearly care must
   be payable on a minimum-wage adult income — checked against A's
   income floor accessor when published, else PENDING(A)).
3. Ages/gates: pet min_age sane (adoption is never infant work;
   data-bound bound, e.g. >= 4); licence min_age >= the jurisdiction
   floor C freezes (driving >= 16/18 per C's table); nightlife
   content min_age >= 18 everywhere (18+ fixed rule — ERROR
   otherwise); holiday activities age-appropriate per C's table.
4. Lifespans: every pet declares a lifespan band (min <= max, both >
   0, sane for the species table C freezes); the band fits inside a
   normal play life (a pet the player cannot outlive by 40 is a data
   ERROR; immortals are ERRORs).
5. Foreign keys: event ids referenced from catalogues resolve in
   loaded event content; condition kinds in M7 events are within the
   frozen v3 vocabulary plus C-published M7 additions (production
   checker); effects may not write place/pet/licence fields directly
   (the M3 event-records rule — transitions stay in domain commands).
6. EPYTHON: no Python/eval/exec anywhere in authored strings;
   EDUP/ERESKIN: duplicate ids / identical reskins (ERESKIN WARN).
7. Reachability: from a normal new life, at least one executable
   path to (a) a different location (move), (b) pet ownership,
   (c) one licence, (d) one holiday/nightlife beat — each within a
   normal lifespan and without a paid gate before any wage income;
   every frozen country (creator country list) resolves in the
   location data or carries an explicit C-published "no relocation"
   marker (coverage rule — a creator country with no data is an
   ERROR, background-label is what M7 removes).

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/` with the `*.m7.*` segment (expected
code in the first filename segment; a fixture that passes is itself a
test failure): `EPRICE.negative.m7.json`, `EAGE.minor-nightlife.m7.json`
(nightlife min_age < 18 — the fixed rule), `ELIFE.bad-span.m7.json`
(inverted/immortal lifespan), `EREF.unknown-event.m7.json`,
`EGATE.bad-licence-age.m7.json`, `ECOVER.missing-country.m7.json`,
`ESCHEMA.missing-free-exit.m7.json`, ...

## D2 — M7 journeys (`tests/browser/m7_journeys.py` + `tools/m7_journeys.py`)

Runner reuses the M3–M6 harness (JourneyCtx, decline-preference
drains, TMPDIR=~/.lifesim-tmp, one headless Chromium, evidence to
`docs/collab/evidence/M7/journeys.{md,json}` + `m7-*.png`). Honesty
rules unchanged: PENDING(owner, want) until the frozen surface lands;
FAIL only when the surface exists and behavior is wrong; rejections
assert the exact typed 400/409; previews assert advertised ==
dispatched == posted; 390 AND 320; UI probes key off B's frozen
hosts. Standing free-exit probe (M5 BACKLOG pattern) runs inside j5.

- **m7_j1_move_abroad**: read the move spec for a target location
  (eligibility reasons advertised verbatim: age, funds, paperwork);
  fail eligibility on purpose -> typed 409 BEFORE any mutation and no
  legs; qualify (fixture income via the documented hooks only) ->
  move command -> move fee leg once (frozen occurrence key), location
  label changes in the projection, M5 housing state stays coherent
  (rented home carried or ended per A's freeze — assert A's verbatim
  rule); family relocates with the player (partner/children labels);
  undo across the move year replays byte-identically; moving back is
  legal later.
- **m7_j2_pet_lifecycle**: adopt a pet (adoption leg once,
  advertised == charged) -> yearly care legs post exactly once per
  year with the frozen key -> the pet appears in the relationship
  projection (A's frozen shape) and its care appears in the finance
  projection -> serve the pet's death inside its lifespan band (a
  bounded real-play watch; if the band is long, D ages to band max +
  margin and reports honestly) -> mourning/event through the normal
  pipeline -> adopting again is legal; surrender/rehome if C offers
  it is always legal.
- **m7_j3_licence**: read the licence spec (age gate + test fee
  advertised) -> under-age dispatch refuses typed 409 before any
  mutation -> qualify, pay the test fee (leg once) -> fail/pass per
  C's frozen odds data (assert the outcome posts through the pipeline
  and a retry path exists) -> the licence appears in the projection;
  an unlicensed life is never blocked from ageing (optional surface).
- **m7_j4_holiday_nightlife**: plan a holiday around commitments (M6
  budget: a holiday that would breach the 40 h commitment budget
  advertises the tradeoff or refuses — assert A/C's frozen rule);
  nightlife at 17 refuses typed 409 (18+ fixed rule, before any
  spend); at 18+ a nightlife beat serves with a free stay-home exit;
  holiday/nightlife money posts as legs, advertised == charged.
- **m7_j5_no_trap_and_free_exit**: $0/unemployed/student starts:
  move/pet/licence/holiday surfaces all decline cleanly, ageing never
  refused; the standing probe serves years at $0 and asserts every
  served pending has an enabled free option; pet care at $0 has the
  free/low-cost path C froze (validator check 2 data).
- **m7_j6_conservation_migration**: per audited M7 year: cash delta
  == signed leg sum (move/care/holiday/licence legs), unique
  occurrence keys, reload byte-identical; pre-M7 save -> empty
  place/pet/licence envelopes (no invented pets or moves), entry only
  via C's commands; undo across an M7 year replays byte-identically.
- **m7_j7_ui_surface**: B's frozen hosts (locations/pets/licences
  surfaces at 390 AND 320, server figures verbatim, pending pause).

## D3 — Exit checks as standing probes

D asserts the codex play check as named probes: qualify -> compare
costs (advertised figures only) -> relocate with family -> adopt ->
holiday around commitments; plus the kickoff gates: 18+ nightlife,
free exits at $0, one ledger, undo/replay byte-identical, no invented
state for old saves.

## D4 — Money-conservation/ledger probes (standing)

M5's probe family extends to M7 legs: every new category (move fees,
adoption, care, holiday, licence, nightlife) must (a) appear as legs,
(b) keep the per-turn delta == sum identity, (c) post once per
occurrence key, (d) survive reload byte-identically. The validators'
frozen-input lists gain C's M7 catalogues.

## D5 — File manifest (D-owned only)

- `tools/validate_m7_places.py` + `tests/content/fixtures/invalid/*m7*.json`
- `tests/browser/m7_journeys.py`, `tools/m7_journeys.py`
- `docs/collab/evidence/M7/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Place/residence state freeze: the envelope key(s) for current
   location, move history, and how M5 housing (tenancy/ownership)
   interacts with a move (carried/ended/sold — one frozen rule);
   migration for pre-M7 saves (empty envelopes, no invented state).
2. Pet entity freeze: how pets are stored (NPC-like entities per
   kickoff), their relationship/care state, lifespan determinism
   (data-driven table? per-pet seeded roll?), death handling, and
   whether a pet survives the owner's death (succession rule — one
   frozen answer).
3. Licence state freeze: held licences, test attempts, expiry if any.
4. Phase order freeze: where M7 yearly money (pet care) posts
   relative to finance/projects; any new phase is additive only.
5. Projection freeze: `state.places` (or whatever key) shape —
   location label, move eligibility reasons, pets list, licences
   list — B renders it and D asserts it read-only.
6. Undo/replay freeze: snapshot covers all M7 envelopes; replay
   byte-identical; pet lifespan rolls recorded at the frozen seam
   (never re-sampled on replay).

**TO C (content/rules), exact:**
1. Catalogue freeze: paths, schemas, kind vocabularies, the location
   table over the creator country list (with per-location jobs/living
   cost data or an explicit marker), the pet table with lifespan
   bands, the licence table with age floors and fees, holiday and
   nightlife options with age gates.
2. Command freeze: IDs + payload dialects for move, adopt/surrender,
   licence test, holiday, nightlife — typed 400/409 with eligibility
   BEFORE any spend and advertised known_costs.
3. Free/low-cost alternatives per paid surface (validator check 2);
   pet care at $0 must stay survivable.
4. Event freeze: `m7_*` event families (holiday, nightlife, pet
   life beats) riding the single v3 path; every paid choice carries a
   free exit; nightlife gated min_age >= 18; costs in the v3 cost
   vocab so the affordability gate can see them.
5. Serving odds as data (D calibrates the pet-death watch bound and
   the liveness sweep from real rates).

**TO B (UI), exact:**
1. Hosts/selectors freeze for the locations/pets/licences/holiday
   surfaces (where they live in the v2 shell) so D's DOM probes
   assert the real mounted UI at 390/320.
2. The affordability-preview rendering rule unchanged: server figures
   verbatim, no client math, nightlife 18+ badge from server data.

**FROM D to all:** journeys/validator ship against the frozen surface
only; until the projection and commands land, every M7 step reports
honest PENDING with the owner named — never a fabricated pass.

## Planning self-check

- [x] Sources read: M7 kickoff, 09-roadmap M7 row, 07-roadmap-codex
  §M7, M5/M6 kickoffs for conventions; owner file only; no code.
- [x] Journey list covers the kickoff's D assignment verbatim (move
  abroad, pet to its death, licence pass, $0 free paths) plus the
  standing conservation/migration/UI probes; 18+ fixed rule and
      pet-lifespan data checks are validator ERRORs.
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
