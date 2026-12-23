# M14 UI facts — where the player sees other people (Kimi B)

Read-only groundwork for M14 (NPCs with independent lives). Facts only, with
file:line against the current tree; no proposals, no contract. Web UI only.

## 1. Surfaces that show another person today

**Relationships tab (shell route `people`)** — `web/static/v2/shell.js:26`.
Body is the M4 Social module (`web/static/features/social/social.js`):

- Group cards (Family / Friends / Classmates / Coworkers), frozen bucket
  order: `social.js:181-190`.
- Person chip fields (`social.js:80-124`): avatar (+`†` when dead), name,
  relation label (`role` for family, else group word + social kind, e.g.
  "Classmate · Friend": `social.js:70-78`), closeness bar + % (family rows
  fall back to `relationship`: `social.js:100-112`), then `social.memory`
  lines verbatim (`social.js:113-115`). The module header documents these as
  already `player_known`-filtered (`social.js:15`).
- Dead people: chip disabled, no bar, `†` (`social.js:84,101,117-122`).
- Click → person overlay via `hooks.navigate("person", {personId})`
  (`social.js:117-119`).
- Invites inbox on the same screen: host person chip + venue + 18+ badge
  (`social.js:192-256`); responses only through the pending-decision
  envelope (`social.js:218-252`).

**Person overlay** — shell host `v2-person-host`: `v2/shell.js:443-445`;
opened by `openPerson(pid)`: `v2/shell.js:515-555`; module
`web/static/v2/person.js`:

- Header title = social kind label, else `detail.role` /
  `detail.relationship` (`person.js:231-242`).
- Card: avatar, name (+`†`), subtitle from `subtitleFrom(detail)`
  (`person.js:258-264`): `Age N` plus observer-public descriptors, ONLY the
  keys `job`, `faith`, `city`; unknown fields are omitted, not faked
  (`person.js:163-172`).
- Stat bars from `detail.bars[]`: label + value% or the literal string
  "unknown" when `value` is not a number (`person.js:266-281`) — the
  established UI pattern for "player doesn't know this yet".
- Action grid: server-provided target-filtered specs only, 8 visible then a
  "More" overflow tile (`person.js:283-303`).
- M4 social block appended when `peopleById[id].social` exists: kind,
  "Relationship N%", bar, memory lines (`person.js:103-127,309-314`).
  Absent edge → no block, never faked (`person.js:309-311`).
- Edit (✎) opens the character editor for this exact id; hidden for the
  dead (`person.js:243-254`).

**Timeline / journal (Home)** — `web/static/game.js`:

- Each journal line lists other people involved as mini chips on their own
  row under the text: `game.js:706-716`; chip builder `linkedPersonChip`
  (`game.js:610-616`) = `miniPersonChip` (`web/static/common.js:145-160`:
  avatar + name + `†`) + click → person overlay.
- Legacy Family card (pre-M4 fallback, hidden once `state.social` exists):
  `game.js:938-948` — name + `†` + `· age` rows for Parents / Partner /
  Children / Siblings; same chips then get avatars (`game.js:953-963`).

**Event decision sheet** — `web/static/v2/event.js`:

- F6: header shows the avatar of the FIRST other person in the event
  (`event.js:105-113`); a people row of mini chips, each opening the person
  overlay (`event.js:132-149`). Outcome sheet lists affected person ids the
  same way (`event.js:304-307`).

**Family tree** (Legacy screen, route `familyTree`; also linked from
Relationships: `social.js:163-178`) —
`web/static/features/family_graph/family_tree.js`:

- Nodes: avatar (grayscale when deceased), name, `age N`, flag badges incl.
  frozen vocabulary `secret`, `ex`, `unknown_parent` (`family_tree.js:93-99,
  142-156`); LABELS map `family_tree.js:9-32`.
- Union/parentage link rows with names + status/role labels; secret edges
  render dashed (`family_tree.js:101-111,160-165`).
- Data comes from its own endpoint `/api/games/<id>/family-tree`
  (`family_tree.js:117`), not from the main state payload.

**Dating & weddings screens (route `m25`)** —
`web/static/features/relationship_policy/m25_screens.js` (chips built inline
from `{name, age, alive, appearance}` objects, not `peopleById`):

- Ask-out / propose rows: target chip + button with server reason
  (`m25_screens.js:172-200`).
- Courtships: chip + name + chemistry% + exclusivity (`:216-243`).
- Offers in flight: chip + direction text (`:245-…`).
- Active unions: partner chip + recognition label (`:340-360`); kids row of
  chips (`:572-578`); divorce flow.
- Reputation card "Standing (as I know it)": chip + "word is good/poor (N)"
  bar (`:635-690`).
- Facts/secrets card: subject chips + fact kind + "(learned by <source>)";
  empty state "Nothing yet — secrets surface as life unfolds and word gets
  around." (`:640-665` area) — the existing pattern for discovered-knowledge
  display with an explicit source label.

**Workplace / Occupation tab** — `web/static/features/careers/careers.js`
shows role, employer name, pay, performance bar, tenure (`careers.js:8,
150-158`) and openings with employer names (`:234-259`). Coworkers appear
only as a social group bucket ( Classmates/Coworkers chips above); the
careers module itself renders no person rows — an employer/coworker change
has no dedicated UI surface today.

**Clubs** — `web/static/features/social/clubs.js` (101 lines) renders club
membership only; no per-person detail beyond counts/labels.

**Header** — `v2/shell.js:95-145` shows only the player (name, age, year ·
job · country subtitle, cash, net worth, fame chip). No NPC face/feed
surface exists there; the subtitle is player-only.

## 2. Existing "news about a person" surfaces (no new UI needed for fit)

- `social.memory` lines on Relationship chips (`social.js:113-115`) and the
  person overlay social block (`person.js:123-125`) — one-line, dated-free,
  verbatim-from-server; established home for "what I've heard about them".
- Reputation "Standing (as I know it)" rows (`m25_screens.js:635-690`) —
  per-person, source-labelled.
- Facts/secrets card with "(learned by …)" (`m25_screens.js:~655`) — the
  knowledge-with-provenance pattern.
- Journal chips (`game.js:706-716`) — year-scoped, already tied to events.
- Timeline/event sheet people rows (`event.js:132-149`) — decision-scoped.
- Family tree flags (`family_tree.js:9-32`) — structural truth, already
  handles secret/ex/unknown vocabulary.

## 3. Established unknown/hidden patterns (reuse, don't reinvent)

- Bar value non-number → "unknown" string (`person.js:270-271`).
- Descriptors absent → omitted from subtitle (`person.js:163-172`).
- Social memory lines arrive pre-filtered (`player_known`) per
  `social.js:15`; UI renders verbatim, never filters itself.
- Dead: `†` suffix, disabled chip, no bars, no editor
  (`social.js:84-122`, `person.js:246-249,261`).
- Secret edges dashed in the tree (`family_tree.js:62`); editor access is
  not knowledge (edit ✎ is a debug/route affordance, `person.js:243-254`).

## 4. Screens that would have to HIDE not-yet-known NPC facts

- Person overlay subtitle/bars: any new NPC field (new job, new city) must
  arrive only when known, or as non-number/"unknown"
  (`person.js:163-172,266-281`) — the screen currently trusts everything
  the server sends.
- Relationship chips: closeness %, memory lines (`social.js:100-115`) —
  same trust; an NPC the player hasn't seen for years still renders
  current-looking values.
- Family tree: shows structural truth (unions, parentage) from its own
  endpoint — a secret NPC-to-NPC union would need the existing
  `secret`/flag vocabulary honored by the projection, not the UI.
- m25 courtship/union/offers rows (`m25_screens.js:216-360`) show other
  adults' relationship state to the player; NPC-NPC relationships must not
  leak here unless public/discovered.
- Reputation/facts cards already gate on knowledge (`m25_screens.js:635-690`).
- Event sheet chips (`event.js:132-149`) show whoever the server includes
  in `opts.people` — event-scoped, safe as long as payloads stay scoped.

Note: every surface except the family tree reads the main state payload /
`peopleById`; payload-level knowledge filtering (M14 acceptance check 3)
covers them all at once. The family tree endpoint is separate
(`family_tree.js:117`).
