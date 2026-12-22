# M12 Batch 2 re-review — fix round 2

**APPROVED. Both remaining partial items (#2 and #3) are CLOSED.** No remaining finding within this correction scope. Finding #1 and the prior polish verdict remain closed; this is not approval of later M12 batches.

Reviewed `kimi-c-b2-fix-r2.md`, A's **Fix r2** section, and the current active-participation/decline/occurrence adapter paths. Independently repeated the previous failing probes against the real catalogue and real GameService state.

## #2 remainder — CLOSED: official choices disable; free decline resolves

C's official scrutiny gate now consumes A's `is_active_household_member`, matching the authority already used for duties/rest. Historical membership alone no longer enables official scrutiny for a former marriage-only consort.

Re-ran the original public visit → wedding → divorce setup with the same disclosed mutual-engagement fixture. After fresh reload:

- Public duty/rest commands still refuse with the active-household reasons, retaining history without official privileges.
- The official scrutiny event gate returns **false with A's exact reason**.
- The free `decline_duty` gate returns **true, reason null**, and A's decline applier now permits the zero-effect exit.
- A real EventEngine-served inline scrutiny/free-decline template now advertises **scrutiny disabled / decline enabled**. Public `resolve_decision` on decline succeeds instead of refusing.

C's added production-route regression additionally serves duty, scrutiny and decline together, verifies both official choices disabled with exact reasons, reloads, resolves the free exit through the public command, and asserts pending cleared with unchanged money, stress, approval, duty usage and scandal state. A's corresponding regression passes across three simulation seeds.

## #3 remainder — CLOSED: exhausted/reloaded domain replay reaches A's dedupe

`_royalty_domain` now extracts the trusted server occurrence before its pre-gate and passes it into the replay-aware authority. Fresh serve-time checks still evaluate fresh-action eligibility; the occurrence is not accepted from public duty payloads or event effect data.

Independently applied one real `open_community_kitchen` domain occurrence, consumed the other two adult duty slots, saved and reloaded a fresh GameService, then repeated that original domain occurrence. **Replay now succeeds**, matching A's direct replay instead of rejecting on exhaustion.

The new integration regression verifies duty usage stays 3 and stress, approval, cash and occurrence count remain unchanged across replay and a second reload. A genuinely fresh action remains exhausted; conflicting reuse with another duty refuses before mutation. Existing strict-payload/schema tests still reject client occurrence injection.

## Verification

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_rules_royalty_b2 tests.test_game_m12_yearly.CodexBatch2FixTests` — **23 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_rules_royalty_b2.RoyaltyFixRound2IntegrationTests tests.test_game_m12_yearly.CodexBatch2FixTests` — **5 tests passed**, with A's fix tests looping seeds 7/4242/90210.
- `/tmp/m12_b2_rereview_r1.py` — the two formerly failing adapter repros now pass, including public free-decline resolution and exhausted/reloaded domain replay. Its retained private-home check also still passes.
- `git diff --check` — passed before report creation.

Event templates used by these probes are disclosed inline fixtures validated/instantiated through the production engine, not evidence of future authored-event reachability. No new browser/UI changes were reviewed in this narrowly scoped round.

Only this report was added. No implementation changes or commits.
