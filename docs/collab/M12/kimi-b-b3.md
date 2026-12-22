# Kimi B (t12) — M12 Batch 3 (succession / exit): post-transition view & Legacy link, regency view, abdicate / exile / return

Status: **ALL 3 assigned items + the tiny rest-chip item implemented and verified PASS** in real Chromium at **390×844 and 320×568** against the **real unbridged `GameService` and HTTP server** — **NO bridge server, NO fetch interception, NO injected page scripts, NO production test hooks**. **No commit.** Only B-owned files edited (`web/static/features/royalty/royalty.js`, `royalty.css` (unchanged rule reuse), `tests/web_v2_royalty_dom.mjs`, report/screenshots/evidence, status row).

A's and C's Batch 3 seams were all live and used **for real**: C's `royalty_specs` emitted `royal_abdicate` (including disabled on minor sovereigns), `royal_request_return` and rest `effects`; real UI Confirm clicks drove real HTTP `GameService.command` `royal_designate_heir`, `royal_abdicate` and `royal_request_return` and `age_up`/`resolve_decision`.

## Selectors for D (all present inside `#v2RoyaltyOverlay` / `mountRoyalty`)

- Post-transition crown summary: `#v2ry-current-crown` (inside `#v2ry-succession`, `Title holder: <office.holder_label>` verbatim + optional structured transition strings if A projects them).
- Crown transition record: `#v2ry-history` (**moved inside `#v2ry-succession`**, rendered **once** — latest row highlighted `.v2ry-line` bold, earlier rows `.v2ry-note`, A's `text` verbatim).
- Links row (inside Succession card): `.v2ry-link-btn` buttons `Open family tree` (`hooks.openLegacy("tree")`), `Completed-life records` (`hooks.openLegacy("records")`), `Open Relationships` (`hooks.navigate("people")`).
- Regency view: `#v2ry-regency` (present **only** when `royalty.regency.active === true`), read-only lines, `#v2ry-regency-controls` holding C's `royal_abdicate` tiles while regency is active (so `#v2ry-abdicate-tiles` on `#v2ry-exit` is empty then — never duplicated).
- Exit view: `#v2ry-exit`, pure read-only `#v2ry-exit-status` (`state_label`, `line`, `housing_line` verbatim, **zero buttons**), `#v2ry-abdicate-tiles` (`royal_abdicate` tiles with `data-action-id="royal_abdicate"`, `data-kingdom-id`), `#v2ry-return-block` (`#v2ry-return-tiles` with `royal_request_return` tiles). Abdicate/return Confirm panels render inside `#v2ry-exit .v2ry-confirm` only.

## Item 1 — After a crown transition: new sovereign + basis verbatim, link to Legacy tree — PASS

- `#v2ry-current-crown` shows A's current `office.holder_label` verbatim (`Title holder: ...`). `#v2ry-history` renders A's verbatim `history[].text` once in A's order, with the **latest transition bolded** — A's `history` text embeds A's verbatim `basis_label` (`(Designated heir)` / `(Default primogeniture)`) or the vacant line, with no client parsing or reformatting by B. After a transition, `#v2ry-designation` also reflects A's cleared/archived designation state (`reason_line` verbatim).
- Real two-step UI abdicate runs produced **all three bases** on real server transitions:
  - **`designated`:** designated a relative through the real UI first, then abdicated via UI → server transition row `basis: "designated"`, `basis_label: "Designated heir"`, `new_sovereign_id` = chosen designee, `transitions` length `+1`, `office_generation` `+1`; player stayed `alive` and NOT switched. DOM `#v2ry-current-crown` showed new `holder_label` (`Tavren Vaelen`) and A's line **`"Tavren Vaelen acceded to the crown of Kingdom of Aldenreach (Designated heir)."`** appeared **exactly once** in the whole document.
  - **`default`:** real UI abdicate with no designation → transition `basis: "default"`, new holder `Soren Vaelen`, A's line `"Soren Vaelen acceded ... (Default primogeniture)."` rendered verbatim.
  - **`vacant`** (`basis: "none"` per Claude ruling 13): childless sovereign with no remaining eligible default heirs abdicated via UI → server `office.vacant === true`, `effective_successor.basis === "none"`, `office.holder_label === "Vacant crown"`, and A's verbatim line **`"The crown of Kingdom of Aldenreach became vacant."`** rendered in `#v2ry-history`.
- **Legacy tree link:** after the designated abdication transition, clicking `Open family tree` opened Legacy and hid Royal Household; browser Back **restored Royal Household** (`{panel:"royalty"}` round-trip).

## Item 2 — Regency state view for a minor sovereign — PASS

- Disclosed fixture: real HTTP-created royal-origin life with `player.age = 12`, `kingdom.sovereign_id = player`, `kingdom.regency = True` on envelope (then real `royalty_view` and real C specs from server). Read-only content:
  - A's `regency.line` verbatim — real `"Elara Vaelen reigns under a supervised regency until age 18."` (rendered via `stringLines(reg)` skipping booleans/ids, so any extra A string lines also render verbatim).
  - Plain UI chrome summary grounded in frozen kickoff ruling 7: regency is a state of the office, not another playable person; supervised youth duties optional; adult contracts, estate sales and irreversible exits closed until age 18.
  - Disabled controls with verbatim reasons: C's real `royal_abdicate` spec on the minor sovereign is advertised `enabled: false` with A's reason **`"a minor sovereign under a regency cannot abdicate"`** — rendered in `#v2ry-regency-controls` inside the regency card, `disabled` with `.v2ry-reason` exact match. Verified:
    - Clicking it opened **no** confirm panel and dispatched **0** commands.
    - `#v2ry-abdicate-tiles` on exit card was **empty** (0 duplicate abdicate tiles).
    - `#v2ry-candidates` had **0 enabled** name-heir buttons.
    - `#v2ry-exit-status` had **0** buttons.
  - **Server-side gate proof:** direct real `GameService.command("royal_abdicate", {kingdom_id, confirmed: true})` on the minor life **refused with the minor/regency reason** — enforcement is server-side, not button styling alone.
- Scope note (honest boundary): the 17→18 automatic regency-clear timing at `relations_age` is A's engine/lifecycle behaviour covered by A/D's engine journeys; B's read-only view renders A's `regency` projection on each refresh and was verified in the active regency state here.

## Item 3 — Abdicate (two-step confirm), read-only exile status, request-return — PASS

- **Abdicate two-step confirm** (uses royalty's M5 confirm machinery, card-scoped `cardKind: "exit"` so panel renders inside `#v2ry-exit` only):
  - Step 1 (tile click) opens confirm with C's `description` verbatim (`"Permanently surrender your own rights to this crown..."`), C's `limits` and `known_costs` (or `"No monetary cost."`), PLUS plain permanent-consequence summary chrome from kickoff ruling 12: permanent loss of own place in line/birthright, children's birthrights not removed, crown advances once. Cancel button native; step 2 is explicit Confirm.
  - **Real Cancel test:** after opening confirm and clicking Cancel, server `office_generation` stayed **1** and `transitions` length unchanged (crown did NOT advance); focus returned to the abdicate tile (`document.activeElement.dataset.actionId === "royal_abdicate"`).
  - **Real double-click Confirm test:** invoked Confirm `.click()` twice synchronously in one JS turn on the open abdicate panel → `busy` lock prevented a second command; server `office_generation` went `1 → 2` (exactly one advance), `transitions` length `tlen0 → tlen0 + 1` only, and crown went straight to the still-valid designated heir. Player status remained **`alive`**, continuing ordinary life (`exit_status.state_label` `"Abdicated — ordinary life"`, `line` `"Renounced royal rights"`, `housing_line` `"Free commoner residence; private property, debts and ordinary work remain untouched."` — all rendered verbatim in read-only `#v2ry-exit-status` with 0 buttons). `exit` confirm placement verified not to duplicate into `#v2ry-succession` (fixed exclusive `cardKind === "heir"` check after DOM test caught `"exit"` leaking there).
- **Read-only exile status + return control:**
  - `#v2ry-exit-status` has **zero** buttons and B emits **no self-exile button anywhere** (Claude ruling 7: exile only from authored consequences).
  - Exile state established via A's real `set_exile` applier on the real non-sovereign player envelope as a **disclosed initial-state fixture** (ruling 7 provides no voluntary self-exile command to click; authored C exile event JSONs are not on disk yet). After `set_exile`, real C `royalty_specs` advertised `royal_request_return` from server with real A eligibility.
  - **Cooldown state:** `exiled_at_age = 25`, age 25 → real C `royal_request_return` spec **disabled** with A's exact reason **`"you can request to return after one full year in exile"`**, DOM reason byte-equal to server `reason`. `#v2ry-exit-status` showed `In exile` / `Royal-born (in exile)` / `Free commoner residence...` verbatim with 0 buttons.
  - Small visual dedupe polish found by screenshot review: A's `exit_status.return_line` on cooldown-disabled return equals A's `g["reason"]`, so printing `return_line` above the tile repeated the exact reason twice. Added pure string dedupe in `exitCard` (`!retSpecs.some(a => a.reason === ex.return_line)`) so identical strings render **once** (on the tile); enabled non-duplicate `return_line` explanations still render. Verified on retaken screenshots: reason count = **1** at both 390 and 320.
  - **Real return after one real elapsed year:** advanced one real year through real `GameService.command("age_up")` (draining real year pendings via real `resolve_decision`) → `age = 26`, real C `royal_request_return` spec became **enabled** (`ret_spec1["enabled"] == true`). Reloaded browser → return tile enabled in DOM → clicked tile (confirm inside `#v2ry-exit` with C `description` verbatim) → clicked Confirm → real HTTP `GameService.command("royal_request_return")` ran A's `request_return`: server `rec.exiled === False`, incumbent `kingdom.sovereign_id` **UNCHANGED** (`incumbentSame: true` — never displaces incumbent), and `#v2ry-return-tiles` became **empty** in DOM after state refresh (C stops advertising once no longer exiled/renounced — no stale enabled button left).
- **Tiny rest chip:** `royal_rest` now prefers `dutyEffectChips(a)` (`effects` first) and falls back to `a.limits` only when `effects`/`known_costs` are empty. C's live `royal_rest` spec now exposes `effects: ["-8 stress"]` → live browser rest tile chip read **exactly `"-8 stress"`** (DOM tests verify both `"-8 stress"` when exposed and `"once per year"` fallback when absent).

## Cross-owner note for Claude (A/C copy-vs-gate mismatch — NOT changed by B)

C's `royalty_specs` emits `royal_request_return` when `m.exiled or m.renounced` with `description` `"Ask to return after exile or renunciation..."`, whereas A's `_return_gate` (`eligibility.py`) refuses any non-exiled member with `reason: "you are not currently in exile"` (`if not rec["exiled"]`). Result visible at bottom of `kimi-b-b3-designated-transition-390x844.png`: after abdication a disabled `Request return to the royal family` tile with copy promising return after renunciation carries red reason `you are not currently in exile`. B rendered both verbatim as required and never enabled it. Please route to A/C to decide whether renounced return is meant to be gated open by A or C should emit return only for `exiled` (and align `description`/`return_line`). Related minor A label nit (`"Sovereign of Kingdom of Aldenreach"`) remains A's verbatim label.

## Disclosed fixtures summary

All commands (`royal_designate_heir`, `royal_abdicate`, `royal_request_return`, `age_up`, `resolve_decision`) executed on the **real** server with no bridge. Initial state fixtures only: `player.age` adjustments, setting `kingdom.sovereign_id` / `regency` on envelope, two canonical sibling `Parent` rows via `graph_mod.add_parentage` + A's `_member_row` (for rich heir candidate sets), A's `sync_catalogue_estates` (for designated case) and A's `set_exile` seam to establish initial exile (authored-exile event templates not on disk yet). Crown transitions themselves all came from real UI `royal_abdicate` commands (not direct `reconcile_crown` writes).

## Tests run

- `node tests/web_v2_royalty_dom.mjs` — **80 checks pass** (Batch 1/2 + 20 Batch 3 checks covering exclusive card confirm placement, Cancel focus/payload, `{kingdom_id, confirmed:true}` payload shapes, regency disabled reason/no-confirm, read-only exit status zero buttons, all three verbatim transition basis texts once-only + Legacy link, deduped `return_line`, rest `-8 stress` / fallback chips).
- All **19** `tests/web_v2_*_dom.mjs` suites pass.
- Python focused: `test_web_m12_royalty` + `test_game_m12_royalty` + `test_web_b1` + `test_web_v2_back` — **37 tests OK**. `node --check` clean; `git diff --check` clean.

## Browser evidence (`docs/collab/M12/`)

Machine-readable: `kimi-b-b3-evidence.json` — **`all_pass: true`** (11/11 top-level check groups covering ~35 sub-assertions), **`exile_cooldown_reason_once: true`**, all **10** screenshots `doc_overflow: 0` and `overlay_overflow: 0`, **0** console errors and **0** uncaught exceptions across 5 browser tabs.

- `kimi-b-b3-regency-390x844.png`, `kimi-b-b3-regency-320x568.png` — regency view with A's regency line, ruling-7 read-only note and disabled abdicate tile with verbatim minor reason.
- `kimi-b-b3-designated-transition-390x844.png`, `kimi-b-b3-designated-transition-320x568.png` — after designated abdication: Crown transition record with bold latest `(Designated heir)` line, Abdicated ordinary-life exit lines and links (bottom shows the C/A renounced-return copy mismatch noted above, verbatim).
- `kimi-b-b3-default-transition-390x844.png`, `kimi-b-b3-default-transition-320x568.png` — after default abdication: latest `(Default primogeniture)` transition line.
- `kimi-b-b3-vacant-transition-390x844.png` — vacant crown holder + vacant transition line.
- `kimi-b-b3-exile-cooldown-390x844.png`, `kimi-b-b3-exile-cooldown-320x568.png` — read-only exile status and single-copy cooldown reason on disabled return (deduped clean version).
- `kimi-b-b3-after-return-390x844.png` — after real return command: exit status updated and return tile gone.

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Real `GameService` commands and real browser UI Confirm/Cancel prove all command paths; only initial kinship/office/age/exile state fixtures disclosed; DOM shims only in unit suite.
- [x] Fixes verified against tests/outputs that fail on old code: exclusive `cardKind === "heir"` fixed exit-confirm leak (DOM test failed before fix); `return_line` dedupe verified 1 occurrence on retaken screenshots and new DOM test.
- [x] Randomness: no client RNG; lives used fixed seeds; transitions produced by real commands not random rolls.
- [x] Inputs validated: exact frozen payloads (`royal_abdicate`/`royal_request_return` `{kingdom_id, confirmed:true}` via action-keyed `assetPayloadOf`; real server rejects invalid/stale calls typed 409 as tested on minor abdicate).
- [x] Money: abdicate/return free UI (`known_costs` empty → `"No monetary cost."`, `limits` `"no monetary cost"` rendered); no client money math; server ledger authority untouched by B.
- [x] Identity: `person_id`/`kingdom_id` only in `data-*` attributes or `leaveToPerson` calls; names from A's labels, no ids in product text.
- [x] Save/load: designation/archive state, crown transition records and exile/return state all read from real server `get_state` after reload (verified reload before real return tile click and modal/Back round-trips).
- [x] Shown costs/eligibility match dispatch: DOM disabled flags and `.v2ry-reason` strings matched server C spec `enabled`/`reason` verbatim at cooldown and minor states, and refreshed to match new server specs after real abdicate/return.
- [x] Age/state gates: enforced server-side and verified by real minor abdicate `GameService.command` refusal; B renders C's specs without client eligibility overrides (never enables a disabled control).
- [x] No soft-locks: abdicate Cancel always available (except during in-flight `busy` lock), free exits specified on server, ordinary life continues after abdication with read-only status and working Legacy/People links, pending decision modal not stranded.

Hygiene
- [x] Only B-owned files edited (`web/static/features/royalty/royalty.js`, `tests/web_v2_royalty_dom.mjs`, this report, screenshots/evidence JSON, own status row). A/C engine files and contracts untouched and read fresh before wiring; earlier fixes (`adapter.js` payload branches, `shell.js` royal subtitle, M11 modal close/restore guards, Polish dedupe) checked still in place via tests/browser runs.
- [x] No probability or balance changes.
- [x] Focused suites run and green (all 19 DOM suites, 80 royalty DOM checks, 37 Python tests; HTTP test previously verified across 3 hash seeds and Python transport unchanged).
- [x] UI (B): native `<button type="button">` controls, focus moved into confirm and restored to originating tile on Cancel, keyboard operable, zero horizontal overflow (document AND overlay) at 390 and 320 on all 10 shots, reason/error text colour `#b91c1c` on white > 4.5:1, avatars on claimant rows preserved, read-only status rows not fake buttons.
- [x] Rare paths forced deterministically (designated vs default vs vacant families set via explicit kinship/office fixtures then real abdicate; minor regency explicit flag then real command refusal check; exile via A's `set_exile` seam then real elapsed `age_up` year) — never left to random mortality rolls.
