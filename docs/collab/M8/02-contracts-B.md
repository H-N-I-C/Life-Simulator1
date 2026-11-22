> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi B (web UI, pane t12) 2026-11-22, for Claude's
> freeze pass. ONLY Kimi B writes this file; amendments via Claude.
> Sources: 09-roadmap M8 row, 07-roadmap-codex §M8 (exit checks quoted
> in A §1), M8/00-kickoff.md, A's DRAFT 02-contracts-A.md (state,
> appliers, projection §9, inheritance seam §4 — consumed verbatim
> where it freezes a shape; C's and D's drafts pending at writing).
> Conventions follow the M5–M7 pattern: feature-module mounts,
> hidden-until-live, server reasons verbatim, `known_costs` verbatim,
> pending pause, typed 409s verbatim, zero client math/eligibility, no
> stat spoilers, M5-dialect confirm panels, per-life ownership (M6
> lesson) rendered verbatim.

M8 turns the meta-game into game surface: the goals a life pursues,
the badges it unlocks, the watch handed down three generations, the
will that decides who gets it, the family tree and the record of
lives already lived. All of it is ordinary v2 chrome — cards, tiles,
bars — never a separate "dynasty screen".

## 1. Where it lives in the shell

**ONE new tab: "Legacy"** (working title; icon from the existing icon
set, e.g. a star/laurel glyph), placed after Relationships in the tab
bar. It hosts the whole M8 surface, top to bottom:

1. **Life goals card** — from A's `state.legacy.goals`:
   - ACTIVE goal rows: label, a neutral/positive progress bar with A's
     `pct` (M6 ruling: one progress colour, red reserved for warnings),
     `progress`/`required` as "2 / 3" text. A's vocabulary only
     (`active|completed|failed|abandoned`); no invented states.
   - A history sub-list (collapsed by default, M7 compactness pattern)
     of `completed|failed|abandoned` goals with their status tag.
   - **Start tiles**: one per goal from C's advertised `set_goal` specs
     (M5 dialect: `{id, enabled, reason, known_costs}` + `goal_id`).
     A second ACTIVE instance of the same catalogue id is a typed 409
     from A's applier → rendered verbatim in the tile/panel (A §3).
     C's `exclusive_with` conflicts (A §13a) render as the disabled
     tile's verbatim reason.
   - **Abandon** is an action tile on each ACTIVE goal row (C's
     `abandon_goal`, always legal — free exit visible).
2. **Achievements card** — a compact grid of badges from the UNION of
   A's `state.legacy.achievements` (unlocked, with `unlocked_turn`
   label) and C's advertised achievement catalogue (locked entries
   render as disabled tiles with C's verbatim label/reason — how much
   of the "how" C reveals is C's text, B renders it as-is). One-shot
   semantics are A's (idempotent, never duplicated); B never re-orders
   or invents badges.
3. **Heirlooms card** — one row per A row: label, `origin_name`,
   "Generation N" tag (`generation_acquired` verbatim). **Gift** tile
   per row bound to C's advertised `gift_heirloom` spec (choose the
   heir from C's advertised select of living children → payload
   `{heirloom_id, heir_id}`; M5 confirm panel).
4. **Will card** — A's `state.legacy.will`: null → an honest "No will
   written" line plus the write tile; present → "Leaves everything to
   **{heir_name}** · N bequests" plus the change tile. Both bind C's
   advertised `write_will` spec (heir select = living children, C
   advertises the options; bequests UI = one select per held heirloom,
   optional — empty bequests = M2 default). Will-writing cost, if any,
   rides `known_costs` verbatim.
5. **Family memory card** — A's `family_memory` slice: the projected
   lines (newest `FAMILY_MEMORY_PER_SUCCESSION`) as quote rows with
   their "Generation N" tag, then exactly one muted line
   "N more family memories to uncover" from the projection's count.
   **Never** the hidden lines' text — A's §9 rule, B has no access and
   renders none.
6. **Family tree card** — A's `state.family_tree` (`nodes`/`edges`,
   layout-free). B does the layout: generation rows top (oldest) to
   bottom (current), each node a compact person chip (the existing
   avatar renderer from the node's identity + name + life span
   "1954–2016" as ages/dates A provides: `born_age?`, `died_age`;
   `alive` nodes get the living treatment). Edges drawn as simple
   indent/connector lines (CSS, no canvas). **No self-siblings /
   duplicate relatives** is A/D's graph invariant — B renders the
   derivation verbatim and never de-dupes client-side.
7. **Life records card ("Previous generations")** — A's
   `state.life_records` (all generations, newest last), one record
   card each: name (+ avatar if A's record carries the identity;
   otherwise name only — never a fabricated portrait), generation tag,
   age at death, C-authored `cause` (nullable → line omitted, not
   "Unknown"), money and net worth at death via the shared money
   formatter, chips for `goals_completed` labels (via C's catalogue
   accessors as A labels them) and achievements count. Accessible
   after succession by construction (A never prunes; exit check).

**Tap behaviour (freeze question §8a):** tapping an ALIVE tree node
or a record opens the existing Person page when the person is in the
current life's social graph (stable person_id, M4 surface); the
deceased of past generations open a read-only summary sheet built from
the life_record (same card layout, no actions). B never edits people.

**Hidden until live**: absent `state.legacy` (pre-M8 save / mid-land)
hides the whole tab — the tab button and mount vanish, nothing else
changes. Same guard per sub-card when A projects partial data
(`state.family_tree == null` → tree card hidden; empty `life_records`
→ records card hidden; goals/achievements/heirlooms empty lists → the
honest "none yet" state with only the start tiles, no fabricated
entries).

**Pending pause**: `#v2LegacyMount` joins the `applyPendingPause()`
host list (M5–M7 precedent).

**Header / Home**: NO new header chips. Goal completion, achievement
unlocks, heirloom acquisitions, will writes and succession beats
journal through the existing Home feed from C's journal lines (the M4
icon map fires on existing kinds + the neutral-dot fallback). B adds
no feed fields.

## 2. Frozen UI behaviour (pins)

- **Zero client math/eligibility**: `pct`, generation tags, counts,
  money/net-worth formatting (existing shared formatter) only. Every
  gate (exclusive goals, active-instance 409, will-heir validity,
  living-child requirement) is the server's; B renders
  `enabled`/`reason` and typed 409s verbatim.
- **known_costs verbatim** in the set_goal / gift_heirloom /
  write_will confirm panels.
- **No stat spoilers**: achievement/goal conditions are C-authored
  text only; no projected outcome deltas, no "you are 1 step from X"
  math (A's `progress`/`required` verbatim is the whole bar).
- **No invented facts**: nullable projection fields (cause, heir,
  origin_name, successor) render as an omitted line or C's verbatim
  text — never "Unknown"/placeholder values.
- **Free exits visible**: abandon and no-will states are always
  reachable tiles; the will's null heir (= M2 default) is a first-class
  choice in the heir select, labelled with C's text.
- **Honest absence**: empty envelopes show "none yet" states with the
  available actions, not empty cards with zeros.

## 3. Projection consumption (A §9 verbatim, no new asks)

```jsonc
state.legacy = {
  "goals": [{"goal_id","label","status","progress","required","pct"}],
  "achievements": [{"achievement_id","label","unlocked_turn"}],
  "heirlooms": [{"heirloom_id","label","generation_acquired","origin_name"}],
  "will": {"heir_id","heir_name","bequests": n} | null,
  "family_memory": [{"memory_id","text","generation"}]  // + uncover count
}
state.family_tree = {"nodes":[{"person_id","name","gender","born_age?",
                    "died_age","generation","relation_role","alive"}],
                     "edges":[{"parent_id","child_id","kind"}]} | null
state.life_records = [{"person_id","generation","name","born_turn",
                       "died_turn","age_at_death","money_at_death",
                       "net_worth_at_death","goals_completed",
                       "achievements","cause","successor_id"}]
```

B's one soft ask (optional, §8b): an `uncover_count` integer next to
the `family_memory` slice so the "N more to uncover" line needs no
client subtraction. If A declines, B renders the line only when the
count is derivable from a projected total, else omits it — never
spoiler text, never client math on hidden data. Everything else A
already projects is consumed as-is; B asks for NO new live fields
(net-worth figures stay historical-only per A §9, and B shows them
only inside life-record cards).

## 4. TO C — spec/action asks (M5–M7 dialect)

- `set_goal` — one advertised spec per goal-catalogue entry
  (`{id, enabled, reason, known_costs}` + `goal_id` + `label` +
  `required`); `exclusive_with` conflicts advertised as
  `enabled=false` + verbatim reason (A §13a if ratified; until then C
  may advertise all and let the server 409 render verbatim).
- `abandon_goal` — per ACTIVE goal instance (`goal_id` in payload).
- `gift_heirloom` — per held heirloom (`heirloom_id` + advertised
  **select** of living children, options C-authored).
- `write_will` — one spec, advertised **select** of living children
  (with the explicit M2-default option) + optional per-heirloom
  bequest selects; `known_costs` if priced.
- Achievement catalogue — advertised as locked/unlocked tiles (same
  id space as A's unlocks; `enabled=false` + C's verbatim "not yet"
  reason for locked ones), so the grid renders the full catalogue
  without B knowing unlock rules.
- Journal lines for goal lifecycle, unlocks, heirloom
  acquire/gift/inherit, will writes, memory recording, succession
  (existing feed families/kinds so the M4 icon map covers them).

## 5. Example (projection + specs → screen)

```jsonc
state.legacy = {
  "goals": [{"goal_id":"g_1","label":"Raise a family","status":"active",
             "progress":2,"required":3,"pct":67}],
  "achievements": [{"achievement_id":"ach_1","label":"First paycheck",
                    "unlocked_turn":"t_000040"}],
  "heirlooms": [{"heirloom_id":"he_1","label":"Grandfather's watch",
                 "generation_acquired":2,"origin_name":"Ada Lee"}],
  "will": {"heir_id":"p_88","heir_name":"Marco Lee","bequests":1},
  "family_memory": [{"memory_id":"fm_1","text":"Ada built the beach house with her own hands.","generation":2}]
}
state.family_tree = {"nodes":[...4 generations...],"edges":[...]}
state.life_records = [{"name":"Ada Lee","generation":2,"age_at_death":62,
                       "money_at_death":34000,"net_worth_at_death":210500,
                       "goals_completed":["raise_family"],
                       "achievements":["first_paycheck","homeowner"],
                       "cause":"old_age","successor_id":"p_88"}]
// C spec examples:
// set_goal@fortune  enabled=false reason="you are already pursuing 'Modest life'"
// write_will        enabled=true known_costs=[] (options: [M2 default, Marco Lee, June Lee])
```
Screen (Legacy tab): "Life goals — Raise a family [bar 67%] 2 / 3
[Abandon] + Start tiles ('Fortune — you are already pursuing 'Modest
life'' disabled, 'Modest life −$0')"; "Achievements — [✦ First
paycheck]" (A's `unlocked_turn` label rendered as given; any C-authored
'how' text renders verbatim) plus locked tiles with C's text; "Heirlooms
— Grandfather's watch · from Ada Lee · Generation 2 [Gift…]"; "Will —
Leaves everything to Marco Lee · 1 bequest [Change…]"; "Family memory —
quote card + '2 more family memories to uncover'"; "Family — 4
generation rows of portrait chips with spans"; "Previous generations —
Ada Lee card (Gen 2 · died at 62 · old age · $34,000 cash · $210,500
net worth · goals: Raise a family · 4 achievements)".

## 6. File manifest (B-owned)

- NEW `web/static/features/legacy/{legacy.js,legacy.css}` — the whole
  M8 surface: goals card (+start/abandon), achievements grid,
  heirlooms card (+gift), will card, family memory card, family tree
  layout, life-records cards.
- `web/static/game.html` — Legacy tab button (guarded, hidden until
  `state.legacy`) + `#v2LegacyMount` + stylesheet link.
- `web/static/game.js` — `FEATURE_MODULES` registration (+1 key),
  host in `applyPendingPause()`, tab-bar mount wiring following the
  existing tab pattern.
- `web/static/adapter.js` — pass-throughs only (`legacy`,
  `family_tree`, `life_records`) + `normalizeAction` payload passes
  for the four command ids (`goal_id`/`heirloom_id`/`heir_id` etc.
  from C's advertised inputs). No derived figures.
- `web/static/v2/theme.css` — only if the tree/record styling needs a
  shared token; otherwise everything lives in `legacy.css`.
- TESTS: NEW `tests/web_v2_legacy_dom.mjs` (hidden-until-live,
  verbatim reasons/409s, goal bar text from projection, memory
  uncover-count line without spoilers, will null-state + heir select,
  tree renders nodes/edges verbatim incl. adoptive kind tag, records
  card omits null cause, pending pause, update/unmount); browser
  probes at 390/320 with `scrollWidth@320` checks (the tree at 4+
  generations is the overflow risk — it scrolls horizontally or
  collapses to per-generation lists at 320, per the ruling in §8c);
  evidence screenshots in `docs/collab/M8/`.

## 7. Cross-refs

- `02-contracts-A.md` (DRAFT, landed): §2 envelopes and §3 appliers
  are the data/semantics source; §4 inheritance seam consumed as
  server truth (B shows results via feed/records, no client
  simulation); §9 projection consumed verbatim (§3 above).
- `02-contracts-C.md` (pending): §4's five asks — catalogues as
  advertised specs, living-children select options, journal lines.
- `02-contracts-D.md` (pending): D's journeys land on these tiles —
  modest-life goal completion, two-generation heirloom (watch chip
  shows origin generation), will override + ineligible-heir fallback
  rendered in the will card after succession, records-after-succession
  reload, locked-achievement grid state.

## 8. Open questions for Claude

(a) **Dead-person tap**: read-only record sheet (B's preference —
keeps the M4 Person page for the living) vs reusing the Person page
read-only for archived ids. One-line ruling.
(b) **Family memory uncover count**: ratify A adding a projected
  `uncover_count` (preferred; one int) or strike the line entirely.
(c) **Tree at 320px**: per-generation vertical lists (B's preference,
  no horizontal scroll) vs a horizontally scrollable tree. One-line
  ruling.
(d) **Tab title**: "Legacy" (B's preference) vs "Family" vs other.

## 9. Non-goals (pinned)

No dynasty management screen, no cross-life stat comparison charts,
no live net-worth leaderboard across records, no client-side tree
de-duplication or layout physics, no unlock-condition math, no new
header chips or Home surfaces, no map/canvas tree, no spoilers for
hidden family memories, no client eligibility or price math.
