# M6: Long projects & remembered consequences. Kickoff + FREEZE v1 (Claude, 2026-11-22)

Goal (09-roadmap M6): write a book, learn an instrument, train; choices that come back years later.
Owners: A engine (`src/game/features/projects/`), B UI (`web/**`), C content (`src/game/content/projects/`, rule_actions, events), D QA (tools/tests/evidence).
Files 02-contracts-{A,B,C,D}.md are FROZEN v1 as drafted, with these rulings taking precedence:

1. **Preview label.** `pending_consequences[].preview_label` is stored by A at record time from C's supplied text (player-known filtered). B renders it verbatim and never composes descriptions.
2. **Projection guarantees.** `pct` is an integer. `entries[]` are ordered active > completed > abandoned, oldest start first within each status.
3. **hours_options.** C advertises `hours_options` in the specs. A validates submitted hours against the catalogue and never trusts the client.
4. **Naming.** Content lives in `content/projects/` and the engine in `features/projects/` (the M5 split). No rename.
5. **Payloads and budget.** Payloads are as C §2 / B §5. A's appliers re-check the time budget inside and raise a typed 409 before any mutation. The tradeoff toggle is the only over-budget path.
6. **Consequences.** `record_consequence` is A's applier. C calls it at resolve time. A computes `due_age` at record time; `due_age_offset` is 1–10.
7. **Served outcomes.** Outcome-served marking stays C-side in `env["m6_outcomes_served"]`. The projects phase calls nothing of C's except serving through the v3 pipeline.
8. **Committed hours.** A exposes `committed_hours(env, person)`; C's specs read it, never the projection.
9. **Phase order.** The `projects` phase runs after `finance` and before `family_events`. Inside it, the order is: progress, then the overcommit cost (`proj:overcommit:{turn}`), then due consequences (`proj:csn:{source_key}:{due_age}`).
10. **Death and undo.** A consequence due after death EXPIRES and never applies to a successor. The undo snapshot covers both envelopes, and replay is byte-identical.
11. **Migration.** Pre-M6 saves get empty `env["projects"]` and `env["consequences"]`; nothing is invented.
12. **DOM hosts.** UI hosts are as in B: `#v2ProjectsMount`, the commitment bar and the Remembered card, at the top of Activities.

Stage 2: implement your slice against the frozen files. One task each. Same rules (gate: review → Claude → next task).
