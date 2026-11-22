> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M8/00-kickoff.md, with 09-roadmap.md (M8 row) and
07-roadmap-codex.md §M8 as the normative build/play quotes. A/B/C keep
their own sections in 02-contracts-A.md / -B.md / -C.md (all DRAFT v1,
2026-11-22); Claude freezes when cross-refs agree. Conventions ride the
M5-M7 kickoffs: one ledger, typed 400/409, free exits, the 18+ fixed
rule, undo/replay byte-identical, and the M6 succession lessons —
EVERY record keyed by owner_id (the owning LIFE's person_id), never
save-wide where the freeze says per-life.

Codex §M8 exit checks (normative, D asserts verbatim):
"No self-siblings, duplicate relatives or unexplained asset creation.
Inheritance allocation and debt rules are explicit and tested. Family
trees handle adoption and separation; completed-life records remain
accessible after succession."

D owns the M8 content validator, the M8 cross-generation browser/HTTP
journeys, the exit-check probes (family-tree invariants,
unexplained-asset creation), and the evidence under
`docs/collab/evidence/M8/**`. D never edits production data to make
validation pass and never reimplements goal evaluation or inheritance
resolution — every assertion reads the frozen projections and
dispatches the frozen commands; expected values are explicit fixtures
or recomputed from the PUBLISHED constants (FAMILY_MEMORY_CAP = 10,
FAMILY_MEMORY_PER_SUCCESSION = 3, A §2), never a call back into
production calculators.

Fixed gates D pins: per-life ownership (a successor's goals/
achievements are fresh entries under the new owner_id; the deceased's
stay readable); heirlooms change hands ONLY through a `m8:heirloom`
purchase leg, a `gift_heirloom` transfer while both live, or the
documented inheritance seam (any other arrival is unexplained-asset
creation); inheritance transfers post NO cash legs (holder changes
only); completed-life records NEVER pruned and reload-stable; the
family tree is a derived read-only view with no self-siblings, no
duplicate relatives, adoptive edges where the graph says adoption.

## D1 — M8 content validator (`tools/validate_m8_legacy.py`)

    python3 tools/validate_m8_legacy.py
    # human + JSON report -> docs/collab/evidence/M8/validate-m8-legacy.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only; unlanded families report PENDING(owner) and
never gate).** C's catalogues — `src/game/content/goals/goals.json`,
`achievements.json`, `heirlooms.json` (cross-ref C §1-3; the
`content/goals/` vs `content/legacy/` name is Claude's freeze call) —
C's `m8_legacy.json` events (production `validate_event3` stays the
structural authority; D mirrors it like M3-M7), and A's frozen
constants FAMILY_MEMORY_CAP / FAMILY_MEMORY_PER_SUCCESSION (read from
A's published module when landed, else the contract-published values
with a visible PENDING(A) note).

**Checks (fail with file+id+rule):**
1. Structural: unique stable ids per catalogue; `schema_version`;
   required keys per C's frozen schemas; `tier` vocabulary exactly
   bronze|silver|gold on achievements (loader-enforced); counts
   ≥12 goals, ≥18 achievements, ≥6 heirlooms, ≥4 m8_ events.
2. Goal checks: every goal's `check` is a single condition tree that
   the PRODUCTION v3 checker validates — M8 promises reuse-only
   vocabulary (C §1 core promise), so any unknown leaf is an ERROR;
   `min_age` int ≥ 0; a `journal` entry, when present, names a
   situation resolvable in the `goal_lines` pool.
3. Achievement checks: `tier` vocab; one-shot semantics data-bound
   (no per-save mutable lists in content — the save-wide KEYING is
   A's; C content never references save-wide state lists);
   `journal: null` allowed (toast-only, B's call).
4. Heirlooms: `base_price` int > 0; `value_depreciation_per_year` 0
   (heirlooms never depreciate — C §3 loader rule); `origin` resolves
   as an m8_ event id or equals "purchase"; `story` original, ≥6
   words; `journal` names an `heirloom_lines` situation.
5. Events (the M5/M6/M7 lessons baked in): actor-only; EVERY paid
   choice carries a free alternative (the standing soft-lock rule);
   **`audience.scope` must be "public" for player-addressed m8_
   events** — the M5/M7 private-audience delivery bug (served then
   silently dropped by `pending_visible`) must not recur; min_age
   age-true to the relation named; EPYTHON (no Python/eval/exec in
   authored strings); EDUP/ERESKIN (reskin is WARN).
6. Foreign keys: `journal`/`heirloom_lines`/`legacy_lines` situation
   references resolve in the loaded journal pools; event ids
   referenced from catalogues resolve in loaded event content; the
   `m8_` prefix rides the m7_events serving slot (C §5) — D reports a
   PENDING(C) if no m8_ file is wired into that slot's prefixes.
7. Reachability: at least one goal executable from a normal new life
   within a normal lifespan without a paid gate before wage income;
   at least one heirloom purchasable and one obtainable via an m8_
   event (per `origin` data).

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/`, `*.m8.*` segment, expected code in
the first filename segment (a fixture that passes is a test failure):
`ECHECK.unknown-leaf.m8.json` (goal check tree uses a leaf outside
`V3_CONDITION_KINDS`), `ETIER.bad-tier.m8.json`, `EPRICE.bad-price.m8.json`
(heirloom base_price 0 / negative), `EDEP.depreciating.m8.json`
(heirloom value_depreciation_per_year > 0), `EREF.unknown-event.m8.json`,
`EAUD.private-audience.m8.json` (the delivery-bug regression fixture),
`ESCHEMA.missing-free-exit.m8.json`, `ETEXT.short-story.m8.json`, ...

## D2 — M8 journeys (`tests/browser/m8_journeys.py` + `tools/m8_journeys.py`)

Runner reuses the M3-M7 harness (JourneyCtx, decline-preference
drains, balance-based cash fixtures, TMPDIR=~/.lifesim-tmp, one
headless Chromium, evidence to `docs/collab/evidence/M8/journeys.{md,json}`
+ `m8-*.png`). Honesty rules unchanged: PENDING(owner, want) until the
frozen surface lands; FAIL only when the surface exists and behavior
is wrong; rejections assert the exact typed 400/409; pendings
inspected BEFORE resolving; 390 AND 320; UI probes key off B's frozen
Legacy tab. All journeys are CROSS-GENERATION where the freeze says
so — succession rides the real surrender/continue_as path (M2 seam,
unchanged).

- **m8_j1_goal_lifecycle**: adopt a goal via C's advertised surface
  (the `set_goal`/`adopt_goal` command question — C §8 open item;
  whichever freezes) -> a second ACTIVE instance of the same
  catalogue id refuses typed 409 -> progress accrues and the
  completion closes the goal exactly once (outcome via the v3
  pipeline, M6 pattern) -> the completed goal appears in the life's
  legacy projection AND in the completed-life record at death ->
  abandon is always legal on an active goal. `exclusive_with`
  (A §13a, if ratified): starting a rival goal refuses typed 409 with
  the catalogue reason.
- **m8_j2_heirloom_two_generations**: acquire an heirloom (one
  `m8:heirloom:{id}` leg, advertised == charged; the item appears in
  the heirlooms projection with `generation_acquired` and
  `origin_name`) -> die and continue as the child: the heirloom's
  `holder_id` re-points to the successor while
  `generation_acquired`/`origin_life_id` keep the ORIGIN generation
  (the item remembers) -> the heir's possessions/heirlooms surface
  shows it WITHOUT a new purchase leg (inheritance posts nothing) ->
  second succession: it lands on generation 3 intact. `gift_heirloom`
  while both live is the only other transfer; every arrival is one of
  the two documented doors (j6).
- **m8_j3_will_override_and_fallback**: write a will naming a child
  heir + one bequest -> die -> the will's heir CHOICE applies (M2
  succession still gates eligibility) -> rewrite naming an INELIGIBLE
  heir (not a living child): die -> the override is ignored with a
  journal line and the player's eligible-choice fallback applies —
  never a surprise game-over; an invalid bequest falls back heir by
  heir (will heir, then successor). Will-writing posts at most one
  leg (`m8:will:{version}`); rewrites bump `version`.
- **m8_j4_records_after_succession**: complete a life (goals,
  achievements, cause) -> die -> `state.life_records` holds the
  record (money/net worth at death, goals/achievements ids,
  successor_id) -> RELOAD: the record is byte-identical and STILL
  ACCESSIBLE (exit check verbatim) -> the archived goals of the
  deceased stay readable under the deceased's owner_id while the
  successor's list is fresh (per-life ownership, the M6 lesson).
- **m8_j5_family_tree_invariants**: derive `state.family_tree` after
  an adoption and a separation: adoptive edges carry kind
  `adoptive`; separation is reflected (no phantom unions); assert
  the graph invariants on the VIEW: no self-siblings (no node is its
  own sibling), no duplicate relatives (one node per person_id), all
  archive generations present. Any invented node/edge is FAIL (A
  derives, never stores).
- **m8_j6_conservation_no_unexplained_assets**: per audited life,
  every heirloom arrival in the possessions ledger is traceable to a
  `m8:heirloom` leg, a `gift_heirloom` seam, or the documented
  inheritance (holder re-point, no cash); cash delta == signed leg
  sum across a death+succession year; reload byte-identical; undo
  across a succession-adjacent year replays byte-identically
  (finalize_life idempotent, will resolution pure envelope state).
- **m8_j7_family_memory_and_cap**: record memory lines across three
  successions (C's v3 resolver seam) -> the projection shows the
  newest FAMILY_MEMORY_PER_SUCCESSION (3) with the rest as an
  uncover count, never spoilers -> beyond FAMILY_MEMORY_CAP (10)
  lines the OLDEST drop (FIFO). No numeric reputation carry-over
  beyond the text lines (A §13b scope, if ratified).
- **m8_j8_migration**: pre-M8 save -> the five envelopes validate
  empty (no invented goals/achievements/heirlooms/wills/memory) ->
  legacy `env["completed_lives"]` cross-copies lazily into
  life_records with honest nulls for M8-only fields (never invented
  figures) -> entry only through the frozen surfaces.
- **m8_j9_ui_surface**: B's Legacy tab at 390 AND 320: goals card
  (active rows + history + start tiles + abandon), achievements grid
  (locked entries verbatim), heirlooms rows with Generation tags and
  gift tiles, the will card (null-state honest line), family memory
  rows, the family tree card, and the life-records card — all from
  the projection verbatim, pending pause on every tile.

## D3 — Exit checks as standing probes

Each Codex §M8 sentence is a named, repeatable probe: (a) no
self-siblings / duplicate relatives (j5, run after every succession);
(b) inheritance allocation explicit (j3) and debt rules unchanged
(unsecured debt still dies; a will cannot create debt — assert no
negative-amount bequest exists and no debt legs appear at succession,
j6); (c) adoption/separation in the tree (j5); (d) records accessible
after succession, reload-stable (j4).

## D4 — Standing probes carried forward

- The M5 money-conservation family: M8 legs are `m8:heirloom` and
  `m8:will` only; inheritance posts nothing; per-turn delta == sum
  survives death and succession.
- The M5/M7 free-exit and public-audience probes extend to `m8_`
  events (validator check 5) and the standing $0 sweep serves M8
  pendings.
- The unexplained-asset probe (j6) is new and permanent: it is the
  ledger-side mirror of the family-tree invariants.

## D5 — File manifest (D-owned only)

- `tools/validate_m8_legacy.py` + `tests/content/fixtures/invalid/*m8*.json`
- `tests/browser/m8_journeys.py`, `tools/m8_journeys.py`
- `docs/collab/evidence/M8/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Constants freeze: FAMILY_MEMORY_CAP=10 /
   FAMILY_MEMORY_PER_SUCCESSION=3 — published module path for the
   validator (D reads, never redefines).
2. Envelope freeze for journeys: exact `env["goals"]/
   ["achievements"]/["heirlooms"]/["wills"]/["family_memory"]` shapes
   (A §2) and the continue_as order (finalize_life -> will resolution
   -> default heirloom path) — D asserts the holder re-point and the
   origin-generation memory verbatim.
3. The goal adoption surface: A-side picker or C's `adopt_goal`
   command (C §8 open item) — D drives whichever freezes; the typed
   409 on a second ACTIVE instance must be observable via the real
   boundary.
4. `state.legacy` / `state.family_tree` / `state.life_records`
   projection shapes (A §9) + `family_tree(env)` derivation access for
   the invariant probes (read-only).
5. The four goal probe accessors (money_at_least,
   children_count_at_least, age_at_least, countries_lived_at_least —
   C §1 open item): if A publishes them, the validator's goal check
   trees stay in the frozen vocabulary; D needs the accessor names to
   verify C's trees compile.
6. Migration freeze: the lazy `completed_lives` backfill rule (which
   fields cross-copy, which default null) so D's j8 asserts the exact
   honest-nulls set.

**TO C (content/rules), exact:**
1. Catalogue freeze confirmation: paths (`content/goals/` or
   `content/legacy/`), the §1-3 schemas, counts (≥12/≥18/≥6), the
   reuse-only `check` vocabulary promise, and the journal situation
   names.
2. Command freeze: whether M8 ships `adopt_goal`/`set_goal`/
   `abandon_goal`/`gift_heirloom`/`write_will` as C commands riding
   A's appliers (B §1 renders tiles for all five) — ids, payload
   dialects, typed 409s BEFORE any spend, advertised known_costs.
3. m8_ event freeze: the ≥4 events, the `m8_` prefix added to the
   m7_events slot's prefixes, `audience.scope: "public"` on every
   player-addressed event (the M5/M7 delivery-bug rule, now standing).
4. Heirloom creation seam: which events create the M5 possession via
   A's applier (C §5 compass/quilt events) and the exact effect
   shape — D asserts arrivals through the two doors only.

**TO B (UI), exact:**
1. Legacy tab freeze: tab id/label, the seven card hosts (goals,
   achievements, heirlooms, will, family memory, tree, records) so
   D's DOM probes assert the real mounted UI at 390/320.
2. The pending-pause host list inclusion for every M8 tile.

**FROM D to all:** journeys/validator ship against the frozen surface
only; until `state.legacy` and the C catalogues land, every M8 step
reports honest PENDING with the owner named — never a fabricated
pass. The cross-generation journeys never skip the real death/
succession boundary: no in-process setup shortcuts, no invented
records — the M6 honesty rules apply twice, once per generation.

## Planning self-check

- [x] Sources read: M8 kickoff, 09-roadmap M8 row, 07-roadmap-codex
  §M8 (via A §1's quote), A/B/C DRAFTs; owner file only; no code.
- [x] Exit checks (Codex §M8) each mapped to a named standing probe;
  the cross-generation journeys cover A's exact §12 asks (modest-life
  goal completion, two-generation heirloom, will override with an
  ineligible heir, records-after-succession reload) plus the tree
  invariants, unexplained-asset probe, memory cap and migration.
- [x] M6 lessons baked in: per-life owner_id probes, public-audience
  regression fixture, free-exit standing rule, balance-based fixtures.
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
