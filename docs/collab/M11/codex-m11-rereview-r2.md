# M11 re-review — fix round 2

**M11 APPROVED.**

Reviewed the current uncommitted working tree against `kimi-a-fix-r2.md`, `kimi-c-fix-r2.md` and `kimi-b-verify-r2.md`. Original findings #3, #5 and #6 are now closed. Findings #1, #2, #4 and #7 retain their previous closed verdicts; the relevant regression suites still pass. B's additional decision-modal fix is also verified.

## #3 remainder — CLOSED

The implementation now follows the ruling: exhausted minor busking is unavailable, with no unpaid practice. The authority, spec, event choice and public command agree.

Independently repeated 50 distinct public `play_gig {gig_id: "busk_corner"}` attempts at age 13, starting with $1,000. Cash stopped at exactly **$1,500**; **20 subsequent attempts refused** with typed `not_allowed`. Refused attempts left revision, cash, gig count and ledger unchanged. The public busking spec was disabled with the shared exhaustion reason.

Served the real `m11_mus_busking_day` at exhaustion: play was disabled with that same reason, while `walk_past` stayed enabled. Attempting play through public `resolve_decision` refused; selecting walk-away through public `resolve_decision` succeeded without changing cash. A's three-seed regression additionally covers the final partial payout, unique positive ledger legs, no gig increment on refusal, and next-year budget renewal.

## #5 — CLOSED

Re-ran the original public-command repro: open Chatterbox, post four times, inspect public state, attempt a fifth post. All **five** Chatterbox post specs now have `enabled: false` and the exact dispatch refusal reason: `you've posted enough this year — audiences need space`. The fifth command refuses typed `not_allowed`.

C's regression also passes through a real `age_up` and public pending-decision drain, verifying that the next year restores enabled specs with null reasons. Specs read the same year/platform counter and cap as the posting authority.

## #6 — CLOSED

Re-ran the original showcase fixture with sufficient followers/reputation and insufficient instrument skill. The real EventEngine now serves `play_straight` **disabled with the skill reason**; an attempted public resolution refuses typed `not_allowed`. C's passing regression checks both showcase and open-mic skill gating and preserves their free alternatives.

Independently tested stale eligibility through the public command path: served showcase play enabled at instrument 70, reduced instrument to 0 in the saved fixture, and dispatched public `resolve_decision`. It refused with `not_allowed: your playing isn't ready for that gig yet`. Resolve-time eligibility is rechecked rather than trusting stored enabled state.

## B decision modal / Fame overlay — VERIFIED

Source review confirms `openDecisionModal()` closes the full-screen panels and the asynchronous history-restoration branch closes them again when a decision is pending. This addresses both opening order and restoration races without changing person-overlay layering.

Independently launched real Chromium against a temporary production HTTP server and GameService save. At **390×568 and 320×568**, opened Fame through the UI, installed an actual EventEngine rumour pending fixture, and reloaded with Fame in navigation history. At both widths:

- Fame was hidden and the pending modal was visible.
- `document.elementFromPoint` at the option centre returned an element inside the modal.
- Clicking an enabled option through the browser resolved the authoritative pending decision through production HTTP/commands.
- No browser console errors were recorded.

The nine real-browser Back-navigation tests also pass. B's cosmetic feed/header/copy notes remain nonblocking polish; they do not reopen the reviewed findings.

## Verification

- Backend run: `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m11_fame tests.test_rules_fame_actions tests.test_careers tests.test_fame_content tests.test_rules_v3_loader tests.test_rules_event_loader tests.test_web_v2_back`. **97 backend tests completed without test failures**; the Back suite's class setup was initially blocked by sandbox socket permissions. Re-ran that browser suite with approved local-server permissions: **9 tests passed**. Socket ResourceWarnings from the browser harness did not fail tests.
- `node tests/web_v2_fame_dom.mjs` — **45 checks passed**.
- `node tests/web_v2_shell_dom.mjs` — passed; expected mock-network portrait fallback messages were printed.
- `node --check web/static/game.js` and `git diff --check` — passed.
- Independent probes: `/tmp/m11_remaining_check.py` (posting/showcase parity), `/tmp/m11_r2_probe.py` (public exhausted busking, free walk-away and stale showcase resolution), `/tmp/m11_r2_browser.py` (modal restoration/hit-testing/click resolution at both widths).

Approval covers the seven original M11 findings and the additional round-2 overlay fix. This is a targeted correction re-review, not a new full-repository audit. Only this report was added by this reviewer; implementation files were left untouched and no commit was made.
