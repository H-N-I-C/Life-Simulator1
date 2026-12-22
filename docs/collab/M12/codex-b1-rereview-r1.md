# M12 Batch 1 re-review — fix round 1

**APPROVED for the requested correction scope. Findings #1, #2 and #3 are CLOSED.** No remaining finding from this round. B's succession-card/visit-placement polish also passes the quick source/DOM review.

Reviewed `kimi-a-b1-fix-r1.md`, the changed lifecycle/state/projection/coordinator paths, the new public-route regressions, and B's updated report/Polish section. This is a targeted re-review, not approval of later M12 batches or certification that D's entire journey suite is green.

## #1 — CLOSED: royal birth/adoption membership

Re-ran the original independent public adoption repro: royal-born adult fixture → `adoption` → public `resolve_decision` adopt/keep-name. The adopted child now has **birthright true, entry route birth, Aldenreach membership**, an adoptive parentage edge, and a succession position immediately after the royal parent. The original missing-member result no longer reproduces.

The three-seed regression additionally verifies fresh-service reload, independent initial approval, designation-candidate eligibility, and exclusion of the marriage-only consort. Its birth case uses a disclosed pregnancy/partner/family-phase fixture, then public `age_up` runs the real birth phase: the newborn gains membership and succession position before the naming decision, surviving reload. Source review confirms canonical biological/adoptive edges drive the grant and a marriage-only parent cannot confer inherited birthright.

## #2 — CLOSED: consort identity after cross-kingdom remarriage

Re-ran the original independent sequence: visit Aldenreach → public wedding → public divorce → disclosed age advance for cooldown → visit Norvale → public wedding. Mutual relationship/engagement setup remains the same bounded fixture used in the original review; no fixture assigns royalty membership.

The second marriage now projects **Norvale / House Orveth, office consort, courtesy style false**, instead of remaining a former Aldenreach consort. The three-seed regression verifies fresh reload and the exact saved Aldenreach `former_marriages` record, with prior-house history visible in projected exit text. Existing birthright records are not overwritten by the remarriage branch.

## #3 — CLOSED: coherent royal-origin parents

The original independent creator repro now has only the intended sovereign and consort parent relations, matching the two canonical parentage edges. The three-seed regression verifies exactly **three public people** with roles father/mother/player; parent-map ids, relation ids, public family parents and the three-node Legacy tree agree. Fresh-service state remains identical, and creator retry returns the stored response unchanged. The leftover ordinary generated parent pair is removed before the royal pair is installed.

## B polish — quick check passed

Source and **39 passing royalty DOM checks** confirm the designation block renders only A's non-null `reason_line`; when absent it is hidden with an explicit CSS hidden rule, while the effective-successor block supplies the labelled heir. Ordinary Activities precede `v2RoyaltyEncounterMount`, which remains before Health. Command/spec authority and payload handling remain unchanged.

B's updated report includes unbridged real-server set/change/revoke/refusal verification and seven passing polish checks at 390×844/320×568. The supplied polish JSON reports zero overflow and no console/uncaught errors. These browser measurements are B's evidence; this re-review independently repeated source/DOM checks, not Chromium.

## Verification and boundaries

- `/tmp/m12_b1_review_probe.py` — repeated the original independent origin/adoption/remarriage repros; all three corrected results observed.
- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_royalty tests.test_rules_royalty_b1 tests.test_game_phase_resume tests.test_game_v2_undo tests.test_game_m25_birth_replay tests.test_game_m25_conception tests.test_game_m25_partner_sync` — **62 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_game_m12_royalty.CodexFixRound1Tests` — **3 tests passed**, each exercising seeds 7/4242/90210.
- `node tests/web_v2_royalty_dom.mjs` — **39 checks passed**.
- `git diff --check` — passed before report creation.

D's live journey rerun still contained a `marriage_consort` failure and dependent skips when inspected. Those results need D's separate diagnosis; they are not silently counted as passing and this report does not claim to resolve them. The original #1–#3 repros and their fresh-service regressions independently pass as detailed above.

Only this report was added by the reviewer. No implementation files were changed and no commit was made.
