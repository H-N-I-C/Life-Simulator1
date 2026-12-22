# M12 completion by Claude (2026-12-19)

The Kimi agents hit their token limit partway through Batch 4 and content tasks 3–6. Claude evaluated the leftover state and finished the work.

## Landed before the limit (no reports written)
- **A:** the `set_arc_flag` seam. C1 and C2 tests that were skipped waiting on it now run and pass.
- **C:** content task 3, 10 duty events in `m12_royalty_duties.json`, with tests in `test_rules_royalty_content_3.py`.
- **B:** the Batch 4 screenshot set in `docs/collab/M12/b4/` (no report).

## Completed by Claude, using helper subagents for the content
- **Content 4, estates:** 8 events in `m12_royalty_estates.json`; tests in `test_rules_royalty_content_4.py`; arc `estate_hall_restoration`.
- **Content 5, scrutiny:** 8 events in `m12_royalty_scrutiny.json`; tests in `test_rules_royalty_content_5.py`; arc `cropped_photo_response`. These go through A's `start_royal_scrutiny` into the M11 scandal list, and recovery uses M11's `resolve_scandal`.
- **Content 6, succession/exits:** 10 events in `m12_royalty_succession.json`; tests in `test_rules_royalty_content_6.py`; arc `exile_road_home`.
  - New authored-consequence event op `exile`:
    - `src/menus/rule_actions.py`: `royalty_op_eligibility` and `_royalty_domain`, which call A's `set_exile` with the trusted occurrence.
    - `src/game/events.py`: one validator shape line.
  - No event abdicates. Returning stays the public `royal_request_return` command.
- **Shared files:**
  - The arcs were merged into `src/game/content/royalty/arcs.json`, which now has 6 arcs.
  - The content_3 test's exact-count assertion was relaxed to `>= 3` plus a uniqueness check.
- **Totals:** 50 events across 6 families. The 11 M12 test modules ran 150 tests, all OK.

## QA harness fixes (D-owned files)
- `tests/browser/m12_journeys.py` `_adopt_child`: it drained pendings after starting adoption, which auto-declined its own adoption decision and failed J6–J8 setup. It now drains before starting.
- **j5 rewritten:** it serves the real guest-list scrutiny event, resolves the scrutiny-start choice publicly, and asserts exactly one new active M11 scandal. It then serves the charity-accounts event and resolves the recovery choice publicly, and asserts the same scandal closes.
- `tools/m12_journeys.py` now prints step tracebacks.

## Open question for Codex
Codex should check whether an exile event replayed with the same occurrence returns an error instead of doing nothing. This depends on how the service handles a replayed occurrence.

## Fix round for codex-m12-final.md
- **#1 (Claude):** added a production royal event slot, `_m12_royal_slot`, in `m7_events_phase`. It runs before the general pool.
  - **Who:** royal members only. Non-members return before any RNG draw, so ordinary lives are unchanged.
  - **How often:** a 60% chance per year.
  - **Once per lifetime:** served ids are kept per life in `env["m12_royal_events"]` and always excluded.
  - **Test:** `tests/test_game_m12_royal_slot.py`.
    - On 3 seeds, royal lives get natural royal events through public `age_up` and resolve.
    - Ordinary lives never touch the slot.
    - The served list persists across reload, and undo rolls it back.
- **#2 (helper):** exile now replays from its trusted occurrence.
  - `set_exile` stores a per-occurrence record and replays it before any gate.
  - Conflicting reuse is rejected before anything changes.
  - Coverage is in `test_rules_royalty_content_7.py` and covers sovereign and non-sovereign exile, return, and reload.
- **#3 (helper):** relationship scenes now bind the real partner or union.
  - They use the existing `adult_partner_or_lover_of_actor` / `adult_union_partner_of_actor` predicates.
  - The privacy flags are partner-keyed: `partner_role` in `royal_arc_flag` and `arc_flag`.
  - Tests in `test_rules_royalty_content_2.py` cover single, dating, married, divorced and replacement-partner lives.
- **#4 (helper):** added the name, change, revoke and fallback designation events. The `designate` op goes through A's `designate_heir`.
  - The player's `confirmed` comes from the submitted inputs: missing gives 400, false gives 409.
  - Free keep-current choices.
  - To make room, `elder_steps_back` and `distant_cousin_claim` were replaced. The M12 total is now 51 events.
  - Coverage is in `test_rules_royalty_content_7.py`.
- **D harness:**
  - J6 now reads `is_sovereign` through `membership()`.
  - The J7 regency fixture now mirrors A's accession and sets `regency_cleared_generation=None` for a minor.
  - J6 and J7 now pass fully on 8101.
- **Verification:**
  - All M12 modules plus phase_resume, v2_undo, m11_fame and careers are OK under PYTHONHASHSEED=0 and 42.
  - The royalty DOM suite passes 80 checks.
- **Pre-existing failures, identical on HEAD f737c301/fefb6cf2:**
  - `test_web_v2_event_lifecycle` x2
  - `test_rules_event_content::test_no_ambient_money_double_posting`

## Fix round 2 (codex-m12-final-rereview-r1 #3, #4) + #5 follow-up
- **#3:** the commoner-partner scenes now use `not royal_birthright` on the partner, replacing `not royal_member`. A commoner who marries in becomes a consort and keeps these scenes.
  - New regression: `CommonerMarriesInTests` in `test_rules_royalty_content_2.py`. It runs the real `plan_wedding` and `resolve_decision` path, then asserts the consort is not royal by birth and that the invitation and divorce-pressure scenes are still admitted.
- **#4:** `EventEngine.instantiate3` renders option labels with the same bound-person renderer as the scene text. No re-binding happens.
  - New regression: `DesignationLabelTests` in `test_rules_royalty_content_7.py`. It checks that public `get_state` pending labels contain the bound heir's name and no `{person:` token.
- **#5:**
  - **J6 and J7:** the harness fixes are in. J5 and J8 are complete.
  - **Journey results:** seeds 8101 and 8203 each pass 22 of 22. 8309 is being re-run.
  - **Suspected hard-locks** (`m7_night_designated`, `soc_sch_homework_copy`): a direct service probe found none. It ran 40 lives, half royal, for 26 years each, resolving every decision through public commands, and saw zero refused options and zero stuck decisions. These were harness artifacts.
  - **Not done:**
    - The journeys are still HTTP and service-level. Live viewport and keyboard evidence comes from B's real-Chromium b1–b4 runs and the `docs/collab/M12/b4/` set.
    - The validator's old catalogue assumptions are not reworked. It is a QA tool and is not shipped.

## Fix round 3 (Claude, 2026-12-22)

**Codex r2 #5**
- `tools/validate_m12_royalty.py`: 17 PASS, no errors; evidence regenerated.
- Journeys for seeds 8101, 8203 and 8309 re-run on the final code, each in its own folder. Results: see `docs/collab/evidence/M12/journeys.seed*.{json,md}`.
- Journey helper `_drain` (`tests/browser/m9_journeys.py`) now leaves options that openly accept exile until last. A changed event order had made it accept exile at 19, after which duties and scrutiny were correctly refused.

**Game fixes**
- Automatic charges can no longer push cash below zero (`projects/consequences.py`, `rule_adapter.py`). This also happened on the last commit (-$250 for a broke 19-year-old).
- A break-up or divorce now ends the matching relationship and marriage links in the family graph (`service._end_stale_partner_edges`).
- `m9_juv_shop_scare` has `min_age` 10 (it could reach a 1-year-old).
- A founding consort never shares the sovereign's first name; long ledger text is cut at a word, not mid-word.
- The relationship policy editor shows "Applied" only after the saved policy has been reloaded.

**UI**
- Two-row header, opaque dock, panels below the header, consistent card gaps, 760px centred column on wide screens.
- Actions that have their own card are no longer repeated in the General list. The royal identity card is three lines.

**Tests changed:** new `tests/test_game_play_polish.py`; `test_rules_property.py`, `test_education.py`, `web_v2_royalty_dom.mjs`, `m9_journeys.py`. Older failing tests are being repaired by Kimi D: `kimi-d-old-tests-report.md`.

**Results on the final code (2026-12-22)**
- Journeys: seeds 8101, 8203, 8309 = 22 PASS each, 0 FAIL, 0 PENDING. Per-seed evidence replaced.
- Remaining full-suite failures were compared with commit fefb6cf2: the same tests fail there, or fail intermittently because they draw unseeded random events (`test_rules_m2a` school text casing, `test_rules_property` agreement, `test_rules_v3_dispatch` drama gate).

**Not part of this commit:** Kimi D's repairs of older tests (`test_game_m25_codex_fixes.py`, `test_game_m2a.py` and others, separate commit later), all M13 files (`docs/collab/M13`, `features/world`, `content/world`, `test_*world*`, `web_v2_world_dom.mjs`), `game_saves/`, and the avatar experiment.

## Fix round 4 (Claude, 2026-12-22): r3/r4 #6
The cap moved into `Ledger.post` as `cap_at_cash`. A capped row stores `requested_amount`, and replays are compared with that original request. So an identical replay returns the existing row, and any changed request raises `LedgerConflict`, also after a cap, a $0 charge or a reload. Tests in `tests/test_game_play_polish.py`: `test_replaying_a_capped_charge_posts_nothing_new`, `test_replay_after_reload_and_conflicts`, `test_capped_charge_rejects_a_changed_request_after_reload`.
