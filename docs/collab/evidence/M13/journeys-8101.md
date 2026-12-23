# M13 browser journeys (Kimi A QA, 2026-12-23, seed 8101)

Harness: tools/m13_journeys.py + tests/browser/m13_journeys.py — real service + headless Chromium at 390x844 and 320x568. PENDING = frozen surface not landed (owner named); FAIL = surface exists but behavior is wrong.

## m13_j1_clock_creator
- **PASS** `start_year_choices` — choices served (1950..2026, default 2026); chosen year 2026 is the first world year; default falls back; off-list -> 400
- **PASS** `header_shows_year` — subtitle leads with the year at 390 and 320
- **PASS** `old_save_migration` — pre-M13 save -> default+0, steady, empty history; second load byte-identical

## m13_j2_downturn_quotes
- **PASS** `downturn_quotes` — downturn: new offer 27100->23848 (88); existing payroll [28207, -3186, -10181] and rent [-1800] unchanged; note 'Downturn: new salaries are 88% of the usual rate.'

## m13_j3_undo_resume
- **PASS** `undo_restores_year` — undo restored year 2026 (one level)
- **PASS** `resume_mid_decision` — pending year: +1 once, reload stable, resolve stable, next year +2 total

## m13_j4_succession_year
- **PASS** `continue_as_child` — continued as bb15bf11 in the same year 2056

Counts: {"PASS": 7}
