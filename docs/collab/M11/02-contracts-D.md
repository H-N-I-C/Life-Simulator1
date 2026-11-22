> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

# §QA + content validation (Kimi D) — DRAFT v1, 2026-11-22

Owner file: only Kimi D writes this file; amendments via Claude.
Scope: docs/collab/M11/00-kickoff.md, with 09-roadmap.md (M11 row)
and 07-roadmap-codex.md §M11 as the normative build/play quotes.
A/B/C keep their own sections in 02-contracts-A.md / -B.md / -C.md
(all DRAFT v1, 2026-11-22); Claude freezes when cross-refs agree.
Conventions ride the M5-M10 kickoffs: one ledger, typed 400/409,
free exits, cash >= 0, 18+ for contracts/adult content, undo/replay
byte-identical, per-life owner scoping.

Kickoff tone/safety rules (normative for D): no real people, brands
or platforms — original names only; no harassment how-to; fame has
COSTS (privacy, stress) as well as rewards; minors may post with
parental-safety framing and cannot sign adult contracts. D expresses
these as data checks + a WARN-only review family, never prose gates.

Codex §M11 (normative): "Fame has costs and consequences,
career-specific choices affect progression, and the route offers
depth beyond reskinned salary promotions."
Play check: "Build a skill, secure an opportunity, complete a
project/season, manage public reaction and transition out of fame."

D owns the M11 content validator, the M11 browser/HTTP journeys,
the exit-check probes, and the evidence under
`docs/collab/evidence/M11/**`. D never edits production data to
make validation pass and never reimplements the growth model — every
assertion reads the frozen projections and dispatches the frozen
commands; expected values are explicit fixtures or recomputed from
the PUBLISHED constants only (A's config: POSTS_PER_PLATFORM_PER_YEAR
= 4, POST_HISTORY_CAP = 20, SCANDAL_FADE_YEARS = 3, GROWTH_BASE 4%,
POST_BONUS 3%, INACTIVITY_DECAY 6%, GROWTH_VARIANCE 10, FAME_BANDS —
read from A's module when landed, never redefined).

Fixed gates D pins: one ledger (`m11:sponsor:{n}`, `m11:gig:{n}`,
`m11:pr:{n}` legs; posting is free — attention is the currency);
advertised == enforced == dispatched == posted; free exits
everywhere (a walk-away on every gig/deal; $0 never blocks posting);
the cadence cap (typed 409 "you've posted enough this year") is
enforced INSIDE and advertised; cash >= 0 on every leg; 18+ for
deals/gigs/adult venues (typed 409, the absolute rule) with minors
posting only under parental-safety framing; fame has costs (a
scandal costs reputation AND followers AND stress — asserted as
deltas, never free); undo/replay byte-identical (zero rng: growth
is hash-derived from the creation fingerprint); per-life scoping
(fame does NOT pass at death — accounts close, the heir starts
unfamous; follower totals sum into the M8 life record).

## D1 — M11 content validator (`tools/validate_m11_fame.py`)

    python3 tools/validate_m11_fame.py
    # human + JSON report -> docs/collab/evidence/M11/validate-m11-fame.{md,json}
    # exit non-zero on any ERROR; warnings never gate.

**Inputs (frozen only; unlanded families report PENDING(owner) and
never gate).** C's catalogues — `src/game/content/fame/
{platforms,post_types}.json`, the specialist gigs/roles data in the
careers catalogue (C's `specialist: true` rows), and C's
`m11_*.json` event families (production `validate_event3` stays the
structural authority; D mirrors it like M5-M10). A's published
config constants (§2 of A) for the growth-model bounds.

**Checks (fail with file+id+rule):**
1. Structural: unique stable ids; `schema_version`; required keys
   per the frozen schemas; platform kind vocabulary exactly
   text|visual|essay; post_type ids unique.
2. Platforms: 3 platforms (C's frozen count), original labels
   (WARN-only real-brand matcher); `reach_band` [lo, hi] ordered,
   lo >= 0; `stress_per_post` int >= 0 (fame costs data); min_age
   >= 13 and < 18 (parental-safety framing window — the kickoff
   rule; an adult-only platform must still refuse minors at
   dispatch, not in data).
3. Post types: platform_fit refs resolve in the platform table;
   `effects_hint` bands ordered (lo <= hi) with stress >= 0; at
   least one free post type per platform (posting is free — the
   soft-lock data check); `apology_post` exists (scandal recovery
   needs a content hook).
4. Specialist data (the musician track): roles/gigs marked
   `specialist: true` carry a `fame_requirement` (followers int >=
   0, fame_level in A's frozen band vocabulary, reputation_min
   0-100 when present); at least one entry gig with ZERO fame
   requirement (the route starts from nothing — the "depth beyond
   reskinned promotions" data proof) and at least one peak gig
   requiring the top two bands; progression is monotonic (gig fame
   requirements non-decreasing along C's frozen ordering).
5. Events: production `validate_event3` for all `m11_*.json`;
   `audience.scope: "public"` on player-addressed fame events (the
   standing delivery rule); free exit on every paid choice; EPYTHON;
   EDUP/ERESKIN (WARN); ETONE (WARN-only): real-person/brand-shaped
   strings and harassment-how-to fragments flagged for C review.
6. Age gates: sponsorship/deal events and adult-venue gigs gated
   18+ in the data (ERROR if a minor-routable row pays money);
   minor-facing fame events carry the parental-safety framing flag
   or min_age >= 13 semantics per C's table.
7. Reachability: from a normal new life, an executable path to
   opening an account (13+), posting, the first entry gig, and one
   sponsorship — each within a normal lifespan and without a paid
   gate before any income.

**Fixtures.** Intentionally-invalid JSON under
`tests/content/fixtures/invalid/`, `*.m11.*` segment, expected code
in the first filename segment (a fixture that passes is a test
failure): `EAGE.minor-adult-deal.m11.json` (a paying row routable
by minors — the absolute rule), `EBAND.inverted.m11.json`
(reach/effects band hi < lo), `EREF.unknown-platform.m11.json`
(post_type platform_fit missing), `ENOGATE.zero-entry.m11.json`
(every specialist gig requires fame — no way in), `EAUD.private-audience.m11.json`,
`ESCHEMA.missing-free-exit.m11.json`, `ESTRESS.negative.m11.json`
(stress_per_post < 0 — fame must cost), `EBRAND.real-name.m11.json`
(WARN-only selftest exception: ETONE fixture expected code = ETONE),
...

## D2 — M11 journeys (`tests/browser/m11_journeys.py` + `tools/m11_journeys.py`)

Runner reuses the M3-M10 harness (JourneyCtx, decline-preference
drains, balance-based cash fixtures, TMPDIR=~/.lifesim-tmp, one
headless Chromium, evidence to
`docs/collab/evidence/M11/journeys.{md,json}` + `m11-*.png`).
Honesty rules unchanged: PENDING(owner, want) until the frozen
surface lands; FAIL only when the surface exists and behavior is
wrong; rejections assert the exact typed 400/409 BEFORE any
mutation; screenshots at 390 AND 320.

- **m11_j1_grow_an_audience** (the kickoff's journey): open an
  account at 13 (parental_safety: true recorded, minors CAN post)
  -> post within the frozen cadence (a 5th post in a year refuses
  typed 409 BEFORE any effect and posts nothing — the cap is real)
  -> serve years: the audience grows per the published model
  (inactive years DECAY — assert a 0-post year shrinks followers,
  the drift is deterministic under the fixed seed) -> the fame band
  transitions at the frozen thresholds (unknown -> local at 1k,
  logged per band) -> cash delta == leg sum every year (posting is
  free: zero posting legs).
- **m11_j2_scandal_and_recovery**: trigger C's scandal event (free
  exit on every paid choice) -> the costs land exactly (reputation
  −= severity*12, followers drop, stress rises — asserted as the
  three deltas, the exit check) -> an active scandal multiplies
  decay and blocks the band bonus in the year seam -> good_press /
  apology_post / resolve_scandal recover reputation (capped) and
  end the decay -> the scandal fades at SCANDAL_FADE_YEARS (status
  only; the reputation scar persists until good_press) -> a second
  scandal stacks (deterministic under the seed).
- **m11_j3_specialist_track** (musician): train the M6 instrument
  project (the path reuses landed systems) -> the ENTRY gig with
  zero fame requirement is executable (audition -> play_gig; the
  payout posts `m11:gig:{n}` once, advertised == charged) -> a
  FAME-GATED gig refuses typed 409 with C's verbatim reason
  ("you need a bigger audience for that role") BEFORE any mutation
  -> grow past the gate (real posts, deterministic) -> the gated
  gig now succeeds (career-specific choices affect progression —
  the exit check) -> a branchy gig (C's career-specific choice)
  diverges progression -> quit_music exits cleanly (free exit, fame
  keeps decaying).
- **m11_j4_deals_and_zero**: at 17 a deal refuses typed 409 (the
  absolute rule) with zero mutation; at 18 sign_deal posts
  `m11:sponsor:{n}` once (advertised band == charged) and decline
  is always legal; a $0 life keeps posting + the entry gig path
  ungated (fame is free to pursue — the soft-lock rule); the
  standing $0 no-hard-lock sweep runs across m11 pendings.
- **m11_j5_conservation_migration_succession**: per audited year:
  cash delta == signed leg sum (sponsor/gig/pr legs post once per
  occurrence key); reload byte-identical; undo across a posting
  year returns followers/reputation byte-identically (zero rng);
  TWIN-SEED growth reproducibility (two same-seed saves see
  identical follower histories — verbatim, the A freeze); pre-M11
  save -> empty fame envelope, nobody invented famous; a death +
  continue_as closes the accounts (the heir starts unfamous;
  followers summed into the M8 life record).
- **m11_j6_ui_surface**: B's fame surfaces (the feed of own posts,
  the fame meter, the career track screens) at 390 AND 320,
  projection verbatim, pending pause on every tile.

## D3 — Exit checks as standing probes

Each Codex §M11 sentence is a named, repeatable probe: (a) fame has
costs and consequences (j2 — reputation/followers/stress deltas on
scandal, decay multiplication, scars); (b) career-specific choices
affect progression (j3 — the fame gate verbatim refusal, the
branchy gig divergence, quit_music exit); (c) depth beyond reskinned
salary promotions (j3 + the validator's monotonic-gig ladder with a
zero-entry gate). Twin-seed growth reproducibility (j5) and the
cadence cap (j1) are standing probes reused by the M11 liveness
sweep (calibrated with Claude after the first run, the M4 pattern).

## D4 — Standing probes carried forward

- M5 money-conservation family extended to `m11:` legs; posting
  posts NOTHING (the free currency is attention — asserted as zero
  posting legs).
- The M5-M10 free-exit, public-audience, 18+ fixed rule, cash >= 0
  and no-hard-lock probes extend to `m11_*` events and the
  specialist gigs; the $0 sweep serves m11 pendings.
- Per-life scoping: fame does NOT pass at death (accounts close,
  the heir starts unfamous — probed at the real continue_as seam);
  the follower total lands in the M8 life record.

## D5 — File manifest (D-owned only)

- `tools/validate_m11_fame.py` + `tests/content/fixtures/invalid/*m11*.json`
- `tests/browser/m11_journeys.py`, `tools/m11_journeys.py`
- `docs/collab/evidence/M11/**`

Not D-owned (no edits): anything in `src/**`, `web/**`, production
content. Changes elsewhere go to the owner with the exact request via
Claude.

## Cross-reference requests

**TO A (engine), exact:**
1. Config freeze: the §2 constants (cadence 4, history cap 20,
   fade 3, GROWTH_BASE 4% / POST_BONUS 3% / INACTIVITY_DECAY 6% /
   GROWTH_VARIANCE 10, FAME_BANDS) — published module path + names.
2. Envelope freeze: `env["fame"]` shape (A §2) and the business of
   `parental_safety` (recorded at open; routed in posts).
3. Year-seam freeze: the growth/decay/scandal evaluation order
   relative to the M10 step (A §4 says after M10) and the exact
   decay formula for D's fixture math.
4. Projection freeze: `state.fame` — accounts, the post feed
   (FIFO-capped), the fame band, reputation, active scandals,
   deals_signed — B renders it, D asserts read-only.
5. Specialist gates: the `careers_core.check_requirements`
   extension shape (the verbatim refusal reason) and the `m11:gig`
   seam payload.
6. Succession/migration: accounts close at death (no fame passes);
   pre-M11 saves validate to the empty envelope.

**TO C (content/rules), exact:**
1. Catalogue freeze: `content/fame/` paths, the platform/post_type
   schemas, the 3-platform count, the original-name rule (tone).
2. Command freeze: post / audition / play_gig / sign_deal /
   decline_deal / hire_manager / fire_manager / quit_music — ids,
   payload dialects, typed 400/409 BEFORE any mutation, advertised
   reasons verbatim from the same gates, category `fame` specs.
3. Specialist freeze: the musician gigs/roles in the careers
   catalogue (`specialist: true` + `fame_requirement`), the frozen
   gig ordering, a zero-requirement entry gig and a top-band peak
   gig, branchy career-specific choices.
4. Event freeze: `m11_*.json` families (audience beats, scandals,
   sponsorships, redemption) riding the single v3 path;
   `audience.scope: "public"`; free exits; 18+ on every paying row;
   parental-safety framing on minor-facing beats.

**TO B (UI), exact:**
1. Hosts/selectors freeze: the feed of own posts, the fame meter
   (band name verbatim), the career track screens — D's DOM probes
   assert the real mounted UI at 390/320.
2. Pending-pause coverage for every fame tile; server figures
   verbatim, zero client math (followers/reputation never computed
   client-side).

**FROM D to all:** journeys/validator ship against the frozen
surface only; until `state.fame` and the commands land, every M11
step reports honest PENDING with the owner named — never a
fabricated pass. The fame journeys never inject followers or force
growth: every audience figure is the engine's hash-derived draw
under the fixed seed, re-served through undo to prove
reproducibility.

## Planning self-check

- [x] Sources read: M11 kickoff (incl. tone/safety rules), the M11
  roadmap row, codex §M11 (via A §1's quote), A/B/C DRAFTs; owner
  file only; no code.
- [x] The kickoff's D journey list covered verbatim (grow an
  audience; a scandal and recovery; the specialist career from
  audition to break; $0 paths) plus deals/age rules,
  conservation/twin-seed/succession and the UI surface.
- [x] Codex exit checks each mapped to a named standing probe;
  tone/safety expressed as data checks + WARN review family.
- [ ] Runtime evidence: not applicable to a planning-only draft;
  required at implementation against the frozen contracts.
