# M11 agent completion check

Verdict: **changes requested — #3, #5 and #6 remain open in the current working tree.**

Checked after the user reported the Kimi agents done. Read the current A/B/C round-1 reports, status entries, D's seed evidence, and relevant implementation/harness changes. No newer C fix report is present: `kimi-c-fix-r1.md` explicitly defers #5/#6. Completion of this round does not close those findings.

| Original finding | Current verdict |
| --- | --- |
| #1 careers integration/resignation | Closed; current public-command regression passes. |
| #2 reachable advancement | Closed; current public-command regression passes. |
| #3 minor busking cap/parity | Partial; payout capped, exhaustion specs/event choices still enabled. |
| #4 scandal duration | Closed; independent zero/four-post yearly probes pass again. |
| #5 exhausted posting specs | Open; reproduced through public commands. |
| #6 event gig eligibility | Open; reproduced through public decision resolution. |
| #7 Occupation controls | Closed on previously documented source/DOM evidence; 45 DOM checks pass again. Independent browser/visual verification remains limited as noted in the round-1 re-review. |

## Remaining findings

**#3 — C integration still missing.** Repeated 50 public busking commands at age 13, starting with $1,000: cash ends at $1,500, and gigs played reaches 50. Shared eligibility correctly returns false at zero remaining budget, but `busk_corner` remains advertised enabled with no reason. An exhausted real busking event also advertises play enabled; selecting it through public `resolve_decision` succeeds for $0 and increases gigs to 51. The money exploit is fixed; the original exhaustion-parity requirement remains unsatisfied. C needs to consume/reconcile A's shared query in specs, event choices and command policy.

**#5 — C post specs still ignore cadence.** Opened Chatterbox through public `open_account`, posted `quiet_update` four times through public `post`, then read the public state. All five Chatterbox post specs remain enabled with null reasons. A fifth public post refuses with `not_allowed: you've posted enough this year — audiences need space`. This is the original advertised/enforced mismatch, unchanged.

**#6 — C event choices still omit gig eligibility.** Served the actual `m11_mus_showcase` with 1,000 followers, reputation 60 and insufficient instrument skill. `play_straight` is enabled with no reason. Saved that pending decision and immediately selected it through public `resolve_decision`: `not_allowed: your playing isn't ready for that gig yet`. A's query exists but has not been wired into this serve-time gate.

## D evidence and limits

D's `journeys.seed8309.md` records the same #5/#6 failures. Its other failures cannot all be treated as new product defects: the scandal failure is an import AttributeError, while current harness source now imports `start_scandal` directly and independent scandal probes pass. Its Occupation failure conflicts with passing DOM checks and B's real-browser evidence; it needs a fresh, diagnosed browser run. The status references `docs/collab/M11/kimi-d-r1.md`, but that report was absent when checked. Do not treat these saved journey results as a clean final sign-off.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m11_fame tests.test_rules_fame_actions tests.test_careers tests.test_fame_content` — **64 passed**.
- `node tests/web_v2_fame_dom.mjs` — **45 checks passed**.
- `/tmp/m11_remaining_check.py` — reproduced #5 and #6 through public commands; fixtures only establish prerequisites/pending event.
- `/tmp/m11_rereview_r1.py` — reconfirmed #3 residual mismatch and correct scandal fade at age 28 after starting at 25, with either zero or four posts/year.
- `git diff --check` — passed.

Only this completion-check report was added. No implementation changes or commits.
