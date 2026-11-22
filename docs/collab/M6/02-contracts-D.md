> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M6 per 09-roadmap.md (M6 row) and
07-roadmap-codex.md §M6 (build/play quoted in A §1). A/B/C keep their
own sections in 02-contracts-A.md / -B.md / -C.md (all DRAFT v1,
2026-11-22); Claude freezes when cross-refs agree.

D owns the M6 content validator, the M6 browser/HTTP journeys, the
exit-check probes (A §1, asserted verbatim), the money-conservation/
ledger probes extended to `proj:` legs, and the evidence under
`docs/collab/evidence/M6/**`. D never edits production data to make
validation pass and never reimplements budget/accrual/consequence
math — every journey assertion reads the frozen projections and
dispatches the frozen commands; expected values are explicit fixtures
or recomputed from the PUBLISHED constants (40 h budget, 52 weeks,
family points-per-hour), never a call back into production
calculators.

Fixed rules (kickoff/roadmap) D pins as gates, A §1 verbatim:
committed time cannot exceed the budget without an explicit tradeoff;
progress and delayed events survive reload; event chains cannot
duplicate rewards; basic actions remain quick (no 52-week
micromanagement). Plus the M5-carryover gates: one ledger (every M6
money movement is a findable leg, `proj:` occurrence keys); advertised
== enforced == dispatched; a free/low-cost or abandon exit at every
stage (no soft-lock).

## D1 — M6 content validator (`tools/validate_m6_projects.py`)

    python3 tools/validate_m6_projects.py
    # human + JSON report -> docs/collab/evidence/M6/validate-m6-projects.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only, DRAFT-stage PENDING until owners land).**
C's catalogue `src/game/content/projects/projects.json` (cross-ref
C §1), C's `m6_memory.json` chain events + `m6_outcomes.json`
completion events (production `validate_event3` stays the structural
authority; D mirrors it like the M3/M4/M5 validators), A's phase
config constants (TIME_BUDGET_HOURS_PER_WEEK, WEEKS_PER_YEAR — cross-
ref A §2/§4; D reads them from A's published module, never redefines).

**Checks (fail with file+id+rule):**
1. Structural: unique stable string ids (`project_id`,
   `outcome_ref` = `"prj_out_" + project_id` pinned pattern, chain
   `source_key` = `chain:{event_id}:{choice_id}` unique per choice
   across ALL content); `schema_version` present; family vocabulary
   exactly the frozen five (instrument|writing|training|craft|
   language); required keys per C's §1 schema.
2. Economics/hours: all prices/progress ints >= 0; `required` int > 0;
   `hours_options` a non-empty subset of {1,2,4,6,10,15}; durations
   data-bound — required ÷ (mid hours × WEEKS_PER_YEAR ÷ family
   points_per_hour) within 0.5–6 years for the middle option (C's
   loader rule mirrored, A's constants); `points_per_hour` only on the
   family table (C never sets engine constants); every PAID project
   has a free (base_price 0) alternative in the same family
   (soft-lock rule; >= 3 free in the catalogue per C).
3. Gates: `min_age`/`max_age` sane (0 <= min <= max when both);
   `trait_gate.any_of` resolves in the existing trait vocab (C does
   not invent traits); `abandon_hook.due_age_offset` and chain
   `due_age_offset` in 1–10; hook/chain `effects` in A's frozen flat
   vocab (money + v3 stat keys only — no pendings, no nested rng).
4. Foreign keys: `outcome_ref` ids resolve in loaded
   m6_outcomes.json; `record_consequence` domain effects carry the
   frozen source_key pattern and flat effect vocab; `project_done`
   condition leaves reference defined catalogue ids; effects may not
   write project/consequence envelope fields directly (the M3/M5
   event-records rule — asset/transition state stays in domain
   commands).
5. EPYTHON: no Python/eval/exec anywhere in authored strings; EDUP/
   ERESKIN: duplicate ids / identical reskins (ERESKIN warning).
6. Reachability: >= 15 projects, >= 3 per family, spanning price
   bands (>= 2 over 1000 base); at least one project reachable from
   a normal new life within its min_age and the 40 h budget WITHOUT
   any paid gate before wage/pocket income; >= 6 chain events at
   freeze; one outcome event per catalogue project.
7. Age-truth: chain event min_age fits its situation (C's 8–18
   band); outcome events carry no min_age (the leaf gates) — D
   reports violations of C's own table as ERRORs.

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/` with the `*.m6.*` segment (expected
code in the first filename segment; a fixture that passes is a test
failure): `EREQ.nonpositive.m6.json` (required <= 0), `EOPT.bad-hours.m6.json`
(hours_options outside the frozen set), `ESRC.dup-source-key.m6.json`
(two choices share a source_key), `EREF.missing-outcome.m6.json`
(outcome_ref not in outcomes file), `EFX.nonflat.m6.json` (nested
effect / pending in a consequence), `EFAM.unknown-family.m6.json`,
`EAGE.inverted-age.m6.json`, ...

## D2 — M6 journeys (`tests/browser/m6_journeys.py` + `tools/m6_journeys.py`)

Runner reuses the M3/M4/M5 harness (JourneyCtx, TMPDIR=~/.lifesim-tmp,
one headless Chromium, evidence to
`docs/collab/evidence/M6/journeys.{md,json}` + `m6-*.png`). Honesty
rules unchanged: **PENDING(owner, want)** until the frozen surface
lands; **FAIL** only when the surface exists and behavior is wrong;
pendings drained with a bound; rejections assert the exact typed
400/409; previews assert advertised == enforced == dispatched ==
posted; screenshots at 390 AND 320; UI probes key off B's frozen
hosts (`#v2ProjectsMount`, commitment bar, Remembered card).

- **m6_j1_violin_arc** (C's requested journey, verbatim): start the
  violin at 8 (start_project {catalogue_id, hours_per_week}; price leg
  once, occurrence `proj:start:{id}`; advertised == charged) ->
  tradeoff hours in high school (crossing 40 h WITHOUT `tradeoff:true`
  refuses typed 409 BEFORE any mutation and posts nothing; WITH it the
  command arms overcommit and the projection shows `overcommit: true`
  and committed == advertised sum) -> overcommit year costs health −4
  / stress +6 exactly once per year (occurrence key
  `proj:overcommit:{turn}`; clearing when back within budget happens
  in the phase) -> complete at ~14 (progress accrual per the published
  formula; clamps at `required`; completion fires ONCE — the
  `prj_out_*` outcome event serves at most once per life,
  `env["m6_outcomes_served"]` mark, replay byte-identical) -> outcome
  rewards through the v3 pipeline only.
- **m6_j2_remembered_letter** (C's requested journey, verbatim): the
  `m6_mem_buried_letter` chain at 18 -> keep it (`record_consequence`
  applied at the resolve seam; due_age = age + offset stamped at
  RECORD time; store row `pending`, projection `pending_consequences`
  with `age_in` matching due_age − age) -> the consequence fires in
  the year the player REACHES due age, with its FLAT effects as
  findable legs (money via `proj:csn:{source_key}:{due_age}`, exactly
  once; journal_text journaled) -> **fires exactly once across
  reload** (serve, reload state, age again: no duplicate leg, status
  `applied`) -> undo across the firing year returns it to `pending`
  and the reborn year re-fires byte-identically.
- **m6_j3_abandon_hook**: abandon an active project (ALWAYS legal —
  assert the spec stays enabled even in arrears-like stress) ->
  progress kept (restart resumes at the old progress, asserted from
  the projection) -> the catalogue `abandon_hook` records its
  consequence with the chain-prefixed source_key -> due consequence
  lands once; a second abandon of the same project cannot duplicate
  the record (store duplicate rule).
- **m6_j4_budget_and_specs**: per hours option, C's advertised spec
  (enabled/reason/known_costs/hours_options) matches dispatch: the
  disabled-over-budget spec's `reason` names the tradeoff, the
  tradeoff:true dispatch succeeds, `committed_hours_per_week` ==
  sum of active hours to the hour; `add_hours` re-budgets with the
  same rule; hours NOT in the advertised options refuse typed 400/409
  (single-source gate == advertised).
- **m6_j5_conservation_and_replay**: per audited year with
  consequences/projects: integer cash delta == signed sum of ALL that
  turn's legs (start price, consequence money, overcommit has no
  money but its stat deltas are journaled with ACTUAL figures); leg
  ids unique; consequence occurrence key reuse with different data is
  a LedgerConflict (never silently merged); reload keeps progress AND
  pending consequences byte-identically; undo across a financed year
  restores both envelopes and the reborn year replays identically
  (M5 j4 pattern extended to `proj:` legs).
- **m6_j6_no_trap_and_quick**: $0/student starts: at least one free
  project path exists; abandon is always enabled; ageing never refused
  because of commitments; a life with zero projects behaves exactly as
  pre-M6 (no invented envelopes — migration: pre-M6 save -> both
  envelopes empty -> enter only via C's commands).
- **m6_j7_ui_surface**: B's frozen hosts: commitment bar reads
  committed/budget verbatim (green/amber/red only per A's flags), the
  tradeoff toggle is the ONLY over-budget path the UI offers, the
  Remembered card renders `age_in` chips ("in 3 years" / "next year" /
  "this year") and hides when empty, and pending pause disables
  project buttons. 390 AND 320, `scrollWidth@320` clean.

## D3 — Exit checks as standing probes (A §1 verbatim)

D asserts each exit check as a named, repeatable probe (journeys +
validator + a browserless engine probe where cheaper):
- *"Committed time cannot exceed the budget without an explicit
  tradeoff"*: j4 + validator check 2; the ONLY over-budget path is
  `tradeoff: true` and it always costs health/stress (j1).
- *"Progress and delayed events survive reload"*: j2/j5 reload
  assertions on both envelopes.
- *"Event chains cannot duplicate rewards"*: j2/j3 (once-across-
  reload, duplicate source_key refused, outcome-served mark,
  LedgerConflict on key reuse with different data).
- *"Basic actions remain quick; no micromanagement of 52 weeks"*: j6
  (one age_up == one year; no weekly step surface exists in the
  projection or the UI; `hours_per_week` is the only time figure).

## D4 — Money-conservation/ledger probes (standing)

M5's probe family extends to M6 legs: `proj:start:{catalogue_id}`
(purchase), `proj:csn:{source_key}:{due_age}` (consequence money) and
any outcome-event money must (a) appear as legs, (b) keep the per-turn
delta == sum identity, (c) post once per occurrence key, (d) survive
reload byte-identically. The M5 validator's frozen-input list gains
C's projects catalogue + the two M6 event files.

## D5 — File manifest (D-owned only)

- `tools/validate_m6_projects.py` + `tests/content/fixtures/invalid/*m6*.json`
- `tests/browser/m6_journeys.py`, `tools/m6_journeys.py`
- `docs/collab/evidence/M6/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Phase freeze: where `projects` sits relative to `finance` and
   `family_events` (A §4 says after finance, before family_events);
   overcommit cost ordering vs consequence firing; the frozen
   occurrence keys (`proj:csn:{source_key}:{due_age}`,
   `proj:overcommit:{turn}`, `proj:start:{catalogue_id}` is C's).
2. Envelope freeze for journeys: exact env keys (`env["projects"]`,
   `env["consequences"]`, `env["m6_outcomes_served"]`) and the §7
   projection shape (including B's §4.1 preview label resolution).
3. Published constants for the validator: TIME_BUDGET_HOURS_PER_WEEK,
   WEEKS_PER_YEAR, points-per-hour consumption path (engine
   multiplies family constants) — module path + accessor names.
4. Migration freeze: pre-M6 saves validate to both empty envelopes
   (D re-checks the M5 no-invented-records journey pattern against
   projects/consequences).
5. Undo/replay freeze specifics: snapshot covers both envelopes; the
   `expired` rule (no cross-generation apply) — D asserts a
   consequence due after death never lands on the successor.

**TO C (content/rules), exact:**
1. Catalogue freeze confirmation: `src/game/content/projects/
   projects.json`, the §1 field rules, the frozen five families, the
   hours_options vocabulary, the `outcome_ref` pinned pattern.
2. Command freeze: `start_project {catalogue_id, hours_per_week,
   tradeoff?}`, `add_hours {project_id, hours_per_week, tradeoff?}`,
   `abandon_project {project_id}` — typed errors BEFORE mutation,
   specs share the gate (single source).
3. Chain freeze: `record_consequence` effect shape, source_key
   pattern `chain:{event_id}:{choice_id}`, due_age_offset 1–10, flat
   effect vocab; the m6_memory.json event invariants (D matrix).
4. Outcome freeze: one `prj_out_*` per project, `project_done` leaf
   semantics (`unserved`), at-most-one-per-year serving, free options
   only.

**TO B (UI), exact:**
1. Hosts/selectors freeze: `#v2ProjectsMount`, commitment bar,
   Remembered card, confirm panel mounts — so D's DOM probes assert
   the real mounted UI.
2. The tradeoff toggle rule: it is the only over-budget path offered
   (D asserts no client-side budget math and no bypass).

**FROM D to all:** journeys/validator ship against the frozen surface
only; until `state.projects` and the C commands land, every M6 step
reports honest PENDING with the owner named — never a fabricated pass.

## Planning self-check

- [x] Sources read: 09-roadmap M6, 07-roadmap-codex §M6, A/B/C M6
  drafts; owner file only; no code, no unfrozen schema asserted.
- [x] Exit checks (A §1) named as standing probes; C's two requested
  journeys (violin arc; letter fires at 26 once across reload)
  planned verbatim; undo/replay safety carried from M5 j4 with the
  `expired`-across-generations rule added.
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
