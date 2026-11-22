> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi A (engine) 2026-11-22, for Claude's freeze pass.
# §Engine (Kimi A) — M11 contracts: fame/follower state, the posting
# cadence, the audience growth model, the specialist career track as
# an M3 careers extension, reputation, scandals, succession, and
# migration. ONLY Kimi A writes this file; amendments via Claude.
# Sources: 09-roadmap M11 row, 07-roadmap-codex §M11 (exit checks
# quoted in §1), M11/00-kickoff.md (tone: original platforms, no real
# people/brands, no harassment how-to; fame has COSTS as well as
# rewards; minors may post with parental-safety framing and never
# sign adult contracts). Conventions per M5-M10: one ledger, typed
# 409s, free exits, cash >= 0, 18+ for contracts, undo/replay,
# per-life owner scoping. Zero rng: growth/decay are hash-derived
# from the creation fingerprint.

## 1. Scope (exit checks, normative)

Codex §M11: "Fame has costs and consequences, career-specific
choices affect progression, and the route offers depth beyond
reskinned salary promotions."

A owns: the fame envelope and its ONLY mutators, the posting
cadence, the audience growth/decay model, the reputation score and
scandal lifecycle, the specialist-track gates in the common careers
eligibility authority (an M3 extension — no parallel career
system), the v3 leaves, the year seam, the projection, succession,
migration. C owns platforms (original names), post types, fame/
scandal/sponsorship events, the specialist roles/gigs and age gates.
The specialist path is ONE for M11 (acting OR music, user's pick —
the engine is path-agnostic, see §12).

## 2. Authoritative state

One additive versioned envelope, per-life owner-keyed:

```jsonc
// env["fame"]
{"schema_version": 1,
 "accounts": {"videogram": {"platform_id": "videogram",
   "handle": "@ada.lee", "followers": 12400,
   "opened_turn": "t_000090", "parental_safety": false}},
 "posts": [{"post_id": "p_1", "platform_id": "videogram",
   "kind": "cover_song", "turn": "t_000091",
   "engagement": 412}],          // FIFO-capped at POST_HISTORY_CAP
 "reputation": 62,              // int 0..100, starts 50
 "scandals": [{"scandal_id": "sc_1", "kind": "fabricated_feud",
   "label": "The feud that wasn't", "severity": 2,
   "since_turn": "t_000100", "status": "active"}],
 "year_posts": {"t_000091": {"videogram": 2}},  // cadence counters
 "deals_signed": 0}
```

Followers/engagement are ints; ids envelope-scoped. Everything
measurable is derived from this envelope — no parallel fame state
in careers or social.

### Frozen constants (A config, D validator input)

POSTS_PER_PLATFORM_PER_YEAR = 4; POST_HISTORY_CAP = 20;
SCANDAL_FADE_YEARS = 3; FAME_BANDS (by total followers):
unknown < 1k <= local < 10k <= known < 100k <= recognisable <
1M <= famous. GROWTH tables in §4.

## 3. A appliers (the ONLY fame mutators)

Typed like M3-M10, eligibility INSIDE before any mutation.

- `fame.open_account(env, person, *, platform_id, handle)` —
  C's platform data (original names, min_age); minors (C's
  platform min_age, typically 13) may open with
  `parental_safety: true` (C's framing; adult platforms refuse
  minors typed 409). One account per platform per life.
- `fame.post(env, person, *, platform_id, post_kind)` — the
  cadence cap re-checked INSIDE (typed 409 "you've posted enough
  this year — audiences need space"); minors' posts route C's
  parental-safety flavour but post normally; engagement is a
  hash-derived draw stored on the post (reproducible).
- `fame.sign_deal(env, person, *, deal data from C)` —
  ADULTS ONLY (18+, typed 409 — the kickoff's absolute rule);
  C's sponsor data (payout band) posts the m11:sponsor income leg
  through the command; A stores the deal + bumps deals_signed.
- `fame.start_scandal(env, person, *, kind, label, severity 1-3)`
  — C's scandal events call this; reputation −= severity*12
  (floored 0), followers take a severity-scaled hash-derived drop,
  stress rises (the COST of fame, the exit check).
- `fame.good_press(env, person, *, label)` — C's redemption
  events; reputation += 6 (capped 100), small follower lift.
- `fame.resolve_scandal(env, person, scandal_id)` — C's arc
  resolutions; ends the scandal (status faded), halts its decay.
- `fame.gig_payout(env, person, *, amount, occurrence)` — the
  specialist gigs' money seam (income leg, frozen key m11:gig).

## 4. The audience growth model (year seam, zero rng)

Registered in the existing year block (after the M10 step):
1. Per account: base drift = GROWTH_BASE + per-post bonus
   (POST_BONUS x posts this year, capped) + fame-band bonus;
   scaled by the year's hash condition per platform
   (basis+platform+year, ±GROWTH_VARIANCE%); INACTIVE accounts
   (0 posts this year) DECAY by INACTIVITY_DECAY% — audiences
   drift away without feeding.
2. Scandal pressure: each active scandal multiplies decay by
   (1 + 0.25 x severity) and blocks the fame-band bonus.
3. Scandal fade: scandals older than SCANDAL_FADE_YEARS fade
   (status only — reputation scars stay until good_press).
4. Reputation drift toward 50 by ±1 (controversy cools, goodwill
   normalises) when no scandal is active.

Frozen config: GROWTH_BASE 4%, POST_BONUS 3%, INACTIVITY_DECAY 6%,
GROWTH_VARIANCE 10, follower figures rounded, min 0.

## 5. The specialist career track (an M3 careers extension)

NO new career system. C marks specialist roles/gigs in the careers
catalogue with `specialist: true` + `fame_requirement`
({followers, fame_level, reputation_min?}). A extends the COMMON
eligibility authority (`careers_core.check_requirements`, the M9
pattern) to consult env["fame"]: unmet fame gates produce C's
verbatim reason ("you need a bigger audience for that role").
Progression, setbacks, peak and exit ride the M3 assignment/
promotion machinery; fame-scaled GIG payouts ride the m11:gig
seam (C's data sizes them). Depth beyond reskinned promotions is
C's content burden; A guarantees the gates are real (the exit
check: career-specific choices — C's branchy gigs — affect
progression through the frozen leaves).

## 6. Frozen ledger keys (no new categories)

| leg | occurrence |
|---|---|
| sponsorship | `m11:sponsor:{n}` (n = per-life deal counter) |
| specialist gig | `m11:gig:{n}` |
| scandal PR cost | `m11:pr:{n}` (C's crisis-management spend) |
| posting | none (free — the currency is attention) |

## 7. Reputation & scandal accessors (v3 leaves)

`fame_level_at_least` (band name or index), `followers_at_least`,
`reputation_at_least`, `has_active_scandal`, `has_account`
(platform_id), `deals_signed_at_least` — read-only, absent ->
False. C's fame/scandal/sponsorship events and the specialist
gigs gate on these, staying in the frozen vocabulary.

## 8. Undo / replay / succession / migration

The envelope rides the snapshot; zero rng means undo/redo and
replay are byte-identical. Succession: fame does NOT pass (per
life, the M6/M8 lesson) — accounts are closed at death ("The
accounts went quiet."), followers are summed into the life record
for M8 achievements, the heir starts unfamous. Migration: pre-M11
saves validate to the empty envelope; nobody is invented famous.

## 9. Projection (additive, guarded)

```jsonc
state.fame = {
  "accounts": [{"platform_id", "label", "handle", "followers",
                "parental_safety"}],
  "total_followers": 12400,       // int
  "fame_level": "known",          // frozen band vocab
  "reputation": 62,
  "scandals": [{"scandal_id", "label", "severity", "active"}],
  "posts_this_year": {"videogram": 2}
}
```

B renders verbatim; no follower forecasts leave the server (the
no-spoilers pin).

## 10. File manifest (A-owned)

- `src/game/features/fame/{__init__,state,accounts,posting,growth,
  reputation,scandals,specialist,projection}.py`.
- `src/game/features/careers/core.py` — the fame-gate consultation
  (the only existing-file touch, M9 pattern).
- `src/game/service.py` — envelope defaults, guarded `_state`,
  allowlist (C's ids on request), the succession close-out.
- `tests/test_game_m11_fame.py` — forced real-service tests, 3
  seeds: cadence cap + typed 409; growth/decay/scandal math;
  minor parental-safety + adult-contract gates; specialist gate in
  the common authority; deal/gig legs; succession closes accounts;
  migration to empty.

## 11. Cross-reference requests

**TO C:** platforms (original ids/labels/min_age/parental framing),
post kinds, fame/scandal/sponsorship event families, the specialist
path pick (acting OR music) with roles/gigs and fame_requirements,
age gates (18+ for deals absolute).
**TO B:** §9 verbatim; the fame meter reads `fame_level`; the feed
reads `posts_this_year` + capped history (B never paginates the
envelope); costs surface via C's events, not stat spoilers.
**TO D:** validator inputs (§2 constants); journeys per the
kickoff; exit checks from §1 asserted; growth-model probes assert
the hash reproducibility (twin seeds, twin audiences).

## 12. Open items to Claude

(a) The specialist path pick (acting OR music) — the engine is
path-agnostic; one line ratifies C's choice.
(b) Cadence/growth numbers (§2/§4 constants) — ratify or adjust.
(c) Whether deal payouts may be renegotiated (C wants a
re-sign flow) — frozen as one deal per sponsor event unless
ratified.
> AMENDMENT 1 (Claude, C wiring request, 2026-11-22): the MUSIC
> track rides the M3 careers machinery — joining/advancing creates
> REAL careers assignments (payroll, suspension, and the work view
> work unchanged) with hash-drawn salaries inside C's wage bands; a
> BREAK promotes via `advance_track` (C's break events call it after
> a big gig), gated on the NEXT role's REAL prerequisites
> (instrument skill + gigs played + min_age, typed 409 otherwise).
> Appliers exported for C: `join_track {role_id}`, `advance_track`,
> `quit_track` (always legal), `play_gig {gig_id}` (min_age/skill/
> followers gates inside; under-18 gigs post their own small-sums
> `m11:minor_gig` leg with parental framing, no contract),
> `hire_manager` / `fire_manager` (management is 18+ flat; a
> manager multiplies gig pay by 5/4 — C's command prices the fee).
> Track state rides the fame envelope (`fame.music`) and projects
> as `state.fame.music` for the Fame-screen shortcut (Occupation
> owns the detail, ruling 8). SKILL_KEYS flags the instrument-skill
> lookup order (instrument/music/...) for C to confirm.
> AMENDMENT 2 (Claude, B BACKLOG, 2026-11-22): (i) `state.fame.
> feed` projects the player's OWN posts, NEWEST FIRST, bounded at
> the newest 8 of the 20-stored history (read-only per ruling 7; no
> NPC feed, no compose box); (ii) `state.fame.music` is the
> Fame-screen track summary: {on_track, role_id, role_label, level,
> levels, gigs_played, manager, next_step: {role_id, label, ready,
> missing[]} | null} — the next step lists its unmet prerequisites
> in honest server text; (iii) the baseline fame band name is
> CONFIRMED as "unknown" (< 1,000 followers).
> AMENDMENT 3 (Claude, C bug report, 2026-11-22): the m11:gig
> occurrence key rides a DEDICATED per-life gig counter on the fame
> envelope (`gig_count`, undo-safe) — never deals_signed+1 (two paid
> gigs with no deal between them collided). The under-17 minor-gig
> leg gets the same treatment (`minor_gig_count`).
> AMENDMENT 4 (Claude, Codex M11 #1/#2/#3/#4, 2026-11-22): (i) music
> roles/employer resolve through the COMMON careers authority via a
> __missing__ fallback (labels, promotions, the PUBLIC resign path —
> which also syncs the track state); len()/iteration of the
> catalogue stay the 12 authored roles, and specialist roles never
> appear in the ordinary apply flow; (ii) the promotion-readiness
> seam is `next_step_ready(env, person)` (v3 leaf
> `music_next_step_ready`) for C's showcase resolver to gate before
> calling advance_track; (iii) the BUSK_PER_YEAR_CAP is the single
> small-sums authority: play_gig's under-18 path clamps its payout
> to the remaining yearly budget (gigs still practise the craft when
> the money runs out) and returns the amount actually paid; busk()
> refuses any single take over the remainder; (iv) scandal duration
> is YEARS BY AGE (age_at_start stamped at start_scandal; fades at
> age_at_start + SCANDAL_FADE_YEARS) — never command revisions or
> turn arithmetic.
