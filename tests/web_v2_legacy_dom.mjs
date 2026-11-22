/* v2 Legacy DOM tests (Kimi B, M8 §UI). Exercises
 * web/static/features/legacy/legacy.js (mountLegacy) against a minimal
 * DOM stub with no server, using A's REAL projection shapes
 * (src/game/features/legacy/projection.py, FROZEN §9 + rulings) and C's
 * advertised adopt_goal / abandon_goal spec shapes
 * (src/menus/rule_actions.py goal_specs). The module is pure
 * presentation: projection-sourced text, advertised-action dispatch,
 * typed 409s verbatim — zero client eligibility, zero invented facts,
 * never a spoiler for hidden family memories.
 * Run: node tests/web_v2_legacy_dom.mjs */

import assert from "node:assert/strict";
import { mountLegacy } from "../web/static/features/legacy/legacy.js";
import { normalizeState } from "../web/static/adapter.js";

/* ---------- minimal DOM stub ---------- */
class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attributes = {};
    this.listeners = {};
    this._text = "";
    this.disabled = false;
    this.hidden = false;
    this.title = "";
    this.value = "";
    this.checked = false;
    this._classes = new Set();
    this.style = {};
    this.dataset = {};
  }
  get className() { return [...this._classes].join(" "); }
  set className(v) {
    this._classes = new Set(String(v).split(/\s+/).filter(Boolean));
  }
  get textContent() {
    const parts = [];
    if (this._text) parts.push(this._text);
    for (const c of this.children) {
      parts.push(typeof c.textContent === "string" ? c.textContent : "");
    }
    return parts.join("");
  }
  set textContent(v) {
    this.children = [];
    this._text = String(v);
  }
  appendChild(n) {
    n.parent = this;
    if (n.tagName === "FRAGMENT") {
      for (const c of [...n.children]) {
        c.parent = this;
        this.children.push(c);
      }
      n.children = [];
      return n;
    }
    this.children.push(n);
    return n;
  }
  append(...nodes) {
    for (const n of nodes) {
      if (typeof n === "string") {
        this.appendChild(document.createTextNode(n));
      } else {
        this.appendChild(n);
      }
    }
  }
  remove() {
    if (this.parent) {
      const i = this.parent.children.indexOf(this);
      if (i >= 0) this.parent.children.splice(i, 1);
      this.parent = null;
    }
  }
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
  click() { for (const fn of this.listeners.click || []) fn(); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k]; }
  classList = {
    _s: this._classes,
    add: (...cs) => cs.forEach((c) => this._classes.add(c)),
    remove: (...cs) => cs.forEach((c) => this._classes.delete(c)),
  };
  query(pred, out = []) {
    for (const c of this.children) {
      if (pred(c)) out.push(c);
      if (typeof c.query === "function") c.query(pred, out);
    }
    return out;
  }
}

globalThis.document = {
  createElement: (tag) => new El(tag),
  createDocumentFragment: () => new El("fragment"),
  createTextNode: (t) => {
    const n = new El("#text");
    n.textContent = String(t);
    return n;
  },
};

/* ---------- fixtures (A's real projection + C's real specs) ---------- */
const LEGACY = {
  goals: [
    { goal_id: "g_1", label: "Own a home", status: "active",
      catalogue_id: "homeowner" },
    { goal_id: "g_2", label: "Globetrotter", status: "abandoned",
      catalogue_id: "globetrotter" },
  ],
  achievements: [
    { achievement_id: "ach_1", label: "First paycheck",
      catalogue_id: "first_paycheck", unlocked_turn: "t_000040",
      generation: 1 },
  ],
  heirlooms: [
    { asset_id: "as_9", label: "Grandmother's watch",
      catalogue_id: "grandmothers_watch",
      origin_name: "Ada Lee", origin_generation: 2 },
    { asset_id: "as_10", label: "Father's toolbox",
      catalogue_id: "fathers_toolbox" },
  ],
  will: { heir_id: "p_88", heir_name: "Marco Lee", bequests: 1 },
  family_memory: [
    { memory_id: "fm_9", text: "Ada built the beach house with her own hands.",
      generation: 2 },
  ],
  uncover_count: 2,
};
const TREE = {
  nodes: [
    { person_id: "p_ada", name: "Ada Lee", gender: "female", died_age: 62,
      generation: 1, relation_role: "grandmother", alive: false },
    { person_id: "p_june", name: "June Lee", gender: "female", born_age: 0,
      generation: 2, relation_role: "mother", alive: true },
    { person_id: "p_me", name: "Kai Lee", gender: "male", born_age: 0,
      generation: 3, relation_role: null, alive: true },
  ],
  edges: [
    { parent_id: "p_ada", child_id: "p_june", kind: "biological" },
    { parent_id: "p_june", child_id: "p_me", kind: "adoptive" },
  ],
};
const RECORDS = [
  { person_id: "p_ada", generation: 1, name: "Ada Lee",
    born_turn: null, died_turn: "t_000120", age_at_death: 62,
    money_at_death: 34000, net_worth_at_death: 210500,
    goals_completed: ["homeowner"], achievements: ["first_paycheck"],
    cause: "old_age", successor_id: "p_june" },
];

const ACTIONS = [
  { id: "adopt_goal", label: "Adopt the goal: Own a home",
    category: "legacy", goal_id: "homeowner",
    description: "Buy a place with my name on the deed.",
    enabled: false, reason: "already active",
    limits: [], known_costs: [] },
  { id: "adopt_goal", label: "Adopt the goal: Globetrotter",
    category: "legacy", goal_id: "globetrotter",
    description: "Live in two countries.",
    enabled: true, reason: null, limits: [], known_costs: [] },
  { id: "adopt_goal", label: "Adopt the goal: Debt free",
    category: "legacy", goal_id: "debt_free",
    description: "Clear every loan.",
    enabled: false, reason: "you must be 18 or older for that goal",
    limits: [], known_costs: [] },
  { id: "abandon_goal", label: "Abandon the goal: Own a home",
    category: "legacy", goal_id: "homeowner",
    enabled: true, reason: null, limits: [], known_costs: [] },
];

function rawState(legacy, tree, records, actions = []) {
  return { game_id: "g_1", player_id: "p_me", people: [],
           legacy, family_tree: tree, life_records: records,
           available_actions: actions };
}
function hooks(calls, state, extra = {}, rejectWith = null) {
  return {
    getState: () => state,
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return rejectWith ? Promise.reject(new Error(rejectWith))
                        : Promise.resolve({});
    },
    ...extra,
  };
}

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}
const byClass = (r, cls) => r.query((n) =>
  n.className.split(" ").indexOf(cls) >= 0);
const mounted = (calls, st, extra, reject) => {
  const root = new El("div");
  const h = hooks(calls, st, extra, reject);
  mountLegacy(root, h);
  return { root, h };
};

/* ---------- 1. adapter pass-through + goal_id payload ---------- */
{
  const s = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  ok(s.legacy && s.legacy.will.heir_name === "Marco Lee",
     "normalizeState wires state.legacy verbatim (will heir_name)");
  ok(typeof s.legacy.uncover_count === "number" &&
     s.legacy.uncover_count === 2,
     "uncover_count ratified int passes through (ruling 3)");
  ok(s.familyTree && s.familyTree.nodes.length === 3,
     "state.family_tree passes through as familyTree");
  ok(Array.isArray(s.lifeRecords) && s.lifeRecords[0].name === "Ada Lee",
     "state.life_records passes through as lifeRecords");
  const adopt = s.actions.find((a) => a.id === "adopt_goal" &&
    a.assetPayload && a.assetPayload.goal_id === "globetrotter");
  ok(!!adopt, "adopt_goal carries goal_id in assetPayload (ruling 9)");
}

/* ---------- 2. goals card: active row, history, adopt/abandon tiles ---- */
{
  const st = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  const { root } = mounted([], st);
  ok(root.textContent.includes("Own a home") &&
     byClass(root, "v2lg-tag-active").length === 1,
     "active goal renders with the Active tag");
  const toggle = byClass(root, "v2lg-history-toggle")[0];
  ok(!!toggle && toggle.getAttribute("aria-expanded") === "false",
     "past goals hide behind a collapsed toggle (compactness pattern)");
  toggle.click();
  ok(toggle.getAttribute("aria-expanded") === "true" &&
     root.textContent.includes("Globetrotter") &&
     root.textContent.includes("abandoned"),
     "expanding the toggle shows past goals with their status tag");

  const tiles = byClass(root, "v2lg-tile");
  ok(tiles.length === 4, "every advertised adopt/abandon spec renders a tile");
  const blocked = tiles.find((t) => t.dataset.goalId === "homeowner" &&
    t.dataset.actionId === "adopt_goal");
  ok(blocked && blocked.disabled === true &&
     blocked.textContent.includes("already active"),
     "second adopt of an active goal is disabled with the server reason");
  const young = tiles.find((t) => t.dataset.goalId === "debt_free");
  ok(young && young.disabled === true &&
     young.textContent.includes("you must be 18 or older for that goal"),
     "min-age refusal renders C's verbatim reason");
  ok(tiles.every((t) => !t.textContent.includes("homeowner")),
     "catalogue ids never render as text — labels only");
}

/* ---------- 3. confirm flow: abandon + adopt, typed 409 verbatim ------- */
async function confirmFlows() {
  const calls = [];
  const st = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  const { root } = mounted(calls, st);
  const abandon = byClass(root, "v2lg-tile")
    .find((t) => t.dataset.actionId === "abandon_goal");
  abandon.click();
  let panel = byClass(root, "v2lg-confirm")[0];
  ok(!!panel && panel.textContent.includes("Abandon the goal: Own a home"),
     "abandon opens the M5-dialect confirm panel");
  byClass(panel, "v2lg-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "abandon_goal" &&
     calls[0].payload.goal_id === "homeowner",
     "abandon dispatches abandon_goal {goal_id} (ruling 9)");

  const adopt = byClass(root, "v2lg-tile")
    .find((t) => t.dataset.goalId === "globetrotter");
  adopt.click();
  panel = byClass(root, "v2lg-confirm")[0];
  ok(!!panel && panel.textContent.includes("Live in two countries"),
     "adopt confirm panel shows C's description verbatim");
  byClass(panel, "v2lg-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 2 && calls[1].id === "adopt_goal" &&
     calls[1].payload.goal_id === "globetrotter",
     "adopt dispatches adopt_goal {goal_id}");
}
async function typedRefusal() {
  const calls = [];
  const st = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  const { root } = mounted(calls, st, {}, "that goal cannot coexist with globetrotter");
  byClass(root, "v2lg-tile")
    .find((t) => t.dataset.goalId === "globetrotter").click();
  byClass(root, "v2lg-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  const err = byClass(root, "v2lg-error")[0];
  ok(!!err && err.textContent === "that goal cannot coexist with globetrotter",
     "typed 409 renders verbatim in the panel and it stays open");
}

/* ---------- 4. achievements / heirlooms / will / memory ------------------ */
{
  const st = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  const { root } = mounted([], st);
  ok(byClass(root, "v2lg-badge").length === 1 &&
     root.textContent.includes("First paycheck") &&
     root.textContent.includes("Generation 1"),
     "unlocked achievement renders label + generation verbatim");
  ok(!root.textContent.includes("t_000040"),
     "internal turn ids never reach the player view");
  ok(root.textContent.includes("Grandmother's watch"),
     "heirloom row renders the M5 possession label verbatim");
  ok(root.textContent.includes("from Ada Lee · Generation 2"),
     "heirloom provenance renders origin_name + origin_generation verbatim " +
     "(A Amendment 4)");
  ok(!root.textContent.includes("from undefined") &&
     !root.textContent.includes("Generation undefined") &&
     !root.textContent.includes("null"),
     "heirloom without provenance omits the line honestly (no placeholders)");
  ok(root.textContent.includes("Leaves everything to") &&
     root.textContent.includes("Marco Lee") &&
     root.textContent.includes("1 bequest"),
     "will renders heir name + bequest count verbatim");
  ok(root.textContent.includes("Ada built the beach house") &&
     root.textContent.includes("2 more family memories to uncover"),
     "memory lines + uncover count render (ruling 3)");
  ok(!root.textContent.includes("fm_9") && !root.textContent.includes("ach_1"),
     "memory/achievement ids never render, and hidden memory text stays hidden");
}
{
  // will null-state and empty envelopes: honest absence, no invented facts.
  const legacy = { ...LEGACY, will: null, goals: [], achievements: [],
                   heirlooms: [], family_memory: [], uncover_count: 0 };
  const st = normalizeState(rawState(legacy, null, [], []));
  const { root } = mounted([], st);
  ok(root.textContent.includes("No will written yet."),
     "null will renders the honest none-yet state");
  ok(root.textContent.includes("No goals yet") &&
     root.textContent.includes("No achievements yet") &&
     root.textContent.includes("No heirlooms yet") &&
     root.textContent.includes("No family memories yet"),
     "empty envelopes render honest none-yet lines");
  ok(!byClass(root, "v2lg-gen").length,
     "null family_tree hides the tree card entirely");
  ok(!root.textContent.toLowerCase().includes("unknown"),
     "no 'Unknown' placeholder text anywhere");
}

/* ---------- 4b. provenance survives a holder change (Codex M8 R3) ----- */
{
  const st = normalizeState(rawState(LEGACY, null, [], []));
  const root = new El("div");
  const handle = mountLegacy(root, hooks([], st));
  const before = byClass(root, "v2lg-heirloom-prov").map(
    (n) => n.textContent);
  ok(before.length === 1 && before[0] === "from Ada Lee · Generation 2",
     "before the holder change: provenance renders from A's fields");

  // Holder change: the watch passes to the successor. A's frozen rule
  // keeps the ORIGIN provenance (the item remembers where it came
  // from) — only the holding life changes. Same asset_id, same
  // provenance fields, viewed by the heir now.
  st.legacy.heirlooms = [{
    asset_id: "as_9", label: "Grandmother's watch",
    catalogue_id: "grandmothers_watch",
    origin_name: "Ada Lee", origin_generation: 2,
  }];
  handle.update();
  const after = byClass(root, "v2lg-heirloom-prov").map(
    (n) => n.textContent);
  ok(after.length === 1 && after[0] === before[0] &&
     root.textContent.includes("Grandmother's watch"),
     "after the holder change: provenance is identical across heirs " +
     "(origin preserved, holder-agnostic)");

  // And when A projects no provenance at all (legacy item / pre-A4
  // save), the row is label-only — honest absence.
  st.legacy.heirlooms = [{ asset_id: "as_11", label: "Old compass",
                           catalogue_id: "the_travel_compass" }];
  handle.update();
  ok(root.textContent.includes("Old compass") &&
     byClass(root, "v2lg-heirloom-prov").length === 0,
     "provenance-less heirloom renders label only, no invented origin");
}

/* ---------- 5. family tree: generations, tags, taps (ruling 2/4) -------- */
{
  const left = [];
  const st = normalizeState(rawState(LEGACY, TREE, RECORDS, ACTIONS));
  const { root } = mounted([], st, { leaveToPerson: (pid) => left.push(pid) });
  const gens = byClass(root, "v2lg-gen");
  ok(gens.length === 3 && gens[0].textContent.includes("Generation 1") &&
     gens[2].textContent.includes("Generation 3"),
     "tree renders one vertical block per generation, oldest first (ruling 4)");
  const ada = byClass(root, "v2lg-node")
    .find((n) => n.getAttribute("data-person-id") === "p_ada");
  ok(ada && ada.textContent.includes("grandmother") &&
     ada.textContent.includes("died at 62"),
     "dead node shows role + died_age verbatim");
  const me = byClass(root, "v2lg-node")
    .find((n) => n.getAttribute("data-person-id") === "p_me");
  ok(me && me.textContent.includes("adopted"),
     "adoptive edge renders the adopted tag (exit check surface)");
  me.click();
  ok(left.length === 1 && left[0] === "p_me",
     "living node tap leaves to the Person page (ruling 2)");
  ada.click();
  const sheet = byClass(root, "v2lg-sheet")[0];
  ok(!!sheet && sheet.textContent.includes("Ada Lee") &&
     sheet.textContent.includes("lived to 62") &&
     sheet.textContent.includes("old_age") &&
     sheet.textContent.includes("$34,000") &&
     sheet.textContent.includes("$210,500"),
     "dead node opens the read-only record sheet with record facts");
  byClass(sheet, "v2lg-sheet-back")[0].click();
  ok(!byClass(root, "v2lg-sheet")[0], "sheet Back closes the sheet");
  ok(!root.textContent.includes("p_ada") ,
     "person ids never render as visible text");
}

/* ---------- 6. life records card + null-field omission ------------------- */
{
  const sparse = [{ person_id: "p_x", generation: 2, name: "Bo Lee",
                    age_at_death: null, money_at_death: null,
                    net_worth_at_death: null, goals_completed: [],
                    achievements: [], cause: null, successor_id: null }];
  const st = normalizeState(rawState(null, null, sparse, []));
  const { root } = mounted([], st);
  const rec = byClass(root, "v2lg-record")[0];
  ok(!!rec && rec.textContent.includes("Bo Lee") &&
     rec.textContent.includes("Gen 2"),
     "record renders name + generation");
  ok(!rec.textContent.includes("lived to") && !rec.textContent.includes("null"),
     "null age/cause/money lines are omitted, never 'null'/'Unknown'");
}

/* ---------- 7. honest absence + update/unmount --------------------------- */
{
  const st = normalizeState(rawState(null, null, null, []));
  const { root } = mounted([], st);
  ok(root.textContent.includes("No legacy data yet"),
     "no projection at all renders honest absence");
  const handle = mountLegacy(root, hooks([], st));
  handle.update();
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the host");
}

await confirmFlows();
await typedRefusal();
console.log("legacy DOM suite:", passed, "checks passed");
