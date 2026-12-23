# M13 Stage 1 — Kimi B (web) check against real code (2026-12-22)

Section B of `02-contracts.md` verified against `web/` and `tests/`. No code changed.

## 1. Seams (exact, with file:line)

### Creator — "Starting year" select
- Royal origin select: `web/static/creator.html:66-72` (`<select id="royalOrigin">`, inside the Identity tab form).
- Its population + submit logic: `web/static/creator.js:368-403` (fetch `/api/royalty-kingdoms`, writes `profile.royal_origin` at `creator.js:361-364`).
- New endpoint must be added next to `web/server.py:451-453` (`/api/royalty-kingdoms` pattern: a `GET` route returning `_json(...)` from an engine helper — A/C owns the helper).
- Submit: `profile` is POSTed to `/api/games`; the server copies known fields in `web/server.py:595-601` (`royal_origin` handled at line 600-601). `world_start_year` will need the same pass-through there — **flag to Claude: server.py is mine (web owner), the profile key is A's `_new_game` contract; I can add the two lines myself once the key name is frozen.**
- Placement: a new `<label class="field">` beside the Royal origin field in `creator.html`, populated by a new function mirroring `setupRoyalOrigin()` in `creator.js`.

### Header — year at 320/390/1280
- Header rebuilt as documented. Structure in `web/static/v2/shell.js`: `topRow` (back btn, namerow with name + age chip, cash) at `shell.js:106-141`, `subRow` with `subEl` at `shell.js:142`, fame chip on its **own third line** at `shell.js:127-134` (M11 ruling 6).
- Subtitle content built by `headerSubtitle(state)` at `shell.js:52-75`; rendered each refresh at `shell.js:640`.
- CSS: `.v2-header-sub` (`web/static/v2/theme.css:163-172`, 12.5px, ellipsis via `-webkit-line-clamp: 2`); `.v2-header-row` flex rules at `theme.css:173-187`; ≤360px overrides at `theme.css:754-766` (gap 6px, name 15px, cash 15px).
- Cash ($98,765,432 → compacts to `$98.7M` via `headerMoney`, `shell.js:77-85`) lives on the **top** row, not the sub row — the sub row has room for the year.
- Fame chip is a separate line (`id` column is `display:block`-ish stack: `topRow`, `subRow`, `fameChip` appended at `shell.js:144`), so a third/fourth element does not push cash off screen; header height is measured by a `ResizeObserver` into `--v2-header-h` (`shell.js:464-469`), so an extra wrapped sub line is safe for panels below.

### World panel (⋯ menu, Justice-style overlay)
- More routes list: `shell.js:30-40` (`MORE_ROUTES`). Adding `{ id: "world", label: "World" }` here is the entry.
- Dispatch chain: `shell.js` menu button → hooks (`onJustice` etc. registered at `game.js:1874-1889` in `ensureV2Shell`) → `openV2PanelDispatch` at `game.js:1861-1872` → `openJusticePanel(anchor, true)` pattern at `game.js:1867`.
- Justice overlay host: `#v2JusticeOverlay` (in `game.html`, hidden host); mounted as feature module `{ key: "justice", hostId: "v2CrimesMount", path: "/static/features/justice/justice.js" }` at `game.js:332-334`; overlay element listed in the "keep visible during pending" selector at `game.js:431`.
- "Sits under the header so Back stays visible" is real: header is `position: sticky; z-index: 25` (`theme.css:123-126`), above feature panels (z 21), and panels are top-offset by `--v2-header-h` (`shell.js:463-469`). A World overlay cloned on `#v2JusticeOverlay`/`v2CrimesMount` gets this for free.
- Visibility gating: Justice/Fame menu buttons are hidden until `state.justice` / `state.fame` project (`shell.js:672-680`). World must do the same on `state.world` (pre-M13 saves → hidden; A's `world_view` may always project after migration — flag for A: decide "always present after migration" so the menu entry never flickers).
- Close-all logic: `closeV2Panels(except)` at `game.js:132` and history-aware overlay back at `game.js:186-192` — World must be added to both (pattern identical to justice).
- Layout rules in force, confirmed: `.v2-scroll` owns scroll + bottom padding (`theme.css:109-118`) with `gap: var(--v2-gap)` on the screen container (`theme.css:532`); no module margins between cards (`.v2h-dead` at `theme.css:534` is the sanctioned exception).

### reason_line at quote points
- Server text is rendered verbatim by convention: assets 409 refusal pattern at `web/static/features/assets/assets.js:14` and `assets.js:419`; business quote rows at `business.js:449-464`.
- Where the World reason line will surface:
  - **Homes/rent**: `web/static/features/assets/assets.js` (home buying / renting cards — the exact offer rows are built there; I will pin file:line for the offer rows in Stage 2 once A's `offer_price` shapes the payload).
  - **Jobs**: `web/static/features/careers/careers.js:150-161` (hero salary) and `careers.js:277` (job list rows show `row.salary`).
  - **Business demand/market drift**: `web/static/features/business/business.js:403-464`.
- Contract note: the projection (`world_view`) carries one `reason_line`; per-quote variant text ("Downturn: new salaries 10% lower") likely needs the reason text attached **at the offer site** (C's specs / A's `offer_price` payload), not only globally in `world_view`. Section A's snapshot has a single `reason_line` — **flag to Claude/A: confirm quote payloads (job offer, home quote) each include the reason string, or B renders the global line everywhere.**

## 2. Contract errors / gaps found
1. `GET /api/world-start-years` route shape is fine but the server pass-through of the chosen value into the new-game profile is not mentioned; it lands in `web/server.py:595-601` (web-owned) — need the frozen key name (`world_start_year` per §A `_new_game`) confirmed in the contract.
2. Contract says header year "joins the subtitle row or age chip **without crowding**" but gives no fallback when the subtitle is long (royal title + country). Real behaviour: `headerSubtitle` truncates with 2-line clamp, so appending " · 2041" can push the job label to clamp earlier. Proposal (Q4 answer below) avoids this by making the year a **leading** chip-like span in the sub row.
3. Contract's "same overlay pattern as Justice" undersells the wiring: a new panel touches `MORE_ROUTES`, shell hooks registration, `openV2PanelDispatch`, `closeV2Panels`, the pending-decision visibility selector (`game.js:431`), and possibly `v2Push` history restore (`openV2PanelDispatch` callers). Worth one line in the frozen contract listing these five touch points so reviewers know the blast radius.
4. Contract test names: `tests/web_v2_world_dom.mjs` and `tests/test_web_m13_world.py` — consistent with existing `tests/web_v2_*_dom.mjs` + `tests/test_web_v2_*.py` pairs (confirmed both exist for justice/fame/etc.). No error, just confirming the harness patterns exist to copy (`tests/web_v2_justice_dom.mjs` is the template).
5. Nothing in §B covers **continue-as-child** showing the same world year in the header — trivial (year comes from state, not the person), but the contract's "succession keeps it" (ruling 1) deserves a web assertion in `test_web_m13_world.py`: after `continue_as`, header year unchanged.

## 3. Open question 4 — where the year fits at 320px

**Answer: as a short leading span inside the subtitle row (`subEl`), before the job/status text.**

Rationale from the real code:
- The sub row (`theme.css:163-187`) is the only row with spare capacity at 320px: top row carries name + age chip + compacted cash (`$98.7M` at 15px, ≤360px rule `theme.css:758`); the fame chip is already a third line, so a fourth line is not introduced.
- A 4-digit year ("2041") at 12.5px ≈ 26px + separator; with the sub row's `flex: 1 1 auto; min-width: 0` and 2-line clamp, the year survives while the job label wraps/clamps — it is never ellipsized away because it is first.
- Format: `<span class="v2-header-year">2041</span>` + separator, styled `font-weight: 900; opacity: .85` to read as a chip without taking chip padding. No CSS layout change needed; only a small rule in `theme.css` near `.v2-header-sub`.
- Sub row currently renders `headerSubtitle(state)` plain text; change is: if `state.world`, prepend `world.year + " · "` (or the span equivalent) in `headerSubtitle` / the `subEl` render at `shell.js:640`.
- Age-chip alternative rejected: the age chip (`v2-header-age` at `shell.js:123`) is a styled control next to the name on the top row; putting "Age 25 · 2041" there collides with long names at 320px (name has `flex: 0 1 auto` ellipsis at `theme.css:154-162`, and the name wins the shrink fight).

Mock-up screenshot: not attached — M12 is mid-commit and `tools/browser_check.py --help` hung when probed; producing a live mock against a moving M12 build risks false evidence. The analysis above is from the frozen CSS/JS; I will attach real 320/390/1280 screenshots (long name, $98,765,432, fame chip) in Stage 2 batch 2 when the header change lands, using the feel-screens tooling.

## 4. Build order (Stage 2, small batches)

1. **B1 — creator start year.** `creator.html` field + `creator.js` population from `/api/world-start-years`; `server.py` pass-through line once A freezes the key. Verify: creator dom test (`web_v2_world_dom.mjs` part 1) + POST profile contains the field.
2. **B2 — header year.** `shell.js` subtitle prepend + one `theme.css` rule. Screenshots at 320/390/1280 (long name, big cash, fame chip) reviewed by eye; `test_web_m13_world.py` asserts year text present and unchanged across `continue_as`.
3. **B3 — World panel.** `MORE_ROUTES` entry, host `#v2WorldOverlay` in `game.html`, `features/world/world.js` module (current condition, reason line, history newest-first, friendly empty state), wiring in `openV2PanelDispatch` / `closeV2Panels` / pending selector / shell hooks. Dom test part 2.
4. **B4 — reason lines at quotes.** Render quote-site reason strings verbatim in `careers.js`, `assets.js`, `business.js` offer rows once A/C confirm payload shape (gap #2 above). Dom test part 3 + screenshots.
5. **B5 — full journey sweep.** Undo/redo, reload mid-decision, succession, three feel screenshots; update `00-STATUS.md`; hand to Codex review.

Each batch ends with its focused tests green and `git diff --check` clean. Waits: B1 needs A's `world_start_year` key + the start-years endpoint live; B3 needs `state.world` projection; B4 needs the quote-payload reason string decision.

## 5. Standing checks
- Branch: `dev`. No files outside `docs/collab/M13/` touched in Stage 1.
- One open item for Claude to arbitrate: quote-payload reason strings (gap #2) and the five-touch-point panel wiring note (gap #3).
