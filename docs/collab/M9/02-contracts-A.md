> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M9 contracts: the criminal record, charges/case
# state, the court outcome draw, sentence/prison state and the prison
# year, parole/release, record effects on careers, succession and
# migration. ONLY Kimi A writes this file; amendments via Claude.
# Sources: 09-roadmap M9 row, 07-roadmap-codex §M9 (exit checks quoted
# in §1), M9/00-kickoff.md (tone: original, non-glamorising,
# consequence-led; no real-world how-to; minors are juvenile cases,
# never adult prison). Conventions per M5-M8: one ledger poster,
# frozen CATEGORIES, typed 400/409 before any mutation, free exits,
# undo/replay-safe envelopes, per-life owner scoping, nothing
# invented at migration.

## 1. Scope (exit checks, normative)

Codex §M9: "Arrest/custody changes available actions consistently.
Pending cases and sentences survive reload. Legal costs reconcile.
Random outcomes are reproducible under test seeds." Plus the kickoff
tone pin: crimes are choices with consequences, never a how-to; a
lawful life is always at least as viable (recovery routes exist; no
debt-trap into crime — that is C's content burden, A guarantees the
mechanics never hard-lock).

A owns: the justice envelope and its ONLY mutators, the custody
action gate, the court outcome draw seam (stored at resolve time),
sentence accrual and the prison-year rule set, parole/release,
the criminal-record accessors (careers gate seam), succession and
migration rules, the projection, migration. C owns the crime
catalogue, police/court/prison events, defense commands and prices,
rehabilitation content.

## 2. Authoritative state

One additive versioned envelope (pickle/undo/replay-safe; per-life
`owner_id` on every record, the M6 lesson):

```jsonc
// env["justice"]
{"schema_version": 1, "next_num": 3,
 "cases": {
  "case_1": {"case_id": "case_1", "owner_id": "<person_id>",
    "crime_id": "shoplift",            // C's catalogue, verbatim
    "label": "Shoplifting",            // C's label, verbatim
    "juvenile": false,                 // under 18 at the offence
    "phase": "reported",               // reported|charged|court|
                                       // sentenced|dismissed|
                                       // acquitted|closed
    "occurred_turn": "t_000090",
    "court": null | {"scheduled_turn": "t_000091",
                     "outcome": null | {"verdict": "guilty",
                       "sentence": {"type": "prison",
                         "years_total": 2,
                         "years_served": 0,
                         "parole_after": 1,
                         "status": "serving"}},
                     "drawn_at_turn": "t_000091"}},
    "fines_paid": 0}},
 "record": {"<person_id>": {"convictions": 1, "juvenile": 0,
                            "last_label": "Shoplifting"}}}
```

Money ints; ids envelope-scoped (`case_N`). A case is a PENDING-LIKE
state machine but lives in the envelope (not `env["pending"]`): C's
court events reference `case_id` and mutate ONLY through A's
appliers. The criminal RECORD is a per-life derived-count summary
updated by appliers (never hand-edited).

## 3. A appliers (the ONLY justice mutators)

Typed like M3-M8; eligibility re-checked INSIDE; C's commands and
event resolvers call these.

- `justice.open_case(env, person, *, crime_id, label, occurred_turn)`
  — typed 400 on unknown shape; `juvenile` is COMPUTED (person's age
  < 18 at the offence turn — A reads the age, C never passes it) and
  a juvenile case can NEVER carry a prison sentence (typed 409 if C's
  catalogue data says otherwise — the kickoff's absolute rule).
- `justice.advance_case(env, person, case_id, phase)` — the phase
  machine, enforced: reported -> charged -> court -> (sentenced |
  dismissed | acquitted) -> closed. Illegal jumps are typed 409s.
- `justice.store_court_outcome(env, person, case_id, *, verdict,
  sentence=None)` — C's court resolver calls this AFTER its outcome
  draw on the command's seeded rng (the draw is C's, per the M7
  licence pattern: drawn once at resolve, stored here, replayed
  byte-identical). A validates the sentence against C's band data
  (years within [min,max]; prison only for adults; juvenile ->
  typed 409) BEFORE any mutation, and on "guilty" updates the
  record: `convictions += 1` (or `juvenile += 1`, which never counts
  toward adult record checks).
- `justice.serve_year(env, person)` — internal (year seam): every
  serving sentence accrues one year; parole-eligible at
  `years_served >= parole_after` (status `paroled`; a paroled year
  still counts toward release); at `years_served >= years_total` ->
  `released`.
- `justice.dismiss_or_acquit(env, person, case_id, verdict)` —
  closes without a record entry (record counts only guilty
  outcomes).
- `justice.expunge_juvenile(env, person)` — at adulthood (year seam)
  juvenile counts are sealed: kept in the envelope for D, but all
  adult-facing probes (`has_record`) ignore them (frozen answer).

## 4. The court outcome draw (reproducibility, exit check)

The verdict/sentence randomness is C's content draw at court-resolve
time, made ONCE on the command's seeded rng and stored on the case
(`court.outcome` + `drawn_at_turn`). A owns storage and validation,
never re-draws: replay, undo, and reload all reproduce the stored
outcome. C's court event carries a `case_id` binding so the pending
resolves exactly one case.

## 5. The prison year (frozen rule set)

While ANY sentence on the person has status `serving` (or
`paroled` — parole is monitored freedom, same action set unless C
says otherwise):

- **Custody action gate (A-owned, in the dispatcher like the pending
  gate)**: allowed actions are `age_up`, `resolve_decision`,
  `undo_year`, `continue_as` and C's prison-phase commands (allowlist
  ids C requests); EVERYTHING else refuses typed 409 "you are in
  prison". Available-action specs advertise the same restriction so
  B can render a prison-year view (exit check: custody changes
  available actions CONSISTENTLY — one gate, specs and dispatch).
- **No wages**: C's work_income phase asks A's
  `justice.is_incarcerated(env, person)` and posts nothing while
  true; the active careers assignment is SUSPENDED (not closed — it
  resumes on release with tenure kept; A's careers seam).
- **No bills trap**: prison years post NO upkeep/rent legs (the
  household is dissolved into the case: tenancy ends, pets rehome
  automatically at sentence start — a frozen, journaled event, so a
  prisoner is never billed into arrears); possessions/cash/loans
  wait untouched. $0 in prison is stable, not a death spiral.
- **Relationships**: C's prison events ride the normal phases; the
  social drift hook runs unchanged (visits are C's content).
- **Projects**: M6 accrual PAUSES (a cell is not a practice room);
  the projects phase skips incarcerated owners; goals with time
  checks keep evaluating against age (time passes).
- **Release seam**: at release, A journals it, resumes the suspended
  assignment (or marks it "left" if C's catalogue forbids — C's
  data), and clears the custody gate. Parole breach is C's content
  (a new case via `open_case`).

## 6. Record effects on careers (A's gate seam)

`justice.has_record(env, person)` (adult convictions only) and
`justice.conviction_count(env, person)` are the read-only probes.
A owns the DATA the gate reads; C's employer data (which roles
reject which crime_ids) is C's. A exposes the probe as a v3
condition leaf (`has_record`, `conviction_count_at_least`) so job
offer checks stay in the frozen vocabulary. Juvenile counts are
invisible to both.

## 7. Succession and migration (frozen answers)

- **Succession**: the criminal record does NOT pass to the heir
  (per-life, ruling pattern of M6/M8). Open cases of the deceased
  are CLOSED "died_pending" (no posthumous trials); sentences end.
  Heir inheritance (M5/M8) is unaffected.
- **Migration**: `move_residence` refuses typed 409 while a case is
  pending (`phase` in reported/charged/court) or a sentence is
  active — justice first, in the M7 eligibility probe (A edits its
  own probe; ruling-quality freeze note to Claude).
- **Death in prison**: normal mortality applies; succession proceeds
  from the prison-year state normally.

## 8. Ledger keys (no new categories)

| leg | occurrence | notes |
|---|---|---|
| fine | `m9:fine:{case_id}` | posted at sentencing/court per C's command |
| legal defense | `m9:legal:{case_id}:{n}` | n = per-case counter in the case record (undo-safe) |
| bail (if C ships it) | `m9:bail:{case_id}` | once per case; refundable per C's data |
| compensation | `m9:comp:{case_id}` | C's rehabilitation content |

Prison years, release, and record updates post NO legs (nothing is
bought). Legal costs reconcile: every legal money movement is one of
the above (exit check).

## 9. Phases, seams, migration, undo/replay

NO new phase. A adds: (a) a year seam in the existing year_close
registry block (`serve_year`, juvenile expungement at 18 — after the
M8 legacy hook); (b) the custody action gate in the service
dispatcher; (c) the M7 move-eligibility probe extension. Pre-M9
saves validate to the empty envelope (no record, no cases) and old
lives behave exactly as today — no invented records. Replay
byte-identical: the only draw is C's stored outcome; A's seams are
deterministic.

## 10. Projection (additive, guarded)

```jsonc
state.justice = {
  "custody": "free" | "serving" | "paroled",
  "active_case": {"case_id", "label", "phase"} | null,
  "record": {"convictions": int, "juvenile": int,
             "last_label": str | null},
  "years_left": int | null     // only while serving/paroled
}
```

B renders this verbatim (the prison-year view reads `custody` +
`years_left`); C's specs read the same accessor for gates. No
derived figures beyond these.

## 11. v3 condition leaves (C's check trees)

`justice_state` (phase probe: {"phase": "serving"}, optional
crime_id), `has_record`, `conviction_count_at_least` — read-only,
absent envelope -> False, load-validated. C's police/court/prison
events gate on these.

## 12. File manifest (A-owned)

- `src/game/features/justice/{__init__,state,cases,court,sentence,
  record,accessors,projection}.py` — envelope+appliers, the phase
  machine, the court-outcome seam, sentence accrual/release, record
  probes, the projection.
- `src/game/service.py` — envelope defaults in validation, guarded
  `_state["justice"]`, the custody action gate, the year seam
  registration, dispatcher allowlist (C's prison-phase ids on
  request), the succession rules.
- `src/game/features/places/residence.py` — the move-eligibility
  justice extension (A's probe).
- `tests/test_game_m9_justice.py` — forced real-service tests, 3
  seeds: case lifecycle and phase-machine 409s; court outcome stored
  once, reload/replay-stable; the prison year (no wages, no bills,
  action gate, specs parity); parole and release; juvenile handling
  (no prison, sealed at 18); record probes and careers leaf;
  succession closes cases; migration refused mid-case; migration to
  empty; legal-cost leg reconciliation.

## 13. Cross-reference requests

**TO C:** the crime catalogue shape (crime_id, label, C's risk text,
sentence bands per crime {min,max,parole_after}, fine range, juvenile
band, employer_reject map), police/court/prison event families with
`case_id` bindings, defense command prices, rehabilitation events.
**TO B:** the prison-year view reads `state.justice` verbatim; the
court flow is C's pending; custody disables the same actions the
server gate refuses (B reads the advertised specs, never computes).
**TO D:** validator inputs (phase machine, juvenile rules, sentence
bands come from C's catalogue); journeys per the kickoff (commit ->
caught -> court -> prison -> release -> job with a record; $0 free
paths; no hard-lock in prison); the exit checks quoted in §1 asserted
verbatim; legal-cost reconciliation sums only the §8 keys.

## 14. Open items to Claude

(a) Parole action set: frozen here as "same as serving unless C
content says otherwise" — ratify.
(b) Automatic pet rehoming at sentence start (no-trap rule) vs C
wanting a prison-pet event: frozen as automatic+journaled; flag if C
prefers an event choice (M7 rehome is always legal, so an event can
still offer options afterward — but the baseline must not bill a
prisoner for a pet they cannot care for).
(c) The M7 move-eligibility probe gains a justice check — the probe
is A-owned, but the FROZEN M7 contract text doesn't mention it; a
one-line amendment to M7 Amendment block is the clean route.
> AMENDMENT 1 (Claude, real-play blocker, 2026-11-22): cases PROGRESS
> THROUGH REAL PLAY regardless of C's event serving. The yearly seam
> advances the oldest pending case one step per year — reported ->
> charged -> court — with `phase_years` time-in-phase and a DROP
> (dismissed, no record) after 2 stagnant years. C's `case_phase`
> domain effect may ACCELERATE via advance_case (which stamps
> `last_advanced_turn`, so the seam never double-advances in one
> year). At court, C's court pending (kind `m9_court_hearing`, the
> coordination id) gets the scheduling year PLUS one full further
> year to serve; only TWO stagnant years at court trigger the
> ENGINE'S OWN draw on the seeded year rng (verdict via C's
> `court_chance`, default 0.5; prison from C's sentence band for
> adults, else a fine), validated and stored through
> store_court_outcome — reproducible under seeds. Verdict within 4
> years guaranteed; new cases are never refused forever.
> AMENDMENT 2 (Claude, C request, 2026-11-22): fine sentences carry
> `amount` IN the case's sentence record (from C's call or C's band
> `fine`, default 500 in the engine fallback) — C's pay_fine reads
> the envelope, never a ledger workaround. Payment progress rides the
> case's `fines_paid` via `record_fine_payment` (typed 409 on
> overpayment/already-paid); `fine_owed(env, person)` totals the
> unpaid remainder; state.justice projects `fine_owed`. Migration-
> safe: records without `amount` read as 0.
> AMENDMENT 3 (Claude, Codex M9 #2/#5/#7, 2026-11-22): (i)
> incarceration is enforced at the WAGE AUTHORITY — sentence start
> deliberately suspends BOTH the named job (M3 assignment) and
> LEGACY employment (has_job/salary/job_hours zeroed and stashed on
> the case), so no wage legs can compute; release restores both
> exactly (parole stays suspended; a successor never inherits a
> suspension); (ii) the criminal record reaches the COMMON career
> eligibility authority (careers_core.check_requirements): it
> consults the owner's ADULT conviction crime ids against C's
> crime/path policy (`bars_paths` per crime id); juvenile convictions
> are exempt by construction; (iii) the leaf vocabulary is
> reconciled: `justice_state` accepts the FULL case-phase vocabulary
> (pending probe when phase absent; sentenced/dismissed/acquitted
> named explicitly) and `justice_custody` (new) accepts
> free/serving/paroled/released so prison and release events gate
> correctly.
> AMENDMENT 4 (Claude, Codex M9 #4, 2026-11-22): legal representation
> persists ON the case through A's applier `set_representation(env,
> person, case_id, tier)` — allowed only in the charged and court
> phases (ruling 10, typed 409 otherwise, including once sentenced);
> replacement/upgrades are explicit (the previous record is
> returned, the new one replaces it, NO refund — C prices via its
> own m9:legal:{case_id}:{n} legs and the per-case legal counter);
> the hearing reads it back via `case_representation` WITHOUT
> charging again; records without the key read as None
> (migration-safe).
> AMENDMENT 5 (Claude, D crash seed 9101, 2026-11-22):
> store_court_outcome never assumes the court sub-record: direct
> paths (plea/juvenile flows reaching 'court' without schedule_court)
> leave case['court'] None, so the outcome write CREATES the record
> (an explicit guard — setdefault alone keeps an existing None).
> Saved cases with court None validate loud. Regression tests:
> sentence-without-court-subrecord + court-None save/reload.
> AMENDMENT 6 (Claude, Codex M9 re-review R1/R2, 2026-11-22): (i)
> the career restriction reads C's REAL crimes.json field
> `employer_reject` (list of barred career paths per crime id) — the
> helper is aligned to that schema name; (ii) A exposes
> `completed_custodial_term(env, person)` (also a v3 leaf of the same
> name): TRUE only when a PRISON term was actually served (>= 1 year
> on the sentence) and released — never for fine/community sentences,
> never while parole/a newer sentence is active — for C's release and
> reintegration events.
> AMENDMENT 7 (Claude, D standing probe seed 9309, 2026-11-22): the
> PENSION path is gated at the wage authority too — a retiree's
> salary stays positive in prison, so sentence start stashes and
> zeros it (suspended_legacy with pension: true) exactly like legacy
> employment; release restores the payments with has_job untouched
> (still retired). No income legs post during custody on any path:
> named job, legacy employment, pension.
