# Kimi B (t12) — M11 polish: on-track join tiles, header chip crowding, feed `text`

Status: **DONE** (no commit). Only B-owned files edited (`web/static/features/fame/fame.js`, `fame.css`, `web/static/v2/shell.js`, `tests/web_v2_fame_dom.mjs`, `tests/web_v2_shell_dom.mjs`, plus this report/screenshots and my status row).

## 1. Occupation music card: hide join tiles while on track — PASS

`mountMusicTrack.render()` (`web/static/features/fame/fame.js:197`): `onTrack` is read from A's projected `fame.music.on_track` (or the presence of a `quit_music` spec as fallback) and filters `a.id !== "join_music"` from the Occupation card's spec list only. The shared `trackSpecs()` helper and Fame screen logic are unchanged; off-track join tiles render and dispatch exactly as before (verified by the existing `{role_id}` dispatch test).

Real Chromium on-track check (life on `bedroom_musician`):
- `joinCount` of `join_music` tiles on `#v2MusicMount` = **0**.
- Rendered tiles: `advance_track` (`Break through as Open Mic Regular`, verbatim not-ready reason), `quit_music` (`Step away from Bedroom Musician`), `hire_manager`, and 5 `play_gig` tiles.

## 2. Header crowding with the fame chip — PASS

Cause: `shell.js` appended `.v2-header-fame` inside `cashEl` right after the net-worth text. It rendered inline (`margin-left: 8px`) and pushed `cashEl` to ~150px wide at 320px, squeezing the `v2-header-id` column to ~60px so the name ellipsized to `M...`.

Fix:
- `web/static/v2/shell.js`: `fameChip` is now created **once** at mount inside the `id` column after `subEl` (own line under the subtitle, above `cashEl` horizontally so `cashEl` only holds MONEY/NET WORTH), toggled via `fameChip.hidden = !fameIsRelevant(...)` with text/title/aria refreshed in `sync()`. Click still calls `opts.onFame()`.
- `web/static/features/fame/fame.css`: `.v2-header-fame` `margin-left: 0; margin-top: 3px; max-width: 100%` (kept compact `padding: 1px 8px`).

Real Chromium measurements **with the chip visible** (`★ local · 1,500`; followers set to 1,500 as a display fixture after real account open so `fame_level` = `local`):
- 390x844: `name` = `Maya Reed`, `scrollWidth == clientWidth` (89 == 89, **not truncated**), `Age 25` chip visible, `chipInCash == false`, `chipParentCls == v2-header-id`, `chipBelowSub == true`, `cashWidth` 64px, header height 80px, horizontal overflow **0**.
- 320x568: `name` = `Maya Reed`, `scrollWidth == clientWidth` (78 == 78, **not truncated**), `Age 25` visible, `chipBelowSub == true`, header height 76px, horizontal overflow **0**.
- Chip-less header (`fameIsRelevant` false) also confirmed: `fameChip.hidden === true` and name untruncated.

## 3. Feed `text` field rendering — PASS (A landed it during this task)

A's `projection.py` `_feed_row` landed during this task: feed items now carry `text` (C's post copy), `likes`, `comments`, `engagement_label` (`"105 likes · 8 comments"`) and a composed `line` (`"{text} — {platform} · {engagement_label}"`).

Updated `fame.js` feed lines to render **`p.line` verbatim when present**, else compose from `p.text || p.kind` + platform label + `p.engagement_label` (falling back to numeric `p.engagement` for older saves). No client math or invented copy; internal turn ids still never render.

Real-browser check (real `open_account` + 3 real `post` commands on Chatterbox):
- Feed lines rendered e.g. `Three hours of tuning and untangling leads for twenty minutes of music. — Chatterbox · 819 likes · 68 comments` — **zero `quiet_update —` / `hot_take —` slugs**, clean line wrapping at 320, horizontal overflow **0** at both widths, **0** console errors, **0** uncaught exceptions.

## Tests & regressions

- New/updated DOM tests:
  - `tests/web_v2_fame_dom.mjs`: on-track `mountMusicTrack` hides `join_music` while keeping `advance_track`/`play_gig`/`quit_music`/`hire_manager`; feed `text` preferred over kind slug and `line` preferred verbatim. Suite now **48 checks passed**.
  - `tests/web_v2_shell_dom.mjs`: fame chip mounted once inside `.v2-header-id` and **not** inside `.v2-header-cash`, visible when famous and opens Fame on click. Suite **16 passed**.
- Full sweep: all **18** `tests/web_v2_*_dom.mjs` suites pass; `python3 -m unittest tests.test_web_v2_back` **9/9 OK**; `node --check` clean on `shell.js`, `fame.js`; `git diff --check` clean.
- Screenshots in `docs/collab/M11/`:
  - `kimi-b-polish-390x844.png` and `kimi-b-polish-320x568.png` — sticky header with full name + Age chip + `★ local · 1,500` chip below subtitle, above the on-track Music track card with no join tiles (advance / step away / manager / gigs).
  - `kimi-b-polish-feed-390x844.png` and `kimi-b-polish-feed-320x568.png` — Fame feed rendering A's `line` (real post text + labelled likes/comments).

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Tests use real browser/GameService for live verification; DOM shims only in module unit suites.
- [x] New behaviour pinned by checks that fail on the old code (on-track join filter check, chip-not-in-cash check, `p.line`/`text` feed preference check).
- [x] Randomness: no RNG used in UI code; browser checks used fixed seed 11 (chip followers fixture fixed at 1,500).
- [x] Inputs validated: no new commands; existing server validation unchanged.
- [x] Money: no money logic touched (cashEl only drops the chip child; money/net-worth rendering unchanged).
- [x] Identity: no person identity logic touched.
- [x] Save/load: projection-only rendering; chip state rebuilt from `getState()` on `sync()`; verified across page loads.
- [x] Shown costs/eligibility match applied: C's verbatim labels/reasons/enabled flags still rendered untouched for remaining specs.
- [x] Age/state gates: unchanged server-side; on-track join hiding is display-only of already-disabled duplicate joins.
- [x] No soft-locks: free `quit_music` (`Step away`) remains visible on-track; chip keyboard-focusable button (`type="button"`, aria-label preserved).

Hygiene
- [x] Only B-owned files edited; concurrent A/C/D changes (`projection.py`, `post_types.json`, engine tests, D evidence) untouched; files re-read before editing.
- [x] No probability or balance changes.
- [x] Focused suites + all 18 DOM suites + `test_web_v2_back` run and green.
- [x] UI (B): chip is a native `<button>` (keyboard focus + Enter/Space works, visible focus ring inherits `.v2-header-btn`/button focus rules — chip class keeps default button focus outline); zero horizontal overflow at 390 and 320; contrast chip tokens unchanged from Codex-approved styling; no new person rows so avatars unaffected.
- [x] Browser checks forced on-track + chip-visible state deterministically, not left to chance.
