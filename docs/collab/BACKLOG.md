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

## Codex M8 review (docs/collab/M8/codex-m8-review.md), one task at a time
- (A, task 2) #4 A side (the evaluator consumes the frozen achievement_id at the real yearly hook, one-shot across reload/succession); #6 per-life travel goals use only the actor's own residence history.
- (A, task 3) #5 A side (stamp the heirloom provenance in the acquisition applier, preserved across holders); #7 the family tree keeps archived ancestors and derives generations from parentage.
- (C, after M9) my probe: cash went 120 -> -130 at age 34 while resolving first-enabled event options (bot life, seed 11), so some paid/negative-effect option is enabled without enough cash. Find it (likely a money effect not gated like cost.money) and gate it; add to the $0 sweep.

## Codex M9 review (docs/collab/M9/codex-m9-review.md), one task at a time
- (A, task 2) #4 A side: a case applier persisting representation/mitigation (paid appointment used at the hearing, not charged twice).
- (C, task 2) #3 custody: every advertised enabled action is legal under serving/parole (incl. feature action lists); #8 juvenile outcomes go through A's case/outcome appliers (or the text honestly says warning-only); #5 C side: gate prison/release events on the reconciled accessors.
- (C, after #3/#8) #4 C side: hire_lawyer calls A's new representation applier (M9 A Amendment 4), and the hearing uses the stored appointment without charging twice; #5 C side: gate prison/release events on A's reconciled accessors.
- (C, after A's R2 accessor) M9 re-review R2: gate 'Release Morning' and other prison-release events on A's completed_custodial_term accessor (fine-only/community never qualify; a newer active sentence blocks).
- (B, after C's business-spec wiring fix) M10 real-engine verification: start a business, invest, and rent out through the real service in the browser at 390/320.
- (A, NEXT after the wages fix) D's M10 run: found_pair FAIL, so the business-account m10:capital leg isn't posted on founding (only the household transfer), breaking 'accounts never mixed'; plus project tax_deferred (zero_tax PENDING).

## Codex M10 review (docs/collab/M10/codex-m10-review.md), one task at a time
- (A, task 2) #6 current-year rent services the mortgage; #7 tax affordability counts income queued in the same phase.
- (A, task 3) #5 the market respects sector bands + diversification; #9 A side: tenancy transitions (vacancy -> unlet, no rent).
- (C, task 2) #3 business repair events debit the BUSINESS account via A's applier; #9 C side: vacancy events use A's tenancy transition.
- (A, after the music track/appliers) B M11 findings: project the player's posts history and a music-track summary in state.fame (B's feed falls back to cadence lines until then); confirm the baseline fame band name.
- (B, after A lands the above) M11 real-engine verification: open an account, post, grow, scandal + recovery, the music track via Occupation, at 390/320.

## Codex M11 review (docs/collab/M11/codex-m11-review.md), one task at a time
- (A, task 2) #5/#6 A side: eligibility queries C can reuse (posting quota left, gig eligibility).
- (C, task 2) #5 exhausted posting specs disabled with a reason; #6 music event options only advertise gigs the player can play (A's queries).
- (Claude, user 2026-11-22) When M11 is Codex-APPROVED: commit + push everything to dev, then STOP for the day (no new milestone dispatch).

## M11 polish from B's browser verification (kimi-b-verify-r2.md), after M11 approval
- (A) fame_view feed items: project a display `text` line (C content) + labelled engagement (likes/comments) per 02-contracts-B §1; feed currently shows raw `quiet_update — Chatterbox · 774`.
- (C) label template 'Become a %s' -> 'an' before vowels ('Become a Open Mic Regular').
- (B) header crowding at 320/390 when the fame chip shows (name truncates to 'M...').
- (B, Claude check 2026-12-19) Occupation music card: while on the track, hide the 5 disabled 'Become a ...' join tiles (show only advance / gigs / step away / manager). Screenshot kimi-b-verify-r2-music-advanced-390x844.png.

## From Claude's M11 final look (2026-12-19)
- (C) Fame post captions: several caption variants per post type (picked deterministically from post id) — feed currently repeats the same line for every post of a kind.
- (B) Fame feed rows: style as cards/separated rows with engagement on its own muted line, instead of one run-on text line.

## From M12 completion (Claude, 2026-12-19)
- (A) The public `break_up` / `divorce` commands leave the family-graph relationship/union edge `active`. M12 scenes are safe because their flags are partner-keyed and the ex drops out of the player's people list, but the graph and the projection disagree.
- (C) The royal identity card copy is wordy ("Royal birthright and marital consort status are separate..."). Trim it to one line.
- (C) The "Take a quiet day of royal rest" chip says "once per year" instead of its −8 stress effect. Check this after Batch 4.
- (A/C) `soc_sch_homework_copy` hard-lock reported by the M12 j8 run on one seed: every free option refused at resolve.

- 2026-12-23 (Kimi A, confirmed by Claude) **C next task:** (1) `take_loan` has no age gate: a newborn can borrow $5,000 (spec and dispatch). Require 18+. (2) `careers_apply` and `adopt_goal` are shown as enabled to a newborn but refused; the spec must use the dispatch age rule. (3) Layoff pop-up shows only "I lost my job (layoff)."; show the chosen option's story text first. Then update A's newborn pin in `tests/test_game_service.py`.
