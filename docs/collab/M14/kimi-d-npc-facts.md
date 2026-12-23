# M14 groundwork — NPC facts (Kimi D, 2026-12-23)

Read-only recon for M14 (NPCs with independent lives, docs/collab/M14/01-spec.md).
Facts only: no contract, no proposals. Line numbers against dev at 2026-12-23.

## 1. Who the game tracks

- **Player** — `src/people/classes/player.py:59`.
- **Family (live objects on `player.relations`)**: parents Mother/Father created at
  birth (`player.py:80-89`), partner (`player.py:134`), children (`player.py:139`).
  Siblings are added to `relations` at creation/succession.
- **Ex-partners**: not live tracked people. Genuine ex-partners sit in
  `env["archive"]` and become "ended" relationship edges + an `ex` node flag in the
  family graph (`src/game/features/family_graph/graph.py:762-799`, archive rule
  `:880-890`, flag `:808-809`).
- **Friends / classmates / coworkers / rivals**: plain `Person` objects in
  `env["social_people"]` (`src/game/features/social/circles.py:54-62`), plus a
  per-person record in `env["social_state"]["people"]` keyed by `person_id`
  (`src/game/features/social/state.py:40-58`). Kinds: acquaintance, friend,
  best_friend, rival, bully, former_classmate (`state.py:10`). Classmates and
  coworkers (3-5 per cohort, `circles.py:21,117-139`) are generated per
  school-stage/job cohort and forgotten or faded on cohort change
  (`circles.py:163-170`).

## 2. What is stored per person

- **Person (base, all NPCs)**: name, age, gender, happiness/health/smarts/looks,
  `teen_looks_inc`, immutable `person_id`, appearance
  (`src/people/classes/person.py:11-28`).
- **Relationship (family/partner base)**: `relationship` score + yearly interaction
  flags `spent_time/had_conversation/was_complimented` (`relationship.py:11-18`).
- **Parent**: `generosity`, `money` (0-100 scale), `asked_for_money`, `ask_money_cd`
  (`src/people/classes/parent.py:19-23`).
- **Partner**: `status` (dating/engaged/married), `willpower`, `craziness`,
  `fertility`, `years_together`, `was_proposed_to`, `is_pregnant`, `net_worth`
  (Pareto), renew-vows flags (`src/people/classes/partner.py:20-38`).
- **Child**: `mother/father` refs, `salary`, `money`, `is_in_uv`, student-loan
  fields, `years_worked`, `partner`, `partner_desire`, `may_divorce`, `adopted`
  (`src/people/classes/child.py:16-33`).
- **Sibling**: `petulance` (`src/people/classes/sibling.py:20`).
- **Social record** (the M4 envelope, not the object): `kind`, `closeness`,
  `status` (active/faded/estranged), `since_turn`, `source`, `met_turn`,
  `contact_turn`, `memory[]` (`state.py:17,47-58`).
- **Knowledge**: facts with subjects + who learned them (`learn`/`knows`,
  `src/game/features/knowledge/core.py:56-137`) and per-scope reputation
  (`:146-189`).
- **Graph edges**: unions, parentage (biological/adoptive), relationships with
  status (`graph.py:migrate_v2` onward).

Not stored anywhere: a **job, income, or home for social NPCs** — classmates,
coworkers, friends have stats and a social record only. Children are the only
non-player people with a salary/partner progression; parents have a `money`
abstract (0-100).

## 3. What already changes for them every year (and in which phase)

Phase order: `src/game/coordinator.py:17-33`.

| Phase | What happens to NPCs |
|---|---|
| `year_start` (`coordinator.py:34-55`) | player age+1; snapshot of living `relations` person_ids for the year |
| `relations_age` (`coordinator.py:58-94`) | `relation_year` per snapshot member (`rule_actions.py:9234-9252`): age+1, ±3 stat drift, yearly interaction-flag resets, `years_together`+1, relationship drift (parents +1 while player <18, else −1/−1/0, `:9222-9232`) |
| `mortality` (`coordinator.py:165`; `rule_actions.py:2731-2790`) | `death_check` per relation; death → reason, inheritance roll (parents only), happiness loss, funeral pending, removal/archive by A |
| `family_events` (`rule_actions.py:8811-8900+`) | per-child slices: `child_stat_year` (happiness drift, university progression, school-milestone smarts), `child_money_year` (child net income entry), `child_social_year` (child's partner ages/dies/breaks up/marries; new partners via `partner_desire`; jobs for unemployed adults) |
| `social_events` → drift `annual_hook` (`src/game/features/social/drift.py:112-180`) | per-record closeness drift: cohort members gain rapport, sticky-pal/rotating shared time promote toward friend; uncontacted friends decay, best_friend/friend demote at floors; faded contacts decay; rival decay without active arc; organic bullying-arc onset; popularity recompute; circle reconcile |
| `workplace_events` (`src/game/features/workplace/__init__.py:48+`) | serves wrk_/stu_ v3 events for the PLAYER only |

Social NPC `Person` objects themselves do **not** age — only their records drift.
Family objects age via `relations_age`/child slices; the dead are archived.

## 4. Succession (player death → continue as child)

- Eligibility: living children only (`rule_actions.py:9117-9120`).
- C's `succession_instructions` (`rule_actions.py:9136-9189`): cash share +
  estate residual (share+residual == money exactly), gameplay carry-over
  (age/stats, university, job+salary history), `preserve` person_id/appearance/name.
- A's conversion (`src/game/service.py:3064-3160` and after): deceased appended to
  `env["completed_lives"]` + `env["archive"]`; fresh `Player` seeded from the child
  (same `person_id`, copied appearance/name, generation+1, −0..50 happiness);
  assets inherited with loans/policies; pets re-point to successor; pending
  consequences of the deceased expire; will bequests/heirlooms and active
  business route per frozen rules.
- Family reshuffle (legacy `convert_child_to_player`, `player.py:190-266`): the
  deceased's parents become the successor's grandparents (new `Parent` objects,
  same person_id/appearance/health, relationship re-rolled), the deceased's other
  children become `Sibling`s (same identity, gauss-0 relationship), the
  successor's own partner is carried over.
- **Social state and `social_people` are NOT touched at succession** — records,
  arcs, popularity and circle people persist unchanged into the next generation
  (no reset anywhere in the continue_as path).

## 5. age_up cost, small vs large cast (measured)

Method: temp copy `.review-tmp/m14-bench` (untouched tree), `PYTHONHASHSEED=0`,
real `GameService`, full year = `age_up` command + pending drains (first enabled
option each). Player grown to age 35 first, then one timed year to 36, 3 runs each
(seeds 11/222/3333). Includes command overhead (state projection, pickle save,
replay record).

| Cast | Composition | Run times (ms) |
|---|---|---|
| small | 2 relations (parents), 0 children, ~15 social_people, ~9 social records | 1056 / 1015 / 1294 |
| large | 14 relations (8 children spread ages 1-38 + 4 siblings + parents), ~75 social_people, ~68 social records | 2311 / 2133 / 1905 |

- Cast size 5× (relations+social) costs only ~1.9× per year: ~1.0-1.3 s small,
  ~1.9-2.3 s large.
- Per-year cost grows steeply with **player age** regardless of cast: ~90 ms at
  age 1 → ~1.5 s at 35 in the small cast. The age-driven growth is fixed per-life
  state (journal/ledger/history/save), not NPC count.
- Nothing in the current year loop is per-NPC expensive; an M14 per-NPC yearly
  pass would start from a ~1-2 s baseline budget, not from zero.
