> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M8 contracts: goal/achievement state per life,
# heirlooms + wills passing through inheritance, completed-life
# records, the yearly/death seams, and migration. ONLY Kimi A writes
# this file; amendments via Claude. Sources: 09-roadmap M8 row,
# 07-roadmap-codex §M8 (exit checks quoted in §1), M5-M7 kickoffs and
# the M6 succession ownership lessons. Conventions: one ledger poster,
# typed 400/409, per-life owner_id on every record, undo/replay-safe
# envelopes, nothing invented at migration.

## 1. Scope (exit checks, normative)

Codex §M8: "No self-siblings, duplicate relatives or unexplained
asset creation. Inheritance allocation and debt rules are explicit
and tested. Family trees handle adoption and separation;
completed-life records remain accessible after succession."

A owns: the M8 envelopes and their ONLY mutators, the will/heirloom
resolution inside the existing continue_as seam, the completed-life
record finalization at death, the read-only family-tree derivation,
the projection, and migration. Content (goal/achievement/heirloom
catalogues, journal lines, when-to-record semantics) is C's; surfaces
are B's. Money already inherits via M2 (cash) and M5 (assets/loans/
policies + pet) — M8 adds HEIRLOOMS and WILL-DIRECTED allocation on
top, never a parallel money path.

## 2. Authoritative state

Four additive versioned envelopes (pickle/undo/replay-safe; every
record carries owner_id = the OWNING LIFE's person_id, the M6
lesson):

```jsonc
// env["goals"] — per-life goal instances (the CATALOGUE is C's)
{"schema_version": 1, "next_num": 3,
 "entries": {"g_1": {"goal_id": "g_1",
   "catalogue_id": "raise_family",      // C's goal catalogue
   "status": "active",                  // active|completed|failed|abandoned
   "progress": 2, "required": 3,        // engine ints; C's catalogue
   "started_turn": "t_000010", "closed_turn": null,
   "owner_id": "<person_id>"}}}

// env["achievements"] — per-life unlocks (one-shot per life)
{"schema_version": 1, "next_num": 2,
 "entries": {"ach_1": {"achievement_id": "ach_1",
   "catalogue_id": "first_paycheck",
   "unlocked_turn": "t_000040",
   "data": {"employer": "Meridian"},    // C-supplied flat context
   "owner_id": "<person_id>"}}}

// env["heirlooms"] — physical legacy items
{"schema_version": 1, "next_num": 2,
 "entries": {"he_1": {"heirloom_id": "he_1",
   "catalogue_id": "grandfathers_watch",
   "label": "Grandfather's watch",
   "acquired_turn": "t_000070",
   "origin_life_id": "<person_id>",     // the life that created it
   "holder_id": "<person_id>",          // current holder (changes on
                                        // inheritance)
   "generation_acquired": 2}}}

// env["wills"] — one ACTIVE will per life; versions kept shallow
{"schema_version": 1,
 "entries": {"<person_id>": {"version": 2,
   "written_turn": "t_000090",
   "heir_id": "<child person_id>" | null,   // null = M2 default
   "bequests": [{"heirloom_id": "he_1",
                 "heir_id": "<person_id>"}]}}}

// env["life_records"] — completed lives, keyed by person_id, NEVER
// pruned (exit check: accessible after succession)
{"schema_version": 1,
 "entries": {"<person_id>": {"person_id": "<person_id>",
   "generation": 2, "name": "Ada Lee",
   "born_turn": "t_000001", "died_turn": "t_000120",
   "age_at_death": 62,
   "money_at_death": 34000,
   "net_worth_at_death": 210500,        // A's M5 projection, frozen
   "goals_completed": ["raise_family"],
   "achievements": ["first_paycheck", "homeowner"],
   "cause": "old_age",                  // C-authored vocab, nullable
   "successor_id": "<person_id>" | null}}}

// env["family_memory"] — the LIMITED cross-generation memory
// (Codex: "a limited set of family memories/reputation effects")
{"schema_version": 1,
 "entries": [{"memory_id": "fm_1", "text": "C-authored one-liner",
   "origin_life_id": "<person_id>", "generation": 2,
   "turn": "t_000130"}]}               // FIFO-capped at FAMILY_MEMORY_CAP
```

### Frozen constants (A config, D validator input)

FAMILY_MEMORY_CAP = 10 (memory lines across the whole family);
FAMILY_MEMORY_PER_SUCCESSION = 3 (a new life starts seeing at most the
newest 3 + can uncover more through play — projection rule, §9).

## 3. A appliers (the ONLY M8 mutators)

Typed like M3-M7; eligibility re-checked INSIDE; C's commands call
these and own pricing/legs/journal.

- `goals.start_goal(env, person, catalogue_id, label, required)` —
  one ACTIVE instance per (owner, catalogue_id) at a time (typed 409
  on a second start; C's spec advertises the same).
- `goals.record_progress(env, person, goal_id, delta)` — clamps at
  required; reaching it closes the goal `completed` (C's completion
  outcome rides the v3 pipeline from the catalogue's outcome_ref,
  M6 pattern — serving stays C-side).
- `goals.abandon_goal(env, person, goal_id)` — always legal, typed
  `abandoned` (a restart re-opens a fresh instance; the abandoned
  record stays for the life record).
- `achievements.unlock(env, person, catalogue_id, data=None)` —
  one-shot per (owner, catalogue_id): identical repeat is an
  idempotent no-op returning the existing id, never a duplicate.
- `heirlooms.acquire(env, person, catalogue_id, label)` — mints an
  item (origin_life_id = holder = person, generation from
  env["generation"]).
- `heirlooms.transfer(env, person, heirloom_id, heir_id)` — the ONLY
  way holder_id changes while both live (gifting; C's command).
- `wills.write_will(env, person, *, heir_id=None, bequests=[])` —
  validates heir_id against the person's LIVING children (typed 409
  otherwise; null = M2 default succession); bumps version; at most
  one bequest per heirloom.
- `records.finalize_life(env, deceased, successor_id)` — INTERNAL,
  death seam: stamps the life_record for the just-ended life from
  the CURRENT envelope state (money/net worth via the M5 projection;
  goals/achievements ids; successor id). Never invents figures.
- `family_memory.record(env, person, text)` — C's v3 resolver seam
  (cross-generation memory is content-driven, never automatic);
  FIFO-caps at FAMILY_MEMORY_CAP, dropping the OLDEST.

## 4. Inheritance extension (the continue_as seam, explicit rules)

The existing M2 cash succession and M5 asset/pet inheritance are
UNTOUCHED. M8 adds, inside A's continue_as seam, in this order:

1. `records.finalize_life` for the deceased (before any transfer).
2. Will resolution: if the deceased has an active will, its
   `heir_id` overrides ONLY the heir CHOICE (the successor must still
   be M2-eligible; an ineligible will heir is ignored with a journal
   line, falling back to the player's choice — never a surprise
   game-over). Bequests route specified heirlooms to their named
   heirs (each must be a living child of the deceased; invalid
   bequests fall back to the will heir, then the successor).
3. Default heirloom path: all heirlooms held by the deceased move to
   the SUCCESSOR (holder_id re-pointed, generation_acquired kept as
   the ORIGIN generation — the item remembers where it came from).
4. Cash/assets/pets: unchanged M2/M5 behaviour. DEBT: unsecured debt
   already dies (M5); the frozen rule stays — a will cannot create
   debt, only allocate positive-value items (no unexplained asset
   creation).

## 5. Family tree (read-only derivation, exit checks)

A exposes `family_tree(env) -> {nodes, edges}` derived from the
canonical graph (family_graph parentage edges) + archive + dead_ids:
nodes = stable person_id identities {person_id, name, gender,
born_age?, died_age, generation, relation_role, alive}; edges =
{parent_id, child_id, kind: biological|adoptive} + partner unions.
DERIVED, never stored: adoption and separation are already graph
facts; "no self-siblings / duplicate relatives" is a graph invariant
D asserts against this view. The tree spans ALL recorded generations
(archive lives as long as the save).

## 6. Seams and phase hooks

- Death: A's existing death paths call `records.finalize_life` once
  (idempotent on person_id — replays return the stamped record).
- Yearly: NO new phase. Goal/achievement EVALUATION is C's (catalogue
  condition leaves + resolver calls to A's appliers); A adds no
  coordinator line for M8 except the continue_as/death seams above.
- v3 leaves (read-only probes for C): `goal_active` /
  `goal_completed` (catalogue_id), `achievement_unlocked`,
  `owns_heirloom` (catalogue_id | any), `has_will`,
  `family_generation` (>= N). Absent envelope -> False.

## 7. Undo / replay (M6 lessons applied)

All five envelopes ride the snapshot. Lifespan-style draws do not
exist in M8 (no rng in A's appliers at all). Per-life owner_id makes
succession identity exact: a successor's goals/achievements are
fresh envelopes entries under the new owner_id; the deceased's stay
readable (life_records + archived goals). Replay byte-identical:
finalize_life is idempotent, will resolution is pure envelope state.

## 8. Migration

Pre-M8 saves validate to the five empty envelopes; legacy
`env["completed_lives"]` (M2's shallow list) is LEFT AS-IS and
cross-copied into life_records lazily on first load (name, age,
money — never inventing the M8-only fields, which default honest
nulls/empties). No goals, achievements, heirlooms, wills, or family
memory are invented.

## 9. Projection (additive, guarded; B renders verbatim)

```jsonc
state.legacy = {
  "goals": [{"goal_id", "label", "status", "progress", "required",
             "pct"}],
  "achievements": [{"achievement_id", "label", "unlocked_turn"}],
  "heirlooms": [{"heirloom_id", "label", "generation_acquired",
                 "origin_name"}],
  "will": {"heir_id", "heir_name", "bequests": n} | null,
  "family_memory": [{"memory_id", "text", "generation"}]   // newest
                    // FAMILY_MEMORY_PER_SUCCESSION first; the rest
                    // uncoverable (B shows a count, never spoilers)
}
state.family_tree = {"nodes": [...], "edges": [...]} | null
state.life_records = [{...}]      // all generations, newest last
```

pct is an int; entries ordered oldest-first; labels come from C's
catalogues via accessors (A never authors text). Net-worth figures
appear ONLY in life_records (historical facts), never as live
derived values.

## 10. Ledger

M8 adds NO new categories and almost no legs: heirloom ACQUISITION
prices (C's catalogue) post through C's command with the frozen key
`m8:heirloom:{catalogue_id}` (category `expenses`); will-writing is
free or C-priced under `m8:will:{version}` (`other`). Inheritance
transfers of heirlooms post NOTHING (holder changes, no cash) —
unexplained-asset-creation probes sum legs per life and must see the
item arrive only through these two doors.

## 11. File manifest (A-owned)

- `src/game/features/legacy/{__init__,state,goals,achievements,
  heirlooms,wills,records,family_tree,family_memory,projection}.py`
- `src/game/service.py` — envelope defaults in validation, guarded
  `_state` keys, C's action allowlist (set_goal/abandon_goal/
  gift_heirloom/write_will on C's request), the continue_as seams
  (finalize_life + will/heirloom resolution), lazy life_records
  backfill.
- `src/game/coordinator.py` — NO change (frozen: no new phase).
- `tests/test_game_m8_legacy.py` — forced real-service tests, 3
  seeds: goal lifecycle + one-shot achievements; will resolution
  (override, ineligible-heir fallback, bequests); heirloom
  inheritance across TWO successions (generation memory intact);
  life_records survive reload and stay accessible; family_tree
  derivation incl. adoptive edges; migration from a pre-M8 save.

## 12. Cross-reference requests

**TO C:** goal catalogue (id, label, required, progress semantics per
family, outcome_ref, exclusive groups e.g. rival goals);
achievement catalogue (id, label, one-shot, unlock context shape);
heirloom catalogue (id, label, base_price); will/legacy journal
lines; the v3 leaves from §6.

**TO B:** render §9 verbatim; the family tree is a derived read-only
view (A computes layout-free nodes/edges; B lays out); life_records
is the "previous generations" screen's data; family_memory shows the
newest N with an uncover-count, never spoilers.

**TO D:** validator inputs (§2 constants); exit checks from §1
asserted against family_tree (self-siblings, duplicates, adoption);
inheritance probes (every heirloom arrival is an `m8:heirloom` leg or
a documented inheritance — nothing else); journeys: modest-life goal
completion, two-generation heirloom, will override with an
ineligible heir, records-after-succession reload.

## 13. Open items to Claude

(a) Goal EXCLUSIVE GROUPS (can't pursue "modest life" and "fortune"
simultaneously): engine-enforced via C's catalogue `exclusive_with`
(list of ids), typed 409 on start_goal — ratify or defer to C-only
advisory.
(b) Reputation-across-generations (Codex "reputation effects") is
deliberately scoped to family_memory TEXT lines in M8; numeric
reputation carry-over is M14 territory — confirm.
(c) Businesses in inheritance: none exist until M10; the will shape
already routes by item id, so business ids can join `bequests`
later without an envelope change — confirm the forward-compat note.
> AMENDMENT 1 (Claude, M8 ruling-8 extension, 2026-11-22): C's
> save-wide achievements evaluate as frozen-vocabulary check trees
> (no opaque ids). A publishes SIX more read-only leaves, each a
> condition kind delegating to an accessor, absent -> False:
> `holiday_ever_booked` (any m7:holiday ledger leg in the save),
> `friend_made` (an M4 friend/best_friend edge exists),
> `homeowning_generations_at_least` (distinct generations with a home
> — life records stamp `owned_home_at_death` at finalize, plus the
> current life), `pet_inherited` (a pet carries `inherited_from`,
> stamped by the continue_as seam), `save_net_worth_at_least` (sum of
> stamped life net worths + the current M5 projection),
> `pets_remembered_count_at_least` (deceased pets across the save).
> `first_steps` uses the existing `life_completed` leaf. Zero-arg
> probes take an ignored value=None for a uniform dispatch signature.
> AMENDMENT 2 (Claude, Codex M8 #2/#3, 2026-11-22): (i) the
> completed-life record is stamped at EVERY terminal death seam
> (coordinator mortality + both terminal event branches + the
> surrender resolve) BEFORE any estate transfer — figures are the
> deceased's own, and a life with NO heir still gets a record; at
> continue_as only the successor LINK is added; (ii) a VALID will
> chooses the successor: the will heir is validated against M2
> eligibility BEFORE selection — a payload naming someone else is a
> typed 409, an ineligible will heir (e.g. died first) falls back
> with a journal line; (iii) bequests and heirloom routing read a
> PRE-TRANSFER ownership snapshot, so assets the deceased already
> gave away are never re-routed.
> AMENDMENT 3 (Claude, Codex M8 #4/#6, 2026-11-22): (i) the yearly
> achievement evaluator consumes the REAL catalogue's frozen
> `achievement_id` as the one-shot save-wide key (whatever row shape
> C's file uses); unlocks are stable across reload and succession
> with exactly one entry per id; (ii) travel goals are PER-LIFE:
> `countries_lived_at_least` counts only the actor's OWN move_history
> entries (owner-stamped by move_residence; owner-less legacy entries
> count for the current life) plus the current residence — a
> predecessor's travels never inflate an heir's goal; the SAVE-WIDE
> aggregation is a SEPARATE accessor/leaf `save_countries_lived_at_least`
> (all owners' history + current residence) for travel achievements.
> AMENDMENT 4 (Claude, Codex M8 #5/#7, 2026-11-22): (i) heirloom
> provenance {origin_life_id, origin_name, origin_generation} is
> stamped ONCE at heirloom acquisition (register_possession's
> heirloom seam and set_heirloom) and PRESERVED across every holder —
> ownership routing never touches it; the projection's heirlooms
> entries carry the frozen origin_name/origin_generation fields;
> (ii) the family tree spans the ARCHIVE (dead ancestors stay) and
> derives generations from RECORDED life generations (life_records /
> env generation for the player) propagated along canonical parentage
> edges to fixpoint — never from traversal or insertion order.
> AMENDMENT 5 (Claude, Codex M8 re-review R1/R2, 2026-11-22): (i)
> tree generation propagation RELAXES to fixpoint across any number
> of edges — anchors (recorded life generations + the player's env
> generation) seed `known`, derived generations re-propagate (parent
> = min(child generations) - 1, child = max(parent generations) + 1),
> and anchors are never overwritten; (ii) owner-less legacy
> move_history rows are NORMALIZED at load (ensure_places) — assigned
> to the current player (the M7 licences pattern), so after a
> succession they belong to the predecessor and never wildcard into
> the heir's per-life travel count.
