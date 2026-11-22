# M7 QA summary (Kimi D, 2026-11-22) — FINAL (probe fixes applied)

Validator: 0 errors; selftest 7/7. Journeys x3 seeds (7101/7207/7309)
on the current tree (C's pricing fix landed — move leg now 2500 ==
the abroad table):
**7207 and 7309 FULLY GREEN (15/15 PASS, 0 FAIL); 7101: 14 PASS / 1
FAIL.** Probe fixes from the owners' tracing applied: fires-once row
matching (M6), progress-OR-completion over served years (M6), zero-leg
quiet years assert delta==0 (M6), holiday bound 30 (M7 — passes on
7101 now), and the licence step retakes theory on a "learner first"
gate instead of failing the step.

## PASS (all seeds)
Move abroad (visa gate -> one m7:move leg == advertised -> job closed
-> undo/replay byte-identical with the command re-dispatched); pet
lifecycle end-to-end (adopt leg == advertised, lifespan drawn once,
one care leg per year, death in band with `deceased` projected,
adopt-again legal); licence gate + theory leg == advertised + attempts
cap; holiday tile (one leg == advertised, no trip state); nightlife
adult leg (zero-cover posts no leg); the standing $0 no-hard-lock
sweep (8 pendings/seed, all resolved via free options); conservation
(quiet-year identity + undo replay); migration; UI 390+320.

## FAIL (A, seed 7101 only — persists after C's pricing fix)
practical_full: theory PASSED (retake refuses "you have already passed
the theory") yet the practical attempt refuses "you must hold a
learner licence first" — the theory pass is not visible to the
practical stage gate on this seed's state. Deterministic across runs;
7207/7309 complete the full arc, so it is seed-dependent engine state
(not the dialect, not pricing). Exact contradiction quoted in
journeys.json. A to inspect the stage record for this seed's life.

## PENDING
None on M7.
