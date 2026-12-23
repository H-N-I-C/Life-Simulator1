# M13 independent playcheck (Kimi A, 2026-12-23)

Independent check of C's part (world events), per t7. **Play script,
not a suite** (user rule: focused checks only). Nothing was fixed;
findings only.

## Setup

- Fresh copy of the tree at `$HOME/.lifesim-tmp/t11/tree3`.
- Patches applied: **a-wiring** (clean) then **c-wiring** (clean, on
  top of A — including the shared `service.py`). b-wiring did not apply
  to this fresh copy (its base drifted against B's newer 2a files);
  everything B owns is web-side except the `GET /api/world-start-years`
  route, which this service-level play script does not use. A's unit
  suite (`python3 -m unittest tests.test_game_m13_world`) passes in this
  tree: 40 tests OK.
- Play script: `$HOME/.lifesim-tmp/t11/playcheck.py` (scratch, not in
  the repo). Raw per-year data: `$HOME/.lifesim-tmp/t11/playcheck.json`.
- Three full lives through the real `GameService`: seeds **8101,
  8203, 8309**, age 0 → 60 (all survived to 60).
- Plain-player policy: takes the first job opening it qualifies for
  from age 18 (trains one advertised skill option per year when nothing
  qualifies), resolves every pending with a free option, keeps the job.
  The layoff pending resolved the advertised `take_package` option (it
  is the first, free option — picked by the free-option policy).

## Headline results

| life | m13_world events | correct state? | money floor | employed years |
|------|------------------|----------------|-------------|----------------|
| 8101 | 6 | 6/6 | $0 | 36 |
| 8203 | 6 | 6/6 | $0 | 41 |
| 8309 | 6 | 6/6 | $0 | 17 |

**No money ever went below zero in any life (floor $0 in all three).**
No m13_world event appeared in the wrong world state (state checked at
sampling time — `year_start` may transition the world in the very year
the event is drawn; an earlier read of the pre-year state produced
false alarms, e.g. a layoff drawn the year steady→downturn turned).

## Events per life (age · world state at draw)

**8101**
- 4 · `m13_world_child_boom_toys` (boom)
- 28 · `m13_world_overpriced_home` (boom)
- 32 · `m13_world_landlord_sympathy` (downturn)
- 41 · `m13_world_first_raise` (boom)
- 45 · `m13_world_cheap_listing` (downturn)
- 53 · `m13_world_layoff_notice` (downturn)

**8203**
- 5 · `m13_world_child_layoff_worry` (downturn)
- 25 · `m13_world_recovery_hiring` (recovery)
- 30 · `m13_world_family_worries` (downturn)
- 34 · `m13_world_landlord_sympathy` (downturn)
- 42 · `m13_world_overpriced_home` (boom)
- 57 · `m13_world_first_raise` (boom)

**8309**
- 4 · `m13_world_child_layoff_worry` (downturn)
- 14 · `m13_world_teen_first_job` (recovery)
- 21 · `m13_world_overpriced_home` (boom)
- 27 · `m13_world_rival_offer` (boom)
- 34 · `m13_world_layoff_notice` (downturn)
- 52 · `m13_world_side_hustle` (boom)

All 18 draws matched the `world_state` condition in C's content
(childhood, teen, adult, downturn/recovery/boom coverage all observed).
6 events per life over ~60 years feels right for once-per-lifetime
flavour events; the world cycled plenty (per life: 7–11 downturn years,
9–13 recovery, 13–15 boom).

## Layoff (`m13_world_layoff_notice`, `take_package` → `end_job`)

Fired in two lives (8101 at 53, 8309 at 34).

- **The job ends.** Employed at the start of the layoff year in both
  lives; at the end of the layoff year `employed=False` in both. The
  `end_job` effect ran through the public resolve path (no crash, no
  orphaned assignment observed).
- **Pay from that job stops next year.** Per-year payroll deltas
  (positive `work_income` legs per year):
  - 8101: layoff at 53 → wages in year 53 (worked part of the year,
    then the package), then the plain-player policy re-applied for a
    new job at 54, so wages resume from the NEW employer ($25,000/yr
    — a different, lower salary than the pre-layoff one).
  - 8309: layoff at 34 → wages in year 34 only; **$0 payroll in every
    following year** (35+), because this life never re-qualified for an
    opening (older worker, entry gates unmet — training policy could
    not close the gap). The layoff genuinely cut the income to zero.
- The severance (+$1,200) posted through the decision leg; money stayed
  non-negative in both lives.

## Caveats

- Employment after the layoff is policy-driven (the script behaves like
  a player who re-applies); the engine itself never silently re-hires.
- 8203's life never drew the layoff (randomness — 6 other m13 events
  did fire), so the layoff path was exercised twice, not three times.
- The `condition_note` reason text and quote reroutes are A/B surfaces
  already covered by the journeys; this check focused on C's event
  content and the v3 serving path.

Verdict: **C's part holds up in independent play** — events fire in
the right states at a sane cadence, the layoff honestly ends the job
and the pay, and money never goes below zero.
