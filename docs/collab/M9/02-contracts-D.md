> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M9/00-kickoff.md, with 09-roadmap.md (M9 row) and
07-roadmap-codex.md §M9 as the normative build/play/exit quotes. A/B/C
keep their own sections in 02-contracts-A.md / -B.md / -C.md; Claude
freezes when cross-refs agree. Conventions ride the M5-M8 kickoffs:
one ledger, typed 400/409, free exits, the 18+ rule, undo/replay
byte-identical, per-life owner scoping (the M6/M8 lessons), honest
PENDING until a frozen surface lands.

Kickoff tone rules (normative for D): original, non-glamorising,
consequence-led content; no real-world how-to detail for crimes
(D flags how-to-shaped text heuristically as WARN, never gates on
tone alone); minors are handled as juvenile cases, NEVER adult
prison (a data ERROR wherever a content row sends a minor to adult
prison).

Codex §M9 (normative): "A bounded crime/justice system with choices,
investigation, legal costs, trials, sentences, prison events and
reintegration. Link consequences to employment and relationships.
Provide lawful recovery routes; avoid making crime the only viable
path out of debt."
Play check: "Take a risky choice, respond to legal proceedings, serve
or avoid a sentence through defined rules, rebuild a life afterward."
Exit checks (asserted verbatim): arrest/custody changes available
actions consistently; pending cases and sentences survive reload;
legal costs reconcile; random outcomes are reproducible under test
seeds.

D owns the M9 content validator, the M9 browser/HTTP journeys, the
exit-check probes, and the evidence under
`docs/collab/evidence/M9/**`. D never edits production data to make
validation pass and never reimplements outcome draws or sentencing —
every journey assertion reads the frozen projections and dispatches
the frozen commands; expected values are explicit fixtures or
recomputed from the PUBLISHED terms only.

Fixed gates D pins: one ledger (every legal cost — bail, fines,
restitution, lawyer fees — is a findable leg with a frozen occurrence
key; per-turn cash delta == signed leg sum); advertised == enforced ==
dispatched == posted; free exits everywhere (a lawful decline path on
every criminal opportunity; a free/low-cost defence path at every
legal stage; $0 never hard-locks a case — a pending a player cannot
afford to resolve must still resolve free); prison is never a
soft-lock (serving a year is always legal, ageing never refused, at
least one free prison activity exists per year); lawful recovery is
always viable (crime must never be the only path out of debt — a $0
life keeps a lawful action); court outcome draws are recorded and
reproducible under a fixed seed (replay byte-identical, undo across
the court year replays identically); per-life owner scoping on every
record (a successor does not inherit the deceased's open case).

## D1 — M9 content validator (`tools/validate_m9_justice.py`)

    python3 tools/validate_m9_justice.py
    # human + JSON report -> docs/collab/evidence/M9/validate-m9-justice.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only; unlanded families report PENDING(owner) and
never gate).** C's catalogues — paths are C's to freeze (propose:
`src/game/content/justice/` with `crimes.json` (risk/reward rows),
`sentences.json` or sentencing data inside the crime rows per C's
freeze, `prison.json` (activities), `rehab.json` (recovery paths);
cross-ref C-1) — and C's v3 events (`m9_*`: police/court/prison
families; production `validate_event3` stays the structural authority;
D mirrors it like M3-M8). A's phase/config data if A authors any
(court-phase ordering, juvenile-vs-adult constants — cross-ref A-6).

**Checks (fail with file+id+rule):**
1. Structural: unique stable string ids; `schema_version`; required
   keys per the frozen schemas; kind vocabularies exactly as C
   freezes them (crime category, prison activity kind, rehab path
   kind — cross-ref C-1).
2. Economics: every price/cost int >= 0; every PAID legal surface
   (crime opportunity's stake, bail, fines, lawyer, prison activity,
   rehab program) has a free or <= low-cost alternative on the same
   surface (soft-lock rule, kickoff fixed rule); a lawful recovery
   path exists that is free or pocket-money priced (the "not the
   only path out of debt" exit check, data-bound).
3. Risk/reward data-bound: every crime row publishes its consequence
   data (fine band, sentence band, record effect) — a crime without
   visible consequences is an ERROR (the non-glamorising rule as
   data); reward >= 0 and consequence fields present and ordered
   (min <= max within each band); sentence bands sane (months/years
   within a normal lifespan, data-bound bound).
4. Age gates (the fixed rules): crime content min_age >= the juvenile
   floor C freezes; NO row or event sends a minor to adult prison
   (juvenile vocabulary only — ERROR otherwise); adult prison content
   gated 18+; police/court events age-true.
5. Foreign keys: event ids referenced from catalogues resolve in
   loaded m9 event content; condition kinds within the frozen v3
   vocabulary plus C-published M9 additions (production checker);
   effects may not write case/sentence/prison envelope fields
   directly (the M3 event-records rule — transitions stay in domain
   commands).
6. EPYTHON: no Python/eval/exec anywhere in authored strings; EDUP/
   ERESKIN: duplicate ids / identical reskins (ERESKIN WARN); ETONE
   (WARN-only): how-to-shaped strings (imperative step lists,
   real-brand names, tool vocab) flagged for C review — never gated.
7. Reachability: >= N crime rows (C freezes the count), >= N prison
   activities with at least one free activity per C's table, >= N
   rehab paths with at least one free path; at least one executable
   lawful recovery path from a $0 start within a normal lifespan.
8. Court/sentence data: the outcome table C freezes (odds per plea/
   defence, if data-driven) is present, odds in [0, 1], and every
   outcome names a frozen sentence key (D liveness calibrates from
   real rates; reproducibility probes pin the recorded draw).

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/`, `*.m9.*` segment, expected code in
the first filename segment (a fixture that passes is a test failure):
`EPRICE.negative.m9.json`, `ERISK.missing-consequences.m9.json` (a
crime row without its fine/sentence data), `EBAND.inverted.m9.json`
(sentence band min > max), `EAGE.minor-adult-prison.m9.json` (the
fixed rule), `EREF.unknown-event.m9.json`, `EODDS.out-of-range.m9.json`,
`ESOFTLOCK.no-free-path.m9.json` (a paid surface with no free
alternative), `ESCHEMA.missing-free-exit.m9.json`, ...

## D2 — M9 journeys (`tests/browser/m9_journeys.py` + `tools/m9_journeys.py`)

Runner reuses the M3-M8 harness (JourneyCtx, decline-preference
drains, balance-based cash fixtures, TMPDIR=~/.lifesim-tmp, one
headless Chromium, evidence to
`docs/collab/evidence/M9/journeys.{md,json}` + `m9-*.png`). Honesty
rules unchanged: PENDING(owner, want) until the frozen surface lands;
FAIL only when the surface exists and behavior is wrong; rejections
assert the exact typed 400/409; previews assert advertised ==
dispatched == posted; pendings inspected BEFORE resolving; 390 AND
320.

- **m9_j1_the_justice_arc** (the kickoff's journey, verbatim):
  commit a frozen crime opportunity (advertised stake/reward ==
  dispatched) -> investigation/custody: arrest changes the available
  actions CONSISTENTLY (exit check: the action surface under custody
  differs from free life exactly per A's freeze — assert the diff
  both ways) -> court: the frozen flow (plea/defence options with
  advertised known_costs; a free defence path exists and resolves;
  the outcome DRAW is recorded — re-serve the year after undo and the
  SAME outcome replays, byte-identical, exit check verbatim) ->
  sentence: legal costs reconcile (bail/fine/restitution legs sum ==
  cash delta; occurrence keys post once) -> prison.
- **m9_j2_prison_year**: a year inside posts exactly the frozen
  pattern (no wage; the M5 finance phase still runs its compulsory
  bills per A's freeze or they suspend per the frozen rule — assert
  whichever A freezes verbatim); at least one FREE activity per year
  exists and resolves; ageing is never refused; parole/release per
  the frozen rule (sentence clock, early-release predicate); the
  prison-year view renders (B's frozen hosts) at 390 AND 320.
- **m9_j3_release_and_record**: release restores the free-life action
  surface (the custody diff reverses); the criminal record projects
  (frozen shape) and the frozen career effects apply (a record-gated
  job refuses with the advertised reason, not a silent rejection);
  rehabilitation path: the frozen free/low-cost program exists,
  completes, and its effect (record expiry/sealing per the freeze)
  lands; relationships react through the normal pipeline (no
  invented grudges).
- **m9_j4_juvenile_path**: a minor's case routes to the juvenile
  vocabulary (typed 409 on adult-prison content; the juvenile
  outcome set contains no adult-prison sentence — assert against the
  catalogue data); guardianship surfaces behave per the freeze.
- **m9_j5_no_hardlock_and_lawful_recovery**: $0 sweep (the standing
  probe): every served pending at $0 has an enabled free option that
  RESOLVES; a pending that cannot be resolved at $0 is a hard-lock
  FAIL; a $0 life in debt keeps a lawful recovery action that is
  never gated by a criminal record (the exit check verbatim).
- **m9_j6_conservation_migration_replay**: per audited year (free,
  custody, prison): cash delta == signed leg sum; legal costs
  reconcile (exit check); pending cases and sentences survive reload
  byte-identically (exit check); undo across the court/prison year
  replays byte-identically (the recorded draw re-applies);
  pre-M9 save -> empty justice envelope, no invented records; a
  successor does NOT inherit the deceased's open case (per-life
  scoping, M8 lesson).
- **m9_j7_ui_surface**: B's frozen hosts (court flow sheet, the
  prison-year view, the record surface) at 390 AND 320, server
  figures verbatim, pending pause on every tile.

## D3 — Exit checks as standing probes

Each Codex exit check is a named, repeatable probe: (a)
arrest/custody action-surface diff (j1, asserted both directions);
(b) pending cases and sentences survive reload (j6); (c) legal costs
reconcile — every legal leg findable, delta == sum (j1/j6); (d)
random outcomes reproducible under test seeds — the recorded court
draw replays byte-identically across undo (j1/j6). The kickoff's
tone rules ride as content checks (validator 3/4) and a standing WARN
family, never as behavioral gates.

## D4 — Standing probes carried forward

- M5 money-conservation family extended to `m9:` legs (stakes,
  bail, fines, restitution, fees); inheritance transfers of case
  state post nothing.
- The M5/M7/M8 free-exit, public-audience and no-hard-lock probes
  extend to `m9_*` events and the standing $0 sweep.
- Per-life owner scoping: the deceased's record stays readable; the
  successor starts case-free (probed at the real continue_as seam).

## D5 — File manifest (D-owned only)

- `tools/validate_m9_justice.py` + `tests/content/fixtures/invalid/*m9*.json`
- `tests/browser/m9_journeys.py`, `tools/m9_journeys.py`
- `docs/collab/evidence/M9/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Envelope freeze: `env["justice"]` (or the frozen keys) — criminal
   record, open case/charges, sentence/prison state, the court
   outcome record — shapes and the ONLY mutators (A §- equivalents).
2. Custody freeze: exactly how arrest changes the action surface
   (which action families disable) and how release restores it — D
   asserts the diff both ways verbatim.
3. Court freeze: where the outcome draw is RECORDED (turn + case id),
   the juvenile-vs-adult routing rule, and the phase order for legal
   costs vs the M5 finance phase (bills during custody/prison per the
   frozen rule).
4. Projection freeze: `state.justice` (or the frozen keys) — record
   shape, open-case shape, prison-year view data — B renders it, D
   asserts it read-only.
5. Migration freeze: pre-M9 saves validate to the empty envelope; a
   successor inherits NO open case (confirm the per-life rule).
6. Published constants for the validator (juvenile floor age, sentence
   band bounds, prison-year constants) — module path + names.

**TO C (content/rules), exact:**
1. Catalogue freeze: paths (`content/justice/` or as frozen), the
   crimes/prison/rehab schemas, counts, the consequence-data rule
   (validator check 3), and the court outcome table if data-driven.
2. Command freeze: the crime-opportunity, plea/defence, bail,
   prison-activity and rehab command ids + payload dialects — typed
   400/409 BEFORE any spend, advertised known_costs, a free option on
   every paid surface.
3. Event freeze: `m9_*` families (police/court/prison) riding the
   single v3 path; `audience.scope: "public"` on player-addressed
   events (the standing M5/M7 rule); free exits; age-true gates;
   costs in the v3 cost vocab.
4. Tone data: the non-glamorising rule as data (consequence fields on
   every crime row) so the validator can gate it; how-to detail stays
   a WARN review family.

**TO B (UI), exact:**
1. Hosts/selectors freeze for the court flow sheet, the prison-year
   view and the record surface — D's DOM probes assert the real
   mounted UI at 390/320.
2. Pending-pause coverage for every M9 tile; server reasons rendered
   verbatim.

**FROM D to all:** journeys/validator ship against the frozen surface
only; until the projection and commands land, every M9 step reports
honest PENDING with the owner named — never a fabricated pass. The
justice arc journeys never skip the real court boundary: no forced
outcomes, no in-process case setup — every draw is the engine's
recorded draw, re-served through undo to prove reproducibility.

## Planning self-check

- [x] Sources read: M9 kickoff (incl. tone + juvenile rules), the M9
  roadmap row, codex §M9 build/play/exit quotes; owner file only; no
  code.
- [x] The kickoff's D journey list is covered verbatim (commit ->
  caught -> court -> prison -> release -> job with a record; $0 free
  paths; no hard-lock in prison) plus juvenile routing, lawful
  recovery, conservation/migration/replay and the UI surface.
- [x] Exit checks each mapped to a named standing probe; the tone
  rules expressed as gateable data checks + WARN-only review family.
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
