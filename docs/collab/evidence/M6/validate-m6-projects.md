# M6 projects content validation

M6 content validator (Kimi D). Contract: docs/collab/M6/02-contracts-D.md (FROZEN v1) + kickoff rulings (which take precedence). Families not yet landed report PENDING(owner) and never gate; once a family lands its checks are ERROR-gating. Warnings never gate.

Errors: 0 — Warnings: 3

- WARN **EPRICE** `projects.json` — family 'instrument' has no free project (soft-lock note: the catalogue has free families; a paid-only family does not trap a life)
- WARN **EPRICE** `projects.json` — family 'craft' has no free project (soft-lock note: the catalogue has free families; a paid-only family does not trap a life)
- WARN **EPRICE** `projects.json` — family 'language' has no free project (soft-lock note: the catalogue has free families; a paid-only family does not trap a life)
