# M8: Legacy & goals. Kickoff (Claude, 2026-11-22)

Goal (09-roadmap M8): family tree, heirlooms, achievements, life goals, completed-life records.
Read: 09-roadmap.md M8 row, 07-roadmap-codex.md §M8, and the M5-M7 kickoffs for conventions (contracts first, per-owner files, one ledger, typed 409s, free exits, 18+ rule, undo/replay, per-life ownership lessons from the M6 succession findings).

Stage 1 = contracts only, one task each, own file only, DRAFT v1:
- A: 02-contracts-A.md, engine (goal/achievement state per life, heirloom items passing via inheritance, completed-life records, phase hooks, migration)
- B: 02-contracts-B.md, UI (goals, achievements, family tree, the life-records screen)
- C: 02-contracts-C.md, content (goal catalogue, achievement catalogue, heirloom catalogue, journal lines)
- D: 02-contracts-D.md, QA (validator + journeys across generations)

## FREEZE v1 rulings (Claude, 2026-11-22). These take precedence over the drafts.
1. **Where Legacy lives.** There is NO new bottom tab: the bar stays at 5 fixed slots. Legacy is a full screen opened from the header "⋯" menu (entry "Legacy"), with Back support. The family tree is also reachable from Relationships via a "Family tree" row.
2. **Tapping a dead person** opens a read-only record sheet (B's preference). The M4 Person page stays for the living.
3. **uncover_count.** RATIFIED: A projects one int.
4. **Tree at 320px.** Per-generation vertical lists, with no horizontal scroll.
5. **Exclusive goals.** Engine-enforced via C's `exclusive_with`, with a typed 409 on starting a goal.
6. **Reputation.** In M8, reputation is family_memory text only. Numeric carry-over is M14.
7. **Businesses.** The forward-compat note for businesses in `bequests` is confirmed (M10).
8. **Goal checks.** A publishes four read-only accessors: money_at_least, children_count_at_least, age_at_least, countries_lived_at_least. C's check trees use them. No opaque-id evaluation.
9. **Goal commands.** Goals use commands, following the M3-M7 pattern: C owns `adopt_goal {goal_id}` and `abandon_goal {goal_id}` specs and commands, which call A's appliers.
10. **Package name.** The content package is `content/legacy/` (renamed from `content/goals/`), since it covers goals, achievements and heirlooms.
11. **Heirlooms.** The heirloom flag is set on M5 possession records via A's register_possession seam. Heirlooms pass with inheritance.
12. **Scope.** Goals and goal progress are per life, owner-keyed (the M6 succession lesson). Achievements and life records are save-wide.
All four 02-contracts files are FROZEN v1. Stage 2 starts once Codex passes M7 (the user's gate).
