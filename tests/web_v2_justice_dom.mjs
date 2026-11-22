/* v2 Justice DOM tests (Kimi B, M9 §UI). Exercises
 * web/static/features/justice/justice.js (mountCrimes + mountJustice)
 * and the Home status card helpers against a minimal DOM stub with no
 * server, using A's FROZEN projection shape (02-contracts-A.md §10:
 * custody/active_case/record/years_left) and C's advertised spec
 * dialect (commit_crime {crime_id}, hire_lawyer {case_id},
 * prison_activity {activity_id}). The module is pure presentation:
 * projection-sourced text, advertised-action dispatch, typed 409s
 * verbatim — zero client eligibility, zero verdict simulation.
 * Run: node tests/web_v2_justice_dom.mjs */

import assert from "node:assert/strict";
import { mountCrimes, mountJustice, justiceIsRelevant,
         justiceStatusLine } from "../web/static/features/justice/justice.js";
import { mountHome } from "../web/static/v2/home.js";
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
      if (typeof n === "string") this.appendChild(document.createTextNode(n));
      else this.appendChild(n);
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

/* ---------- fixtures (A §10 projection + C spec dialect) ---------- */
const SERVING = {
  custody: "serving",
  active_case: { case_id: "case_1", label: "Shoplifting", phase: "sentenced" },
  record: { convictions: 1, juvenile: 0, last_label: "Shoplifting" },
  years_left: 2,
};
const CHARGED = {
  custody: "free",
  active_case: { case_id: "case_2", label: "Vandalism", phase: "charged" },
  record: { convictions: 0, juvenile: 1, last_label: null },
  years_left: null,
};
const CLEAN = {
  custody: "free", active_case: null,
  record: { convictions: 0, juvenile: 0, last_label: null },
  years_left: null,
};

const CRIME_ACTIONS = [
  { id: "commit_crime", label: "Shoplift from the corner store",
    category: "justice", crime_id: "shoplift",
    description: "A quick mistake that can follow you for years.",
    enabled: true, reason: null, limits: [], known_costs: [] },
  { id: "commit_crime", label: "Break into a warehouse",
    category: "justice", crime_id: "burglary",
    description: "A bigger mistake with bigger consequences.",
    enabled: false, reason: "you are already under investigation",
    limits: [], known_costs: [] },
];
const LAWFUL_ACTIONS = [
  { id: "hire_lawyer", label: "Hire a defence lawyer",
    category: "justice", case_id: "case_2",
    enabled: false, reason: "the case is not in a defendable phase",
    known_costs: [{ label: "Retainer", amount: 1500 }], limits: [] },
  { id: "prison_activity", label: "Study in the prison library",
    category: "justice", activity_id: "study",
    enabled: true, known_costs: [], limits: [] },
];

function rawState(justice, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           justice, available_actions: actions };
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

/* ---------- 1. adapter pass-through + payload ids ---------- */
{
  const s = normalizeState(rawState(SERVING, CRIME_ACTIONS));
  ok(s.justice && s.justice.custody === "serving" &&
     s.justice.years_left === 2,
     "normalizeState wires state.justice verbatim (A §10)");
  const crime = s.actions.find((a) => a.id === "commit_crime" &&
    a.assetPayload && a.assetPayload.crime_id === "shoplift");
  ok(!!crime, "commit_crime carries crime_id in assetPayload");
}

/* ---------- 2. relevance + status lines (Home card logic) ---------- */
{
  ok(justiceIsRelevant(null) === false,
     "no projection: not relevant (pre-M9 save shows nothing)");
  ok(justiceIsRelevant(CLEAN) === false,
     "clean projected life: not relevant (game never advertises trouble)");
  ok(justiceIsRelevant(SERVING) === true && justiceIsRelevant(CHARGED) === true,
     "custody, open case, or a record makes justice relevant (ruling 4)");
  ok(justiceStatusLine(SERVING) ===
     "Serving 2 more years · Case: Shoplifting (sentenced) · " +
     "1 conviction — last: Shoplifting",
     "serving status line renders A's values verbatim");
  ok(justiceStatusLine(CHARGED) ===
     "Case: Vandalism (charged) · 1 juvenile case",
     "charged juvenile line renders counts + label verbatim");
  ok(!justiceStatusLine(CHARGED).includes("case_2") &&
     !justiceStatusLine(SERVING).includes("t_000"),
     "case ids and internal turn ids never reach the player view");
}

/* ---------- 3. Home status card (ruling 4) ---------- */
{
  const root = new El("div");
  const opened = [];
  const st = normalizeState(rawState(CHARGED, []));
  const h = hooks([], st, { openJustice: (a) => opened.push(a || "root") });
  mountHome(root, h);
  const card = byClass(root, "v2h-justice")[0];
  ok(!!card && card.hidden === false &&
     card.textContent.includes("Legal troubles") &&
     card.textContent.includes("Case: Vandalism (charged)"),
     "relevant justice state shows the Home card with the status line");
  byClass(card, "v2h-justice-open")[0].click();
  ok(opened.length === 1, "Open case file opens the Justice screen");

  // Reload survival is projection-only by construction: a fresh mount
  // from the same state renders the identical card.
  const root2 = new El("div");
  mountHome(root2, hooks([], normalizeState(rawState(CHARGED, [])),
                           { openJustice: () => {} }));
  const card2 = byClass(root2, "v2h-justice")[0];
  ok(card2.hidden === false &&
     byClass(card2, "v2h-justice-line")[0].textContent ===
     byClass(card, "v2h-justice-line")[0].textContent,
     "fresh mount from the same projection renders the identical card");
}
{
  const root = new El("div");
  mountHome(root, hooks([], normalizeState(rawState(CLEAN, [])),
                         { openJustice: () => {} }));
  ok(byClass(root, "v2h-justice")[0].hidden === true,
     "clean life hides the Home card entirely");
  const root2 = new El("div");
  mountHome(root2, hooks([],
    normalizeState({ game_id: "g", player_id: "p", people: [],
                     available_actions: [] }),
    { openJustice: () => {} }));
  ok(byClass(root2, "v2h-justice")[0].hidden === true,
     "pre-M9 save (no key) hides the Home card");
}

/* ---------- 4. Activities "Risky choices" card (ruling 7/12) ---------- */
async function crimeFlow() {
  const calls = [];
  const st = normalizeState(rawState(CLEAN, CRIME_ACTIONS));
  const root = new El("div");
  mountCrimes(root, hooks(calls, st), st.justice);
  ok(root.hidden === false && root.textContent.includes("Risky choices"),
     "advertised specs render the card (Activities bottom)");
  const tiles = byClass(root, "v2ju-tile");
  ok(tiles.length === 2, "every advertised commit_crime spec renders a tile");
  const gated = tiles.find((t) => t.dataset.crimeId === "burglary");
  ok(gated && gated.disabled === true &&
     gated.textContent.includes("you are already under investigation"),
     "gated crime tile is disabled with the server reason (no odds shown)");
  ok(!root.textContent.includes("%") && !root.textContent.includes("payout"),
     "no odds or payout preview anywhere on the card (tone pin)");

  tiles.find((t) => t.dataset.crimeId === "shoplift").click();
  const panel = byClass(root, "v2ju-confirm")[0];
  ok(!!panel, "clicking an enabled crime opens the M5 confirm panel");
  byClass(panel, "v2ju-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "commit_crime" &&
     calls[0].payload.crime_id === "shoplift",
     "confirm dispatches commit_crime {crime_id}");
}
async function crimeRefusal() {
  const calls = [];
  const st = normalizeState(rawState(CLEAN, CRIME_ACTIONS));
  const root = new El("div");
  mountCrimes(root, hooks(calls, st, {}, "you are already under investigation"),
              st.justice);
  byClass(root, "v2ju-tile")[0].click();
  byClass(root, "v2ju-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  const err = byClass(root, "v2ju-error")[0];
  ok(!!err && err.textContent === "you are already under investigation",
     "typed refusal renders verbatim and the panel stays open");
}
{
  // Minors / no specs: the whole card hides — C's gating is the single
  // source (ruling 7: minors see no crime tiles, not even an empty card).
  const st = normalizeState(rawState(CLEAN, []));
  const root = new El("div");
  mountCrimes(root, hooks([], st), st.justice);
  ok(root.hidden === true && root.children.length === 0,
     "no advertised specs hide the entire card (minors see nothing)");
}

/* ---------- 5. Justice screen ---------- */
async function justiceFlow() {
  const calls = [];
  const st = normalizeState(rawState(SERVING, LAWFUL_ACTIONS));
  const root = new El("div");
  mountJustice(root, hooks(calls, st));

  ok(root.textContent.includes("Justice"),
     "the screen renders its title");
  const caseCard = byClass(root, "v2ju-card").find(
    (c) => c.id === "v2ju-case");
  ok(!!caseCard && caseCard.textContent.includes("Shoplifting") &&
     byClass(caseCard, "v2ju-tag-sentenced").length === 1,
     "case file renders label + phase tag verbatim (A's vocabulary)");
  const sent = byClass(root, "v2ju-card").find(
    (c) => c.id === "v2ju-sentence");
  ok(!!sent && sent.textContent.includes("Serving 2 more years"),
     "sentence card renders years_left verbatim (prison-year view)");
  const rec = byClass(root, "v2ju-card").find(
    (c) => c.id === "v2ju-record");
  ok(!!rec && rec.textContent.includes("1 conviction") &&
     rec.textContent.includes("last: Shoplifting"),
     "record card renders conviction count + C's last label verbatim");

  const lawyer = byClass(root, "v2ju-tile")
    .find((t) => t.dataset.actionId === "hire_lawyer");
  ok(lawyer && lawyer.disabled === true &&
     lawyer.textContent.includes("the case is not in a defendable phase"),
     "hire_lawyer disabled with the server reason (ruling 10 phase gate)");
  const study = byClass(root, "v2ju-tile")
    .find((t) => t.dataset.activityId === "study");
  ok(study && study.disabled === false,
     "a free lawful prison activity stays enabled (ruling 11 free exit)");
  study.click();
  byClass(root, "v2ju-confirm-go")[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(calls.length === 1 && calls[0].id === "prison_activity" &&
     calls[0].payload.activity_id === "study",
     "prison activity dispatches {activity_id}");
}
{
  // Ruling 5 (ratified): consequence lines render verbatim.
  const withCons = { ...SERVING,
                     consequences: [{ kind: "career",
                                      line: "your record rules this out" }] };
  const st = normalizeState(rawState(withCons, []));
  const root = new El("div");
  mountJustice(root, hooks([], st));
  const card = byClass(root, "v2ju-card").find(
    (c) => c.id === "v2ju-consequences");
  ok(!!card && card.textContent.includes("your record rules this out"),
     "consequences render as verbatim server text (ruling 5)");
}
{
  // Hidden until live + partial state: no case → no case card; clean →
  // only the title; no projection → honest absence.
  const st = normalizeState(rawState({ custody: "paroled", active_case: null,
    record: { convictions: 0, juvenile: 0, last_label: null },
    years_left: 1 }, []));
  const root = new El("div");
  mountJustice(root, hooks([], st));
  ok(!byClass(root, "v2ju-card").some((c) => c.id === "v2ju-case") &&
     root.textContent.includes("On parole — 1 year left"),
     "parole with no case: case card hidden, parole line verbatim");
  const none = normalizeState(rawState(null, []));
  const root2 = new El("div");
  mountJustice(root2, hooks([], none));
  ok(root2.textContent.includes("No justice data yet"),
     "no projection renders honest absence");
  const handle = mountJustice(root, hooks([], st));
  handle.update();
  handle.unmount();
  ok(root.children.length === 0, "unmount clears the host");
}

await crimeFlow();
await crimeRefusal();
await justiceFlow();
console.log("justice DOM suite:", passed, "checks passed");
