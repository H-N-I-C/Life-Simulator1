# Kimi A (t11) — M12 Stage 1: engine contract verification, handoffs and proposed amendments

**Scope:** Stage 1 only — read-only verification + contract reconciliation. **Zero production code, content or test edits.** Reconciled against the post-amendment drafts (`00-kickoff.md` FROZEN v1 rulings 5/6, `01-contracts-A.md` DRAFT v1), B/C/D's Stage 1 reports, and Claude's binding `docs/collab/M12/claude-stage1-rulings.md` (2026-12-19). Awaiting Claude's contract freeze + explicit Stage 2 release.

## 1. Verification of A-owned interfaces against current code

All references below were read directly from the working tree on `dev` (no `royalty` code exists yet — `src/game/features/royalty/` is greenfield).

### 1.1 Canonical family graph & sibling order — REAL GAP on `birth_order`

- **Parentage authority:** `env["graph"]["parentage"]` rows are `{child_id, parent_id, role: "biological"|"adoptive", source, confidence}` (`src/game/features/family_graph/graph.py:349-380` `add_parentage`). Adoptive and biological edges coexist with equal structural standing; biological edges enforce acyclicity and strict parent age > child age (`:365-376`).
- **GAP — no recorded birth/adoption ordinal exists.** `add_parentage` stores no `birth_order`, and its `turn` field is only passed by `add_parentage_op` (`transitions.py:90-100`); `normalize_envelope`/`migrate_v2` backfills missing edges in `player.children` iteration order (`graph.py:890-912`). Two adopted-at-age children or twins can share an age, and current `child.age` changes every year. **Freeze Amendment A-2:** add an optional immutable integer `birth_order` to `parentage` edges, stamped once at creation/backfill from recorded sibling entry order, tie-broken by stable `person_id`. Never sort by current age on read.
- **Bounded family traversal:** `_bio_children_of` (`graph.py:517-519`) filters biological only; royalty needs a shared child query over `parentage` edges with `role in ("biological", "adoptive")` (excluding step/other roles). `graph_relatedness` (`graph.py:522-591`) already computes display kinship categories (`parent_child`, `grandparent_grandchild`, `sibling`, `aunt_uncle_niece_nephew`, `first_cousin`) — reusable for `relationship_label` without duplicating genealogy.
- **Tree cycles:** `graph_tree` (`graph.py:625+`) is bounded; royalty's primogeniture walk must carry its own `visited: set` and reject duplicate/cyclic visits cleanly.

### 1.2 Playable/private succession vs crown succession — CRITICAL lifecycle traps

- **Playable eligibility is children-only:** `rule_actions.eligible_successors(player)` (`src/menus/rule_actions.py:8289-8293`) returns living `player.children` with `health > 0`; `write_will` (`src/game/features/legacy/wills.py:19-45`) likewise restricts `heir_id` and bequest heirs to living children. This stays **untouched** — the crown selector is a separate authority.
- **TRAP 1 — `_cmd_continue_as` rebuilds `Person` wrappers:** `service.py:3059-3236` constructs a NEW `Player` (`successor.person_id = child.person_id`), plus NEW `Parent`/`Sibling` objects reusing the old `person_id`s (`:3186-3225`), and resets `successor.relations`/`parents`/`children`. **Rule:** royalty membership, kinship and crown eligibility MUST resolve from `env["graph"]["parentage"]` + canonical `person_id` + `env["archive"]`/`dead_ids`, never from `Person` object identity or `player.relations` class wrappers. If a crown heir is not the playable continuation child, the crown must already have transferred before `_cmd_continue_as` runs — and when there is NO eligible playable child (or the player abdicates while alive), `_cmd_continue_as` never runs at all.
- **TRAP 2 — three separate player-death seams, all funnel through `stamp_death_record`:**
  1. `coordinator._player_death_check` (`coordinator.py:219-235`);
  2. `coordinator._decision_offer` auto/queued terminal events (`coordinator.py:313-322` and `:354-364`);
  3. `service._resolve_rule_pending` `finished_turn` surrender path (`service.py:3493-3502`).
  All three call `service.stamp_death_record(env)` (`service.py:2941-2951`) before any asset/will transfer. That makes `stamp_death_record` the exact single hook point to run the outgoing sovereign's death-transition **before** `legacy_records.finalize_life` snapshots `assets_view(env)["net_worth"]` — OR run crown transfer in `reconcile_crown` immediately after death status flips. Either way, crown estates must already be excluded from personal net worth (see §1.4).
- **TRAP 3 — NPC sovereign deaths have TWO non-identical paths:**
  - `coordinator._mortality_phase` (`coordinator.py:175-206`) removes dead relations, appends `dead_ids`/`archive`, clears `player.partner` and `child.mother/father` — and **does NOT call `family_graph.apply_death`** (so graph unions of a relation who dies of old age stay `"active"` until something else ends them!).
  - `service._apply_event_death` (`service.py:3261-3293`) removes/archives the relation AND calls `apply_death(env["graph"], pid, ...)` (`graph.py:945-968`, widowing active unions).
  **Consequence:** royalty's `reconcile_crown` cannot rely solely on union status or `apply_death`. Freeze hooks in BOTH `_mortality_phase` and `_apply_event_death`, plus a defensive `reconcile_crown` check in the `m7_events` royalty hook that verifies `kingdoms[kid]["sovereign_id"] not in env["dead_ids"]` (idempotent via `office_generation`).

### 1.3 Marriage, divorce, widowhood & creator origin

- **Marriage completion:** `form_union` (`graph.py:280-332`) via `form_union_op` (`transitions.py:64-74`); divorce via `weddings/core.py:306-390 divorce_union` (`end_union_op(..., "divorce")` at `:368`) and legacy `divorce_partner` (`rule_actions.py:1898`, C-owned). Widowhood happens through `apply_death` and `_mortality_phase`. Engagement/`record_offer` (`graph.py:420`) is NOT marriage. **Freeze:** `reconcile_membership(env, person_id, occurrence=None)` is invoked after union formation, divorce/dissolution and death transitions; a consort office/allowance requires an **active** union with a birthright member. Royal-born members keep `birthright: True` on divorce; former consorts get `courtesy_style: True` (display-only) and lose office/allowance entitlement immediately.
- **Creator:** `_validate_profile` (`service.py:2095-2125`) and `_new_game` (`service.py:2178-2355`). The creation fingerprint hashes the full JSON profile (`:2185-2187`) and same-`request_id` retries return the stored `creation.response` (`:2200-2218`) — so `royal_origin: {kingdom_id}` automatically gets byte-identical retry safety. Household/origin creation must run inside `_new_game` before `env["creation"]["response"] = state` (`:2286-2291`) so the creation snapshot already includes the bounded royal household.
- **HTTP boundary (B-owned):** `web/server.py:585-587` currently whitelists `("first_name", "last_name", "gender", "country", "appearance", "seed", "scenario")` — `royal_origin` is silently dropped at POST `/api/games` until B adds it (already flagged in B's Stage 1).

### 1.4 M5 crown estates — CRITICAL `owner_id=None` wildcard & net-worth/upkeep leaks

- **Net worth & Legacy consumers:** `assets_view` (`src/game/features/assets/projection.py:48-130`) sums every home/car/possession with `owner_id == player.person_id and status == "owned"`. `legacy_records.finalize_life` (`legacy/records.py:26-28`) reads `assets_view(env)["net_worth"]` into `net_worth_at_death`, and `:54-57` checks `h.get("owner_id") == pid and status == "owned"` for `owned_home_at_death`.
- **TRAP — `_require_owner` wildcard:** `assets/state.py:154-156` is `if record.get("owner_id") not in (None, person.person_id): raise PermissionError(...)`. An institutional crown home with `owner_id: None` would **pass** `sell_asset` (`:338-380`), `take_loan(..., secured_by=...)` (`:245-293`), and `insure` (`:419-440`)!
- **Other M5 paths:** `inherit_assets` (`assets/inheritance.py:21-33`) transfers every `status == "owned"` record with `owner_id == dead_id`; `run_finance_phase` (`assets/phase.py:80-100` and `:157-166`) bills personal home upkeep (`fin:upkeep:{id}:{age}`) and applies annual market drift on every `owner_id == player.person_id` owned home; `move_residence` (`places/residence.py:202-205`) deletes rented homes on move.
- **Freeze Amendment A-5:** crown estate records carry `"office_held": True, "kingdom_id": kid, "owner_id": None, "status": "owned", "mortgage_id": None, "tenancy": None` (reusing M5 home identity/valuation fields, zero parallel property table). Add an explicit `if record.get("office_held"): raise PermissionError("crown estates are held by the crown and cannot be sold, mortgaged or insured privately")` at the top of `_require_owner` (or the four appliers) BEFORE the `None` check; skip `office_held` in `inherit_assets`, `run_finance_phase` (upkeep AND drift), `assets_view` personal totals/`homes_out` (projected instead under `state.royalty.estates` with `use_line`/`residence_line`), and `finalize_life` `owned_home_at_death`.

### 1.5 Ledger, game-year authority & annual hook slot

- **Ledger:** `Ledger.post` (`src/game/finance.py:85-130`) posts to `account_owner_id` and resolves the Person via `_make_resolver`; `CATEGORIES` (`:19-25`) already includes `"income"`, `"transfer"`, `"expenses"`. Royalty allowance should post ONE `"income"` leg to the recipient's own `person_id` — **no institutional treasury account** (ruling 10/11).
- **GAME-YEAR TRAP:** `env["turn"]["turn_id"]` is minted as `f"t_{env['revision'] + 1:06d}"` (`src/game/rule_adapter.py:48`) — it is **revision-derived**, and `undo_year` keeps revision monotonic (`service.py:2590-2593`), so a redone year gets a NEW `turn_id`. Keying allowance or duty resets off `turn_id` would double-pay or reset early after undo/redo. **Freeze:** annual keys and reset markers use `("age", person.age, person.person_id)` (`m12:allowance:{kid}:{pid}:age{age}`), plus `generation` in the transition record. This is the same elapsed-age clock that fixed M11 scandal duration.
- **Coordinator slot:** `PHASE_ORDER` (`coordinator.py:17-27`) runs `year_start` (increments `player.age` at `:38`) → `finance` (phase 10) → `m7_events` (phase 15, post-hooks `legacy -> justice -> fame` in `_PHASE_HOOKS` at `:491-497`, resumable per the M11 fix). Freeze: register `("royalty", _hook_royalty)` **after `"fame"`** in `_PHASE_HOOKS["m7_events"]` (no phase reorder; interruption-resumable). The 18th-birthday regency clear runs in the `relations_age` annual-hook slot (`coordinator.py:690-696` pattern) or top of `_hook_royalty` — recommend the `relations_age` slot so a 17→18 sovereign is an adult before `m7_events` evaluates duties/allowance, with a `regency_cleared_generation` once-only marker (no extra allowance leg).
- **Midyear policy:** no midyear payout. Eligibility is evaluated once per person per age at `_hook_royalty`; a successor or new consort who arrives midyear receives their first allowance at the next seam. A minor sovereign under regency receives the sovereign allowance at the same seam; turning 18 does not re-award that year's allowance.

### 1.6 M11 scrutiny bridge & safe $0 exits

- **M11 appliers verified:** `fame/reputation.py:16-35 start_scandal(env, person, *, kind, label, severity=1) -> scandal_id` already applies `-12*severity` reputation, `-8*severity%` followers, and `+5*severity` stress; `resolve_scandal(env, person, scandal_id)` (`:47-55`) sets `status="faded"` and works with zero social accounts; `good_press(env, person, *, label)` (`:38-44`) gives `+6` reputation. Royal approval changes MUST be a separate explicit effect — never fold approval into `start_scandal`. A's royalty seam stores `occurrences[royal_occ]["scandal_id"] = scandal_id` and exposes `royal_scrutiny_scandal_id(env, occurrence_key) -> str | None`. `continue_as` resets fame (`close_accounts_on_death`, `service.py:3174-3181`), so no audience/scandal carries to the successor.
- **$0 exit housing TRAP:** `places.residence` is only `{city_id, since_turn}` (`places/state.py:12-16`); `resolve_residence` (`:178-188`) falls back to the creator country's first city at zero cost. However, `move_residence` (`places/residence.py:119-211`) enforces `move_requirements.min_cash` on every catalogue city (lowest is `$500` in `mountain_kingdom`, `cities.json:182-196`; `harbour_city` is `$2,000`) AND **closes the active job** (`residence.py:183-198`). Calling `move_residence` on abdication/exile would both block a $0 exit and strip an ex-royal's private career (violating ruling 12).
- **Freeze Amendment A-7:** crown residence is an `office_use` pointer in royalty state, not a private home. On abdication/sovereign exile, A updates `env["places"]["residence"]` directly to the kingdom's mapped commoner fallback `city_id` (or keeps the player's pre-accession residence if still valid), with NO `move_residence` call, NO cash leg, NO job closure, and NO deletion of private homes/pets/assets. Private homes/debts/businesses remain intact.

---

## 2. Pinned read/applier interfaces (answering Claude ruling 10)

Proposed module layout (all A-owned): `src/game/features/royalty/{__init__.py,state.py,succession.py,eligibility.py,appliers.py,lifecycle.py,projection.py}`.

### 2.1 Envelope shape (`env["royalty"]`, `schema_version: 1`)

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

Keeping `designation` **inside** `kingdoms[kid]` (rather than a separate top-level map) makes archiving on succession atomic and structurally prevents carry-over into a new reign. `_validate_envelope` (`service.py:662` pattern) normalizes absent `env["royalty"]` via `setdefault` + `ensure_royalty` validation. Reads never generate kingdoms, NPCs or payouts; uninvolved ordinary saves project `state.royalty = None`.

### 2.2 Pure read queries (never mutate, never raise raw KeyError)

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
   Covers all **living** members of the bounded royal household graph (children, grandchildren, siblings, cousins, plus living marriage-only spouses/renounced/exiled relatives so their `eligible: False` + `reason` comes from the SAME `_crown_block_reason` predicate). *Flag for Claude (within ruling 10's `eligible`/`reason` fields):* returning ineligible living household rows with `eligible: False` (rather than pre-filtering) lets C render disabled specs or event reasons without re-implementing kinship gates; C's Option A spec builder filters `c["eligible"] and c["person_id"] != current_designee`. If Claude prefers strictly eligible-only rows, C filters nothing and ineligible reasons are still available from `eligibility()`. Sorted in default primogeniture order.

4. **`effective_successor(env, kingdom_id: str) -> dict`**
   ```python
   {"person_id": str | None, "label": str | None, "relationship_label": str | None,
    "basis": "designated" | "default" | "none",
    "fallback_reason": str | None}
   ```
   Logic: if `des = kingdoms[kid]["designation"]` matches the current `(sovereign_id, office_generation)` and `_crown_block_reason(des.person_id) is None` → `basis="designated"`. Otherwise, if `des` was set and its designee is now ineligible, `fallback_reason` is that exact block reason; pick `succession_order[0]` with `basis="default"`, or `person_id=None, basis="none"` when the default order is empty. Pure read — does NOT clear/archive `designation`.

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

### 2.3 Mutating appliers (all accept `occurrence=None`, minting `f"m12:op:{env['royalty']['next_num']}"` and incrementing the undo-safe counter)

- `designate_heir(env, sovereign, *, person_id, confirmed, occurrence=None) -> dict` — returns `{"changed": bool, "designation": ...}`. Free ($0, **zero ledger legs**), no cadence cap; rechecks adult reigning holder, `not regency`, current `office_generation`, strict `confirmed is True`, and candidate crown eligibility (or revoke on explicit `None`). Does not touch wills, titles, assets or allowance at designation time. Records capped audit history inside the reign's `designation` record.
- `visit_household(env, person, kingdom_id, *, occurrence=None) -> dict` — returns `{"person_id": npc_pid, "created": bool, "visit_occurrence": str}`. Creates at most 4 persistent adult household NPCs lazily via saved RNG + canonical identity/graph creation; introduces the next unmet NPC as an acquaintance (never forced attraction/marriage).
- `perform_duty(env, person, *, duty_id, occurrence=None) -> dict` — returns `{duty_id, approval_delta, stress_delta, budget_used, budget_remaining}`. Applies approval clamp AND stress ONCE inside A (C's event adapter must not re-apply `stats.stress`).
- `decline_duty(env, person, *, duty_id=None, occurrence=None) -> dict` — free, 0 budget, 0 approval/stress delta; always legal for an involved royal.
- `rest(env, person, *, occurrence=None) -> dict` — once per age year, free, `-8` stress (clamped at 0), no approval delta.
- `abdicate(env, person, *, kingdom_id, confirmed, occurrence=None) -> dict` — returns the crown transition dict (§3 F6). Free, adult reigning holder outside regency; permanently sets `renounced=True` on the abdicator ONLY (children's birthrights intact), advances crown once via the shared selector.
- `apply_event_approval(env, person, delta, *, occurrence=None) -> int` — clamps 0–100, deduped by `occurrence`, no ledger leg; returns actual applied delta.
- `set_arc_flag(env, person, flag, value=True, *, scope="life", occurrence=None)` + read probe `arc_flag(env, person, flag, *, scope="life")` — `scope="life"` writes `lives[pid]["arc_flags"]`; `scope="house"` writes `kingdoms[kid]["arc_flags"]` (optionally `{value, person_id}` so a handover arc can test the SAME designated heir across lives).
- `start_royal_scrutiny(env, person, *, occurrence, kind, label, severity=1)` — delegates to `fame.start_scandal`, persists `occurrences[occurrence]["scandal_id"]`, returns `scandal_id`; read probe `royal_scrutiny_scandal_id(env, occurrence_key) -> str | None` for C's free recovery (`fame.resolve_scandal`).
- `request_return(env, person, *, kingdom_id, confirmed, occurrence=None) -> dict` — requires `exiled=True`, `person.age - exiled_at_age >= 1`; clears `exiled`, restores future default-order/designee eligibility, never unseats an incumbent or revives an archived designation, no back-pay.
- `set_exile(env, person, *, kingdom_id, occurrence=None)` — authored-consequence seam ONLY (Claude ruling 7: no voluntary self-exile command). Sets `exiled=True`; if sovereign, advances the crown once through the same transition selector and releases office residence/allowance.
- `reconcile_membership(env, person_id, *, occurrence=None)` / `reconcile_crown(env, kingdom_id, *, occurrence=None)` — idempotent lifecycle seams.

---

## 3. Cross-owner handoffs

### 3.1 To B (`web/**`, B-owned)
1. `web/server.py:585-587`: add `"royal_origin"` to the POST `/api/games` profile whitelist + pre-game GET kingdom catalogue endpoint (C supplies `creator_kingdom_options()`).
2. `adapter.js assetPayloadOf`: action-id-keyed branches for `royal_designate_heir` (pass `person_id` **by key presence** so explicit `null` survives, plus `confirmed: true`), `royal_abdicate` and `royal_request_return` (both pass `{kingdom_id, confirmed: true}` per Claude ruling 6), `royal_duty` (`{duty_id}`), `royal_household_visit` (`{kingdom_id}`). Exclude `category: "royalty"` from generic Activities dispatch; mount the self-hiding encounter card.
3. `state.royalty` stays `null` for uninvolved ordinary lives, non-null for consorts AND former/exiled members (ruling 12 return/history). No candidate array is projected (Claude ruling 2) — render candidate + Revoke tiles from C's Option A specs and `spec.description` verbatim.
4. Pending decision modals must stay above/hit-testable over `#v2RoyaltyOverlay` (reuse the M11 `closeV2Panels()` + restore guard).

### 3.2 To C (`src/menus/**`, `src/game/content/**`, C-owned)
1. Register all 6 `royal_*` command ids (no separate revoke id) and translate A's `ValueError` → 400 `invalid_input` / `PermissionError` → 409 `not_allowed` (A's appliers raise Python exceptions; C's `RuleError` mapper converts them at the command boundary).
2. Build Option A `royal_designate_heir` specs from `designation_candidates(env, kid)` (`eligible=True` and not current designee) + one `person_id: None` Revoke spec only when a designation exists; author the ruling-5/6 explanatory copy in `spec.description` (`known_costs: []`).
3. Add a `domain.royalty` v3 effect + serve-time `A.eligibility` option gate + thread `inputs` through `_resolve_event_v3` for the designation event's explicit confirmation checkbox (C's Stage 1 finding). Route `royal_rest` to `A.rest`, `perform_duty`/`decline_duty` to A, and do NOT double-apply stress or money outside A.
4. Residence mapping: anchor C's 3 fictional kingdoms (Aldenreach / Norvale / Caelmere) to existing M7 `cities.json` ids BEFORE Stage 2 authoring, and mark one low/zero-barrier city per kingdom as the commoner housing fallback. No real-world royal names/heraldry.

### 3.3 To D (`tools/**`, `tests/browser/**`, evidence — D-owned)
1. Read A's exported constants (`APPROVAL_*`, `DUTY_BUDGET_PER_YEAR`, `ALLOWANCE_BY_OFFICE`, `ENCOUNTER_*`, `RETURN_COOLDOWN_YEARS`) for validator bounds; never re-derive eligibility in the harness.
2. Use `env["royalty"]` removal for `strip_to_legacy_m12`; `royal_born` scenario fixture is allowed for non-J1 journeys (Claude ruling 12); J1 uses the real creator origin. Evidence viewports: **390×844 and 320×568** (Claude ruling 11).
3. Drain pendings to `cursor=year_start` before sampling end-of-year state (the M11 j8 lesson).

---

## 4. Unresolved numeric & policy values — proposed freeze values for Claude

| Constant / policy | Proposed value | Rationale / invariant |
| --- | --- | --- |
| `APPROVAL_START` / bounds | `50`; clamp `0..100` | Bands: `0–24 "Embattled"`, `25–49 "Strained"`, `50–74 "Trusted"`, `75–100 "Adored"`. `<25` lowers `estate_service` to `"reduced"` (narrative/hosting consequence only — never auto-abdicates, changes succession law, or underflows cash). |
| `DUTY_BUDGET_PER_YEAR` | `3` duty-count units per age year (`2` for `13–17` supervised youth) | Single unit = duty count (not hours). Resets at the yearly seam keyed by `person.age`. |
| Duty effects | `approval_delta` `+2..+8`, `stress_delta` `+2..+10`, `money_cost = 0` | Applied ONCE inside `perform_duty` (returns actual clamped deltas). C's `duties.json` validates within these bands; no paid-duty paywall. |
| `royal_rest` / `decline_duty` | Rest: once per age year, free, `-8` stress (floor 0), 0 approval, consumes 0 duty slots. Decline: unlimited/free, 0 deltas. | Always-available lawful free path with zero repeatable stress-farming loop. |
| `ALLOWANCE_BY_OFFICE` | Sovereign (adult or minor regency): `$30,000/yr`; active birthright consort: `$8,000/yr`; all other members/former spouses: `$0` | Posted once per age year as `category="income"` to the recipient's `person_id` (`m12:allowance:{kid}:{pid}:age{age}`). No midyear payout; turning 18 clears regency without a second allowance. |
| Encounter cadence | `ENCOUNTER_MIN_AGE = 18`, `ENCOUNTER_COOLDOWN_YEARS = 1`, max `4` persistent adult NPCs per kingdom | Bounded, reuses met NPCs; acquaintance only, no wealth/marriage purchase. |
| Exile return | `RETURN_COOLDOWN_YEARS = 1` full age year; free, confirmed | Restores future claim/designee eligibility only; never unseats an incumbent, revives an archived designation, or grants back-pay. |
| Crown upkeep / fallback | Non-cash `estate_service: "full" \| "reduced"` derived from approval; commoner fallback = existing M7 `city_id` written directly to `places.residence` | Zero crown cash legs, zero secret personal-cash debits, zero `min_cash` block, zero job loss on exit. |

---

## 5. Proposed contract amendments & acceptance fixtures

### 5.1 Amendments to `01-contracts-A.md` (for Claude's freeze pass)

- **A-1 (§A1 envelope):** Adopt the `new_royalty_state()` layout in §2.1 (designation nested per kingdom; `next_num` counter; house-scoped `arc_flags` on `kingdoms[kid]`). Register `env.setdefault("royalty", new_royalty_state())` in `service._validate_envelope`; migration grants no kingdoms, titles, NPCs or money.
- **A-2 (§A2 sibling order):** Add optional immutable `birth_order: int` to `env["graph"]["parentage"]` edges (A-owned `family_graph/graph.py:add_parentage` stamps the next sibling ordinal at creation; legacy backfill assigns sequentially once). Sibling sort is `(birth_order, child_id)` — never current age. Traverse both `biological` and `adoptive` edges with a `visited` set.
- **A-3 (§A2 queries):** Pin the exact return shapes in §2.2 (Claude rulings 9–10). Flag: `designation_candidates` returns living household rows including `eligible: False` + `reason` so disabled/ineligible reasons share `_crown_block_reason`.
- **A-4 (§A2 lifecycle hooks):**
  - Player death → hook crown transition in `stamp_death_record` (`service.py:2941`) OR immediately before it at the three terminal sites (`coordinator.py:224, 316, 358`; `service.py:3502`) so the crown/designation is resolved once before `finalize_life` and before `_cmd_continue_as`.
  - NPC death → hook BOTH `coordinator._mortality_phase` (`:183-197`) and `service._apply_event_death` (`:3288`), backed by an idempotent `reconcile_crown` in `_hook_royalty`.
  - Union/divorce/widowhood → `reconcile_membership` after `form_union_op`, `divorce_union`/legacy divorce, and widowhood.
  - Creator → `_new_game` before `creation["response"]` snapshot (`service.py:2286`).
- **A-5 (§A3 crown estates):** Single marker `office_held: True` + `kingdom_id` + `owner_id: None` on M5 home records. Block in `_require_owner`/`sell_asset`/`take_loan`/`insure` BEFORE the `owner_id is None` wildcard; exclude from `inherit_assets`, `run_finance_phase` (upkeep + drift), `assets_view` personal net worth/homes list, and `finalize_life` `owned_home_at_death`.
- **A-6 (§Projection):** Strike "eligible candidate choices" from `state.royalty` per Claude ruling 2 — C's Option A specs are the sole candidate list. `royalty_view` is non-null for former/exiled members too.
- **A-7 (§A3 exits & year clock):** Key all annual counters/allowance legs by `(person_id, person.age)`, never revision-derived `turn_id`. Register `("royalty", _hook_royalty)` last in `_PHASE_HOOKS["m7_events"]`; clear regency once at the 18th-birthday `relations_age` hook. Exits write `places.residence["city_id"]` directly to the commoner fallback without calling `move_residence` (preserving $0 cash and private employment).
- **A-8 (§A3 duties/approval/allowance constants):** Freeze the §4 table so A, C, B and D consume one numeric source.

### 5.2 Worked family + acceptance fixtures (pinned for Stage 2 tests)

**Family fixture F0:** Founder sovereign `K0` (House Vaelen, kingdom `aldenreach`, generation 1). Eldest biological child `A` (birth_order 0), younger biological child `B` (birth_order 1), younger adopted child `C` (birth_order 2, adopted at age 6). `A` has child `A1`; `A1` has child `A1a` (age 10). `A`'s spouse `P` married in (no birthright); `B`'s spouse `Q` is independently royal-born in `aldenreach`. Private will of `K0` names `B` as playable heir and bequeaths a private cottage.

- **F1 — Default order & branch traversal:** `succession_order` = `[A, A1, A1a, B, C]` (absolute primogeniture pre-order; adopted `C` has equal standing). When `A` dies or renounces, `A1` and `A1a` still precede `B`. Marriage-only `P` is absent from `succession_order`; independently royal-born `Q` keeps her own birthright position. A pre-M12 save loads with `env["royalty"]` empty and `state.royalty is None`.
- **F2 — Set/change/revoke designation (public command):** Adult `K0` (age 30) dispatches `royal_designate_heir {person_id: B, confirmed: true}` → `designation.person_id == B`, `effective_successor.basis == "designated"`, while `succession_order[0]` remains `A` and the private will still names `B`/`A1` untouched. Zero ledger legs, revision +1. Re-designate to `A1a` (age 10, minor) → succeeds, only `A1a` is the effective successor. Revoke via `{person_id: null, confirmed: true}` → designation null, effective successor `A` (`basis="default"`). C's Option A specs omit `A1a` while designated and show the Revoke spec only while a designation exists.
- **F3 — Typed refusal matrix (no mutation, revision/ledger/will unchanged):**
  - `{}` (missing `person_id`), `person_id: 123`, or missing/non-bool `confirmed` → 400 `invalid_input` (never revokes).
  - `{person_id: B, confirmed: false}` → 409 `not_allowed`.
  - Marriage-only `P`, dead/renounced/exiled candidate, or unrelated commoner → 409 `not_allowed` (unknown person id → 404).
  - Minor/regency sovereign, non-sovereign heir `A`, or former sovereign re-sending an old payload after `K0` abdicates → 409 `not_allowed` (office-generation + holder recheck).
  - Any of these with an open pending decision → 409 `pending_decision` at `service._execute`.
- **F4 — Minor designee & regency:** `K0` designates 10-year-old `A1a` and dies → `A1a` receives crown + office + crown-estate use together; `kingdoms.aldenreach.regency == True`. Minor `A1a` cannot designate/revoke or abdicate. At the 18th-birthday `relations_age` hook, regency clears ONCE (`regency_cleared_generation == 2`); re-running the hook or undo/redo never re-awards office or an extra allowance.
- **F5 — Ineligible-at-death fallback (incl. exile & vacant crown):** `K0` designates `B`; before death `B` renounces (case 1) or is exiled by an authored event consequence (case 2). At `K0`'s death, the shared selector revalidates → crown, office and crown estates go to default heir `A` (`basis="default"`, `fallback_reason` recorded in `transitions` and `history`), never a vacant crown merely because the designation lapsed. Outgoing designation is archived (`kingdoms.aldenreach.designation is None`); when `B` later returns from exile, `B` regains future default eligibility (`[A, A1, A1a, B, C]`) but does NOT unseat `A` or resurrect `K0`'s archived choice. If `A`, `A1`, `A1a`, `B`, `C` are all dead/renounced/exiled, `effective_successor.basis == "none"` and the crown is vacant until an explicit reconciliation/return.
- **F6 — Crown + estates vs private inheritance across two transitions:** `K0` abdicates at `$0` (confirmed) in favor of designated `B`. Crown, office and `office_held` estates transfer atomically to `B` (`office_generation` 1→2, transition row `{cause: "abdication", basis: "designated", previous: K0, new: B}`); `K0.renounced == True` while `A1`'s birthright survives. `K0` keeps the private cottage, receives a free commoner `places.residence` with zero `min_cash` charge and keeps any private job; `assets_view(K0)` and `finalize_life` never count the crown estate. Later, `B` dies without a new designation → default primogeniture (`A`) succeeds. New reign starts with `designation is None` and fresh personal approval (`50`), while M11 fame/audience does not carry over.
- **F7 — Estate sink isolation:** Attempting public `sell_asset`, collateral `take_loan(secured_by=crown_home)`, `insure`, `write_will` bequest, or `continue_as` transfer on an `office_held` asset is refused/excluded; `run_finance_phase` posts zero upkeep/insurance legs for crown estates.
- **F8 — Durability, determinism & interruptions:** After designate → change → revoke and across a sovereign death, fresh `GameService` reload is byte-identical; `undo_year` after an intervening `age_up` restores the exact pre-age designation, `office_generation`, ledger and RNG streams; redo is byte-identical and does not double-pay the annual allowance. Twin runs on seeds 12101/12203/12309 × `PYTHONHASHSEED` 0/1/42 produce identical succession orders and transition histories, with ambient/global RNG untouched.

---

## 6. Stage 1 self-check

- [x] Read-only Stage 1: no production, content, test or tool files modified; no commit.
- [x] Every interface above was verified against current source lines (not assumed from older milestone contracts).
- [x] Reconciled with Claude's `claude-stage1-rulings.md` (Option A spec shape, single candidate inventory, `{kingdom_id, confirmed: true}` on abdicate/return, `occurrence=None` undo-safe counter, rich dict shapes, 390×844 + 320×568 viewports).
- [x] Flagged for Claude's decision: `designation_candidates` including living `eligible: False` household rows (with verbatim reasons) vs strictly eligible-only rows; proposed numeric constants in §4 await ratification at contract freeze.
- [x] Remaining blockers to Stage 2: Claude's reconciled freeze of `01-contracts-A.md` (+ B/C/D cross-refs) and explicit Stage 2 batch-1 release.
