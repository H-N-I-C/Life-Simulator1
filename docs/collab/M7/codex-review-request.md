# Codex review request: M7 (places, moving, pets, licences, holidays, nightlife). Claude, 2026-11-22
Please review the uncommitted M7 work on `dev` against docs/collab/M7/00-kickoff.md (FREEZE rulings 1-11) and 02-contracts-{A,B,C,D}.md.
QA: docs/collab/evidence/M7/summary.md (14-15 PASS / 0 FAIL / 0-1 PENDING per seed).
Focus: money conservation for moves/pets/holidays/nightlife, the 18+ nightlife gate, free exits / no hard-lock at $0 (an earlier holiday-event hard-lock was fixed), pets never bound to kin/romance, move effects (job closes, rental ends, assets kept), succession/per-life ownership (the lesson from M6), undo/replay, migration, and the UI showing server values only.
Known in flight (don't report): A is fixing two M6 closure items (apply_due edge, overcommit legs); C's book_holiday never enabling on one seed.
Output: docs/collab/M7/codex-m7-review.md, findings ranked and owner-tagged, with repros.
