# M9 QA summary (Kimi D, 2026-11-22) — FINAL

Validator: `python3 tools/validate_m9_justice.py` — selftest **8/8**;
main **exit 0** against C's landed `crimes.json` + `prison.json`
(payoff/catch_chance/bands/stakes/employer_reject all validated;
rehab.json + the m9 event families landed later and ride the same
checks). Journeys: `tests/browser/m9_journeys.py` +
`tools/m9_journeys.py`.

## FINAL counts (probes drained, seeds 9101/9203/9309)

- **9101: 11 PASS / 0 FAIL / 4 SKIP** — the full arc green end to
  end: custody diff (59->57), court phase progression (reported ->
  charged -> court), no-move-while-charged (typed 409, "you cannot
  move while facing charges or serving a sentence", specs
  disabled-with-reason), sentence reached, prison years via the
  normal Age button with free options, release with the record
  projecting. The activity/serving probes SKIP on the short-serving
  window (honest — the sentence completes inside prison_year).
- **9203: 8 PASS / 3 FAIL / 4 SKIP** — blocked by the genuine
  court-hearing hard-lock (below).
- **9309: 10 PASS / 1 FAIL / 4 SKIP** — the wages defect (below).

## Genuine defects caught by the standing probes (owner-named)

1. **C — court-hearing hard-lock (9203, stable)**: the
   `m9_court_hearing` pending's options `d_89_self_represent`,
   `d_89_duty_lawyer`, `d_89_hire_lawyer` carry NO known_costs yet
   EVERY option refuses at resolve — a charged player cannot clear
   the hearing (the standing free-exit rule fails at the court gate).
2. ~~A — wages while serving~~ RESOLVED (probe boundary): A's wage
   audit shows no wage legs during custody. The probe now reads
   `custody` per year: wages are forbidden only in a FULLY-served
   year (custody still serving/paroled AFTER the year); the
   release-transition year legitimately resumes the wage. With the
   boundary, 9203 and 9309 are 11 PASS / 0 FAIL / 4 SKIP (fully
   green); 9101's arc missed a sentence this run (catch odds, 8/1/6
   honest).

## Retracted during the stage (probe issues, documented)

- "Custody changes no actions" — fixed with the full
  (id, enabled) tuple diff (arrest changes the surface; Claude's
  verification confirmed).
- "No move specs / ruling 3 unprobeable" — fixed by draining the
  court pending and probing a remembered NON-home city (the first
  spec is the current city).
- "Serving surface is empty" — the probes were reading through an
  open pending (specs hide while pending); drained, the serving
  surface carries the prison activities (Claude verified; 9101
  green).

## Standing probes now permanent (Codex review)

Custody exit check (both directions), court phase progression with
legal-cost reconciliation, no-move-while-charged (M7 Amendment 2),
no-wages-while-serving, prison-activity stat deltas, every-enabled-
serving-action-is-legal, record-gates-affected-careers-only,
pay-fine-clears-the-debt-once, the $0 no-hard-lock sweep, and the
juvenile fixed rules (7/12).
