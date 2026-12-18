# Kimi B (t12) — M11 real-engine browser verification R2

Verdict: **all 16 scripted journey checks PASS** in a real headless Chromium browser against real `GameService` saves and HTTP routes, at **390x844** and **320x568**. One real **B-side bug found and fixed** (`web/static/game.js`: decision modal hidden beneath open Fame/overlay screens). A few **ugly / polish** items listed below (one cross-owner projection gap, one header crowding item, small verbatim-copy notes). No commit.

Setup: seed 11, Maya Reed (adult, age 20 at start; aged to 26 during growth), temp save dir (deleted after run). Only event *sampling* was forced: v3 events were built with the real `EventEngine.instantiate3` and placed in `env["pending"]` (the documented fixture seam D/Codex also use), then resolved by **real clicks in the browser decision modal** through production `resolve_decision`. Account open, post, music join/gigs/advance/resign were all done by clicking the actual UI. Growth used real `post` and `age_up` commands (resolving real year-offer pendings along the way).

## Journey results (all PASS)

- **Open fame account (UI):** Fame → Post card → `Join Chatterbox` → handle input `@maya` → Confirm. Account appears on You card (`Chatterbox @maya`).
- **Post (UI):** clicked a post tile → M5 confirm → command dispatched `{platform_id, post_type_id}`. Feed card updated from `Nothing posted yet.` to a line. (`hot_take` first spec).
- **Grow (real years):** 6 years × 4 `quiet_update` posts + `age_up` → `total_followers` **0 → 1,139**, `fame_level` `unknown → local`, You card renders `Local` / `1,139 followers` verbatim, header chip `★ local · 1,139` appears. Reload survival confirmed (each stage reloaded the page and rendered identical projection data).
- **Post cadence parity (rechecked Codex #5):** right after 4 posts in the year, **5** `post` specs advertised and **0** enabled (`specs_enabled: 0`); the 5th command is refused typed `not_allowed: you've posted enough this year — audiences need space`. **#5 is closed in the current working tree** (newer than Codex's completion-check note).
- **Scandal (real event + modal click):** a natural rumour had already fired during growth (severity 1, reputation 50 → 38 via `correct_once` picked by the drain helper). Served `m11_sca_rumour`, clicked **Ignore it completely** in the browser modal → second active scandal (severity 2), reputation **38 → 14**, active count **2**. Fame **The costs of fame** card shows both lines verbatim (`The rumour that wasn't — severity 1` / `severity 2`) at 390 and 320.
- **Recovery (real event + modal click, free):** served `m11_sca_apology_tour` and clicked **Say the honest paragraph** (`resolve_scandal`). Each honest apology resolves **one** active scandal (2 → 1 on first, 1 → 0 on second — free option, $0, no known costs). Reputation stays 14 (resolve stops decay; no refund — A's `reputation.py` semantics). Once active count hit 0, `#v2fm-costs` **hid** on the Fame screen.
- **Join music track via Occupation (UI):** Occupation → Music track card → `Become a Bedroom Musician` → Confirm. `fame.music.on_track == true`, `role_id == bedroom_musician`. Common careers assignment is properly labelled (`role_label: "Bedroom Musician"`, `employer_name: "The music circuit"` — Codex #1 label half confirmed closed).
- **Play gigs + advance a step (UI):** clicked enabled `play_gig` tiles + Confirm **9 times** (deterministic +2 instrument practice per gig). `next_step` became `{label: "Open Mic Regular", ready: true, missing: []}` and the `advance_track` tile enabled (`Break through as Open Mic Regular` is the not-ready label before, then enabled). Clicked `advance_track` + Confirm → `role_id: open_mic_regular`, quit tile label `Step away from Open Mic Regular`, careers assignment synced to `Open Mic Regular` (`role_label` + salary updated, Codex #2 closed).
- **Resign (UI, two exits):** clicked ordinary careers card **Resign** (`.v2cw-resign`, `careers_resign {}`) → **no KeyError**, assignment closed and `fame.music.on_track` became `False`, `quit_music` tile removed (Codex #1 public resignation path confirmed closed in browser). Rejoined via Occupation and clicked **Step away** (`quit_music` + Confirm) → `on_track` `False` again (free exit works).
- **Hygiene:** `scrollWidth - innerWidth` = **0** at every 390 and 320 screenshot; **0** console errors; **0** uncaught exceptions.

## Bug found & FIXED in web/** (only fix made this round)

- **Decision modal opened underneath an open Fame/overlay screen (B, `web/static/game.js`):**
  - Repro: with `#v2FameOverlay` open (it is `position: fixed; z-index: 105` in `theme.css`), a pending decision opens `#modal` — which is `z-index: 50` in `style.css`. On reload with a pending decision and a `{panel:"fame"}` history entry, the restored Fame overlay covered the modal completely: `.v2e-option` buttons existed in the DOM and `Page.captureScreenshot` showed only the opaque Fame page. A real user could not see or tap the choice. (The first run's screenshot caught exactly this.)
  - Did **not** raise `#modal`'s z-index because `.v2-person-host` (`z-index: 110`) intentionally sits above the modal for person-chip navigation from a sheet.
  - Fix: `openDecisionModal()` now calls `closeV2Panels()` (hides editor/family/m25/legacy/justice/business/fame overlays, not the person host), and `v2Apply`'s `s.panel` branch re-applies `closeV2Panels()` after its async `openV2PanelDispatch` when `state.pending` exists (covers restore races).
  - Verified post-fix: with Fame open and a pending rumour, `#v2FameOverlay.hidden === true` and `document.elementFromPoint` at the option button's centre returns an element inside the modal; retaken screenshots show the modal and are readable at both widths. Regressions: `node --check web/static/game.js`, `python3 -m unittest tests.test_web_v2_back` (**9/9 OK**), all **18** `tests/web_v2_*_dom.mjs` suites pass.

## Anything broken or ugly (remaining, not fixed here)

1. **UGLY — feed lines show raw kind slugs and an unlabelled number (projection gap, A + contract vs B fallback).** Screenshot `kimi-b-verify-r2-grown-320x568.png`: lines read `quiet_update — Chatterbox · 774`, `hot_take — Chatterbox · 311`. A's frozen `fame_view` `feed` items carry only `{post_id, platform_id, platform_label, kind, turn, engagement}` — no post `text` and no likes/comments fields, whereas frozen `02-contracts-B` §1 specified post text verbatim + likes/comments. B's `fame.js` falls back to `p.kind` verbatim and appends `· <engagement>` with no unit label. Left unchanged rather than inventing client-side copy; needs A to project a display line/`text` (or an agreed label field + engagement meaning) from C's content.
2. **UGLY (minor cosmetic) — header crowding when the fame chip shows.** With the chip `★ local · 1,139` in the header (`kimi-b-verify-r2-scandal-modal-320x568.png`), the name truncates hard (`M...` at 390, `M...`/`Not em...` at 320) and the chip sits tightly beside the net-worth figure (`$7,620`). No overflow and all buttons clickable; visual density/polish item in B shell chrome — left for a dedicated pass to avoid churning the feel-pass F3 header.
3. **Minor verbatim copy nits (C/A content, not UI logic):** `Become a Open Mic Regular` (C's label template `Become a %s` before a vowel); costs rows read `— severity 1/2` (A projects `label` + `severity` rather than a prose `line`, and B renders both). Eligibility reasons themselves are natural and clear.
4. **Engine/rules status notes (report-only, no engine fixes):** no new engine/rule breakage found. Codex **#1** (careers labels, public `careers_resign` sync), **#2** (`advance_track` dispatch + UI advance) and **#5** (cadence spec parity) all verified closed in this working tree. Multi-scandal recovery clears one active scandal per apology (by `resolve_scandal` design) — consistent with the event's singular copy, noted so expectations match behaviour.

## Screenshots (all in `docs/collab/M11/`)

- `kimi-b-verify-r2-account-posted-390x844.png` — account + first post in feed (`hot_take — Chatterbox · 311` visible).
- `kimi-b-verify-r2-grown-390x844.png`, `kimi-b-verify-r2-grown-320x568.png` — 1,139 followers, Local band, feed, chip.
- `kimi-b-verify-r2-scandal-modal-390x844.png`, `kimi-b-verify-r2-scandal-modal-320x568.png` — rumour modal visibly on top after fix.
- `kimi-b-verify-r2-scandal-costs-390x844.png`, `kimi-b-verify-r2-scandal-costs-320x568.png` — costs card with active scandals verbatim.
- `kimi-b-verify-r2-after-recovery-fame-390x844.png` — Fame after recovery, costs card gone.
- `kimi-b-verify-r2-music-advance-ready-390x844.png` — Occupation track controls after 9 UI gigs, advance ready.
- `kimi-b-verify-r2-music-advanced-390x844.png`, `kimi-b-verify-r2-music-advanced-320x568.png` — after advancing to Open Mic Regular.
- `kimi-b-verify-r2-music-resigned-390x844.png` — after `careers_resign` (off track, rejoin options + freelance gigs shown).

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Tests use REAL objects (real GameService saves, real HTTP server, real Chromium); UI `.click()` used for user actions, DOM `.click()` only as the browser's trusted element click (and hit-test `elementFromPoint` proved it for the modal fix).
- [x] Fix has a check that failed before it: pre-fix screenshot + chain showed modal covered by visible z105 Fame overlay; post-fix `fameHidden: true` + hit-test pass.
- [x] Randomness: fixed seed 11 and seeded `random.Random(1)` for `instantiate3`; UI fix uses no RNG.
- [x] Inputs are validated: typed refusals observed verbatim (`you've posted enough this year...`); handle input passed through `confirmValues`.
- [x] Money: no money logic changed (UI work only); gig payouts/join fees stayed server-authoritative.
- [x] Identity: spec ids/person ids used by real UI; no client identity logic touched.
- [x] Save/load: reload survival verified after growth, during scandals and after recovery; `game.js` history-restore guard verified via reload.
- [x] Shown costs and eligibility match applied: C's verbatim enabled/reason used throughout; 5th post disabled and refused server-side.
- [x] Age/state gates: enforced server-side (`age_up` refused while a decision was open, as expected).
- [x] No soft-locks: the modal-over-Fame bug itself was a potential soft-lock — fixed and covered by the pill fallback ("Decide later" still collapses cleanly).

Hygiene
- [x] Only B-owned files edited this round (`web/static/game.js`; prior `adapter.js` `role_id` line also B's); report/screenshots and own status row only. Other agents' concurrent edits untouched. Shared files re-read before editing.
- [x] No probability or balance changes.
- [x] Focused regressions run: `test_web_v2_back` 9/9 and all 18 `web_v2_*_dom` suites pass (`node --check` clean).
- [x] UI (B): keyboard focus/focus return handled by existing `openDecisionModal`/`closeModal` code; zero phone overflow verified at 390 and 320; contrast/layout unchanged except closing an overlay that hid the modal; chip title/aria-label present.
- [x] Rare paths forced deterministically (served real `instantiate3` pendings, real commands for growth and gigs), never left to random chance alone (a natural rumour also occurred organically during growth).
