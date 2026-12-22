# M12 browser journeys (Kimi D QA, 2026-12-22, seed 8309)

Harness: tools/m12_journeys.py + tests/browser/m12_journeys.py — real service + headless Chromium at 390x844 and 320x568. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong. Commands per C's frozen table; envelopes/projections per A; hosts per B.

## m12_j1_born_royal
- **PASS** `kingdom_options` — 3 kingdom option(s): Kingdom of Aldenreach, Kingdom of Norvale, Kingdom of Caelmere
- **PASS** `origin_royal` — royal creator origin -> Royal-born family member in Kingdom of Aldenreach; retry identical (3 people, 1 succession rows, $0); reload byte-identical
- **PASS** `ordinary_migration` — ordinary origin stays ordinary; stripped pre-M12 save loads with no royalty state
- **PASS** `adopted_royal_child` — adopted child 93af2250 holds birthright membership and a succession slot in aldenreach (pre+post reload)

## m12_j2_marrying_in
- **PASS** `encounter` — royal_household_visit (aldenreach) introduced ['c6af2159-a81b-40e3-99da-910c60bf595d', 'c964fc70-bb50-4b0f-be18-23175e367600'] (free; decline = walking away)
- **PASS** `marriage_consort` — married in via public wedding: consort status, no birthright, no succession position
- **PASS** `divorce_revokes` — divorce revoked office + allowance; courtesy display preserved (Former consort)
- **PASS** `remarriage_other_kingdom` — remarried into norvale: current consort membership, former marriage kept as history
- **PASS** `decline_commoner` — visited, walked away; two ordinary years stay royal-free

## m12_j3_duty_year
- **PASS** `duty_cycle` — duty open_community_kitchen performed: approval 60->65, remaining 2
- **PASS** `exhaustion_rest_renewal` — budget 3: 2 performed, typed 409 on exhaustion (pre-mutation), free rest, renewal next year

## m12_j4_finances
- **PASS** `allowance_once` — allowance legs exactly once per year across reload/rollover (t_000087:m7_events:m12:allowance:aldenreach:d21261a5-836e-405a-b6b0-55a6f6f585a1:age26:d21261a5-836e-405a-b6b0-55a6f6f585a1:main, then ['t_000091:m7_events:m12:allowance:aldenreac
- **PASS** `estates_isolation` — crown estate h_1 refused the public write_will bequest typed before mutation; absent from personal wealth

## m12_j5_scrutiny
- **PASS** `scrutiny_recovery` — one M11 scandal sc_1 started via public resolve and recovered (status faded); no duplicate list

## m12_j6_succession_transitions
- **PASS** `dynasty_setup` — dynasty ready: elder f7a2bbfd default heir, younger 03da73b0 eligible candidate
- **PASS** `designate_revoke` — designate->designated (default order untouched); revoke->default; re-designated for the transition
- **PASS** `two_transitions` — T1 designated (gen 1->2), T2 designated (gen ->3); abdicator renounced only
- **PASS** `designee_fallback` — designee exiled -> surrender fell back to the default heir (is currently in exile); fallback recorded

## m12_j7_edge_holders
- **PASS** `regency_minor` — regency set for a 10-year-old sovereign; designate/abdicate refused typed 409; cleared once at 18 (generation-guarded)
- **PASS** `vacant_crown` — childless surrender -> vacant crown (basis 'none'), title uniqueness holds

## m12_j8_free_exits
- **PASS** `abdicate_zero` — $0 abdication: 409 unconfirmed, zero legs, crown to the child, renounced-only, return refused
- **PASS** `exile_return` — exile advanced the crown; return refused in-year, succeeded next year with no back-pay; incumbent kept

Counts: {"PASS": 22}
