# M12 rules and content contract — DRAFT v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi C. **Not frozen; no Kimi work before Claude review and user approval.** [Kickoff](00-kickoff.md) is normative. [A](01-contracts-A.md) owns mutations; [B](02-contracts-B.md) renders specs; [D](04-contracts-D.md) independently validates. All new content must be original: no real royal houses, identifiable biographies, heraldry or renamed existing-game storylines.

## C1. Original catalogue and public entry

Proposed package `src/game/content/royalty/`: `kingdoms.json`, `houses.json`, `titles.json`, `duties.json`, `estates.json`; loaders validate schema versions, unique ids, references, age/cost/effect bounds and display labels. Kingdoms require residence mapping, household custom, scrutiny pressure and narrative identity. Estates reference existing asset data/authority, not a second property inventory. Publish at least three original kingdom/house settings; names and mapping are approval/freeze material, not sourced from real families.

Origin payload is A's optional ordinary-creator `royal_origin: {kingdom_id}`. A creates identities; C supplies authored names/customs and allowed mappings. Marriage entry uses an ordinary relationship with an actual graph-backed royal NPC; no `buy_title` or direct `become_sovereign` command.

Proposed encounter action `royal_household_visit {kingdom_id}` lives in ordinary Activities for eligible adults, has a free visit/decline path and a shared cooldown. First eligible visit guarantees an introduction opportunity to a bounded graph-backed adult household member, not guaranteed attraction or marriage. It reuses existing relationship consent/gates and has no follower/wealth requirement. No unlimited NPC spawning: persist encounter identity and expose subsequent People navigation. A owns NPC creation/state; C owns the public adapter and dialogue. Freeze age/cooldown/residence eligibility and actual relationship handoff before Stage 2.

## C2. Commands, specs and event adapters

Proposed new public actions (names freeze jointly with A):

| Action | Payload / authority |
| --- | --- |
| `royal_household_visit` | kingdom id; A encounter eligibility/creation |
| `royal_duty` | duty id and optional materialized occurrence id; A duty applier |
| `royal_rest` | empty; A decline/rest authority, free |
| `royal_abdicate` | confirmation token/flag under existing confirmation dialect; A current-office/age recheck |
| `royal_request_return` | empty or kingdom id when unambiguous validation requires it; A return gate |

Ordinary marriage/divorce, asset and heir/will actions keep their existing ids and authorities; do not wrap them with inconsistent substitutes. Exile is an authored consequence with explicit warnings/free alternative, not an arbitrary “exile another person” tool. Exact payload/confirmation validation is a Stage 1 freeze item; unregistered or ignored payload fields cannot ship.

`royalty_specs(context)` reads A's one eligibility result per action and emits the existing `id/category/label/inputs/enabled/reason/known_costs` dialect. Category proposed `royalty`. Event instantiation uses that same query after targets/operations are materialized; resolution checks ownership, current office, budget, age, affordability and changed relationship state again before A mutates anything. Disabled choices carry the same reason; free alternatives remain enabled. No broad exception handler silently converts a missing authority to enabled.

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
