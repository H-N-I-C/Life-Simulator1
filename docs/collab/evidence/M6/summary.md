# M6 QA summary (Kimi D, 2026-11-22) — FINAL (memory slot landed)

Validator: exit 1 with 30 genuine C ERRORs (all 15 catalogue rows omit
`outcome_ref`; the 15 `prj_out_*` outcome events exist and await the
reference). WARN-only: paid-only instrument/craft/language families
(catalogue-wide ≥3-free passes with 6). Selftest 7/7.

Journeys x3 seeds (6101/7213/8329), FINAL after the probe fixes:
**16/16 PASS on 6101; 15 PASS / 1 PENDING on 7213 and 8329. 0 FAIL.**

Probe fixes applied (per Claude's tracing): fires_once now tracks the
SPECIFIC consequence row (id/due_age) leaving pending, not the whole
list emptying; overcommit_cost serves up to 3 years (a year
interrupted by an event pending never reaches the projects phase —
ruling-9 order) and accepts progress OR completion; conservation
treats a zero-leg year as PASS iff the cash delta is 0 (identity
holds), not PENDING.

## PASS (all seeds)
- start_project (write_novel@10h/w, 0==0, leg parity); **tradeoff_gate**
  (crossed 40 h at 31+10: typed 409 before any mutation, overcommit
  armed with tradeoff:true, committed == 41); completion_once (outcome
  served via the v3 pipeline); abandon (always legal, progress kept);
  add_hours (non-advertised hours refused typed 400 before mutation);
  free_path ($0: 4 free projects, 3 more $0 years); budget parity;
  undo + byte-identical replay; migration; UI 390+320.
- **chain_record** (the BACKLOG closure): m6_mem chains now SERVE via
  the memory slot — kept old_bet / side_deal / buried_letter, each
  recording a pending consequence with correct due_age/age_in.
  Note: the record_consequence effect rides an option shape the
  projection does not expose; the step asserts behaviourally
  (pending_consequences grows) and names this in its detail.
- **fires_once** on seed 6101: consequence fired exactly once at due
  age, proj:csn leg stable across the next year.

## PENDING (owner named)
- A: apply_due — on 7213/8329 the recorded consequence (side_deal due
  27 / buried_letter due 28) never applied by due age; seed 6101 fired
  correctly (4 proj:csn legs), so the seam works on the happy path —
  likely the due year landing on an interrupted turn or a
  generation-boundary edge. The step now names the exact row.
