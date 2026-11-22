> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M8 contracts — §Content & rules (C) DRAFT v1

Owner: Kimi C (pane t15). I am the only writer of this file;
amendments via Claude. Sources: docs/collab/09-roadmap.md M8 row,
docs/collab/07-roadmap-codex.md §M8 (build/play/exit checks quoted
below), M5-M7 conventions, and the per-life ownership lessons from
the M6 succession findings (R1/R2/R3: everything C scopes is keyed by
owner/life, never save-wide).

Exit checks (Codex §M8, normative for my content): no self-siblings,
duplicate relatives or unexplained asset creation; inheritance
allocation and debt rules explicit and tested; family trees handle
adoption and separation; completed-life records remain accessible
after succession.

C owns: the life-goal catalogue, the achievement catalogue, the
heirloom catalogue, M8 journal pools, and the small m8_ event family
(heirloom acquisition + inherited-memory beats). A owns goal/
achievement STATE and evaluation, heirloom passing mechanics,
completed-life records, phase hooks, and migration; B owns the goals/
achievements/family-tree/records surfaces; D owns the validator and
cross-generation journeys.

---

## 1. Life goals — `src/game/content/goals/goals.json`

A player adopts goals (A owns how many at once — C proposes ONE
active life goal, swappable, no cost). C's catalogue is data; A owns
the evaluator, so every goal's `check` is a tree of EXISTING,
already-frozen condition leaves (no new eval vocabulary in M8 —
this is the contract's core promise to A):

```json
{
  "schema_version": 1,
  "goals": [
    {
      "goal_id": "homeowner",
      "label": "Own a home",
      "description": "Buy a place with my name on the deed.",
      "min_age": 18,
      "check": {"kind": "asset_state", "asset_type": "home",
                "state": "owned"},
      "journal": "goal_homeowner"
    }
  ]
}
```

Loader rules: unique `goal_id`; `label`/`description` original,
non-empty; `check` is a single condition tree the v3 loader
validates (`V3_CONDITION_KINDS` — reuse only); `min_age` int ≥ 0;
`journal` names a situation in the `goal_lines` pool (§4). ≥12 goals
spanning the frozen families:

- asset/finance: homeowner, debt_free (no active loan), rolling_in_it
  (money ≥ 100000 — `min_stat`-style leaf on a money probe: A
  confirms which leaf; fallback: A-side `stat` bridge, open item),
  first_car (own a car).
- projects/skills: the_writer (complete write_novel via
  `project_done`), maestro (complete learn_violin), polyglot
  (complete any language project — `any` tree of three leaves),
  marathoner (complete train_marathon).
- family: family_person (≥3 children — A's graph probe; open item
  for the exact leaf), centenarian (reach 100 — A milestone probe),
  globetrotter (live in 2+ countries — A reads move_history length).
- places/pets: animal_friend (a pet reaches 'getting_on' status —
  A's pet_status vocabulary), night_owl (visit 5 nightlife venues —
  A counts via the m7:night: legs, open item).

**Open item to A (the only blocking one):** which existing leaves
cover money/children/age/move-count probes — C's preference is A
publishes four tiny read-only accessors (money_at_least,
children_count_at_least, age_at_least, countries_lived_at_least) so
the `check` trees stay in the frozen vocabulary; alternatively A
evaluates opaque goal ids against its own state (C loses the
single-dispatch purity but ships either way).

## 2. Achievements — `src/game/content/goals/achievements.json`

One-time per SAVE (spanning generations — the save is the player's
legacy, per the roadmap's replay framing), evaluated by A at the same
phase seam as goals. Same data shape as goals plus a `tier`:

```json
{"goal_id": "first_steps", "label": "It begins",
 "description": "Complete a first life.", "tier": "bronze",
 "check": {"kind": "life_completed"}, "journal": null}
```

`tier` ∈ bronze/silver/gold (B renders; loader-enforced). ≥18
achievements across tiers: first_steps, homeowner_dynasty (3
generations each owning a home), heir_to_the_dog (inherit a pet),
globetrotter_line (5 countries across all lives), debt_free_life,
century_club (a life reach 100), writer_published (complete a novel),
rainbow_road (say goodbye to 3 pets — gentle framing), legacy_funds
(net worth 250000 across the save), and starter-set milestones
(first move abroad, first licence, first holiday, first job, first
friend — A confirms the cheapest probes). `journal` null means no
journal line (toast only, B decides); achievements never spam the
yearly feed.

Ownership (M6 lesson): A keys achievement state per SAVE and goal
state per LIFE; C content never references save-wide lists.

## 3. Heirlooms — `src/game/content/goals/heirlooms.json`

Heirlooms are MEANING, not new state: an heirloom is an ordinary M5
possession whose catalogue row carries heirloom metadata, and A's
existing M5 inheritance (possessions pass to the heir — A §M5) does
the passing. C's catalogue:

```json
{
  "schema_version": 1,
  "heirlooms": [
    {
      "heirloom_id": "grandmothers_watch",
      "label": "Grandmother's watch",
      "base_price": 300,
      "value_depreciation_per_year": 0.0,
      "origin": "event:m8_watch_inherited",
      "story": "It still keeps perfect time, forty years on.",
      "journal": "heirloom_watch"
    }
  ]
}
```

Loader: unique id; `base_price` int > 0; `value_depreciation_per_year`
0 (heirlooms APPRECIATE in meaning — value drift stays A's table);
`origin` names an m8_ event id or "purchase"; `story` original,
≥6 words; `journal` names a `heirloom_lines` situation. ≥6 heirlooms:
grandmothers_watch, fathers_toolbox, the_first_quilt (ties to the
craft_quilt project — a completed quilt can BEOME an heirloom via an
m8_ event), a signed_first_edition, the_wedding_vase, the_old_rifle?

no — `the_travel_compass` (ties to globetrotter).

M5 schema addition (C-owned possessions.json, additive): nothing —
the M5 row IS the heirloom row; the catalogue here is keyed by the
same possession_id.

## 4. Journal pools

- `goal_lines.py` — goal adopted / goal completed beats ({label}-
  formatted; completed lines celebrate without inventing figures).
- `heirloom_lines.py` — heirloom acquired / heirloom passed on
  ({label}; the passed-on lines are the cross-generation memory the
  roadmap asks for: "the watch ticked on my child's wrist now").
- `legacy_lines.py` — completed-life record beats A journals at
  death/records time ({name}, {years} from A's record).

All: id/band/text shape, frozen `pick_year_line` cosmetic stream,
age-true bands, no false claims.

## 5. m8_ events (small, ≥4)

`src/game/content/events/m8_legacy.json`, riding the single v3
dispatch via the m7_events slot (C adds the `m8_` prefix there —
additive, A's phase untouched): the_watch_inherited (a grandparent
presses the watch into your hands — only fires with a living
grandparent relation), the_quilt_completed (complete craft_quilt →
the quilt becomes an heirloom possession via a domain effect? NO —
A owns state; the event journals the story and A's goal/seam records
the heirloom flag; freeze question to A), the_compass_found (a
market stall sells Great-Aunt's compass — buy or leave, the buy
option costs and creates the M5 possession via A's applier with the
heirloom catalogue row), the_letter_from_before (read a letter the
previous generation left — a memory beat tying the save's lives
together, A supplies the ancestor's name). All: actor-only, free
exit, min_age true, audience public.

## 6. Age gates + invariants

- Goals adoptable from 6+; achievements evaluate from birth.
- Heirloom events: age-true to the relation named.
- D validator inputs: loader rules §1-3, check trees validate through
  the v3 condition checker, ≥12/≥18/≥6 counts, journal situation
  references resolve, no save-wide content lists (per-life keys only).

## 7. File manifest (C)

- `src/game/content/goals/{goals.json,achievements.json,heirlooms.
  json,__init__.py}` (loud loaders + accessors)
- `src/game/content/events/m8_legacy.json`
- `src/game/content/journal/{goal_lines,heirloom_lines,legacy_lines}.
  py`
- `src/menus/rule_actions.py` — nothing in M8 except the m8_ prefix
  in the m7_events phase + journal hooks (no new commands; goals are
  adopted/examined through A's surfaces — freeze question)
- Tests: `tests/test_goals_content.py`, `tests/test_rules_m8_events.py`
  (catalogue validity, check-tree validation, journal resolution,
  heirloom possession creation through A's applier, ×3 seeds)

## 8. Open items

**A:** (1) the goal/achievement evaluator seam + the four probe
accessors (or opaque-id evaluation); (2) how a goal is adopted (C
proposes no command — A surfaces a picker, B renders; C needs the
adopted-goal id journaled via goal_lines); (3) heirloom flag on M5
possession records at creation (via A's register_possession seam)
and its display in inheritance; (4) completed-life record fields C
may reference in legacy_lines ({name}, {years}, {generation}).
**B:** goals/achievements/tree/records surfaces; tier styling.
**D:** cross-generation journeys (complete a goal, die, verify the
heir records + heirloom in the heir's possessions + achievements
save-wide); the exit checks verbatim.
**Claude:** freeze pass; ONE naming check — C's package is
`content/goals/` covering goals+achievements+heirlooms (rename to
`content/legacy/` if preferred); the no-new-commands question (C can
equally own a tiny `adopt_goal {goal_id}` command if A prefers the
M3-M7 command pattern).
