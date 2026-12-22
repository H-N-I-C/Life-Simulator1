# M12 final re-review — round 3

**NOT APPROVED — #5 is CLOSED, but the newly reviewed cash-floor change introduces one P2 replay regression (#6).** Findings #1–#4 remain closed.

Scope: the Fix round 3 changes listed in `claude-completion.md` and their evidence. Excluded M13, the avatar experiment, saves and Kimi D's separate older-test repairs. Review only; no implementation edits or commits.

## #5 — CLOSED: validator and per-seed evidence reconciled

- Independently invoked the validator's catalogue/event/engine checks without rewriting its evidence: **17 PASS**, no ERROR/PENDING. It now consumes the actual production catalogue/audience representation.
- All three `journeys.seed8101`, `.seed8203` and `.seed8309` JSON files contain **22 PASS / zero FAIL/PENDING**. Each matching Markdown contains 22 PASS rows. The current summary is consistent. These are inspected supplied run artifacts, not fresh independent journey runs.
- The drain adjustment preserves the deliberately tested exile path while avoiding an unrelated voluntary acceptance of exile during setup. Existing B live-browser evidence remains separate from these HTTP journeys.

The two remaining r2 verification gaps are resolved.

## #6 — P2: cash-floor recomputation breaks a matching money-occurrence replay

**Owner: Claude / engine.** `src/game/rule_adapter.py:95`, `apply_effects_bundle`.

The new floor computes the amount from **current** cash before the ledger recognizes an existing posting. After the first application has reduced cash, an identical replay can compute a different amount for the same ledger key and raise `LedgerConflict`.

Independently compared the working function with the version loaded from commit `fefb6cf2`, using the real `Ledger`, one disclosed in-memory player/account fixture, and the same turn, phase and trusted occurrence:

```
Initial cash/balance: 100; effects: {"money": -60}
First apply_effects_bundle(..., occurrence="review-same-occurrence")
    cash = 40; one ledger row for -60
Repeat the identical call:
    fefb6cf2: cash = 40; one ledger row; succeeds
    working tree: recomputes -40 and raises LedgerConflict
```

This is a direct replay probe of the shared applier's documented occurrence/ledger-idempotence boundary, not a claim that duplicate HTTP requests bypass service request caching. The account remains at 40 after the exception, but a matching operation which previously replayed safely now fails. The passing new charge-floor test exercises queued project charges, not this adapter replay case.

**Required:** recognize an already recorded matching money occurrence before recomputing its cash floor, preserving the recorded result and conflict semantics. Add coverage for a repeat after cash has fallen below the original debit, including reload, alongside zero-cash/partial-debit cases. Replays must leave the balance and ledger unchanged without raising.

## Other reviewed changes

- Project consequences account for same-owner legs already queued before capping automatic debits; actual capped deltas reach the ledger/journal and zero-value consequence markers remain findable. Descriptions shorten at word boundaries.
- `_end_stale_partner_edges` ends only the former player/partner pair's matching edges, preserves an active union, and runs after both actions and decision resolution. The supplied public breakup/divorce regression passes.
- Inspected the two-row header, compact cash/net-worth display, opaque dock, measured header offset, panel stacking, centred column, card-owned action filtering and three-line royal identity. Shell/royalty DOM suites pass; the supplied shell-browser run is green. No additional blocking UI finding. Inspected the supplied wide-header screenshot; this was not a new independent mobile-browser run.
- School-shop minimum age, distinct founding-parent first names and deferred policy-panel refresh success were inspected within the listed scope.

## Verification used

- Reused `~/.lifesim-tmp/claude-run/full/_r` and module logs as requested; did **not** rerun the full Python suite. Relevant groups are zero-exit, including play polish, all M12 groups, projects, phase resume and undo. The shell-browser log reports **11 tests, OK (2 skipped)**.
- The full `_r` contains **186 groups, 15 nonzero**; this is not an all-green-suite claim. Inspected representative failures and supplied baseline-comparison logs (including the unchanged undo-text and legacy property-harness failures). Did not review or rely on separate older-test repairs to manufacture approval.
- Independently ran shell DOM and royalty DOM suites: both exit 0; royalty reports **80 checks passed**. The cash replay comparison above reproduces on the current tree and succeeds on `fefb6cf2`.
- Any probe/test invocation used `TMPDIR=$HOME/.lifesim-tmp/t13`; the replay probe used only in-memory fixtures and created no temporary save files. `git diff --check` passes.

Only this review report was added. Final approval awaits #6; no previous gameplay finding is reopened.

## r4 — NOT APPROVED

**#6 PARTIAL: identical replay is fixed; conflicting capped-charge requests are silently accepted.** Scope limited to `_cap_automatic_charge`, its call and the two named regressions.

The original $100 / −$60 case now replays successfully at $40, including the reload regression. Matching partly capped and zero-cash charges also retain their original posting without a second debit. Both requested tests pass independently:

```
TMPDIR=$HOME/.lifesim-tmp/t13 python3 -m unittest \
  tests.test_game_play_polish.PlayPolishTests.test_replaying_a_capped_charge_posts_nothing_new \
  tests.test_game_play_polish.PlayPolishTests.test_replay_after_reload_and_conflicts
```

**Remaining P2; owner Claude / engine:** `_cap_automatic_charge` treats any more-negative request as the previous amount when the existing row ended at zero. It does not establish that the original requested debit matches. Independently reproduced through the real shared adapter and ledger, with an in-memory account fixture and an unchanged turn/phase/occurrence:

| Initial cash | First requested debit | Replay requested debit | Actual replay result |
| --- | --- | --- | --- |
| $100 | −$60 | −$60 | succeeds; $40, one row — fixed |
| $40 | −$250 | −$250 | succeeds; $0, one row — correct |
| $40 | −$250 | **−$900** | **accepted**, rather than `LedgerConflict` |
| $0 | −$250 | **−$900** | **accepted**, rather than `LedgerConflict` |
| $100 | −$60 | −$90 | `LedgerConflict` — existing test covers this case |

The condition `asked < row["amount"] <= 0 and row["balance_after"] <= 0` replaces the conflicting request amount with the old capped amount before ledger validation, hiding the difference. The new conflict test checks an uncapped first posting only, so its passing result does not cover this gap.

**Required:** retain/validate enough of the original requested debit to distinguish an identical replay from changed details even when the actual debit was partly or fully capped. Add changed-detail cases for both capped and $0 rows, including fresh reload; preserve the now-working identical replays and unchanged balances/ledger on refusal.

No other finding was reviewed or reopened. No implementation edits or full-suite rerun. The two focused tests used the requested TMPDIR; the independent probe created no save files.

## r5 — APPROVED

**#6 CLOSED. M12 APPROVED.** This supersedes the r3/r4 verdicts above; findings #1–#5 remain closed. Review limited to the ledger-level cash cap, adapter call and replay regressions requested for this follow-up.

`Ledger.post` now checks an existing posting against its original `requested_amount` before consulting the current balance. A newly capped row preserves that request, including a debit capped to $0. Uncapped/older rows retain the existing amount-based comparison. The adapter passes the original debit with `cap_at_cash=True` and no longer reconstructs a replay amount from cash or the old balance.

Independently repeated the original in-memory shared-adapter/real-ledger probes:

- $100 / −$60, identical replay at $40: succeeds; one unchanged row.
- $40 / −$250 capped to −$40: identical replay succeeds; changing the request to −$900 raises `LedgerConflict`.
- $0 / −$250 capped to $0: changing the request to −$900 also raises `LedgerConflict`.
- Uncapped −$60 followed by −$90 under the same key still conflicts. Refusals preserve cash and ledger count.

**12 focused tests passed:** the three play-polish replay regressions (including `test_capped_charge_rejects_a_changed_request_after_reload`) plus `tests.test_game_finance`. Coverage includes fresh-service reload, changed requests −$900/−$100/−$40 for both capped and zero-cash rows, and existing ledger conflict/rollback behavior. Tests used `TMPDIR=$HOME/.lifesim-tmp/t13`. `git diff --check` passes.

No implementation edits or full-suite/journey rerun by this reviewer. The separately running journey refresh is not represented here as independently rerun evidence. M13 and older-test repairs remain outside scope.
