# Kimi B (t12) — M11 fix R1: Codex review finding #7 (music controls on Occupation)

Status: **PASS** (done, no commit). Only B-owned files touched.

## Finding and result

Codex M11 #7: music-track controls rendered on Fame while the Occupation shortcut landed on a screen with no track controls, violating freeze ruling 8.

The structural fix was already in the working tree from B's earlier R7 pass (`#v2MusicMount` in `web/static/game.html`, `mountMusicTrack` registered in `game.js:FEATURE_MODULES`, Fame `#v2fm-track` reduced to summary + `Open Occupation` shortcut). This pass verified it end-to-end against the **current live engine specs on a life actually on the music track** (the earlier R7 shot was off-track) and fixed one real defect found during that verification:

- **Fixed (`web/static/adapter.js:185`)**: `assetPayloadOf` had `gig_id`/`deal_id`/`platform_id` but not `role_id`, so clicking an enabled `join_music` tile on Occupation dispatched `{}` and got a typed `invalid_input` refusal (`role_id must be a non-empty string`). Added `if (a.role_id) return { role_id: a.role_id };`. (Harmless for `advance_track`, whose `cmd_advance_track` ignores payload and reads the current track.)
- **Regression test (`tests/web_v2_fame_dom.mjs`)**: added a check that a `join_music` control on the Occupation mount confirms and dispatches `join_music {role_id: "bedroom_musician"}`. Verified it **fails** (non-zero exit) with the adapter line temporarily removed and **passes** with it restored.

## Tests

- `node tests/web_v2_fame_dom.mjs` — **45 checks passed**.
- `node --check web/static/adapter.js` and `git diff --check` — clean.

## Real-engine browser verification (headless Chromium via CDP, real `GameService` save)

Seed 11, Maya Reed (age 21, Australia), temp save dir (deleted after run). Joined through the **real Occupation UI** (tile click → M5 confirm → command → refreshed projection), then played one gig through the UI.

On-track `#v2MusicMount` card (`#v2fm-music-controls`) rendered **13 tiles** from C's live `fame_specs`:
- `join_music` ×5: all disabled with verbatim reason `you're already on the track — quit first`.
- `advance_track`: `Break through as Open Mic Regular`, disabled with verbatim `not ready yet — build your instrument skill and gig experience`. (`advance_track` is now registered in dispatch — `rule_actions.py:7517`, other agent's concurrent work.)
- `quit_music`: `Step away from Bedroom Musician` (enabled).
- `hire_manager`: `Hire a manager ($500 signing fee)` (enabled).
- `play_gig` ×5: busking through higher gigs with engine gating; clicking an enabled gig + confirm succeeded (Fame summary then read `1 gig played`).

Fame screen `#v2fm-track` on-track: **0 action tiles**; projected summary verbatim (`Bedroom Musician — level 1/5`, `1 gig played`, `Next: Open Mic Regular (not ready)`, `your playing isn't ready for that step yet`) + `Open Occupation` shortcut. Clicking the shortcut returned to Occupation with `#v2MusicMount` controls live. Horizontal overflow (`scrollWidth - innerWidth`) = **0** at both 390x844 and 320x568. Console errors: **0**; uncaught exceptions: **0**.

Screenshots in `docs/collab/M11/`:
- `kimi-b-fix-r1-occupation-ontrack-390x844.png` — Occupation music card on-track: joins, Break through (advance), quit, manager, gig.
- `kimi-b-fix-r1-occupation-ontrack-320x568.png` — 320x568 top of the same card, no overflow.
- `kimi-b-fix-r1-occupation-quitgigs-320x568.png` — 320x568 scrolled to Break through / Step away / Hire a manager (also shows header subtitle raw id).
- `kimi-b-fix-r1-fame-summary-390x844.png` — Fame track card: summary + shortcut, zero control tiles.
- `kimi-b-fix-r1-evidence.json` — machine-readable DOM assertions from the run.

Out-of-scope note for A (finding #1 territory, visible in screenshots): the header/job subtitle still shows raw `bedroom_musician` id because careers projection labels are A's finding #1.

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Tests use REAL objects (real GameService save + real Chromium DOM); mocks only in the node DOM shim suite.
- [x] Each fix has a test that FAILS without the fix (adapter `role_id` line removed → DOM check exits non-zero; restored → passes).
- [x] Randomness: UI change uses no RNG; browser run used fixed seed 11.
- [x] Inputs are validated: server validates `role_id` (`invalid_input` typed refusal); adapter now supplies it from C's spec verbatim.
- [x] Money: no money logic changed (N/A to ledger; UI renders `known_costs`/labels verbatim).
- [x] Identity: commands addressed by game_id/person state; UI sends spec ids only.
- [x] Save/load: projection-only UI; reload survival by construction (no new persisted fields).
- [x] Shown costs and eligibility match what is actually applied: verbatim `enabled`/`reason` from C's specs, no client gates.
- [x] Age/state gates: enforced server-side; UI only renders advertised disabled reasons.
- [x] No soft-locks: free quit (`quit_music`) always enabled on-track; Fame shortcut never traps.

Hygiene
- [x] Only files I own (`web/static/adapter.js`, `tests/web_v2_fame_dom.mjs`, status row, M11 report/screenshots) were edited. Concurrent edits to `src/menus/rule_actions.py` / `tests/test_rules_fame_actions.py` and D's evidence files left untouched. Shared files re-read before editing.
- [x] No probability or balance changes.
- [x] Focused DOM suite run after change (no Python logic changed; hash-seed suite N/A).
- [x] UI (B): buttons keyboard-focusable, phone widths have zero horizontal overflow, contrast inherits existing v2fm theme tokens; people avatars unchanged (no person cards added).
- [x] Regression test forces the exact `join_music` dispatch path directly, never a random roll.
