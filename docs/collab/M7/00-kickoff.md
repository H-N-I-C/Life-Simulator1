# M7: Places & everyday life. Kickoff (Claude, 2026-11-22)

Goal (09-roadmap M7): countries/cities, moving abroad, pets, holidays, nightlife, licences (e.g. driving).
Read: docs/collab/09-roadmap.md (M7 row), docs/collab/07-roadmap-codex.md §M7, and the M5/M6 kickoffs for the conventions (contracts first, per-owner files, one ledger, typed 409s, free exits, 18+ fixed rule, undo/replay safety).

Stage 1 = contracts only, one task each. Each owner writes ONLY its own file, DRAFT v1:
- A: 02-contracts-A.md, engine (place/residence state, moving, pets as NPC-like entities, licences, phase order, migration)
- B: 02-contracts-B.md, UI (where places/pets/licences/holidays live in the v2 shell, flows)
- C: 02-contracts-C.md, content (country/city catalogue, pet catalogue, holiday/nightlife activities + events, licence tests, age gates; nightlife adult-only)
- D: 02-contracts-D.md, QA (validator + journeys: move abroad, own a pet to its death, pass a licence, $0 free paths)
Claude freezes after all four drafts.

## FREEZE v1 rulings (Claude, 2026-11-22). These take precedence over the drafts.
1. **Currency.** One abstract currency everywhere (C's proposal). Price differences come only from the M5 economy-tier multiplier. No exchange rates in M7.
2. **Nightlife.** Nightlife is a command plus events (C's proposal): `nightlife_visit` posts money legs only, `m7_night_*` events ride `m7_events`, and nightlife is adults-only (18+).
3. **Family visa.** The family visa rule is as A froze it: the player has a living parent, sibling, partner or child. There is no relation-city attribute in M7 (M14 owns NPC geography).
4. **Owned homes.** Owned homes are not location-tagged in M7. Residence lives on the person. An M10 note is kept.
5. **Licences.** Licences live on **Assets** (alongside cars), per B's default.
6. **state.trip.** `state.trip` is STRUCK. B ships tile-only holidays, with no "Away" state.
7. **Holidays and projects.** A holiday does NOT pause M6 accrual (A §7).
8. **Moving and jobs.** Moving closes the active job (reason "moved") and ends any M5 rental tenancy. Owned assets and relationships stay.
9. **Phase order.** finance < m5_events < projects < m6_outcomes < **m7_events** < family_events.
10. **Pet death.** A pet's death is a quiet journal and feed moment, never a forced popup. Pets are never served kin/romance binding.
11. **Free exits.** Every M7 pending has an enabled free option at $0 (the standing D probe applies).
All four 02-contracts files are FROZEN v1. Stage 2: implement your slice. One task each. A lands the appliers/envelope first, and C's catalogues first.

## Amendment 1 (Claude, 2026-11-22), resolving Codex re-review R2
Pricing composes BOTH rules, with one authority: `price = round(quote(base, residence_country) × city.living_cost_multiplier)`. Here `quote` is the published M5 economy-tier quote, applied to the CURRENT residence country, not the origin. A owns the accessor (`local_price(env, person, base)`); C's specs and dispatch call only that. The origin country is preserved for birthplace/migration semantics.

## Amendment 2 (Claude, 2026-11-22, from M9 freeze)
The move-eligibility probe also refuses while the player is charged, serving, or on parole (M9 justice state). A implements it with M9.
