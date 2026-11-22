> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi B (web UI, pane t12) 2026-11-22, for Claude's
> freeze pass. ONLY Kimi B writes this file; amendments via Claude.
> Sources: 09-roadmap M9 row, 07-roadmap-codex §M9 (exit checks quoted
> in §1), M9/00-kickoff.md (tone + juvenile rule), the M5–M8 conventions
> (feature-module mounts, hidden-until-live, advertised-spec dialect,
> one ledger, typed 409s verbatim, free exits, 18+ rule, pending pause,
> per-life owner scoping), and the M8 Legacy-screen precedent (ruling:
> full screens open from the header ⋯ menu, no new tab).
> Tone contract (kickoff): original, non-glamorising, consequence-led;
> no real-world how-to detail for crimes; minors are juvenile cases,
> never adult prison — the UI never decorates crime, it shows choices
> and their consequences honestly.

M9 puts the justice system on the same ordinary-chrome rails as the
rest of the game: risky choices as plainly-labelled tiles with honest
reasons, a case file that reads like a game objective list, court as a
server decision, prison as a year-flow reskin with lawful things to do,
and a record that follows the player visibly afterward. No wanted
posters, no heist montages — status, choices, consequences.

## 1. Scope (exit checks, normative)

Codex §M9: "Arrest/custody changes available actions consistently.
Pending cases and sentences survive reload; legal costs reconcile;
random outcomes are reproducible under test seeds."

B owns: where crime/justice surfaces live in the v2 shell, the crime
opportunity tiles, the Justice screen (case/court/prison/record), the
prison-year view, and the post-release record surfaces. A owns all
case/custody/sentence state and the outcome draws; C owns the crime
catalogue, police/court/prison events, activities, rehabilitation
paths, age gates, and every word; D owns the validator + journeys.

## 2. Where it lives in the shell

**NO new bottom tab** (five slots are frozen since M8 ruling 1). Three
surfaces, in increasing depth:

1. **Home status card "Legal troubles"** (working title) — the at-a-
   glance justice state, rendered ONLY while A projects an active
   justice state (investigation, pending case, court date, custody,
   sentence, parole window, or a criminal record). One card on Home
   above the feed: status line + one-line "what happens next" + a
   "Open case file" tile. Absent state → card hidden entirely (pre-M9
   saves and clean lives see nothing — the game does not advertise
   crime on the front page).
2. **Crime opportunities card "Risky choices"** (working title) — on
   the **Activities** tab, near the bottom (below projects/pets/clubs;
   it is the wrong side of town, not the front door). Tiles come from
   C's advertised crime specs (M5–M8 dialect, §4). Consequence-led
   copy is C's: the tile shows the choice label + C's honest
   description; consequences, risks and punishments are NEVER previewed
   as stat deltas or odds (no stat spoilers pin) — the player learns
   them the way a person does. An honest "nothing worth the risk right
   now" state shows when C advertises no specs (no fabricated jobs).
   Juvenile gate: under the age C sets, the card hides (minors never
   see adult-crime tiles; their justice experience arrives through
   C's juvenile-case events only — kickoff tone rule).
3. **The Justice screen** — a full screen from the header ⋯ menu
   (M8 Legacy precedent: `openV2Panel("justice", anchor)` with Back
   support), entry hidden until A projects `state.justice`. Also
   reachable by tapping the Home status card. Contents, top to
   bottom:
   - **Case file card**: the current case verbatim — status
     (investigation / charged / awaiting court / in custody), the
     charge label (C's text), court date if set, legal costs so far
     from A's figures (one ledger: B never sums anything), and the
     "what happens next" line from A's projection.
   - **Court card** — during a court phase: A's projection of the
     hearing (verdict placeholders are C's text; outcomes arrive ONLY
     through the server decision/event pipeline — the court decision
     renders in the existing decision sheet, the card shows the same
     state the rest of the UI sees). Never a client-side verdict.
   - **Sentence & prison card** — while serving: the frozen sentence
     line ("Serving N of M years", both ints verbatim from A), a
     neutral progress bar from A's pct (M6 ruling: one colour, red
     reserved for warnings), parole eligibility line verbatim, and
     the prison activity tiles from C's advertised specs (lawful
     things: study, work detail, exercise, keep your head down — C's
     catalogue, M5 dialect). The prison-year view IS this card plus
     the normal year flow: ageing up serves the year (A's age_up stays
     the only clock — B adds no "serve year" button).
   - **Record card** — the criminal record after any conviction:
     entries verbatim (offence label C-authored, year, sentence
     served), plus the visible consequences A projects (career
     effects as reason lines on C's advertised specs, e.g. a job tile
     disabled with "your record rules this out" — server reasons
     verbatim, zero client gating).

**Pending pause**: the Home card hosts and the Justice overlay join
`applyPendingPause()` (M5–M7 precedent: every button withholds the
moment a server decision is pending).

**Header / feed**: NO new header chips. Arrests, court beats, prison
years, release and rehabilitation journal through the existing Home
feed from C's journal lines (the M4 icon map fires on existing kinds +
the neutral-dot fallback). B adds no feed fields.

## 3. Frozen UI behaviour (pins)

- **Arrest/custody changes the UI consistently** (exit check): while
  A projects custody/prison state, the Occupation, Assets-adjacent
  action surfaces and social action tiles render whatever the server
  advertises — B does not invent a special "prison mode" that hides
  server-advertised actions; conversely anything not advertised stays
  hidden. The Justice screen is the one place that always answers
  "what is happening to me".
- **Pending cases and sentences survive reload** (exit check): every
  justice surface renders from the projection alone; reloading with a
  pending case shows the identical state (no session memory anywhere
  in B's layer).
- **Legal costs reconcile** (exit check): every figure comes from A's
  projection / C's `known_costs` and renders through the shared money
  formatter; B never adds, subtracts, or estimates.
- **Random outcomes are reproducible** (exit check): B has no random
  anything — all draws are A's; the UI never simulates an outcome.
- **No real-world how-to** (kickoff tone): tiles carry C's original
  labels/descriptions only; no mechanics detail, no glamour imagery,
  no stats-bar "payout preview" on crime.
- **Minors** (kickoff tone): the crime card hides under C's age gate;
  juvenile cases render only as C's events with verbatim reasons;
  "adult prison" copy never appears for a minor — A/C guarantee it
  and B renders what arrives.
- **Free exits visible**: lawful alternatives stay enabled next to
  crime tiles (C advertises them); a $0 life in legal trouble sees
  enabled free paths (public defender, prison activities) with server
  reasons when paid options are out of reach.
- **Hidden until live**: absent `state.justice` hides the ⋯ entry, the
  Home card and the Activities crime card; partial state hides only
  the cards that have no data (e.g. no record → record card absent).

## 4. TO C — spec/action asks (M5–M8 dialect)

- Crime opportunity specs: one per catalogue crime
  (`{id, label, description, enabled, reason, known_costs, limits}` +
  the frozen inline target id, e.g. `crime_id`), advertised only when
  the opportunity genuinely exists (not while under investigation or
  in custody unless C says so — the server reason carries the truth).
  Age-gate by hiding the spec entirely for minors (juvenile content
  arrives as events, not tiles).
- Prison activity specs: one per lawful prison activity
  (`prison_activity` ids + `activity` choice input if one command
  serves several), advertised only while serving.
- Legal/court/parole interaction specs C sees fit (e.g.
  `hire_lawyer`, `accept_parole`) — all advertised with enabled/reason
  and `known_costs` (legal fees reconcile through these).
- Journal lines for every beat (arrest, charge, court, verdict,
  prison year, parole, release, record-expiry/rehabilitation), in the
  existing pools so the M4 icon map covers them.
- The copy contract: original, non-glamorising, consequence-led
  labels and descriptions; no how-to detail.

## 5. TO A — projection asks (exact)

```jsonc
state.justice = {
  "case": {
    "status": "investigation" | "charged" | "awaiting_court"
            | "custody" | "serving" | "parole" | null,
    "charge_label": "Shoplifting",          // C-authored, nullable
    "court_turn": "t_000050" | null,        // internal; B renders only
                                            // A's pre-formatted date line
    "next_line": "The hearing is set for next spring.",  // A/C text, nullable
    "legal_costs_so_far": 1200              // int, ledger-sourced
  } | null,
  "sentence": { "years_total": 3, "years_served": 1, "pct": 33,
                "parole_eligible": false,
                "parole_line": "Parole possible next year." | null } | null,
  "record": [ {"entry_id": "cr_1", "label": "Theft", "year": 2041,
               "sentence": "2 years served"} ],   // C labels via A
  "consequences": [ {"kind": "career", "line": "your record rules this out"} ]
}
```

1. `case.status` vocabulary frozen to the six values; `null` = no open
   case (card hidden). A pre-formats any date line (`next_line`) —
   internal turn ids never reach the player view (F2).
2. `sentence.pct` is A's int; the bar renders it and nothing else.
3. `record` entries are historical facts, newest last; labels are
   C's catalogue text via A's accessors (A never authors text).
4. `consequences` renders verbatim as reason lines (B's ask is the
   shape; A/C may slim it to nothing if C prefers the reasons to live
   only on advertised specs — freeze question §7b).
5. B asks for NO live derived figures beyond these.

## 6. Court flow (B's rendering of the server pipeline)

1. C's police/court event offers a choice through the normal pending
   envelope; the existing decision sheet renders it (options +
   enabled/reason verbatim, inputs as advertised).
2. Resolutions journal through the feed; A's projection updates
   (charged → awaiting_court → custody/serving).
3. The verdict arrives as a server outcome (M6 consequence / event
   pipeline); B renders it in the existing outcome surfaces — the
   Justice card restates the same projected state, never earlier.
4. While `case.status == "serving"`, the prison card shows sentence
   progress + C's prison activities; the Age button keeps serving
   years (A's age_up handles prison years — freeze question §7c).

## 7. Example (projection + specs → screen)

```jsonc
state.justice = {
  "case": {"status": "awaiting_court", "charge_label": "Shoplifting",
           "court_turn": null,
           "next_line": "The hearing is set for next spring.",
           "legal_costs_so_far": 1200},
  "sentence": null,
  "record": [],
  "consequences": []
}
// C spec examples:
// crime@shoplift  enabled=false reason="you are already under investigation"
// prison_activity@study  enabled=true known_costs=[]
```
Home: card "Legal troubles — Charged with shoplifting · The hearing is
set for next spring. [$1,200 legal costs so far] [Open case file]".
Activities (unchanged here): "Risky choices" tile disabled with "you
are already under investigation". ⋯ menu: "Justice" → screen with the
case file card (status tag `Awaiting court`, charge, next line, costs),
court card absent (nothing projected), record card absent.

## 8. File manifest (B-owned)

- NEW `web/static/features/justice/{justice.js,justice.css}` — the
  Justice full screen (case file, court, sentence/prison, record) AND
  the Activities crime card (one module, two mounts, same pattern as
  M7 places/life).
- `web/static/game.html` — crime-card mount on Activities (below
  clubs) + stylesheet link.
- `web/static/game.js` — `FEATURE_MODULES` registration (+1 key, the
  Activities mount), the `#v2JusticeOverlay` full-screen host + panel
  wiring (`openV2Panel("justice", anchor)`, Back support, refresh
  updates), hosts in `applyPendingPause()`.
- `web/static/v2/shell.js` — ⋯ menu entry "Justice" (hidden until
  `state.justice`), following the M8 Legacy entry pattern.
- `web/static/adapter.js` — `justice` pass-through (+ `crime_id` /
  `activity` inline payload ids in `assetPayloadOf`).
- `web/static/v2/home.js` — the Home status card (a small additive
  block, hidden until `state.justice`).
- TESTS: NEW `tests/web_v2_justice_dom.mjs` (hidden-until-live,
  verbatim reasons/409s, sentence bar from A's pct only, no crime
  glamour copy check, juvenile card absence, custody consistency,
  reload-survival is projection-only by construction, pending pause,
  update/unmount); browser probes at 390/320 with `scrollWidth@320`
  checks; evidence screenshots in `docs/collab/M9/`.

## 9. Cross-refs

- `02-contracts-A.md` (pending): §5 projection is the whole data
  source; the court draw, prison-year mechanics, parole and
  record-effects-on-careers are A's — B renders the projection after
  every refresh (reload survival by construction).
- `02-contracts-C.md` (pending): §4's asks — crime/prison/legal specs,
  juvenile gating, journal lines, the tone contract.
- `02-contracts-D.md` (pending): D's journeys land on these surfaces —
  commit→caught→court→prison→release→job-with-a-record; $0 free paths
  (public defender, prison activities enabled, paid options disabled
  WITH reasons); the no-hard-lock probe (a year in prison always has
  ≥1 enabled lawful action + age_up).

## 10. Open questions for Claude

(a) **Surface split**: Home status card + ⋯ "Justice" screen (B's
  preference — consequence-led, no front-page crime) vs Justice screen
  only. One-line ruling.
(b) **Consequences shape**: ratify the `consequences` projection lines
  (§5.4) or strike them in favour of reasons living only on C's
  advertised specs.
(c) **Prison years**: confirm the Age button serves prison years
  (A's age_up owns the clock; B adds no second button) — A's call,
  UI assumes yes.
(d) **Crime card placement**: Activities bottom (B's preference) vs
  inside the Justice screen only. One-line ruling.

## 11. Non-goals (pinned)

No glamorising imagery or heist framing, no real-world how-to detail,
no odds/payout previews on crime tiles, no client-side verdicts or
sentence math, no second year clock, no "most wanted" leaderboards,
no new header chips or feed fields, no client eligibility, no invented
legal figures, no adult-prison surface for minors, no horizontal-scroll
prison layout at 320.
