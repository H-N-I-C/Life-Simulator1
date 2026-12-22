# Kimi D — M12 Batch 1 (identity): validator + J1 + J2 (2026-12-19, no commit)

Scope (Claude, t7): the 3 released Batch 1 items only — (1) M12
schema/catalogue validator; (2) born-royal journey J1 from the REAL
creator origin; (3) marriage-in + commoner-relationship + divorce
journey. Built against the frozen shapes (04-contracts-D pinned
reconciliation), run against the landed tree (A Batch 1 + follow-up,
B kingdoms endpoint, C encounter dispatch). Seeds 8101/8203/8309.
No fixture bridges; no production edits; nothing committed.

## Files (D-owned only)

- `tools/validate_m12_royalty.py` — validator. C's own loud loaders are
  the structural authority (D mirrors, never re-evaluates); missing
  prerequisites report PENDING(owner) and never gate; WARN tone family
  is human-review-only. Evidence: `docs/collab/evidence/M12/
  validate-m12-royalty.{md,json}`.
- `tools/m12_journeys.py` — runner: M12-owned viewports 390×844 and
  320×568 (shared harness defaults untouched), `M12JourneyCtx` with
  the three documented hooks (`read_env`, read-only `qa_env_call`,
  `strip_to_legacy_m12` removing only `env["royalty"]`).
- `tests/browser/m12_journeys.py` — `m12_j1_born_royal`,
  `m12_j2_marrying_in` against frozen interfaces (GET
  /api/royalty-kingdoms, POST /api/games royal_origin, the six royal
  action ids, A's projection/read authorities).

## Results — journeys, x3 seeds (identical on 8101 / 8203 / 8309)

| Step | 8101 | 8203 | 8309 |
|------|------|------|------|
| j1 kingdom_options | PASS | PASS | PASS |
| j1 origin_royal | PASS | PASS | PASS |
| j1 ordinary_migration | PASS | PASS | PASS |
| j2 encounter | PASS | PASS | PASS |
| j2 marriage_consort | PENDING | PENDING | PENDING |
| j2 divorce_revokes | SKIP | SKIP | SKIP |
| j2 decline_commoner | PASS | PASS | PASS |

Counts per seed: 5 PASS / 1 PENDING / 1 SKIP, exit 0.

### J1 born royal — fully PASS (real creator origin over HTTP)

- `GET /api/royalty-kingdoms` (B-owned) serves 3 display-ready options:
  Kingdom of Aldenreach / Norvale / Caelmere.
- Real `POST /api/games` with `royal_origin {kingdom_id}` →
  `state.royalty.identity`: "Royal-born family member in Kingdom of
  Aldenreach"; birthright verified through A's frozen `membership()`
  read authority (`entry_route "birth"`, `birthright True`);
  `succession_order()` non-empty (bounded canonical family). Creator
  retry (same profile+seed) is byte-identical — no duplicate relatives
  (5 people both runs), no duplicate succession rows, no payout drift
  ($0). Reload byte-identical.
- Ordinary origin: `state.royalty` absent. Migration probe
  (`strip_to_legacy_m12`, the exact pre-M12 delta): the stripped save
  loads as an ordinary life with no retroactive kingdoms/NPCs/payouts.

### J2 marrying in — encounter + decline PASS; marriage handoff PENDING

- `royal_household_visit` is advertised free (empty known_costs) with
  C's authored description; dispatch introduces bounded adult royal
  household member(s) (two ids on these seeds — the guarantee is "an
  introduction", more than one bounded member is not a violation); the
  immediate second visit is refused with the verbatim 1-year cooldown
  reason; zero cost, no follower/wealth gate.
- decline_commoner (fresh life): visit, walk away, age two ordinary
  years → `state.royalty` stays absent. The free path is real.
- **marriage_consort PENDING (owner C, named contract item):** after
  the introduction, NO public relationship/marriage action is
  advertised toward the introduced royal in `available_actions` OR the
  v2 person view (`GET /api/games/<id>/people/<pid>` returns 200 with
  `"actions": []`). A's follow-up report demonstrates the marriage
  mechanically via `plan_wedding`, but nothing publicly advertises the
  first relationship step toward the introduced NPC. This is the
  frozen C1 "actual relationship handoff" item ("Freeze ... actual
  relationship handoff before Stage 2") — kickoff ruling 2 requires the
  marrying-in route reachable through ordinary relationship commands,
  so this handoff blocks J2's marriage/divorce evidence. divorce_revokes
  SKIPs downstream (no marriage reachable).

## Validator — `validate-m12-royalty.{md,json}`

Latest run: **11 PASS / 4 PENDING, exit 0.**
- PASS: kingdoms.json + houses.json validate through C's production
  loaders; 3 fictional kingdoms (>= 3); every kingdom's country +
  capital_city_id resolves in the existing residence catalogue
  (ruling 15); ids unique, display fields present; A's frozen reads
  exported (`membership`, `succession_order`,
  `designation_candidates`, `effective_successor`, `eligibility`,
  `royalty_view`, `new_royalty_state` — envelope keys + schema 1).
- PENDING (never gates): C titles/duties/estates catalogues and the
  m12_roy_* event families not landed (their batches); no ERROR, no
  WARN this run (no real-family-shaped strings in the landed
  catalogues).

## Harness corrections made by D during bring-up (not product defects)

1. j1 origin probe initially demanded `identity.title_label` non-null —
  the frozen projection allows `title_label: None` for non-titled birth
  members; birthright belongs to `membership()`, not the view. Fixed to
  assert the frozen shape exactly.
2. `qa_env_call` reads `ctx.game_id` — the J1 origin games are created
  over raw HTTP, so the probe now swaps `ctx.game_id` for the read.
3. The encounter leaves NO pending (the introduction is eager); the
  "decline path" is walking away — the journey now asserts that
  directly instead of looking for a decline option.
4. Encounter diff now checks both `state.people` and
  `env["social_people"]` (A stores introduced royals canonically in
  social_people).
5. The marriage loop scans the person view as well as
  `available_actions` and dispatches `plan_wedding {}` →
  `wedding_plan` pending → free `venue:*` option (C's live dialect).

## Evidence

- `docs/collab/evidence/M12/journeys.{md,json}` (final run, seed 8309)
  + per-seed `journeys.seed{8101,8203,8309}.{md,json}`
- `docs/collab/evidence/M12/validate-m12-royalty.{md,json}`
- Reproduce: `python3 tools/m12_journeys.py --seed 8101` and
  `python3 tools/validate_m12_royalty.py`

## 00-SELF-CHECK

- [x] Real service + real HTTP everywhere; J1 from the real creator
      origin (no scenario, no hand-built royal state — Claude ruling
      12); zero fixture bridges in these runs (strip_to_legacy_m12 is
      the documented migration probe, not a behavior fixture).
- [x] J1 assertions fail on wrong behavior, not on missing work:
      ordinary origin and migration checks both PASS against the
      landed engine; the one PENDING names the exact frozen contract
      item (C1 handoff) with both public surfaces probed.
- [x] Typed-refusal paths probed (cooldown 409 reason verbatim; royal
      origin bad-payload 400 covered by A's own suite, not re-tested).
- [x] Money: origin pays $0 and retry pays identically; the encounter
      is free (known_costs empty, no legs asserted when landing).
- [x] Only D-owned files touched; probe scripts deleted; no commits.
- [x] 3 seeds, identical statuses; validator exit 0 with PENDINGs
      never gating.

---

# R2 — j2 rework + Codex b1 fixes verified (2026-12-19)

Per Claude (t7): j2 reworked to the delivered non-pending visit shape,
marriage through the PUBLIC plan_wedding/resolve_decision path with a
disclosed setup fixture, divorce -> courtesy assertions, plus two new
steps (remarriage into a different kingdom = Codex b1 review #2 repro;
adopted royal child in succession = Codex b1 review #1 repro), re-run
after A's kimi-a-b1-fix-r1.md (all three findings fixed, Codex-approved).

## Harness corrections (D-owned, not product defects)

1. The visit leaves NO pending (free optional introduction): decline =
walking away; the encounter step asserts that directly.
2. The wedding venue options carry known_costs; a free-only picker
resolved CANCEL by mistake. The picker now prefers free then cheapest,
with a disclosed $50,000 cash fixture (A's own test pattern) so any
ordinary M2.5 venue is affordable. Venue pricing is existing content,
not a royalty gate; the free exit is 'cancel'.
3. entry_route/birthright are membership()-authority facts, not view
identity keys — asserted via the frozen read.
4. Post-divorce courtesy lives in exit_status.state_label ("Former
consort") + the membership record; view history[] is the Batch-3 crown
transitions audit and is NOT asserted for a divorce.
5. remarriage: drain AFTER the cooldown ageing loop (an unresolved
pending otherwise blocks the second visit with pending_decision).

## Final B1 results — 9/9 PASS, exit 0, on ALL of seeds 8101/8203/8309

J1: kingdom_options, origin_royal (3 people — Codex #3 one-household
fix visible; retry byte-identical; reload byte-identical),
ordinary_migration, adopted_royal_child (Codex #1 fix verified
end-to-end through the PUBLIC adoption path, membership + succession
slot pre/post reload). J2: encounter, marriage_consort (consort, no
birthright, no succession position), divorce_revokes (office +
allowance revoked, "Former consort" courtesy), remarriage_other_kingdom
(Codex #2 fix verified: Norvale consort membership, Aldenreach kept as
history), decline_commoner. Evidence: journeys.seed{8101,8203,8309}.{md,json}.
