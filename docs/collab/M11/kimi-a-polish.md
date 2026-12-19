# Kimi A — M11 polish: feed display text + labelled engagement

Scope: BACKLOG.md item from B's browser verification R2
(`kimi-b-verify-r2.md` §1) — the Fame feed rendered raw kind slugs and
an unlabelled number (`quiet_update — Chatterbox · 774`). Per
`02-contracts-B.md` §1, feed items now project C's post text verbatim
plus labelled engagement (likes/comments). No commit. Edited only
A-owned files (`src/game/features/fame/projection.py`,
`tests/test_game_m11_fame.py`), A's status row and this report.

## Changes (`src/game/features/fame/projection.py`)

- `_post_text(kind)` reads C's `content.post_feed_text(kind)` (the
  first-person captions C authored in `content/fame/post_types.json`)
  verbatim. If a legacy or unknown kind has no authored text, it falls
  back to C's post-type `label`, then to the stored `kind`.
- `_feed_row(env, p)` keeps every existing feed field (`post_id`,
  `platform_id`, `platform_label`, `kind`, `turn`, `engagement`) and
  adds:
  - `text`: the display caption verbatim from C's content.
  - `likes` (int): the stored hash-drawn `engagement` count.
  - `comments` (int): `likes // 12` (deterministic from the stored
    post; no extra RNG and no envelope migration, so undo/replay and
    twin-seed determinism are untouched).
  - `engagement_label` (str): pluralized server text, e.g.
    `"774 likes · 64 comments"` or `"1 like · 0 comments"`.
  - `line` (str): the ready-to-render feed line
    `"{text} — {platform_label} · {engagement_label}"` (no internal
    turn ids).
- `fame_view` now builds its newest-first 8-row `feed` through
  `_feed_row`.

Example projected row:
```json
{"post_id": "p_2", "platform_id": "chatterbox",
 "platform_label": "Chatterbox", "kind": "hot_take",
 "text": "Unpopular opinion from today's rehearsal: half of good music is knowing when to stop playing.",
 "turn": "t_000002", "engagement": 163,
 "likes": 163, "comments": 13,
 "engagement_label": "163 likes · 13 comments",
 "line": "Unpopular opinion from today's rehearsal: half of good music is knowing when to stop playing. — Chatterbox · 163 likes · 13 comments"}
```

## Tests (`tests/test_game_m11_fame.py`, seeds 7/4242/90210)

- `test_feed_projects_authored_captions_and_labelled_engagement`:
  opens Chatterbox/Lenswall and posts `quiet_update`, `hot_take` and
  `song_clip` through real public `GameService.command` calls; asserts
  newest-first order, verbatim `content.post_feed_text` captions (no
  raw slugs), `likes`/`comments` counts, pluralized
  `engagement_label`, and the composed `line` without turn ids. Verifies
  a fresh `GameService(svc.save_dir)` projects the byte-identical feed,
  and pins singular/plural labels (`engagement = 1` -> `"1 like · 0
  comments"`, `12` -> `"12 likes · 1 comment"`).
- `test_feed_and_music_summary_projection` extended to pin the
  legacy/unknown-kind fallback (`text == kind`, valid `line`).

Negative check: before the projection change, the new test fails on
`KeyError: 'text'` (and the legacy fallback assertions on
`KeyError: 'engagement_label'`).

## Verification (`.venv/bin/python`, `TMPDIR=~/.lifesim-tmp`)

- PASS `tests/test_game_m11_fame.py tests/test_rules_fame_actions.py`
  — **44 passed** under `PYTHONHASHSEED=0`, `1` and `42`.
- PASS B's `node tests/web_v2_fame_dom.mjs` — **47 checks passed**
  (legacy feed fixtures without `text` still fall back cleanly).
- PASS `py_compile` and `git diff --check`.
- Browser journey: PENDING (B's UI render tweak below; B owns the
  browser run and screenshots).

## Request to B (one-line UI consumption)

`web/static/features/fame/fame.js:363` already renders `p.text` in
place of `p.kind`, so the raw slug is replaced automatically. Line 367
still appends raw `p.engagement`; to show the labelled figures, render
`p.line` (or `p.engagement_label || p.engagement` after the platform
tag) in `mountFame`'s feed loop.

## Self-check (00-SELF-CHECK.md)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (pre-fix `fame_view` feed rows had no `text`/`engagement_label` keys).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Projection is pure arithmetic on the stored hash-drawn engagement; zero new draws.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. (Unknown/legacy post kinds fall back cleanly.)
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (N/A — read-only projection; no money touched.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (Envelope shape unchanged; fresh-service reload equality and legacy-kind fallback pinned.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (Server-projected figures render verbatim; no client math.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI. (Unchanged.)
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (Read-only feed; no actions added or blocked.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing.
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — A backend projection; B consumes `line`/`engagement_label` and runs the visual check.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
