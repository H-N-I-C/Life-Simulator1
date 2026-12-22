# M12 final consolidated review

**CHANGES REQUESTED — five findings. M12 is not approved.**

Reviewed the working tree after `codex-b3-rereview-r1.md`, A's Batch 4 report and arc seam, Claude's completion note, all 50 event definitions and six arc graphs, B's Batch 4 screenshots/UI, and D's current harness/evidence against the frozen contracts and binding rulings. Previously closed findings are not reopened.

## 1. P1 — All 50 royal events are unreachable in ordinary yearly play

**Owner: C / Claude; D for the integration regression.** `src/menus/rule_actions.py:6078`.

`m7_events_phase` constructs the production event engine with the new files, but its general sampler explicitly permits only prefixes through M11. It never permits `m12_roy_`. The other production v3 callers select homes/money, project outcomes, memory chains, trips or romance; none supplies a royal event route. The ordinary flavor sampler explicitly excludes schema-v3 events.

Independently traced the real `EventEngine.sample_v3` without changing its results during two public `age_up` commands, draining decisions through public `resolve_decision`. The first year selected a memory chain; the second reached the general M7–M11 prefix tuple and selected `m7_lic_theory_nerves`. Neither admitted royal content. The royal events can be selected by a manually restricted engine and resolved from an injected pending decision, which explains the passing content tests and rewritten J5, but that is not production reachability.

**Required:** wire the royal family into a production yearly route and demonstrate naturally served pending royal events through public age-up/resume. Preserve ordinary-life RNG behavior and the authored per-life cadence: simply adding the prefix to this two-year-cooldown pool would not itself enforce `once_per_lifetime`, which `sample_v3` does not independently consult. Cover follow-up availability, decline, reload and undo in the integrated route.

## 2. P2 — Exile does not honor the trusted occurrence across replay and return

**Owner: A + C / Claude.** `src/menus/rule_actions.py:7958`, `src/game/features/royalty/appliers.py:264`.

This answers the replay question in `claude-completion.md`: **an immediate same-occurrence replay errors, and a later replay can exile the person again.**

Repro: create a royal adult; offer the actual `m12_roy_court_rift` template through production instantiation; publicly resolve `refuse_to_retract`. For a non-sovereign, its trusted `d_1:royalty` occurrence has no entry in `royalty.occurrences`. Re-entering the registered royalty domain with that exact occurrence raises `RuleError: you are already living in exile`, because the gate checks current exile before any replay lookup. After the disclosed one-year age fixture and successful public `royal_request_return`, re-entering that **same** occurrence succeeds and sets `exiled=True` again.

The public resolve and return above are real commands; domain re-entry is an explicitly disclosed replay probe, not a claim that an ordinary duplicate HTTP request bypasses service request caching. A consumed decision/new request is rejected by the service, but that does not provide the promised applier-level occurrence contract. Sovereign exile records a crown-transition occurrence, not a complete replay-safe exile result.

**Required:** persist and validate the exile operation's person/kingdom/result under its trusted occurrence; recognize a matching completed operation before fresh-action gates, including after return and reload. Reject conflicting reuse before mutation. Verify both sovereign and non-sovereign exile, with no repeated transition, housing release or cooldown reset.

## 3. P2 — Relationship scenes invent a partner and ignore changes in relationship state

**Owner: C / Claude.** `src/game/content/events/m12_royalty_relationships.json:11` and its privacy follow-ups.

`commoner_privacy_terms`, `commoner_career_choice` and `divorce_pressure` require royal membership/adulthood, but no current partner, commoner partner or marriage. With a freshly created royal aged to adulthood and `player.partner is None`, production bindability/condition evaluation and `sample_v3` admit **all three**. Their text/outcomes then assert an existing partner, a shared career decision, or a difficult marriage. The privacy follow-ups check only person-lifetime flags, so they also survive breakup and can carry one partner's agreement into a different relationship.

This contradicts C's frozen relationship arc, which must respect actual relationship state. Nonmember fail-closed tests do not cover this.

**Required:** bind the relevant existing adult partner/union, check the scene's actual relationship/commoner/marriage requirements, and scope or invalidate the privacy commitment when that relationship changes. Exercise single, dating, married, divorced and replacement-partner states; preserve the free exit and stale-resolution refusal.

## 4. P2 — The frozen designated-heir event amendment is missing

**Owner: C / Claude.** `docs/collab/M12/03-contracts-C.md:13`, `src/game/content/events/m12_royalty_succession.json`.

The frozen reconciliation explicitly requires three designation/change/revoke templates within the ten succession/exits templates, plus fallback narrative, with player-submitted confirmation checked before mutation. The delivered ten contain only `weighing_an_heir` (an empty-designation scene that writes intention flags) and a designated-heir vigil alongside unrelated regency/exit scenes. None implements naming, changing or revoking a designation, and none provides the required stale-designee fallback scene. The registered royalty domain has no designation operation/confirmation path.

The existing public command and UI controls work; they do not fulfill the separately frozen event-content requirement. C's B3 report explicitly deferred the event confirmation plumbing to the later succession/exits content task; the completion report supplies no ruling removing it. **Required:** deliver the agreed three templates and fallback narrative using A's existing authority/applier and explicit confirmation, with free keep-current/default choices. Test minor/regency refusal, ineligible and stale targets, explicit-null revoke, and crown/private-will separation. Alternatively obtain an explicit scope ruling changing this frozen requirement before sign-off.

## 5. P2 — Final QA still contains false product failures and does not complete the exit journeys

**Owner: D / Claude.** `tests/browser/m12_journeys.py:1205`, `:1443`, `:1554`; `tools/validate_m12_royalty.py`.

Independently ran the complete current journey manifest at seed base 8101, with output isolated in `/tmp/m12-final-journeys`: **17 PASS / 4 FAIL / 1 PENDING**, exit 1. Two apparent engine failures have concrete harness causes:

- J6 checks `is_sovereign` on a raw `royalty.members` record. That is a derived field returned by `membership()`, not a persisted member field. The preceding check confirms the designated child actually holds `kingdom.sovereign_id`; the false assertion then prevents the second transition from being exercised.
- J7's disclosed `_fresh_royal` fixture replaces the holder and sets `regency=True` without resetting the previous adult reign's `regency_cleared_generation` or advancing the generation. Its failure record contains both `regency=True` and `regency_cleared_generation == office_generation == 1`. The production clear-once guard correctly declines to clear the same generation again. Establish a coherent accession fixture before testing adulthood.

J7 vacancy stops on an unrelated `m7_night_designated` pending whose free options all refuse; both J8 cases crash during age-up setup because the shared error formatter calls `.get` on a string error. These results do not establish a new M12 transition regression, but they also do not establish vacancy/$0-exit acceptance. The current M12 unit regressions for those engine behaviors pass.

**Required:** correct the authority read and accession fixture, preserve/report the underlying setup error bodies, diagnose the blocked setups, and complete current final journey evidence. Also reconcile the validator's obsolete catalogue/explicit-audience assumptions with the agreed production representation (details below). The runner launches Chromium, but the current M12 manifest never calls `open_page` or captures/hit-tests a page; do not present these HTTP steps as live viewport, keyboard or modal hit-testing coverage. Retain B's screenshots and add the missing live checks required by D's frozen final contract.

## Verification and evidence limits

- Independently ran **162 tests, all passed**: all four M12 engine modules, rules B1–B3, content 1–6, phase resume and public undo. This includes A's arc ownership/replay/type checks and dynasty consolidation cases. The initial narrower run also passed 90 tests.
- `node tests/web_v2_royalty_dom.mjs`: **80 checks passed**. Inspected the server-driven UI paths and all 20 Batch 4 PNGs at both widths: creator, duties, finances, succession/heir controls, regency, exit section and the live scrutiny modal. No additional UI authority or screenshot-layout finding. Screenshots alone do not establish live keyboard/hit-testing coverage.
- All **50** definitions load and pass the production event validator; family counts are **6/8/10/8/8/10**. All have free alternatives and no authored cash-credit effects. No real-family references or recognizably copied storyline found in the reviewed prose; this is a content review, not a provenance certification. Scrutiny delegates to M11. The passing forced-event tests substantiate free exits/appliers, not normal reachability (#1).
- D's content validator rerun exits **1**, reporting **17 PASS / 1 PENDING / 50 ERROR**: it still expects `titles.json` and requires explicit `audience.scope: public` absent from all 50 records. Production structural validation accepts the records. Reconcile the catalogue/audience contract and validator rather than treating this as 50 production-schema failures; regenerate the repository evidence, which still describes pre-content prerequisites.
- Full journey rerun: **17 PASS / 4 FAIL / 1 PENDING** at seed base 8101; diagnosed above. Existing checked-in per-seed reports are partial earlier batches; the latest checked-in `journeys.md` contains only the rewritten J5. It is not a complete current final sign-off. Review-run outputs remain in `/tmp/m12-final-journeys/` and `/tmp/m12-final-validator/`; the focused replay/reachability probe is `/tmp/m12_final_probe.py`.
- `git diff --check`: passed. No implementation edits or commits; this review report is the only repository file added by this review.
