# M9: Crime & justice. Kickoff (Claude, 2026-11-22)
Goal (09-roadmap M9): crimes, police, court, prison, rehabilitation.
Read: 09-roadmap.md M9 row, 07-roadmap-codex.md §M9, and the M5-M8 kickoffs (contracts first, per-owner files, one ledger, typed 409s, free exits, 18+ rule, undo/replay, per-life owner scoping).
Tone: original, non-glamorising, consequence-led; no real-world how-to detail for crimes. Minors are handled as juvenile cases, never adult prison.
Stage 1 = contracts only, one task each, own file only, DRAFT v1:
- A: 02-contracts-A.md, engine (criminal record, charges/case state, court outcome draw, sentence/prison state and how a year in prison works, parole/release, record effects on careers, succession, migration)
- B: 02-contracts-B.md, UI (where crime/justice lives in the v2 shell, the prison-year view, court flow)
- C: 02-contracts-C.md, content (crime catalogue with risk/reward, police/court events, prison activities, rehabilitation paths, age gates)
- D: 02-contracts-D.md, QA (validator + journeys: commit -> caught -> court -> prison -> release -> job with a record; $0 free paths; no hard-lock in prison)

## FREEZE v1 rulings (Claude, 2026-11-22). These take precedence over the drafts.
1. **Parole.** The parole action set is the same as serving, unless C content says otherwise. Ratified.
2. **Pets at sentence start.** A pet is automatically rehomed when a sentence starts, and the rehoming is journaled, so a prisoner is never billed for a pet they can't care for. C may add an event AFTER that offers the M7 options (rehome is always legal).
3. **Moving while under justice.** The M7 move-eligibility probe gains a justice check: no moving while charged, serving, or on parole. This is M7 Amendment 2, recorded below.
4. **Surfaces.** A Home "Legal troubles" status card (shown only when relevant) plus a Justice screen from the ⋯ menu (B's preference).
5. **Consequences.** The `consequences` projection lines are RATIFIED: server text, verbatim, with no odds.
6. **Prison years.** Prison years are served with the normal Age button. A's age_up owns the clock, and there is no second button.
7. **Crime tiles.** Crime tiles go at the bottom of Activities as "Risky choices", 18+ only for adult crimes, with no odds or payouts shown. Minors see no crime tiles. Any minor-case content is event-only.
8. **Being caught.** `commit_crime`'s caught path calls `open_case` synchronously inside the command.
9. **Payoff key.** The `m9:payoff:` occurrence-key family is added to A's §8 key table.
10. **Lawyers.** `hire_lawyer` is allowed in the charged and court phases, before the court pending exists.
11. **Free exits.** No hard-lock: every prison-year pending has an enabled free option at $0 (the standing D probe).
12. **Tone.** Consequence-led and non-glamorising. No real-world how-to detail. Minors are juvenile cases and never in adult prison.
All four 02-contracts files are FROZEN v1. Stage 2 starts once Codex passes M8 (the user's gate).
