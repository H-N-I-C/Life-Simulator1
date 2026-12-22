# M12 Batch 2 re-review — fix round 1

**CHANGES REQUESTED. #1 CLOSED; #2 and #3 partially fixed, with adapter integration remaining.** The copy/UI polish keeps eligibility and effect authority on the server.

Read A/C's fix reports, C's Copy polish section and B's polish report. Re-ran the original correction paths against C's real catalogues and checked the changed authority/applier/adapters. No implementation changes were made by this reviewer.

## #1 — CLOSED: private property remains usable alongside crown estates

Independently created the same seed-7 royal adult fixture, advanced a real public year and drained decisions to materialize two actual catalogue crown estates. Public state now offers private `rural_cottage` purchase, with no crown `sell_home` or `rent_out_home` offers. Public buy then sell succeeds for the private home despite crown records appearing first in storage; both crown estates remain intact. C's passing regression also pins crown rental refusal and correct private-owner selection. A's defensive office-held guards remain in place.

## #2 — PARTIAL: duty/rest privileges fixed; changed active-membership rule is not integrated into event gates/free decline

The original exploit is fixed: after public marriage/divorce and fresh-service reload, a marriage-only former consort's duty/rest specs disable with the shared reasons and both public commands refuse `not_allowed`. The three-seed regression also covers royal-born participation surviving divorce, history retention and legitimate remarriage restoring eligibility.

**Remaining P2 — Owner C, with A coordinating the free-decline policy.** A now requires `is_active_household_member` for `decline_duty` and official scrutiny start. C's `royalty_op_eligibility` still checks only historical `membership(...) is not None` for those two operations. It advertises both enabled for a former consort, then A refuses them on resolution. The free decline is affected as well as the unavailable official action.

**Independent repro:** use the original public visit → wedding → divorce setup, retaining only the historical membership. `royalty_op_eligibility(..., {op: "decline_duty"})` and `scrutiny_start` each return **true, reason null**; `_royalty_domain` then refuses each with the inactive-household reason. To verify the actual decision boundary, built a disclosed inline v3 template containing scrutiny start and free decline, validated/served it through the real EventEngine, stored the pending and selected decline through public `resolve_decision`. Both choices were served **enabled with no reason**, but the free decline refused **`not_allowed: only active royal household members perform royal duties`**. The pending remains unresolved.

**Required:** make serve/resolve gates agree with A's active-participation authority for official actions, and retain a usable free exit when participation is no longer active. Align the decline policy between A and C; do not merely make every alternative unavailable. Add a real event serve/public-resolve former-consort regression. This is a regression in the #2 fix's shared-membership integration, not a request to restore former-consort duty privileges.

## #3 — PARTIAL: A deduplicates correctly; C rejects completed replay after exhaustion

The original duplicate-effect bug is fixed at A's applier. An immediate duplicate preserves approval/stress/budget and returns the stored result. Fresh-service replay after two further duties also returns the original `{budget_used: 1, budget_remaining: 2}` without modifying the now-exhausted state. Conflicting reuse is rejected. The new tests cover these cases against real duty rows.

**Remaining P2 — Owner C.** `_royalty_domain` calls `royalty_op_eligibility` without the supplied server occurrence, so it evaluates the fresh-action budget gate before A can return a completed occurrence. A explicitly flagged this handoff in its fix report; it remains unfixed in the reviewed tree.

**Independent domain-boundary repro:** apply `open_community_kitchen` through `_royalty_domain(..., occurrence_id="same-server-event")`, then consume the other two duty slots and reload. A's direct replay succeeds unchanged, but replay through `_royalty_domain` refuses **`not_allowed: you have completed your royal duties for this year; next year brings a fresh budget`**. The existing domain duplicate test runs only while budget remains, so it misses this case.

**Required:** propagate the trusted server occurrence to the replay-aware authority before the domain pre-gate, or use an equivalent completed-occurrence path. Keep occurrence keys out of public client payloads and continue refusing genuinely new actions after exhaustion. Add the exhausted/reloaded domain replay test, not only a direct-applier test. No new duplicate state mutation was observed; the remaining defect is replay rejection at the integration boundary.

## Polish sanity check — passed

- C projects numeric approval/stress fields and signed `effects` strings from the actual duty catalogue. Descriptions remain authored text. Age-cohort visibility is selected server-side; emitted specs still consume A's eligibility, and direct command age checks remain server-side.
- B passes through `effects` and renders the supplied labels verbatim, with server cost/limit fallbacks. `dutyEffectChips` does not parse prose, calculate deltas or enable actions. Confirmation still sends only the frozen duty/rest payloads.
- Finances render A's amounts/use lines with shared explanatory copy once; no estate controls or client valuation math. Royal header subtitle selects A's projected title/kingdom label; it does not infer title eligibility.
- Royalty DOM **60 checks** and shell DOM suite pass. Expected shell mock-network portrait fallback messages are not browser errors. B's phone-browser evidence remains supplied evidence; this pass did not independently repeat Chromium.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_yearly tests.test_rules_royalty_b2 tests.test_game_m12_royalty tests.test_rules_royalty_b1 tests.test_game_phase_resume tests.test_game_v2_undo` — **68 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_game_m12_yearly.CodexBatch2FixTests tests.test_rules_royalty_b2` — **20 tests passed**, with A's fix tests looping three simulation seeds.
- `node tests/web_v2_royalty_dom.mjs` — **60 checks passed**; `node tests/web_v2_shell_dom.mjs` — passed.
- `/tmp/m12_b2_rereview_r1.py` — independent property, former-consort command/event, immediate duty replay and exhausted/reloaded domain replay checks. Fixtures establish age/cash/mutual engagement or supply an inline event template; they do not inject a completed result.
- `git diff --check` — passed before report creation.

Only this report was added. No implementation edits or commits.
