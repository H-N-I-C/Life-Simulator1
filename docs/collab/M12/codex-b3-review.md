# M12 Batch 3 consolidated review

**CHANGES REQUESTED — two P2 findings.**

Reviewed the combined uncommitted succession/regency/exit implementation against the frozen contracts, Claude's rulings 1–15 and the user's designated-heir amendment. Read A/B/C's Batch 3 reports. Tests and independent public-route probes confirm the main transition behavior; the remaining findings concern idempotent vacancy handling and the new condition authority.

## 1. P2 — Owner A: reconciling an unchanged vacant crown manufactures new reign generations/history

Location: `src/game/features/royalty/transition.py:reconcile_crown`, lines 43–69 and transition append.

The death no-op guard handles a living incumbent, but not an already-vacant crown with no eligible claimant. With `outgoing_id is None` and `effective_successor.person_id is None`, the function still increments `office_generation` and appends another transition. It also ignores an already-used supplied occurrence key.

**Independent repro:** establish the bounded adult-sovereign/no-eligible-heir fixture and use public `royal_abdicate {kingdom_id: "aldenreach", confirmed: true}` to create a genuine vacant crown. At this point generation/history counts are **2/2**. Call the exported reconciliation seam twice with `cause="death", occurrence="repeat-empty"`, without changing any people or eligibility. Counts become **4/4**, although no additional holder died, no claimant became eligible and no accession occurred.

This violates the frozen idempotent lifecycle seam and once-only title-transition/history requirement. The repro is at the reconciliation boundary, not a claim that an ordinary duplicate abdication HTTP request bypasses the command guard.

**Required:** unchanged vacancy must be a no-op; recognize completed transition occurrences or otherwise enforce once-only reconciliation. Preserve legitimate explicit filling of a vacant crown when eligibility changes. Add vacant → reconcile twice, fresh-reload repeat and explicit-refill coverage, asserting generation/history/estate rights do not change on no-ops.

## 2. P2 — Owner C: a negative life-scope royal arc condition grants eligibility to non-royal lives

Location: `src/game/events.py:_v3_royal_leaf`, `royal_arc_flag` branch, lines 1651–1660.

The house-scope branch checks royalty membership, but the life-scope branch does not. For an ordinary nonmember it reads an empty flag map, defaults the missing flag to false and treats a requested `value: false` as satisfied. This contradicts the frozen absent-royalty-fails-closed rule and C's stated actor-scoped semantics. It is an actual leaf result, not the normal logical behavior of an outer `not` clause.

**Independent production repro:** create an ordinary seed-7 life with no royal origin/membership. Evaluate:

```json
{"all":[{"kind":"royal_arc_flag","flag":"palace_arc_seen","scope":"life","value":false}]}
```

The real `evaluate_v3_conditions` returns **true**. A validated inline `m12_roy_` event gated by exactly that condition is then **selected by production `EventEngine.sample_v3`** for the ordinary life. The existing absence test only checks the default true flag value, so it misses the negative-value case commonly used to start an arc.

**Required:** check the targeted person's royal membership before either flag scope; retain absent-flag-false semantics for legitimate royal members. Cover false-valued flags for ordinary and role-bound nonmembers, plus a positive royal-member sampling case. Content authors should not need an extra membership clause to repair a royalty leaf that promises to fail closed.

## Main paths verified

- **Designation on death and abdication:** current selector rechecks outgoing reign/target eligibility, then chooses valid designation, default primogeniture or ratified vacancy basis `none`. Independent public designation → abdication probes separately invalidated the target by death, renunciation and exile; all three fell back to the eldest eligible child with the correct reason.
- **Two transitions:** A's real-object tests pass designated K0 → B, then B → default A, with outgoing designation archived and office generation advancing once per actual transition. Crown estate records stay institutional and tied to the kingdom's current office, never private property.
- **Private will/continuation separation:** independently bought a real private home through public `buy_home`, wrote a private will naming a child, designated a sibling, then used public surrender confirmations and `continue_as`. The sibling held the crown; the player continued as the will's child, who received the private home. Both crown estates retained `office_held: true` and `owner_id: null` after fresh reload.
- **Regency:** minor succession, minor designation/abdication refusals, the once-only age-18 clear and at-most-one allowance pass. The marker is office-generation scoped, with no separate regent player.
- **Abdication/exile/return:** public confirmed abdication is free and personally permanent; children's rights remain. Exile/return tests preserve birthright, enforce the one-year cooldown and do not displace an incumbent or pay back allowance. Exits avoid paid `move_residence`, preserving ordinary employment and private assets; $0 tests pass. No voluntary self-exile command is registered or advertised.
- **Undo/reload:** the forced real-age-up NPC death test passes fresh reload, public undo and redo equality; existing undo and resumable-phase suites also pass.
- **UI:** 80 royalty DOM checks pass for exact payloads, server disabled reasons, confirmation/cancel, read-only exile state, transition labels and regency controls. No client succession/eligibility calculation found. B's Chromium evidence remains supplied evidence; this reviewer did not repeat its browser run.

## Nonblocking copy correction and deferred coverage

C still advertises a disabled return tile after permanent abdication with text **“Ask to return after exile or renunciation”**, while A correctly refuses a non-exiled abdicator. Align the copy/visibility with permanent abdication; do not weaken A's permanence rule. B already flagged this and renders both strings verbatim.

Narrative exile event templates and the additional royal domain-effect plumbing are explicitly deferred in C's report to the released succession/exits content task. Current exile tests establish exile via A's real applier; they prove the engine/return contract and absence of voluntary exile, **not authored event reachability or complete future serve/resolve coverage**. No missing narrative-content finding is added to this Batch 3 review. C's separately disclosed pre-existing `conditions.requires` issue was not expanded into an unrelated review here.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_succession tests.test_rules_royalty_b3 tests.test_game_m12_royalty tests.test_game_m12_yearly tests.test_game_phase_resume tests.test_game_v2_undo` — **62 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_game_m12_succession tests.test_rules_royalty_b3` — **22 tests passed**.
- `node tests/web_v2_royalty_dom.mjs` — **80 checks passed**.
- `/tmp/m12_b3_review_probe.py` — independent abdication revalidation, vacant reconciliation and nonmember arc sampling checks.
- `/tmp/m12_b3_private_inheritance_probe.py` — public private-home/will/designation/death/continuation separation.
- `git diff --check` — passed before report creation.

Fixtures establish family/office/age/cash or target ineligibility and supply a validated inline event template; no fixture supplies the transition or inheritance result under test. Only this report was added. No implementation edits or commits.
