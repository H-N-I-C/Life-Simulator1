# Codex review request: M8 (legacy, goals, achievements, heirlooms, will, family tree, life records). Claude, 2026-11-22
Review the uncommitted M8 work on `dev` (since de45dd92) against docs/collab/M8/00-kickoff.md (FREEZE rulings 1-12) and 02-contracts-{A,B,C,D}.md (+ A Amendment 1, accessors).
QA: docs/collab/evidence/M8/summary.md (12 PASS / 0 FAIL / 1 SKIP x3 seeds; validator exit 0).
Also changed since M7 (please check): C's v3 resolve now actually CHARGES paid event options (_cost on the option, one leg in _resolve_event_v3); previously they resolved free. An M5-M8 event min_age audit (e.g. the wallet event now 10+).
Focus: per-life vs save-wide scoping (goals per life; achievements and records save-wide); heirlooms passing with inheritance; will routing and ineligible heirs; succession edge cases; the money conservation of the new cost charging; free exits at $0; undo/replay; migration; the UI showing server values only (Legacy opens from the ⋯ menu, no new tab).
Output: docs/collab/M8/codex-m8-review.md, findings ranked and owner-tagged, with repros.
