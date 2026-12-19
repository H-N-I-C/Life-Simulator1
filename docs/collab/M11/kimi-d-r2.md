# Kimi D M11 round 2 — re-run after A's phase-hook resume fix (2026-12-19, no commit)

Task (Claude, t7): re-run the full M11 journey set on seeds 8101/8203/8309
against the current tree (A landed the m7_events phase-hook resume fix for
the m11_j8 finding — docs/collab/M11/kimi-a-phase-resume.md), plus a
real-browser check of the fame feed lines and header chip at 390 and 320.

## Verdict: all 7 Codex repro journeys PASS on all 3 seeds — 14 PASS / 2 PENDING / 0 FAIL

Per journey, per seed (identical on 8101 / 8203 / 8309):

| Journey | Step | 8101 | 8203 | 8309 |
|---------|------|------|------|------|
| m11_j1 | surface / open_cadence / growth_decay | P/P/P | P/P/P | P/P/P |
| m11_j2 | join_busk / the_break | P / PEND | P / PEND | P / PEND |
| m11_j3 | scandal_recovery / no_inherit | PEND / P | PEND / P | PEND / P |
| m11_j4 | conservation / ui_surface | P/P | P/P | P/P |
| m11_j5 (Codex #1) | careers_resign | PASS | PASS | PASS |
| m11_j6 (Codex #2) | the_break | PASS | PASS | PASS |
| m11_j7 (Codex #3) | busk_cap | PASS | PASS | PASS |
| m11_j8 (Codex #4) | scandal_years | PASS | PASS | PASS |
| m11_j9 (Codex #5) | post_parity | PASS | PASS | PASS |
| m11_j10 (Codex #6) | gig_option_gate | PASS | PASS | PASS |
| m11_j11 (Codex #7) | occupation_controls | PASS | PASS | PASS |

The 2 PENDINGs are the pre-existing content-odds items (no play_gig specs
served at 19; no organic m11 scandal/sponsorship pending in 14 served
years) — unchanged since r1, owned by C's serving odds, not regressions.

## m11_j8 root cause — closed, with a journey-side fix

r1 left j8 FAILing one year late (`['active','active','active','faded']`)
even after A's resume fix. A minimal headless repro (real GameService,
employed_30, scandal started at 25 through A's `start_scandal` seam)
showed the engine is CORRECT: the fame seam flips the scandal at exactly
player.age 28 (25 + SCANDAL_FADE_YEARS=3) — but it does so at RESOLVE
time, when A's resumed m7_events hook chain finishes after an interrupted
turn. j8 read the status immediately after `age_up`, before the
interrupted year's pending was resolved, so it saw the seam one step late.

Journey fix (tests/browser/m11_journeys.py, D-owned): after each age_up,
drain pendings BEFORE reading the scandal status (a post-age drain is
exactly what resumes the turn's remaining hooks). With that, every seed
measures `['active','active','faded']` — active through ages 26/27 with
4 posts each year, faded on the 3rd advance. No production change; the
finding against A is retracted, A's fix is verified end to end.

## Real-browser feed + chip check (390 and 320)

Probe: real life (employed_30, seed 8101), real account (@qa.r2 on
Chatterbox), 12 REAL posts across 3 years; a bounded rendering fixture
set followers to 1,500 (followers only — the feed above is 100% real
posts; the fixture exists only to lift the band above baseline so the
chip renders).

- Header chip (ruling 6): `★ local · 1,500` rendered and visible at
  390 AND 320 (`button.v2-header-fame`, B's real selector).
- Fame screen feed: 8 `p.v2fm-post-line` rows at both widths — verbatim
  post text + platform label + verbatim engagement ("... — Chatterbox ·
  990 likes · 82 comments"), history capped at 8/20 per projection.
- The exhausted-platform post tiles render DISABLED with C's verbatim
  reason ("you've posted enough this year — audiences need space") —
  ruling-9/#5 parity visible in the DOM.
- No horizontal overflow: scrollWidth 390@390, 320@320.
- Shots: docs/collab/evidence/M11/m11-r2-fame-{390,320}.png.

Cosmetic note (not a defect): the probe posted one post type, so the 8
feed lines share one template text with per-post engagement — engine
behavior, rendered verbatim as frozen.

## Evidence

- docs/collab/evidence/M11/journeys.{md,json} (final run, seed 8309)
  + per-seed copies journeys.seed{8101,8203,8309}.{md,json}
- docs/collab/evidence/M11/m11-r2-fame-{390,320}.png
- Reproduce: `python3 tools/m11_journeys.py --seed 8101`

## 00-SELF-CHECK

- [x] Real service + real browser end to end; no mocks beyond the
      documented qa_env fixture (followers-only, rendering).
- [x] j8's measurement fix verified both directions: it FAILed on the
      pre-fix ordering across 3 seeds (r2 first run) and PASSes on all
      3 after (r3); A's engine behavior proven correct by the headless
      repro with per-seam instrumentation.
- [x] 3 seeds, consistent results; assertion points are structural.
- [x] Only D-owned files touched (tests/browser/m11_journeys.py journey
      step, evidence, this report, STATUS row). Probe scripts deleted.
- [x] No probability/balance changes; no production edits.
- [x] UI checked at 390 AND 320 with screenshots; B's UI unmodified.
