# Kimi D — M12 Stage 1: QA contract verification & journey plan (2026-12-19)

Planning only — no code, no content, per kickoff. Read: 00-kickoff.md,
01-contracts-A.md, 02-contracts-B.md, 03-contracts-C.md, 04-contracts-D.md
(Codex drafts), plus the current harness/service code. Scope: (1) verify
the harness/selectors/evidence I will reuse; (2) list fixtures needed
from A/C; (3) propose the journey matrix including the user's designated-
heir amendment to rulings 5/6.

## 1. Harness / selectors / evidence — verified against current code

All reusable as-is (paths exact):

- `tools/m3_journeys.py` — `JourneyCtx`: `start(scenario, seed)` (real
  POST /api/games; scenarios resolved against `src/game/scenarios.py`
  SCENARIOS with SCENARIO_MAX_ATTEMPTS=8 retries), `state()`, `api()`
  (expected_revision + unique request_id, typed error capture),
  `qa_env(mutate)` (documented bounded fixture hook), `strip_to_legacy_m2`,
  `open_page(width)`/`settle`/`shot`/`console_clean`, `ledger_legs`,
  `pending_or_run`, `RUNNER` in-process service handle.
- `tools/m11_journeys.py` — `M11JourneyCtx` pattern to mirror for M12:
  `read_env`, `qa_env_call(fn)` (read-only env probe, never saves — the
  serve-time EventEngine probe from m11_j10), `strip_to_legacy_m11`
  (envelope-key removal = the exact migration delta). M12 gets the same
  three, with `strip_to_legacy_m12` removing only `env["royalty"]`.
- `tools/cdp_client.py` — `CHROMIUM`, `launch_chrome(profile)`,
  per-width sessions with console/error capture.
- Runner skeleton — `tools/m11_journeys.py::main()` copies cleanly:
  `make_server(0, save_dir=...)` + `dev_mode=True`, one Chromium for all
  journeys, per-journey seed = base+offset, honest PASS/FAIL/PENDING per
  step (harness exception = FAIL with diagnostics, never a product
  verdict), evidence writer, TMPDIR=~/.lifesim-tmp, profile/save cleanup.
- Journey manifest pattern — `tests/browser/m11_journeys.py`: per-step
  functions + `JOURNEYS` list; shared step helpers imported from the
  previous milestone's manifest (aging/drain/leg/spec helpers proven
  stable across M3-M11).
- Event serve/resolve probe — the m11_j10 pattern: load event by id from
  `EventEngine(load_event_files())`, `instantiate3(ev, next_decision_num,
  Random(k), GameContext(env, svc))` inside `qa_env_call`. Disclosed
  fixture per D2; never inserts a completed transaction.

Evidence format (unchanged, matches every M3-M11 milestone):
`docs/collab/evidence/M12/journeys.{md,json}` per run + per-seed copies
`journeys.seed{base}.{md,json}` + stable-id screenshots
`m12-<journey>-<step>-{390,320}.png`; each evidence row carries
journey id, seed, occurrence, expected/actual, fixture disclosure and
status, per D3.

Two reconciliation items found (harness vs B's draft contract):
- B's draft mandates **320×568**; the shared `VIEWS` in
  `tools/m3_journeys.py` are 390×844 and **320×844**. D will add a
  320×568 entry in the M12 runner only (D-owned) — or Claude rules which
  height is normative. Flagging now so B's contract and D's evidence
  don't diverge.
- `married_with_child` (used by m11_j3) is a scenario id in current
  service code but not in the first page of `scenarios.py` listings D
  sampled — M12 journeys that need a child-bearing royal family will
  depend on A's origin scenario instead (see fixtures below); no action.

## 2. Fixtures needed from A and C (bounded, disclosed, seam-only)

Per D2: fixtures may establish birth/kinship, encounters or install a
real EventEngine pending; they never insert a completed transaction or
assign the result under test. qa_env/qa_env_call are D's hooks; what D
needs FROM owners is the published seams and ids to call:

FROM A (engine, freeze before Stage 2 batches that consume them):
1. Royal origin: a creator-selectable royal-born origin (or a bounded
   A-owned scenario like `royal_born_child`) that produces the frozen
   canonical family/title — J1 cannot synthesize a dynasty by hand
   without inventing engine state.
2. Envelope + projection: `env["royalty"]` default/removal delta (for
   `strip_to_legacy_m12`) and the frozen `state.royalty` shape (identity,
   office, regency, approval, duties, allowance, estates, ordered
   succession, history, scrutiny_summary, exit_status) — every selector
   in D2/D3 keys off it.
3. Read authorities as callable queries for validator cross-checks:
   `membership`, `succession_order(env, kingdom_id)`, pure
   `eligibility(env, person, action_id, payload)`, `royalty_view`.
4. Designated-heir appliers per the user's amendment (see §4):
   `designate_heir`/`revoke_designation` (or one `set_designated_heir
   {person_id|null}`) with frozen typed errors and the succession_order
   semantics (designee first when eligible at death, else primogeniture).
5. Constants for validator bounds only (approval bounds/deltas, duty
   budget, allowance bands, encounter cadence/cooldown) — read from A's
   module, never redefined (D1 rule).
6. Death/abdication transition hooks: a documented way for fixtures to
   force an NPC sovereign death deterministically (or confirmation that
   the existing surrender/age-up path is the only supported route — D
   will use the public route and disclose it).

FROM C (rules/specs/content):
1. Frozen action ids + payload dialects for the royalty category
   (`royal_household_visit`, duty/decline, abdication, exile/return,
   designate/revoke heir) — specs and dispatch must be the same list.
2. The royal encounter production route (Activities visit →
   introduction → relationship handoff) with its frozen kingdom ids, so
   J2 can exercise the public path and the fixture can force the first
   encounter deterministically.
3. Event family inventory with ids (childhood/regency 6, relationships
   8, duties 10, estates 8, scrutiny 8, succession/exits 10) and the six
   arc graphs' predecessor flags — the validator needs the ids to count
   distinct templates and check arc reachability.
4. v3 condition/effect vocabulary for royal leaves so forced fixtures
   install REAL pendings through instantiate3, not synthetic shapes.

## 3. Proposed journey matrix (concrete, mapped to Codex D2 and batches)

Naming `m12_jN_<name>`; each journey = 2-3 steps so a crash localizes.
Seeds: base 12101/12203/12309 pattern (3 fixed), hash seeds 0/1/42 for
determinism checks at release. Fixture-vs-organic recorded separately
in every row.

Batch 1 (identity):
- **m12_j1_born_royal** (D2 J1): creator royal origin → canonical
  family/title present in `state.royalty.identity` + ordered succession;
  reload byte-identical; creator retry same seed → no duplicate
  relatives/titles/payouts; ordinary origin stays `state.royalty ==
  null`; migration: strip env["royalty"] → empty non-royal envelope.
- **m12_j2_marrying_in** (D2 J2): production encounter via Activities
  `royal_household_visit` (fixture may force the FIRST introduction
  only) → real relationship build → public marriage → consort status,
  NOT sovereign, no succession position (ruling 3); free decline and
  commoner alternative exercised; divorce → marital office/allowance
  revoked, partner's own birthright (if any) intact.

Batch 2 (yearly life):
- **m12_j3_duty_year** (D2 J3): free rest + paid/time-gated duty;
  stress/approval deltas as advertised; exhaustion refuses typed 409
  BEFORE mutation; yearly renewal; spec/serve/resolve/dispatch parity
  (the eligibility authority read three ways must agree).
- **m12_j4_finances** (D2 J4): allowance exactly once per eligible
  year across interruption/resume/reload/retry (occurrence key pinned);
  no midyear second grant (frozen policy: next seam only); crown estate
  cannot be sold/pledged/bequeathed/liquidated and is absent from
  personal net worth; private M5/M10 debts/business inheritance
  unchanged; delta == leg sum every year.
- **m12_j5_scrutiny** (D2 J5): forced real royal scrutiny event →
  exactly one M11 scandal via the existing appliers; free recovery
  without account/purchase; duration measured in YEARS across three
  drained advances (the M11 #4 regression — command volume must not
  accelerate fade); no inherited audience for the heir.

Batch 3 (succession/exit) — includes the user's designated-heir
amendment as first-class journeys:
- **m12_j6_succession_two_transitions** (D2 J6): two office transitions
  via public death/abdication routes; crown successor ≠ playable/will
  heir (will cannot bequeath the crown); stable order across
  biological/adopted/deceased branches; exactly one living sovereign per
  kingdom after reload/undo.
- **m12_j7_designate_heir**: reigning adult sovereign designates a
  younger eligible member (e.g. skip the primogeniture heir); the
  succession view projects the designation (ordered list shows designee
  first with the reason/designation marker); free, confirmed; changing
  the designation mid-reign moves it (no duplicate markers); revoke →
  order returns to pure primogeniture. Refusal matrix: minor (regency)
  sovereign, non-eligible target (spouse-by-marriage, dead, exiled,
  renounced), non-family target → typed errors BEFORE mutation.
- **m12_j8_designated_fallback**: designate heir X, then X becomes
  ineligible BEFORE the sovereign dies (fixture: X renounces or is
  exiled — both disclosed) → death → crown falls back to the
  primogeniture heir, NOT a vacant crown; and the mirror case: X stays
  eligible → X receives crown AND crown estates/office. Also:
  designation does not survive the designee's death (branch falls back).
- **m12_j9_edge_holders** (D2 J7): minor sovereign → regency state,
  adult contracts/abdication refused, age-18 transition runs EXACTLY
  once (allowance not re-awarded); renounced/exiled branch skipped in
  order; no eligible claimant → vacant crown (no invented heir, no
  crash); return never displaces an incumbent.
- **m12_j10_free_exits** (D2 J8): abdication at $0 (free, confirmed,
  permanent renunciation of OWN rights only, children unaffected);
  exile → housing fallback free, office benefits stop, private assets
  preserved; ordinary work/relationships/assets usable; allowed return
  restores future eligibility without back-pay; typed refusal when
  ineligible.

Batch 4 (consolidation):
- **m12_j11_arcs_ui** (D2 J9): six persisted arcs each forced through
  real serve/resolve at a branch node (decline/expiry path included);
  browser at 390×844 AND 320×568: entry, succession view (ordered list
  + designation markers), duty confirm, allowance/crown/private
  distinction, abdication confirm, pending-decision restoration over an
  open royal panel (the M11 fix must carry), keyboard/focus, zero
  console errors, no overflow.
- Release-only: deterministic regression runs (3 sim seeds × hash seeds
  0/1/42), undo-while-pending, byte-identical redo/replay, old-save
  migration, stale/duplicate HTTP refusal invariants, full affected-
  system regressions (careers/romance, assets/businesses, legacy/
  succession, fame, phase resume, undo, browser navigation).

## 4. Proposed contract amendments (for Claude to reconcile into the
   drafts, then freeze)

**Amendment to kickoff rulings 5/6 + A §A2 (user-approved): designated
heir.**
- A reigning ADULT sovereign (not a regency) may name a designated heir:
  any living eligible royal family member (child, grandchild, sibling,
  etc.; NOT spouses-by-marriage-only).
- Action is free, confirmed, changeable and revocable any time while
  reigning. No designation by minors or during regency.
- On death/abdication the designee receives the crown AND the crown
  estates/office — instead of the primogeniture heir — provided the
  designee is STILL ELIGIBLE at that moment (alive, not renounced, not
  exiled); otherwise fall back to the ordinary absolute-primogeniture
  order (never a vacant crown solely because a designation lapsed).
- Designation does not alter anyone else's birthright; it does not
  affect the M2/M8 playable-heir/will rules (crown heir remains ≠
  playable heir); a will still cannot bequeath the crown.
- The designation is a first-class projected fact in the succession
  view (ordered list shows the designee first with an explicit
  designation marker/reason; revoked/expired designations render as
  history, never as a live claim).
- New A applier (freeze name/payload): `set_designated_heir(env,
  person, person_id|null)`; eligibility re-checked at death by the same
  single authority; typed errors before any mutation; no money, no
  title minting (office transfers only through the existing death/
  abdication transaction).
- C: `designate_heir`/`revoke_heir_designation` specs in the royalty
  category consuming A's pure eligibility (verbatim enabled/reason);
  freeze payload + confirmation dialect.
- D: journeys m12_j7/m12_j8 (§3) + validator check that no catalogue
  row claims designation authority outside this seam.

Secondary reconciliation items: 320×568 vs harness 320×844 (§1); D2's
"minors cannot abdicate" needs the exact age-18-once transition spelled
out in A (already proposed in A draft — D will pin it with j9).

## 5. Open questions for Claude

1. 320×568 or 320×844 for M12 evidence? (B draft says 568; shared
   harness currently 844 — D can host either.)
2. One `set_designated_heir {person_id|null}` vs two actions
   (`designate_heir` / `revoke_designation`) — D mildly prefers one
   confirmed action (fewer parity surfaces); C/B should rule with A.
3. Is a bounded `royal_born` scenario acceptable for QA fixtures, or
   must every J1 run start from the real creator origin? (J1 intends
   the real creator path; the scenario would serve only the validator's
   family-shape unit checks.)

## 6. Self-check

- [x] Planning only: zero production/code/content edits this task.
- [x] Sources read: kickoff + all four draft contracts + current harness
      and service code (paths verified by reading, not assumed).
- [x] Every proposed fixture is bounded, disclosed, seam-only, and never
      inserts a completed transaction (D2 rule quoted and applied).
- [x] The designated-heir amendment is expressed as contract text with
      owner splits (A applier/authority, C specs, D journeys/validator),
      not as engine instructions.
- [x] Journey matrix covers every D2 row (J1-J9) plus the amendment
      (designate, revoke/change, ineligible fallback, mirror success)
      and every kickoff batch 1-4.
