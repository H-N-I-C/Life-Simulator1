# M12 engine contract — DRAFT v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi A. **Not frozen; no Kimi work before Claude review and user approval.** [Kickoff](00-kickoff.md) governs scope. All identifiers/interfaces below are proposed, not claims of existing APIs. Reconcile with actual existing authorities before freeze; never add parallel romance, genealogy, property or finance systems.

## A1. Identity and family authority

Proposed package: `src/game/features/royalty/`. One additive `env["royalty"]` envelope, `schema_version: 1`:

| Record | Proposed fields / lifetime |
| --- | --- |
| kingdoms | kingdom id → house id, founding/root person id, sovereign person id or null, office generation, regency flag; save-wide |
| members | person id → kingdom/house id, entry route, birthright, renounced flag, exile flag, active office/style; persistent identity history |
| lives | person id → approval, annual duty usage/year, entitled status, encounter cooldown, arc flags; owner-scoped |
| transitions | immutable occurrence, kingdom, previous/new holder, cause, age/year; save-wide |
| occurrences | applied transition/event identities and annual allowance identities; persisted |

Family edges, birth/adoption order and living status come from existing canonical people/graph records. Do not copy parent/child lists into royalty. Personal counters cannot use a wildcard owner; a successor starts their own counters while retaining their pre-existing identity/rights. Migration creates empty records and preserves ordinary saves without generating kingdoms, NPCs or payouts during reads.

Initialization is an explicit optional normal-creator origin, `royal_origin: {kingdom_id}`; absent means ordinary. A validates C's selected kingdom and registers a bounded initial household in the existing graph once. Designate the founding sovereign/line and player's place explicitly; origin does not mean immediate adulthood or automatically sovereign. Generated adults/children use existing identity creation and saved RNG. Creator retry must return the same life without adding relatives.

Marital membership follows actual existing marriage completion; engagement alone is insufficient. Divorce/widowhood reconciliation revokes marital office and allowance, with ordinary relationship data intact. Courtesy styles for former spouses are display history only, no continuing office entitlement. Royal-born spouses retain their own birthright. Cross-house marriages must keep each person's home lineage separate from marital style; there is no personal union/merged kingdom mechanic in M12.

## A2. Succession and exits

Proposed read authorities: `membership(env, person_id)`, `succession_order(env, kingdom_id)`, `eligibility(env, person, action_id, payload)`, `royalty_view(env)`. Eligibility returns `{enabled, reason, known_costs}` and is pure. C uses it for specs/serve-time checks and A rechecks immediately before mutation.

Succession traverses the bounded founding family's descendant graph in absolute-primogeniture preorder. Sibling order uses canonical recorded birth/adoption order, then stable person id as tie-break; freeze the exact existing source field. A deceased or renounced person's descendants remain traversable. Exclude dead, personally renounced and currently exiled candidates; spouses do not acquire birthright by marriage. Birth/adoption establish equal child standing. Reject cycles/duplicate visits. Empty eligible order yields a vacant crown. No arbitrary age requirement: a minor can inherit under regency.

Worked fixture: founder's eldest child A precedes younger B; A's child A1 precedes B. If A dies or renounces, A1 still precedes B. Marrying A gives partner P no position. An adopted younger child C follows B under the same recorded sibling ordering. A will naming B as playable heir does not displace A1 as crown successor.

Death/abdication transaction: capture completed-life facts → remove outgoing office entitlement → choose crown successor once from canonical family facts → transfer office-use rights → run existing private-estate/will/continuation handling without crown assets → journal distinct office/private inheritance outcomes. Freeze exact hook insertion points against current service code. Never auto-select the playable heir. NPC sovereign death must invoke the same transition reconciliation when the existing lifecycle marks that person dead; no new world simulator.

Regency is a sovereign-state flag, not another player or title holder. Supervised youth actions remain available; adult contracts and abdication refuse. At the holder's 18th birthday, clear regency once without re-awarding office or an extra allowance.

Proposed appliers: `perform_duty`, `decline_duty`, `abdicate`, `set_exile`, `request_return`, `reconcile_membership`, `reconcile_crown`, `annual_hook`. Freeze payloads with C. Abdication requires a confirmed current adult sovereign and permanently renounces that person's rights, not descendants'. Exile suspends the person's office/use/allowance; if sovereign, advance the crown once. Exile does not erase birthright. A permitted return restores future eligibility, never unseats an incumbent or grants back-pay. If a crown is vacant, filling it requires an explicit reconciliation occurrence, not a projection side effect. Repeated exit/return actions cannot mint money or duplicate titles.

## A3. Duties, finance and integration

Freeze before Stage 2: approval start/bounds and deltas, yearly duty/time budget, youth/adult gates, allowance bands and eligible offices, encounter cadence, return prerequisites and cooldowns. Approval is personal public-service trust, not inherited fame; a successor's inherited royal identity does not copy a predecessor's approval score. Numbers are not delegated independently to UI or QA.

One game-year authority must drive duty resets and allowances; never parse revision-derived turn ids as elapsed years. Prefer the existing year/age lifecycle, with persisted occurrence identity stable across interruptions. Insert the annual hook in a named existing phase and preserve established hook/RNG order, including M11's resumable hook behavior. Freeze its order relative to death, succession, property bills and allowance payment. No posthumous, pre-entry or retroactive grant.

Allowance is an authored household entitlement paid once per eligible recipient/year, not a collectible repeatable action. Contract must freeze whether midyear office changes wait until next yearly seam or receive a capped share; proposed policy is **no midyear payout**, next seam only. Publish the amount and next eligibility. Treasury/public-budget simulation remains excluded.

Crown estates reuse M5 asset identity/valuation with institutional ownership and explicit office-use metadata. They never enter private sale, collateral, bequest, liquidation, debt recovery or personal net-worth totals. Reconcile existing owner filters across all those paths, not just the new UI. Private assets/debts/businesses continue unchanged. Crown upkeep uses a fixed catalogue-funded service provision, not player cash or an invented treasury account; if unavailable, reduce services and offer ordinary housing. Freeze how that provision is represented without duplicate asset expense posting. Any actual money transfer uses the existing ledger authority and valid account/owner types.

Proposed occurrence forms: `m12:allowance:{kingdom}:{person}:{year}`, `m12:duty:{person}:{occurrence}`, `m12:transition:{kingdom}:{generation}`, and `m12:event:{person}:{event_occurrence}:{effect}`. Existing domains retain their own ledger categories; occurrence ownership/once-only posting must be reconciled with their APIs. C does not also post A's money effects.

Scrutiny delegates to M11 scandal/recovery appliers with a persisted mapping from the royal occurrence to the resulting scandal id. Royal approval changes are separate explicit effects. No duplicate scandal store; no automatic account/follower grant. Free recovery remains possible even without a social account.

Safe exits release office residence without forcing paid relocation. Use an existing free housing option or a documented extension of the existing housing authority; freeze its concrete id/gate before implementation. Personal possessions and debt never disappear merely because an office ends.

## Projection and acceptance

`state.royalty` is null/absent for uninvolved ordinary lives, otherwise provides display-ready `identity`, `office`, `regency`, `approval`, `duties`, `allowance`, `estates`, ordered `succession`, `history`, `scrutiny_summary`, `exit_status` and existing person/Legacy navigation ids. Include labels, units, reasons, private-versus-office-use distinctions and capped/empty cases; no raw-id fallback in product copy. C's advertised actions remain the sole UI action inventory.

Owner batches are exactly A1/A2/A3's staged work as sequenced in the kickoff, not one giant assignment. Each delivered batch includes public-command regression coverage for its own behavior. Final acceptance: two title transitions, divergent crown/playable heirs, minor/vacant states, $0 exits, annual and stale-action parity, no crown-asset leakage, fresh-service resume, migration and byte-identical undo/replay with ambient RNG unchanged.

Handoffs: A owns `service.py`/coordinator lifecycle edits and shared projection assembly; C owns rule/event adapters. B consumes only frozen projections. D reads constants and tests production paths. Exact files and lifecycle ordering are mandatory Stage 1 freeze items.
