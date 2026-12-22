# Kimi B (t12) — M12 Batch 2 (yearly life): duty controls, finances/estates card, scrutiny decisions & modal stacking

Status: **ALL 3 B Batch 2 items implemented and verified PASS** — real Chromium at **390×844 and 320×568** against **real `GameService` over HTTP with NO bridge server, NO fetch interception, NO injected page scripts and NO test hooks in production code**. **No commit.** Only B-owned files edited. Ruling 14's numbers live only on the server (`src/game/features/royalty/state.py`: `DUTY_BUDGET_ADULT = 3`, `ALLOWANCE_BY_OFFICE = {"sovereign": 30000, "consort": 8000}`, approval start 50); B renders A's projected lines/amounts and C's spec text verbatim and computes nothing.

A's Batch 2 engine and C's Batch 2 command/spec handlers landed during this pass and were used **for real**: `royalty_specs` emitted live `royal_duty` and `royal_rest` specs, and real HTTP `GameService.command` ran `royal_duty`, `royal_rest`, `age_up` (coordinator royalty annual hook) and `resolve_decision`.

## Files touched (all B-owned)

- `web/static/features/royalty/royalty.js`:
  - `mountRoyalty` adds three Batch 2 cards in order after Identity: **Duties** (`#v2ry-duties`), **Finances/estates** (`#v2ry-finances`) and, after Succession, **Scrutiny** (`#v2ry-scrutiny`) — Batch 1 cards and the Polish behaviour are unchanged.
  - Card-scoped confirm ownership: `openConfirm(a, cardKind)` stores `cardKind` and `originCardId` on `pendingConfirm`; the confirm panel now renders inside **Duties** when triggered by a duty/rest tile and inside **Succession** when triggered by a name-heir tile (previously all confirms lived in the Succession card). Cancel/post-success focus fallback uses the originating card (`findById(originCardId)`).
  - `specFocusKey` extended for `duty_id` and `royal_rest`; duty tiles carry `data-duty-id` (`royal_rest` tile gets stable `#v2ry-rest-tile`), so repeated `royal_duty` ids never collide for focus restoration or QA selectors.
  - `known_costs` in confirm renders **C's `label` verbatim** (no client formatting of non-money numbers with `$`), or plain `"No monetary cost."` when `known_costs` is empty.
  - `mountRoyalty.update()` now clears any open `pendingConfirm`/`confirmError` when `state.pending` is present (see "Bug found" below).
- `web/static/features/royalty/royalty.css` — unchanged this batch (Batch 1 classes `.v2ry-card`/`.v2ry-tile`/`.v2ry-confirm`/`.v2ry-block[hidden]` reused; `.v2ry-tile-desc` shows `description` on duty tiles).
- Tests: `tests/web_v2_royalty_dom.mjs` updated for card-scoped links + Batch 2 card checks (now **55 checks**).
- Evidence: `docs/collab/M12/kimi-b-b2-evidence.json` + 10 `kimi-b-b2-*.png` screenshots.

## Item 1 — Duty tiles + confirmations — PASS (no bridge, real commands)

- Card ids/structure for D:
  - `#v2ry-duties` (card, `data-ry-card`), `#v2ry-approval` (renders A's `approval.line` verbatim — real `"Public approval 50/100 (Trusted)"` before duties), `#v2ry-duty-budget` (renders A's `duties.line` verbatim, e.g. real `"3 of 3 duties remaining this year."`, plus `conflict_line` when non-null), `#v2ry-duty-tiles` (spec tiles), `#v2ry-rest-tile` (single `royal_rest` tile).
  - Tiles are ONLY `a.id === "royal_duty"` or `a.id === "royal_rest"` from `state.actions` — exact set placement, never client eligibility. Duty tiles show `label` and C's verbatim `description` on the tile face (C's copy carries real effects such as `"approval +3, stress +2"` and age supervision copy), `reason` verbatim in `.v2ry-reason` when `enabled === false`.
- Confirm panel opens **inside `#v2ry-duties`** (asserted zero `.v2ry-confirm` in `#v2ry-succession`), renders `description` verbatim, `limits` verbatim (C's `"uses one yearly duty slot"`, `"no monetary cost"`), `known_costs` labels or `"No monetary cost."`, Confirm/Cancel native buttons and `busy` lock. Confirm payload for `royal_duty` is `{duty_id}` only (adapter `assetPayloadOf` branch drops any non-duty inline fields) and `{}` for `royal_rest`.

Real browser evidence (adult sovereign, real A `budget = 3` per ruling 14):
- Initial DOM tile count (`9`) equalled exact server count of advertised `royal_duty` + `royal_rest` specs (`8` duties + `1` rest). Approval/budget lines matched A's `royalty_view` verbatim.
- First duty: Cancel left server `remaining` at **3** (zero command mutation) and restored `document.activeElement` to the originating duty tile (`dataset.dutyId` exact match).
- Performed **3 duties via real UI clicks + Confirm** (`GameService.command` over real HTTP): budget went `3 → 2 → 1 → 0` (`duties.line` updated verbatim to `"0 of 3 duties remaining this year."`), approval changed from server deltas. At budget 0:
  - **Every `royal_duty` tile was disabled** and its `.v2ry-reason` text was **byte-equal** to that spec's server `reason` (`"you have completed your royal duties for this year; next year brings a fresh budget"`).
  - **Rest remained enabled** at budget exhaustion (A's rest is separate from duty slots, matching ruling 14 / spec copy).
  - Clicking a disabled duty tile opened **no** confirm panel (native `<button disabled>` behaviour in real browser).
- Real **rest** Confirm → real `royal_rest` command (`A.rest`): rest tile became **disabled** with `.v2ry-error`-free verbatim reason `"you have already taken your rest this year"` — DOM reason **byte-equal** to server spec reason (Claude's "exhausted rest disabled" requirement). Duty specs still disabled at budget 0.

## Item 2 — Finances / allowance / crown estates distinct from private assets — PASS (no bridge)

- Card ids for D: `#v2ry-finances` (card), `#v2ry-allowance` (allowance block), `#v2ry-estates` (estates block), `#v2ry-estate-rows` (rows container; each row `div.v2ry-estate-row` with `data-asset-id` attribute only).
- **Allowance:** renders A's `allowance.line`, `last_payment_line`, `next_year_line` **verbatim**. Uses shared `formatMoney(allowance.amount)` with static `"Annual amount: "` label ONLY when `line` does not already include the formatted figure (so A's `"Annual household allowance: $30,000"` line is not repeated). `next_year_line` is A's verbatim seam eligibility text — zero client forecast.
- **Crown estates:** renders A's `estates.service_label`, each row's `label`, `use_line`, `residence_line` verbatim and `current_value` formatted via `formatMoney` (`"Current value: $290,000"`), plus A's `private_note_line` verbatim (`"Office-use crown estates never count as personal net worth or inheritables."`). When `rows` empty shows one honest muted line. **Zero `<button>` and zero `[data-action-id]` elements exist inside `#v2ry-estate-rows`** — crown estate rows have no sell, mortgage, pledge, insure or bequest controls at all.
- **Separate private link:** `"Open private Assets"` link button sits **outside** the estate rows and calls `hooks.navigate("assets")` (existing Assets tab). Verified in browser: click leaves Royal Household to private Assets and browser **Back** restores Royal Household.
- Real payment & isolation evidence:
  - A real `age_up` command through the real coordinator royalty hook paid the allowance **once** and posted **ledger delta = 1** leg; A's real `last_payment_line` became **`"Last paid $30,000 at age 26."`** and duty budget reset to `3 of 3` — all three strings rendered verbatim in `#v2ry-allowance` (screenshot).
  - A's `sync_catalogue_estates` created **2** real crown estates per C's `estates.json` (`Vaelen Hall` value `$290,000` and `Pinewatch Lodge` value `$150,000`, combined **$440,000**) — all rows rendered verbatim from A's projection. Independent server spot check on the same setup: combined crown estate value `$440,000` vs `state.assets.net_worth` **`0`** — **crown estates are excluded from personal net worth**.

## Item 3 — Scrutiny card + scrutiny pending decisions over the panel (M11 modal stacking) — PASS

- Scrutiny card ids: `#v2ry-scrutiny` (card), `#v2ry-scrutiny-lines` (container of A's verbatim `scrutiny_summary.lines[]` strings, or one honest muted line when empty). Includes plain static chrome copy separating scores: `"Public approval for royal duties is separate from social-media followers and M11 fame reputation."` (and A's own `scrutiny_summary` lines also state that distinction). `"Open Fame"` button (rendered only when `hooks.openFame` is a function and `state.fame` is present) calls `hooks.openFame()` — verified to open `#v2FameOverlay` with Royal Household hidden, and browser Back restores Royal Household.
- **Modal stacking preserved from M11 (no z-index hacks):** `royaltyOverlay` was already in `closeV2Panels()` and `applyPendingPause()` (from Batch 1), so M11's `openDecisionModal()` (`closeV2Panels()` at `game.js:1177`) and `v2Apply` post-dispatch pending guard (`game.js:105`) automatically close Royal Household so `#modal` (z50) is on top, while `.v2-person-host` (z110) keeps its intended layering above the modal. Also `mountRoyalty.update()` drops any open action confirm when `state.pending` appears so no stale action confirm remains behind/after a resolved decision (see below).

Real browser evidence (disclosed **template-source** fixture only — see note below — with **100% real** `EventEngine.instantiate3` serve-time gating and **100% real** HTTP `resolve_decision` resolution):
- **Over LIVE-OPEN Royal Household (no reload):** with Royal Household open on screen we wrote a real pending decision into `env.pending` and clicked a still-visible candidate Confirm button on that open panel → the real server returned real **409 `pending_decision`** → `game.js`'s real `pending_decision` branch called real `loadGame()` → `render()` called real `openDecisionModal()` → Royal Household closed (`ovHidden: true`) and `document.elementFromPoint` at the option centre landed **inside** the modal (`hitIn: true`).
- **Real scrutiny resolution through C and A:** clicked `"Publish a calm factual note"` in the real modal (`.v2e-option`) and `"Continue"` on the outcome popup → real HTTP `resolve_decision` ran C's v3 resolver → C's `_royalty_domain` `scrutiny_start` op → A's `start_royal_scrutiny` → created a **real M11 active scandal** in `state.fame.scandals` (`active: true`, label `"Cropped palace photograph story live"`) and produced A's real `royalty.scrutiny_summary.lines` (1 line: `"Active scrutiny: Cropped palace photograph story live (severity 1). Free recovery through an M11 apology or time remains available; public approval is tracked separately from M11 reputation."`).
- Reopening Royal Household rendered that exact A line **verbatim** in `#v2ry-scrutiny` (`sc_lines` substring assertions all true) with no leftover name-heir confirm panel above it (clean screenshot verified visually).
- **Over HISTORY-RESTORED `{panel:"royalty"}`:** served a second pending with `{panel:"royalty"}` in browser history and reloaded — at **390×844** and **320×568** `#v2RoyaltyOverlay.hidden === true` and `elementFromPoint` inside the option/modal (`hitIn: true`), screenshots taken.

**Disclosed fixture boundaries (honest PASS/FAIL/PENDING separation):**
- All command paths tested (`royal_duty`, `royal_rest`, `age_up`, `resolve_decision` for name-heir? not used here — for scrutiny option) ran **real** server `GameService.command` with zero bridge/interception.
- Initial state fixtures on the envelope: `player.age = 25`, sovereign office assignment (`kingdom.sovereign_id = player`, `regency = False`), 2 canonical sibling `Parent` rows via `graph_mod.add_parentage` + A's `_member_row` (so default line isn't empty), and `eng.sync_catalogue_estates` (A's real estate sync). None of these are command bridges.
- **Item 3 template source:** C's M12 event JSON files are not yet present in `src/game/content/events/` at run time (no `m12_*.json` file on disk yet), so the served v3 event **template dict** was a disclosed inline deep-copy of `m11_sca_rumour` carrying a real `effects.royalty: {op: "scrutiny_start", kind: "tabloid", label: ..., severity: 1}` domain effect (original title/text/choices, free `"Let it pass quietly"` alternative included). `EventEngine.instantiate3` ran C's **real** serve-time `royalty_op_eligibility` gate and HTTP `resolve_decision` ran C's **real** `_royalty_domain` + A's **real** applier. Proof of authored C M12 event reachability belongs to C/D's content/journey tasks once their JSON files land — B's claim here is strictly the UI/panel stacking and real resolver integration.

## Bug found during visual review and fixed in B files

On the first pass's `kimi-b-b2-scrutiny-after` screenshot I saw a **stale open name-heir confirm panel with old error text** above the Scrutiny card. Cause: the deliberate pre-pending 409 trigger opened a candidate confirm and submitted it while a decision was pending; `game.js` closed the overlay on `loadGame()`, but cached `royaltyHandle` kept `pendingConfirm` in memory, and `openRoyaltyPanel` re-opened with `update()` after resolution, showing the stale confirm and its error.
- Fix (`royalty.js`): `mountRoyalty.update()` clears `pendingConfirm`/`confirmError` whenever `hooks.getState().pending` is truthy. Added a DOM regression test (`update()` while `state.pending` clears open confirm). Re-ran the full no-bridge script: 14/14 PASS and visually confirmed clean `kimi-b-b2-scrutiny-after-390x844.png`.

## Tests run

- `node tests/web_v2_royalty_dom.mjs` — **55 checks pass** (Batch 1 + Polish + 16 Batch 2 card/confirm/payload/estate-separation/pending-cleanup checks).
- All **19** `tests/web_v2_*_dom.mjs` suites pass.
- Python focused: `test_web_m12_royalty` + `test_web_b1` + `test_web_v2_back` + `test_game_m12_royalty` → **37 tests OK**; `test_web_m12_royalty` alone **OK under `PYTHONHASHSEED=0, 1, 42`**. `node --check` clean on `royalty.js`; `git diff --check` clean.

## Browser evidence (`docs/collab/M12/`)

Machine-readable: `kimi-b-b2-evidence.json` (`all_pass: true`, **14/14** checks, every screenshot `doc_overflow: 0` and `overlay_overflow: 0`, 0 console errors, 0 exceptions).

- `kimi-b-b2-duties-390x844.png` and `kimi-b-b2-duties-320x568.png` — initial Duties card: real approval line, `3 of 3` budget, C's duty tiles with verbatim effect copy.
- `kimi-b-b2-duties-exhausted-390x844.png` and `kimi-b-b2-duties-exhausted-320x568.png` — after 3 real duties: all duty tiles disabled with C's exact budget reason.
- `kimi-b-b2-finances-390x844.png` and `kimi-b-b2-finances-320x568.png` — allowance lines (incl. real `Last paid $30,000 at age 26.`) and 2 crown estates with use/residence/value + private-distinction lines + separate `Open private Assets` link; 0 estate action buttons.
- `kimi-b-b2-scrutiny-after-390x844.png` and `kimi-b-b2-scrutiny-after-320x568.png` — Scrutiny card after real scrutiny resolution: A's verbatim active-scrutiny line and `Open Fame` link (clean — no stale confirm).
- `kimi-b-b2-scrutiny-modal-390x844.png` and `kimi-b-b2-scrutiny-modal-320x568.png` — real scrutiny decision modal visibly on top over restored Royal Household (closed underneath).

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Real `GameService` commands and real browser actions prove the feature paths; only event template source and initial kinship/office state fixtures disclosed; DOM shims only in unit suite.
- [x] Fix verified by failing-first visual evidence: stale confirm after pre-pending 409 captured in first screenshot, fixed in `update()`, new DOM test fails without guard (would leave confirm open), browser re-run clean.
- [x] Randomness: no client RNG or math; real server seeded RNG for life/duties/events; bridge none.
- [x] Inputs validated: B sends exact frozen payloads (`royal_duty {duty_id}` only, `royal_rest {}`, `resolve_decision` standard ids/inputs); typed 409 handled verbatim without mutation.
- [x] Money: allowance rendered via shared `formatMoney` / A's verbatim `$` lines; allowance credit measured directly as **ledger delta = 1 leg** for the year's payment; crown estates excluded from personal controls and measured excluded from personal net worth (server `net_worth` 0 vs $440,000 office estates); duty/rest `no monetary cost` per C's specs.
- [x] Identity: `duty_id`, `person_id` strings for data/focus keys only; raw ids never rendered as text (estate `asset_id` in `data-asset-id` attribute only, never innerText).
- [x] Save/load: reload tested for panel state, cooldown parity (B1) and history-restored `{panel:"royalty"}` modal stacking; all projection-only.
- [x] Shown costs/eligibility match dispatch: all `enabled`/`reason` rendered verbatim from C's live specs and matched post-command DOM to fresh server specs exactly; `description` and `limits` shown verbatim.
- [x] Age/state gates: enforced server-side by A's `eligibility` and command recheck; B never enables a disabled spec and never filters specs to hide server decisions.
- [x] No soft-locks: free rest available until its once-year cap, free cancel on every confirm, exhausted reasons explain next-year reset verbatim, scrutiny recovery stays in real M11 modal with `Decide later` option (visible in modal screenshots), `Open private Assets` and `Open Fame` links have working Back paths.

Hygiene
- [x] Only B-owned files edited (`web/static/features/royalty/{royalty.js,royalty.css}`, `tests/web_v2_royalty_dom.mjs`, report/screenshots/evidence, own status row). A/C engine files and contracts untouched and read fresh before aligning.
- [x] No probability, balance or ruling-14 constant changes (B renders server values only).
- [x] `test_web_m12_royalty` run under 3 `PYTHONHASHSEED` values; all 19 DOM suites and 37 focused Python tests pass.
- [x] UI (B): native `<button type="button">` everywhere, visible focus outline tokens, focus moved into confirm and restored to originating duty tile on Cancel, keyboard testable, zero phone horizontal overflow at 390 and 320, text labels in addition to disabled styling, contrast inherits theme tokens (`#b91c1c` on white for `.v2ry-reason`/`.v2ry-error` > 4.5:1); avatar presentation from Batch 1 unaffected (and visible beside names).
- [x] Rare paths forced deterministically (budget exhausted by exactly 3 real commands, rest used once for exhaustion, candidate not needed, pending served deterministically for modal tests, `renounced`/pending states set explicitly) rather than relying on chance rolls.
