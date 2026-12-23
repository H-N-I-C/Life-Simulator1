# Kimi A review — D's old-test repairs (read-only, 2026-12-23)

Scope: `git diff` of the five files D repaired, judged against what each
test was written to prove. Nothing changed. Focused runs only (user
rule); results at the end.

## Verdict per changed test

### tests/test_game_m25_codex_fixes.py

**`test_v3_offer_creation_guards_both_ages_through_yearly_service` —
CHANGED, still proves the 18+ guard, in both failure directions.**

- What changed: the old test expected a `not_adult` error from the
  sampler for the minor-involving age pairs and an offered pending for
  18/18. The new version expects the romantic offer to **never be
  created at all** (prevention at offer creation, per
  `events.py:_v3_event_romantic` — a `date` interaction is romantic by
  kind, so `romantic:false` cannot downgrade it, and auto-served romance
  binds neither minors nor close kin), and adds a **control**: the same
  phase, predicate and patched loader with a non-romantic
  `parenting_request` DO produce the pending for an adult child.
- Judgement: an improvement. If the romantic guard broke such that an
  offer were created for any of the three age pairs, the assertion
  `pending is None or event_id != id` fails. If the guard over-tightened
  and nothing was ever offered (broken sampler), the control subtest
  fails. The 18/18-allowed direction for romance itself is no longer
  proven *here*, but it survives in the untouched
  `test_graph_offer_false_flag_cannot_bypass_age` (record_offer with a
  `romantic:false` date refuses `not_adult` when a minor is involved and
  succeeds for 18/18). Note the tested event targets the player's own
  child, so kinship also legitimately rejects the adult/adult case; the
  test's comment says exactly this.
- **Would fail if the rule broke: YES (both too-loose and too-strict).**

### tests/test_game_m2a.py

**Harness: `drain_pendings` + `age_to` now resolve enabled/affordable
options first and drain whole queues.** Pure robustness for M5+ multi-
pending years; the "one year = one age_up" invariant is now explicit
(drain, age once, drain). The affordability semantics are preserved:
enabled options first, only `not_allowed` retried, hard failure when
nothing resolves. No rule weakened.

**`DBlockerRegressionTests` student-loan accrual test — CHANGED, still
proves the loan rule.**

- What changed: the per-year accrual bound widened from
  `5000 <= accrual <= 10000` to `5000 <= accrual <= 10000 +
  round(0.03 * (run_balance + 10000))`, because debt_service now posts
  the same year's 3% no-income interest (repayment.py STUDENT_LOAN_
  INTEREST_BP) inside the financed year; and the repayment legs are
  filtered by description `"Student loan repayment"` because M5+ asset
  loans share the `loan_repay` category.
- Judgement: the rule under test — *each financed year draws at most
  one tuition accrual of 5000–10000, never a lump sum, and
  final remaining == sum(accruals) − repaid* — is fully preserved. The
  interest term is computed from the documented mechanism, not fitted:
  if a lump-sum accrual broke out, it would blow the 10000 + interest
  bound; if interest were dropped or mis-posted, the lower structure and
  the final reconciliation would move. The description filter makes the
  leg accounting student-loan-specific instead of category-wide, which
  is stricter, not looser.
- **Would fail if the rule broke: YES.**

### tests/test_game_m25_conception.py

**Naming helper drains post-birth pendings.** After the naming resolve
the birth year may legitimately serve further pendings; the helper now
drains them so callers start from a clean year. All conception/birth
assertions untouched. Harness-only; rule proof unchanged.
**Unchanged strength.**

### tests/test_game_m3_integration.py

**Skills backfill migration test — CHANGED, still proves migration.**

- What changed: expected skill set gains `"instrument"` (M11 fame/music
  skill, default 2), and the fixed `5..10` band becomes
  `defaults[id] .. defaults[id]+5` read from the skills content data
  (backfill = default + stable hash % 6).
- Judgement: still proves the migration invariants — every catalog skill
  is backfilled, each value inside the documented [default, default+5]
  window, and stable across reloads (no per-load reroll). Minor honesty
  note: deriving the band from content means the test follows content
  changes rather than pinning them (a wrong content default would not
  be caught here). Acceptable; this test owns the migration mechanics,
  not the content numbers.
- **Would fail if backfill broke (missing skill / out of range / reload
  reroll): YES.**

### tests/test_game_service.py

**`CreationTests` newborn action enumeration — WEAKENED, knowingly.**

- What changed: exact set equality of a newborn's advertised actions
  became a subset check (`assertLessEqual`), because later milestones
  (M5 money, M8 royal, M11 music) legitimately advertise more.
- Judgement: the test no longer catches *spurious* new actions for a
  newborn — that half of the original proof is given up. The half that
  matters more (these core actions are always advertised; undo disabled
  with the exact reason) survives. D's rationale is sound; the
  "advertised == dispatched" discipline for the *new* actions lives in
  their own milestone tests. Flagged as the one genuine weakening in
  this batch.

**Finding-4 zero-cash gate — CHANGED, still proves the gate, more
deterministically.**

- What changed: the test used to rely on the first paid decision
  arriving at exactly $0 naturally; M-milestones now seed/earn starting
  cash, so the test zeroes the envelope directly (money and ledger
  balance) via the file's standard pickle-edit pattern before asserting
  `st["money"] == 0` and that the paid option is affordability-disabled
  with a reason and refuses at resolve.
- Judgement: this is the repair pattern done right — it constructs the
  $0 premise instead of hoping gameplay produces it, and every original
  assertion on the gate itself is intact. If the zero-cash gate broke
  (paid option enabled or resolvable at $0), the test fails.
- **Would fail if the rule broke: YES.**

## Summary table

| test | rule it proves | still proves it? | fails if rule breaks? |
|------|----------------|------------------|-----------------------|
| v3 offer creation guards (m25_codex_fixes) | 18+ romantic guard via yearly service | yes — prevention + control | yes, both directions |
| student-loan accrual (m2a) | per-year tuition draw, no lump sum | yes | yes |
| conception naming drain (m25_conception) | conception/birth chain | yes (harness-only change) | yes |
| skills backfill (m3_integration) | deterministic bounded backfill, reload-stable | yes | yes |
| newborn actions (test_game_service) | core actions always advertised | half — subset only | partial (see note) |
| $0 paid-option gate (test_game_service) | zero-cash affordability gate | yes, more deterministic | yes |

Focused runs (TMPDIR=$HOME/.lifesim-tmp/t11): all green —
`test_game_m2a.py` 35 passed; the other four files together 121 passed,
1 skipped, 42 subtests passed.
