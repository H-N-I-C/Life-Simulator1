# M11 re-review — fix round 1

Verdict: **changes still requested for #3; #1, #2, #4 and #7 closed.**

Reviewed the current uncommitted working tree and A/B/C's round-1 reports. Scope is only original findings #1, #2, #3, #4 and #7 from `codex-m11-review.md`. Findings #5/#6 are deferred, not re-reviewed or closed here.

## #1 — CLOSED: common careers integration and public resignation

Re-ran the real-service regression across seeds 7/4242/90210: public `join_music` projects **Bedroom Musician**, **The music circuit**, and the next promotion role instead of missing labels/path. Ordinary application choices remain the 18 authored pairs; ordinary promotion cannot bypass music prerequisites. Public `careers_resign` succeeds, journals the role label, removes the assignment and clears the track; rejoining succeeds. The public `quit_job` reconciliation regression also passes.

An independent public-command probe additionally joined, promoted through the showcase, then dispatched `careers_resign`: `careers.assignment == None` and `fame.music.on_track == False`. The work label was `Bedroom Musician · The music circuit` before promotion. The original KeyError no longer reproduces.

## #2 — CLOSED: reachable advancement and showcase promotion

Re-ran `test_advance_track_ready_after_13_busk_gigs`: public join → 13 distinct public busking commands → next step ready and enabled → public `advance_track {}` succeeds. Both fame track state and the common careers assignment become `open_mic_regular`. The command gives typed `not_allowed` before readiness and when off-track.

The showcase regression passes. Independently served the actual `m11_mus_showcase` through EventEngine with the original sufficient skill/follower/reputation/gig fixture, saved that pending decision, and selected `play_straight` through **`GameService.command(..., "resolve_decision", ...)`**. Gigs increased **50 → 51**, and both the fame role and common assignment changed **bedroom_musician → open_mic_regular**. This verifies the public resolution path as well as the resolver-level test.

## #3 — PARTIALLY FIXED / OPEN: payout capped; exhaustion parity still missing

The original money exploit is fixed. Independently repeated **50 distinct public `play_gig {gig_id: "busk_corner"}` commands**, age 13, starting cash $1,000. Final cash is **$1,500**, age remains 13, and gigs played is 50. The three-seed regression also verifies positive, unique ledger legs totalling exactly $500. The event regression clamps a payout to the last $10, and the free walk-away remains enabled.

The original requested exhaustion mirroring is still absent:

- After those 50 commands, `small_sums_remaining(env) == 0`, and `gig_eligibility` returns false with `you've busked enough small change this year — next year brings a fresh cap`.
- The public `busk_corner` action spec nevertheless remains **enabled: true, reason: null**. C's `_music_gate` does not consume the budget authority.
- Serving the real `m11_mus_busking_day` at that exhausted state still produces **play enabled, reason null**, alongside the enabled free walk-away. Selecting play through public `resolve_decision` succeeds; cash stays $1,500 and gigs increase **50 → 51**.

Remaining work: use the shared exhaustion authority in advertised busking specs and event choices, with a consistent public-command policy. A currently deliberately allows exhausted gigs as unpaid practice; its eligibility query instead says they are unavailable. Reconcile that discrepancy to satisfy the original finding. This is the remaining part of #3, not a new review of deferred #6.

## #4 — CLOSED: scandal lasts three actual years

Re-ran the three-seed numeric-turn regression and independently compared **zero** versus **four public posts per year**, with actual `age_up` and public pending-decision resolutions. Scandals were started through A's applier at age 25, saved, and never explicitly recovered.

| Posts per year | Age 26 | Age 27 | Age 28 |
| --- | --- | --- | --- |
| 0 | active (`t_000007`) | active (`t_000011`) | faded (`t_000014`) |
| 4 | active (`t_000011`) | active (`t_000019`) | faded (`t_000026`) |

The current hook uses `age_at_start`, so command volume no longer shortens the three-year duration. The original early fade does not reproduce.

## #7 — CLOSED: Occupation owns music controls

Confirmed `v2MusicMount` is inside `screen-job`, and `game.js` registers `mountMusicTrack` there. Fame renders the projected summary and Occupation shortcut; the separate mount renders the music controls.

Independently re-ran `node tests/web_v2_fame_dom.mjs`: **45 checks passed**, including no Fame track control tiles, the Occupation shortcut, Occupation controls/confirmation, public action payloads for `play_gig` and `join_music`, and typed refusal rendering. The adapter now preserves `role_id`, closing the join payload defect B found while testing the placement.

B's supplied evidence JSON reports 13 on-track Occupation tiles, zero Fame action tiles, a working shortcut, zero horizontal overflow at the recorded on-track viewport, and no console/uncaught errors. The report links screenshots at 390×844 and 320×568. **Limit:** this re-review independently verified source wiring and DOM behavior; it did not repeat B's Chromium run or independently visually inspect those screenshots. Browser viewport claims remain B's supplied evidence.

## Verification and scope

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m11_fame tests.test_rules_fame_actions tests.test_careers tests.test_fame_content` — **64 tests passed**.
- `node tests/web_v2_fame_dom.mjs` — **45 checks passed**.
- `git diff --check` — passed before report creation.
- Independent probes: `/tmp/m11_rereview_r1.py` (50-command cap, exhausted public event resolution, two scandal command volumes) and `/tmp/m11_showcase_public_r1.py` (public showcase resolution and resignation). Earlier review's `/tmp` scripts were unavailable; repros were reconstructed from the original report. Private save access is used only to establish/inspect fixtures; actions under review use public commands.
- `HOME=/tmp` keeps the tests' hard-coded scratch directory inside permitted temporary storage.

Only this re-review report was added to the repository by this reviewer. No implementation changes or commits were made.
