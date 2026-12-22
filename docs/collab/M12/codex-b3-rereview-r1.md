# M12 Batch 3 re-review — fix round 1

**APPROVED. Findings #1 and #2 are CLOSED.** The birth-journal change passes the requested sanity check. No remaining finding within this correction scope; this is not approval of later narrative-content batches.

Read A/C's fix reports, inspected the changed transition/condition/journal paths, and independently repeated the original repros against the current working tree.

## #1 — CLOSED: unchanged vacancy is idempotent; legitimate refill still works

Re-ran the original public-abdication fixture followed by two calls to `reconcile_crown(..., cause="death", occurrence="repeat-empty")`. Generation/history counts now remain **2/2**, rather than advancing to 4/4. No additional claimant or title transition is invented.

A's new three-seed regression also passes keyed and unkeyed repeated reconciliation after fresh-service reload, verifies institutional estate ownership unchanged, and rejects reuse of a duty occurrence. After a previously exiled sibling becomes eligible, an explicit new reconciliation correctly fills the vacant crown once at generation 3. Replaying that refill occurrence after reload returns the stored transition without advancing generation/history. The fix preserves actual accessions rather than suppressing all vacant-crown work.

## #2 — CLOSED: negative royal arc leaves fail closed for nonmembers

Re-ran the exact ordinary-life condition and production sampling repro:

```json
{"all":[{"kind":"royal_arc_flag","flag":"palace_arc_seen","scope":"life","value":false}]}
```

The evaluator now returns **false**, and the validated inline event is **not sampled** for the ordinary nonmember. The targeted person's membership is checked before either flag scope.

C's added regressions pass for role-bound nonmembers without actor fallback. They also preserve intended royal-member behavior: a missing flag satisfies `value: false` for a genuine member, selects the positive royal-member event, and stops matching after that flag becomes true.

## Birth journal and copy — sanity check passed

Royal origin now emits C's `royal_birth_journal_line(kid)` verbatim and suppresses the redundant ordinary country-birth line. The passing test checks all three kingdoms, exactly one clean birth entry, fresh reload, stored creation-response consistency and identical creator retry. Ordinary lives retain their single ordinary birth entry, and the existing economic `country` key is unchanged.

The previous nonblocking return-copy issue is also corrected: a permanently abdicated, non-exiled person receives no return spec, and return descriptions now refer to exile only. The original independent abdication probe confirms zero return specs after renunciation; A's permanence gate remains intact.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_succession tests.test_rules_royalty_b3 tests.test_game_phase_resume tests.test_game_v2_undo` — **40 tests passed**.
- Under `PYTHONHASHSEED=42`, the new vacant/refill regression, birth-journal test and two negative-arc regressions — **4 tests passed**, including their multi-seed/kingdom cases.
- `/tmp/m12_b3_review_probe.py` — both original findings no longer reproduce; retained public abdication revalidation checks also pass. Updated its old return-tile diagnostic to accept the now-correct omission.
- `git diff --check` — passed before report creation.

Rare family/office/eligibility states and inline event source remain disclosed fixtures; the relevant transitions, condition evaluation and sampling use production authorities. No browser changes were reviewed in this targeted round. Only this report was added; no implementation edits or commits.
