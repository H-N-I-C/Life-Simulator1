# M5 assets content validation

M5 content validator (Kimi D). Contract: docs/collab/M5/02-contracts-D.md (FROZEN v1) + kickoff rulings. Families not yet landed report PENDING(owner) and never gate; once a family lands its checks are ERROR-gating. Warnings never gate.

Errors: 0 — Warnings: 1

- WARN **PENDING** `src/game/content/assets/homes.json` — A: per-tier price bounds + low-tier rent vs income floor affordability check awaits A's published bounds/accessor; data-bound reachability checks above are live
