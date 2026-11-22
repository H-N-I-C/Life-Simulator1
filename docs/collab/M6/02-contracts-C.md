> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M6 contracts — §Content & rules (C) DRAFT v1

Owner: Kimi C (pane t15). I am the only writer of this file;
amendments via Claude. Sources: docs/collab/09-roadmap.md M6 row,
docs/collab/07-roadmap-codex.md §M6 (build/play/exit checks quoted by
A), A's DRAFT `02-contracts-A.md` (env["projects"], env
["consequences"], the budget rule, the appliers, the phase, the §7
projection) and B's DRAFT `02-contracts-B.md` (Activities mount,
spec dialect, start/abandon flows). Shared conventions follow the M5
pattern: one ledger poster, frozen CATEGORIES, the command/replay/
undo boundary, the v3 event pipeline, additive phases only.

Scope (C-owned): the project catalogue (instruments, books,
training, crafts, languages), the start/add_hours/abandon rule
actions, completion outcomes as v3 events keyed by `outcome_ref`,
the remembered-consequence chain events (`record_consequence` v3
domain effect), the project journal pools, age/trait gates. The
engine (budget, accrual, the consequence store, the phase, the
projection) is A's; the Activities UI is B's.

---

## 1. Data — `src/game/content/projects/projects.json`

One catalogue, all ints, original names, no real brands. Loader is
loud (M5 pattern) and validates every rule in this section.

```json
{
  "schema_version": 1,
  "families": {
    "instrument": {"points_per_hour": 6},
    "writing":    {"points_per_hour": 4},
    "training":   {"points_per_hour": 8},
    "craft":      {"points_per_hour": 5},
    "language":   {"points_per_hour": 6}
  },
  "projects": [
    {
      "project_id": "learn_violin",
      "label": "Learning the violin",
      "family": "instrument",
      "required": 1000,
      "hours_options": [2, 4, 6, 10],
      "base_price": 150,
      "min_age": 6,
      "trait_gate": null,
      "outcome_ref": "prj_out_learn_violin",
      "abandon_hook": {
        "source_key": "chain:prj:learn_violin:abandoned",
        "due_age_offset": 4,
        "effects": {"happiness": -2},
        "journal_text": "The violin I gave up on turned up in a cupboard, strings gone dull, still owed an apology."
      }
    }
  ]
}
```

Field rules (loader-enforced):
- `project_id` unique stable slug; `label` non-empty original text.
- `family` one of the five frozen families; `required` int > 0;
  `points_per_hour` comes from the family table (engine multiplies
  hours_per_week × 52 weeks ÷ pph — C never sets engine constants).
- `hours_options`: non-empty subset of {1, 2, 4, 6, 10, 15}, min ≤
  15 (one option may exceed the 40 h budget ONLY when paired with
  tradeoff semantics — the budget rule is A's, the options are C's
  advertisement of what CAN be attempted).
- `base_price` int ≥ 0 (instrument/craft usually > 0, writing/
  training usually 0); tier-adjusted at quote time through the M5
  `assets_content.quote` accessor (one price-variation rule, reused).
- `min_age` int ≥ 0; `max_age` optional (null = none).
- `trait_gate` optional `{"any_of": [<trait>], "reason": <str>}`
  (spec disables with the reason; dispatch 409s with it — single
  source). Trait names come from the existing trait vocab only; C
  does not invent traits in M6.
- `outcome_ref` = `"prj_out_" + project_id` (pinned pattern, loader
  enforces) — the completion v3 event id, §4.
- `abandon_hook` optional: `due_age_offset` int 1–10; `effects` in
  A's frozen flat vocab (money + v3 stat keys only); `journal_text`
  the store's preview line (B renders verbatim). Recorded through
  `consequences.record` at abandon time (source_key chain-prefixed,
  idempotent).

Loader sanity: at least 3 projects per family (≥15 total) spanning
price bands (≥3 free, ≥2 over 1000 base); realistic durations —
`required ÷ (option hours × 52 ÷ pph)` between 0.5 and 6 years for
the middle hours option; no two projects share a label.

Accessors (same package style as M5):
`projects.projects()`, `projects.project(project_id)`,
`projects.family(name)`, `projects.hours_options(project)`,
`projects.quote_price(project, country)`,
`projects.outcome_ref(project)`, `projects.trait_gate(project)`.

### Seed catalogue (freeze-pass list, names final at freeze)

- instrument: learn_violin, learn_guitar, learn_piano (priced;
  min_age 6)
- writing: write_novel (min_age 12), write_memoir (min_age 30),
  write_poems (min_age 12)
- training: train_marathon (min_age 16), train_tinwhistle? no —
  train_swim_goal (min_age 10), train_strength (min_age 16)
- craft: craft_woodwork (min_age 12, priced), craft_quilt (min_age
  10, priced), craft_pottery (min_age 8, priced)
- language: language_french, language_spanish, language_sign
  (min_age 6, small price)

## 2. Rule actions (C-owned, `src/menus/rule_actions.py`)

M5 dialect: `{action, ...}` payloads via the shared dispatcher,
admitted through `ACTION_IDS`, typed `RuleError` (400
invalid_input / 404 not_found / 409 not_allowed) BEFORE any
mutation, single-source gates shared by `project_specs` and the
command. Money through the one poster only. NOT school-blocked
(a child learning the violin is the point of M6) — the budget
enforcement is A's, hours options are the natural limiter.

| action | payload | gate (409 reason) | money |
|---|---|---|---|
| `start_project` | `{catalogue_id, hours_per_week, tradeoff?}` | under min_age / over max_age; trait gate; already active; hours not an advertised option; over budget without `tradeoff: true`; cannot afford price | one purchase leg at command: occurrence `proj:start:{catalogue_id}`, category `expenses`, amount −quote, per-command (replay-safe) |
| `add_hours` | `{project_id, hours_per_week, tradeoff?}` | no such/not active project; hours not advertised for its catalogue; over budget without tradeoff | none |
| `abandon_project` | `{project_id}` | no such/not active (always legal otherwise — A's no-trap rule) | none; optional `abandon_hook` recorded via `consequences.record` |

The command calls A's appliers only:
`projects.start_project(env, person, *, catalogue_id, label,
required, hours_per_week, tradeoff=False)` (A's budget check re-runs;
C passes `required` from the catalogue verbatim),
`projects.add_hours(env, person, project_id, hours_per_week)`
(re-budget with the same tradeoff rule), and
`projects.abandon_project(env, person, project_id)` followed by the
optional hook record. C's tradeoff advertisement (spec `reason` when
the chosen hours cross the budget): "over the 40 h weekly budget —
costs health and stress every year until back within budget" (A's
engine numbers are authoritative; C's text never quotes a different
figure).

`project_specs(context)` (additive to `action_specs`, `category:
"projects"`): one `start_project` spec per catalogue entry with
`known_costs` (tier-adjusted price), `hours_options` (B renders the
selector verbatim), `enabled`/`reason` from the gate; one
`add_hours` + one `abandon_project` spec per active project
(abandon reason carries the hook's consequence cost line when the
catalogue attaches one). Budget figures read A's projection accessor
(`committed vs budget`) — never recomputed.

## 3. Remembered-consequence chain events (`m6_mem_*`)

Content events (schema v3, `src/game/content/events/m6_memory.json`)
whose choices plant consequences that come back years later — the
roadmap's "choices that come back years later". Each resolve option
that plants one carries the NEW v3 domain effect (C-owned,
`events.py`, added to `V3_DOMAIN_EFFECTS`; applied at A's resolve
seam per A §3):

```json
"effects": {"record_consequence": {
  "source_key": "chain:buried_letter:kept",
  "due_age_offset": 8,
  "effects": {"money": -500, "happiness": -3},
  "journal_text": "The letter I kept all those years finally surfaced."}}
```

`due_age_offset` 1–10 (due_age = player age at resolve + offset,
computed at RECORD time by the resolver seam; the store keeps flat
effects, no re-sampling). `source_key` frozen pattern
`chain:{event_id}:{choice_id}` — loader-enforced unique per choice
across all content (never two chains share a key; the store's
duplicate rule then guarantees no duplicated rewards).

Chain events (≥6 at freeze, original, age-true):
- `m6_mem_buried_letter` (min_age 16): an old friend's explosive
  letter — keep it or burn it; keeping plants a due-age discovery.
- `m6_mem_lent_instrument` (min_age 10): lend your instrument to a
  friend going through a hard year — it comes back changed.
- `m6_mem_promised_recital` (min_age 8): promise someone dear a
  performance "when you're good enough" — the promise remembers.
- `m6_mem_old_bet` (min_age 12): a childhood bet written down and
  signed; the paper survives.
- `m6_mem_side_deal` (min_age 18): a quiet favour done off the
  books; books get balanced years later.
- `m6_mem_kept_diaries` (min_age 10): diaries you keep vs bin; a
  future you reads them.

Event invariants (D matrix): actor-only; free exit on every paid
choice; `record_consequence` choices ALSO carry a normal outcome
(the present-tense beat — the consequence is the future); min_age
fits the situation; no duplicated `source_key`; journal_text ≥ 6
words, first person, names its subject.

## 4. Completion outcomes (`prj_out_*`)

One v3 auto event per catalogue project, id = its `outcome_ref`
(`src/game/content/events/m6_outcomes.json`). Gated by ONE new v3
condition leaf (C-owned, read-only probe of A's env["projects"]):

```json
{"kind": "project_done", "catalogue_id": "learn_violin", "unserved": true}
```

true iff a COMPLETED project with that catalogue_id has an
`outcome_ref` not yet served this life. C's `m6_outcomes_phase`
(same pattern as m5_events_phase; A wires PHASE_ORDER directly
AFTER A's `projects` phase) serves at most one per year, samples
the matching `prj_out_*` through the single dispatch path, and
marks `outcome_ref` served (envelope list `env["m6_outcomes_served"]`,
additive, undo-safe) — completion fires once, replay byte-identical.
Outcome events: actor-only, free options only, rewards in the frozen
v3 vocab (stats/money), outcome lines with context (M3c rules).
Rewards are sized to the project cost/years (D money-conservation
probes sum legs per life).

## 5. Journal pools — `src/game/content/journal/project_lines.py`

Original first-person lines through the frozen `pick_year_line`
cosmetic stream (id/band/text shape; child..elder bands — projects
start at 6; no baby/toddler lines). Situations:
`started` (project label), `progress_year`, `completed` (label),
`abandoned` (label), `restarted` (label — abandon keeps progress,
A's rule, so a restart resumes), `overcommit_year` (health/stress
colour only, no invented figures — A's engine journals the actual
deltas; this pool is the flavour beside them), `consequence_landed`
(journal_text authored per chain in content, §3 — the pool covers
only the generic beats). 2–4 variants each. The store's
`journal_text` (consequence record + hooks) is content-authored and
B renders it verbatim for the "Remembered" card preview.

## 6. Age gates (summary)

- Catalogue `min_age`/`max_age` gate specs AND dispatch (single
  source); nothing school-blocked.
- Chain events: min_age true to the situation (8–18 per chain).
- Outcome events: no min_age (the leaf gates; the project itself
  was age-gated at start).
- Consequence `due_age` beyond the player's life → A's `expired`
  rule; C content never sets offsets > 10.

## 7. File manifest (C)

- `src/game/content/projects/{projects.json,__init__.py}` (loader +
  accessors)
- `src/game/content/events/{m6_memory.json,m6_outcomes.json}`
- `src/game/events.py` — `record_consequence` domain effect +
  `project_done` condition leaf (additive, load-validated)
- `src/menus/rule_actions.py` — the three commands, gates,
  `project_specs`, `m6_outcomes_phase`, journal hook-ins
- `src/game/content/journal/project_lines.py`
- Tests: `tests/test_projects_content.py` (loader rules, family
  table, source_key uniqueness), `tests/test_rules_project_actions.py`
  (typed errors, budget/tradeoff parity with A's accessor, hook
  record, completion-once ×3 seeds), `tests/test_rules_m6_events.py`
  (chain record at resolve, due firing via A's phase, outcome leaf
  gating, invariants)

## 8. Open items

**From A:** (1) confirm `start_project`/`add_hours` accept the
payloads as written (label+required passed from C, budget re-check
inside); (2) the resolve seam applying `record_consequence`
(computing due_age at record time); (3) the `projects` phase calls
nothing of C's — confirm the outcome-served marking stays C-side
(`env["m6_outcomes_served"]`); (4) `committed_hours_per_week`
accessor for the specs (or confirm the §7 projection read is the
sanctioned path).

**From B:** confirm the spec dialect in §2 covers the hours
selector + tradeoff toggle (B §5 asks match; `hours_options` is the
only B-rendered field C adds).

**From D:** validator matrix from §1 rules + §3 invariants; journey:
start violin at 8 → tradeoff hours in high school → complete at 14 →
outcome once; chain: keep the letter at 18 → fires at 26 exactly
once across reload; abandon with hook → due consequence.

**From Claude:** freeze pass; ONE naming check — C's content
package is `content/projects/` while A owns `features/projects/`
(same split as M5's content/assets vs features/assets, which
worked); flag now if a rename is wanted.

---

## Amendment 1 — Restart charging & occurrence keys (Claude, 2026-11-22)

C side of A Amendment 3(h) (Codex #5: restarting an abandoned project
REACTIVATES the old record — same project_id, progress kept):

1. **No second charge.** `cmd_start_project` detects a resumable
   abandoned record of this owner via the catalogue id; on a resume
   the start price is NOT posted and the affordability gate is
   skipped (the instrument was already paid for). First starts post
   one purchase leg, occurrence `proj:start:{catalogue_id}` (phase
   `projects`, category `expenses`) — the frozen idempotence rule
   guarantees this key posts at most once per life, which is exactly
   the restart policy: one charge per catalogue project per life.
2. **Spec parity.** `project_specs` advertises a resumable project as
   `"Resume <label>"` with `resume: true`, empty `known_costs`, and
   `enabled` even at $0 (gate called with `resume=True`).
3. **Abandonment hook, once.** A second abandonment in a later year
   does NOT re-record the catalogue `abandon_hook`: the command skips
   `consequences.record` when the hook's `source_key` already exists
   in A's store (same key + different due_age would be a typed
   duplicate error; the remembered consequence stays singular).

Pinned by `ResumeTests` in `tests/test_rules_project_actions.py`
(free restart after a fresh reload with the same record + kept
progress; free 'Resume' spec at $0; second later-year abandonment
records the hook exactly once) under PYTHONHASHSEED 0/1/42.
