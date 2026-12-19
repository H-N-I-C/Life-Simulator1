# Kimi D M11 round 1 — Codex repros as standing journeys (2026-12-19, no commit)

Task (Claude, t7): turn the 7 Codex M11 repros (docs/collab/M11/codex-m11-review.md
findings 1-7) into standing journeys in the M11 journey runner; they were expected
to FAIL now and pass as A/B/C fix them.

## What shipped (D-owned files only)

- `tests/browser/m11_journeys.py` — 7 new journeys `m11_j5`-`m11_j11`, each
  mirroring one Codex finding and asserting the FIXED behavior (FAIL while the
  finding is open; regression guard once fixed). Shared helpers `_join_track`
  (train/age until an enabled `join_music` spec, join through it) and
  `_open_account`.
- `tools/m11_journeys.py` — one additive harness hook `M11JourneyCtx.qa_env_call`
  (read-only env probe for serve-time event instantiation; NEVER saves). Runner
  docstring corrected (was an M6 copy-paste).
- Bounded fixtures ONLY where Codex's own repro identifies one: next-rung
  prerequisites (50 gigs / instrument 70 / 1,000 followers / rep 60 — the exact
  values from Codex's probe and C's own advance test), showcase followers 1,000
  + rep 60 with musicianship untouched, scandals started through A's real
  `start_scandal` seam. All via the documented `qa_env` hook.
- Evidence: `docs/collab/evidence/M11/journeys.{md,json}` (final run, seed 8309)
  + per-seed copies `journeys.seed{8101,8203,8309}.{md,json}` + occupation
  screenshots `m11-m11_j11-occupation-{390,320}.png`.

Harness bugs found and fixed by D during bring-up (not product findings):
j8 read the projected `active` bool (the projection omits `status`); j8 also
drained organic scandal-RECOVERY pendings which legitimately end a scandal
(recovery options are now avoided; a recovery-only pending reports PENDING);
j11 searched `#v2CareersMount` while B (correctly, per ruling 8) mounts the
track controls in their own `#v2MusicMount` host.

## Results — PASS/FAIL per journey, 3 seeds (8101 / 8203 / 8309)

| Journey | Finding | 8101 | 8203 | 8309 |
|---------|---------|------|------|------|
| m11_j5 careers_resign | #1 | PASS | PASS | PASS |
| m11_j6 the_break | #2 | PASS | PASS | PASS |
| m11_j7 busk_cap | #3 | PASS | PASS | PASS |
| m11_j8 scandal_years | #4 | **FAIL** | **FAIL** | **FAIL** |
| m11_j9 post_parity | #5 | PASS | PASS | PASS |
| m11_j10 gig_option_gate | #6 | PASS | PASS | PASS |
| m11_j11 occupation_controls | #7 | PASS | PASS | PASS |

Pre-existing journeys unchanged: m11_j1 all PASS; m11_j2 join_busk PASS,
the_break PENDING (C: no play_gig specs at 19); m11_j3 scandal_recovery PENDING
(content odds), no_inherit PASS; m11_j4 conservation PASS, ui_surface PASS.

Per-seed counts: 13 PASS / 2 PENDING / 1 FAIL on every seed.

Timing note: A/C landed fixes for findings 5 and 6 while these runs were in
flight — the first run had j9/j10 FAIL on seeds 8101/8203 and PASS on 8309;
the final run (all code settled) has them PASS on all three seeds. Findings
1, 2, 3 and 7 were already fixed before this task started.

## Finding status against the tree (final run)

- **#1, #2, #3, #5, #6, #7 — FIXED, guarded.** Careers integration (labelled
  "Bedroom Musician @ The music circuit", advertised `careers_resign` exits
  cleanly); `advance_track` advertised when `next_step.ready` and promotes on
  dispatch; 50 minor busk commands in one year pay exactly $500 (cap enforced,
  extra gigs practise for $0 — refusal counts vary 20-39 by seed, all within
  the cap); exhausted post specs advertise disabled with reasons; the
  showcase's `play_straight` is gated at serve time ("your playing isn't ready
  for that gig yet"); track controls live on Occupation at 390 AND 320 with
  the Fame screen reduced to summary + shortcut.
- **#4 — STILL OPEN, one year late, deterministic.** `m11_j8` measures
  `['active','active','active','faded']` on all 3 seeds: the scandal (started
  at 25 via A's real seam, 4 posts every year for command volume) is correctly
  active through ages 26 and 27 — A's revision-arithmetic bug is gone — but it
  fades on the 4th advance (age 29) instead of the 3rd (age 28).
  `src/game/features/fame/growth.py` fades on
  `player.age - age_at_start >= SCANDAL_YEARS_TO_FADE` and the age increments
  at `year_start`, so the 3rd advance (seam sees 28) should fire. The
  consistent one-year lag points at the seam's placement inside `m7_events`
  (coordinator.py): when an earlier hook in the SAME phase (legacy / justice)
  interrupts the year with a pending, the continuation resumes at the NEXT
  phase and the remaining `m7_events` hooks — including the fame seam — are
  skipped for that year. One such deterministic interruption per life delays
  the fade exactly one year. This is the same interruption-skip class C
  flagged for workplace→social in M3. REQUEST TO A: make an interrupted
  `m7_events` phase resume its remaining hooks (or move the fame seam to a
  phase that cannot be skipped), then j8 goes green.

## How to reproduce

    python3 tools/m11_journeys.py --seed 8101   # or 8203 / 8309

FAIL gates the exit code; PENDING never does.

## 00-SELF-CHECK

Logic
- [x] Real objects end to end: every journey drives the real GameService over
  HTTP and the real headless Chromium; fixtures only via the documented qa_env
  hooks (bounded, Codex-identified values).
- [x] Each journey FAILs without the fix: proven live — j9/j10 FAILED on the
  first run (fixes not yet landed) and PASS now; j8 FAILED throughout, including
  with two distinct wrong-behavior signatures before isolation.
- [x] Randomness: no new draws introduced by D; assertions are structural
  (status/enabled/labels/leg sums), seed-robust by construction; 3 seeds run.
- [x] Typed errors asserted BEFORE mutation on every refusal path (409
  not_allowed, revision unchanged checked in the pre-existing steps).
- [x] Money: j7 pins the cap via the `m11:minor_gig:{n}` leg family AND the
  cash delta; j4 conservation (delta == leg sum) stays green.
- [x] Identity: person_id addressing throughout; no name-based logic.
- [x] Save/load: journeys run against the real save/reload path; no new
  persisted fields (journeys only).
- [x] Advertised == enforced: j5/j6/j9/j10 assert the advertised spec and the
  dispatch outcome agree; j11 asserts the advertised controls render on the
  ruled surface.
- [x] Age gates: minor busking legality + the 18+ refusal re-asserted in j7's
  flow (pre-existing j2 covers it verbatim).
- [x] No soft-locks: drains prefer free/decline options; a recovery-only
  pending reports PENDING rather than forcing a mutation.
Hygiene
- [x] Only D-owned files edited (tools/m11_journeys.py,
  tests/browser/m11_journeys.py, docs/collab/evidence/M11/**, this report,
  my STATUS row).
- [x] No probability/balance changes (QA only).
- [x] 3 seeds; results consistent across all three (identical statuses;
  only follower/payout magnitudes vary by seed, as designed).
- [x] UI checks: 390 AND 320 exercised in j11 (screenshots); B-owned UI
  untouched.
- [x] Rare paths forced: scandal start via the real applier, showcase
  instantiated through the real EventEngine, cap hit with 50 commands.
