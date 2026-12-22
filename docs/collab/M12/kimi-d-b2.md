# Kimi D — M12 Batch 2 (yearly life): duty/cadence, allowance/estates, scrutiny (2026-12-19, no commit)

Scope (Claude, t7): Batch 2 journeys only — (1) duty/cadence across
year rollover, (2) allowance once-per-year ledger + crown estates
isolation, (3) scrutiny + recovery. Built against the frozen shapes,
run against the landed A/B/C b2 code (kimi-a-b2.md reports + C's
duties.json/estates.json + dispatch). Seeds 8101/8203/8309, journeys in
the FOREGROUND. D-owned files only: `tests/browser/m12_journeys.py`
(three new journeys + the `_ensure_royal_life`/`_m12_swap_guard`
helpers + a `--journeys` runner filter in `tools/m12_journeys.py`),
evidence under `docs/collab/evidence/M12/`.

## Fixtures (bounded, disclosed)

- `_ensure_royal_life`: a royal-born life via the PUBLIC creator origin
  (Claude ruling 12 allows the bounded royal fixture for every journey
  except J1 — the real creator path IS the bounded fixture), aged to
  25.
- `make_sovereign`: assigns `kingdoms[kid].sovereign_id = player_id`
  — A's own test pattern (test_game_m12_yearly.py) — so sovereign-only
  surfaces advertise. The results under test are the yearly behaviors,
  never the office assignment.
- Batch 1's disclosed partner fixture is reused only by Batch 1 steps.

## Harness corrections during bring-up (D-owned, not product defects)

1. Pending-pause: an unresolved pending collapses available_actions to
   just undo_year — the aging loops now drain AFTER the final age_up
   (same lesson as M11 j8 and the b1 remarriage step).
2. j4's allowance guard initially missed make_sovereign (player was the
   heir; the sovereign allowance is office-gated — correctly).
3. The exhaustion step now probes the server gate directly when no
   enabled spec remains, so a vanished-or-disabled spec can never mask
   a missing refusal.
4. The estate isolation probe targets the real leak path — the public
   write_will bequest pre-gate (sell_home only sells the privately
   owned home; the crown estate is owner-null).

## Results — x3 seeds (identical on 8101 / 8203 / 8309)

| Journey step | 8101 | 8203 | 8309 |
|--------------|------|------|------|
| j3 duty_cycle (perform, approval delta, remaining) | PASS | PASS | PASS |
| j3 exhaustion_rest_renewal | PASS | PASS | PASS |
| j4 allowance_once | PASS | PASS | PASS |
| j4 estates_isolation | PASS | PASS | PASS |
| j5 scrutiny_recovery | PENDING | PENDING | PENDING |

Counts per seed: 4 PASS / 1 PENDING, exit 0.

### j3 duty year — PASS x3
Duty `open_community_kitchen` performed through the advertised spec:
approval 50→55 (the ratified delta), remaining 2 of 3. Exhaustion:
after the budget is spent, dispatch refuses typed 409 BEFORE any
mutation; `royal_rest` is free in-year; after the rollover the budget
renews and the once-a-year rest re-arms. Spec reasons and the dispatch
refusal share the budget/year vocabulary (advertised == enforced).

### j4 finances — PASS x3
Allowance: exactly ONE `m12:allowance:{kid}:{pid}:age{age}` leg per
eligible year at the m7_events seam, across reload and rollover;
occurrence keys are distinct year over year (no duplicate/repost).
Estates: crown estate `h_1` (Vaelen Hall, office-held, owner null) is
absent from personal wealth and refuses the public write_will bequest
typed before any mutation; the refused bequest does not land in the
will.

### j5 scrutiny — PENDING(owner C, exact item)
No `m12_*` event files exist yet — the scrutiny/recovery family (8
templates + its linked arc) is one of the six separately-released C
content tasks and has not been assigned. The journey is built and
probes the production EventEngine; it will run the moment C's
scrutiny family lands. A's b2 engine seam (scrutiny occurrence dedupe,
$0 account-free recovery, exact 1/2/3-year fade) is covered by A's own
suite; D's public-route evidence waits on the content.

## Validator — `validate-m12-royalty.{md,json}`

Latest run: **14 PASS / 2 PENDING, exit 0** (updated for C's real
estates schema: `estate_id` + `asset_ref` into the M5 homes catalogue,
all refs resolve). PENDING: C titles.json (not a Batch 2 deliverable)
and the m12_ event inventory.

## Evidence

- `docs/collab/evidence/M12/journeys.{md,json}` + per-seed copies
- `docs/collab/evidence/M12/validate-m12-royalty.{md,json}`
- Reproduce: `python3 tools/m12_journeys.py --seed 8101 --journeys m12_j3_duty_year,m12_j4_finances,m12_j5_scrutiny`

## 00-SELF-CHECK

- [x] Real service + real HTTP; bounded disclosed fixtures only; no
      production edits; no commits.
- [x] Refusal paths assert typed 409 BEFORE mutation (duty exhaustion,
      crown-estate bequest) and post-refusal state is re-read.
- [x] Money: allowance legs counted by occurrence key (exactly one per
      year); crown estate produces no cash movement.
- [x] 3 seeds, identical statuses; j5's PENDING names the exact C
      content task, never a fabricated pass.
