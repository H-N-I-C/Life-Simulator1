# Kimi B (t12) — M12 Batch 2 visual polish (Claude's 3 items)

Status: **ALL 3 items DONE and verified PASS** in real Chromium at **390×844 and 320×568** against the **real unbridged `GameService` and HTTP server** (no bridge server, no fetch interception, no injected scripts). **No commit.** Only B-owned files edited. Evidence JSON: `docs/collab/M12/kimi-b-b2-polish-evidence.json` (`all_pass: true`, **9/9** checks, 0 overflow, 0 console errors/exceptions).

## 1. Duty tiles: title + compact chips; description behind confirm — PASS (with C field request below)

Files: `web/static/features/royalty/royalty.js`, `royalty.css`, `web/static/adapter.js`.

- Exported pure helper `dutyEffectChips(a)` in `royalty.js` builds chip strings **only from server-projected fields, in strict priority order**:
  1. `a.effects` (array of verbatim label strings or `{label}` objects, deduped verbatim — no arithmetic on deltas);
  2. `a.knownCosts` labels verbatim (`c.label` / string);
  3. fallback `a.limits` strings verbatim (chip-sized projected labels).
  It **never regex-parses `description`** and computes **zero** numbers — B never extracts `+3`/`+2` from prose.
- `adapter.js` `normalizeAction` now passes `effects: Array.isArray(a.effects) ? a.effects : null` through so C's future `effects` field reaches tiles without another B edit.
- Duty `specTile` no longer puts `description` on the tile face (`showDesc = false`); instead it appends `<span class="v2ry-chips">` of `.v2ry-chip` pills right after the title (CSS `.v2ry-chip`: `#1d4ed8` on `#eef4ff` ≈ 6.5:1 contrast, wraps cleanly). The full verbatim `description` still renders inside the duty Confirm panel (re-verified in real browser).

**Unprojected field — C request via this report (no client workaround made):**
- Live C `royal_duty` specs today contain **`known_costs: []` and NO `effects` key** (keys: `category, description, duty_id, enabled, id, inputs, known_costs, label, limits, reason`). The approval/stress deltas exist **only as prose inside `description`** (`"... approval +3, stress +2 ..."`). So per Claude's instruction not to compute missing fields, the real-browser chips currently show the **projected `limits` chips** (`uses one yearly duty slot` · `no monetary cost`, and `once per year` on rest) — screenshot `kimi-b-b2-polish-duties-390x844.png`.
- **Exact ask for C (Batch 2 follow-up):** on `royal_duty` specs, project server-composed chip labels either as **`effects: ["+3 approval", "+2 stress"]`** (array of strings or `{label}`) OR as labels in **`known_costs`** (`[{"label": "+3 approval"}, {"label": "+2 stress"}]`). B needs **no further code change**: `effects`/`known_costs` automatically outrank the `limits` fallback and render `+3 approval` · `+2 stress` chips verbatim. DOM tests already prove this:
  - `dutyEffectChips({effects:["+5 approval","+4 stress"], ...})` returns `+5 approval,+4 stress` with priority over `known_costs`/`limits`; a rendered tile shows exactly `["+5 approval", "+4 stress"]` with the description prose hidden and full description in confirm.
  - Fallback test with no `effects`/`known_costs` and `"approval +3, stress +2"` prose in `description` returns **only** `["uses one yearly duty slot"]` — proving B never parses the prose.

## 2. Finances card: shared explanation ONCE, each row name/use/value — PASS

File: `web/static/features/royalty/royalty.js`.

- Removed `row.residence_line` from every estate row (A's `residence_line` was `CROWN_UPKEEP_NOTE`, the repeated `"Maintained for the reigning office; never billed to personal cash..."` line that made each row repeat the office explanation).
- Each `.v2ry-estate-row` now contains **exactly three `<p>` lines**: `label` (name), `use_line` (verbatim A use line) and `"Current value: " + formatMoney(row.current_value)` — no buttons or `[data-action-id]` inside rows.
- Shared office / non-personal-net-worth explanation renders **once at card level**: `service_label` (`"Household estates are maintained for the reigning office."`) and `private_note_line` (`"Office-use crown estates never count as personal net worth or inheritables."`) each appear **exactly once** in `#v2ry-finances` text. Allowance block unchanged (A's lines verbatim).

Real no-bridge Chromium verified against A's live `royalty_view` (2 real crown estates): `sharedOnce == true` (both strings count = 1), every row's 3 `<p>` texts equal `[label, use_line, value-line]` verbatim, row button count 0, at both 390×844 and 320×568. Screenshots `kimi-b-b2-polish-finances-{390x844,320x568}.png`.

## 3. Header subtitle for royals from `identity` instead of real country — PASS

File: `web/static/v2/shell.js` (`headerSubtitle(state)`).

- When `state.royalty && state.royalty.identity` is present, `headerSubtitle` returns **`[identity.title_label || identity.kingdom_label || identity.membership_label]`** — a single display label taken verbatim from `royalty_view.identity` — and returns early so it **never appends `state.country`** (the mapped real country) and never renders generic `"Not employed"` for royals. Non-royal header subtitles are untouched; no new chip or chrome added.

Real no-bridge Chromium verified on the real royal-origin life:
- Non-sovereign royal-born member (`identity.title_label` null): header subtitle equalled A's `identity.kingdom_label` (`"Kingdom of Aldenreach"`), contained **no `"Australia"`**, and full name **`Elara Vaelen` was untruncated** (`scrollWidth <= clientWidth + 1`) with Age pill visible at both 390 and 320 — screenshot `kimi-b-b2-polish-header-320x568.png` is crisp.
- Reigning sovereign (`identity.title_label` non-null): subtitle equalled A's `identity.title_label` **verbatim** and contained no `"Australia"` at both widths.
  - Minor pre-existing A label note (report-only, not B's copy): A's current sovereign `title_label` string is `"Sovereign of Kingdom of Aldenreach"` (A's `"of %s"` template + C's `"Kingdom of Aldenreach"` label — previously flagged for A/C). B renders `title_label` verbatim as required and automatically shows a cleaner A `title_label` whenever A/C adjust it without further B edits.

## Tests & verification summary

- DOM suites: `tests/web_v2_royalty_dom.mjs` — **60 checks pass** (chips priority/fallback/no-prose-parse tests, row-only-3-lines + single-explanation test); `tests/web_v2_shell_dom.mjs` — **17 tests pass** (royal title_label and kingdom_label subtitle tests, no Nigeria/Not employed); all **19** `web_v2_*_dom.mjs` suites pass.
- Python focused: `test_web_m12_royalty` + `test_web_b1` + `test_web_v2_back` — **21 tests OK**. `node --check` clean on touched JS; `git diff --check` clean.
- Real unbridged Chromium at **390×844** and **320×568**: **9/9** scripted checks PASS (`kimi-b-b2-polish-evidence.json`), all **6** screenshots have document overflow **0**, 0 console errors, 0 uncaught exceptions. Only initial age/office fixtures applied to the real envelope (`age=24` adult non-sovereign member, then `age=25`, `sovereign_id` player, `regency=false` + A's own `sync_catalogue_estates`); all specs and projections came directly from the real server.

Screenshots in `docs/collab/M12/`:
- `kimi-b-b2-polish-header-390x844.png` and `kimi-b-b2-polish-header-320x568.png` — header with `Kingdom of Aldenreach` subtitle, no real country, full name readable.
- `kimi-b-b2-polish-duties-390x844.png` and `kimi-b-b2-polish-duties-320x568.png` — compact duty tiles (title + blue chips, zero prose paragraphs).
- `kimi-b-b2-polish-finances-390x844.png` and `kimi-b-b2-polish-finances-320x568.png` — finances card with single shared explanation and lean name/use/value estate rows.

## Self-check (00-SELF-CHECK.md)

Logic
- [x] Real `GameService` state and C `royalty_specs` used in browser verification; zero bridge or interception; DOM shims only in unit tests.
- [x] Fixes covered by tests that would fail on old behaviour (description present on old tiles → `!tile.includes(description)` check fails on old code; 3-`<p>` row check fails on old row with `residence_line`; subtitle country check fails on old `Not employed · Australia`; `effects` chip test verifies auto-upgrade path).
- [x] Randomness: no client RNG or arithmetic added (`dutyEffectChips` only string selection/dedupe of server strings).
- [x] Inputs validated: B still sends exact frozen command payloads (`{duty_id}` / `{}`); no payload shape changed this polish.
- [x] Money: `formatMoney` still used for server amounts only; no client money calculation introduced.
- [x] Identity: `data-duty-id` / `data-asset-id` attributes only for DOM/QA identity, never rendered raw into product text.
- [x] Save/load: pure projection rendering on reload; subtitle and chips derive from fresh `getState()` on each render/sync.
- [x] Shown costs/eligibility match dispatch: `enabled`/`reason` and Confirm payloads untouched and still verbatim from C's live specs; full `description` and `limits` still shown inside confirm (`limits` also mirrored as chips verbatim).
- [x] Age/state gates: server-side unchanged; B adds zero eligibility gates.
- [x] No soft-locks: Cancel unchanged on all confirms; exhausted/disabled reasons still render verbatim on tiles alongside chips; links and Back unchanged and working.

Hygiene
- [x] Only B-owned files edited (`royalty.js`, `royalty.css`, `adapter.js`, `shell.js`, the two DOM test files, report/screenshots/evidence, own status row); shared B files re-read before editing; A/C files and contracts untouched.
- [x] No probability or balance changes.
- [x] All 19 DOM suites and 21 focused Python web tests run and pass (no Python server code changed this pass).
- [x] UI (B): native buttons preserved, chip contrast `#1d4ed8` on `#eef4ff` > 4.5:1, header name verified untruncated at 320 with subtitle readable, zero horizontal overflow at 390 and 320, wrap-safe chips (`white-space: normal; overflow-wrap: anywhere`), avatars unchanged.
- [x] No rare-path reliance on randomness: deterministic real state projections and fixed server specs asserted directly; effect-chip branch forced deterministically with a fixture `effects` array in DOM tests.

---

## Copy-polish follow-up: live C effect chips & adult-only cohort — PASS

C's queued fix landed (`kimi-c-b2-fix-r1.md` §Copy polish): `royal_duty` specs now carry server-formatted **`effects` label lists** (`["+5 approval", "+4 stress"]`), inline ints `approval_delta`/`stress_delta`, warm single-sentence `description` (flavour only, no mechanical prose), and cohort filtering so **adults get only the 5 adult duties** (`min_age: 18`, zero supervised youth duties). This resolves and **supersedes** item 1's interim `limits`-chip fallback and C ask in §1 above. No commit; B files only.

### B changes for the new fields
- `dutyEffectChips(a)` in `royalty.js` now returns labels from **`a.effects` (or `a.knownCosts` fallback) ONLY** — the `limits` fallback was **removed** so slot/cost boilerplate (`uses one yearly duty slot` / `no monetary cost`) is never emitted on duty tiles.
- `royal_duty` tiles render **ONE single chip line** (`<span class="v2ry-chip v2ry-effect-line">` with `chips.join(" · ")`) → literal `+5 approval · +4 stress` under the title. Only the single `royal_rest` tile keeps its one `limits` chip (`once per year`, non-repeated since there is only one rest tile); rest has no projected delta `effects` array and B never parses its prose.
- `adapter.js` `normalizeAction` also passes `approvalDelta` and `stressDelta` through from `approval_delta`/`stress_delta` (alongside `effects`) so raw integers are available too; B renders verbatim `effects` strings and never formats its own deltas.
- Full warm `description` (1 flavour sentence) stays behind Confirm in the duty Confirm panel, verbatim.

### Real unbridged Chromium verification on an ADULT royal (age 25)
Against real C specs and real A projection over HTTP, with **zero bridge/fetch interception/injection** (`kimi-b-b2-chip-evidence.json`, **5/5 checks PASS**, `all_pass: true`):
- **Server cohort verified against C's catalogue:** real server `available_actions` returned exactly **5** `royal_duty` specs for the age-25 royal, and **every one** resolved via `content.duty(duty_id)["min_age"] >= 18` (zero supervised youth duties) and carried a non-empty `effects` list.
- **One chip line, zero noise (390×844 and 320×568):** DOM had **5** `royal_duty` tiles; every tile contained **exactly 1** `.v2ry-chip` whose text was **byte-equal** to `spec.effects.join(" · ")` (`+5 approval · +4 stress`, `+6 approval · +6 stress`, `+7 approval · +7 stress`, `+8 approval · +8 stress`, `+4 approval · +5 stress` — includes the exact `+5 approval · +4 stress` sample). Tiles contained **no** `uses one yearly duty slot`, **no** `no monetary cost`, and **no** flavour `description` text. On the 390 shot all 5 adult tiles + rest tile now fit in a single phone viewport above the Finances card.
- **Description in confirm only:** clicking a duty tile opened the confirm inside `#v2ry-duties` containing the warm 1-sentence flavour `description` verbatim (verified 1 terminal period, no mechanical text); Cancel closed cleanly.
- **Reload:** after full page reload the 5 chip lines re-rendered **identically** from persisted real server specs.
- All **3** screenshots have document overflow **0** and overlay overflow **0**; **0** console errors and **0** uncaught exceptions.

### Tests after update
- `tests/web_v2_royalty_dom.mjs` — **60 checks pass** (updated one-chip-line `+5 approval · +4 stress` check, zero slot/limit fallback on `dutyEffectChips`, adapter `approvalDelta`/`stressDelta` passthrough check).
- All **19** `tests/web_v2_*_dom.mjs` suites pass; `test_web_m12_royalty` + `test_rules_royalty_b2` — **23 Python tests OK**; `git diff --check` clean.

New screenshots in `docs/collab/M12/`:
- `kimi-b-b2-polish3-duties-390x844.png` and `kimi-b-b2-polish3-duties-320x568.png` — 5 adult duties with clean `+X approval · +Y stress` chip lines + single rest tile, no slot/cost/prose noise.
- `kimi-b-b2-polish3-confirm-390x844.png` — warm 1-sentence description verbatim inside the open duty confirm panel.

### Mini self-check for this follow-up
- [x] Real C specs/real A projection via real server HTTP, zero bridge; C catalogue `min_age` cross-checked in Python for adult cohort.
- [x] Never parses `description` or formats deltas client-side (verbatim `effects` strings; explicit DOM test returns `[]` when `effects`/`known_costs` absent despite limits/prose).
- [x] Focus/Cancel/busy/typed 409 behaviour unchanged; warm `description` preserved verbatim in confirm; tests re-run and green.
- [x] Only B files edited (`royalty.js`, `adapter.js`, `tests/web_v2_royalty_dom.mjs`, this append, screenshots/evidence, own status row); overflow 0 at 390 and 320.
