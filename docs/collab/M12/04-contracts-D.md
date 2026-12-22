# M12 QA and journeys contract — FROZEN v1

Planner: Codex, 2026-12-19. Implementation owner: Kimi D. **FROZEN v1, 2026-12-19 — Stage 1 reconciliation complete.** **Approved amendment:** independently cover designate/change/revoke and designee-ineligible fallback, including crown-estate transfer. Read [kickoff](00-kickoff.md), [A](01-contracts-A.md), [B](02-contracts-B.md) and [C](03-contracts-C.md). D must not change production rules/data to make a journey pass or reproduce engine algorithms as a separate authority.

**Precedence:** user-approved kickoff → [Claude’s binding rulings](claude-stage1-rulings.md) → this reconciled contract. The pinned reconciliation below controls any older descriptive wording. [Freeze notes](freeze-notes.md) list the narrowly deferred decisions; they do not reopen Batch 1 identity interfaces.

## Pinned Stage 1 reconciliation

Reuse `tools/m3_journeys.py` JourneyCtx and `tools/cdp_client.py`; add the M11-style `read_env`, read-only `qa_env_call` and `strip_to_legacy_m12` hooks, removing only `env.royalty`. M12 runner overrides its own viewports to **390×844 and 320×568**, without changing shared harness defaults. Evidence: `journeys.{md,json}`, per-seed `journeys.seed{seed}.{md,json}`, and `m12-<journey>-<step>-{390,320}.png`. Use fixed bases 12101/12203/12309 and hash seeds 0/1/42 for determinism checks.

J1 must use the real creator origin over HTTP, not a scenario or hand-built royal state. All other journeys may use a bounded, disclosed `royal_born` fixture; no fixture supplies the completed transition/result under test. Preserve public-command and real event serve/resolve checks and drain every year before state sampling.

Keep default primogeniture order unchanged when designating: assert rich `effective_successor` and separate designation markers instead of moving the designee to the front of `succession_order`. Exclusions are projection diagnostics, never entries in that eligible-only id query. Assert one spec per eligible candidate, current designee omitted, conditional explicit-null revoke, exact descriptions/reasons, no projection candidate array, and inline confirmed/kingdom payloads. Include explicit event checkbox submission, null versus missing key, unknown/stale candidates, minor actor versus minor designee, and atomic crown/estate/private inheritance checks. Vacant-crown basis representation remains the narrowly deferred conflict in freeze notes; do not freeze an incompatible assertion before Claude answers it.

Concrete manifest names: `m12_j1_born_royal`, `j2_marrying_in`, `j3_duty_year`, `j4_finances`, `j5_scrutiny`, `j6_succession_two_transitions`, `j7_designate_heir`, `j8_designated_fallback`, `j9_edge_holders`, `j10_free_exits`, `j11_arcs_ui` (each with `m12_` prefix). J7/J8 implement the existing J6 designation subjourney as separate bounded journeys, not new scope. Tests read A's constants only after their policy freeze; do not treat A's proposed table as already approved.

## D1. Validator and fixtures

Proposed tools: `tools/validate_m12_royalty.py`, `tools/m12_journeys.py`, `tests/browser/m12_journeys.py`; evidence under `docs/collab/evidence/M12/`. Reuse existing public test and browser harnesses, with only narrowly documented fixture hooks. Draft path names become exact at freeze.

Validator checks production schemas/loaders first, then catalogue ids/references, valid ownership/age/cost bands, title exclusivity data, compatible estate references, min three fictional kingdoms and exact event inventory. Require at least 50 distinct templates with family minimums 6/8/10/8/8/10, meaningful branching and free alternatives. Validate six arc graphs for reachable predecessor flags, nontrivial later branches and a decline/expiry path; human review must check prose originality and substantive differences because counts/string matching alone cannot prove either. Real-family/brand matching can warn for review, never certify originality automatically.

Invalid fixtures pin malformed ids/references, absent free exits, minor adult-contract paths, invalid money/counter values, private/crown ownership leakage and cyclic/unknown arc prerequisites. A's exported constants remain authoritative; D does not tune approval/allowance odds independently. Missing prerequisites report PENDING(owner), not PASS; finished milestone sign-off permits no unresolved blocking PENDING.

## D2. Public-route journey matrix

| Journey | Required behavior and evidence |
| --- | --- |
| J1 born royal | Normal creator origin → bounded canonical family/title → reload; creator retry creates no duplicate relatives, titles or payouts. Ordinary origin/migration stays ordinary. |
| J2 marrying in | Real Activities encounter → actual People relationship → public marriage → consort, not sovereign; free decline/rejection/commoner relationship and divorce/widowhood retain proper birthright/history. Fixture may force encounter/compatibility, but production route must exist. |
| J3 duty year | Free duty/rest, paid or time-gated duty, stress/approval effects, exhaustion and yearly renewal; spec/serve/resolve/applier parity; refused stale choice leaves revision/state/ledger unchanged. |
| J4 finances | Annual allowance once across interruptions/reload/retry; no midyear second grant; crown estates cannot be sold, pledged, privately bequeathed/liquidated or counted as personal wealth; private M5/M10 debts/business inheritance unchanged. |
| J5 scrutiny | Force real royal event, start one M11 scandal, recover free without account/purchase, test three actual years after draining every year's decisions; no inherited audience or duplicate occurrence. |
| J6 succession | At least two office transitions through public death/continuation/abdication routes; crown successor differs from playable/will heir; stable order for biological/adopted/deceased branches and no duplicate office. |
| J6 designation subjourney | Free confirmed designate → change → revoke through public commands; choose a non-default grandchild/sibling, reload, then succession transfers crown/office/crown estates to the valid designee. Independently keep private will/playable heir unchanged. Repeat with the designee dead/renounced/exiled before death: project invalidity/reason and fall back to default primogeniture, or vacant crown if no eligible fallback. No payment, cadence cap, duplicate transfer or inherited designation on the new reign. |
| J7 edge holders | Minor sovereign/regency → age 18 once; renounced/exiled branch rules; no eligible claimant gives vacant crown; return never displaces incumbent. |
| J8 free exits | Adult abdication at $0, exile/free housing fallback, ordinary work/relationships/assets remain usable, no private property deletion or allowance after loss of entitlement; allowed return and typed refusal when ineligible. |
| J9 arcs/UI | Six persisted branching arcs, plus real-browser entry/duties/succession/finance/exit and pending-decision restoration at both phone widths. |

Fixtures may establish family shape/rare death/encounter availability or install a real EventEngine pending. They must never insert a completed transaction or directly assign the result under test. Record fixture versus organic transitions separately. Every journey uses actual GameService/HTTP commands, advertised specs and production event serving/resolution; direct applier tests supplement them.

Drain pending decisions **before** sampling end-of-year state. Bound every drain/age loop; a bound exceeded is FAIL with cursor/pending diagnostics, not a claim the content is absent. Free-option selection must avoid paid/skill-gated first choices and preserve the arc/scandal being measured. Use explicit decision/option ids, not brittle positional selectors. A harness exception is diagnosed separately and cannot establish a product defect or count as success.

Designation negative checks: missing confirmation, missing versus explicit-null person id, unknown/dead/unrelated candidate, marriage-only spouse, minor/regency actor, former sovereign after an office change, and stale candidate event/spec. Refusals leave title, assets, designation, private will, balances and revision unchanged. An independently eligible royal spouse is not rejected merely for also being married. A minor designee may inherit under regency, though a minor sovereign cannot make/revoke a designation. Cover selector/current validity/effective successor and confirmation at both phone widths, plus undo/reload/retry. Include this work inside the existing succession journey/validator task, keeping the three-item assignment limit.

## D3. Determinism, mobile evidence and release

For each released batch run its matching kickoff task only, up to three related items. Final QA batch is (1) arc/reachability audit, (2) deterministic regression runs, (3) evidence/sign-off. Do not assign all journeys/content/browser work as a single task.

Run deterministic behavior checks with at least three fixed simulation seeds and hash seeds 0/1/42 where order could affect results. Probe saved simulation/cosmetic RNG and ambient RNG. Capture an interrupted annual hook chain, fresh-service resume, exactly-once body/hooks, undo while pending, byte-identical redo and old-save migration. Include duplicate/stale HTTP requests and refused actions with unchanged balances, title holders and counters. Conservation covers every actual money movement through the existing ledger; office-use rights transfers alone produce no cash leg.

Browser at **390×844 and 320×568** uses real HTTP saves, keyboard/focus and hit-testing, not DOM presence alone. Check creator default/royal choice, People links, title order, duty confirmations, allowance/private/crown distinction, free exits and modal visibility over an open/history-restored royal panel. Report overflow, console/uncaught errors and screenshots with stable ids. A missing server label is a projection issue, not a request for B to invent text.

Each evidence row includes test/journey id, seed, command/event occurrence, expected/actual public behavior, fixture disclosure, PASS/FAIL/PENDING and file links. Finish with affected-system regressions for careers/romance, assets/businesses, legacy/succession, fame, phase resume, undo and browser navigation. Report unrelated baseline failures with reproducible evidence; do not silently erase them or block on an uninvestigated old summary.

Release requires all kickoff exit checks, no open blocking findings/undiagnosed harness errors, and Codex's combined implementation review. D's report is evidence for review, not authority to start another milestone. Stage 1 verification is complete; Batch 1 identity follows this freeze. Later batches require Claude release and resolution of their listed dependencies.
