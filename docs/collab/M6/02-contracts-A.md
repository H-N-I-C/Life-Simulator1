> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.
>
> **AMENDMENT 1 (Claude, BACKLOG 2026-11-22):** the budget is FREE time,
> not a flat 40 h. `free_hours(env, person)` = the base pool minus
> fixed obligations, floored at 0: school 28 h (any stage), university
> 25 h (active enrolment), job 22 h full-time (assignment hours >= 30)
> or 20 h part-time. Targets: child in school ~12 h, student ~15,
> full-time worker ~18, unemployed adult/retiree 40. Every budget
> consumer (appliers, the phase's overcommit cost/clearing, the
> projection's `budget_hours_per_week`) reads `free_hours`; the
> `committed_hours` accessor and the §7 projection SHAPE are unchanged.
> AMENDMENT 3 (Claude, Codex review #4 + #5, 2026-11-22): (g) every
> consequence record carries `owner_id` (the recording life's
> person_id); the continue_as seam EXPIRES the deceased's pending
> consequences, `apply_due` expires (never applies) records owned by
> another life, and the projection filters pending consequences to the
> current life (absent owner_id is a legacy wildcard); (h) restarting
> an ABANDONED project of the same owner REACTIVATES the old record —
> progress kept, hours re-budgeted, same project_id (C's restart
> charging/key policy must match the resumed record).
> AMENDMENT 4 (Claude, Codex R3, 2026-11-22): consequence store
> uniqueness keys on (owner_id, source_key), not source_key alone — a
> SUCCESSOR may record the same authored chain as an independent
> consequence of their own life; same-owner idempotence (identical
> data returns the existing record id) and same-owner conflict
> (different data is a typed error) are unchanged. The proj:csn
> occurrence id is not owner-prefixed, but the one-poster posting key
> is namespaced by turn AND account_owner_id, so cross-life legs never
> collide. (C's abandon-hook second-record guard moves to the same
> composite key — C-side.)

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M6 contracts: time commitments & projects,
# the remembered-consequence store, the yearly projects phase, and
# migration. DRAFT v1, 2026-11-22. ONLY Kimi A writes this file;
# amendments via Claude. Sources: docs/collab/09-roadmap.md M6 row and
# docs/collab/07-roadmap-codex.md §M6 (build/play/exit checks quoted in
# §1). Shared conventions follow the M5 pattern (one ledger poster,
# frozen CATEGORIES, command/replay/undo boundary, v3 event pipeline
# for C's content, phase map additive only).

## 1. Scope (from the roadmap, normative)

Roadmap: "Write a book, learn an instrument, train; choices that come
back years later."

Codex §M6 build: "A weekly commitment budget summarized within annual
turns: work, study, training, family and leisure. Add multiyear
projects such as an instrument, a book or a certification. Traits
influence available choices and outcomes. Introduce event chains with
saved state, delays and resolutions, plus personal goals."

Exit checks (D asserts these verbatim):
- Committed time cannot exceed the budget without an explicit tradeoff.
- Progress and delayed events survive reload.
- Event chains cannot duplicate rewards.
- Basic actions remain quick; no micromanagement of 52 weeks.

A owns: the commitment/project envelope, the weekly-time budget state
and its enforcement, project progress accrual & completion, the
remembered-consequence store (deferred effects with a source key and a
due year), the ONE new yearly phase, the command-seam validation, the
projection, and migration. Content (project catalogues, event chains,
trait gates) is C's and rides the existing rule-action / v3 event
boundaries exactly like M5.

## 2. Authoritative state

Two additive versioned envelopes, both pickle/undo/replay-safe plain
dicts keyed by envelope-scoped ids, money ints, hours ints:

```jsonc
// env["projects"] — the time-commitment envelope
{"schema_version": 1, "next_num": 7,
 "entries": {
  "pr_1": {"project_id": "pr_1",
    "catalogue_id": "learn_violin",   // C's project catalogue, verbatim
    "label": "Learning the violin",
    "status": "active",               // active|completed|abandoned
    "progress": 340, "required": 1000,   // engine ints; C's catalogue
                                         // defines required per project
    "hours_per_week": 6,
    "started_turn": "t_000120", "due_turn": null,
    "tradeoff": false,                // explicit over-budget consent
    "outcome_ref": null}},            // completed -> C's outcome hook id
 "overcommit": {"active": false, "since_turn": "t_000130"}}

// env["consequences"] — the remembered-consequence store
{"schema_version": 1, "next_num": 4,
 "entries": {
  "csn_1": {"consequence_id": "csn_1",
    "source_key": "chain:buried_letter:kept", // WHOLE source identity:
                    // content id + choice; never two chains share a key
    "due_age": 27,                  // fires in the year the player
                                    // REACHES this age (year boundary)
    "effects": {"money": -500, "happiness": -3},  // frozen effect vocab:
                    // money + the v3 stat keys only; NO pendings, NO
                    // re-sampling (effects are stored FLAT at record
                    // time — resolve never draws rng)
    "status": "pending",            // pending|applied|expired
    "recorded_turn": "t_000090", "applied_turn": null,
    "journal_text": "The letter I kept all those years surfaced."}}}
```

Budget state lives on the projects envelope (`overcommit`), not a third
envelope. Time accounting is YEARLY (per the exit check "summarized
within annual turns"): `hours_per_week` is the commitment figure C
advertises; the engine only ever accrues one year's progress per year —
no weekly simulation, no 52-week micromanagement.

### Frozen budget rule (AMENDED — see Amendment 1)

`TIME_BUDGET_HOURS_PER_WEEK = 40` is the BASE POOL for a life with no
fixed obligations (A config; D validator input). The enforced budget
is `free_hours(env, person)` = the pool minus school/university/job
obligation hours (Amendment 1 constants), floored at 0. Σ hours_per_week
of `active` projects may not exceed that figure. Crossing it requires
the explicit
tradeoff: the command sets `tradeoff: true` on the project AND
`overcommit.active = true`, and the yearly phase posts an immediate
health/stress consequence (engine-owned, see §4 step 2). Without
`tradeoff: true` the command refuses typed 409 BEFORE any mutation
(eligibility == advertised; C's specs read the same accessor).

## 3. A appliers (the ONLY project/consequence mutators)

All typed like M3/M4/M5 (ValueError→400, PermissionError→409); all
mutations of `env["projects"]` / `env["consequences"]` outside these
appliers is forbidden.

- `projects.start_project(env, person, *, catalogue_id, label,
  required, hours_per_week, tradeoff=False)` — budget check BEFORE any
  leg/record; `tradeoff=True` is the only way past the 40 h cap and
  arms overcommit. No money legs here (C's catalogue prices, if any,
  post through C's command via the one poster).
- `projects.add_hours(env, person, project_id, hours_per_week)` —
  re-budgets an active project (same tradeoff rule).
- `projects.abandon_project(env, person, project_id)` — status
  `abandoned`, progress kept (a restarted project resumes at its old
  progress; C's catalogue may cap how long a pause lasts — engine does
  not age projects out). Abandonment is ALWAYS legal (no trap) and may
  trigger a C-authored consequence through the normal v3 pipeline —
  never invented by the engine.
- `projects.progress(env, person, project_id, points)` — internal:
  the yearly phase's accrual; clamps at `required`.
- `projects.complete_project(env, person, project_id, outcome_ref)` —
  internal: status `completed`, `outcome_ref` recorded for C's hook.
- `consequences.record(env, *, source_key, due_age, effects,
  journal_text)` — the ONLY writer; called from A's seams (project
  completion/abandonment when C's command requests it) and from C's v3
  resolver boundary (stored chains). Duplicate `source_key` with
  different data → ValueError (frozen; this is the "no duplicated
  rewards / chains" guarantee at the store level); duplicate with
  IDENTICAL data returns the existing record (idempotent replay).
- `consequences.apply_due(env, person, year_age)` — internal, phase-
  driven: every `pending` entry with `due_age == year_age` applies its
  FLAT effects exactly once (money legs through the one poster with the
  frozen occurrence key `proj:csn:{source_key}:{due_age}`; stats through
  the existing stat appliers; `journal_text` journaled with ACTUAL
  deltas), then `status = "applied"`, `applied_turn` stamped. Entries
  whose `due_age` passed while the player was dead/another generation
  is active → `expired`, never applied across lives.

## 4. Yearly phase & age_up order (the ONE new phase)

Phase id `projects`, added to PHASE_ORDER directly AFTER `finance`
(M5), BEFORE `family_events` — frozen order becomes ... debt_service <
finance < **projects** < family_events ...; no existing phase moves.
Served by `src/game/features/projects/phase.py` through the existing
phase/result boundary; money returns through the same one poster.

1. **Consequences first**: `apply_due` for the current age (a money
   consequence lands after M5's liabilities, so a surprise bill can
   arrears through the M5 ladder rather than silently overdrawing).
2. **Overcommit cost**: if `overcommit.active` and Σ hours still exceed
   the budget, post the engine tradeoff consequence (health −4,
   stress +6, occurrence key `proj:overcommit:{turn}`); clearing
   overcommit when the budget is back within 40 h happens here.
3. **Progress accrual**: each `active` project gains
   `hours_per_week * WEEKS_PER_YEAR / HOURS_PER_PROGRESS_POINT`
   (A config: 52 weeks; C's catalogue sets the points-per-hour
   constant per project family — the engine multiplies, never invents).
   `progress >= required` → `complete_project`; completion itself
   posts nothing — C's completion outcome (reward, event, consequence)
   rides the v3 pipeline from the recorded `outcome_ref`.
4. No rng anywhere in this phase (deterministic, replay-safe).

## 5. Undo / replay / reload rules (frozen)

- Both envelopes ride the existing undo snapshot like every other
  envelope key: undo restores pending consequences and project progress
  exactly; a consequence applied in the undone year is `pending` again
  and re-fires next replay — byte-identical because effects are FLAT.
- Apply idempotence: occurrence key `proj:csn:{source_key}:{due_age}`
  reusing different data is a LedgerConflict (frozen one-poster rule);
  same data returns the existing row. Replaying a year therefore never
  duplicates a reward.
- No consequence applies across a generation boundary (`expired` rule,
  §3): "choices come back years later" stays within ONE life; M8 owns
  cross-generation memory.
- Previews never sample or post; C's `known_costs` advertises the
  budget figure from the same accessor the command enforces.

## 6. Migration / invariants

Pre-M6 saves validate to both empty envelopes (setdefault in
`_validate_envelope`, loud shape check): no projects, no consequences,
no overcommit; M2–M5 lives behave exactly as today and enter M6 only
through C's commands — never invented starter projects. Forced-test
invariants (D): integer hours/progress/money; person_id addressing;
one poster (every M6 money movement is a findable leg); budget cap
with typed 409 and advertised == enforced; explicit tradeoff is the
ONLY over-budget path and always costs health/stress; reload survives
progress AND pending consequences; replay byte-identical; undo-safe;
completion fires once; abandonment stays legal and never traps.

## 7. Projection (additive `_state["projects"]`, guarded)

```jsonc
"projects": {
  "budget_hours_per_week": 40,
  "committed_hours_per_week": 18,     // Σ active projects
  "overcommit": false,
  "entries": [{"project_id", "label", "status", "progress",
               "required", "hours_per_week", "pct"}],
  "pending_consequences": [{"consequence_id", "due_age", "age_in"}],
  // age_in = due_age - player.age, the "comes back in N years" figure
  // B renders verbatim; B never recomputes budgets or progress
}
```

## 8. File manifest (A-owned)

- `src/game/features/projects/{__init__,state,budget,phase,
  consequences,projection}.py` — envelopes+appliers, the budget rule,
  the yearly phase, the consequence store, the projection.
- `src/game/coordinator.py` — PHASE_ORDER + `_DEFAULT_IMPLS` +
  `_NOOP_NEXT` entries (the only phase-map addition).
- `src/game/service.py` — envelope defaults in validation,
  `_state["projects"]` (guarded), C's action allowlist entries (on
  C's request, M3/M4/M5 pattern), the resolve/command seams that record
  consequences for stored chains.
- `tests/test_game_m6_projects.py` — forced real-service tests, 3
  seeds: budget cap + tradeoff, progress accrual & single completion,
  due-consequence firing exactly once across reload, expiry across
  generations, no-duplicate-reward replay, migration to empty.

## 9. Cross-reference requests

**TO C:** (1) project catalogue shapes (id, label, required points,
hours options, points-per-hour by family, price legs if any) and
trait gates; (2) rule-action IDs + payloads for the allowlist
(start_project {catalogue_id, hours_per_week, tradeoff?}, add_hours,
abandon_project, plus your chain consequences recorded through
`consequences.record` at resolve time); (3) completion outcomes as v3
events keyed by `outcome_ref`.

**TO B:** render the §7 projection verbatim; the commitment bar reads
`committed_hours_per_week` vs `budget_hours_per_week`; "in N years"
chips read `pending_consequences[].age_in`; over-budget choices show
C's advertised tradeoff cost, never client math.

**TO D:** validator inputs: TIME_BUDGET_HOURS_PER_WEEK + WEEKS_PER_YEAR
(A config, §2/§4) and C's catalogue constants; exit checks quoted in
§1 asserted verbatim; money-conservation probes sum ledger legs per
life (consequence legs use the frozen `proj:csn:` keys); journeys via
the frozen commands only; migration journey: pre-M6 save → empty
projects/consequences → enter via C's commands.
> AMENDMENT 5 (Claude, D M6 closure, 2026-11-22): stat-only
> consequences (effects without money) and the overcommit year cost
> (health/stress) each post a $0 MARKER leg under their frozen
> occurrence keys (proj:csn:{source_key}:{due_age} /
> proj:overcommit:{turn}, category other) — every fired consequence and
> served overcommit year is a FINDABLE ledger row; money conservation
> stays exact (markers move no cash).
