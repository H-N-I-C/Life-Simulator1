> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# M11 Contracts §C — Content (Kimi C, DRAFT v1, 2026-11-22)

Scope (kickoff): post types, platforms (original names), fame events, scandals,
specialist career roles/gigs, age gates. Specialist career picked for M11:
**MUSICIAN** (acting deferred to M12+). Rationale: music reuses the landed
systems — M6 instrument projects (`content/projects/`), M3 skills/training,
M10 venues via nightlife — so the path has real depth, not reskinned
promotions (Codex M11 exit check).

Tone/safety (kickoff, binding): no real people, brands or platforms — every
name below is original; fame has costs (privacy, stress, money traps) as well
as rewards; minors may post only with parental-safety framing and cannot sign
adult contracts (gigs/labels 18+, see Age gates).

Cross-refs: A's `02-contracts-A.md` (fame/follower state, posting cadence,
audience growth model, the musician career track as an M3 careers extension,
reputation, scandal hooks, succession, migration) — C consumes A's leaves and
appliers only; B's `02-contracts-B.md` (feed of own posts, fame meter, career
track screens) renders C's specs/events; D's `02-contracts-D.md` (validator +
journeys).

## 1. Platforms catalogue — `src/game/content/fame/platforms.json`

The original social platforms (3, deliberately distinct):

| platform_id | flavour | audience skew | notes |
|---|---|---|---|
| `chatterbox` | short text posts, fast and mean | everyone, highest reach | where scandals ignite |
| `lenswall` | photo/video feed, curated life | visual careers, sponsors | where sponsorship lives |
| `longform_ledger` | essays/journals, slow | critics, musicians' press | where reputation is repaired |

Schema (loader-validated like M5-M10 catalogues):
```
{platform_id, label, kind: text|visual|essay,
 post_types: [ids into post_types],
 reach_band: [lo, hi],            // A's growth model draws inside this
 stress_per_post: int,            // fame costs: privacy/stress tax on C's journal side
 min_age}                          // all 13+ (parental-safety framing under 18)
```

## 2. Post types — `src/game/content/fame/post_types.json`

C-authored verbs the player picks (B renders; A applies cadence/growth):
`song_clip` (a practice snippet), `gig_photo`, `behind_scenes`, `hot_take`,
`quiet_update`, `milestone_post`, `apology_post` (scandal recovery),
`tour_diary`. Each: `{post_type_id, label, platform_fit: [platform_ids],
effects_hint: {fame_delta_band, stress, money_band|null}}` — A owns the actual
draw; C's numbers are bands the loader validates (lo <= hi, stress >= 0).

## 3. Commands (C-owned, M3-M10 dialect)

`post {platform_id, post_type_id}` — free, cadence-gated by A; journal via
C's `fame_lines` pool.
`audition {gig_id}` / `play_gig {gig_id}` — gigs from §5; 18+ for paid
adult venues; typed 409 before mutation; free exit always (walk away).
`sign_deal {deal_id}` / `decline_deal {deal_id}` — label/brand offers;
A stores the contract, C validates gates (age, reputation floor).
`hire_manager` / `fire_manager` — flips A's manager flag (fees, scandal
defence); once-per-year cap.
`quit_music` — exit the track (M3 careers exit parity); keeps fame decaying
per A's model.

Specs (`fame_specs`) advertise every command with enabled/reason parity,
M5/M8 input dialect, category `'fame'` (B's tab per B's contract).

## 4. Fame events — `src/game/content/events/m11_fame.json` (≥24)

Families (v3 schema, `audience.scope: "public"`, free exits, outcome lines
with context):
- `fam_aud_` (6): audience beats — first follower milestone handled by A's
  accessors; C writes the moments (a stranger quotes you, a cover of your
  song, the comment section turns).
- `fam_spon_` (4): sponsorship beats — a small brand offer (original names:
  `copper_kettle_roasters`, `trailhead_gear`), the demanding sponsor, the
  off-brand offer that pays more but costs reputation.
- `fam_sca_` (6): **scandals** — leaked rude remark, a badly-aged post
  resurfacing, a fabricated rumour, money-trap "manager", the pile-on week,
  the apology tour. Consequence-led: stress/privacy costs first; recovery via
  `apology_post` + `longform_ledger` honesty beats. No harassment how-to:
  the player is the TARGET of pile-ons, choices are cope/ignore/apologise/
  seek-help, never organise.
- `fam_mus_` (8): musician beats — the open-mic night, the rehearsal-room
  row, the demo recording (ties to M6 `prj_record_demo`-style project), the
  first paid gig, the van breakdown on tour, the label showcase, the "one
  album wonder" fear, the graceful farewell gig.
Gates: A's leaves (`has_audience_at_least`, `on_music_track`, `fame_at_least`,
`scandal_active`, `has_manager`, `deal_active`... final names per A).
Age: `fam_aud_` may serve 13+ (parental-safety framing); `fam_spon_/fam_sca_`
16+; `fam_mus_` paid-gig/label events 18+.

## 5. Musician career track (M3 careers extension, C content side)

C-authored catalogue `src/game/content/fame/music_track.json`:
roles `bedroom_musician -> open_mic_regular -> session_musician ->
touring_musician -> recording_artist` with, per role: entry requirements
(skill instrument ≥ N via A's skills accessor, gigs played ≥ M), wage bands,
gig catalogue (`gigs`: `{gig_id, label, venue_kind, pay_band, fame_band,
min_age, requires}` — busking 13+ with parental framing, club gigs 18+).
A wires progression into the M3 careers engine; C's exit check: each step
needs a real completed prerequisite, not time.

## 6. Journal pools

`fame_lines` (new, C-owned): first post, audience milestone, sponsor win,
sponsor regret, scandal blowback, apology, recovery, gig night good/bad,
tour grind, manager hired/fired, quitting. First-person, original, no real
names, no false claims (gated text matches the stored draw), adult/elder
bands, selected via the frozen `pick_year_line(..., pool=)` cosmetic stream.

## 7. Age gates (validator-enforced)

- Post platforms: min_age 13; under-18 posts get parental-safety-framed text
  variants (C writes both bands; A's leaf `is_minor` picks).
- Paid gigs, label/brand contracts, manager: 18+ (ruling parity: contracts
  are adult-only).
- Scandal events: 16+ (a minor pile-on is re-authored as a
  school-level rumour beat in `fam_aud_`, not a public scandal).

## 8. File manifest (C)

NEW: `content/fame/platforms.json`, `content/fame/post_types.json`,
`content/fame/music_track.json`, `content/events/m11_fame.json`,
`content/journal/fame_lines.json`; EDITS: `src/menus/rule_actions.py`
(commands + `fame_specs` + wiring into `action_specs` ADULT branch),
`src/game/events.py` (leaf delegation to A's probes only — NO local reads
except where A lacks a probe, flagged per leaf), tests
`tests/test_fame_content.py`, `tests/test_rules_fame_actions.py` (+ route
tests per M3/M4 pattern).

## Open items for A

Fame/follower state + growth model + cadence; leaves `has_audience_at_least`,
`fame_at_least`, `on_music_track`, `scandal_active`, `has_manager`,
`deal_active`, `is_minor` (or reuse); careers-track wiring; manager flag;
deal storage; succession (does fame die with you? proposed: audience
decays, no inheritance); migration of M6 project tie-ins. Questions for
Claude at freeze: (1) is busking-under-18 with parental framing acceptable
or 18+ flat? (2) one music track only for M11 — confirm.
