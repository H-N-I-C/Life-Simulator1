> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §UI — B (Projects & consequences UI). DRAFT v1 by Kimi B (web UI),
# 2026-11-22, for Claude's freeze pass. ONLY Kimi B writes this file;
# amendments via Claude. Sources: docs/collab/09-roadmap.md M6 row,
# docs/collab/07-roadmap-codex.md §M6, A's DRAFT 02-contracts-A.md (the
# §7 projection is adopted verbatim; where A's draft freezes a shape,
# this section adopts it). Shared conventions follow the M5 pattern
# (feature-module mounts, server reasons, known_costs, pending pause,
# zero client math, zero stat spoilers).

M6 makes long efforts visible: what you're committed to, how much
weekly time they eat, how far along they are, and the choices that are
still coming back to you. The UI is a game surface, not a spreadsheet —
a commitment bar, project cards with progress, start/abandon flows with
the advertised tradeoff cost, and "in N years" chips for remembered
consequences.

## 1. Where it lives in the shell

- **Activities tab.** The Projects module mounts at the top of
  `#screen-activities` (host `#v2ProjectsMount`), above the existing
  `#v2ClubsMount` / `#v2SkillsMount`. Rationale: projects are
  discretionary time exactly like clubs and training — the reader who
  looks for "what can I do with my time" already lands there; the
  Occupation tab stays work/school and the Assets tab stays money.
- **Hidden until live** (M4/M5 pattern): when `state.projects` is
  absent the host stays hidden and nothing else on the screen changes.
- **Home header subtitle**: A's §7 `committed_hours_per_week` already
  feeds no header surface; B does NOT add one (the existing subtitle
  leads with the named career, frozen earlier). Weekly load is visible
  on Activities and nowhere else — one commitment surface, no
  duplicates.
- **Pending pause** (frozen D finding): `#v2ProjectsMount` joins the
  `applyPendingPause()` host list; project buttons disable the moment a
  server decision is pending.

## 2. TO A/C — what the UI consumes (adopted from A's §7, verbatim)

```jsonc
state.projects = {
  "budget_hours_per_week": 40,
  "committed_hours_per_week": 18,     // Σ active projects
  "overcommit": false,
  "entries": [{"project_id", "label", "status", "progress",
               "required", "hours_per_week", "pct"}],
  "pending_consequences": [{"consequence_id", "due_age", "age_in"}]
}
```

B renders this verbatim. The adapter adds NO derived figures beyond
A's `pct`/`age_in` (both already server-computed). Hard requirements
the projection must keep (echoing A's draft for the freeze):
- `pct` is the 0–100 progress figure; B never divides `progress` by
  `required` client-side.
- `age_in` is the "comes back in N years" figure (due_age − player
  age); B renders it verbatim, singular/plural only.
- `entries` includes `completed` and `abandoned` rows so the card can
  show history; B filters by `status`, nothing else.
- Missing/`null` state (pre-M6 saves) → module hidden, not an empty
  card with invented zeros.

## 3. UI behaviour (B-owned, pinned)

**Commitment bar (always first).** A slim strip above the project
cards: "Time committed **18 / 40 h per week**" as a labelled bar
(green ≤ 70%, amber ≤ 100%, red only when `overcommit` is true — the
bar reads `committed` vs `budget` verbatim). When `overcommit` is
true the bar carries an amber/red edge and the word "Overcommitted"
(A's flag, B's label — the tradeoff cost itself comes from C's
advertised reason/known_costs, never client math).

**Project cards.** One card per `entries[]` row, active first then
completed then abandoned:
- Header: `label` + a status tag ("Active" accent / "Done" green /
  "Abandoned" muted).
- Progress: a labelled bar `pct%` (same bar convention as the M5
  condition bars) plus a small "N h/week" tag from
  `hours_per_week`.
- Completed cards collapse to one line (label + "Done"); abandoned
  likewise ("Abandoned · progress kept") — the engine keeps progress
  on restart and the UI must say so, one muted line, so a restart
  never reads like a bug.

**Start flow (freeze ruling: direct rule action + UI confirm, M5
pattern).** C advertises `start_project` specs per catalogue entry
(label, `catalogue_id`, hours options, price legs if any). The tile
shows the label + `known_costs`; clicking opens the confirm panel:
- the advertised hours selector (C's `hours_options`, rendered as a
  `<select>` inside the confirm — payload `hours_per_week` from C's
  option ids, never a free number);
- a budget line reading the confirm-time consequences of the choice:
  if the selected hours would cross the budget, the panel shows C's
  advertised tradeoff cost verbatim and a required "Push through
  anyway" toggle that sets payload `tradeoff: true` — without the
  toggle the command is never sent (the server would 409; the UI
  makes the tradeoff the explicit step it is, per the exit check
  "without an explicit tradeoff");
- Confirm dispatches `{catalogue_id, hours_per_week, tradeoff?}`.
- A typed 409 (budget, already-active duplicate, price changed)
  renders the server reason verbatim in the panel, M5 dialect.

**Abandon flow.** Each active card carries an "Abandon" tile. It is
ALWAYS legal (A's draft pins abandonment as the no-trap exit); the
confirm panel states in C's advertised text that progress is kept and
a restart resumes — and if C's catalogue attaches a consequence, its
cost line renders from `known_costs`/reason exactly like any other
action. No guilt-trip copy is invented client-side.

**add_hours flow.** An active card's "Change hours" tile reopens the
confirm panel with the hours selector (payload `{project_id,
hours_per_week, tradeoff?}`, same budget/tradeoff display).

**Remembered consequences ("comes back years later").** The surface
that makes M6 legible:
- A "Remembered" card on Activities (below project cards) listing
  `pending_consequences[]`: one row each — the consequence's
  `journal_text`-preview label from C's spec/`pending_consequences`
  extension (see TO A below) + an "in N years" chip reading `age_in`
  verbatim ("in 3 years"; "next year" when `age_in === 1`; "this
  year" when `0`).
- The card hides entirely when the list is empty — no "no
  consequences" placeholder manufacturing drama.
- When a consequence fires, it arrives through the EXISTING surfaces
  only: the v3/journal feed line (with its 💰/stat-free marker per
  the M4 feel pass), the ledger leg for money effects, and the stat
  bars. B adds NO consequence popup, NO badge on other tabs, NO
  countdown ticker in the header.
- The countdown is deliberately quiet: a chip on Activities, nothing
  else. The roadmap's "choices come back years later" pays off in
  the year they land, not as ambient UI noise.

**Home feed.** Completion and consequence beats journal through the
existing feed (C's `asset_lines`-style pool for projects; the M4
icon map fires on kind — no new feed fields from B).

## 4. TO A — projection asks (small, freeze-pass items)

1. A's §7 covers everything the flows need; ONE addition: give
   `pending_consequences[]` a display label — either C's recorded
   `journal_text` (safe preview, player-known filtered) or a
   `preview_label` string at record time. B renders it verbatim;
   never a client-composed description.
2. Confirm A's `pct` is already rounded/integer (bar renders it
   verbatim) and that `entries[]` ordering is stable (active >
   completed > abandoned, oldest start first within a status) so the
   card order never jumps between renders.
3. `hours_options`: A's draft has C advertising hours options in the
   spec; if the engine instead owns a fixed options list per
   catalogue family, say so in the freeze — B renders whichever
   advertises them.

## 5. TO C — action/spec asks (M5 dialect)

- `start_project` `{catalogue_id, hours_per_week, tradeoff?}`,
  `add_hours` `{project_id, hours_per_week, tradeoff?}`,
  `abandon_project` `{project_id}` — same spec dialect as M5
  (`{id, category: "projects", label, enabled, reason, limits,
  known_costs, hours_options?, target payload fields inline}`), one
  spec per catalogue entry for start, one per active project for
  add_hours/abandon.
- The tradeoff cost (health/stress text + any money) advertised in
  the spec when the budget would be crossed, keyed to the hours
  option — the UI shows it but never computes it.
- Abandon confirm text + any attached consequence cost advertised in
  the abandon spec's reason/known_costs.
- Completion outcomes as v3 events keyed by `outcome_ref` (A's
  draft §3) — zero UI work, the frozen `.v2e` sheet owns them.

## 6. Example (projection → screen)

```jsonc
state.projects = {
  "budget_hours_per_week": 40, "committed_hours_per_week": 46,
  "overcommit": true,
  "entries": [
    {"project_id": "pr_1", "label": "Learning the violin",
     "status": "active", "progress": 340, "required": 1000,
     "hours_per_week": 6, "pct": 34},
    {"project_id": "pr_2", "label": "Writing my first novel",
     "status": "active", "progress": 920, "required": 1000,
     "hours_per_week": 40, "pct": 92},
    {"project_id": "pr_0", "label": "Jogging streak",
     "status": "abandoned", "progress": 120, "required": 400,
     "hours_per_week": 0, "pct": 30}],
  "pending_consequences": [
    {"consequence_id": "csn_1", "due_age": 27, "age_in": 3,
     "preview_label": "The letter I kept all those years."}]}
```
Screen: amber-edged bar "Time committed 46 / 40 h per week ·
Overcommitted"; card "Learning the violin — Active, 34% bar, 6
h/week"; card "Writing my first novel — Active, 92% bar, 40 h/week"
with Change hours / Abandon tiles; one muted line "Jogging streak —
Abandoned · progress kept"; Remembered card row "The letter I kept
all those years. · in 3 years".

## 7. File manifest (B-owned)

- NEW `web/static/features/projects/projects.js` +
  `projects.css` — the module (commitment bar, project cards,
  Remembered card, start/add-hours/abandon tiles + confirm panel).
- `web/static/game.html` — `#v2ProjectsMount` host at the top of
  `#screen-activities` + stylesheet link.
- `web/static/game.js` — `FEATURE_MODULES` registration (key
  `projects`), `#v2ProjectsMount` in the `applyPendingPause()` host
  list.
- `web/static/adapter.js` — pass-through only (`projects:
  raw.projects || null`); NO derived figures (A computes pct/age_in).
- TESTS: NEW `tests/web_v2_projects_dom.mjs` (DOM suite vs the §6
  example: bar states, card order/filtering, tradeoff toggle gating
  the payload, verbatim 409 reasons, Remembered chips singular/
  plural/zero); browser probes at 390/320 with `scrollWidth@320`
  checks; evidence screenshots in `docs/collab/M6/`.

## 8. Cross-refs and non-goals

- `02-contracts-A.md`: §2 adopts A's §7 verbatim; §4 lists the three
  freeze-pass asks (preview label, pct/order guarantees, hours
  options ownership).
- `02-contracts-C.md` (draft pending): §5 is B's request on C —
  spec dialect, tradeoff advertising, abandon copy, `outcome_ref`
  v3 events.
- `02-contracts-D.md` (draft pending): D's exit checks land on the
  UI as: the tradeoff toggle is the only over-budget path visible;
  reload keeps bar/cards/Remembered chips (they render purely from
  the projection); journeys drive the frozen tiles only.
- Non-goals (pinned): no client-side budget/progress math; no stat
  spoilers; no consequence popup/badge/ticker beyond the Remembered
  card and existing feed/ledger surfaces; no new server fields
  beyond A's §7 + the §4.1 preview label; no weekly/52-step
  micromanagement UI (yearly summaries only, per the exit check).
