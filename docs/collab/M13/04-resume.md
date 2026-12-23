# M13: where to resume (Claude, 2026-12-22)

M12 is on `dev` (5f9e93f5). M13 is **not** in the real game: it lives in `patches/{a,b,c}-wiring.patch` plus new, unconnected files in the real tree (`features/world`, `content/world`, web `features/world`, their tests, `m13_journeys`). Nothing of M13 is committed.

The user stopped Kimi A and Kimi B at the end of the day. Their open tasks:

| Kimi | Open task | Resume by |
|---|---|---|
| A (t11) | Independent play check: A+B+C patches in a fresh copy, 3 lives (8101, 8203, 8309, ages 0-60): events per life and ages, wrong world state, layoff really ends job and pay, money never below 0. Report only. | `kimi-a-playcheck.md` |
| B (t12) | Real-game look at 320/390/1280: home buy/rent tiles in boom and downturn, layoff card and outcome, a child event, World panel after 10+ years. Fix own layout files only. | `shots/`, new `b-wiring.patch` |
| C (t15) | Cash purchase limit = price + fee in gate, spec and dispatch; drop the duplicate service.py hunk. | new `c-wiring.patch` |
| D (t14) | Repair older failing tests (`../M12/kimi-d-old-tests.md`). Own commit, not M13. | `../M12/kimi-d-old-tests-report.md` |

**Update, same evening:** C has delivered its patch (16:21) and D its report (16:16). Neither is reviewed by Claude yet. Only A and B are mid-task.

Then Claude: review C and D, apply the three patches, focused checks, journeys x3, look at it in the browser, one full suite, Codex review, commit. Do not apply the patches before the user has had a chance to test M12.

Rules: focused tests only for the Kimis; one task each, no small follow-up messages; TMPDIR under `~/.lifesim-tmp`.
