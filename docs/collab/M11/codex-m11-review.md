# M11 review

Verdict: **changes requested** — seven findings, ranked and owner-tagged below.

Reviewed the 2026-11-22 working tree against kickoff rulings 1–11 and the frozen contracts, including A Amendments 1–3. Repros use fresh GameService saves, actual commands, and real catalogues unless explicitly identifying a state fixture.

## Findings

### 1. P1 — [Owner A; C catalogue integration] Music assignments are unknown to the common careers system; advertised resignation crashes

Locations: `src/game/features/fame/music.py:_assign`, `src/game/features/careers/core.py:651–663`, `:809`.

Music creates an M3 assignment with a role such as `bedroom_musician` and employer `music_track`, but neither exists in the catalogue returned by `careers_core.data()`. The ordinary work projection has no role/employer labels and no promotion path. More seriously, the advertised `careers_resign` action indexes the missing role and raises an unhandled `KeyError`. Creating a payroll-shaped record does not complete the promised common-careers integration.

**Repro:** adult with sufficient cash, `grades = None`; dispatch `join_music {role_id: "bedroom_musician"}`. Read `careers_view`: `role_label == None`, `employer_name == None`, and promotion reason is `no promotion path from your current role`. Occupation falls back to raw `bedroom_musician` / `music_track` ids. Dispatch its enabled `careers_resign {}`: **`KeyError: 'bedroom_musician'`** at the resignation journal line. The failed command rolls back; the separate Fame-screen `quit_music` action does not make the advertised Occupation action safe.

Integrate the specialist roles/employer with the common careers authorities and projections, and synchronize track state when ordinary career exit/replacement paths run. Verify the public resignation path, not just A's direct `quit_track` helper.

### 2. P1 — [Owner C; A promotion seam] The ready next music step has no reachable promotion flow

Locations: `src/menus/rule_actions.py:_FAME_SELF_ACTIONS`, `fame_specs`, the v3 fame-op resolver; `src/game/content/events/m11_fame.json:m11_mus_showcase`.

A exports `advance_track`, but no dispatched command or event resolver calls it. All join actions are disabled while on the track. The showcase pays a festival gig but does not advance the assignment. This leaves the principal specialist-career progression unreachable, despite the projection advertising a ready next step. A Amendment 1 explicitly says break events call the advancement seam.

**Repro:** adult joins `bedroom_musician`, then plays 13 `busk_corner` gigs through actual commands. The resulting skill/gig prerequisites make `state.fame.music.next_step` report **Open Mic Regular, `ready: true`, `missing: []`**. Every `join_music` spec remains disabled; there is no advancement spec. Dispatch `advance_track {}`: **`GameError: unknown action: 'advance_track'`**. Separately, with real skill/follower/gig prerequisites supplied as a fixture, resolving the showcase's `play_straight` option increments gigs from 50 to 51 but leaves the role `bedroom_musician`.

Wire the agreed break/advancement route into dispatch and the common career machinery, with advertised prerequisite parity. Quitting and rejoining a different role is not the promised progression event.

### 3. P2 — [Owner A; C command parity] The public minor-busking route bypasses the annual small-sums cap

Locations: `src/game/features/fame/music.py:171–214`, `src/game/features/fame/deals.py:busk`, `src/menus/rule_actions.py:cmd_play_gig`.

A has a $500 `BUSK_PER_YEAR_CAP` and a capped `busk` applier, but the shipped public busking action calls `play_gig` and `_minor_gig_leg` instead. That path has neither the cap nor a yearly budget check. Each distinct command gets a fresh payout key, so the new counter prevents ledger collisions while permitting unlimited busking income in the same minor year.

**Repro:** age 13, starting cash $1,000; issue 50 distinct `play_gig {gig_id: "busk_corner"}` commands without ageing. All succeed; age remains 13 and gigs played becomes 50. The observed fixture earns **$2,500**; even the catalogue's minimum $15 draw guarantees at least $750 over 50 commands, above the existing annual $500 limit. Further commands continue to pay.

Apply the same per-life/per-year small-sums authority to the public busking route and event-driven busking. Mirror exhaustion in specs and retain a free walk-away path.

### 4. P2 — [Owner A] Scandal duration measures command revisions instead of years

Locations: `src/game/features/fame/growth.py:62–68`, `src/game/features/fame/reputation.py:start_scandal`, `src/game/context.py:19`.

The fade clock subtracts numeric turn-id suffixes. Those ids are minted from `env.revision + 1`, not an elapsed-year counter. Posting, other actions, and pending resolutions increase the distance between consecutive years. Consequently the ratified three-year scandal duration depends on command volume and can expire early. Non-numeric turn suffixes also never age under this parser.

**Repro:** normal numeric turn ids (do not use a synthetic `t_probe`): adult opens Chatterbox; start a rumour through A's applier and save. Post four times each year, age through the actual service, and resolve pending choices. The recorded scandal starts at `t_000002`; it is active after age 25→26 but already **faded at age 27**, after only two yearly advances. `SCANDAL_FADE_YEARS` is 3. The probe uses no explicit scandal-recovery choice.

Store an owner-scoped age/year marker for the scandal and compare actual elapsed years. Add real-service duration checks with different numbers of intervening commands.

### 5. P2 — [Owner C; A eligibility query] Exhausted posting actions remain advertised as enabled

Location: `src/menus/rule_actions.py:7530–7539`.

Every post spec is emitted with `enabled: true` and no reason, regardless of the per-platform cadence counter. A correctly rejects a fifth post, so the UI repeatedly offers a choice that cannot succeed. This breaks C's explicit enabled/reason parity contract.

**Repro:** open Chatterbox and post `quiet_update` four times in the same year. Read `fame_specs`: that post's spec is still **enabled, reason null**. A fifth actual command refuses with **`you've posted enough this year — audiences need space`**. All post kinds for the exhausted platform remain enabled.

Use A's cadence authority for the advertised gate and restore the options when the year budget resets.

### 6. P2 — [Owner C; A gig eligibility query] Music event options advertise gigs the player cannot play

Locations: `src/game/content/events/m11_fame.json:m11_mus_showcase`, `src/game/events.py:EventEngine.instantiate3` / `_v3_fame_op`.

The event's conditions require followers/reputation but not the gig's instrument prerequisite. Instantiation stores a gig operation without using A's full eligibility check for the option. The displayed choice is enabled and fails only after selection, even though none of its prerequisites changed.

**Repro:** adult with a real Chatterbox account, set its followers to 1,000 and fame reputation to 60, leaving musicianship at its low baseline. Instantiate the eligible `m11_mus_showcase` with the actual EventEngine. `play_straight` is **enabled, reason null**. Resolve it immediately: **`RuleError: your playing isn't ready for that gig yet`** (festival requires skill 60). The free alternative remains usable, but the advertised opportunity is false. The open-mic event has the same missing skill-gate pattern.

Compute gig-option eligibility through the shared authority at serve time and recheck it on resolve. Keep free alternatives available when a paid/skill-gated opportunity is unavailable.

### 7. P2 — [Owner B] The music controls live on Fame, while the Occupation shortcut has no track controls

Locations: `web/static/features/fame/fame.js:305–365`, `web/static/features/careers/careers.js`, `web/static/game.js:FEATURE_MODULES`.

Kickoff ruling 8 requires Occupation to own the music career track; Fame should show its summary and a shortcut. Instead Fame renders all join/quit/manager/gig specs as action tiles. Occupation mounts the unchanged careers module, whose commands are only `careers_apply`, `careers_promote`, and `careers_resign`; it has no music-track control surface. The shortcut therefore takes the player away from the controls it promises.

**Repro:** open Fame on an adult life: join/gig actions appear in its track card. Click **Open Occupation**. There is no corresponding music progression/gig/manager section; after joining, the ordinary work card shows the incomplete assignment from finding 1. This placement persists even if its missing labels are fixed, because no music-spec renderer is mounted in Occupation.

Mount the track details and advertised actions in Occupation, and keep Fame's card to server-projected summary plus navigation, as frozen.

## Verification and limits

- **47 focused Python tests passed:** fame engine, fame commands/content, and free-exit suites. These do not exercise ordinary career resignation for a music role or a reachable break promotion.
- Fame DOM **38 checks passed**.
- Read-only M11 validator: **zero fatal findings, one PENDING** (`careers.json`: no specialist rows in the careers catalogue). Selftest **8/8**. This pending item corresponds to the real integration gap above.
- Independent real-service checks passed for the four-post dispatch cap, fame year undo/replay equality, and succession resetting the heir's accounts/reputation. The initial cadence-bypass suspicion was disproved: RuleContext creates a stable turn id, so commands do enforce four posts; finding 5 is confined to advertised parity.
- Reviewed the platform/event names and consequence-led tone; no additional blocking originality or harassment-how-to finding. The account UI displays its parental-safety flag, so generic minor posting journal text alone is not reported as a separate defect.
- Probe scripts: `/tmp/m11_review_probes.py`, `/tmp/m11_more_probes.py`, `/tmp/m11_scandal_probe.py`, `/tmp/m11_event_gate_probe.py`, `/tmp/m11_lifecycle_probe.py`. The first exploratory script includes a failed module import after its earlier repros; the dedicated scandal script tests the actual lifecycle successfully.
- The checked-in D summary still reports account/post/deal surfaces as pending from an older slice. Those surfaces now exist. This report uses the current implementation and independent probes; it does not overwrite D's ongoing journey evidence.

Only this review document was changed.
