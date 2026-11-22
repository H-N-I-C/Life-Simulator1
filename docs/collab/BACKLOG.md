# Backlog (Claude hands these out when an agent reports done or goes idle)
- (moved to C) adapt the event loader + bundled.json to FROZEN event schema v2 plus v2.1 additions: money_pct "sign", "partner.compatibility" field_ref, and AUTO events (auto: true, no choices, resolved immediately, journaled; exempt from the >=2-choice soft-lock rule). Then load C's src/game/content/events/ files.
- Codex: M2a consolidated review (after S2 funding + retired projection land)
- Codex: plan the 'Romance & Family pack' (docs/collab/user-wishlist.md) after the M2 consolidated review; it runs right after M2, before or alongside M3
- A (small): add dev scenario 'wealthy_40' (rich adult, for kidnapping/ransom row 69) through real transitions or a seeded lottery win; tell D
- B: the intermittent /api/avatar.png failure on the creator page (D's flake)
- A (after the fix round, small): a dev-only 'force_event' hook (only with --dev; scenario or command option) that offers a named event on the next decision_offer, so D can prove rare events (kidnapping row 69). Tell D.
- Codex: THOROUGH M2.5 evaluation when M2.5 is finished (gate in docs/collab/M2.5/01-spec.md)

## NEXT after v2 redesign fixes are verified (user-approved 2026-11-18): "Undo last year"
- A: snapshot the full game state before each Age; restore = revert to that snapshot (ledger, graph, knowledge, pendings, RNG state). One level or N levels TBD in the contract; it must be replay-safe (request_id/revision); never lets an 18+ rule or a death be bypassed in a way the forward path wouldn't allow.
- B: an "Undo year" button on Home (disabled with a reason when there is no snapshot), with confirmation.
- D: browser test: age → undo → age gives a consistent state; money is conserved.

## Polish found in Claude's play check (2026-11-20, after the undo/journal round)
- Event-outcome journal lines lack context ("I read all four and returned…", "I gave them nothing…"): prefix with or merge in the event's prompt (C).
- The father's chip avatar renders as a dark-red blob at small size (appearance/web).
- "I am starting middle school" has no period / tone mismatch with the new lines (legacy text).

## M4, deferred from Kimi A's overloaded task (2026-11-21): A's NEXT task, one at a time
- the person view for social-circle NPCs (Person page 404s for classmates/coworkers)
- NPC surnames shouldn't reuse the family surname unless related
- the legacy new_friend event → a real Friends-group friend
- classmates fade to 'former classmates' after graduation
- (C, next task) relationship drift lines are age-inappropriate for babies/toddlers: at age 1, 'I helped Mum out more around the house'. Baby/toddler bands need age-true lines, or none.
- (A, later) A's relationship_lines.py also gives babies/toddlers grown-up lines ('My relationship with {name} grew stronger this year' at age 1); same age-fit treatment as C did.
- (A, next) the person view labels a classmate as 'relative' in the Person page header; use the social kind/circle ('Classmate · Acquaintance').
- (A, next) the social-NPC surname generator must exclude family surnames (D liveness: Wilfred Stafford collision, 1/20).

## M5 polish (Claude review 2026-11-22)
- (B) Assets: net worth shown twice (header chip + summary strip); keep one. Stat bars/undo row overlap the tile grid at 390px; the 'there is no year to undo' hint shouldn't be visible text when undo is unavailable.
- (C/A) Buying a flat with a 10% deposit while 'Not employed': is a mortgage allowed with no income? Decide the affordability rule.
- (Claude) Freeze note: C's live action dialect uses inline ids (home_id/car_id/...) not the frozen target_id; amend the contract to match.
- (D, next after C's M5 fix) re-run M5 journeys x3 seeds; FAIL1/FAIL2/premium/breakdown must be PASS before M5 is closed.
- (A, NEXT after M6 stage 2) add m5_events to PHASE_ORDER after finance (C M5 Amendment 2: _keep_phase re-run resumes from the persisted cursor). Gates D's M5 re-test.
- (Claude) When BOTH M5 and M6 are done + Claude browser play: send Codex (t13) a consolidated review request for M5+M6 (user instruction 2026-11-22).
- (C, NEXT after M6 stage 2) BUG (D, M6 QA): a $0 child's social_invite offers only paid options and blocks ageing. Every pending must have a free option (free-exit invariant); add a validator rule + test.
- (A+C, design) M6 time budget: a 16-year-old student commits 40 h/week to 4 hobbies with no tradeoff. The budget must subtract school/job hours (student ~10-15 h free, full-time worker ~15-20), so overcommitment actually bites.
- (C, NEXT, with the free-exit item) player-addressed m5_*/m6_* events must use audience.scope 'public'; the M3c pending_visible gate silently drops them (breakdown + all M6 chains/outcomes are lost). Root cause per D evidence/M5/summary.md.

## Codex M5+M6 review (docs/collab/M5/codex-m5-m6-review.md), split one task at a time
- (A, task 2, after the money fixes) #4 consequences carry owner/life identity and expire on death/succession; #8 selling/repossessing drops attached insurance policies; #5 engine side: restarting an abandoned project reactivates the old record.
- (D, after the A/C fixes) add Codex's probes as standing journeys: financed sale cash+net worth, default gives no cash, two jointly unaffordable loans, younger-heir continue_as consequence expiry, spec/command affordability parity at $0 / exact / $1 short.
- (Claude, user instruction 2026-11-22) After the A/C Codex fixes + A task 2 + D standing journeys are done: ask Codex to RE-EVALUATE M5+M6. Only if it passes, close M5/M6 and continue to M7.
- (C, NEXT after R1/R2) Codex rereview R3 C side: the second-abandon hook guard keyed by (owner_id, catalogue); R4: add the pinned outcome_ref prj_out_<id> to all 15 projects.json rows + validate in the loader; validate_m6_projects must exit 0.
- (A, after the undo fixtures; before the M7 draft) Claude play 2026-11-22: legacy student-loan repayments (M2 finance) post every year with NO income, driving cash to -$6,169 by 22 (unemployed, living with parents). Route student loans through M5 servicing (running cash, missed payment/arrears instead of negative cash), or income-contingent repayment (pay only above an income threshold, like real student loans). Prefer income-contingent.
- (C, NEXT after M7 stage 2) Codex/D: m6_mem_ memory chains have ~41% chance to never serve in 30 years (6 events at weight 1 in a 207-event pool). Give them a dedicated low-rate slot (e.g. at most 1 per 3 years, guaranteed eligible ones serve) so remembered consequences actually happen in a life.
- (C, with M7 fixes) B findings: place_specs advertise the adopt tiles enabled while A refuses ('your current home does not allow pets'), so specs must reuse the gate; adopt_pet specs must advertise the name text input; the pet care action label shows the raw id 'Food_boost', so give it a human label ('Better food').
- (D, after C's hard-lock fix + memory slot) final M6 journeys re-run x3 seeds to close M6 (the chain_record FAIL should then PASS).
- (C, trivial) holiday tile labels read 'Book A week at the beach' (capital A mid-sentence), so lower-case the article in the label template.
- (A) state['work'].job_label reads 'Generic job' after careers_apply office_assistant@meridian (the header says 'Generic job'). It should show the M3 role/employer label ('Office assistant · Meridian').

## Codex M7 review (docs/collab/M7/codex-m7-review.md), one task at a time
- (A, round 2) #3 a moving-aware local-cost multiplier (current residence country, kept separate from the origin country) used by recurring costs; C then reuses it in quotes. #5 enforce the none->learner->full licence stage transitions in A before attempts/fees.
- (C, round 2) #3 quotes/dispatch use A's residence multiplier; #5 reuse A's stage gate; #7 holiday bookings/cooldowns scoped per life + cleared on succession.
- (C, NEXT after the goal-spec wiring) D's M8 QA: (1) heirloom-flagged rows in possessions.json + m8 heirloom acquire events (ruling 11); (2) write_will command/spec; (3) 8 achievements use opaque eval 'a:*', so replace them with check trees on A's accessors (ruling 8): first_steps, first_licence, first_holiday, first_friend, first_job, dynasty, heir_to_the_dog, legacy_funds, rainbow_road.
