/* v2 Places DOM tests (Kimi B, M7 §UI). Exercises
 * web/static/features/places/places.js (mountPlaces) against a minimal
 * DOM stub with no server, using the FROZEN projection shape from
 * docs/collab/M7/02-contracts-A.md §9 + kickoff rulings 1-11
 * (residence verbatim, one currency, licences on Assets). The module is
 * pure presentation: projection-sourced figures, advertised-action
 * dispatch, typed 409s verbatim — zero client eligibility.
 * Run: node tests/web_v2_places_dom.mjs */

import assert from "node:assert/strict";
import { mountPlaces } from "../web/static/features/places/places.js";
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
    for (const c of this.children) parts.push(c.textContent);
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
  remove() {
    if (this.parent) {
      const i = this.parent.children.indexOf(this);
      if (i >= 0) this.parent.children.splice(i, 1);
      this.parent = null;
    }
  }
  append(...nodes) { for (const n of nodes) this.appendChild(n); }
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
      c.query(pred, out);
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

/* ---------- frozen fixtures ---------- */
const PLACES = {
  residence: { city_id: "harbour_city", label: "Harbour City",
               country: "Australia", tier: "high" },
};
const LICENCES = [
  { licence_id: "driving", label: "Driving licence", stage: "learner",
    country_issued: "Australia",
    attempts_used_this_year: { theory: 1, practical: 0 } },
];

const ACTIONS = [
  { id: "move_city", label: "Old Harbour", category: "places",
    city_id: "old_harbour", enabled: false,
    reason: "you need $2,000 saved to make the move",
    known_costs: [{ label: "Moving company", amount: 2500 }] },
  { id: "move_city", label: "Harbour City", category: "places",
    city_id: "harbour_city", enabled: false,
    reason: "already your home" },
  { id: "move_city", label: "Port Verde", category: "places",
    city_id: "port_verde", enabled: true,
    known_costs: [{ label: "Moving company", amount: 800 }] },
  { id: "licence_test", label: "Sit the practical (Driving licence)",
    category: "places", licence_id: "driving", stage: "practical",
    enabled: true, known_costs: [{ label: "Test fee", amount: 80 }] },
  { id: "licence_test", label: "Sit the theory (Driving licence)",
    category: "places", licence_id: "driving", stage: "theory",
    enabled: false, reason: "you already passed the theory test" },
];

function rawState(places, pets, licences, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           places, pets, licences, available_actions: actions };
}

function hooks(calls, state, rejectWith = null) {
  return {
    getState: () => state,
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return rejectWith ? Promise.reject(new Error(rejectWith))
                        : Promise.resolve({});
    },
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
const tileOf = (root, cityId) => byClass(root, "v2pl-tile")
  .find((t) => t.dataset.cityId === cityId);

/* ---------- 1. adapter pass-through ---------- */
{
  const s = normalizeState(rawState(PLACES, [], LICENCES, ACTIONS));
  ok(s.places && s.places.residence.label === "Harbour City",
     "normalizeState wires state.places verbatim");
  ok(Array.isArray(s.pets) && s.licences.length === 1,
     "pets/licences pass through (pets [] here, licences intact)");
  const mv = s.actions.find((a) => a.id === "move_city" &&
    a.assetPayload && a.assetPayload.city_id === "port_verde");
  ok(!!mv, "move_city city_id passed as assetPayload");
  const test = s.actions.find((a) => a.id === "licence_test" &&
    a.assetPayload && a.assetPayload.licence_id === "driving");
  ok(test && test.assetPayload.stage === "practical",
     "licence_test carries licence_id + stage in assetPayload");
}

/* ---------- 2. residence card ---------- */
{
  const root = new El("div");
  mountPlaces(root, hooks([], normalizeState(
    rawState(PLACES, [], LICENCES, ACTIONS))), PLACES);
  ok(root.textContent.includes("Harbour City, Australia"),
     "residence line renders label + country verbatim");
  const tier = byClass(root, "v2pl-tier-high")[0];
  ok(!!tier && tier.textContent === "high",
     "tier tag renders from A's data verbatim");
}

/* ---------- 3. move tiles: reasons + confirm flow ---------- */
async function moveFlow() {
  const calls = [];
  const root = new El("div");
  mountPlaces(root, hooks(calls, normalizeState(
    rawState(PLACES, [], LICENCES, ACTIONS))), PLACES);

  const poor = tileOf(root, "old_harbour");
  ok(poor && poor.disabled === true &&
     poor.textContent.includes("you need $2,000 saved to make the move"),
     "ineligible city tile is disabled with the server reason visible");
  const home = tileOf(root, "harbour_city");
  ok(home && home.disabled === true &&
     home.textContent.includes("already your home"),
     "current city tile is disabled (already home)");
  ok(byClass(root, "v2pl-tile").length === 3,
     "every advertised city renders a tile — none hidden");

  const go = tileOf(root, "port_verde");
  go.click();
  const panel = byClass(root, "v2pl-confirm")[0];
  ok(!!panel, "clicking an enabled city opens the confirm panel");
  ok(panel.textContent.includes("Moving company") &&
     panel.textContent.includes("-$800"),
     "confirm panel renders the known_costs line verbatim (one currency)");
  byClass(panel, "v2pl-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "move_city" &&
     calls[0].payload.city_id === "port_verde",
     "confirm dispatches move_city with {city_id}");
  ok(!byClass(root, "v2pl-confirm")[0],
     "panel closes after a successful dispatch");
}

/* ---------- 4. typed 409 renders verbatim ---------- */
async function moveRefusal() {
  const calls = [];
  const root = new El("div");
  mountPlaces(root, hooks(calls, normalizeState(
    rawState(PLACES, [], LICENCES, ACTIONS)), "you need $2,000 saved to make the move"),
    PLACES);
  tileOf(root, "port_verde").click();
  byClass(root, "v2pl-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  const err = byClass(root, "v2pl-error")[0];
  ok(!!err && err.textContent === "you need $2,000 saved to make the move",
     "typed 409 reason renders verbatim in the panel");
  ok(byClass(root, "v2pl-confirm")[0],
     "panel stays open so the player can cancel after a refusal");
  byClass(root, "v2pl-cancel")[0].click();
  ok(!byClass(root, "v2pl-confirm")[0], "cancel closes the panel");
}

/* ---------- 5. licences card ---------- */
async function licenceFlow() {
  const calls = [];
  const root = new El("div");
  mountPlaces(root, hooks(calls, normalizeState(
    rawState(PLACES, [], LICENCES, ACTIONS))), PLACES);
  ok(root.textContent.includes("Learner") &&
     root.textContent.includes("Issued in Australia") &&
     root.textContent.includes("Theory: 1 used this year"),
     "licence row renders stage, country and attempts verbatim from A");
  const minis = byClass(root, "v2pl-mini");
  ok(minis.length === 2, "two advertised test tiles render");
  const theory = minis.find((m) =>
    (m.getAttribute("aria-label") || "").includes("theory"));
  ok(theory && theory.disabled === true &&
     theory.textContent.includes("you already passed the theory test"),
     "wrong-stage tile is disabled with the server reason");
  const practical = minis.find((m) =>
    (m.getAttribute("aria-label") || "").includes("practical"));
  practical.click();
  const panel = byClass(root, "v2pl-confirm")[0];
  ok(!!panel && panel.textContent.includes("Test fee"),
     "practical confirm panel shows the fee line");
  byClass(panel, "v2pl-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "licence_test" &&
     calls[0].payload.licence_id === "driving" &&
     calls[0].payload.stage === "practical",
     "licence_test dispatches {licence_id, stage}");
}

/* ---------- 5b. licence sections without an A row (never-attempted) ---- */
{
  const root = new El("div");
  const st = normalizeState(rawState(PLACES, [], [], ACTIONS));
  st.licences = [];
  mountPlaces(root, hooks([], st), PLACES);
  const heads = byClass(root, "v2pl-licence");
  ok(heads.length === 1, "one licence section renders from C's specs alone");
  ok(heads[0].textContent.includes("Driving licence") &&
     heads[0].textContent.includes("Not started"),
     "section title falls back to the licence label inside C's spec text");
  ok(byClass(heads[0], "v2pl-mini").length === 2,
     "both test tiles render under the unstarted licence");
  ok(!heads[0].textContent.includes("Issued in"),
     "no invented issue details without an A row");
}

/* ---------- 6. honest absence + update/unmount ---------- */
async function lifecycle() {
  const root = new El("div");
  const st = normalizeState(rawState(null, null, null, []));
  mountPlaces(root, hooks([], st), null);
  ok(root.textContent.includes("No place data yet"),
     "null projection renders honest absence");
  const handle = mountPlaces(root, hooks([], st), PLACES);
  handle.update(null);
  ok(root.textContent.includes("No place data yet"),
     "update(null) unwinds to honest absence");
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the host");

  // Residence null (unresolved) hides the whole module content.
  const root2 = new El("div");
  mountPlaces(root2, hooks([], normalizeState(
    rawState({ residence: null }, [], [], []))), { residence: null });
  ok(root2.textContent.includes("No place data yet"),
     "unresolved residence hides the module content (A §8 guarantee)");
}

await moveFlow();
await moveRefusal();
await licenceFlow();
await lifecycle();
console.log("places DOM suite:", passed, "checks passed");
