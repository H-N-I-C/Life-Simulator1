/* M2 API adapter — the ONLY module that knows the wire shape.
 *
 * The backend contract is docs/collab/M2/02-contract.md. Every screen
 * consumes the normalized shapes from this module; if A's fixtures drift
 * from the frozen contract, only this file changes.
 *
 * Normalization is deliberately tolerant: M1-shaped states (no
 * education/work/... sections, plain action entries) still produce sane
 * empty structures so the UI degrades gracefully across A's rollout.
 */
"use strict";

export const ACTION_CATEGORIES = [
  "relationships", "family", "education", "work", "activities", "health",
  "finances",
];
// actions whose category renders in the General bucket (not a tab)
export const GENERAL_CATEGORIES = ["life", "other"];

export function normalizeState(raw) {
  const rawPeople = Array.isArray(raw.people) ? raw.people : [];
  // M4: the social edge (kind/closeness/circles/memory) travels on the
  // social group refs; attach it to the canonical people entries (copies,
  // people-array objects never mutated) so the Person page can render it.
  const socialEdges = {};
  if (raw.social && Array.isArray(raw.social.groups)) {
    for (const g of raw.social.groups) {
      for (const ref of g.people || []) {
        if (ref && typeof ref.id === "string" &&
            ref.social && !socialEdges[ref.id]) {
          socialEdges[ref.id] = ref.social;
        }
      }
    }
  }
  const people = rawPeople.map((p) =>
    p && !p.social && socialEdges[p.id]
      ? { ...p, social: socialEdges[p.id] } : p);
  const peopleById = {};
  for (const p of people) peopleById[p.id] = p;

  const sections = {
    education: raw.education || null,
    work: raw.work || null,
    health: raw.health || null,
    family: raw.family || null,
    finances: raw.finances || null,
  };

  const actions = (raw.available_actions || []).map(normalizeAction);
  const actionsByCategory = {};
  for (const cat of ACTION_CATEGORIES) actionsByCategory[cat] = [];
  actionsByCategory.other = [];
  for (const a of actions) {
    (actionsByCategory[a.category] || actionsByCategory.other).push(a);
  }

  return {
    raw,
    gameId: raw.game_id,
    revision: raw.revision,
    status: raw.status,
    playerId: raw.player_id,
    people,
    peopleById,
    player: peopleById[raw.player_id] || null,
    stats: raw.stats || {},
    money: typeof raw.money === "number" ? raw.money : 0,
    country: raw.country || "",
    journal: Array.isArray(raw.journal) ? raw.journal : [],
    sections,
    actions,
    actionsByCategory,
    pending: raw.pending_decision ? normalizeDecision(raw.pending_decision)
                                  : null,
    turn: raw.turn || null,
    // §Decision outcome (feel-pass F5): actual deltas of the most recent
    // resolve_decision, for C's outcome popup; null until the first resolve.
    lastDecisionOutcome: raw.last_decision_outcome || null,
    // M3 feature projections (additive): careers (A), skills (C) and the
    // education program view (B). The legacy M2 education section stays
    // under sections.education — the M3 programs view travels under
    // `education_programs` to avoid the key collision.
    careers: raw.careers || null,
    skills: raw.skills || null,
    educationFeature: raw.education_programs || null,
    // M4: group/invite refs are deliberately minimal on the wire; the
    // adapter fills appearance/relationship/role from the people entries
    // (same source person.js/event cards use) so feature modules render
    // real avatars and the family relationship bar.
    social: raw.social ? normalizeSocial(raw.social, peopleById) : null,
    // M5 (A-owned projection, frozen 02-contracts-A.md §Projections): the
    // adapter only joins loans/policies/arrears onto the holding rows so
    // the module can render badges — pure derivation, no new figures.
    assets: raw.assets ? normalizeAssets(raw.assets,
                                         typeof raw.money === "number"
                                           ? raw.money : 0) : null,
    // M6 (A-owned projection, frozen 02-contracts-A.md §7 + kickoff
    // ruling 1): pass-through only — pct and age_in are server-computed,
    // the adapter derives nothing.
    projects: raw.projects || null,
    // M7 (A's projection, frozen 02-contracts-A.md §9): pass-throughs
    // only — residence/pets/licences render verbatim; no state.trip
    // (kickoff ruling 6: tile-only holidays).
    places: raw.places || null,
    pets: raw.pets || null,
    licences: raw.licences || null,
    // M8 (A's projection, frozen 02-contracts-A.md §9 + kickoff rulings
    // 1-12): pass-throughs only — goals/achievements/heirlooms/will/
    // family_memory(+uncover_count) render verbatim; family_tree and
    // life_records likewise; no derived figures.
    legacy: raw.legacy || null,
    familyTree: raw.family_tree || null,
    lifeRecords: raw.life_records || null,
    // M9 (A's projection, frozen 02-contracts-A.md §10): pass-through
    // only — custody/active_case/record/years_left render verbatim;
    // no derived figures, no verdict simulation.
    justice: raw.justice || null,
    // M10 (A's projection, frozen 02-contracts-A.md §8): pass-through
    // only — businesses/portfolio/market/rentals/tax_deferred render
    // verbatim; revenue and profit never conflated, no client valuation.
    business: raw.business || null,
    // M11 (A's projection, frozen 02-contracts-A.md §9): pass-through
    // only — accounts/total_followers/fame_level/reputation/scandals/
    // posts_this_year render verbatim; no follower forecasts, no
    // client fame math.
    fame: raw.fame || null,
    // M12 (FROZEN §Projection): pure pass-through of A's royalty_view.
    royalty: raw.royalty || null,
    // M13 (FROZEN 03-freeze.md ruling 7): pure pass-through of A's
    // world_view — {year, state, label, reason_line, history}; the header
    // year, the World entry gate and the World panel all read this.
    world: raw.world || null,
    generation: raw.generation ?? 1,
    completedLives: Array.isArray(raw.completed_lives) ? raw.completed_lives
                                                       : [],
    // frozen M2c shape: dead states carry succession.eligible +
    // generation_next (older 'continuation' block still tolerated)
    succession: raw.succession || null,
    continuation: raw.continuation || null,
  };
}

/* Per-catalogue specs carry the target id inline (M5 dialect, extended by
 * M6/M7). First match wins; the module builds its command payload from the
 * result without inventing keys. */
function assetPayloadOf(a) {
  // M12 (FROZEN C payloads): action-keyed branches run BEFORE generic
  // single-key returns. Explicit person_id:null (revoke) must survive by
  // key presence, never truthiness; confirmed comes from inline spec.
  if (a.id === "royal_designate_heir") {
    const out = {
      confirmed: a.confirmed !== undefined ? a.confirmed : true,
    };
    if (Object.prototype.hasOwnProperty.call(a, "person_id")) {
      out.person_id = a.person_id;
    }
    return out;
  }
  if (a.id === "royal_abdicate" || a.id === "royal_request_return") {
    const out = {
      confirmed: a.confirmed !== undefined ? a.confirmed : true,
    };
    if (Object.prototype.hasOwnProperty.call(a, "kingdom_id")) {
      out.kingdom_id = a.kingdom_id;
    }
    return out;
  }
  if (a.id === "royal_household_visit") {
    return Object.prototype.hasOwnProperty.call(a, "kingdom_id")
      ? { kingdom_id: a.kingdom_id } : {};
  }
  if (a.id === "royal_duty") {
    return Object.prototype.hasOwnProperty.call(a, "duty_id")
      ? { duty_id: a.duty_id } : {};
  }
  if (a.id === "royal_rest") return {};
  if (a.home_id) return { home_id: a.home_id };
  if (a.car_id) {
    return { car_id: a.car_id,
             ...(a.condition ? { condition: a.condition } : {}) };
  }
  if (a.possession_id) return { possession_id: a.possession_id };
  if (a.product_id) return { product_id: a.product_id };
  if (a.loan_id) return { loan_id: a.loan_id };
  if (a.catalogue_id) return { catalogue_id: a.catalogue_id };
  if (a.project_id) return { project_id: a.project_id };
  if (a.city_id) return { city_id: a.city_id };
  if (a.species_id) return { species_id: a.species_id };
  if (a.pet_id) return { pet_id: a.pet_id };
  if (a.licence_id) {
    return { licence_id: a.licence_id,
             ...(a.stage ? { stage: a.stage } : {}) };
  }
  if (a.package_id) return { package_id: a.package_id };
  if (a.venue_id) return { venue_id: a.venue_id };
  // M8 (ruling 9): C's adopt_goal/abandon_goal specs carry the catalogue
  // goal_id inline (same M5 dialect).
  if (a.goal_id) return { goal_id: a.goal_id };
  // M9: C's crime/legal specs carry their target ids inline.
  if (a.crime_id) return { crime_id: a.crime_id };
  if (a.case_id) return { case_id: a.case_id };
  if (a.activity_id) return { activity_id: a.activity_id };
  // M10: C's business/investing/rental specs carry their target ids
  // inline (same M5 dialect). close_business advertises its variant in
  // close_reason; the command payload key is `reason` (sell|fold).
  if (a.close_reason) return { reason: a.close_reason };
  if (a.business_id) return { business_id: a.business_id };
  if (a.instrument_id) return { instrument_id: a.instrument_id };
  if (a.person_id) return { person_id: a.person_id };
  if (a.asset_id) return { asset_id: a.asset_id };
  // M10: fire_staff targets a persistent staff identity.
  if (a.staff_pid) return { staff_pid: a.staff_pid };
  // M11 (FROZEN C dialect): fame specs carry their target ids inline.
  // Post specs carry the platform AND the post kind together.
  if (a.platform_id) {
    return { platform_id: a.platform_id,
             ...(a.post_type_id ? { post_type_id: a.post_type_id } : {}) };
  }
  if (a.post_type_id) return { post_type_id: a.post_type_id };
  if (a.deal_id) return { deal_id: a.deal_id };
  if (a.role_id) return { role_id: a.role_id };
  if (a.gig_id) return { gig_id: a.gig_id };
  if (a.post_id) return { post_id: a.post_id };
  return null;
}

export function normalizeAction(a) {
  return {
    id: a.id,
    label: a.label,
    // M1 entries have no category; the UI buckets them sensibly.
    category: a.category ||
      (a.id === "spend_time" ? "relationships" :
       a.id === "age_up" ? "life" : "other"),
    targetId: a.target_id ?? null,
    targetLabel: a.target_label || null,
    inputs: (a.inputs || []).map(normalizeInput),
    knownCosts: a.known_costs || a.knownCosts || [],
    limits: a.limits || [],
    // M8: C's goal catalogue copy for the adopt_goal tiles/panel.
    description: a.description || null,
    // M12: optional server-projected effect chip labels (verbatim strings or {label}) and deltas.
    effects: Array.isArray(a.effects) ? a.effects : null,
    approvalDelta: Number.isInteger(a.approval_delta) ? a.approval_delta : null,
    stressDelta: Number.isInteger(a.stress_delta) ? a.stress_delta : null,
    // M13: world condition note on a quoted offer (home/rent), server
    // text verbatim; null in a steady world.
    conditionNote: a.condition_note || null,
    // Frozen M2 shape: ineligible/used actions are projected with
    // enabled:false and a precise reason.
    enabled: a.enabled !== false,
    reason: a.reason || "",
    // M5 (C's asset_specs dialect): per-catalogue specs carry the target
    // id inline (home_id/car_id/possession_id/product_id) rather than
    // target_id. Passed through verbatim so the Assets module can build
    // the command payload without inventing keys. M6 (projects) extends
    // the same dialect: catalogue_id for start_project, project_id for
    // add_hours/abandon_project, plus the advertised hours_options.
    // M7 (places/life) extends it again: city_id/species_id/pet_id/
    // licence_id(+stage)/package_id/venue_id (B §5, frozen C §2).
    assetPayload: assetPayloadOf(a),
    // M7: the fixed 18+ badge on nightlife venue tiles (frozen adults_only
    // flag; the under-18 refusal stays a visible disabled reason).
    adultsOnly: !!a.adults_only,
    // M6: the hours choices C advertises for start_project/add_hours.
    hoursOptions: a.hours_options || null,
    // M6: the advertised tradeoff cost copy shown beside the toggle.
    tradeoffReason: a.tradeoff_reason || a.tradeoffReason || null,
  };
}

export function normalizeInput(i) {
  return {
    id: i.id,
    type: i.type,               // "number" | "text" | "choice"
    label: i.label,
    required: !!i.required,
    min: i.min ?? null,
    max: i.max ?? null,
    choices: i.choices || null,
  };
}

export function normalizeDecision(d) {
  return {
    id: d.id,
    kind: d.kind || null,
    title: d.title,
    text: d.text,
    personIds: d.person_ids || [],
    inputs: (d.inputs || []).map(normalizeInput),
    options: (d.options || []).map(normalizeOption),
    continuation: d.continuation_after_resolve || null,
    // M13: world condition note (A attaches it to the pending offer),
    // server text verbatim; null in steady state.
    conditionNote: d.condition_note || null,
    // v2 §Choice (A, frozen v1): pure display metadata, null when unmapped.
    displayCategory: d.display_category || null,
  };
}

export function normalizeOption(o) {
  return {
    id: o.id,
    label: o.label,
    // Contract: pending options carry enabled + reason. Absent means enabled
    // (M1 semantics).
    enabled: o.enabled !== false,
    reason: o.reason || "",
    knownEffects: o.known_effects || o.knownEffects || [],
    knownCosts: o.known_costs || o.knownCosts || [],
    inputs: (o.inputs || []).map(normalizeInput),
  };
}

/* ---- journal entries referencing people (incl. deceased) -------------- */

export function journalPeople(entry, peopleById) {
  const out = [];
  for (const id of entry.person_ids || []) {
    if (peopleById[id]) out.push(peopleById[id]);
  }
  return out;
}

/* ---- M4 social --------------------------------------------------------- */

/* Group/invite person refs arrive minimal (id/name/age[/alive][/social]).
 * Fill appearance/relationship/role from the canonical people entries —
 * the same source person.js and the event cards use — so the social
 * module renders real portraits and the family relationship bar. Ref
 * fields always win; enrichment only fills what the wire omitted. */
export function normalizeSocial(rawSocial, peopleById) {
  const fill = (ref) => {
    if (!ref || typeof ref.id !== "string") return ref;
    const full = peopleById[ref.id];
    if (!full) return ref;
    return {
      ...full,
      ...ref,
      appearance: ref.appearance !== undefined ? ref.appearance
                                               : full.appearance,
      relationship: ref.relationship !== undefined ? ref.relationship
                                                   : full.relationship,
      role: ref.role !== undefined ? ref.role : full.role,
    };
  };
  const social = { ...rawSocial };
  if (Array.isArray(social.groups)) {
    social.groups = social.groups.map((g) => ({
      ...g,
      people: Array.isArray(g.people) ? g.people.map(fill) : g.people,
    }));
  }
  if (Array.isArray(social.invites)) {
    social.invites = social.invites.map((inv) =>
      inv && inv.host ? { ...inv, host: fill(inv.host) } : inv);
  }
  return social;
}

/* ---- M5 assets projection --------------------------------------------- */

/* A-owned projection (frozen docs/collab/M5/02-contracts-A.md §Projections):
   homes/cars/possessions/loans/policies/arrears. The adapter adds only
   presentation joins the wire deliberately splits: each car's policy and
   loan, each home's mortgage loan, and the arrears record per loan. All
   figures stay exactly as the server sent them — no client math. */
export function normalizeAssets(rawAssets, cash) {
  if (!rawAssets || typeof rawAssets !== "object") return null;
  const list = (v) => Array.isArray(v) ? v : [];
  const loans = list(rawAssets.loans).map((l) => ({ ...l }));
  const loanById = {};
  for (const l of loans) loanById[l.loan_id] = l;
  const arrearsByLoan = {};
  for (const a of list(rawAssets.arrears)) {
    if (a && typeof a.loan_id === "string") arrearsByLoan[a.loan_id] = a;
  }
  const policyByAsset = {};
  for (const p of list(rawAssets.policies)) {
    if (p && typeof p.asset_id === "string") policyByAsset[p.asset_id] = p;
  }
  const homes = list(rawAssets.homes).map((h) => ({
    ...h,
    mortgage: h && h.mortgage_id ? loanById[h.mortgage_id] || null : null,
  }));
  const cars = list(rawAssets.cars).map((c) => ({
    ...c,
    loan: c && c.loan_id ? loanById[c.loan_id] || null : null,
    policy: c ? policyByAsset[c.asset_id] || null : null,
  }));
  return {
    cash,
    net_worth: typeof rawAssets.net_worth === "number"
      ? rawAssets.net_worth : null,
    homes, cars,
    possessions: list(rawAssets.possessions).map((p) => ({ ...p })),
    loans: loans.map((l) => ({
      ...l,
      arrears: arrearsByLoan[l.loan_id] || null,
    })),
    policies: list(rawAssets.policies).map((p) => ({ ...p })),
    arrears: list(rawAssets.arrears).map((a) => ({ ...a })),
  };
}

/* ---- finances projection ---------------------------------------------- */

/* Returns rows suitable for a ledger table; empty when the service has not
   published finances yet (M1). */
export function financeRows(state) {
  const f = state.sections.finances;
  if (!f) return { estimate: null, ledger: [], debts: [] };
  return {
    estimate: f.annual_estimate || null,
    ledger: f.ledger || [],
    debts: f.debts || [],
    lastClosedTurn: f.last_closed_turn ?? null,
    balance: f.balance ?? state.money,
  };
}
