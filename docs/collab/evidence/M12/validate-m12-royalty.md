# M12 royalty validator (Kimi D QA, 2026-12-22)

Production schemas/loaders first; missing prerequisites are PENDING(owner), never PASS and never a gate. WARN rows are human-review items (originality cannot be certified by string matching).

## catalogue
- **PASS** `duties.json` — production load_duties validates it
- **PASS** `estates.json` — production load_estates validates it
- **PASS** `houses.json` — production load_houses validates it
- **PASS** `kingdoms.json` — production load_kingdoms validates it
- **PASS** `kingdom-count` — 3 fictional kingdom(s) (>= 3)
- **PASS** `estate-refs` — all estate asset_refs resolve in the M5 homes catalogue
- **PASS** `residence-map` — all kingdom country/capital refs resolve in the existing residence catalogue

## events
- **PASS** `loader` — 51 m12_ record(s) across 6 file(s)
- **PASS** `structure` — all m12_ records pass production validate_event3
- **PASS** `inventory` — 51 distinct templates (>= 50)

## engine
- **PASS** `membership` — exported
- **PASS** `succession_order` — exported
- **PASS** `designation_candidates` — exported
- **PASS** `effective_successor` — exported
- **PASS** `eligibility` — exported
- **PASS** `royalty_view` — exported
- **PASS** `new_royalty_state` — exported

Counts: {"PASS": 17}
