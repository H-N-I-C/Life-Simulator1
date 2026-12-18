# Kimi A — M11 fix round 1 (Codex #1, #3, #4 + `advance_track` seam)

Scope: Codex M11 review findings #1, #3 and #4, plus confirming the
`advance_track` seam for Kimi C's #2. No commit. Edited only A-owned
files (`src/game/**`, `tests/test_game_m11_fame.py`), A's status row
and this report. C's `src/menus/rule_actions.py` was left untouched.

## #1 — Music roles/employer in common careers + public resign sync

Root causes found beyond the partial `__missing__` draft:
- The draft cached `music_track` into `EMPLOYERS` inside `__missing__`.
  Once cached, `employers.items()` yielded `music_track` while the
  module-level `_BY_EMPLOYER` map did not — `openings_view` raised
  `KeyError: 'music_track'`, which the guarded `_careers_view` swallowed,
  returning `assignment: None`. It also leaked 4 specialist pairs into
  `careers_apply` (22 choices instead of the 18 authored pairs).
- `dict.get()` bypasses `__missing__`, so `careers_view` / `action_specs`
  still returned `role_label: None`, `employer_name: None` and
  `promotion_reason: "no promotion path from your current role"`.
- The synthetic music role row had zero promote gates, letting
  `careers_promote` skip the instrument/gig prerequisites without
  updating `fame.music.role_id`.

Changes (`src/game/features/careers/core.py`, `fame/music.py`,
`places/residence.py`, `service.py`):
- `_RolesLookup` / `_EmployersLookup` resolve music rows on demand
  without mutating the mapping; wrapping now happens once in
  `load_data()`. `len()`/iteration stay 12 roles / 6 employers / 18
  apply pairs; `roles["bedroom_musician"]` and `employers["music_track"]`
  resolve labels and `promotions_to`. `_row_or_none()` replaces the
  `.get()` lookups in `careers_view`, `action_specs` and
  `practiced_skill` (music roles now declare `practices_skill:
  "instrument"`).
- `careers_promote` and its advertised spec share
  `music.next_step_ready` (`MUSIC_PROMOTE_REASON`); `resolve_offer`
  syncs `fame.music.role_id` if a music promotion offer is accepted.
- New `_sync_music_exit` -> `music.clear_track_role` runs on public
  `careers_resign`, `dismiss` (including `quit_job`/retirement
  reconciliation) and moving residence (`places/residence.py`).
  `quit_track` only closes a music assignment; the superseded
  try/except `quit_track` workaround in `service.py` was removed.

## #3 — $500/yr small-sums cap on public + event busking; spec query

- `deals.cap_small_sums` and `deals.busk` now share the read-only
  `deals.small_sums_remaining(env)` authority (`BUSK_PER_YEAR_CAP =
  500` per year key). Under-18 `play_gig` clamps to the remainder and
  returns the amount actually paid; exhausted gigs practise the craft
  (`gigs_played` still increments) without posting $0 ledger rows.
- New read-only `music.gig_eligibility(env, person, gig_id)` returns
  `(ok, reason)` with the same min_age/skill/gigs/followers gates as
  `play_gig`, plus `(False, "you've busked enough small change this
  year — next year brings a fresh cap")` when a minor's cap is spent.
  Both helpers are exported from `src/game/features/fame/__init__.py`.

## #4 — Scandal duration in game years

- `growth.annual_hook` already used `age_at_start + SCANDAL_FADE_YEARS`;
  removed the dead turn-suffix `_age()` helper and pinned the exact
  Codex repro (numeric service-minted turn ids, 4 posts + pending
  resolves per year): the scandal is still active after 2 yearly
  advances despite the turn counter jumping >3, and fades only after
  the 3rd birthday.

## #2 — `advance_track` seam for C

`music.advance_track(env, person)` and `music.next_step_ready(env,
person)` are exported and callable; C's landed `cmd_advance_track` +
showcase break route promote the real M3 assignment (`bedroom_musician`
-> `open_mic_regular`).

## Tests & verification

Strengthened/added real-`GameService.command` repros in
`tests/test_game_m11_fame.py` (`CodexM11Case`, seeds 7/4242/90210):
- `test_music_roles_in_the_common_careers_authority`: real `join_music`
  -> `careers_view` labels/promotion path, 18 non-specialist apply
  choices, typed-409 `careers_promote` bypass attempt, public
  `careers_resign` (no crash, real journal label, `on_track: false`,
  history label) and rejoin.
- `test_music_assignment_dismissed_by_quit_job_syncs_track`: public
  `quit_job` -> reconciled dismissal -> track cleared -> rejoin.
- `test_minor_gig_money_shares_the_busking_cap`: 50 real `play_gig`
  commands at age 13 from $1,000 land on **exactly $1,500** ($500 cap),
  unique `m11:minor_gig:` keys, 50 gigs counted, `small_sums_remaining
  == 0` and `gig_eligibility` reporting exhaustion.
- `test_event_busking_clamps_to_remaining_cap_and_keeps_walk_away`:
  real `EventEngine` `m11_mus_busking_day` with a $10 remainder pays
  $10 (min draw is $15) and keeps `walk_past` enabled and free.
- `test_scandal_duration_is_years_not_commands`: real 4-post +
  `age_up` years with numeric turn ids; active at 2 advances, faded
  at 3.

Negative check: restoring the HEAD versions of the 7 changed A-owned
files made 4 of the 5 regression tests fail (`TypeError: 'NoneType'
object is not subscriptable` on the blanked careers view, plus the
resign/cap failures); the scandal age-fade test already passed on
HEAD because that part of Amendment 4 had landed in the partial draft.

Checks run (`.venv/bin/python`, `TMPDIR=~/.lifesim-tmp`):
- PASS `tests/test_game_m11_fame.py tests/test_careers.py
  tests/test_rules_fame_actions.py` — 52 passed under
  `PYTHONHASHSEED=0`, `1` and `42`.
- PASS `py_compile` on all edited Python files; PASS `git diff --check`.
- Surrounding `test_game_m7_places.py`, `test_game_m9_justice.py`,
  `test_skills.py`, `test_game_m3_integration.py`: 118 passed, 3 failed
  — all 3 reproduced on pristine HEAD: two M3 pending-drain helpers
  pick the first enabled option and hit C's serve-time-ungated
  `m11_mus_open_mic` gig (Codex #6), and one asserts the 4-skill default
  set without C's new `instrument` default skill.
- Browser journey: PENDING (UI is B's lane; B's M11 FIX R1 verified the
  Occupation music surface in a real browser. The backend
  `command -> rules -> adapter -> save -> get_state` route is covered
  end-to-end above).

## Requests routed

- **To C:** consume `fame.gig_eligibility(env, person, gig_id)` and
  `fame.small_sums_remaining(env)` in `fame_specs` / `_music_gate` and
  the v3 event-option gate so busking tiles and `m11_mus_open_mic` /
  `m11_mus_showcase` options mirror exhaustion and skill gates at serve
  time (closes the UI half of #3 and #6). The two M3 drain helpers can
  also pick the free last option, as in our updated scandal test.
- **To Claude:** Codex re-review of #1/#3/#4 once C wires the query.

## Self-check (00-SELF-CHECK.md)

- [x] Tests use REAL objects (Player/Child/GameService) for behaviour; mocks only at true boundaries (I/O, clock).
- [x] Each fix has a test that FAILS without the fix (verified by restoring HEAD copies of the changed A files: 4/5 failed; the 5th pins the already-landed age-fade half of #4 against the exact numeric-turn repro).
- [x] Randomness: every draw uses the passed-in or seeded RNG, never global `random`; results are reproducible from the seed; there's no set/dict iteration before RNG use. (Gig/salary draws stay hash-derived; `advance_track` consumes no RNG.)
- [x] Inputs are validated: invalid IDs, options, ranges, types and missing fields give typed errors, never a raw KeyError/ValueError/500. (`careers_resign` KeyError eliminated; `busk` rejects bools/non-positive amounts; unknown gig ids return `(False, reason)` in the read-only probe and `ValueError` in dispatch.)
- [x] Money: every movement is posted exactly once through the ledger, with a unique key; the journal shows the ACTUAL before/after deltas (after caps and clamps). (Under-18 earnings sum to exactly $500 over 50 commands; no $0 legs; walk-away posts nothing.)
- [x] Identity: people are referenced by person_id only, never by name, seed, index or id().
- [x] Save/load: new fields survive a pickle round-trip and old saves load (migration or default). (`busked_this_year` defaults via `setdefault`; exercised across 50 real save/reload command cycles.)
- [x] Shown costs and eligibility match what is actually applied; you can't pay for something you can't afford. (`careers_promote` spec shares `next_step_ready` with dispatch; `gig_eligibility` gives C the single serve-time gate.)
- [x] Age/state gates: the action is impossible when ineligible, server-side, not just hidden in the UI.
- [x] No soft-locks: every decision keeps at least one always-available option (decline/do-nothing/free); a $0 life can always make a legal move (validator check + $0 test over every template). (`careers_resign`, `quit_music`, `quit_job`, and the busking event's `walk_past` remain free; practice continues at $0.)
- [x] Only files and functions I own (00-TEAM.md) were edited; shared files were re-read before editing.
- [x] No probability or balance changes beyond the agreed bug fixes.
- [x] Focused tests pass; flaky-prone tests were run under 3 PYTHONHASHSEED values.
- [ ] UI (B): keyboard works, focus is kept, phone width has no overflow, every person shown has an avatar, contrast is ≥ 4.5:1. (N/A — A backend only; B verified the Occupation surface.)
- [x] Regression tests FORCE the rare path (seeded or injected trigger, e.g. force the auto event), never rely on a random roll happening to fire. After bulk or string-replacement edits, grep that earlier fixes are still in place.
