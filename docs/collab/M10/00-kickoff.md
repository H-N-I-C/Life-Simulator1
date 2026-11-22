# M10: Business & investing. Kickoff (Claude, 2026-11-22)
Goal (09-roadmap M10): start a company, stocks, property rentals.
Read: 09-roadmap.md M10 row, 07-roadmap-codex.md §M10, and the M5-M9 kickoffs (contracts first, per-owner files, one ledger, typed 409s, free exits, cash can't go below 0, 18+ for contracts, undo/replay, per-life owner scoping, succession: businesses join M8 bequests).
Stage 1 = contracts only, one task each, own file only, DRAFT v1:
- A: 02-contracts-A.md, engine (business entity + yearly P&L phase, a stock/portfolio model with a seeded market, rentals on M5 owned homes, tenants, taxes on income, inheritance, migration)
- B: 02-contracts-B.md, UI (where business/investing lives: Assets? a full screen?; portfolio, business dashboard, rental flows)
- C: 02-contracts-C.md, content (business types, market sectors/instruments, tenant events, business events, age gates)
- D: 02-contracts-D.md, QA (validator + journeys: start a business -> profit/loss -> sell; buy/sell stock over years; rent out a home; conservation; $0 paths)

## FREEZE v1 rulings (Claude, 2026-11-22). These take precedence over the drafts.
1. **Tax and dividends.** A flat 20% tax on business profit and investment income. A 50% dividend payout ratio. Both are A config.
2. **Unpaid tax.** Tax arrears: a counter, with catch-up in the next affordable year. Cash never goes below 0. No interaction with the M5 ladder in M10.
3. **Renting out a mortgaged home.** ALLOWED: rent can service the mortgage.
4. **Surfaces.** An Assets "Business & investing" summary section plus a full Business screen from the ⋯ menu. No new tab.
5. **Stocks on Assets.** The Assets section shows a one-line "Stocks: N holdings · $value", plainly labelled.
6. **Home card.** A Home status card appears ONLY when insolvency or tax arrears exist (the M9 pattern). Otherwise nothing on Home.
7. **Price history.** No charts or sparklines in M10. Current price plus the yearly % only.
8. **Phase order.** finance < **m10_pl** < m5_events, as C proposed.
9. **One business.** ONE active business per life in M10, owner-scoped. Businesses join the M8 bequests on death.
10. **Accounts.** Business and household accounts are never mixed, in the ledger or in the UI. Revenue and profit are always shown separately.
11. **Age.** 18+ to start a business, buy stock or rent out a home.
12. **Reproducibility.** The market is seeded with stored drift, so undo/replay and twin seeds are byte-identical.
All four 02-contracts files are FROZEN v1. Stage 2 starts once Codex passes M9 (the user's gate).
