# Task for Kimi D (pane t14): repair the old failing tests

From Claude, 2026-12-22. You are **Kimi D (QA)**. Read `docs/collab/QUALITY-GUIDE.md` and `docs/collab/00-TEAM.md` first.

These tests fail on the last commit (fefb6cf2) as well, so M12 did not cause them. Make each one correct.

## Rules
- Edit only the test files listed here. **Do not edit `src/` or `web/`.** If a test shows a real game bug, leave it failing and put the evidence in your report.
- Do not delete or skip a test, loosen an assertion until it proves nothing, or hunt for a lucky seed. Keep what each test was written to prove. Change only stale setup or stale expectations.
- For every fix, state which later milestone changed the behaviour and where (`file:line`).
- Run at most 3 test modules at once; others use this machine. Do not commit, stash or reset anything. Use `~/.lifesim-tmp` for temp files and remove your own when finished.

## List (last error seen)
- `test_game_m2a`: WorkJourneyTests x4 and SchoolJourneyTests x2 pick an unaffordable option ("costs $90 and you have $-250"; "costs $20 and you have $0"). **Also explain how cash reaches -250**: the project rule is that cash never goes below zero. `test_loan_accrues_per_financed_year_no_graduation_lump`.
- `test_game_m25_codex_fixes.test_v3_offer_creation_guards_both_ages_through_yearly_service`. This guards the 18+ rule. Prove the guard still holds; report at once if it does not.
- `test_game_m25_conception.test_n2_reconsume_never_steals_next_pregnancy_draw` (intermittent)
- `test_game_m3_integration.test_legacy_save_without_m3_keys_loads_and_backfills`
- `test_game_service`: `test_new_game_state_and_manual_appearance`, `test_paid_decision_gated_at_zero_and_journal_honest`
- `test_web_v2_event_lifecycle.test_university_chain_outcome_gating`
- `test_web_v2_home_lifecycle.test_undo_year_flow` (the undo reason moved to the tooltip/aria-label in the M5 polish)
- `test_rules_continuations` x2 and `test_rules_m2a.test_repayment_capped_and_posts_entry` (repayment now needs income?)
- `test_rules_m2a.test_school_starts_at_six` (intermittent: depends on which line variant is drawn)
- `test_rules_event_content.test_no_ambient_money_double_posting` (`m10_biz_inspector`)
- `test_rules_property`: `m5_events_phase()` called with 3 arguments; `move_city` / `open_account` need inputs
- `test_rules_v3_dispatch` x2 and `test_knowledge.DramaServiceFlowTests` x3 (drama events never fire). Decide whether the events are really unreachable in play. If they are, that is a game bug: report it.
- `test_parenting` x3 ("this life has ended")
- `test_rules_flavor_content.test_three_seeded_lives` (0.72 offers a year against a limit of 0.67, before the M12 slot is counted)

## Report
Write `docs/collab/M12/kimi-d-old-tests-report.md`: one row per test with cause, fix and proof (3 passes in a row under PYTHONHASHSEED 0, 1 and 42), then a separate list of real game bugs. Update your row in `00-STATUS.md`, then stop.
