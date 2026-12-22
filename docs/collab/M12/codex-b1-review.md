# M12 Batch 1 consolidated review

**CHANGES REQUESTED — three numbered findings, all Owner A.**

Reviewed the combined uncommitted Batch 1 implementation, including A's Follow-up, against FROZEN v1 contracts 01–04 and Claude's Stage 1 rulings **1–15**. B's initial bridge evidence and C's original skipped-seam notes predate A's exported follow-up seams; this review uses the current live engine/specs. This is one combined review, not separate owner sign-offs.

## 1. P1 — Owner A: children added to a royal family never acquire royal birthright

Locations: `src/game/service.py:_reconcile_royalty_lifecycle`, `src/game/features/royalty/lifecycle.py:reconcile_household_memberships/reconcile_membership`, `authority.py:_crown_block_reason`.

The lifecycle adds canonical child parentage but only reconciles marital membership. It never adds birth/adoption membership for a royal member's child. Succession traverses the new edge, then excludes the child because there is no royalty member record. This breaks Batch 1's family/title authority and equal adopted/biological child standing; it does not depend on the later crown-transfer applier.

**Public repro (seed 7):** create an Aldenreach royal-born life; establish an adult age-25/cash-$100,000 fixture with school cleared. Dispatch `adoption {}`, resolve `adopt`, then resolve `keep_name`, all through `GameService.command`. The resulting child has a canonical `role: "adoptive"` edge to the royal player and an immutable ordinal, but **`membership(env, child_id) == None`**. `succession_order(env, "aldenreach")` contains only the royal player and omits the adopted grandchild. The saved state retains the omission after reload. The existing newborn/adoption test checks ordinals, not royal membership.

**Required:** derive/register children's royal birthright from canonical biological/adoptive parentage in the lifecycle, without turning marriage-only membership into inherited birthright. Verify public adoption and a real birth path, then reload and assert membership, default succession order and designation eligibility. Preserve equal standing and per-person counters.

## 2. P2 — Owner A: remarriage into a different kingdom retains the former kingdom's consort identity

Location: `src/game/features/royalty/lifecycle.py:reconcile_membership`, especially the existing-record branch at lines 244–250.

An existing marriage-entry record is only reactivated when its kingdom matches the new spouse's kingdom. For a different kingdom, reconciliation returns without updating it. The old courtesy record therefore prevents a legitimate new consort office.

**Public repro (seed 7):** ordinary adult visits Aldenreach; marry the introduced royal via public `plan_wedding`/`resolve_decision`; public `divorce`; advance the bounded fixture's age to satisfy encounter cooldown, visit Norvale and marry that introduced royal through the same public wedding path. As in A's test, mutual partner/engagement state is a disclosed setup fixture; no royalty membership is injected. The second spouse has Norvale birthright, but the player still projects **Aldenreach, `office: None`, `courtesy_style: True`, “Former consort (no active office)”** instead of current Norvale consort membership.

**Required:** reconcile a former marriage-only member into the actual current royal spouse's kingdom/house, preserving the prior marriage as history. Cover divorce → different-house remarriage and reload. Keep independent royal birthright separate from marital office; do not erase it as a workaround.

## 3. P2 — Owner A: royal origin leaves the two ordinary generated parents active alongside the royal parents

Location: `src/game/features/royalty/lifecycle.py:initialize_royal_origin`, lines 94–110; `_new_game` invokes it after ordinary Player creation.

Royal initialization appends the sovereign and consort to `player.relations` and replaces `player.parents`, but leaves the original generated Mother/Father in relations. The public People projection and Legacy tree now disagree with the parent map/canonical parentage and expose two mothers and two fathers with no authored adoptive/other relationship explaining them. All four remain live relatives in yearly processing.

**Public repro:** a fresh `new_game` with seed 7 and `royal_origin: {kingdom_id: "aldenreach"}` returns **five people**: player, ordinary mother/father and royal mother/father. Public `people` roles are `player, mother, father, mother, father`. `family_tree.nodes` labels all four adults as parents, while the two biological parentage edges and `player.parents` point only to the royal pair. No fixture or later command is needed. This violates the bounded canonical household and duplicate-family acceptance requirement; counting five stable people across creator retry does not make it consistent.

**Required:** initialize the royal origin using one coherent parental household, with no leftover ordinary parent roles/processing unless deliberately represented by a supported, explicit family relationship. Assert People roles, parent map, graph and Legacy tree agree on initial creation and fresh reload, while retry remains idempotent.

## Verified behavior and scope limits

- Current visit/designation handlers are live. Strict missing/null/type/confirmation cases, 400/404/409 mapping, minor/regency restrictions and stale-holder checks pass the focused suites.
- Default succession is separate from designation; current selector tests cover adopted/deceased/renounced/exiled branches, a minor designee, default fallback and ratified vacant basis `none`. Option A specs omit current designee and ineligible candidates and conditionally expose explicit-null revoke. No competing candidate projection.
- Migration/counter and existing undo/phase-resume regressions pass. Newborn registration and remarriage are the missing lifecycle cases above, not evidence that all migration/undo behavior fails.
- B's royalty module renders server order/specs and disabled reasons without client-side succession or eligibility calculations. Explicit-null payload preservation and confirmation are covered by **34 passing DOM checks**. Age/minor use in avatar/display code is not an eligibility gate.
- Crown transfer on death, estate transfer, yearly duties/allowance and abdication/exile/return remain explicitly later-batch work; their absence is not reported as a Batch 1 defect.
- D's current saved journey evidence still expects an introduction pending, but the delivered visit is a free optional non-pending introduction. That harness mismatch is not a new C product finding. Its PENDING/SKIP marriage coverage does not establish a successful end-to-end marriage journey. B's no-bridge re-verification was still pending in the available report; this review does not claim its own real-browser designation run.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_royalty tests.test_rules_royalty_b1 tests.test_game_phase_resume tests.test_game_v2_undo` — **38 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_game_m12_royalty tests.test_rules_royalty_b1` — **23 tests passed**.
- `node tests/web_v2_royalty_dom.mjs` — **34 checks passed**.
- `/tmp/m12_b1_review_probe.py` — independent public-origin/adoption/wedding/divorce repros above; only setup fixtures establish age, cash and mutual relationship state. No fixture grants the missing membership or edits the result under test.
- `git diff --check` — passed before report creation.

Only this review report was added. No implementation files were changed and no commit was made.
