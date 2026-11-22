# M5 QA summary (Kimi D, 2026-11-22) — latest (arrears driven via $0)

Validator: `python3 tools/validate_m5_assets.py` — **0 errors, exit 0**.
Selftest: **7/7 fixtures fail with their expected codes**.

Journeys: last complete run at seeds **5511 / 7727 / 9931**; the
arrears journey was rewritten this round and **verified on seed 5511**
(see below). Subsequent full runs are **blocked tree-wide**: C's
mid-landing M7 event files crash game creation (first
`m7_pet_chewed_shoes: conditions.all: []` → EventValidationError;
then `_v3_node` stage-order ValueError from the m7_* files). Every
POST /api/games returns HTTP 500 — reported to C via Claude; QA
resumes when M7 events load.

## Arrears ladder (A): PASS — verified per the freeze

Driven exactly as Claude specified (cash cannot cover the payment):
- Bounded fixture: $0 and no job — **and the ledger balance too**
  (`env["balances"][pid] = 0`); setting `person.money` alone is
  re-derived from the ledger balance, which is why the first attempt
  saw the payment "afforded".
- Result (seed 5511, deterministic): missed years peak at **exactly
  3**; the mortgaged home is lost at **3 misses**; ageing stays legal;
  recovery actions (`end_tenancy`, `repay_loan`) advertised.
- **Note to A:** the freeze's `status: "repossessed"` never surfaces —
  the projection drops the repossessed home entirely (only the rented
  bedsit remains). Expose the status word or confirm removal semantics
  via Claude; D asserts the behavioural rule until then.

## Resume after recovery (harness-corrected, re-verification blocked)

The recovery fixture was M2-era (`has_job/salary`); M3 wages come from
the careers envelope, so the wage year never posted and a $1 repay was
rightly refused as unaffordable. Corrected to a documented savings
fixture (balance + money = 5000). Re-verification is blocked by the
M7 creation crash above; no engine defect is claimed for this step.

## Stable green set (last complete runs, 3 seeds)

20 steps PASS on the last full green run (rent parity + single rent
leg/year; buy accounting cash −5040 / nw −840; breakdown via free
option; premium once/yr + double-insure 409; used-car conservation;
inheritance with mortgage; migration; conservation; undo byte-identical
replay; $0 starts + free-exit probe; preview parity; 390/320 tab) —
now 21 steps with the arrears ladder.

## Open items (owner named)

- C: M7 event files must load (tree-wide 500 at game creation) —
  **blocks all QA**.
- A: expose `repossessed` status (or confirm removal semantics).
- C (M6 carry-over): see evidence/M6/summary.md.
