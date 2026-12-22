# Kimi B (t12) — M12 Batch 1 (identity): creator origin, Royal Household shell, succession/name-heir views

Status: **B's three Batch 1 items implemented and verified PASS** (DOM + real HTTP + real Chromium at **390×844 and 320×568**). **No commit.** Only B-owned files edited.

**Engine cross-owner status (PENDING, not a B failure — reported, not fixed by B):** while testing, A's `royalty_view`, `designation_candidates`, `effective_successor` and C's `creator_kingdom_options()` were live and used **for real**. A's package export **`eligibility`** and designation command applier/dispatch were **not yet landed** (`src/game/features/royalty/__init__.py` lacks `eligibility`). C's `royalty_specs` checks `_ROYALTY_READ_SEAMS = ("membership", "eligibility", "designation_candidates", "royalty_view")` (`rule_actions.py:7659`) and therefore returned **`[]`** for all royalty specs. Consequently:
- Real end-to-end `GameService.command("royal_designate_heir", ...)` against A/C's own landed handler remains **PENDING A/C's landing of `eligibility` + command dispatch** — Claude should route this to A and C to confirm.
- Browser name-heir UI flows below ran with a **disclosed local fixture bridge outside the repo** (deleted after run): bridge specs used C's exact Option A templates fed by A's **real** `designation_candidates` and were merged into `available_actions` by a **CDP-only page `fetch` wrapper** (zero test hooks in production code). Bridge command responses wrote A's frozen `designation` record onto the **real** `GameService` envelope (`svc._save`) and returned **real A `get_state`** — so `designation`, `effective_successor` (`basis: "designated"` vs `"default"`, `basis_label`, `fallback_reason`), default `succession` order and `designation.reason_line`/`label` rendered by the browser were all computed by **A's real projection**.
- The creator origin path needed **no fixtures at all** and ran 100% on the real server, real C catalogue, B's HTTP whitelist and A's real origin initializer.

## Item 1 — New-life creator royal-born origin — PASS

Files: `web/static/creator.html`, `web/static/creator.js`, `web/server.py`.

- `creator.html`: added `<label class="field" for="royalOrigin">Royal origin (optional) <select id="royalOrigin">` right after `#country`, plus static explanation (`#royalOriginNote`) that royal birth enters the family line and does **not** make the player the reigning sovereign (B1), and a `<p id="royalOriginSummary" hidden>` for the selected kingdom's server summary. No special-mode selector or paywall.
- `web/server.py`:
  - `GET /api/royalty-kingdoms` (`_royalty_kingdoms()` + `_handle_get` route) calls C's `creator_kingdom_options()` lazily and returns its list JSON (mirrors `/api/catalog`'s list convention; returns `[]` on unavailable module so ordinary creator never breaks).
  - `POST /api/games` profile whitelist: kept existing 7 keys unchanged; adds `profile["royal_origin"] = payload["royal_origin"]` **only when non-None**. Ordinary profiles therefore stay byte-identical (no `"royal_origin": None` key injected — important for A's creation fingerprint).
- `creator.js`: `loadRoyalOrigins()` appends default `<option value="">Ordinary life (no royal origin)</option>` plus one option per C row (`label — house_label`), keeps `summary` map from server and shows selected `summary` verbatim on `change`; disables select (leaving default ordinary) if fetch fails/empty. `buildProfile()` adds `royal_origin: { kingdom_id: royalSel.value }` **only when non-empty**. Retry-stable `sessionStorage` `{profile, request_id}` snapshot logic is untouched (verified existing structure: immutable snapshot reused on transport retry, cleared on 4xx/success).

Verification:
- Python HTTP (`tests/test_web_m12_royalty.py`, 3 tests) under `PYTHONHASHSEED=0/1/42` all **OK** (including unpatched live C endpoint now returning real C list + patched-source call check):
  - `royal_origin: {"kingdom_id":"aldenreach"}` forwarded through real HTTP into real `GameService.new_game` (spy delegating to real method) → real life created;
  - omitted and explicit `None` `royal_origin` → key **absent** in profile reaching `new_game`.
- Real Chromium on `/creator` at 390 and 320: **4 options** (default ordinary + 3 real C kingdoms), default value `""`, overflow 0; selecting `aldenreach` shows C's `summary` verbatim (`"A restrained northern royal house..."`); real click on **Start life** → real POST → real A `initialize_royal_origin` → browser navigates to `/game` with a real saved game whose `state.royalty.identity.kingdom_id === "aldenreach"`.

## Item 2 — Royalty household shell — PASS

Files: `web/static/features/royalty/royalty.js` (`mountRoyalty`), `royalty.css`, `web/static/game.html` (stylesheet link), `web/static/v2/theme.css` (`.v2ry-overlay` + `[hidden]`, z105), `web/static/v2/shell.js` (`MORE_ROUTES` `royalty` `"Royal household"`, `royaltyMenuBtn.hidden = !state.royalty`), `web/static/game.js`.

- `game.js` panel plumbing (mirrors Fame's dynamic-overlay pattern):
  - `#v2RoyaltyOverlay` (`.v2ry-overlay`, z105) dynamically created with child mount **`#v2RoyaltyMount`** (exact frozen mount id); `openRoyaltyPanel(anchor, fromHistory)` guards on `state.royalty`, uses `v2Push({panel:"royalty", ...})`, `closeV2Panels("royalty")`, lazy-imports `/static/features/royalty/royalty.js`, mounts `mountRoyalty` once and `update()`s subsequently, supports `#v2ry-<anchor>` scroll, calls `applyPendingPause()`.
  - Registered in `openV2PanelDispatch` (`return openRoyaltyPanel(anchor, true)` — prevents double-push and makes Back-from-legacy round-trip work), `closeV2Panels(except)` (incl. `"royalty"` key), `isV2PanelOpen()`, `applyPendingPause()` selector, live refresh in `render()` (`royaltyHandle.update()`), `shellHooks.openRoyalty`, and shell `onRoyalty` opt.
  - Generic Activities safety: added `a.category !== "royalty"` to `renderActions()`'s `general` filter so no royalty spec can be fired by generic one-click `onAction` (which sends `{}` without confirm).
- `adapter.js`: `royalty: raw.royalty || null` pass-through; action-id-keyed `assetPayloadOf` branches at the **top** (before generic early-return `person_id`):
  - `royal_designate_heir`: `{confirmed: a.confirmed !== undefined ? a.confirmed : true}` + `person_id` included via `hasOwnProperty` (preserves **explicit `person_id: null`** for revoke);
  - `royal_abdicate` / `royal_request_return`: `{confirmed, kingdom_id}` per inline fields; `royal_household_visit`: `{kingdom_id}`; `royal_duty`: `{duty_id}` only; `royal_rest`: `{}`.
- `mountRoyalty(root, hooks)` returns `{update(), unmount()}` and reads `hooks.getState()` fresh each render; `unmount()` clears state and DOM.

Verified in real Chromium:
- `⋯` menu shows `Royal household` on real royal life, opens `#v2RoyaltyOverlay` (history `panel: "royalty"`); **ordinary uninvolved life has the menu button present with `hidden: true`** and `state.royalty === null`.
- Reload with overlay open restores the open overlay and persisted designation from server.
- Link `Open family tree` → Legacy overlay opens (royalty hidden) → browser `history.back()` **restores Royal Household** overlay (proves `openV2PanelDispatch` + `v2Push` round-trip).

## Item 3 — Title/family/succession views incl. name-heir card — PASS

All in `royalty.js` Batch 1 scope only (identity/title + succession/family; B2 duties/finances/scrutiny/exit controls intentionally **not** added — they belong to later released batches).

- **Identity card `#v2ry-identity`:** renders A's `identity` non-empty label strings verbatim in server order, skipping id keys/values (`kingdom_id`, `house_id`, `person_id` never shown); renders `regency` strings under a `Regency` subheading when non-empty (real `regency.line` null/empty stays hidden); honest line if nothing projected. (Real `office.holder_label` is rendered as a labelled `"Title holder: <holder_label>"` on the Succession card rather than an unexplained bare name.)
- **Succession card `#v2ry-succession`** — exact frozen selectors all present and tested:
  - `#v2ry-designation` placed as card intro: `designation.reason_line` verbatim when string, `label` as `"Designated heir: <label>"`, `reign_label` verbatim; skips null `reason_line` cleanly without rendering `"null"`.
  - `#v2ry-effective-successor`: `basis_label`, `label`, `fallback_reason` all verbatim from A.
  - `#v2ry-default-order`: vertical claimant rows (`data-person-id` per row, plus avatar via existing `renderAvatar`/`hooks.renderAvatar` with `position: relative` avatar box and `.v2ry-person-btn` native button); order is **never sorted/filtered by B**. Name, `relation_label`, `style_label`, `status_label` verbatim; `Minor` tag from `row.minor === true`; click calls `hooks.leaveToPerson(row.person_id)`.
  - `#v2ry-excluded` (only when A provides `excluded`): separate from default order, each with `data-person-id`, `name` and verbatim `exclusion_reason` (no `leaveToPerson` on dead/excluded rows).
  - Links: `Open family tree` → `hooks.openLegacy("tree")`, `Completed-life records` → `hooks.openLegacy("records")`, `Open Relationships` → `hooks.navigate("people")`.
  - Optional `history` card (`#v2ry-history`) renders `history[].text` verbatim when non-empty (supports ruling 6's office-vs-private explanation).
- **Name-heir controls (Claude Option A, strict C spec inventory):**
  - Filters `state.actions` only by exact `a.id === "royal_designate_heir"` — zero client candidate filtering or eligibility math; renders whatever C advertises verbatim.
  - Candidate tiles (`person_id` non-null) live inside `#v2ry-candidates` with `data-action-id` and distinct **`data-person-id`** (repeated command ids distinguished by payload target, plus `data-ry-focus` keys that include `person_id`). Revoke spec (explicit `person_id: null` by key presence) gets **`id="v2ry-revoke-heir"` + `data-revoke="1"`** outside the candidate list.
  - Tiles show label and (when disabled) verbatim `reason`; long `description` is **not** repeated on tile faces — frozen B puts `spec.description` verbatim inside the confirm panel (keeps multi-candidate 320px card compact).
  - When C advertises no `royal_designate_heir` specs: `#v2ry-candidates` shows one honest muted absence line and no revoke tile; read-only designation/effective successor info remains.
  - Own M5-dialect Confirm/Cancel panel: `action.description` **verbatim**, `known_costs` (or plain `"No monetary cost."` when empty for this free action), `limits`, default-preinitialized `confirmValues` merged after `assetPayload` (`Object.assign({}, action.assetPayload || {}, confirmValues)`), `busy` lock on buttons, `.v2ry-error` with `err.message` verbatim + `role="alert"` on typed refusal while panel stays open, `hooks.sendAction(action.id, payload, action.targetId)`.
  - **Focus management:** panel `tabIndex=-1` focused on open (after Confirm too on refusal); Cancel restores focus to the exact originating candidate tile by person-scoped key (or succession card fallback); post-success focus returns to same target if still present (else card). `update()` refreshes from server without closing an open confirm unexpectedly.

Real Chromium results (seeded real C catalogue + disclosed kinship fixture of two real `Parent` siblings via `graph_mod.add_parentage`/`_member_row` and sovereign-office fixture on the creator-born life):
- All claimant avatars rendered real `/api/render` portraits (`img` count = 3–4); default `order` `data-person-id` sequence matched server's A-projected order exactly; 3 candidate tiles all `data-action-id="royal_designate_heir"` distinguished by `data-person-id`; 0 revoke tiles before designation.
- Cancel: C `description` shown verbatim in confirm; server `designation` unchanged; `document.activeElement` restored to exact originating candidate tile (`dataset.personId` matched).
- Trusted CDP keyboard **Enter** on focused candidate tile opened confirm; Confirm click sent real POST payload (`{person_id, confirmed: true}` through `assetPayloadOf`) → real A `designation` active with `person_id` = target, `effective_successor.basis === "designated"` and label matching, current designee tile **omitted** from candidates, `#v2ry-revoke-heir` now present.
- Revoke via UI Confirm → real envelope `designation` null (`designation.active === false` on A's `royalty_view`) and `#v2ry-revoke-heir` removed from DOM.
- **Stale candidate typed 409:** opened confirm for candidate, externally set that member `renounced = True` (disclosed fixture trigger), clicked Confirm → bridge checked A's real `designation_candidates` (`eligible: False`) and returned HTTP 409 with message — B displayed exact server message verbatim inside `.v2ry-error` with panel still open and server `designation` still inactive (nothing mutated); Cancel closed cleanly. (Note: A's applier recheck itself is PENDING per cross-owner note above; bridge recheck proved B's 409 UI path and zero local order edits.)
- **Ineligible-at-current-state fallback:** designated candidate then externally set `renounced = True` → reloaded real A `royalty_view` computed `effective_successor.basis === "default"`, `basis_label = "Default primogeniture"`, `fallback_reason = "renounced their place in the line of succession"` — all rendered verbatim in `#v2ry-effective-successor`.
- **Pending modal over history-restored Royal Household (M11 pin):** served real `m11_sca_rumour` into `env.pending`, reloaded with `{panel:"royalty"}` history → `#v2RoyaltyOverlay.hidden === true` and `elementFromPoint` at `.v2e-option` centre lands inside modal at **both 390×844 and 320×568**. Screenshots confirm.
- **Overflow:** `0` document overflow and `0` overlay `scrollWidth - clientWidth` overflow at both 390 and 320; all `.v2ry-card` rects inside viewport; **0 console errors and 0 uncaught exceptions** across the whole browser run.

### Bugs found during browser verification and fixed in B files
1. `.v2ry-avatar` initially lacked `position: relative` — absolute `.badge-corner` badge icons positioned against the full-screen overlay, sticking out 2px (`scrollWidth - clientWidth = 2` on `#v2RoyaltyOverlay`) and drawing stray badges mid-screen. Fixed with `position: relative` on `.v2ry-avatar` (existing `overflow: hidden` now clips badges properly); overflow verified 0 afterwards.
2. Unit-test variable shadow (`order` claimant array vs `orderBox` element in `successionCard`) — fixed to `orderBox.children.length` (caught by DOM test).
3. Removed long `description` repetition from tile faces (belongs in confirm panel per frozen B3) — compact readable cards at 320.
4. Added explicit `"Title holder: "` and `"Designated heir: "` labels so A's `holder_label` and active `label` never appear as unexplained bare names when `reason_line` is null. (Small `"Designated heir: "` prefix landed after the two `designated` screenshots were captured; those shots show the same bare name line, and the final prefix is covered by the new 34th DOM check.)

## Tests & regressions

- `node tests/web_v2_royalty_dom.mjs` — **34 checks pass** (payload round-trips incl. explicit null by own-property, all frozen selectors, order/excluded/minor/avatar-links, repeated-id candidate tiles, Cancel zero-dispatch + focus restore, busy double-click lock, Revoke null dispatch, typed 409 verbatim, disabled verbatim reason, null `reason_line` handling, links, update/unmount).
- All **19** `tests/web_v2_*_dom.mjs` suites pass (18 existing + new royalty).
- `tests/test_web_m12_royalty.py` — **3 tests pass** under `PYTHONHASHSEED=0, 1, 42`.
- Combined focused Python: `test_web_m12_royalty` + `test_web_b1` + `test_web_m1` + `test_web_v2_back` — **47 tests OK** (1 pre-existing skip). `node --check` clean on all touched JS; `git diff --check` clean.

## Browser evidence & screenshots (`docs/collab/M12/`)

Machine-readable: `kimi-b-b1-browser-evidence.json` (19 unique checks, all PASS, overflow and notes).

- `kimi-b-b1-creator-default-390x844.png` — creator default Ordinary life selected with 4 loaded options, no overflow.
- `kimi-b-b1-creator-royal-390x844.png` and `kimi-b-b1-creator-royal-320x568.png` — Aldenreach selected with C's verbatim summary and birth-vs-office note.
- `kimi-b-b1-succession-390x844.png` and `kimi-b-b1-succession-320x568.png` — Royal Household title holder, designation intro, default line rows with avatars, excluded reason, candidate tiles.
- `kimi-b-b1-designated-390x844.png` and `kimi-b-b1-designated-320x568.png` — after real A projection updates from UI designation (basis `Designated heir`).
- `kimi-b-b1-pending-modal-390x844.png` and `kimi-b-b1-pending-modal-320x568.png` — real decision modal visibly on top over closed/restored Royalty overlay.

Fixture seams used (disclosed per ruling 14): creator origin test used **no fixture**. View/command UI tests used (a) two canonical `Parent` siblings added via `graph_mod.add_parentage` + A's `_member_row` and a sovereign-office/age-25 adjustment on the real creator-born envelope so the life is an adult reigning sovereign with non-trivial real family branches; (b) a local test-only Python bridge (deleted) generating C's Option A spec templates from A's real `designation_candidates` and applying designation mutations to the real envelope for A's real `royalty_view` to project — necessitated solely by A's missing `eligibility` package export and unlanded designation command seam at run time. Screenshots/states are **not** claimed as proof of A/C's `GameService.command("royal_designate_heir")` path.

## Cross-owner notes for Claude (not fixed by B — A/C ownership)

1. **A package export `eligibility` missing → suppresses ALL C royalty specs:** C's `_ROYALTY_READ_SEAMS` requires `src.game.features.royalty.eligibility`; without it `royalty_specs` returns `[]`, hiding not only `royal_designate_heir` but also `royal_household_visit` for every player. Confirm A exports `eligibility` from `src/game/features/royalty/__init__.py` and that designation command registration routes `royal_designate_heir` to C's `cmd_royal_designate_heir` through `GameService.command`.
2. **Visit encounter surface coordination (later batch):** frozen B excludes `category: "royalty"` from generic Activities (preventing unconfirmed `{}` dispatch). `#v2RoyaltyEncounterMount` is **not built in Batch 1** (outside the 3 released items, and freeze-notes item 3 deferred visit/residence work). When the encounter/visit batch is released, mount `#v2RoyaltyEncounterMount` (Activities) to render `royal_household_visit` specs, or they will remain hidden from generic Activities too. Flagging so the exclusion doesn't silently strand visit specs between batches.
3. **Double "Kingdom of" in A's label:** A's sovereign `title_label` rendered `"Sovereign of Kingdom of Aldenreach"` (A template `"of %s"` + C's `label` `"Kingdom of Aldenreach"`). B rendered verbatim as required; A/C may want label `"Aldenreach"` or template without `"of"`.
4. **A's `designation.reason_line` is `None` while designation is active** (`valid: true`): B handles it cleanly with the `"Designated heir: "` label fallback; noted so D doesn't assume `reason_line` is always a non-null string.

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Real objects/browser paths: creator path used real `/creator` UI → HTTP → `GameService.new_game` → A origin state; bridge seam disclosed and never claimed as A/C command proof; DOM shims only in unit suite.
- [x] Fixes verified by failing-first browser/geometry checks: `position: relative` badge overflow reproduced `ovOverflow: 2` and fixed to `0`; DOM test caught `orderBox` bug before pass; adapter `person_id: null` tested via own-property round-trip (would fail on generic `if (a.person_id)` branch).
- [x] Randomness: no client RNG used; creator/life tests used fixed seeds (creator real random life names from A's RNG); bridge monotonic `next_num` used, never revision parsing.
- [x] Inputs validated: B sends only frozen inline payload keys; explicit `null` vs missing preserved; server rechecks eligibility; UI never bypasses server refusal.
- [x] Money: designation/change/revoke show no monetary cost and B posts nothing; `knownCosts` rendered verbatim with shared `formatMoney` (no client money math).
- [x] Identity: `person_id`/`kingdom_id` strings only; candidate tiles distinguished by `data-person-id` and person-scoped focus keys, never names.
- [x] Save/load: persisted designation survived real page reload (restored open overlay and real A projection from disk); module has no localStorage state.
- [x] Shown costs/eligibility match applied: only C's advertised specs rendered; disabled `reason` verbatim; `confirmed: true` sent only from explicit Confirm click; Cancel sends zero commands (tested by server state & `sendAction` call count).
- [x] Age/state gates: B applies zero age/regency/office eligibility math; renders C's specs and A's regency/minor display fields only; no enabled controls invented when specs empty.
- [x] No soft-locks: Cancel always available (disabled only while `busy`), error panel stays cancellable, family-tree/records/People links work; pending decision closes Royalty overlay and is hit-testable; no forced travel/exile flow in this batch.

Hygiene
- [x] Only B-owned files edited (`web/**`, `tests/test_web_m12_royalty.py`, `tests/web_v2_royalty_dom.mjs`, this report + screenshots/evidence JSON, own status row); shared B files (`game.js`, `adapter.js`, `shell.js`, `theme.css`, `web/server.py`) re-read before editing; A/C engine edits and other agents' untracked avatar files untouched. Contract docs untouched.
- [x] No probability or balance changes.
- [x] Focused HTTP tests run under `PYTHONHASHSEED=0, 1, 42`; all 19 DOM suites and 47 focused Python web tests pass.
- [x] UI (B): native `<button type="button">` and labelled `<select>`; trusted keyboard Enter verified opening confirm; focus moves into confirm and returns to person-scoped tile on Cancel; avatars on person rows (`renderAvatar`) and badge positioning fixed; contrast inherits verified theme tokens / `#b91c1c` on white >4.5:1; 0 overflow at both required widths; raw ids never rendered.
- [x] Rare paths forced deterministically (stale renounce before Confirm, designee renounce for fallback, served `instantiate3` pending over history-restored panel) rather than left to random chance; confirmed earlier B fixes (`game.js` M11 closeV2Panels + restore guard) still present via `grep`/browser hit-test.

---

## Re-verify (no bridge)

Status: **ALL 13 real-Chromium checks PASS** against the **real HTTP server and real `GameService` commands** after A's `eligibility`, `designate_heir` and `visit_household` seams went live (`kimi-a-b1.md` Follow-up). **Zero fixture bridge server, zero `Page.addScriptToEvaluateOnNewDocument`, zero `fetch` wrapper/interception, zero production test hooks.** Real C `royalty_specs` arrived directly in `available_actions` from real GET state, and browser Confirm clicks called real `game.js` retry-stable `POST /api/games/<id>/actions` → `GameService.command` → C's `cmd_royal_designate_heir` / `cmd_royal_household_visit` → A's real `eligibility`/`designate_heir`/`visit_household` rechecks and appliers. This section supersedes the earlier bridge-dependent name-heir command evidence above; it does **not** re-run the creator UI click (unchanged and already verified fixture-free) — the royal origin life here was also created via **real HTTP `POST /api/games` with `royal_origin`** into real A origin initialization. No commit.

### Disclosed initial state fixtures ONLY (no command/spec bridge)
- **Ordinary visitor life:** real `svc.new_game` ordinary profile with `player.age` set to 22 before browser load so A's real 18+ gate passes; no other edits.
- **Royal sovereign life:** real `POST /api/games` (`royal_origin: {kingdom_id: "aldenreach"}`) created by A's real origin initializer; then initial kinship/office fixture set `player.age = 25`, `kingdom.sovereign_id = player`, `regency = False` and added two canonical sibling `Parent` rows through A's own `graph_mod.add_parentage` + `_member_row` + `_new_life_record` so real `designation_candidates` and default `succession` have multiple siblings. Real C emitted **3 enabled `royal_designate_heir` specs directly from server** (`specs=3`), asserted before opening browser.
- **Stale & age-gate state mutations:** for stale 409 only, set target candidate `renounced = True` on disk *while the confirm panel was open* (candidate never removed from the already-rendered browser DOM) — the refusal itself and its recheck were **100% real A/C server logic**. For the minor gate check, set `age = 16` and `regency = True` on disk and reloaded.

### Change made so the real visit tile has its frozen mount (B files)
Frozen B already pinned self-hiding `#v2RoyaltyEncounterMount` for ordinary `royal_household_visit` specs while keeping `category: "royalty"` out of generic `#actionList`; Batch 1 initially deferred building it, and `royal_household_visit` specs were also empty before A's `eligibility` export landed. Now implemented cleanly:
- `web/static/features/royalty/royalty.js`: added `mountRoyaltyVisit(root, hooks)` (`{update, unmount}`) reusing `.v2ry-card`/`.v2ry-tile`/`.v2ry-confirm` classes. Renders C's `royal_household_visit` specs (label + verbatim `reason` on disabled, no tile-face `description` repetition); Confirm/Cancel panel shows `spec.description` verbatim, `busy` lock and `.v2ry-error` verbatim typed refusal; Confirm dispatches `action.assetPayload` (`{kingdom_id}`) via `hooks.sendAction`. **Self-hides** (`root.hidden = true`, children cleared) when zero visit specs are advertised **or** `hooks.getState().royalty` is non-null (checked inside the module itself AND in shell sync).
- `web/static/game.html`: added `<div id="v2RoyaltyEncounterMount" hidden></div>` inside `#screen-activities`.
- `web/static/game.js`: `syncRoyaltyEncounter(s)` called from `syncFeatureModules(s)` — mounts/updates lazily on Activities for ordinary lives with visit specs, unmounts and hides when `s.royalty` non-null or no specs; added `#v2RoyaltyEncounterMount` to `applyPendingPause` selector.
- `royalty.css`: small `.v2ry-visit-host` layout rule.

### Real no-bridge browser results (Chromium, real HTTP, 13/13 PASS)

- **Visit tile on Activities (ordinary age-22 adult):** `#v2RoyaltyEncounterMount` rendered **3 real C visit tiles**, all enabled, and **0** visit entries leaked into generic `#actionList` buttons; document overflow **0** at both 390×844 and 320×568.
  - Confirm panel showed C's exact `description` substring verbatim from server spec; **Cancel introduced 0 NPCs** (`introduced_npc_ids` stayed 0).
  - Real **Confirm** → real `royal_household_visit` command: server `introduced_npc_ids` reached **1**, and after UI state refresh **all 3 visit tiles became disabled** matching C's age-keyed shared cooldown specs, with every DOM `disabled` flag and verbatim reason matching server `available_actions` (`domMatchesSpecs=True`, `disabledNow=[true,true,true]`).
  - Full page **reload** preserved cooldown spec parity (`[true,true,true]`).
- **Name-heir specs directly from server:** DOM `#v2ry-candidates` tiles matched real server C `person_id` order exactly (`count=3`, initial Revoke absent).
- **Set (real `GameService.command`):** Confirm sent real payload `{person_id, confirmed: true}`; real A `designate_heir` updated server `designation` (`active`, label `Tavren Vaelen`), `effective_successor.person_id == target`; DOM `#v2ry-designation` updated, candidate tile omitted from `#v2ry-candidates`, `#v2ry-revoke-heir` appeared, and **ledger length delta = 0**. Overflow 0 at 390 and 320.
- **Change:** Confirm on a second candidate updated server `person_id` and UI label to the second candidate; first (former) designee returned to candidate tiles and new designee was omitted; **ledger delta still 0**.
- **Stale 409 (REAL server refusal, exact body match):** after candidate `renounced = True` on disk mid-confirm, Confirm click got a **real HTTP 409 from `GameService.command`**; `.v2ry-error` text was **byte-identical** to the server's `error.message` independently fetched for the same failing command (`renounced their place in the line of succession`), server designation remained on the previous person (no mutation on refusal), and the confirm panel **stayed open**. Cancel then closed it. (In the 320 shot the bottom of the long error sentence sits just below the fold of the scrollable overlay; nothing is horizontally clipped and scrolling reaches full text + Cancel/Confirm.)
- **Revoke (`person_id: null` + `confirmed: true`):** real command cleared designation on server (`designation.active == false`, `person_id is None`), `effective_successor.basis == "default"`, `#v2ry-revoke-heir` removed from DOM. **Total ledger delta across set + change + revoke = 0.**
- **Minor/regency sovereign (`age 16, regency=True`):** real C specs rendered **0 enabled** designation/revoke controls.
- **Hygiene:** all **7** revisit screenshots report document overflow **0**; **0** console errors and **0** uncaught exceptions across the unbridged pages. (Typed 409 responses are expected HTTP 4xx network responses and were handled in-page.)

### Tests re-run after visit mount addition
- `node tests/web_v2_royalty_dom.mjs` — **39 checks pass** (added visit mount tests: self-show on ordinary specs, disabled verbatim reason, `description` in confirm, `{kingdom_id}` dispatch via `assetPayload`, member self-hide). The new member self-hide DOM test caught that `mountRoyaltyVisit` initially relied on the `game.js` wrapper for member hiding — fixed inside `mountRoyaltyVisit.render()` too (`st.royalty ? [] : visitSpecs()`).
- All **19** `tests/web_v2_*_dom.mjs` suites pass.
- `test_web_m12_royalty` + `test_game_m12_royalty` + `test_rules_royalty_b1` — **OK** under `PYTHONHASHSEED=0, 1, 42`. `test_web_b1` + `test_web_v2_back` — **18 tests OK**.
- Status of earlier cross-owner notes: **note 1 (`eligibility` missing)** and **note 2 (missing visit mount)** are now **resolved** by A's follow-up + the `mountRoyaltyVisit`/`#v2RoyaltyEncounterMount` wiring above. Minor A content copy nit (sovereign `title_label` `"Sovereign of Kingdom of Aldenreach"`) remains A/C's and is rendered verbatim by B.

### Re-verify screenshots (`docs/collab/M12/`)
Machine-readable evidence: `kimi-b-b1-reverify-evidence.json` (`all_pass: true`, 13 checks).

- `kimi-b-b1-revisit-visit-390x844.png` and `kimi-b-b1-revisit-visit-320x568.png` — ordinary adult Activities with real visit card (3 enabled real C visit tiles) above Activities, zero generic-list duplicates.
- `kimi-b-b1-revisit-visit-after-390x844.png` — after real household visit command: cooldown disables visit tiles from real C specs.
- `kimi-b-b1-revisit-set-390x844.png` and `kimi-b-b1-revisit-set-320x568.png` — after real `royal_designate_heir` set command: `Designated heir: <label>` and designated `effective_successor` from real A projection.
- `kimi-b-b1-revisit-409-390x844.png` and `kimi-b-b1-revisit-409-320x568.png` — real server 409 message verbatim inside still-open confirm panel (`renounced their place in the line...`).

---

## Polish

Two screenshot-review items from Claude, applied and re-verified in **real Chromium against the real unbridged `GameService`/HTTP server** at **390×844 and 320×568**. No commit; B-owned files only.

1. **Designated heir shown once (keep `reason_line`)** — `web/static/features/royalty/royalty.js` + `royalty.css`:
   - `#v2ry-designation` now renders **only** `designation.reason_line` verbatim when A supplies a non-null string (no more repeated `Designated heir: <label>` or `Reign 1` lines). The single labelled heir line comes from `#v2ry-effective-successor` (`basis_label` + `label`, e.g. `Designated heir` + `Tavren Vaelen`).
   - When `reason_line` is null while a designation is active, `#v2ry-designation` gets `hidden = true` with **zero text** (no invented placeholder). Added `.v2ry-block[hidden] { display: none; }` to `royalty.css` because `.v2ry-block`'s author `display: flex` otherwise overrides the HTML `hidden` attribute.
2. **Everyday Activities before the visit card** — `web/static/game.html`:
   - Moved `<div id="v2RoyaltyEncounterMount" hidden>` **below** the regular `<div class="card" id="v2ActivitiesCard"><h2>Activities</h2>...` card (gave that existing card a stable id for the order check) and above Health. Everyday activities now come first for ordinary lives; `mountRoyaltyVisit` self-hide logic unchanged.

**Real no-bridge re-check (7/7 checks PASS, `kimi-b-b1-polish-evidence.json`):**
- Activities at both widths: DOM children order has `v2ActivitiesCard` → `v2RoyaltyEncounterMount` → `Health`; regular list precedes visit card by **16px**, 12 regular `#actions-activities` buttons present above it, and the moved visit tile still opens and cancels its confirm cleanly. Zero horizontal overflow.
- Succession card after a **real** `royal_designate_heir` set via UI: designated name appears **exactly once** in the card (`nameCount === 1`); `#v2ry-designation` is `display: none` and height `0` when `reason_line` is null (no blank box); no `Reign 1` duplicate; overlay and document overflow **0** at both widths.
- After a **real** Revoke command: `#v2ry-designation` becomes visible (`display: flex`, not hidden) and renders A's verbatim `reason_line` (`No designated heir; absolute primogeniture decides the crown.`).
- **0** console errors and **0** uncaught exceptions across both tabs; DOM suites updated to the single-name contract — royalty DOM **39 checks pass**, all **19** DOM suites pass, and `test_web_m12_royalty` + `test_web_b1` + `test_web_v2_back` **21 tests OK**; `git diff --check` clean.

Screenshots (`docs/collab/M12/`):
- `kimi-b-b1-polish-activities-390x844.png` and `kimi-b-b1-polish-activities-320x568.png` — everyday Activities buttons first, visit card directly below.
- `kimi-b-b1-polish-succession-390x844.png` and `kimi-b-b1-polish-succession-320x568.png` — active designation shown once (`Designated heir` / name), clean single-card layout.
- `kimi-b-b1-polish-succession-after-revoke-390x844.png` — after Revoke, A's `reason_line` verbatim in `#v2ry-designation`.
