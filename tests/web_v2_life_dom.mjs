/* v2 Life DOM tests (Kimi B, M7 §UI). Exercises
 * web/static/features/life/life.js (mountLife) against a minimal DOM
 * stub with no server, using the FROZEN projection shape from
 * docs/collab/M7/02-contracts-A.md §9 + kickoff rulings 1-11 (no
 * state.trip — tile-only holidays; 18+ badge visible; pet status
 * vocabulary only; never a lifespan countdown). Pure presentation:
 * advertised-action dispatch, known_costs verbatim, typed 409s
 * verbatim, zero client eligibility, zero stat spoilers.
 * Run: node tests/web_v2_life_dom.mjs */

import assert from "node:assert/strict";
import { mountLife } from "../web/static/features/life/life.js";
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
const PETS = [
  { pet_id: "pet_1", name: "Biscuit", species_id: "shelter_dog",
    label: "Shelter dog", age_years: 4, care_cost_per_year: 650,
    status: "healthy" },
  { pet_id: "pet_2", name: "Mochi", species_id: "old_cat",
    label: "Senior cat", age_years: 12, care_cost_per_year: 500,
    status: "getting_on" },
];

const ACTIONS = [
  { id: "pet_care", label: "Vet visit for Biscuit", category: "life",
    pet_id: "pet_1", enabled: true,
    inputs: [{ id: "kind", type: "choice", label: "Kind of care",
               required: true,
               choices: [{ id: "vet", label: "Vet visit" },
                         { id: "groom", label: "Grooming" }] }],
    known_costs: [{ label: "Vet visit", amount: 90 }] },
  { id: "rehome_pet", label: "Rehome Biscuit", category: "life",
    pet_id: "pet_1", enabled: true,
    inputs: [{ id: "reason", type: "choice", label: "Where to",
               required: true,
               choices: [{ id: "shelter", label: "Back to the shelter" },
                         { id: "give", label: "Give to a friend" }] }] },
  { id: "adopt_pet", label: "Adopt a Shelter dog", category: "life",
    species_id: "shelter_dog", enabled: true,
    inputs: [{ id: "name", type: "text", label: "Pet name",
               required: true }],
    known_costs: [{ label: "Adoption fee", amount: 120 }] },
  { id: "adopt_pet", label: "Adopt a Senior cat", category: "life",
    species_id: "old_cat", enabled: false,
    reason: "your rental does not allow pets",
    known_costs: [{ label: "Adoption fee", amount: 0 }] },
  { id: "book_holiday", label: "A week at the beach", category: "life",
    package_id: "beach_week", enabled: true,
    known_costs: [{ label: "Package", amount: 900 }] },
  { id: "nightlife_visit", label: "The Quays", category: "life",
    venue_id: "the_quays", enabled: true, adults_only: true,
    known_costs: [{ label: "Cover charge", amount: 15 }] },
  { id: "nightlife_visit", label: "The Night Owl", category: "life",
    venue_id: "the_night_owl", enabled: false, adults_only: true,
    reason: "you must be 18 or older" },
];

function rawState(pets, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           pets, available_actions: actions };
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
const tileWith = (root, key) => byClass(root, "v2li-tile")
  .find((t) => t.dataset.targetId === key);
const flush = () => Promise.resolve().then(() => Promise.resolve());

const openAdopt = (root) => {
  const tog = byClass(root, "v2li-start-toggle")[0];
  if (tog && tog.getAttribute("aria-expanded") !== "true") tog.click();
};

/* ---------- 1. adapter pass-through ---------- */
{
  const s = normalizeState(rawState(PETS, ACTIONS));
  ok(Array.isArray(s.pets) && s.pets[0].name === "Biscuit",
     "normalizeState wires state.pets verbatim");
  const adopt = s.actions.find((a) => a.id === "adopt_pet" &&
    a.assetPayload && a.assetPayload.species_id === "shelter_dog");
  ok(!!adopt && adopt.inputs[0].id === "name" && adopt.inputs[0].required,
     "adopt_pet carries species_id + the advertised name input");
  const venue = s.actions.find((a) => a.id === "nightlife_visit" &&
    a.assetPayload && a.assetPayload.venue_id === "the_quays");
  ok(venue && venue.adultsOnly === true,
     "nightlife adults_only comes through as the adultsOnly flag");
  const care = s.actions.find((a) => a.id === "pet_care");
  ok(care && care.assetPayload.pet_id === "pet_1" &&
     care.inputs[0].choices.length === 2,
     "pet_care carries pet_id + the advertised kind choices");
}

/* ---------- 2. pet rows ---------- */
{
  const root = new El("div");
  mountLife(root, hooks([], normalizeState(rawState(PETS, ACTIONS))), PETS);
  ok(root.textContent.includes("Biscuit") &&
     root.textContent.includes("Shelter dog") &&
     root.textContent.includes("4 yrs") &&
     root.textContent.includes("~$650/yr care"),
     "pet row renders name, species, age and care cost verbatim");
  ok(root.textContent.includes("Mochi") &&
     byClass(root, "v2li-tag-getting_on").length === 1,
     "'getting_on' maps to the gentle 'Getting on' tag");
  ok(!byClass(root, "v2li-tag-healthy").length,
     "'healthy' renders no tag (nothing to say)");
  ok(!root.textContent.match(/\d+\s*years?\s*left/i),
     "no lifespan countdown anywhere (no-spoiler pin)");
  const minis = byClass(root, "v2li-mini");
  ok(minis.some((m) => m.textContent.trim() === "Vet visit") &&
     minis.some((m) => m.textContent.includes("Rehome")) &&
     minis.every((m) => (m.getAttribute("aria-label") || "")
       .includes("Biscuit")),
     "pet_care mini keeps the kind ('Vet visit'), drops the pet suffix; full label in aria-label");
}

/* ---------- 3. adopt flow: name input + payload ---------- */
async function adoptFlow() {
  const calls = [];
  const root = new El("div");
  mountLife(root, hooks(calls, normalizeState(rawState(PETS, ACTIONS))), PETS);
  const tog = byClass(root, "v2li-start-toggle")[0];
  ok(!!tog && tog.getAttribute("aria-expanded") === "false" &&
     tog.textContent.includes("2 options"),
     "adopt catalogue renders as a collapsed toggle row with the option count");
  ok(byClass(root, "v2li-tile").filter((x) =>
    x.dataset.actionId === "adopt_pet").length === 0,
     "no adopt tiles while collapsed");
  openAdopt(root);
  ok(byClass(root, "v2li-tile").filter((x) =>
    x.dataset.actionId === "adopt_pet").length === 2,
     "toggle expands the adopt tiles");
  tileWith(root, "shelter_dog").click();
  const panel = byClass(root, "v2li-confirm")[0];
  ok(!!panel && panel.textContent.includes("Adoption fee"),
     "adopt confirm shows the fee line");
  const findName = () => {
    const p = byClass(root, "v2li-confirm")[0];
    return byClass(p, "v2li-input").map((w) =>
      w.query((n) => n.tagName === "INPUT")[0]).filter(Boolean)[0];
  };
  const nameInput = findName();
  ok(!!nameInput, "adopt confirm carries the name text input");
  byClass(panel, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 0 && byClass(root, "v2li-error")[0] &&
     byClass(root, "v2li-error")[0].textContent.includes("required"),
     "empty required name is client-guarded: no send, visible note");
  findName().value = "  ";
  byClass(root, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 0, "whitespace-only name is still guarded");
  findName().value = "Rusty";
  byClass(root, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 1 && calls[0].id === "adopt_pet" &&
     calls[0].payload.species_id === "shelter_dog" &&
     calls[0].payload.name === "Rusty",
     "adopt dispatches {species_id, name}");
}

/* ---------- 4. pet care + rehome choice payloads ---------- */
async function careAndRehome() {
  const calls = [];
  const root = new El("div");
  mountLife(root, hooks(calls, normalizeState(rawState(PETS, ACTIONS))), PETS);
  const careMini = byClass(root, "v2li-mini")
    .find((m) => m.textContent.includes("Vet visit"));
  careMini.click();
  let panel = byClass(root, "v2li-confirm")[0];
  const sel = byClass(panel, "v2li-input").map((w) =>
    w.query((n) => n.tagName === "SELECT")[0]).filter(Boolean)[0];
  ok(!!sel && sel.dataset.inputId === "kind",
     "pet_care confirm renders the advertised kind select");
  sel.value = "groom";
  byClass(panel, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 1 && calls[0].payload.pet_id === "pet_1" &&
     calls[0].payload.kind === "groom",
     "pet_care dispatches {pet_id, kind} from the select");

  const rehomeMini = byClass(root, "v2li-mini")
    .find((m) => m.textContent.includes("Rehome"));
  rehomeMini.click();
  panel = byClass(root, "v2li-confirm")[0];
  ok(byClass(panel, "v2li-confirm-go")[0].textContent === "Rehome",
     "rehome confirm button reads 'Rehome' (the no-trap exit)");
  const rsel = byClass(panel, "v2li-input").map((w) =>
    w.query((n) => n.tagName === "SELECT")[0]).filter(Boolean)[0];
  rsel.value = "shelter";
  byClass(panel, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 2 && calls[1].payload.pet_id === "pet_1" &&
     calls[1].payload.reason === "shelter",
     "rehome dispatches {pet_id, reason} from the select");
}

/* ---------- 5. typed 409 verbatim + cancel ---------- */
async function refusal() {
  const calls = [];
  const root = new El("div");
  mountLife(root, hooks(calls, normalizeState(rawState(PETS, ACTIONS)),
                         "your rental does not allow pets"), PETS);
  openAdopt(root);
  tileWith(root, "shelter_dog").click();
  const nameInput = byClass(byClass(root, "v2li-confirm")[0], "v2li-input")
    .map((w) => w.query((n) => n.tagName === "INPUT")[0]).filter(Boolean)[0];
  nameInput.value = "Rusty";
  byClass(root, "v2li-confirm-go")[0].click();
  await flush();
  const err = byClass(root, "v2li-error")[0];
  ok(calls.length === 1 &&
     err && err.textContent === "your rental does not allow pets",
     "typed 409 renders verbatim in the panel");
  byClass(root, "v2li-cancel")[0].click();
  ok(!byClass(root, "v2li-confirm")[0], "cancel closes the panel");
}

/* ---------- 6. holidays + nightlife ---------- */
async function holidayAndNightlife() {
  const calls = [];
  const root = new El("div");
  mountLife(root, hooks(calls, normalizeState(rawState(PETS, ACTIONS))), PETS);
  ok(root.textContent.includes("Holidays") &&
     root.textContent.includes("Nightlife"),
     "holiday and nightlife cards render when C advertises specs");
  ok(!root.textContent.includes("Away"),
     "no Away/trip surface anywhere (ruling 6)");
  tileWith(root, "beach_week").click();
  byClass(root, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 1 && calls[0].payload.package_id === "beach_week",
     "book_holiday dispatches {package_id}");

  const quays = tileWith(root, "the_quays");
  ok(!!byClass(quays, "v2li-badge")[0] &&
     byClass(quays, "v2li-badge")[0].textContent === "18+",
     "adult venue tile carries the 18+ badge");
  quays.click();
  byClass(root, "v2li-confirm-go")[0].click();
  await flush();
  ok(calls.length === 2 && calls[1].payload.venue_id === "the_quays",
     "nightlife_visit dispatches {venue_id}");

  const owl = tileWith(root, "the_night_owl");
  ok(owl.disabled === true &&
     owl.textContent.includes("you must be 18 or older"),
     "under-18 venue refusal is a VISIBLE disabled reason, not hidden");
  openAdopt(root);
  const senior = tileWith(root, "old_cat");
  ok(senior.disabled === true &&
     senior.textContent.includes("your rental does not allow pets"),
     "housing-gated adopt tile shows the server reason verbatim");
}

/* ---------- 7. honest absence + lifecycle ---------- */
async function lifecycle() {
  const root = new El("div");
  mountLife(root, hooks([], normalizeState(rawState([], []))), []);
  ok(!byClass(root, "v2li-card").length,
     "no pets + no advertised specs -> nothing manufactured");
  mountLife(root, hooks([], normalizeState(rawState([], []))), null);
  ok(root.textContent.includes("No life data yet"),
     "null projection renders honest absence");
  const handle = mountLife(root, hooks([], normalizeState(rawState(PETS, ACTIONS))),
                           PETS);
  handle.update([{ pet_id: "pet_3", name: "Pip", species_id: "budgie",
                   label: "Budgie", age_years: 1, care_cost_per_year: 120,
                   status: "newly_adopted" }]);
  ok(root.textContent.includes("Pip") &&
     byClass(root, "v2li-tag-newly_adopted").length === 1,
     "update() re-renders from fresh data (newly_adopted -> 'New')");
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the host");
}

await adoptFlow();
await careAndRehome();
await refusal();
await holidayAndNightlife();
await lifecycle();
console.log("life DOM suite:", passed, "checks passed");
