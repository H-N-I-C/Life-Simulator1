# Kimi C — M12 Stage 1 verification and contract reconciliation (C side)

**Stage 1 only: no code, catalogue, event content or contract file edited. No commit.**
Owner report for C's three Stage 1 items: (1) verify C's rule/spec/event adapters
against current code; (2) list A authorities C consumes and open values; (3)
propose amendments — including the designated-heir spec/command and related events.

**Versions reconciled:** read against the CURRENT user-approved kickoff FROZEN v1
(including ruling 5/6 designated-heir amendment at `00-kickoff.md:26–27`) and the
updated DRAFT contracts (`01-contracts-A.md`, `02-contracts-B.md`,
`03-contracts-C.md`, `04-contracts-D.md` — all carry the amendment header), plus
peer Stage 1 notes `kimi-b-stage1.md` and `kimi-d-stage1.md`. The contract drafts
already absorbed much of the amendment; this report verifies what still needs
reconciliation and supplies exact code-level seams and payload shapes.

---

## 1. Verification of C's rule, spec and event adapters against current code

### 1.1 Public command registration and dispatch (`royalty` actions)
- **Allowlist & dispatch (`src/game/service.py`):** `GameService.command`
  (`service.py:2375–2431`) admits an action iff it is in
  `("age_up","spend_time","resolve_decision","undo_year")`, in
  `rule_actions.ACTION_IDS` (plus `_TARGET_ACTIONS`, `_SELF_ACTIONS`,
  `_PARENT_ACTIONS`, `_OFFER_ACTIONS`), or added by one of A's explicit feature
  `ACTION_IDS` loops. Every non-special action falls through to
  `self._cmd_rule_action(env, action, payload, request_id)`
  (`service.py:2528–2530`), which runs `rule_actions.apply_action(ctx, action,
  payload, random)`, posts `result["money_entries"]` once via
  `rule_adapter.post_money_entries` and journals `result["events"]`
  (`service.py:3311–3341`).
- **Clean C-only routing (no `service.py` edit needed for C commands):** add the
  six C2 public action ids — `royal_household_visit`, `royal_duty`, `royal_rest`,
  `royal_abdicate`, `royal_designate_heir`, `royal_request_return` — to
  `rule_actions.ACTION_IDS` AND to a new `_ROYALTY_SELF_ACTIONS` dict checked in
  `apply_action` beside `_FAME_SELF_ACTIONS` (`rule_actions.py:1128–1132`).
  Unhandled ids hit `unknown action` (`rule_actions.py:1176`). Avoid adding a
  second list of names in `src/game/features/royalty/ACTION_IDS` unless A's list
  is IDENTICAL to C's command ids — M11 showed split lists (`fame.ACTION_IDS`
  contains `post_update`, `join_track`, etc., which are not C's command names).
  **Proposal: C owns the royalty command allowlist in `rule_actions.ACTION_IDS`
  alone; A's appliers are called from C's handlers and are not directly
  command-dispatched.** (Service's existing `request_id` + payload-fingerprint
  replay store at `service.py:2465–2472` and `expected_revision` check at
  `service.py:2473` then give free duplicate-request dedupe for command retries.)
- **Exact payload validation:** C2 forbids unregistered/ignored payload fields,
  and many legacy C handlers ignore extras. The strict dialect already exists in
  `rule_actions.py:1786–1792` (`required - args.keys() or args.keys() - allowed`
  plus value type checks; `_require_int` already rejects bool-as-int). Use it for
  all six handlers BEFORE calling A. Specific `royal_designate_heir` rule from
  C2: distinguish `"person_id" not in payload` -> 400 `invalid_input` from
  explicit `"person_id": None` (revocation); `confirmed` must be the strict bool
  `True` (`payload.get("confirmed") is True`, not truthy `"yes"`/`1`) or C
  refuses before A with `invalid_input` (A's applier also rechecks `confirmed`).
  For revoke, C passes `person_id=None` explicitly to A; never omit the kwarg.
- **Typed HTTP status & exception translation (hard constraint):**
  `_cmd_rule_action` (`service.py:3318–3321`) and `_resolve_rule_pending`
  (`service.py:3433–3436`) catch ONLY `(rule_actions.RuleError, GraphError)` and
  map: **409 ONLY for `code in ("not_allowed", "refused", "not_adult")`**, **404
  for `not_found`**, and **400 for every other code**. `command()` has **no outer
  `except PermissionError`** (grep found `except PermissionError` only in
  feature-specific paths, not the command wrapper). A's appliers raise
  `PermissionError` (forbidden/eligibility) and `ValueError` (bad value).
  Therefore C's handlers and domain-effect applier MUST catch `PermissionError`
  and re-raise `RuleError("not_allowed", str(e))`, and `ValueError` as
  `RuleError("invalid_input", str(e))` — exactly C's `_fame_op` pattern at
  `rule_actions.py:3227–3230`. Recommended mapping for designation:
  malformed/missing keys -> `invalid_input` (400); unknown/non-graph `person_id`
  string -> `not_found` (404) or `invalid_input` (400) (freeze ONE; C suggests
  `not_found` 404 to match decision/option 404 convention, or `invalid_input` —
  pick one and tell D for negative checks); real person failing eligibility,
  minor/regency sovereign, former sovereign, unconfirmed flag ->
  `not_allowed` (409).
- **Global service guards C inherits and must reflect in specs:**
  - Open pending decision: `service.py:2485–2489` refuses every command except
    `resolve_decision`/`continue_as`/`undo_year` with 409 `pending_decision`.
    Mirror in `royalty_specs`: when `env.get("pending")` is set, either leave
    `enabled` as A's pure rule result and note service gate OR disable with a
    service-level reason — freeze ONE rule so spec/dispatch parity tests don't
    flag false mismatches (C recommends A's `eligibility` include this pure
    check, or C's spec wrapper applies it uniformly and documents it in parity
    tests as a service-gate overlay; never compute client-side).
  - Incarceration: `service.py:2497–2503` blocks any action not in
    `justice_mod.custody_allows(action)`. A owns custody allowlist — decide at
    freeze which royalty actions (likely NONE except maybe nothing) are
    prison-legal, and have A's `eligibility` return the same reason for others.
  - Death: `service.py:2490–2493` blocks non-continuation actions when
    `env["status"] != "alive"` — posthumous crown designation is impossible via
    commands by construction (and A rechecks living sovereign).
  - School enrollment: `apply_action` blocks only `_SCHOOL_BLOCKED_ACTIONS`
    (`rule_actions.py:~1100`); keep `royal_duty`, `royal_rest` and royal
    designation/visit ids OUT of `_SCHOOL_BLOCKED_ACTIONS` and gate minors
    individually via A's `eligibility` (kickoff #7 supervised youth duties).

### 1.2 `royalty_specs` registration, category and B's payload transport
- **Register in BOTH branches of `action_specs`:** `action_specs(context)`
  (`rule_actions.py:946–965`) returns separate lists for in-school and non-school
  players. `place_specs` and `goal_specs` appear in BOTH. Add `royalty_specs(context)`
  to BOTH lists — royal-born children in school still need `royal_rest`, youth
  `royal_duty` and (for non-player? player minor sovereign) supervised specs with
  disabled/adult reasons where appropriate, and B renders disabled reasons
  verbatim. Never gate school pupils solely by omitting specs.
- **Category `"royalty"` trap (confirmed by B's report §1c):** `"royalty"` is not
  in `adapter.js` `ACTION_CATEGORIES` or `GENERAL_CATEGORIES`, so current
  `game.js:999–1003` generic-Activities filter would dump royalty specs into
  generic `#actionList`, where `onAction` ignores `assetPayload` and skips any
  confirm panel. **Adopt B's proposal (C agrees):** keep `category: "royalty"`
  for ALL six specs; B adds `a.category !== "royalty"` to the `general` exclusion
  (`game.js:1000–1001`), renders full royalty controls inside Royal Household,
  and mounts a small self-hiding `#v2RoyaltyEncounterMount` on Activities that
  renders ONLY `royal_household_visit` specs through royalty's own payload/confirm
  runner (zero empty card when none advertised — satisfies B1 and C1 without
  splitting category or touching C's spec `id`s). Also B's `normalizeState`
  must pass `royalty: raw.royalty || null` (`adapter.js:112` area — B's Stage 1
  catch, C cross-signs).
- **Inline spec payload keys vs `assetPayloadOf` (`web/static/adapter.js:141–190`):**
  `assetPayloadOf` is a single-return `if` chain (FIRST match wins; unmatched ->
  `null`). It ALREADY maps `person_id` -> `{person_id}` (line 175) and
  `target_id` -> `targetId` (`adapter.js:200`, sent as `body.target_id` by
  `sendAction` `game.js:1523–1527`). It does **NOT** map `kingdom_id` or `duty_id`.
  **B handoff (small, verified):**
  - Add to `assetPayloadOf` (put `kingdom_id` branch able to merge `duty_id` or
    never co-locate both on one spec — simplest: never put both on one spec):
    `if (a.kingdom_id) return { kingdom_id: a.kingdom_id };`
    `if (a.duty_id) return { duty_id: a.duty_id };`
  - For `royal_designate_heir` C recommends **one set/change picker spec + one
    revoke spec** (details §3.2): set/change spec carries `person_id` inside
    `inputs` `choices` (not as inline `person_id` — avoids `assetPayloadOf`
    short-circuit confusion), so B's royalty module builds command payload from
    its confirm panel (`person_id` + `confirmed`) and for revoke explicitly
    sends `{person_id: null, confirmed}`. If C instead used inline `person_id`
    per-candidate specs, `assetPayloadOf` already forwards non-null
    `person_id` — but null would be dropped by `if (a.person_id)`, so explicit
    B revoke payload mapping is still needed.
  - **Input field names (verified against B's actual code, common silent bug):**
    - For `type: "choice"` inputs, both `adapter.js` `normalizeInput`
      (`adapter.js:232–239`) AND `web/static/v2/inputs.js:11` `buildInputRow`
      read **`input.choices`** (list of `{id, label}` or strings) — NOT
      `input.options`. Emitting `"options"` would produce an empty `<select>`!
    - `buildInputRow` + `collectInputs` (`inputs.js:6–80`) ALSO support
      **`type: "boolean"`** checkboxes producing a real `boolean` value that
      defaults to `checked = False` (collectInputs reads DOM state directly,
      so an untouched checkbox deterministically sends `False`, and an
      untouched choice `<select>` sends its first option's string id — avoids
      the M11 fame `confirmValues` `{}` trap when B uses `buildInputRow` /
      `collectInputs` or initializes defaults on open).
  - B's royalty confirm panel must merge inline `assetPayload` AND collected
    `inputs` and add `confirmed: true` from its explicit confirm checkbox (or
    from confirm-panel confirm button mapped to `confirmed: true` in payload —
    C's server accepts `confirmed` bool either from checkbox input or B's
    dialog button, since B's dialog already IS a separate confirm step; for
    C's uniform server rule C checks payload `confirmed is True` and B maps its
    confirm button click to `confirmed: true`).

### 1.3 Confirmation dialect — C2/A2 names (`confirmed`) and event confirmation gap
- **No generic server `confirm` handling today:** `rule_actions.py:1765` notes
  "confirm is a UI concern"; C's only server-side confirmation pattern is the
  two-step pending `surrender_confirm` (`rule_actions.py:8231–8278`, via
  `_RESOLVER_KINDS`). A two-step pending for royalty would block every other
  command while open (`service.py:2485`) and collide with pending-decision
  UI. **Adopt `confirmed: true` boolean payload flag** matching updated C2
  `{person_id, confirmed}` and A2 `designate_heir(..., confirmed, occurrence)`,
  enforced server-side by C's handler AND A's applier. Apply the SAME payload
  convention `confirmed: true` to `royal_abdicate` (and rename C2's prose
  "confirmation token/flag" to exact boolean key `confirmed` so `royal_abdicate`
  and `royal_designate_heir` don't ship two flag names). For `royal_abdicate`,
  spec can also carry optional display-only `confirmation` summary text field
  for B's dialog — freeze optional spec field `confirmation_text` (B ignores or
  renders; no eligibility logic attached).
- **Event explicit confirmation — real code gap found:** updated C2 requires an
  event designation option to use "an explicit confirmation field/step in the
  existing event dialect". Verified B's side ALREADY renders option inputs:
  `web/static/v2/choice.js:92–132` and `event.js:163–233` build controls per
  `opt.inputs` and pass `collectInputs(...)` to `onResolve(opt.id, inputs)`;
  `normalizeOption` (`adapter.js:267`) maps option `inputs` via `normalizeInput`;
  `service.py:2666` reads `payload.get("inputs")` and `_resolve_rule_pending`
  passes it to `rule_actions.resolve_choice` (`service.py:3415`).
  **BUT in C's `rule_actions.py` the v3 generic branch drops `inputs`:**
  `resolve_choice` dispatches generic event pendings at `rule_actions.py:1213`
  to `_resolve_event_pending` (`rule_actions.py:2876`), whose v3 branch at line
  `2884` calls `_resolve_event_v3(context, player, pending, option_id, rng)`
  and `_resolve_event_v3` (`rule_actions.py:3025`) does NOT take an `inputs`
  parameter. So today any `confirmed` checkbox on a v3 event option is silently
  discarded at resolve!
  - **C-owned fix (all three functions live in C's `rule_actions.py`, no
    cross-owner signature issue):** thread `inputs=None` from `resolve_choice`
    line `1213` into `_resolve_event_pending` (`rule_actions.py:2876`) and pass
    `inputs` at line `2884` into `_resolve_event_v3` (`rule_actions.py:3025`).
    Keep `inputs=None` default on both private helpers so every existing caller
    keeps its old argument count (C tests both the default and explicit
    `inputs` paths).
  - Inside `_resolve_event_v3` after `_check(option.get("enabled", True), ...)`:
    add C helper `_validate_v3_option_inputs(option, inputs)` supporting ONLY
    `type in ("choice", "boolean")` for royalty event options:
    - `choice`: `choices` non-empty; value must be a string equal to one of the
      declared choice ids (each choice item `{id, label}` -> `id`, string -> itself);
    - `boolean`: value must be `isinstance(v, bool)` (when key present in
      `inputs`; if a `required` boolean is absent default False — then the
      domain op's explicit `confirmed is True` check rejects it).
    - Reject unknown input keys or non-dict `inputs` with
      `RuleError("invalid_input", ...)` (400, pending preserved for retry).
  - Feed validated values into the LOCAL `domain` dict copy that
    `_resolve_event_v3` already builds (`domain = dict(option.get("_domain") or {})`
    at `rule_actions.py:3083`) — e.g. `domain["royalty"] = {**domain["royalty"],
    "inputs": clean_inputs}` — so `_DOMAIN_EFFECTS` applier signatures
    (`(context, player, bindings, value, rng, occurrence_id=...)`) stay UNCHANGED.
  - Then C's registered `royalty` domain applier for `op == "designate_heir"`
    checks `value["inputs"].get("confirmed") is True` — otherwise raises
    `RuleError("not_allowed", "please confirm the designation explicitly")`
    (409) with ZERO mutation. Pair every designation event option with an
    always-enabled, input-free **"Keep my current succession"** free option
    (pure journal/relationship outcome, no crown mutation) — kickoff #8/#14 free
    exit guaranteed even when a checkbox is required on the mutating option.
  - This satisfies C2's exact freeze request ("explicit confirmation field/step
    in the existing event dialect") using B's ALREADY-SHIPPED option-input UI.

### 1.4 v3 condition leaves and role binding
- Leaves must be registered in BOTH `V3_CONDITION_KINDS`
  (`src/game/events.py:~225–250`) and a new branch in `_v3_node`
  (`events.py:1430+`). `evaluate_v3_conditions` (`events.py:2050–2068`) passes
  `pid = actor_id or bindings.get("actor") or _v3_person_id(context)` down into
  `_v3_node`; existing fame/justice leaves use that `pid` and do NOT re-resolve
  `node.get("role")`. So C2's 8 leaves (`royal_member`, `royal_office`,
  `royal_birthright`, `royal_regency`, `royal_approval_at_least`,
  `royal_duty_available`, `royal_exiled`, `royal_arc_flag`) are **actor-scoped**
  by default. If C supports optional `role` scoping on any leaf, resolve
  `target_pid = bindings[node["role"]]` and return False when unbound — never
  silently fall back to actor pid (wrong-person eligibility hazard).
- Validate leaf parameters at loader time (`value` int in 0–100 for
  `royal_approval_at_least`; `duty_id` in `duties.json` for `royal_duty_available`;
  non-empty `flag` str for `royal_arc_flag`; `role` in declared roles if used) so
  bad content raises `EventValidationError` at load. At runtime, missing
  `env["royalty"]` or absent A seam returns False (fail closed), never True.
  **Composition warning:** `{"not": {"kind": "royal_exiled"}}` is True for a
  non-royal life if inner leaf fails closed — every royal event condition tree
  MUST also positively assert `{"kind": "royal_member"}` (or appropriate office
  leaf), and v3 conditions are never the mutation gate (A rechecks in applier).
- `royal_duty_available` MUST delegate to
  `A.eligibility(env, person, "royal_duty", {"duty_id": node["duty_id"]})["enabled"]`
  — one eligibility authority (kickoff #14), not a parallel budget check.
- **Binding the designated/effective heir person for event text and targets
  (existing C seam, verified):** `_render_v3_outcome` (`rule_actions.py:2997`)
  substitutes `{person:role}` using the option/pending's bound `bindings`, never
  re-picking. `EventEngine.instantiate3` role configs with
  `"select": "predicate", "predicate": "<name>"` are already loader-valid
  (`V3_SELECTS = {"player", "predicate"}`, `events.py:509–513`) and call
  `PREDICATES[cfg["predicate"]](actor_id, context)`; `optional: True` avoids
  raising when predicate returns None; the existing `{"kind": "bound", "role":
  "<name>"}` leaf exists (`events.py:1446–1447`). So C can register two pure
  read-only predicates via `register_predicate(...)` (C owns `PREDICATES`):
  - `"royal_designated_heir"` -> current kingdom's valid-or-stored designated
    `person_id` from A's read query (None when none);
  - `"royal_effective_successor"` -> A's `effective_successor(env, kingdom_id)`
    person_id (None for vacant).
  Then an event binds the exact `heir` person_id ONCE at instantiation (stored in
  `pending["bindings"]` and `person_ids`), writes `{person:heir}` in outcome text
  (correct whether designee is grandchild, sibling or cousin — never hardcoded
  "your daughter"), and guards eligibility with `bound` + royal leaves. This
  also avoids inventing dynamic name placeholders that `_render_v3_outcome`
  doesn't support.

### 1.5 Event option serve/resolve parity and domain effects (C2 draft vs engine reality)
- **Verified gap:** `instantiate3` sets `enabled, reason = True, None` per option
  and only applies **cost/business-cash/negative-money affordability** plus the
  M11 `fame_op` `gig` hook (`events.py:1173–1185`). It does **NOT** evaluate
  per-choice `conditions` into `option.enabled` — `evaluate_v3_conditions` is
  only called at event pool sampling (`events.py:789`). And at resolve,
  `_resolve_event_v3` checks stored `option["enabled"]` and calls
  `_DOMAIN_EFFECTS[key](context, player, bindings, value, rng, occurrence_id=...)`
  (`rule_actions.py:3287–3294`) with NO `PermissionError` wrapper and no v3
  condition re-evaluation.
- **Materializing choice domain values:** `domain` dict in `instantiate3` copies
  raw `choice["effects"]` entries whose key is in `V3_DOMAIN_EFFECTS`
  (`events.py:178`, `1134–1136`) — domain values do NOT pass through
  `_resolve_effects` bands. So random band magnitudes inside a royalty domain op
  must be materialized once at serve time (in a C `_v3_royal_op_materialize`
  step during `instantiate3`, drawn from the passed `rng` saved stream and
  written into the stored `_domain` value) OR drawn by A's hash appliers. Never
  draw at resolve; resumed choices read stored values.
- **Proposed clean extension (amendment to C2 — no bespoke `_royalty_op` needed):**
  1. Add ONE domain effect key `"royalty"` to `V3_DOMAIN_EFFECTS` in
     `src/game/events.py` (C owns `events.py` loader per the 2026-11-16
     rebalance — verify no conflict with A's current work, single-line set
     addition). `_domain` routing already splits it out of `effects` and
     passes it to the resolver. Validate the `royalty` value schema in a new
     `_v3_validate_royalty_op(ev, choice)` called from loader validation next to
     `_v3_validate_fame_ops` (`events.py:601`), enforcing per-op allowed keys,
     known A action/op ids and at most ONE `royalty` op per choice (so
     `occurrence_id = "{pending_id}:royalty"` is unique).
  2. Define `value` shapes for `domain.royalty`:
     - `{"op": "duty", "action_id": "royal_duty", "duty_id": ...}` -> serve gate
       + resolve recheck via `A.eligibility` then `A.perform_duty`.
     - `{"op": "rest", "action_id": "royal_rest"}` -> `A.decline_duty` (always
       free while royal).
     - `{"op": "designate_heir", "action_id": "royal_designate_heir",
       "person_id": <explicit candidate id or "$input" / null for fixed revoke>}`
       — for `"$input"` the option's `person_id` input `choices` are bound at
       serve from A's `designation_candidates` (concrete `{id, label}` pairs
       stored in option `inputs`) and resolve re-validates against stored
       `choices` ids + `confirmed` checkbox True; for fixed revoke spec `person_id`
       is `None` explicitly. Calls `A.designate_heir` with `confirmed=True`
       (after verifying validated `inputs.confirmed is True`) and `occurrence`.
     - `{"op": "approval", "delta": int}` -> A's bounded event-approval applier
       (needs adding to A's list, §2.2) clamped 0–100 and once-only per
       `occurrence_id` (`m12:event:{person}:{occurrence}:approval` family).
     - `{"op": "arc_flag", "flag": ..., "value": ..., "scope": "life"|"house"}` ->
       A's arc-flag recorder via `occurrence_id`.
     - `{"op": "scrutiny_start", "kind": ..., "label": ..., "severity": 1..3}`
       and `{"op": "scrutiny_recover"}` -> M11's `start_scandal` / `resolve_scandal`
       (or `good_press`) appliers via A's occurrence->scandal mapping so a retry
       or replay cannot create a second scandal or duplicate ledger leg, and
       free recovery works with no social account (kickoff #9, D J5).
     - Ordinary relationship/happiness/stress outcomes do NOT need `domain.royalty`
       — use existing `effects.stats` (verified `STAT_NAMES` at
       `rule_actions.py:3329` = `("happiness","health","smarts","looks","karma","stress")`,
       so `"stress"` and `"happiness"` are valid v3 stat keys — higher `stress`
       number = more stress) and existing registered domain effects
       (`offer`, `respond`, etc.) for graph relationship edges. Never write
       graph/relationship rows directly in royalty adapters.
  3. **Serve-time eligibility hook in `instantiate3`:** next to the M11 `gig`
     hook (`events.py:1173`), for any option carrying a `domain.royalty` with an
     `action_id`, compute C's materialized call payload (`duty_id` or `person_id`
     candidate id/None) and call `A.eligibility(env, player_person, action_id,
     call_payload)` -> if `enabled` False, set option `enabled=False` and
     `reason = elig["reason"]` verbatim. Never wrap in bare `except Exception`
     -> enabled True (fail closed on missing A module for royal-only options, or
     skip gracefully ONLY when `env` has no `royalty` and the op is a non-royal
     generic effect — all `domain.royalty` ops are royal-scoped so failing closed
     is right; C2 explicitly forbids converting a missing authority to enabled).
  4. **Resolve-time recheck in C's `_royalty_domain` registered via
     `register_domain_effect("royalty", _royalty_domain)`:** re-read current
     `env` and `player`, recompute A `eligibility` (for gated ops) and candidate
     membership (for `$input` verify `person_id` is in option's stored
     `choices` AND currently eligible per A), verify `confirmed` for
     designation ops, THEN call A's applier (A rechecks again inside its
     transaction). Catch `PermissionError` -> `RuleError("not_allowed", ...)` and
     `ValueError` -> `RuleError("invalid_input", ...)` (the domain loop at
     `rule_actions.py:3290` has NO exception translation, and neither
     `_resolve_rule_pending` nor `command` catches `PermissionError`).
  5. **Money ownership:** A posts all royalty ledger legs inside A's appliers
     (`m12:allowance:...`, `m12:duty:...`, etc.) and returns `(events, money)`
     conventions; `_resolve_event_v3` collects domain applier returns into
     `money` which service then posts via `rule_adapter.post_money_entries`.
     Therefore `_royalty_domain` MUST return `[]` for `money` whenever A's
     applier already posted to `Ledger` (M11's `play_gig` model: A posts
     directly, C returns events only) — otherwise the same payout is posted
     twice. Freeze per-applier: **"A appliers post their own `m12:` Ledger legs
     and return None/bool; C's domain applier always returns `(events, [])`"**
     (simplest and unambiguous — write into A3).

### 1.6 Marriage entry, title/job separation, estates and wills
- **Encounter/marriage handoff:** existing marriage runs through real
  relationships and `propose` / `plan_wedding` (`rule_actions.py:987`, `wedding_plan`
  pending) to canonical union completion (`family_graph.form_union(...,
  "marriage", ...)`, `graph.py:882`). A1 requires marital membership on actual
  marriage completion, not engagement — so A hooks `reconcile_membership` into
  union completion/divorce/widowhood (A's lifecycle edits), NEVER into C's
  `wedding_plan` venue sampling. C's `royal_household_visit` handler stops at
  calling A's visit/encounter seam and returning journal/dialogue linking to
  People (`person_id` from A's result). Courtship, proposal, consent and divorce
  keep existing public ids (`rule_actions.py` relationship actions) — C adds no
  `marry_royal` or spouse-specific wrappers. Commoner partners and refusals stay
  fully usable (ruling 3).
- **Titles not jobs:** C never maps royal titles into `careers` roles/employers
  or `job_tags`; ordinary `Occupation` M3 career commands remain untouched.
  `royal_duty` specs get any M3 time-conflict refusal reason from A's single
  `eligibility` (A3 must implement that conflict check inside `eligibility`).
- **Crown estates & private will/net worth (C touchpoints verified):**
  - `assets_view` computes `net_worth = player.money + asset_value - debt`
    (`src/game/features/assets/projection.py:121`), and A's Legacy completed-life
    record reads `assets_view(env)["net_worth"]` for `net_worth_at_death`
    (`src/game/features/legacy/records.py:24–29`), which feeds M8 net-worth
    goals/achievements. So A's `office_held` exclusion MUST live in A's single
    asset-value / owned-assets helper used by `assets_view`, sale, mortgage
    collateral, liquidation and will/bequest enumeration.
  - C's will/heir option lists (`rule_actions.py` M8 will/will-write paths) must
    enumerate bequeathable assets through A's filtered helper (or exclude A's
    single `office_held` predicate) once A publishes the flag — never a separate
    C list of asset ids. C's `acquire_possession` domain effect (M8 heirlooms,
    `rule_actions.py:6212`) registers PRIVATE possessions only and must reject
    any crown-estate/office asset id. C's royalty events NEVER transfer crown
    estates as private `stats`/`money`/`possession` effects — crown estate use
    rights move ONLY inside A's `reconcile_crown` office transaction.
  - B's Stage 1 found there is NO will editor in current web (`legacy.js` will
    card is read-only) and death screen `state.succession` / `continue_as` is
    strictly the playable continuation picker — keep both untouched for crown
    designation (designation happens only while sovereign is alive, on the
    Royal Household succession view). A's `royalty.history` / journal transition
    lines explain crown office successor (and basis: designated vs default, or
    ineligible-designee fallback) separately from private/will heirs; if A also
    writes Legacy `family_memory` rows, B already renders `family_memory[].text`
    verbatim (B's report §1e).

### 1.7 Residence/country mapping (freeze BEFORE authoring `kingdoms.json`)
- M7 `src/game/content/places/__init__.py:187–192` validates every city row's
  `country` against M5 `economy_tiers.json` countries and requires city `tier`
  to match that country's M5 tier; M5 `quote(base_price, country)` and visa/cost
  rules key on that string. `person.country` likewise carries an M5 country name
  (creator `country` field). Kickoff #1 requires royal affiliation as ADDITIVE
  metadata, not a replacement geography, and tone requires fictional kingdoms.
- **Proposed mapping rule:** `kingdoms.json` declares `residence: {"city_ids":
  [...], "label": ...}` where `city_ids` are valid M7 `places` city ids (either
  existing fictional-flavoured cities or new C-authored fictional city labels in
  `places/cities.json` that still map to an existing valid M5 `country` key for
  economic tier/visa math — subject to A/places owner agreement on adding city
  rows). A stores royalty residence membership under `env["royalty"]`
  (`members`/`kingdoms` home city or `residence_city_id`) and **NEVER** writes a
  fictional kingdom name into `person.country` or `env` city `country` fields.
  Specify whether `royal_household_visit` requires living in a mapped `city_id`
  or is open to any adult living royal/visitor with travel handled narratively
  (C recommends: visit available to eligible adults whose current residence
  city is in `kingdom.residence.city_ids`, with a free non-visit path and clear
  reason `"visit the region around <kingdom label> to attend a household open
  day"` — OR residence-agnostic adult visit if ruling 1 prefers zero friction;
  Claude/A to pick and freeze).

---

## 2. A authorities C consumes, and open values to freeze

### 2.1 A read queries C consumes (mostly in updated A2 — pin exact return types)
| A query (updated `01-contracts-A.md` names) | C consumer | Freeze detail needed |
| --- | --- | --- |
| `membership(env, person_id)` | `royalty_specs` context (on-track/household vs ordinary), v3 `royal_member`/`royal_birthright` leaves, pre-checks | Freeze dict shape or `None`: `{kingdom_id, house_id, entry_route, birthright: bool, renounced: bool, exiled: bool, office: None|"sovereign"|"consort"|..., style_label}` — C reads only documented keys and never infers office from raw title strings. |
| `succession_order(env, kingdom_id)` | cross-checks / optional info (B renders `royalty_view` rows directly) | `list[str]` of `person_id` in pure default primogeniture order (explicitly WITHOUT designation override, since A calls it "default order" and also projects `effective_successor`). Freeze whether currently-exiled/renounced people appear with exclusion reasons or are omitted from the list (recommend: `succession_order` returns ELIGIBLE default claimants only; `royalty_view["succession"]` rows carry optional exclusion/note text separately). |
| `designation_candidates(env, kingdom_id)` (A2 updated) | `royal_designate_heir` set spec `choices` and serve-bound event input `choices` | Freeze element shape: recommend list of `{"person_id": str, "label": str (name), "relationship_label": str, "eligible": bool, "reason": str|None}` OR simple `list[str]` person_ids (C builds labels via A `royalty_view` candidate labels — better: include `label`/`relationship_label` so C never re-derives kinship terms like "grandchild" vs "niece"). Must already filter to living eligible royal-line members (not marriage-only spouses, not restricted to children/playable heirs, minors allowed). Note signature takes `kingdom_id` not sovereign — C resolves kingdom from sovereign's `membership`. |
| `effective_successor(env, kingdom_id)` (A2 updated) | v3 predicate `royal_effective_successor`, event basis display, cross-check vs view | Freeze return shape: recommend `None` or `{"person_id": str, "label": str, "basis": "designated"|"default", "fallback_reason": str|None}` — and add `effective_successor` basis string matching A's projected `effective_successor` (`"designated-or-default basis"` in A's projection — align exact key names `basis` values `"designated"`/`"default"`). |
| `eligibility(env, person, action_id, payload)` -> `{enabled, reason, known_costs}` | ALL `royalty_specs`, event serve gate, domain/command resolve recheck | Must accept EXACT payloads C will pass: `royal_household_visit` `{"kingdom_id": str}`; `royal_duty` `{"duty_id": str}`; `royal_rest` `{}`; `royal_abdicate` `{}` (C checks `confirmed` separately — OR pass `{"confirmed": True}` into `eligibility` too so `confirmed: False` spec/input checks share one reason — recommend passing `{"confirmed": bool}` into `eligibility` for `royal_abdicate` and `royal_designate_heir` so A is the single authority on the unconfirmed reason too; freeze this!); `royal_designate_heir` `{"person_id": str|None, "confirmed": bool}` (must support explicit `None` revoke — note missing `"person_id"` key is invalid input, never conflated with None inside A either); `royal_request_return` `{"kingdom_id": str}` or `{}` (freeze `{}` only when membership has one home kingdom — recommend `{}` since A looks up person's own membership `kingdom_id` without client ambiguity). Must be pure, non-mutating and return `{enabled: False, reason: str}` (never raise raw KeyError) for known action ids with unknown catalogue ids. |
| `royalty_view(env)` | read-only label lookups if needed; B consumes `state.royalty` | Already amended to include `designation` (person/label/current validity/reason/reign) and `effective_successor` (person/label/basis) plus candidate choices. Keep exact field names from A's projection paragraph (`designation`, `effective_successor`) — C2 and B3 reference them by those names, so C2 should NOT invent a differently named `designated_heir` block. Add `person_id` alongside `label` inside `designation` and `effective_successor` so predicates/tests can compare ids cleanly. Also project `can_designate_heir`/`designation_blocked_reason` (or let C specs carry reasons — B3 says minors/regents/nonholders have no enabled controls and specs are sole action inventory, so C specs suffice; view block optional). |

### 2.2 A appliers C calls — what exists in A2 draft and what is still MISSING
Present in updated A2:
- `designate_heir(env, sovereign, *, person_id, confirmed, occurrence)` — note
  `occurrence` is currently REQUIRED positional-keyword arg. See open item below
  on sourcing `occurrence` from direct commands.
- `perform_duty`, `decline_duty`, `abdicate`, `set_exile`, `request_return`,
  `reconcile_membership`, `reconcile_crown`, `annual_hook` (A2 second list).
- M11 scrutiny appliers (owned by A's fame package): `start_scandal`,
  `good_press`, `resolve_scandal` — verify exact signatures before Stage 2
  (`start_scandal(env, person, kind=..., label=..., severity=...)` and
  `resolve_scandal(env, person, scandal_id)` per C's existing
  `rule_actions.py:3183–3202` calls — `resolve_scandal` requires the active
  `scandal_id`, which C currently looks up in `env["fame"]["scandals"]`; for M12
  A3 promises a persisted mapping royal occurrence -> scandal id — **A must
  expose a read accessor `royal_scrutiny_scandal_id(env, occurrence_key)` (or
  return `scandal_id` from `start_scandal` AND store mapping so resolve looks it
  up via A's read seam rather than C scanning `env["fame"]` by status)**. Note M11
  `start_scandal` returns — verify return value before freeze so C can store the
  mapping through A, not guess).

**Still MISSING from A's proposed applier lists (needed for C2/C1):**
1. **`visit_household` / encounter applier** — A1/A3 reference `encounter
   cooldown` in `lives` and A3 says freeze encounter cadence, but NO applier
   creates/reuses the bounded royal NPC introduction. Add
   `visit_household(env, person, kingdom_id, *, occurrence=None)` ->
   `{"person_id": npc_person_id, "created": bool, "visit_occurrence": str}`.
   A performs cooldown/eligibility recheck (PermissionError on cooldown/ineligible),
   spawns at most bounded adult royal household NPCs via canonical identity/graph
   creation (saved RNG), reuses persisted introduced NPCs on later visits rather
   than spawning unlimited people, creates initial acquaintance via existing
   relationship/social seam (never forces attraction/romance), and returns the
   concrete `person_id`. C journals the introduction and exposes People link.
2. **`royal_abdicate` A applier signature**: A2 lists `abdicate` in one sentence and
   `abdicate` in applier list — freeze exact call signature e.g.
   `abdicate(env, person, *, confirmed, occurrence=None)` returning transition
   dict (`{"new_sovereign_person_id": ...}`) so C can write an accurate outcome
   line naming the NEW crown holder (via A label or `royalty_view` after mutation).
3. **Event approval / arc-flag appliers** — A's `lives` record holds `approval`
   and `arc flags`, and C2 says royal v3 effects resolve through named A
   appliers with occurrence dedupe (`m12:event:{person}:{event_occurrence}:{effect}`
   in A3), yet A2's applier list names NONE for bounded approval deltas or arc
   flags. Add:
   - `apply_event_approval(env, person, delta, *, occurrence=None)` (clamps 0–100,
     dedupes `occurrence` in `env["royalty"]["occurrences"]`, no ledger leg);
   - `set_arc_flag(env, person, flag, value=True, *, scope="life", occurrence=None)`
     (and read probe `arc_flag(env, person, flag, scope="life")` for the v3 leaf).
4. **Duty applier signatures & return values:** freeze `perform_duty(env, person,
   *, duty_id, occurrence=None)` and `decline_duty(env, person, *,
   occurrence=None)` -> return dict with ACTUAL applied deltas (`approval_delta`,
   `stress_delta`, `money_amount` if any, `budget_used`) so C's journal text can
   state the REAL applied numbers (after clamp/caps) rather than guessing from
   catalogue bands. C does NOT post money entries itself (see §1.5 #5).

### 2.3 Open values / policy decisions requiring freeze (with C recommendations)
1. **`occurrence` for direct commands (A `designate_heir` requires `occurrence`):**
   `service._cmd_rule_action` calls `apply_action(ctx, action, payload, random)`
   WITHOUT `request_id` (`service.py:3317`), so C's direct command handler cannot
   read the HTTP `request_id` (payload's `request_id` is top-level service arg,
   not in `payload`). **Recommend A default `occurrence=None`** on all M12
   appliers: when None, A mints a per-kingdom/per-life monotonic counter stored
   inside `env["royalty"]` (undo-safe envelope counter like M11's `gig_count`
   Amendment 3 — NEVER revision/turn-id parsing per A3). For event resolve calls
   C passes explicit `occurrence` = engine-injected `occurrence_id`
   (`"{pending_id}:royalty"` — stable on saved pending and engine guarantees
   uniqueness per pending). `designate_heir` itself posts NO money and history is
   idempotent per actual change; occurrence guards event/retry duplication.
2. **`confirmed` checked in `eligibility` too:** as above, pass `confirmed` into
   `A.eligibility` payloads for `royal_abdicate`/`royal_designate_heir` so
   `enabled`/`reason` for unconfirmed vs confirmed calls has ONE source. Spec
   tiles are advertised as the final action — what should spec `enabled` say if
   spec payload doesn't yet include `confirmed`? Freeze: specs pass
   `confirmed=True` to A's `eligibility` (asking "is this person permitted to
   perform this action once they confirm?") and spec `enabled` reflects player
   capability; unconfirmed actual dispatch is refused by C/A with a specific
   confirmation-required reason. Write this explicitly in C2 so parity tests
   compare `spec.enabled` with `eligibility(..., confirmed=True)`, while testing
   `confirmed=False` command -> 409/400 without mutation.
3. **Approval & duty numbers (A supplies constants, A3):** start approval, 0–100
   clamp (ruling 8 already 0–100), duty approval delta bands, stress delta per
   duty (C maps to v3 `stress` stat or A applies stress inside `perform_duty` —
   freeze ONE place! Recommend A's `perform_duty` applies royal approval +
   budget AND returns stress/time costs for C's standard `stats` money-free
   effect OR A applies all — never apply stress both in `effects.stats` and A's
   applier, which would double stress), yearly duty budget unit (duty COUNT vs
   hours — pick ONE unit and expose in `royalty_view["duties"]` and `known_costs`),
   youth duty subset flags in C's `duties.json` (`min_age`, `supervised: true`
   13–17 or 16–17 — ruling 7 supervised youth duties; A's `eligibility` checks
   exact min age against A's frozen constant). Free rest (`royal_rest`) reduces
   stress or grants no penalty? A3/ruling 8 say rest/decline is free and
   lawful — freeze whether `royal_rest` is once/year or repeatable-free with
   diminishing/no reward (to prevent farming stress relief infinitely without
   cost: recommend `royal_rest` free and always legal, restores/clears a modest
   bounded amount with daily/yearly diminishing returns OR pure 0-effect decline
   of duties; freeze numbers with A).
4. **Duty cost catalogue ownership:** C's `duties.json` authors `duty_id`,
   `label`, `description`, `min_age`, `supervised`, `time_band`/`stress` display
   hints and optional `money_cost` (or 0) — A's loader check validates bounds
   against A's exported clamps, A's `eligibility` computes `known_costs` and A's
   `perform_duty` enforces exact costs. D reads A's constants, never tunes its
   own (D1). Publish exact `duties.json` schema keys at freeze.
5. **Allowance values:** exact per-role annual allowance amounts (sovereign,
   consort? royal-born non-office adult? former spouse courtesy = 0), eligibility
   predicate (active office vs birth membership — ruling 3/A1 courtesy former
   spouses have NO continuing allowance entitlement), payment phase and midyear
   rule (A3 proposes no midyear payout, next yearly seam only — C endorses),
   and how allowance interacts with designated-heir successor mid-year (new
   holder gets NO retroactive midyear allowance; first eligible payment at next
   yearly seam — state explicitly so crown+estate transfer doesn't double-pay).
6. **Crown estate metadata flag and upkeep/service fallback:** freeze exact
   fields on existing M5 asset records (recommend ONE boolean `office_held: true`
   plus `kingdom_id` and `institutional_use: "crown_estate"` — or minimal
   `office_held: true` + `kingdom_id` so every M5 filter checks ONE flag) and
   how `estates.json` maps to M5 home/asset templates (`asset_ref` referencing
   existing M5 homes valuation/tier data, never duplicate valuation). Crown
   upkeep A3 says "fixed catalogue-funded service provision, not player cash"
   — C needs `estates.json` upkeep tier/service label field (non-cash service
   level) and A's projected status string (`maintained` vs reduced) so specs/
   events never promise a cash upkeep bill. Never let crown estates enter M5
   recurring `property_expenses`/insurance debits against personal cash.
7. **Safe housing fallback id after abdication/exile at $0 (ruling 12, A3):**
   A3 leaves "an existing free housing option or documented extension" — freeze
   concrete mechanism/id before Stage 2. If an existing M7/M5 free move path
   exists with `min_cash: 0`, name its exact `city_id`/`action_id`; otherwise A's
   `set_exile`/`abdicate` transition assigns a canonical non-crown fallback
   residence record or `residence_fallback` flag that M5/M7 housing checks
   recognize, with zero fee, zero `money` leg, no `min_cash` gate and no
   deletion of private homes/possessions (C specs/events never call paid
   `move_city` for the free exit path — check `places.cities()` move requirements:
   existing sample city had `move_requirements.min_cash: 2000`, which would BLOCK
   a $0 exit if reused naively! Cite: `places.cities()` sample `harbour_city` has
   `min_cash: 2000` — so a real M7 paid `move_city` is NOT $0-safe by default).
8. **Regency clear-once age:** A2 says "at the holder's 18th birthday, clear
   regency once" — freeze hook = player's/NPC's 18th age transition inside
   existing `relations_age`/player age step (once-only marker on kingdom/member
   `regency_cleared_at_generation` so reload/replay/undo doesn't re-award or
   re-journal). Also clarify `royal_regency` leaf semantics for events: True when
   the ACTOR's home kingdom is in regency vs actor IS the minor sovereign under
   regency — recommend actor IS the regency sovereign (predicate:
   `membership(actor).office == sovereign and kingdom.regency`), because youth
   supervised duties gate on the sovereign being a regent minor. Document
   explicitly so childhood/regency family conditions are unambiguous.
9. **Cross-life arc-flag scope (C3 succession arc problem):** A1 puts `arc_flags`
   in `lives[person_id]` (owner-scoped, new successor starts own `lives` record).
   C3's succession arc "Preparing a successor affects an eventual handover"
   (and designation events where an heir prepares and later succeeds to the
   crown or playable role switches to another child) crosses `person_id`s.
   Add `scope: "life" | "house"` on `royal_arc_flag` leaf and `{op: "arc_flag",
   scope: ...}` domain op: `"life"` -> `lives[pid]["arc_flags"]`, `"house"` ->
   `kingdoms[kid]["arc_flags"]` (A1 `kingdoms` row add `arc_flags: {}`, persists
   deliberately across holder changes per ruling 15 "house/title history
   persists deliberately"). Bind specific target person ids inside flag value
   or rely on bound role person_ids persisted per event occurrence (store
   target `person_id` in house flag record `{value, person_id}` if a later node
   must check the SAME heir rather than whoever currently holds the crown).
10. **Exile vs birthright wording (A2 internal inconsistency persists in updated
    draft):** A2 `succession_order` still says "Exclude dead, personally renounced
    and currently exiled candidates" while ruling 12 and A2 exile paragraph say
    "Exile ... does not itself renounce birthright" / "Exile does not erase
    birthright" — and D's updated J6 says test fallback when designee
    "dead/renounced/exiled before death" and A2 amendment says designee must
    still be eligible. Reconcile cleanly in one sentence: **exile retains
    birthright as an identity fact but SUSPENDS active succession/claim/designee
    eligibility while exiled (so an exiled person is excluded from active
    `succession_order` and `effective_successor` and is ineligible as a new
    designee while exiled; on permitted return from exile, birthright is
    unimpaired and default-order eligibility resumes from their branch for
    FUTURE successions, without unseating an incumbent or reviving an archived
    outgoing designation)**. Also confirm designation revocation/archive on
    outgoing sovereign exile (if exiled sovereign's reign ends and crown advances
    via selector: decide whether designation applies to exile-driven succession —
    A2 exile says "advance the crown once" and selector is shared; recommend ONE
    selector `effective_successor` used by death, abdication AND exile crown
    advancement so three exit paths cannot diverge, and archive designation with
    outgoing reign in all three). Put in freeze text so D's J6 exile-designee
    fallback and J7/J8 agree.
11. **Sibling order canonical field:** A2 says "Sibling order uses canonical
    recorded birth/adoption order, then stable person id; freeze the exact
    existing source field." Verified `family_graph/graph.py:349` `add_parentage`
    rows store `child_id, parent_id, role ("biological"|"adoptive"), source,
    confidence` and optional `turn` (edge-record turn); grep finds NO
    `birth_order` column, and `turn` is the recording/backfill turn (all
    migrated siblings can share one `turn`), while `age` ties on twins and
    same-age adoptive siblings and shifts meaning for adoption-at-age. A must
    freeze the exact persisted ordinal source (recommend assigning an immutable
    per-sibling-group `birth_order` integer once at canonical person/household
    creation from birth chronology/adoption entry order, stored on canonical
    family/graph child record or royalty `household` index — never recomputed
    from current age each read, which breaks for deceased/unknown-age people)
    and specify interleaving of an adopted younger/older child vs biological
    siblings (kickoff #5: adopted and biological EQUAL standing — so rank by
    birth date/age at entry consistently, tie-break stable person id). D's
    validator will test this fixture; name the field before Stage 2 batch 3.

---

## 3. Proposed amendments (consolidated by target file)

### 3.1 Kickoff (`00-kickoff.md`) — minor clarifications ONLY (rulings 5/6 FROZEN amendment already landed)
Rulings 5/6 and exit checks at lines 26–27, 66 already capture the user amendment
accurately (default absolute primogeniture; reigning adult non-regency sovereign;
living eligible royal relative of that kingdom incl. grandchildren/siblings;
marriage-only spouses excluded, independently royal spouse judged on own
eligibility; free, confirmed set/change/revoke; no annual cap; recheck at
succession else fallback; designations scoped to outgoing reign and never bind
next sovereign; crown+office+estates transfer together; private will/playable
heir untouched). C proposes only two clarifying sentences (no change to user
scope):
1. Add to ruling 5: "A minor or regency subject MAY BE the designated heir (only
   the ACTOR sovereign is barred when minor/in regency); a minor designee
   inherits under regency. Exile suspends active succession/designee eligibility
   while exiled without revoking birthright; if the outgoing sovereign is
   deposed by exile, succession uses the same effective-successor selector and
   archives that reign's designation."
2. Add to ruling 6: "The designation record is consumed/archived with the
   outgoing reign on every crown transition (death, abdication, and any
   sovereign-exile crown advancement); later succession from the new holder's
   reign uses default primogeniture unless the NEW sovereign later makes their
   own designation." (Resolves whether a deceased elder bypassed by designation
   leaves a standing override for grandchildren — cleanest is per-reign override
   then pure primogeniture from new holder, matching "do not carry into next reign".)

### 3.2 `03-contracts-C.md` amendments (C's owned draft)
1. **C2 action table — lock exact payloads (replace prose variants):**
   - `royal_household_visit`: `{kingdom_id}` (strict: no extra keys, `kingdom_id`
     non-empty str in `kingdoms.json`). Free; A's `visit_household` seam. Spec:
     one per kingdom (`id: "royal_household_visit"`, inline `kingdom_id`), only
     advertised for non-royal adults who could use it (plus royal lives? C1
     targets entry for ordinary people — advertise to non-members OR everyone
     A marks eligible; delegate visibility to `eligibility` and for ordinary
     lives emit visit specs ONLY, no household-only specs). Category
     `"royalty"`; B's Activities encounter mount renders it.
   - `royal_duty`: `{duty_id}` ONLY — **drop C2's "optional materialized
     occurrence id" from client payload** (clients must not supply dedupe keys
     — forgeable/collision-prone; A's `perform_duty` dedupes via server-side
     per-year/per-duty slot or C passes server `occurrence` internally). Spec:
     one per `duties.json` row (`id: "royal_duty"`, inline `duty_id`, `label`
     display-ready from duty row, `known_costs` verbatim from A `eligibility`).
   - `royal_rest`: `{}` strict. Free; A's `decline_duty`. Spec single
     (`id: "royal_rest"`), enabled per A `eligibility` (always legal when A
     allows; never cash-costed even at negative/zero money — A must never make
     rest unaffordable).
   - `royal_abdicate`: `{confirmed: true}` strict (`confirmed` bool). Spec
     single (`id: "royal_abdicate"`), `enabled` from
     `A.eligibility(env, p, "royal_abdicate", {"confirmed": True})` (capability),
     plus `confirmation_text` display summary naming permanent renunciation of
     personal rights (children's birthrights unaffected — ruling 12). Handler
     requires `confirmed is True` and passes `confirmed=payload["confirmed"]`
     to A's `abdicate`.
   - `royal_designate_heir` — **ONE command, `confirmed` flag, explicit null
     revokes** (matches updated C2/A2/D; do NOT add a separate
     `royal_revoke_heir` command id — earlier alternate name withdrawn to keep
     one command list shared by C, A, D). C's specs emit **two spec entries with
     the same command `id: "royal_designate_heir"`** differentiated by an
     explicit `mode` field (C's existing inline-spec pattern allows multiple
     specs with same `id`, as with `open_account`/`play_gig`):
     - Set/change picker spec: `{category: "royalty", id: "royal_designate_heir",
       mode: "set", label: "Designate a crown heir", known_costs: [], limits: [],
       enabled: ok_set, reason: reason_set, inputs: [{"id": "person_id",
       "type": "choice", "label": "Choose from your eligible royal relatives",
       "required": True, "choices": [{"id": c["person_id"], "label": "<name> —
       <relationship_label>"} ...]}]}` — `choices` built from A's
       `designation_candidates` / `royalty_view` candidate choices (ALL living
       eligible royal-line relatives: grandchildren, siblings, cousins, adult
       or minor, never marriage-only spouses, never restricted to playable
       heirs). If A's candidate query supplies per-candidate `enabled`/`reason`,
       put only currently selectable ones in `choices` (or list all eligible
       ones — A already filters eligibility in `designation_candidates`, so
       all listed candidates are selectable for THIS sovereign at serve time;
       `enabled` on spec = actor can designate AND `len(choices) > 0`, else
       `enabled: False` with A's reason such as regency/no eligible relative).
       `confirmed` is added by B's confirm dialog/button (or a `confirmed`
       boolean input included in `inputs` — C recommends B's dialog maps its
       confirm button to `confirmed: true` so the set spec has just the one
       clean `person_id` choice input; EITHER is fine but freeze ONE for B:
       C proposes **B's confirm dialog supplies `confirmed: true`**, and C's
       server still enforces `confirmed is True` — no boolean input needed on
       the command spec).
     - Revoke spec: `{category: "royalty", id: "royal_designate_heir",
       mode: "revoke", label: "Revoke crown heir designation (return to birth
       order)", known_costs: [], limits: [], inputs: [], enabled: ok_revoke,
       reason: reason_revoke}` where `ok, reason = A.eligibility(env, p,
       "royal_designate_heir", {"person_id": None, "confirmed": True})`. When
       no designation is active A returns `enabled: False` with an honest
       reason (e.g. "no designated heir to revoke" — or always-allowed free
       idempotent no-op? C recommends disabled with reason when none set so UI
       doesn't show a pointless active revoke button; confirm with A so
       `eligibility` and applier agree: revoke with `person_id=None` while none
       set returns typed `not_allowed` rather than silently succeeding, OR
       both no-op success — freeze ONE, C suggests disabled+refusal parity).
     - Dispatch handler for `royal_designate_heir` ignores `mode` on incoming
       payload (strict allowed payload keys are EXACTLY `person_id` and
       `confirmed` — clients send neither `mode` nor extra fields): checks
       `"person_id" in payload`, `type(person_id) is str or person_id is None`,
       `confirmed is True`; calls `A.eligibility` (or A's applier directly
       which rechecks and raises PermissionError — C pre-checks via `eligibility`
       for exact reason and A applier rechecks inside transaction) then
       `A.designate_heir(env, p, person_id=pid, confirmed=True, occurrence=...)`.
     - C2 line "Publish the same candidate ids, costs (none), eligibility and
       reasons in command specs and any event choice": for events with a
       `person_id` input `choices` bound at serve, the option carries the SAME
       candidate ids/labels in `inputs[].choices`, `known_costs: []`, and its
       `enabled`/`reason` from A's `eligibility` (or disabled if candidate no
       longer valid at serve — and since options list a FIXED choice set served
       at instantiation, any candidate that becomes ineligible later is caught
       by resolve recheck with A's typed reason).
   - `royal_request_return`: payload `{}` (C recommends `{}` — A knows the
     person's home kingdom from `membership`/member history, avoiding client
     kingdom id tampering; freeze `{}` and remove "or kingdom id" prose from
     C2). A rechecks exile/return status and cooldown; C maps to A
     `request_return(env, person)`.
2. **C2 `royalty_specs` registration & purity:** pure read; reads A's `eligibility`
   and candidate/member queries only (never calls A mutating appliers; note A1
   says migration/reads never generate kingdoms/NPCs/payouts — ensure A's
   `membership`/`eligibility`/`royalty_view` are non-initializing reads on env).
   Add `royalty_specs(context)` to BOTH school and non-school branches of
   `action_specs`. Non-royal lives: advertise ONLY `royal_household_visit`
   (so ordinary lives never get `royal_duty`/`royal_abdicate` clutter specs
   outside the household overlay; B hides Royal Household menu when
   `state.royalty` is null per B's Stage 1 shell plan — note: if B's Royal
   Household menu button is hidden when `!state.royalty`, former royals who
   retain membership/history still have non-null `state.royalty` per A1
   persistent member history — A must keep `state.royalty` non-null for
   former members with `exit_status` so return controls stay reachable on the
   Royal Household screen OR place `royal_request_return` in Activities too —
   flag for A/B freeze! Recommend A's `royalty_view` non-null for anyone with
   `members` history or exile/return eligibility so B's menu (`hidden =
   !state.royalty`) remains accessible for return).
3. **C2 leaves table (exact parameters):**
   - C2's 8 leaves kept, PLUS 2 designation-specific read leaves to let events
     target designation state cleanly:
     - `royal_designation_active` (actor's kingdom current `designation` has
       non-null `person_id` — or True even if currently ineligible? Define:
       True whenever a designation record for current reign is non-null;
       pair with candidate/effective queries via view for validity; for
       `royal_designation_valid` optionally True iff designated person still
       individually eligible — propose `royal_designation_active` +
       `royal_designation_valid` so the ineligible-designee fallback event
       (`active` true AND `not` `valid` inside positive `royal_member` scope)
       can fire with exact branch conditions!). Recommend adding THREE small
       probes or one parameterized leaf `royal_designation {state: "active"|"valid"|"inactive"}`
       — simplest for validator: ONE leaf `royal_designation` with required
       `state` in `("active", "valid", "none")` (`"valid"` = set AND designee
       currently eligible; `"active"` = set regardless of current validity;
       `"none"` = null). Clean and compact.
     - Also add `royal_is_designated_heir` (actor `person_id` equals current
       kingdom's designated `person_id` non-null) so events about the
       designee's own burden can target them via actor/predicate.
     - Also `royal_office` optional param `"office": "sovereign"` (string) so
       reigning-sovereign-only event branches don't match consorts — or
       separate leaf `royal_sovereign` (clearer than overloading `royal_office`:
       propose leaf `royal_sovereign` = actor currently holds sovereign office
       of their kingdom, regardless of regency/minor — pair with age/regency
       leaves). Recommend explicit `royal_sovereign` + `royal_designation`
       (`state`) + `royal_is_designated_heir`; all three delegate to A's pure
       read probes so A remains truth.
4. **C2 event domain/effect vocabulary + serve/resolve wiring:** adopt §1.5's
   single `"royalty"` domain effect in `V3_DOMAIN_EFFECTS` + C's loader
   `_v3_validate_royalty_op` + serve-time `A.eligibility` hook in `instantiate3`
   + `_resolve_event_v3(inputs=None)` input validation injection + C's
   `register_domain_effect("royalty", _royalty_domain)` applier with A gate
   recheck, `confirmed` enforcement, `PermissionError`->`RuleError` translation
   and `money = []` return when A posts its own legs. Materialize random bands
   at serve on passed `rng` or via A's hash draws (never resolve-time draws).
   Ledger occurrences use A3's four forms (`m12:allowance:...`, `m12:duty:...`,
   `m12:transition:...`, `m12:event:...`) generated ONLY on A's side; C never
   formats a parallel ledger key.
5. **C1 kingdom catalogue — 3 original fictional proposals (for freeze approval):**
   (original invented names; no real dynasty/heraldry/identifiable plot):
   - `aldenreach` — Kingdom of Aldenreach, **House Vaelen**: custom = heirs and
     consorts must defend major household spending before a public "lantern
     assembly" of local guilds; scrutiny pressure = frugality expectations and
     distrust of luxury purchases.
   - `norvale` — Kingdom of Norvale, **House Orveth**: custom = winter-season
     service compact (working-age royals rotate through supervised public
     kitchens/shelter logistics rather than ceremonial courts); scrutiny
     pressure = attendance/follow-through on community commitments.
   - `caelmere` — Kingdom of Caelmere, **House Sorelle**: custom = maritime
     household treaty where marrying-in consorts head charitable patronages
     without acquiring line birthright; scrutiny pressure = intense tabloid
     interest in consorts' family boundaries and marital loyalty.
   Each maps to existing M7 city anchors (with an existing valid M5 `country`
   economics key behind the scenes per §1.7 — never stored into `person.country`
   as a kingdom name). C also supplies
   **`creator_kingdom_options()`** in `src/game/content/royalty/__init__.py`
   returning `[{"kingdom_id", "label", "house_label", "summary"}]` for B's new
   pre-game `GET /api/royalty-kingdoms` endpoint (`web/server.py` B-owned;
   C owns this read function so B never parses C JSON files by path).
   Also **creator HTTP whitelist handoff to B (B's Stage 1 blocker, C
   cross-confirms):** B adds `"royal_origin"` to `web/server.py:585–587`
   POST `/api/games` profile key tuple — until B lands that, browser `royal_origin`
   never reaches `GameService.new_game` even though `_validate_profile` in
   `service.py` ignores extra keys. C's loader function name and exact response
   shape should be frozen into `01`/`02` contracts.

### 3.3 `01-contracts-A.md` amendments requested from A (concise checklist)
- Keep A2's `designation` record; bind it explicitly by `(kingdom_id,
  office_generation)` and clear/archive on revoke AND every crown transition
  (death/abdication/sovereign-exile). Store outgoing sovereign `person_id` (A1
  table already lists this — good, prevents a former sovereign's stale command
  after succession from matching current office generation: A's `designate_heir`
  recheck must compare `sovereign.person_id == kingdom.sovereign` AND record's
  outgoing sovereign id, returning typed 409 PermissionError on mismatch).
- Unify `designate_heir` applier on `occurrence=None` default with internal
  undo-safe counter (§2.3.1); pass `confirmed` inside `eligibility` too (§2.3.2).
- Add `visit_household`, `abdicate(..., confirmed=..., occurrence=None)`
  signature, `apply_event_approval`, `set_arc_flag` (+ read `arc_flag`), exact
  `perform_duty`/`decline_duty` signatures and real-delta return dicts (§2.2).
- Add `kingdoms[kid]["arc_flags"]` for house-scope cross-life arcs and specify
  `arc_flag` read probe params (`scope`).
- Expose pure A read probes for C's leaves (or one `eligibility`/query table):
  `is_sovereign`, `designation_state(env, person_id_or_kingdom)`, `is_designated_heir`,
  `arc_flag`, plus confirm `membership` non-mutating on ordinary env.
- Add royal occurrence -> M11 scandal id read accessor (or `start_scandal`
  returns id + A persists mapping in `env["royalty"]["occurrences"]` and C reads
  it via an A read function) for free `resolve_scandal` recovery by id without
  C scanning mutable fame lists by first-active status (C2 #9: bind occurrence,
  never "current scandal" if multiple — M11 caps active scandal one, still use
  A's mapped id to be exact).
- Publish exact numeric constants (`APPROVAL_START`, `APPROVAL_MIN/MAX`,
  `DUTY_BUDGET_PER_YEAR` + unit, duty `known_costs` rule, allowance per office,
  encounter cooldown + max spawned intro NPCs, return cooldown/prereqs,
  regency clear hook and one-year authority key) and asset `office_held` filter
  hook points (`assets_view` valuation, sale, collateral, will, liquidation,
  net worth — plus Legacy `net_worth_at_death` verified consumer).
- Name exact lifecycle hook files/functions A will edit (A owns `service.py` /
  `coordinator.py` / `weddings` / `family_graph` transitions): `new_game`
  origin init (validate `kingdom_id` against C loader before commit; creator
  retry fingerprint already hashes full profile incl. `royal_origin` at
  `service.py:2185–2186` and request-id mismatch already rejected at
  `service.py:2468–2471`), marriage completion & divorce/widowhood for
  `reconcile_membership`, NPC mortality/death transition for NPC sovereign
  crown handover, player death before `continue_as` picker builds
  (`state.succession` playable list must never be pre-empted by crown list),
  18th birthday regency clear-once, and named coordinator annual phase for
  allowance/duty reset.

### 3.4 `02-contracts-B.md` / B handoff alignment (cross-signed with `kimi-b-stage1.md`)
C endorses B's Stage 1 proposals and asks Claude to freeze them together with C's
exact shapes above:
- `web/server.py` add `"royal_origin"` to profile whitelist and add read-only
  `GET /api/royalty-kingdoms` calling C's `content.royalty.creator_kingdom_options()`.
- `adapter.js` pass `royalty: raw.royalty || null`; `assetPayloadOf` add
  `kingdom_id` and `duty_id` branches (or explicit royalty payload builder —
  C's recommend: B's royalty module uses a small explicit `royaltyPayloadOf(a,
  formValues)` so `mode: "revoke"` sends `{person_id: null, confirmed: true}`,
  `mode: "set"` sends `{person_id: formValues.person_id, confirmed: true}`,
  `royal_household_visit` uses `assetPayload` `{kingdom_id}` and `royal_duty`
  `{duty_id}` — clean, avoids `assetPayloadOf` falsy-null drop AND if-chain
  collisions). Round-trip tests required for all six commands (B1/B3).
- Keep `category: "royalty"` out of generic `game.js` `general` list; render
  `royal_household_visit` via self-hiding Activities encounter mount; full
  controls on Royal Household.
- Use shared `buildInputRow`/`collectInputs` or initialize defaults on open
  (choice `choices` ids, never `options`); candidate picker from C's `mode: "set"`
  spec `inputs[0].choices`; dedicated revoke button from `mode: "revoke"` spec.
- Succession card renders A's `designation`, `effective_successor` and default
  `succession` verbatim (never computes fallback or reorders client-side),
  shows fallback reason and basis, distinguishes crown heir from playable/will
  heir; will card and `continue_as` picker stay private/playable only.
- B's Royal Household menu visibility: coordinate with C §3.2 item 2 so exiled/
  former members with return eligibility can reach `royal_request_return`.

### 3.5 Related succession/designation events (inside the 10-template `succession/exits` family)
Updated C2 explicitly requires designation/change/revoke decisions AND an
ineligible-designee fallback consequence inside the existing 10-template
`succession/exits` family (no fourth item in an assignment; six content batches
keep family sizes 6/8/10/8/8/10 and ≥50 total). C proposes **3 of the 10**
templates in that family serve this sub-arc (linked to C3's existing succession
arc "Preparing a successor affects an eventual handover" plus an explicit
designation mini-branch graph), leaving 7 for default/abdication/exile beats —
still 10 distinct templates, no kingdom-relabel duplicates.

All three use `audience.scope: "public"` (per C3 rule), ≥2 substantively
different options with honest consequences and an always-enabled FREE
alternative with no money cost, `min_age` consistent with actor rule, v3
conditions scoped with positive royal leaves, and NO option bypasses A:

1. **`m12_roy_succession_name_beyond_line`** — *"A Name Beyond the Firstborn"*
   (set/change decision event for a reigning sovereign who has NOT yet named —
   or is reconsidering — a non-firstborn heir; note choice mutates designation
   through A's applier with explicit confirmation input):
   - `roles`: `actor` player; `candidate` `{"kind": "person", "select":
     "predicate", "predicate": "royal_designated_heir", "optional": True}` OR
     (when none designated yet) C's candidate-picker role — for SET/CHANGE via
     event use a **bound candidate role**: register predicate
     `"royal_first_designation_candidate"` returning A's top non-default
     candidate (e.g. a sibling/second child) from `designation_candidates`,
     `optional: True`, role `candidate` bound once at serve; conditions require
     `all: [{kind: "royal_sovereign"}, {kind: "royal_member"}, {"not": {"kind":
     "royal_regency"}}, {"kind": "bound", "role": "candidate"}]` plus event
     `min_age: 18`.
   - `options` (3):
     - `name_candidate`: generic display label WITHOUT template braces, e.g.
       `"Formally name this relative as my crown heir"` — VERIFIED
       `instantiate3` stores option `"label": c["label"]` verbatim (no
       `_render_text` pass on labels, unlike event `text`), so choice labels
       must never contain `{person:...}` placeholders. The event `text` (which
       IS rendered with bound person context) names the candidate, and option
       `domain.royalty = {"op": "designate_heir", "action_id": "royal_designate_heir",
       "person_id": <candidate_pid materialized at serve>, "fixed_input": true}`
       PLUS `inputs: [{"id": "confirmed", "type": "boolean", "label": "I
       confirm naming this relative as crown heir (transfers crown at
       succession, not now)", "required": True}]`. Serve gate calls
       `A.eligibility(..., "royal_designate_heir", {"person_id": candidate_pid,
       "confirmed": True})`; resolve re-checks stored `person_id` still equals
       served candidate, validated `confirmed is True`, calls
       `A.designate_heir(..., confirmed=True, occurrence=occurrence_id)`.
     - `choose_other`: free/no-mutation informational path OR second real
       option `designate_default_line`? C2 asks "at least two substantively
       different options and an always-available free alternative" — provide
       THREE: (a) `name_candidate` above; (b) `revoke_or_keep`? Better: (b)
       `switch_to_default` (if a designation already active, revokes via
       `{op: "designate_heir", "person_id": None}` with its own `confirmed`
       boolean input — gated enabled iff current designation active; otherwise
       `b` is `promise_council_review` approval/arc flag effect; to keep ONE
       template clean, make `b` = `step_back_listen`: hear the first-in-line
       branch's concerns — non-crown effect `{op: "arc_flag", "flag":
       "line_consulted", "scope": "house"}` + small happiness/relationship
       delta, free of money); and (c) ALWAYS-ENABLED FREE `keep_current`
       `"Leave the line of succession exactly as it is"` — no domain op or pure
       zero-mutation free journal option (no inputs, no money, no designation
       change — guaranteed enabled so an unchecked box on (a) never traps the
       player into mutating). Note: on (a), if `confirmed` unchecked -> C's
       server refuses with `not_allowed` BEFORE any mutation (player can
       re-open pending and pick (c) — pending was not consumed on error).
2. **`m12_roy_succession_revoke_pressure`** — *"Second Thoughts at the Family Table"*
   (revoke/change decision event for a sovereign WITH an active designation):
   - `conditions`: `all: [{kind: "royal_sovereign"}, {kind: "royal_member"},
     {"not": {"kind": "royal_regency"}}, {"kind": "royal_designation", "state":
     "active"}]`, `min_age: 18`.
   - `options`:
     - `revoke_to_birth_order` (change/revoke decision): `domain.royalty =
       {"op": "designate_heir", "person_id": None}` (fixed null -> revoke) +
       `confirmed` boolean input; serve/resolve via A's `eligibility` with
       `person_id: None` then `A.designate_heir(person_id=None, confirmed=True)`;
       outcome text states return to default primogeniture and names neither
       wrong heir nor promises private will changes.
     - `reaffirm_designation` (substantively different non-revoke choice):
       keep designation but signal public backing -> `{op: "approval",
       "delta": +A_SMALL}` + `stats: {"stress": 2}` (explicit tradeoff, no
       money, bounded approval once per occurrence).
     - `keep_private_free` (**free alternative, always enabled**): change
       nothing publicly, private family supper only -> pure `stats:
       {"happiness": 1}` (or even `{}` with flavour outcome), NO `royalty`
       domain mutation, no inputs required, always `enabled: True`.
3. **`m12_roy_succession_designee_fallback`** — *"When the Named Heir Cannot Stand"*
   (ineligible-designee consequence event — C2 explicitly asks for an
   ineligible-designee fallback consequence in the event family; note REAL
   crown fallback happens automatically and atomically inside A's transition
   at death/abdication — this event dramatizes the CONSEQUENCES of a lapsed
   designation BEFORE succession or a pre-transition crisis, and NEVER itself
   chooses an heir — C2: "Succession events display designated/default basis
   from A and do not choose an heir independently"):
   - `conditions`: `all: [{kind: "royal_sovereign"}, {kind: "royal_member"},
     {"kind": "royal_designation", "state": "active"}]` combined with A's
     designation-validity leaf — add leaf `royal_designation` state `"stale"`
     (set but currently INELIGIBLE) so state values `"active"` (set at all),
     `"valid"` (set & currently eligible) and `"stale"` (set & currently
     ineligible) are mutually clear — freeze exact three states
     `("valid", "stale", "none")` (`"none"` = no designation; `"active"`
     derived as `state != "none"`). Cleanest vocabulary: `state` in
     `{"valid", "stale", "none"}`. Conditions: `{"kind": "royal_designation",
     "state": "stale"}` + positive member/sovereign + non-regency (or allow
     regency view-only branches? Keep sovereign adult).
   - Deceased-designee name safety (verified): `_render_v3_outcome`
     (`rule_actions.py:2997–3024`) resolves `{person:role}` via `_find_person`
     and on `RuleError` returns the raw placeholder `{person:...}` UNRENDERED
     (silent literal braces in player copy). Do NOT use `{person:...}` for a
     designee who may be dead/archived unless `context.people_by_id` is verified
     to include archived people; instead bind a LIVING family-speaker role for
     `{person:...}` tags and write generic text (or materialize safe plain name
     text at serve in a C-reviewed way that introduces no unresolved braces).
     Add a test assertion that rendered outcome strings never contain
     `{person:` after resolve.
   - `options`:
     - `publicly_accept_fallback` (honest consequence): accept that default
       primogeniture now governs without secretly re-designating a replacement
       (designation left in A's hands; sovereign may use the confirmed command
       later if desired) -> `{op: "approval", "delta": small}` + clear outcome
       text naming basis from A (store basis/label into outcome at serve via
       C's bounded context renderer or generic honest prose without raw ids).
     - `call_new_council` (tradeoff): open family talks on succession fairness
       -> records house `arc_flag` `"succession_fallback_council"` (later
       handover node checks flag to offer a reconciliation option; persisted
       across life scope = house scope) + `stats: {"stress": 3}`.
     - `private_grief_free` (**always-enabled free alternative**): step away
       from court for private rest — no money, no designation write, no
       approval gain; small restful stat beat; also this family's arc decline/
       expiry route for D1's arc graph requirement.
   - Linked handover node (one of the other 7 templates in the 10, e.g.
     `m12_roy_succession_handover_reflection`): `domain` NONE on succession
     itself (A's lifecycle already executed crown transition — event NEVER
     advances the crown!). It READS A's projected basis (`royal_arc_flag` or a
     proposed read leaf `royal_last_succession_basis` `{basis: "designated"|"default"|
     "fallback"}` OR C materializes basis into event serve context? Simplest:
     A exposes read probe `last_crown_transition_basis(env, person_id)` and C
     leaf `royal_inherited_via_designation` True/False so post-succession heir's
     reflection branches differ for designated vs default/fallback succession —
     B/C copy displays the basis A recorded, never recomputes order).

### 3.6 Acceptance fixtures to freeze into C/A/D contracts (D J6/J6-subjourney/J7 cross-check)
1. **Command set -> change -> revoke parity (public `GameService.command`):**
   adult sovereign outside regency (age 30) with elder child E, younger child Y,
   sibling S. Spec set `mode: "set"` `choices` include Y and S (and grandchild
   fixture later), exclude marriage-only spouse P; `person_id: S, confirmed:
   False` -> typed refusal (C: `not_allowed` 409 for `confirmed` False per C2
   "typed refusal before mutation" — freeze 400 vs 409: recommend **409
   `not_allowed`** for well-typed `confirmed: False`? No — D's negative checks
   only assert typed non-2xx & unchanged state; freeze 400 `invalid_input`
   for missing `confirmed` key/non-bool type and 409 `not_allowed` for
   `confirmed: False` — state explicitly). `confirmed: true` on S -> `designation`
   S, `effective_successor` S basis designated, default `succession[0]` still E,
   zero ledger legs, will unchanged. Re-designate Y -> only Y. Revoke via
   `{person_id: None, confirmed: true}` -> designation null, effective E.
2. **Missing vs null vs unknown:** `{}` (missing `person_id`) -> 400, NEVER
   revokes; `{"person_id": None, "confirmed": True}` while designation active ->
   revokes; `person_id: 123` / extra payload key `mode` -> 400 `invalid_input`;
   unknown/dead/unrelated/marriage-only-spouse `person_id` -> typed 409/404 per
   frozen map; independently royal-birthright spouse in the SAME kingdom line
   judged on own eligibility (A2 ruling: marriage does not negate birthright).
3. **Actor & stale-office guards:** minor/regency sovereign -> specs disabled
   with A's reason and commands 409; former sovereign after own abdication
   dispatching stored/old payload -> 409 and office generation unchanged;
   non-sovereign heir apparent -> 409. Command with open pending decision ->
   409 `pending_decision` (service gate), no mutation.
4. **Minor designee & fallback:** designating a living 10-year-old royal child
   SUCCEEDS (target age is NOT 18-gated) and if sovereign dies while designee
   still minor, designee inherits crown+office+crown estates under regency.
   Ineligible designee at succession (dead / renounced / currently exiled
   before death) -> transition revalidates and falls back to default
   primogeniture (E) or vacant crown (`None`) when no eligible default
   claimant exists; crown, office and crown-estate use rights move to the
   SAME person, never split from playable heir's private assets; archived
   designation NOT inherited by next reign. Exiled designee fallback exercised
   per frozen exile-suspension rule (§2.3.10).
5. **Event confirmation & parity:** serve real `EventEngine.instantiate3` on
   templates 1–3; disabled options carry A's exact reason and free alternative
   enabled. For designation option: resolve with `confirmed: False` (or missing
   input) -> typed refusal, `env["royalty"]` designation, ledger, office
   generation and `pending` all unchanged; resolve with `confirmed: True` via
   `GameService.command(..., "resolve_decision", {"decision_id", "option_id",
   "inputs": {"confirmed": True}})` -> exactly ONE designation change, replaying
   request_id adds zero; candidate that became ineligible between serve and
   resolve (renounced/died fixture) -> resolve refusal `not_allowed` and free
   alternative still usable after refusal.
6. **Reload / undo / determinism:** after designate, fresh `GameService`
   reload preserves designation and effective successor; undo after intervening
   `age_up` restores exact pre-age designation bytes and office generation;
   three seeds x `PYTHONHASHSEED` 0/1/42 identical orders; old pre-M12 save
   loads with empty `royalty` envelope (or `None`) and zero retroactive titles/
   payouts.

---

## Short list of decisions for Claude to freeze (C's picks)
1. `confirmed` boolean payload for ALL confirmed commands (`royal_abdicate`,
   `royal_designate_heir`); specs check capability with `confirmed=True` in A's
   `eligibility`, dispatch checks strict `confirmed is True` (missing/non-bool
   -> 400, explicit `False` -> 409). B's confirm dialog supplies `confirmed:
   true`; C's specs use ONE `mode: "set"` picker spec (`inputs[0]` `choice` with
   `choices` key) + ONE `mode: "revoke"` spec on command id `royal_designate_heir`
   (no separate `royal_revoke_heir` action id; revoke sends explicit
   `person_id: None`).
2. Keep `category: "royalty"` everywhere; B excludes from generic Activities
   list and mounts self-hiding encounter mount for `royal_household_visit`
   (adopts B's Stage 1 plan). `royal_request_return` payload `{}` (A looks up
   home kingdom); drop client `occurrence_id` from `royal_duty` payload.
3. Single `"royalty"` v3 domain effect + `register_domain_effect` applier (C's
   `(events, [])` money return, A posts own ledger legs), `_resolve_event_v3`
   extended with `inputs=None` + C validation helper so event `confirmed`
   checkbox works in the existing v3 dialect (B already renders/passes
   `opt.inputs`). Add leaves `royal_sovereign`, `royal_designation` (`state` in
   `valid`/`stale`/`none`), `royal_is_designated_heir` alongside C2's 8.
4. A adds `visit_household`, `apply_event_approval`, `set_arc_flag` (+ read
   probes), `occurrence=None` internal counter default on `designate_heir` and
   other appliers, M12 occurrence->scandal id read accessor, `house` scope
   `arc_flags`, exact numeric constants, `$0` housing fallback id (not paid M7
   `move_city` with `min_cash: 2000`), `office_held` single asset filter across
   `assets_view` net worth and all asset sinks, sibling-order ordinal field,
   exile-suspends-claim-not-birthright wording, and shared `effective_successor`
   selector across death/abdication/sovereign-exile.
5. C publishes `creator_kingdom_options()` in `src/game/content/royalty/__init__.py`;
   B adds `royal_origin` to `web/server.py` POST `/api/games` whitelist and GET
   `/api/royalty-kingdoms`; C adds `royalty_specs` to both school and adult
   branches of `action_specs`; `royalty` menu/history remains reachable for
   return-eligible former/exiled members.
6. Original fictional settings: Aldenreach (House Vaelen), Norvale (House
   Orveth), Caelmere (House Sorelle) — C's three for `kingdoms.json`/`houses.json`
   after Claude approves names and residence city anchors. Designation events
   occupy 3 of the 10 `succession/exits` templates (no change to 50+ or family
   minimums).
