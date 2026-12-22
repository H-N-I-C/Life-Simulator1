# M12 rules and content contract — FROZEN v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi C. **FROZEN v1, 2026-12-19 — Stage 1 reconciliation complete.** **Approved amendment:** public specs/events must support free confirmed royal designation/change/revocation separately from private wills. [Kickoff](00-kickoff.md) is normative. [A](01-contracts-A.md) owns mutations; [B](02-contracts-B.md) renders specs; [D](04-contracts-D.md) independently validates. All new content must be original: no real royal houses, identifiable biographies, heraldry or renamed existing-game storylines.

**Precedence:** user-approved kickoff → [Claude’s binding rulings](claude-stage1-rulings.md) → this reconciled contract. The pinned reconciliation below controls any older descriptive wording. [Freeze notes](freeze-notes.md) list the narrowly deferred decisions; they do not reopen Batch 1 identity interfaces.

## Pinned Stage 1 reconciliation

Register exactly six commands in both public action-id inventory and dispatch: visit, duty, rest, abdicate, designate, return, with the table's exact payloads. Strictly reject extra keys; missing/non-bool confirmation is 400, explicit false is 409; missing `person_id` is 400, explicit null revokes. Unknown person is 404; a known but ineligible candidate is 409. Translate A's input/eligibility errors to typed boundary errors. No self-exile or separate revoke command. Public `royal_rest` calls `A.rest`, not the zero-effect `decline_duty` seam; event decline uses `A.decline_duty`.

Claude Option A replaces C's mode/set picker proposal: generate one `royal_designate_heir` spec per eligible A candidate except current designee, with inline `{person_id, confirmed: true}`, empty inputs/costs, actor eligibility/reason and authored `description`. Add one explicit-null revoke spec only when designation exists, with the same confirmation dialect. Never use a second projection candidate inventory. Abdicate/return specs include inline `kingdom_id` and `confirmed: true`. `royalty_specs` participates in both school and adult action-spec branches; ordinary lives receive encounter specs, not member-only controls.

C owns production event/rule adapters, including `events.py` registration/serve-time gating and event-resolution input plumbing; A owns service/coordinator lifecycle/creator state edits. Extend `_resolve_event_v3` with validated `inputs` for an explicit event confirmation checkbox; accept `confirmed` only from the player's submitted boolean input, never from the stored operation alone. Use one registered `domain.royalty` effect route with A appliers, serve/resolve eligibility parity and `(events, [])` for effects whose money A already posts. Selection without confirmation must refuse before mutation; free keep-current/default choices remain usable.

Add read leaves `royal_sovereign`, `royal_designation` (`valid|stale|none`), and `royal_is_designated_heir` to the eight listed leaves, through the existing condition engine. Add three designation/change/revoke templates within the existing ten succession/exits templates, plus fallback narrative; this does not increase the 50-template minimum or task size. Life/house arc flags and scrutiny ids use A's pinned seams.

Publish `creator_kingdom_options()` as display-ready origin choices for B's pregame endpoint. Adopt the proposed original labels Aldenreach/House Vaelen, Norvale/House Orveth and Caelmere/House Sorelle; residence/economy anchors still require the explicit freeze-notes decision before dependent visit/residence behavior. Never replace economic country keys with kingdom labels.

## C1. Original catalogue and public entry

Proposed package `src/game/content/royalty/`: `kingdoms.json`, `houses.json`, `titles.json`, `duties.json`, `estates.json`; loaders validate schema versions, unique ids, references, age/cost/effect bounds and display labels. Kingdoms require residence mapping, household custom, scrutiny pressure and narrative identity. Estates reference existing asset data/authority, not a second property inventory. Publish at least three original kingdom/house settings; names and mapping are approval/freeze material, not sourced from real families.

Origin payload is A's optional ordinary-creator `royal_origin: {kingdom_id}`. A creates identities; C supplies authored names/customs and allowed mappings. Marriage entry uses an ordinary relationship with an actual graph-backed royal NPC; no `buy_title` or direct `become_sovereign` command.

Proposed encounter action `royal_household_visit {kingdom_id}` lives in ordinary Activities for eligible adults, has a free visit/decline path and a shared cooldown. First eligible visit guarantees an introduction opportunity to a bounded graph-backed adult household member, not guaranteed attraction or marriage. It reuses existing relationship consent/gates and has no follower/wealth requirement. No unlimited NPC spawning: persist encounter identity and expose subsequent People navigation. A owns NPC creation/state; C owns the public adapter and dialogue. Freeze age/cooldown/residence eligibility and actual relationship handoff before Stage 2.

## C2. Commands, specs and event adapters

Frozen public actions:

| Action | Payload / authority |
| --- | --- |
| `royal_household_visit` | `{kingdom_id}`; A encounter eligibility/creation |
| `royal_duty` | `{duty_id}` only; A duty applier |
| `royal_rest` | `{}`; A.rest authority, free |
| `royal_abdicate` | `{kingdom_id, confirmed: true}`; A current-office/age recheck |
| `royal_designate_heir` | `{person_id, confirmed}`; eligible person id sets/changes, explicit null revokes; A's designation applier; free and no cadence cap |
| `royal_request_return` | `{kingdom_id, confirmed: true}`; A return gate |

Ordinary marriage/divorce, asset and heir/will actions keep their existing ids and authorities; do not wrap them with inconsistent substitutes. Exile is an authored consequence with explicit warnings/free alternative, not an arbitrary “exile another person” tool. Payload/confirmation validation follows the binding rulings below; unregistered or ignored payload fields cannot ship.

Designation specs use A's candidate/holder authority and include any living eligible royal relative, not only children or playable heirs. Missing `person_id` is invalid input, distinct from explicit null revocation. The actor must be the reigning adult outside regency; set/change/revoke require explicit confirmation and typed refusal before mutation for stale office/candidate state. Publish the same candidate ids, costs (none), eligibility and reasons in command specs and any event choice. Add designation/change/revocation decisions and an ineligible-designee fallback consequence to the existing succession/exits event family, within its minimum ten templates; do not add a fourth item to an agent assignment. An event must not silently overwrite a designation or treat an unconfirmed option as confirmation: freeze an explicit confirmation field/step in the existing event dialect. Royal designation effects call A, never `write_will` or direct title/estate mutation; free keep-current/default alternatives remain enabled. Succession events display designated/default basis from A and do not choose an heir independently.

`royalty_specs(context)` reads A's one eligibility result per action and emits the existing `id/category/label/inputs/enabled/reason/known_costs` dialect. Category is `royalty`. Event instantiation uses that same query after targets/operations are materialized; resolution checks ownership, current office, budget, age, affordability and changed relationship state again before A mutates anything. Disabled choices carry the same reason; free alternatives remain enabled. No broad exception handler silently converts a missing authority to enabled.

Proposed v3 read leaves: `royal_member`, `royal_office`, `royal_birthright`, `royal_regency`, `royal_approval_at_least`, `royal_duty_available`, `royal_exiled`, `royal_arc_flag`. Validate allowed ids/types and actor scoping through the production condition engine. Royalty absence returns the appropriate false condition, not a grant. Do not implement a second condition evaluator.

Royal v3 effects resolve through named A appliers; scrutiny effects delegate to M11 with occurrence deduplication. No direct assignment to royalty envelopes, raw money increment, private inheritance changes or title promotion inside C's adapter. Materialize random outcomes on the passed saved stream once; resumed choices do not redraw. Ledger posting ownership/keys follow A's frozen mapping.

## C3. Fifty branching templates, six separate content tasks

Events proposed under `src/game/content/events/m12_royalty*.json`, ids prefixed `m12_roy_`. Every player-addressed decision uses the production public-audience dialect, at least two substantively different options, honest consequences and an always-available free alternative. Youth content is supervised; adult romance/contracts/irreversible exits are 18+. No real-person references, humiliation instructions or targeted harassment mechanic.

| Separate task | Minimum templates | Linked arc to author, including persisted branch consequences |
| --- | --- | --- |
| childhood/regency | 6 | A supervised first public appearance changes a later mentoring choice; adulthood ends regency without replaying rewards. |
| relationships | 8 | A commoner partnership sets privacy boundaries; later household invitation respects acceptance/decline and relationship state. |
| duties/service | 10 | A community commitment creates a later follow-through/conflict, with honest rest/reschedule alternatives. |
| estate stewardship | 8 | An access/maintenance decision changes a later estate-use event without granting saleable private ownership. |
| scrutiny/recovery | 8 | A misreported duty leads to response and recovery options using the same M11 scandal identity. |
| succession/exits | 10 | Preparing a successor affects an eventual handover; abdication/exile branches lead to commoner life or permitted reconciliation. |

Each task has only **three items**: (1) its single event family; (2) its linked arc/journal copy; (3) production serve/resolve/free-exit tests. The last family may contain more than one arc, but six is the milestone minimum overall. These summaries specify original premises, not scripts to imitate. Branch nodes can be among the 50 templates; changing kingdom labels or outcome RNG does not add to the distinct count.

For each template record id, family, production entry point, eligibility tree, options/effects, free alternative, cooldown and linked-arc prerequisites. For each arc provide a small branch graph with persisted owner/occurrence flags, at least one later choice or availability difference, decline/expiry route and succession behavior. Labels/captions must be display-ready and article-correct; no raw ids or promises of effects the applier does not perform.

## Freeze and acceptance

Freeze catalogue ids/schema, exact encounter route, all action/payload registrations, condition/effect vocabulary, lifecycle callbacks to A and six arc graphs before their implementation batches. A supplies numbers and eligibility; C authors bounded data using them. Stage 2 sequence: adapters/catalogues in kickoff batches 1–3, then the six individually released content tasks, then one integration audit with (1) registration/parity, (2) 50-event/arc inventory, (3) surrounding content regressions.

Tests must reach commands via GameService and events via production instantiate/resolve, including stale choices, $0/free exits, minors, exhausted duties, reload/replay, divergent crown/playable heir and ordinary commoner relationships. Forced event/encounter fixtures disclose their seam and cannot be the only evidence of production reachability.
