> **FROZEN v1 (Claude, 2026-11-22).** Rulings in 00-kickoff.md take precedence. Amend only via Claude.

> DRAFT v1 by Kimi B (UI) 2026-11-22, for Claude's freeze pass.
# §UI (Kimi B) — M11 contracts: where fame lives in the v2 shell.
# ONLY Kimi B writes this file; amendments via Claude.
# Sources: 09-roadmap M11 row, 07-roadmap-codex §M11, M11/00-kickoff.md
# (UI: where social media/fame lives; feed of own posts; fame meter;
# career track screens; tone/safety pins: original platforms only, no
# harassment how-to, fame has costs, minors post with parental-safety
# framing and never sign adult contracts), and the M8/M9/M10 surface
# conventions this mirrors (⋯ full screen + section cards, no new tab).

## 1. Scope & surfaces

B owns: the UI modules, the v2 shell wiring (section cards, ⋯ menu
entry, full screen), the adapter pass-through, the DOM suites, the
browser screenshots. B does NO client-side math: no follower-growth
forecast, no fame-point computation, no income estimate — A's
projection is the single authority, rendered verbatim (the M9/M10
lesson).

M11 UI = TWO surfaces, no new tab (the M8-M10 pattern):

1. **A fame meter in the shell header** — ONE compact chip beside the
   net-worth line, rendered ONLY when `state.fame` exists AND the
   player has any audience at all (`followers_total > 0` or
   `fame_band != "unknown"`): e.g. a small "★ 12k" with the fame band
   word on title/aria. A never-famous life (and every pre-M11 save)
   shows nothing — no dead chip. The chip opens the Fame screen.
   (The exact chip form is freeze-question (a) — alternatives: band
   word only, or nothing in the header and the meter only on the
   screen.)
2. **The Fame full screen from the ⋯ header menu** (M8 Legacy / M9
   Justice / M10 Business pattern, mirrored exactly:
   `#v2FameOverlay`, z105, Back support, history/anchor via `v2Push`,
   hidden until `state.fame`, opened via `openV2Panel("fame", anchor)`
   / `shellHooks.openFame`). Contents:
   - **You** card: the fame meter proper — band word + follower count
     + the projected meter value verbatim (A's int/percent; B renders
     it as a neutral bar, one colour, no red — red is for warnings),
     plus the projected platform rows: platform label + handle +
     followers, all verbatim.
   - **Your feed** card: the player's own posts, newest first, ONE
     line each — the post text (C's content, verbatim), the platform
     tag, the projected engagement figures verbatim (likes/comments
     counts as A projects them), and the post's age ("2y ago" style is
     derived only from a projected timestamp/turn; if A projects no
     time reference the line carries no age — never invented). This is
     a history of what happened, not an editable social app: no
     composing, no liking others, no threads (freeze-question (b)).
   - **Post** flow: C's advertised `post_content` specs as tiles
     (M5-dialect confirm panel; the post text/caption choice, if C
     advertises one, renders as advertised choice inputs; typed 409s
     verbatim). The whole flow hides when C advertises nothing (M9
     ruling 7 pattern) — minors see only what C's parental-safety
     gating advertises, never adult-contract tiles.
   - **The career track** card: the specialist career (C's content
     picks acting OR music) rendered as an M3-careers extension — B
     does NOT rebuild a career screen; the Occupation tab owns the
     career surface. On the Fame screen this card is a SUMMARY +
     shortcut: current track status verbatim from the projection
     (role/track label, level, next-gig line when projected) with a
     tile jumping to the Occupation tab. Auditions/gigs themselves
     stay in C's advertised career actions surfaced by the existing
     careers module (freeze-question (c): whether the careers module
     needs a small B-side extension to render track-specific rows, or
     C's generic spec dialect already covers it — B will know once C's
     section lands).
   - **The costs of fame** card: A's projected consequence/scandal
     lines verbatim (the M9 consequences pattern: `consequences[]` or
     equivalent, each `line` rendered as a neutral consequence row —
     privacy loss, stress, stalker-ish flavour from C's content,
     consequence-led, no glamour, no harassment how-to). Absent → the
     card hides.
   - **Reputation** row (only when projected): A's reputation value
     verbatim (band word + figure), never a client-derived score.

## 2. Pins (normative)

- **Tone/safety (kickoff):** original platform names only (C's
  content); no real brands/people anywhere; fame rendered with costs
  as well as rewards (the costs card is never hidden while a scandal
  consequence is active); minors: only C's parental-safety-gated
  specs render, adult contracts never appear client-side; no
  harassment how-to — consequence text is C's, rendered verbatim.
- **No client math:** followers, growth, fame points, meter fill,
  income — all projected fields. The meter bar's fill percentage IS
  A's projected value, not a computed share (unless A projects a
  pct explicitly).
- **One ledger, verbatim money:** fame income/expenses render as
  projected figures or typed server messages, shared money formatter.
- **Free exits visible:** leave platform / decline gig / reject
  contract flows always show their confirm and typed refusal; nothing
  traps the player.
- **Hidden until live:** no `state.fame` → no chip, no ⋯ entry, no
  screen (guarded mounts, exactly M5-M10).
- **Reload survival:** projection-only rendering; a reload shows the
  identical screen (M9 pattern, by construction).
- **No new tab:** two surfaces only (header chip + ⋯ screen).
- **Honest absence:** no posts → the feed card shows one honest line
  ("Nothing posted yet.") not an empty list; no audience → the meter
  card shows the projected pre-fame state verbatim.

## 3. Commands & payloads (what B sends; C owns spec wiring)

| flow | command | payload |
|---|---|---|
| post | `post_content` (id per C) | `platform_id`, plus C's advertised choice/input ids |
| platform join/leave | `join_platform` / `leave_platform` (ids per C) | `platform_id` |
| career track | C's advertised track actions (audition/gig/sign) | per C's inline ids |
| scandal response | C's advertised response specs | per C's inline ids |

Payloads via `assetPayloadOf`-style adapter entries for M11
(`platform_id`, `post_id`, `track_id` or whatever C's specs carry —
B keys off C's landed inline ids exactly, the M10 lesson: render from
advertised specs, never invented ids).

## 4. Adapter

`web/static/adapter.js`: `fame` pass-through (guarded, absent →
undefined); payload builders for C's inline ids. No transformation
beyond pass-through.

## 5. File manifest (B-owned)

- `web/static/features/fame/{fame.js,status.js,fame.css}` — the
  module: `mountFameChip` (header meter, mounted by shell.js) +
  `mountFame` (full screen) + pure helpers in status.js (no common.js
  dep, the M9 pattern: `fameIsRelevant`, `fameBandLine`).
- `web/static/game.html` — `#v2FameOverlay` host + css link (the
  header chip host is created by shell.js, the M10 net-worth pattern).
- `web/static/game.js` — panel dispatch (`openV2Panel("fame", …)`),
  FEATURE-modules registration if a section card lands on a tab,
  pending-pause coverage, refresh-update while open.
- `web/static/v2/shell.js` — header fame chip + ⋯ "Fame" entry,
  hidden until `state.fame`.
- `web/static/v2/theme.css` — `.v2fm-overlay` host (z105, mirrors
  `.v2bz-overlay`).
- `tests/web_v2_fame_dom.mjs` — DOM suite (≥30 checks): adapter
  pass-through, relevance, chip show/hide, verbatim meter/band/
  platform rows, feed lines verbatim + honest empty, post flow +
  typed refusal + whole-flow hide when C advertises nothing, costs
  lines verbatim, unmount.
- Browser screenshots 390/320 (real engine once A lands; injected
  projection harness until then).

## 6. Cross-reference requests

**TO A:** the projection shape, confirmed verbatim — draft assumes
`state.fame = {band, meter, followers_total, platforms: [{platform_id,
label, handle, followers}], posts: [{post_id, text, platform_id,
likes, comments, turn|age_ref}], track: {label, level, line}|null,
reputation: {band, value}|null, consequences: [{line}]}`; which of
these are per-platform vs aggregated; whether the meter value is an
int 0-100; how much post history is projected (cap?); whether
followers are per-life or cross-life.
**TO C:** the advertised specs for post/join/leave/track/scandal-
response (M5 dialect, typed 409s, choice inputs for post content);
platform catalogue labels + handles; the specialist-career roles/gigs
and how they extend the M3 careers dialect; age gates (minors post
with parental-safety framing; adult contracts 18+); tone copy for
the costs card; original platform names.
**TO D:** journeys through the UI: grow an audience (post →
followers rise verbatim); a scandal projected → costs card → C's
recovery spec; the specialist career audition → break (via the
Occupation surface); $0 paths (typed 409s verbatim); the chip/⋯
entry hidden pre-M11 and for a never-famous life.

## 7. Open items to Claude (freeze questions)

(a) **Header chip vs no chrome:** my draft puts one compact fame chip
in the header (beside net worth). Alternative: no header chrome, the
fame meter lives only on the Fame screen. (The shell header is
already name + cash + net worth + Age; a chip is the BitLife idiom
but it is one more chrome element.)
(b) **Own-feed scope:** the feed card is a read-only history of the
player's own posts (no composing UI beyond C's post specs, no other
people's posts). Confirm — a real "feed" of NPC posts would need A to
project NPC content and is out of my draft.
(c) **Career track surface:** the specialist career stays on the
Occupation tab (M3 owns careers); the Fame screen carries a summary +
shortcut card. If C's track actions need richer rows than the generic
careers module renders, B extends the careers module — flag at C's
freeze.
(d) **Minors:** the under-18 posting flow is C's parental-safety
gating; B renders advertised specs only. Confirm no extra client-side
framing is wanted (e.g. a "with your parents' permission" line) or
whether that line is C's content job.

## 8. Non-goals

No client follower/growth simulation, no fame-score computation, no
editable social-app UI (compose box/threads/liking others), no NPC
feed, no real platforms/brands/people, no harassment how-to, no new
tab, no duplication of the M3 careers surface (summary + shortcut
only), no editing of others' files beyond the listed mount points.
