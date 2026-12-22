# M12 web UI contract — FROZEN v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi B. **FROZEN v1, 2026-12-19 — Stage 1 reconciliation complete.** **Approved amendment:** show and control a reigning adult's free, confirmed heir designation/change/revocation. Scope and batches: [kickoff](00-kickoff.md). Dependencies: [A](01-contracts-A.md) projection and [C](03-contracts-C.md) advertised specs. Do not calculate succession, approval, prices or eligibility in JavaScript.

**Precedence:** user-approved kickoff → [Claude’s binding rulings](claude-stage1-rulings.md) → this reconciled contract. The pinned reconciliation below controls any older descriptive wording. [Freeze notes](freeze-notes.md) list the narrowly deferred decisions; they do not reopen Batch 1 identity interfaces.

## Pinned Stage 1 reconciliation

Use A's frozen shapes, including `succession: {order, excluded}`, `designation: {active, person_id, label, valid, reason_line, reign_label}` and `effective_successor`; do not substitute B's earlier `designated_person_id` aliases or bare succession array. Pass through `royalty: raw.royalty || null`, including consorts/former/exiled members. No candidate list in the projection.

Claude Option A is binding: render C's repeated-id candidate tiles, omit the current designee, and show one explicit-null Revoke tile only while a designation exists. No candidate picker or client-generated choices. Render `spec.description` verbatim inside the M5-dialect Confirm/Cancel panel; render A's `designation.reason_line` as the card intro. An explicit Confirm sends inline `confirmed: true`; Cancel sends nothing. Preserve `person_id: null` by key presence and route action-specific payloads, rather than generic `person_id` → target conversion. Abdicate/return carry `{kingdom_id, confirmed: true}`; duty carries `{duty_id}` only. Exile has no command tile.

B owns POST `/api/games` whitelist support for `royal_origin` and GET `/api/royalty-kingdoms`, backed by C's `creator_kingdom_options()`. Exclude category `royalty` from generic Activities dispatch; render ordinary encounter specs in self-hiding `#v2RoyaltyEncounterMount`. Register Royal Household in menu/history dispatch, live updates, `isV2PanelOpen`, `closeV2Panels`, restoration guard and feature CSS. Preserve person-sheet layering and pending-modal hit-testing.

Stable selectors: `#v2RoyaltyOverlay`, `#v2ry-succession`, `#v2ry-default-order`, `#v2ry-designation`, `#v2ry-effective-successor`, `#v2ry-candidates`, `#v2ry-revoke-heir`; claimant/candidate rows expose `data-person-id`, tiles `data-action-id`, revoke `data-revoke="1"`. Normalized tile identity must distinguish repeated command ids. `mountRoyalty(root, hooks)` reads current hooks each update and returns `{update(), unmount()}`.

## B1. Entry and household identity

Extend the ordinary creator with an optional royal-origin choice populated from server catalogue data. Default is ordinary; only send `royal_origin` when selected. Explain birth into a house versus sovereign office; no special-mode selector or paid unlock. Preserve the existing creator's retry/error behavior and keyboard operation.

Royal Household screen uses the existing full-screen feature/panel pattern, reached through the existing menu when relevant. Keep the header sparse: no second obligatory royal chip competing with age/name/cash/fame. Ordinary lives receive their encounter opportunity in existing Activities/People flows, without an empty household screen or a fake claim button.

Identity card: authored kingdom/house/title labels, birthright versus consort status, office versus courtesy style, and regency explanation. Person rows use existing avatars and navigation. Relationship actions stay with existing People/relationship surfaces; royalty displays the context and links there. Pending/ineligible data must display an honest empty state, not speculative relatives or raw ids.

## B2. Duties, finances and scrutiny

Duty card renders A's remaining annual/time budget and C's action specs. Use existing confirmation UI with verbatim known costs, time/stress effects where projected, enabled/reason and typed refusal. A server refusal refreshes availability; client disablement alone is never the enforcement. A free rest/decline option stays usable at $0. Preserve ordinary Occupation actions and explain any server-projected conflict.

Finance card separates allowance entitlement/last payment from personal income, and **office-use estates** from **private assets**. Show server amounts and next-year eligibility, not a client forecast. Office-use estate cards have no invented sell/mortgage/bequest controls. Link private assets/businesses to existing M5/M10 surfaces. Show fallback housing/service changes without implying private property was confiscated.

Scrutiny shows server-projected effects and M11 scandal/recovery summaries; link to Fame when relevant. Do not create an NPC feed, compose box, harassment control or duplicate reputation meter. Distinguish approval from M11 reputation in plain copy. Render authored event/post/journal text verbatim.

## B3. Succession, exit and phone interaction

Succession card renders the server's ordered claimants, title holder, reason for exclusion where provided, and minor regency state. Link to M8 family tree and completed-life records. Explicitly distinguish crown successor from chosen playable/will heir. A will editor must never offer a crown estate or promise to assign a throne.

Alongside the default primogeniture order, display the designated heir, current validity/fallback reason and effective crown successor verbatim from A. For the reigning adult outside regency, render C's `royal_designate_heir` candidate-scoped tiles (one C spec per eligible relative, including grandchildren/siblings; omit the current designee) and change/revoke controls. Set/change/revoke all require confirmation, show no monetary cost, and explain that crown/office/crown estates transfer on succession, not now; private wills are unaffected. Revoke means return to default order, not removal of a person's birthright. Minors/regents/nonholders have no enabled designation controls. Handle stale/ineligible candidate refusals without inventing eligibility or editing the displayed order locally. Cover the candidate tiles and confirmation with keyboard, phone-width, fresh-load and Back tests within the existing succession-view task.

Adult abdication uses existing confirmation components with a plain permanent-consequence summary and cancel. Exile is read-only status from authored consequences; return controls show A's conditions and current office/allowance/residence consequences. Do not suggest return displaces an incumbent. Free ordinary-life/housing fallback is reachable without a balance prerequisite. After exit, preserve access to history and People/Occupation/Assets.

At **390×844 and 320×568**, all cards/actions wrap without horizontal overflow. Tables of relatives become readable lists on phones; no tiny succession tree is the only route. Native buttons, visible focus, meaningful names and existing avatar behavior; state rerenders retain/restore focus. A pending decision must be visible and hit-testable over an open or history-restored Royal Household panel, preserving M11's modal fix and intended person-sheet layering.

## Public integration and evidence

Panel `#v2RoyaltyOverlay`, mount `#v2RoyaltyMount`, module `web/static/features/royalty/{royalty.js,royalty.css}`, export `mountRoyalty(root, hooks)` returning `{update(), unmount()}`; history panel `royalty`. Use the existing normalized state and action dispatch pipeline. Registry/adapter changes require payload round-trip tests; no raw operation ids or engine debugging fields in product flows.

Each released batch contains at most three kickoff items. For each: targeted DOM checks and one production browser path using real GameService/HTTP. Final browser evidence includes creator entry, consort context, duty perform/decline, title order, finances, free exit, keyboard focus, reload/back and pending-modal hit-testing at both widths. Record seed, viewport, fixture seam, public commands, screenshots, console/uncaught errors and overflow. A DOM shim pass is not a real-browser pass.

Freeze checklist: exact A projection schema and C spec payloads; entry/menu visibility; role of existing People/Assets/Legacy screens; focus/back behavior; screenshot selectors. No client-only workaround for missing server gates or labels.
