# M12 engine contract — FROZEN v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi A. **FROZEN v1, 2026-12-19 — Stage 1 reconciliation complete.** [Kickoff](00-kickoff.md) governs scope. **Approved amendment:** a reigning adult sovereign can designate/change/revoke an eligible royal-family heir; valid designation overrides primogeniture and carries crown estates/office. Interfaces below are implementation contracts, not claims of existing APIs; never add parallel romance, genealogy, property or finance systems.

**Precedence:** user-approved kickoff → [Claude’s binding rulings](claude-stage1-rulings.md) → this reconciled contract. The pinned reconciliation below controls any older descriptive wording. [Freeze notes](freeze-notes.md) list the narrowly deferred decisions; they do not reopen Batch 1 identity interfaces.

## Pinned Stage 1 reconciliation

State layout and exact read return types are pinned in the **Frozen shapes** section below, incorporating A Stage 1 §§2.1–2.2. `designation` is nested under each kingdom, not a second top-level map; `next_num` is an undo-safe monotonic operation counter. Queries are pure and must not mint ids or populate state during a read.

Every mutator accepts `occurrence=None`; A mints `m12:op:{next_num}` after successful validation when absent, increments the saved counter, and deduplicates supplied server occurrences. `start_royal_scrutiny` is included: its report signature requiring `occurrence` is superseded. Client payloads never provide occurrence keys. Annual allowance identity is separately stable: `m12:allowance:{kid}:{pid}:age{age}`; duty/rest year keys use `(person_id, person.age)`, not revision-derived turn ids.

Frozen mutators and results: `designate_heir(..., person_id, confirmed, occurrence=None) -> {changed, designation}`; `visit_household(env, person, kingdom_id, *, occurrence=None) -> {person_id, created, visit_occurrence}`; `perform_duty(..., duty_id, occurrence=None) -> {duty_id, approval_delta, stress_delta, budget_used, budget_remaining}`; `decline_duty(..., duty_id=None, occurrence=None)` (zero deltas); `rest(..., occurrence=None)`; `abdicate(..., kingdom_id, confirmed, occurrence=None) -> transition`; `request_return(..., kingdom_id, confirmed, occurrence=None)`; `set_exile(..., kingdom_id, occurrence=None)` (consequence-only); `reconcile_membership(env, person_id, *, occurrence=None)`; `reconcile_crown(env, kingdom_id, *, occurrence=None)`; `apply_event_approval(env, person, delta, *, occurrence=None) -> actual_delta`; `set_arc_flag(env, person, flag, value=True, *, scope="life", occurrence=None)` with matching `arc_flag` read; `start_royal_scrutiny(..., kind, label, severity=1, occurrence=None) -> scandal_id` with `royal_scrutiny_scandal_id(env, occurrence_key) -> str|null`. House flags live in `kingdoms[kid].arc_flags`; life flags in `lives[pid].arc_flags`. A alone applies duty stress/approval and actual ledger effects; C returns no duplicate money leg.

Lifecycle insertion points: initialize royal origin in `_new_game` before its stored creation response; reconcile actual union formation/divorce/widowhood, including legacy paths; crown transition at `stamp_death_record` before completed-life capture/private transfer, including terminal decisions and no-playable-heir deaths. NPC mortality in both coordinator and event-death paths reconciles membership/crown, with an idempotent defensive annual check. Stable graph/person ids survive `_cmd_continue_as` wrapper replacement. Parentage traversal includes biological and adoptive edges, deduplicating children/visits; canonical immutable sibling ordinals are backfilled once without changing ordinary heir selection.

Annual royalty hook follows `legacy → justice → fame → royalty` in the existing resumable `m7_events` hook registry. Clear regency once at the 18th-birthday `relations_age` seam, guarded by office generation. No midyear payout or second grant on adulthood; entitlement is evaluated at the annual payment seam. Preserve saved hook progress and RNG order.

Crown M5 home marker: `office_held: true`, `kingdom_id`, `owner_id: null`, `status: "owned"`, `mortgage_id: null`, `tenancy: null`, plus existing asset identity/valuation fields. Reject office-held records **before** the existing null-owner wildcard in private owner checks; exclude from sale/collateral/insurance/wills/inheritance, personal homes/net-worth/death-home totals, and personal finance upkeep/drift. Project them only under royalty estates. This null owner is not a grant of personal ownership. No treasury account or personal upkeep debit. Free office exit uses a royalty-owned residence-release applier to restore a valid prior city or mapped fallback without paid `move_residence`, job closure or private asset/pet deletion.

Proposed numeric bands, consort allowance eligibility and exact city mappings still require Claude's decisions listed in freeze notes before their consuming batches; they are not silently ratified here.

## A1. Identity and family authority

Package: `src/game/features/royalty/`. One additive `env["royalty"]` envelope, `schema_version: 1`:

| Record | Proposed fields / lifetime |
| --- | --- |
| kingdoms | kingdom id → house id, founding/root person id, sovereign person id or null, office generation, regency flag; save-wide |
| members | person id → kingdom/house id, entry route, birthright, renounced flag, exile flag, active office/style; persistent identity history |
| lives | person id → approval, annual duty usage/year, entitled status, encounter cooldown, arc flags; owner-scoped |
| transitions | immutable occurrence, kingdom, previous/new holder, cause, age/year; save-wide |
| designation | per kingdom: outgoing sovereign person id, office generation, designated person id or null, change occurrence; scoped to that reign, with audit history |
| occurrences | applied transition/event identities and annual allowance identities; persisted |

Family edges, birth/adoption order and living status come from existing canonical people/graph records. Do not copy parent/child lists into royalty. Personal counters cannot use a wildcard owner; a successor starts their own counters while retaining their pre-existing identity/rights. Migration creates empty records and preserves ordinary saves without generating kingdoms, NPCs or payouts during reads.

Initialization is an explicit optional normal-creator origin, `royal_origin: {kingdom_id}`; absent means ordinary. A validates C's selected kingdom and registers a bounded initial household in the existing graph once. Designate the founding sovereign/line and player's place explicitly; origin does not mean immediate adulthood or automatically sovereign. Generated adults/children use existing identity creation and saved RNG. Creator retry must return the same life without adding relatives.

Marital membership follows actual existing marriage completion; engagement alone is insufficient. Divorce/widowhood reconciliation revokes marital office and allowance, with ordinary relationship data intact. Courtesy styles for former spouses are display history only, no continuing office entitlement. Royal-born spouses retain their own birthright. Cross-house marriages must keep each person's home lineage separate from marital style; there is no personal union/merged kingdom mechanic in M12.

## A2. Succession and exits

Read authorities: `membership(env, person_id)`, `succession_order(env, kingdom_id)` (default order), `designation_candidates(env, kingdom_id)`, `effective_successor(env, kingdom_id)`, `eligibility(env, person, action_id, payload)`, `royalty_view(env)`. Eligibility returns `{enabled, reason, known_costs}` and is pure. C uses it for specs/serve-time checks and A rechecks immediately before mutation. Designation candidates include living eligible family members beyond children (grandchildren, siblings, other eligible relatives) in the bounded canonical kingdom family; never restrict them to M2/M8 playable heirs. A marriage-only spouse is not eligible; independent royal birthright is not negated by marriage. Use the same age-independent candidate eligibility as crown succession, so a minor designee can inherit under regency.

Applier `designate_heir(env, sovereign, *, person_id, confirmed, occurrence=None)` sets/changes designation, with `person_id=None` revoking it. Free, no annual limit/cooldown, confirmed on set/change/revoke. Recheck adult reigning holder, no regency, current office generation and candidate eligibility before mutation; stale requests from a former holder refuse typed 409. Do not mutate private wills, title holders, assets or allowance at designation time. Persist/reload/undo the record and history; duplicate requests cannot duplicate effects. At succession validate again, prefer the still-eligible designee, else use default primogeniture; record why a designation was bypassed. Consume/archive it with the outgoing reign, never carry it into the next reign.

Succession traverses the bounded founding family's descendant graph in absolute-primogeniture preorder. Sibling order uses canonical recorded birth/adoption order, then stable person id as tie-break: stamp immutable integer `birth_order` on canonical parentage edges at creation/backfill, once, from sibling entry order; never current age. A deceased or renounced person's descendants remain traversable. Exclude dead, personally renounced and currently exiled candidates; spouses do not acquire birthright by marriage. Birth/adoption establish equal child standing. Reject cycles/duplicate visits. Empty eligible order yields a vacant crown. No arbitrary age requirement: a minor can inherit under regency.

Worked default fixture: founder's eldest child A precedes younger B; A's child A1 precedes B. If A dies or renounces, A1 still precedes B. Marrying A gives partner P no position. An adopted younger child C follows B under the same recorded sibling ordering. A private will naming B as playable heir does not displace A1. A valid royal designation of B does displace A1 for crown/office/crown estates, without changing the private will; revocation or B becoming ineligible restores the default A1 path.

Death/abdication transaction: capture completed-life facts and outgoing reign's designation → remove outgoing office entitlement → revalidate designation and choose that successor or default primogeniture once from canonical family facts → transfer crown, office and crown-estate use rights together → archive outgoing designation → run existing private-estate/will/continuation handling without crown assets → journal distinct office/private inheritance outcomes and any fallback reason. Freeze exact hook insertion points against current service code. Never auto-select the playable heir. NPC sovereign death must invoke the same transition reconciliation when the existing lifecycle marks that person dead; no new world simulator.

Regency is a sovereign-state flag, not another player or title holder. Supervised youth actions remain available; adult contracts and abdication refuse. At the holder's 18th birthday, clear regency once without re-awarding office or an extra allowance.

Appliers: `perform_duty`, `decline_duty`, `abdicate`, `set_exile`, `request_return`, `reconcile_membership`, `reconcile_crown`, `annual_hook`. Freeze payloads with C. Abdication requires a confirmed current adult sovereign and permanently renounces that person's rights, not descendants'. Exile suspends the person's office/use/allowance; if sovereign, advance the crown once. Exile does not erase birthright. A permitted return restores future eligibility, never unseats an incumbent or grants back-pay. If a crown is vacant, filling it requires an explicit reconciliation occurrence, not a projection side effect. Repeated exit/return actions cannot mint money or duplicate titles.

## A3. Duties, finance and integration

Freeze before Stage 2: approval start/bounds and deltas, yearly duty/time budget, youth/adult gates, allowance bands and eligible offices, encounter cadence, return prerequisites and cooldowns. Approval is personal public-service trust, not inherited fame; a successor's inherited royal identity does not copy a predecessor's approval score. Numbers are not delegated independently to UI or QA.

One game-year authority must drive duty resets and allowances; never parse revision-derived turn ids as elapsed years. Prefer the existing year/age lifecycle, with persisted occurrence identity stable across interruptions. Insert the annual hook in a named existing phase and preserve established hook/RNG order, including M11's resumable hook behavior. Freeze its order relative to death, succession, property bills and allowance payment. No posthumous, pre-entry or retroactive grant.

Allowance is an authored household entitlement paid once per eligible recipient/year, not a collectible repeatable action. Contract must freeze whether midyear office changes wait until next yearly seam or receive a capped share; proposed policy is **no midyear payout**, next seam only. Publish the amount and next eligibility. Treasury/public-budget simulation remains excluded.

Crown estates reuse M5 asset identity/valuation with institutional ownership and explicit office-use metadata. They never enter private sale, collateral, bequest, liquidation, debt recovery or personal net-worth totals. Reconcile existing owner filters across all those paths, not just the new UI. Private assets/debts/businesses continue unchanged. Crown upkeep uses a fixed catalogue-funded service provision, not player cash or an invented treasury account; if unavailable, reduce services and offer ordinary housing. Freeze how that provision is represented without duplicate asset expense posting. Any actual money transfer uses the existing ledger authority and valid account/owner types.

Proposed occurrence forms: `m12:allowance:{kingdom}:{person}:{year}`, `m12:duty:{person}:{occurrence}`, `m12:transition:{kingdom}:{generation}`, and `m12:event:{person}:{event_occurrence}:{effect}`. Existing domains retain their own ledger categories; occurrence ownership/once-only posting must be reconciled with their APIs. C does not also post A's money effects.

Scrutiny delegates to M11 scandal/recovery appliers with a persisted mapping from the royal occurrence to the resulting scandal id. Royal approval changes are separate explicit effects. No duplicate scandal store; no automatic account/follower grant. Free recovery remains possible even without a social account.

Safe exits release office residence without forcing paid relocation. Use an existing free housing option or a documented extension of the existing housing authority; freeze its concrete id/gate before implementation. Personal possessions and debt never disappear merely because an office ends.

## Projection and acceptance

`state.royalty` is null/absent for uninvolved ordinary lives, otherwise provides display-ready `identity`, `office`, `regency`, `approval`, `duties`, `allowance`, `estates`, default ordered `succession`, `designation` (person/label/current validity/reason/reign), `effective_successor` (person/label/designated-or-default basis), `history`, `scrutiny_summary`, `exit_status` and existing person/Legacy navigation ids. Keep default order visible alongside the override. Include labels, units, reasons, private-versus-office-use distinctions and capped/empty cases; no raw-id fallback in product copy. C's advertised actions remain the sole UI action inventory.

Owner batches are exactly A1/A2/A3's staged work as sequenced in the kickoff, not one giant assignment. Each delivered batch includes public-command regression coverage for its own behavior. Final acceptance: two title transitions, divergent crown/playable heirs, minor/vacant states, $0 exits, annual and stale-action parity, no crown-asset leakage, fresh-service resume, migration and byte-identical undo/replay with ambient RNG unchanged.

Handoffs: A owns `service.py`/coordinator lifecycle edits and shared projection assembly; C owns rule/event adapters. B consumes only frozen projections. D reads constants and tests production paths. Exact files and lifecycle ordering are mandatory Stage 1 freeze items.


## Frozen shapes

```python
def new_royalty_state() -> dict:
    return {
        "schema_version": 1,
        "next_num": 1,            # undo-safe monotonic counter (M11 gig_count pattern)
        "kingdoms": {},           # kid -> {kingdom_id, house_id, founder_id, sovereign_id,
                                #         office_generation: int, regency: bool,
                                #         regency_cleared_generation: int|None,
                                #         estate_service: "full"|"reduced",
                                #         arc_flags: {},
                                #         designation: None | {
                                #             "sovereign_id": pid, "office_generation": int,
                                #             "person_id": pid, "set_occurrence": str,
                                #             "set_age": int, "audit": [...]
                                #         }}
        "members": {},            # pid -> {person_id, kingdom_id, house_id, entry_route,
                                #         birthright: bool, renounced: bool, exiled: bool,
                                #         exiled_at_age: int|None, courtesy_style: bool,
                                #         joined_age: int, departed_age: int|None}
        "lives": {},              # pid -> {approval: int, duty_used: int, duty_age: int|None,
                                #         rest_age: int|None, encounter_age: int|None,
                                #         introduced_npc_ids: [...], arc_flags: {}}
        "transitions": [],        # append-only crown audit rows (see F6)
        "occurrences": {},        # occ_key -> {"kind": str, "scandal_id": str|None}
    }
```

1. **`membership(env, person_id: str) -> dict | None`**
   Returns `None` for non-members; otherwise:
   ```python
   {"person_id": str, "kingdom_id": str, "house_id": str,
    "entry_route": "birth" | "marriage", "birthright": bool,
    "renounced": bool, "exiled": bool,
    "office": "sovereign" | "consort" | None,
    "courtesy_style": bool, "is_sovereign": bool,
    "membership_label": str, "title_label": str | None, "style_label": str | None}
   ```

2. **`succession_order(env, kingdom_id: str) -> list[str]`** *(Claude ruling 9)*
   Returns eligible default-order claimant `person_id`s ONLY (no designation applied, no ineligible rows). Pre-order DFS over the bounded founder's `parentage` children (`biological` + `adoptive`, equal standing), sorted per node by `(edge.birth_order, child_id)`. A dead/renounced/exiled node's children are still traversed in their branch slot. Unknown kingdom → `[]`. Shared `_crown_block_reason(env, kid, pid) -> str | None` excludes: non-birthright (marriage-only spouse), dead (`dead_ids`/archive), personally renounced, and currently exiled. No minimum age.

3. **`designation_candidates(env, kingdom_id: str) -> list[dict]`** *(Claude ruling 10)*
   ```python
   [{"person_id": str, "label": str, "relationship_label": str,
     "minor": bool, "eligible": bool, "reason": str | None}]
   ```
   Living bounded-family rows may include diagnostic `eligible: False` entries with A's shared exclusion reason. C emits specs only for `eligible: True` and omits the current designee. This query is not projected as another candidate inventory. Order is deterministic canonical family preorder; no client sorting.

4. **`effective_successor(env, kingdom_id: str) -> dict`**
   ```python
   {"person_id": str | None, "label": str | None, "relationship_label": str | None,
    "eligible": bool, "reason": str | None,
    "basis": "designated" | "default" | "none",
    "fallback_reason": str | None}
   ```
   Logic: if `des = kingdoms[kid]["designation"]` matches the current `(sovereign_id, office_generation)` and `_crown_block_reason(des.person_id) is None` → `basis="designated"`. Otherwise, if `des` was set and its designee is now ineligible, `fallback_reason` is that exact block reason; pick `succession_order[0]` with `basis="default"`, or `person_id=None, basis="none"` when the default order is empty. `eligible` is true exactly when a successor was selected; `reason` is null then, otherwise a display-ready vacancy reason. Pure read — does NOT clear/archive `designation`. The `"none"` vacancy basis is A’s proposed extension, explicitly reserved pending Claude’s decision in freeze notes; the rest of this shape is pinned.

5. **`eligibility(env, person, action_id: str, payload: dict) -> dict`**
   Always returns `{"enabled": bool, "reason": str | None, "known_costs": list}` (never throws on unknown catalogue ids; unknown `action_id` raises `ValueError`). Payloads per Claude rulings 1/5/6:
   - `royal_household_visit`: `{"kingdom_id": str}`
   - `royal_duty`: `{"duty_id": str}`
   - `royal_rest`: `{}`
   - `royal_abdicate`: `{"kingdom_id": str, "confirmed": bool}`
   - `royal_designate_heir`: `{"person_id": str | None, "confirmed": bool}` — missing `"person_id"` key is invalid (distinct from explicit `None` revoke)
   - `royal_request_return`: `{"kingdom_id": str, "confirmed": bool}`
   Specs evaluate capability with `confirmed: True` inline; dispatch/appliers reject missing/non-bool `confirmed` with `ValueError` (400 `invalid_input`) and explicit `confirmed: False` with `PermissionError` (409 `not_allowed`).

6. **`royalty_view(env) -> dict | None`**
   Non-null for birth members, consorts, and former/exiled members (so history/return stays reachable); `None` for uninvolved ordinary lives. Keys: `identity`, `office`, `regency`, `approval` (`{value, band_label, line}`), `duties` (`{remaining, budget, line, conflict_line}`), `allowance` (`{entitled, amount, line, last_payment_line, next_year_line}`), `estates` (`{rows: [{asset_id, label, tier, current_value, use_line, residence_line}], service_label, private_note_line}`), `succession` (`{order: [{person_id, name, style_label, relation_label, minor, status_label}], excluded: [{person_id, name, exclusion_reason}]}`), `designation` (`{active, person_id, label, valid, reason_line, reign_label}`), `effective_successor` (`{person_id, label, basis, basis_label, fallback_reason}`), `history` (`[{text}]`), `scrutiny_summary` (`{lines: [str]}`), `exit_status` (`{state_label, line, return_line, housing_line}`).
   **Per Claude ruling 2:** NO `candidates` list in `royalty_view` — C's `royal_designate_heir` specs are the sole UI candidate inventory.
