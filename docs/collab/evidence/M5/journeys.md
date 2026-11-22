# M5 browser journeys (Kimi D QA, 2026-11-22, seed 9931)

Harness: tools/m5_journeys.py + tests/browser/m5_journeys.py — real service + headless Chromium at 390x844 and 320x844. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Command ids per C's frozen §2 table; projection per A's freeze; hosts per B's freeze.

## m5_j1
- **PASS** `assets_projection` — state.assets present, net_worth=226239
- **PASS** `rent_home` — rented bedsit_room: 1 leg(s), deposit 150 == charged 150, rent/yr 1800 posts in the finance phase
- **PASS** `rent_leg_yearly` — exactly one rent leg per year (2 years audited, advertised rent honoured)
- **PASS** `buy_mortgage` — bought studio_flat: 2 leg(s), loan l_4, cash delta -5040, nw delta -840 (fees only)
- **PASS** `arrears_ladder` — arrears per freeze: peak missed 3 year(s), mortgaged home lost at 3 misses, ageing legal, recovery actions advertised: ['end_tenancy']
- **SKIP** `resume_after_recovery` — no active loan (earlier steps did not land)
- **PASS** `ui_assets_tab` — assets tab mounted at 390+320 with server net worth

## m5_j2
- **PASS** `buy_used_car` — bought used old_banger: 1 leg(s), advertised 1710 == charged 1710
- **PASS** `insure_premium` — insured c_2; one premium leg per year; double insure refused
- **PASS** `breakdown_event` — breakdown m5_car_insurance_renewal resolved via free option d_71_pay_renewal
- **PASS** `sell_car` — sold c_2: delta 1590 == sum of 1 leg(s)
- **PASS** `ui_assets_tab` — assets tab mounted at 390+320 with server net worth

## m5_j3
- **PASS** `acquire_mortgaged_home` — bought studio_flat: 2 leg(s), loan l_3, cash delta -5040, nw delta -840 (fees only)
- **PASS** `die_and_continue` — successor owns home=True loans=1 (assets+liabilities)
- **PASS** `migration_empty` — pre-M5 save -> empty assets envelope (no invented assets), ageing legal

## m5_j4
- **PASS** `ledger_identity` — delta 19717 == sum of 3 leg(s) (rent/utilities/mortgage/insurance/upkeep audited)
- **PASS** `undo_restores` — undo moved state back; reborn year replayed byte-identically (cash 341668)

## m5_j5
- **PASS** `zero_cash_start` — 3 years aged at $0 without refusal
- **PASS** `free_exit_always` — 1 free actions at start (incl. the free path)
- **PASS** `free_exit_probe` — 8 pendings served across 2 $0 years, every one with an enabled free option

## m5_j6
- **PASS** `preview_parity` — buy_home 42840==5040; buy_car 1710==1710; buy_possession 220==220

Counts: {"PASS": 20, "SKIP": 1}
