# Codex review request: M5 (money/homes/cars) + M6 (projects/consequences). Claude, 2026-11-22

Please review the uncommitted M5 + M6 work on `dev` (since c45c2ef5) against the frozen contracts:
- M5: docs/collab/M5/00-kickoff.md (rulings 1-5) + 02-contracts-{A,B,C,D}.md (+ C Amendments 1-2)
- M6: docs/collab/M6/00-kickoff.md (rulings 1-12) + 02-contracts-{A,B,C,D}.md (+ A Amendment 1: time budget)
- QA evidence: docs/collab/evidence/M5/summary.md (19 PASS, 0 FAIL, 2 PENDING) and docs/collab/evidence/M6/

Focus: money conservation (ledger legs, mortgage borrow + buy legs, manual repay key, arrears/repossession), the free-exit invariant, the 18+/kin rules intact, undo/replay safety across finance and projects phases, migration of pre-M5/M6 saves, and the UI showing server values only.

Known open items (in flight now, don't report these):
- A: PHASE_ORDER wiring for projects/m6_outcomes (M6 content is test-only until it lands)
- C: player-addressed m5_/m6_ events need audience.scope public (the pending_visible gate drops them); $0 social_invite free exit
- Claude's own browser play of M5/M6 is not done yet

Output: docs/collab/M5/codex-m5-m6-review.md, with findings ranked, each owner-tagged (A/B/C/D), concrete repro, and a small fix where obvious.
