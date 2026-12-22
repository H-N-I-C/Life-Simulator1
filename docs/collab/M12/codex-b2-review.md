# M12 Batch 2 consolidated review

**CHANGES REQUESTED — three findings.** Reviewed the combined uncommitted A/B/C yearly-life implementation against FROZEN v1 contracts and Claude's rulings, including ruling 14. Read all three delivery reports. Independent probes below use C's actual duty and estate catalogues, without A's patched four-row duty table.

## 1. P1 — Owner C: crown estates contaminate private-home ownership gates and advertised actions

Locations: `src/menus/rule_actions.py:_owned_home`, `_buy_home_gate`, `asset_specs`, `cmd_sell_home`, `business_specs`/`cmd_rent_out_home`.

A correctly marks crown estates `office_held` and excludes them from personal Assets/net worth. C's older private-property helpers still consider any `status == "owned"` home a personally owned home, regardless of office-held status/owner. The annual hook now materializes real crown records, making this a normal production regression rather than a synthetic malformed asset.

**Public repro, seed 7:** royal-born adult age-25 fixture, school cleared, $1,000,000 cash, no private property. Advance one real year and drain decisions; the real C estate catalogue creates two Aldenreach crown homes. Public state now disables **every `buy_home` spec** with `you already own a home`. Public `buy_home {home_id: "rural_cottage"}` refuses with that reason, despite the player owning no private home. Meanwhile public state advertises **enabled `sell_home` and enabled `rent_out_home` for both crown records**. Selecting them refuses respectively with `not_allowed: crown estates are held by the crown and cannot be sold, mortgaged or insured privately` and `invalid_input: no such home`.

Thus the lower appliers prevent sale/rental, but the public private-property flow is broken and its advertised choices contradict enforcement. Selecting the first crown record also risks shadowing a genuine private home in the singleton sell helper.

**Required:** exclude `office_held` records from private ownership selection, buy/sell gates and rental specs/dispatch; use actual private-owner checks. Assert a royal with crown estates can still buy/sell a private home, and crown records generate no enabled private sale/rent offers. Retain A's defensive sink guards.

## 2. P2 — Owner A: former marriage-only consorts retain active royal duty privileges

Locations: `src/game/features/royalty/eligibility.py:_duty_gate/_rest_gate`, `duties.py:perform_duty/rest`.

The active-duty gate accepts any non-null membership that is not renounced/exiled/dead. Former consorts intentionally keep a historical membership record after divorce, so this does not establish active household entitlement. The same distinction is missing from the rest eligibility check.

**Public repro, seed 7:** ordinary adult → public household visit → disclosed mutual engagement fixture → public wedding → public divorce. Membership correctly becomes **office null, courtesy style true, “Former consort (no active office)”**. Nevertheless the real `open_community_kitchen` spec is **enabled with no reason**, and public `royal_duty` succeeds, raising approval **50 → 55** and consuming an official duty slot. No royalty entitlement is injected by the fixture.

**Required:** distinguish retained history from active household participation in the shared authority and appliers. A marriage-only former spouse must lose official duties/rest entitlement while retaining history/ordinary life access; an independently royal-born divorced person retains their birthright-based participation. Cover specs, direct/public dispatch, event serving/resolution, divorce/reload and legitimate remarriage.

## 3. P2 — Owner A: repeated duty occurrence duplicates stress and budget consumption

Location: `src/game/features/royalty/duties.py:perform_duty`, lines 69–118.

The frozen contract requires supplied server occurrences to be deduplicated. `perform_duty` stores its occurrence but never checks it before applying the action. Its nested approval operation deduplicates correctly, while the outer budget increment and stress application repeat, leaving a partially duplicated result.

**Real-catalogue applier repro:** adult royal starts at approval 50/stress 30. Call `perform_duty(..., duty_id="open_community_kitchen", occurrence="same-server-event")` twice on the same real envelope. After the first call: **approval 55, stress 34, duty_used 1**. After the second: **approval 55, stress 38, duty_used 2**. Both applications are recorded under the same outer occurrence key. A later repeat can also fail exhaustion rather than return the already-applied result.

This is a server-applier contract defect; ordinary duplicate HTTP request ids are separately protected by the service, and this review does not claim they bypass that protection.

**Required:** recognize a completed matching occurrence before changing counters/stress or evaluating a fresh-action exhaustion gate; preserve/replay its result without additional effects. Test duplicate server delivery through the duty domain boundary, including after reload and after the annual budget becomes exhausted. Reject a conflicting reuse rather than silently mixing operations.

## Verified with live catalogues

- C's current catalogue has **8 duties and 6 estate templates**, with two templates per kingdom. C's no-stub tests validate A's adapters against those actual rows and M5 asset references. A's original duty tests still patch their four-row table; their passing results alone are not evidence of real-catalogue integration.
- Independent public commands with real `open_community_kitchen` exhaust the adult budget at three, refuse a fourth with the shared reason, and restore all three slots after a fully drained real year. Rest is once per year and reopens after rollover. Youth supervised/age gates, approval/stress clamps and serve/resolve exhaustion parity pass C's real-catalogue suite.
- With a disclosed reigning-office fixture, a real year pays exactly **one $30,000 income leg**. Fresh-service reload preserves it; public undo removes it; redo restores exactly one grant. No mock duty row/estate template is used.
- An ordinary commoner married through the public wedding flow receives **one $8,000 grant at the next real annual seam**, no midyear allowance. After public divorce, the following real year adds no allowance. The remaining duty-entitlement bug is finding 2, not an allowance-payment failure.
- Crown estates are excluded from personal home/net-worth projection, personal upkeep/drift, private inheritance and will ownership. A's guards reject sale/collateral/insurance; C's will pre-gate rejects office-held bequests. These protections do not close finding 1's private-home selection/spec regression.
- Scrutiny delegates to M11's single scandal list and free recovery applier; occurrence mapping prevents a second scandal/reputation hit, without creating accounts/followers. C's tests exercise real production event instantiate/public resolve, stale eligibility refusal and free decline. Its added stale M11 apology test passes after natural fade.
- **55 royalty DOM checks pass**, covering verbatim server eligibility/reasons, exact duty/rest payloads, finance separation, no estate-card action buttons and pending-confirm cleanup. B's supplied real-browser evidence is disclosed as using inline event-template fixtures while M12 narrative content is still pending; this review does not claim authored-event reachability or an independently repeated browser run.

## Independently run

- `HOME=/tmp TMPDIR=/tmp python3 -m unittest tests.test_game_m12_yearly tests.test_rules_royalty_b2 tests.test_game_m12_royalty tests.test_rules_royalty_b1 tests.test_game_phase_resume tests.test_game_v2_undo` — **65 tests passed**.
- `HOME=/tmp TMPDIR=/tmp PYTHONHASHSEED=42 python3 -m unittest tests.test_rules_royalty_b2` — **17 tests passed**, using the real catalogues.
- `node tests/web_v2_royalty_dom.mjs` — **55 checks passed**.
- `/tmp/m12_b2_review_probe.py` — public live-catalogue duty/rollover/property/former-consort repros and the explicit same-occurrence applier check.
- `/tmp/m12_b2_allowance_probe.py` — public sovereign/consort years, reload, undo/redo, and divorce stopping allowance.
- `git diff --check` — passed before report creation.

Fixtures establish adult age/cash, reigning office or mutual engagement only; no fixture inserts a payout, duty result or property-gate failure. Only this review report was added. No implementation edits or commits.
