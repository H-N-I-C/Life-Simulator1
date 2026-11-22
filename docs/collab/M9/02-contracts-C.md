> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M9 contracts — §Content & rules (C) DRAFT v1

Owner: Kimi C (pane t15). I am the only writer of this file;
amendments via Claude. Sources: 09-roadmap M9 row, 07-roadmap-codex
§M9 (exit checks quoted by A §1), M9/00-kickoff.md — the tone contract
is normative for every word C ships: ORIGINAL, NON-GLAMORISING,
CONSEQUENCE-LED; NO real-world how-to detail for crimes; MINORS ARE
JUVENILE CASES, NEVER ADULT PRISON. Sibling drafts: `02-contracts-
A.md` (env["justice"], appliers, the prison-year rule set, court
outcome storage, leaves `justice_state`/`has_record`/
`conviction_count_at_least`), `02-contracts-B.md` (Home "Legal
troubles" card, Activities "Risky choices" card, Justice screen,
prison-year view, spec dialect §4), `02-contracts-D.md` (validator,
tone-as-data gate, journeys).

A's framing C adopts verbatim: crimes are choices with consequences,
never a how-to; a lawful life is always at least as viable; recovery
routes exist; mechanics never hard-lock.

---

## 1. Data — `src/game/content/justice/`

Loud loaders (M5-M8 pattern), original text, tone-gated at load (§6).

### 1.1 `crimes.json` — the crime catalogue (consequence-led data)

```json
{
  "schema_version": 1,
  "crimes": [
    {
      "crime_id": "shoplifting",
      "label": "Shoplift from a chain store",
      "description": "The security cameras are older than I am. So is "
                     "the temptation, and so is the shame that follows "
                     "it home.",
      "min_age": 18,
      "payoff": {"money": 120},
      "catch_chance": 0.35,
      "sentence_band": {"min_years": 0, "max_years": 1,
                        "parole_after": 0},
      "fine_band": {"min": 150, "max": 600},
      "employer_reject": ["retail", "office"],
      "stakes": "A record follows me to every interview; the fine "
                "eats the payoff twice over.",
      "rehab": "compensation"
    }
  ]
}
```

Field rules (loader-enforced): unique `crime_id`; label/description/
stakes original and NON-GLAMORISING (§6 tone blocklist); `min_age`
≥ 18 for every row (minors never see adult-crime tiles or commands —
their justice content is the juvenile events, §4); `payoff.money`
small (loader cap ≤ 2000 — crime never out-earns lawful work, the
no-debt-trap burden); `catch_chance` in (0, 1); `sentence_band` ints
with min ≤ max and `parole_after` ≤ max_years, prison possible only
when max_years ≥ 1 (a 0/0 band means fine-only — the loader enforces
A's rule that a juvenile case can never carry prison); `fine_band`
positive; `employer_reject` subsets of the frozen careers path vocab
(M7's office/healthcare/electrical); `rehab` one of the frozen
rehabilitation kinds (§3). ≥6 crimes spanning fine-only (shoplifting,
fare_evasion?) — no: keep six honest abstractions with zero how-to:
shoplifting, petty theft, burglary, fraud, embezzlement (gated on an
active careers assignment), vehicle theft. NO method detail anywhere
— descriptions speak in stakes and consequences, never technique.

### 1.2 `court.json` — defence options + the outcome table

```json
{
  "schema_version": 1,
  "defence_options": [
    {"option_id": "self_represent", "label": "Represent myself",
     "fee": 0, "mitigation": 0.0},
    {"option_id": "duty_lawyer", "label": "Ask for the duty lawyer",
     "fee": 0, "mitigation": 0.1},
    {"option_id": "hire_lawyer", "label": "Hire a defence lawyer",
     "fee": 1200, "mitigation": 0.25}
  ]
}
```

The court outcome draw (A §4: C's draw on the command's seeded rng,
stored once through A): given the crime's `catch→charge` already
happened, the court draw is: conviction base 0.75 − mitigation +
juvenile adjustment (juvenile conviction skews to the fine end —
drawn within the crime's bands: verdict guilty/not; sentence years
drawn in [min,max]; parole_after from the band). Mitigation never
reaches 0 — lawfully earned doubt, not certainty. Loader: fees ≥ 0,
mitigations in [0, 0.4], self_represent always present (the free
exit on the paid surface).

### 1.3 `prison.json` — lawful prison activities + rehabilitation

```json
{
  "schema_version": 1,
  "activities": [
    {"activity_id": "prison_library", "label": "The prison library",
     "effects": {"stats": {"smarts": 2, "happiness": 1}},
     "rehab_progress": 1}
  ],
  "rehab_kinds": {
    "compensation": {"label": "Pay compensation",
                     "amount_per_step": 200,
                     "steps_to_note": 3},
    "community": {"label": "Complete the community order",
                  "amount_per_step": 0, "steps_to_note": 4},
    "apology_programme": {"label": "Finish the reparation programme",
                          "amount_per_step": 100, "steps_to_note": 3}
  }
}
```

≥5 activities (library, gym, workshop, education course, visitors'
day), all FREE (a $0 prisoner has a full year, the no-hard-lock
rule), each with small honest stat effects and 0-1 rehab progress.
`rehab_kinds` keys are the frozen vocabulary the crimes' `rehab`
field references; steps_to_note = progress at which a rehabilitation
journal line fires (C's pool); A's record keeps the count, D asserts
the note cadence.

## 2. Rule actions (C-owned, M3-M8 dialect)

| action | payload | gate (409 reason) | money |
|---|---|---|---|
| `commit_crime` | `{crime_id}` | under 18; unknown crime; already under investigation (A's `justice_state` probe); in custody; cannot afford the fine risk? NO — no upfront cost | none at commit; the draw happens NOW on the command's seeded rng: not caught → one `m9:payoff:{crime_id}` income leg (occurrence family agreed with A); caught → NO leg, A's `open_case` seam, arrest journal |
| `hire_lawyer` | `{case_id}` | case not in a defendable phase; fee unaffordable | one `m9:legal:{case_id}:{n}` leg (n = per-case count read from the case record) |
| `prison_activity` | `{activity_id}` | only while serving/paroled (A probe); unknown activity | none (all free) |
| `pay_fine` | `{case_id, amount}` | case not sentenced; amount != the drawn fine | one `m9:fine:{case_id}` leg, exact |

`commit_crime` is the only tile-driven one (B §4); the court itself
is a v3 pending (§3), not a command. All state mutations through A's
appliers; C draws, prices, journals. The custody action gate is A's
(the dispatcher) — C's prison commands are in the allowlist A
requests.

## 3. v3 event families (`m9_*`, single dispatch path)

All actor-only, free exit on every paid choice, `audience.scope:
"public"`, M3c context rules, gated on A's leaves (`justice_state`,
`has_record`, `conviction_count_at_least`) + C's `m9_seen` per-life
cooldown (2-year, the M7 pattern):

- `m9_pol_*` (≥4): the knock on the door (opens a reported case via
  a C-registered `open_case` domain effect on A's applier — M6's
  record_consequence pattern), the station interview (free exit:
  say nothing / answer — consequences only, no how-to), the caution,
  a wrongful-stop release (dismissed case, A's seam, honest line).
- `m9_court_*` (≥3): the hearing day (carries the `case_id` binding;
  choices = the defence options from court.json; the outcome is C's
  draw on the resolve rng, stored through A's `store_court_outcome`;
  free self-representation always present), the sentencing day,
  the appeal window (paid, small mitigation of a fine only).
- `m9_pri_*` (≥5): a year inside — visits day, the job in the
  workshop, a quiet night wing, parole hearing notice (informs the
  automatic seam), release morning.
- `m9_juv_*` (≥3, MINORS ONLY via `max_age: 17` gates): the school
  shoplifting scare (juvenile case: community order via A's seam,
  record sealed at 18 — A's expunge), the youth panel, a second-
  chance letter. Never adult prison, never glamour.
- `m9_rehab_*` (≥3, gated on `has_record`): the employer who asks,
  the compensation ledger step, the record fading (journalled
  honesty about how long a record shadows a life).

## 4. Juvenile rule (kickoff, absolute)

Adult-crime tiles/commands/specs are gated 18+ at C (loader enforces
`min_age ≥ 18` on every crime row; specs hide entirely for minors per
B §4). Every juvenile case comes from `m9_juv_*` events and A's age
computation; no C content ever pairs a minor with a prison sentence
(the loader rejects any content row that would, and the v3
validation already rejects `min_age < 18` on prison-gated events).

## 5. Journal pools

`justice_lines.py`: arrested, charged, court_day, verdict_guilty,
verdict_not_guilty, prison_year, paroled, released, record_shadow
({label} = the honest consequence line, no invented figures),
rehab_step. Original, consequence-led, no how-to. Bands teen..elder
(arrest beats start at teen for the juvenile events; adult beats
adult/elder).

## 6. Tone as data (D's validator input)

Loader blocklist (loud): no crime row, event, or journal line may
contain method/technique terms (a frozen word family D reviews as
WARN: entry/exit, alarm, lock-pick, disable, casing, route,
target-selection style verbs), no glamorising framing (a second
family: score, haul, easy money, clean getaway, master), and every
crime row MUST carry a non-empty `stakes` consequence line ≥ 8 words
(D gate 3). The catalogue's `payoff` cap (§1.1) is the economic
anti-glamour rule as data.

## 7. File manifest (C)

- `src/game/content/justice/{crimes,court,prison}.json` + loaders
- `src/game/content/events/m9_{pol,court,pri,juv,rehab}.json`
- `src/game/events.py` — `open_case` domain effect (C resolver →
  A's applier; v3 vocab additive) + A's three leaves already frozen
- `src/menus/rule_actions.py` — the 4 commands, gates, crime/justice
  specs, `m9_seen` cooldown, journal hooks
- `src/game/content/journal/justice_lines.py`
- Tests: `tests/test_justice_content.py` (loader + tone blocklist),
  `tests/test_rules_justice_actions.py` (draw reproducibility on
  forced rng, typed 409s, custody-gate parity, legal-leg
  reconciliation), `tests/test_rules_m9_events.py` (families,
  juvenile gates, free exits) — all ×3 hash seeds

## 8. Open items

**A:** (1) confirm `commit_crime`'s caught-path calls `open_case`
synchronously inside the command (C's preferred shape) vs a domain
effect at a later resolve; (2) the `m9:payoff:` occurrence key
family (income leg when not caught) — add to the §8 key table;
(3) whether `hire_lawyer` is allowed before the court pending exists
(C: yes, during charged/court phases).
**B:** tiles per §4 (C supplies specs); prison-year view activities
list; the court flow reads C's pending verbatim.
**D:** tone families from §6 as the WARN list; journeys per kickoff
(commit → caught → court → prison → release → job with a record)
through the real court boundary; $0 prison-year liveness (C's free
activities make this hold — assert it).
**Claude:** freeze pass; one naming check — package `content/
justice/` vs `content/crime/` (C prefers justice, matching A's
feature name); ratify A §14(a) parole action set ("same as serving")
which C's free-activity content assumes.
