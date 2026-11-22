# M8 QA summary (Kimi D, 2026-11-22) — stage 2 first full run

Validator: `python3 tools/validate_m8_legacy.py` — selftest **8/8**;
main run ERRORs are one genuine C deviation (below); goals.json and
heirlooms.json validate clean; m8_legacy.json + features/legacy were
PENDING at validation time and have since LANDED (A's engine is live).

Journeys x3 seeds (8101/8203/8309), re-pointed at A's landed surfaces:
**identical each seed — 9 PASS / 0 FAIL / 2 PENDING (both C) / 2 SKIP
(downstream of the C pendings).**

## PASS (all seeds — A's engine verified end to end)
- Goals: adopt_goal (real catalogue id) -> active row projects ->
  second ACTIVE instance refused typed 409 BEFORE any mutation ->
  abandon_goal always legal; ruling 5: `exclusive_with` pair
  (globetrotter after homeowner) refused typed 409.
- Records: life_records survive the REAL death/continue_as boundary,
  `successor_id` stamped (exit check verbatim).
- Family tree: no self-siblings, no duplicate relatives, parentage
  edges derived (2 nodes/1 edges for the scenario family).
- Conservation: cash delta == signed leg sum; pre-M8 migration ->
  empty legacy envelopes, ageing legal, nothing invented.
- Family memory: slice <= 3 with `uncover_count` int (ruling 3).
- UI: the Legacy full screen opens from the header ... menu at 390
  AND 320 (ruling 1 — no new tab).

## PENDING (owner: C, exactly the not-yet-landed parts)
- Heirloom acquisition surface: no heirloom-flagged rows in
  assets/possessions.json yet (ruling 11 additive rows) and the m8
  acquire events are not landed — the acquire -> inherit -> generation-3
  arc is fully scripted and SKIP-waits (j2 steps).
- `write_will` command/spec (j3 will_cycle) — the will override,
  ineligible-heir fallback and bequest-routing assertions are ready.

## Validator ERROR handed to C (via Claude)
8 rows in content/legacy/achievements.json use opaque `eval: "a:*"`
strings instead of frozen check trees — kickoff ruling 8 rules out
opaque-id evaluation ("check trees use the four accessors"). Exact
rows: first_steps, first_licence, first_holiday, first_friend,
first_job, dynasty, heir_to_the_dog, legacy_funds, rainbow_road.
