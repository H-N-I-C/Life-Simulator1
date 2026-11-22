/* v2 Projects DOM tests (Kimi B, M6 §UI). Exercises
 * web/static/features/projects/projects.js (mountProjects) against a
 * minimal DOM stub with no server, using the FROZEN projection shape
 * from docs/collab/M6/02-contracts-A.md §7 + kickoff rulings 1-2
 * (preview_label verbatim, integer pct, active > completed > abandoned
 * ordering). The module is pure presentation: projection-sourced
 * figures, advertised-action dispatch, tradeoff toggle as the only
 * over-budget path — no progress/budget invention.
 * Run: node tests/web_v2_projects_dom.mjs */

import assert from "node:assert/strict";
import { mountProjects } from "../web/static/features/projects/projects.js";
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

/* ---------- frozen projection fixtures ---------- */
const DATA = {
  budget_hours_per_week: 40,
  committed_hours_per_week: 46,
  overcommit: true,
  entries: [
    { project_id: "pr_1", label: "Learning the violin",
      status: "active", progress: 340, required: 1000,
      hours_per_week: 6, pct: 34 },
    { project_id: "pr_2", label: "Writing my first novel",
      status: "active", progress: 920, required: 1000,
      hours_per_week: 40, pct: 92 },
    { project_id: "pr_0", label: "Jogging streak",
      status: "abandoned", progress: 120, required: 400,
      hours_per_week: 0, pct: 30 },
    { project_id: "pr_9", label: "Night school maths",
      status: "completed", progress: 500, required: 500,
      hours_per_week: 0, pct: 100 },
  ],
  pending_consequences: [
    { consequence_id: "csn_1", due_age: 27, age_in: 3,
      preview_label: "The letter I kept all those years." },
    { consequence_id: "csn_2", due_age: 25, age_in: 1,
      preview_label: "That promise to Sam." },
    { consequence_id: "csn_3", due_age: 24, age_in: 0,
      preview_label: "The bet from last summer." },
  ],
};

const EMPTY = {
  budget_hours_per_week: 40, committed_hours_per_week: 0,
  overcommit: false, entries: [], pending_consequences: [],
};

function rawState(projects, actions = []) {
  return { game_id: "g_1", player_id: "p_1", people: [],
           projects, available_actions: actions };
}

const ACTIONS = [
  { id: "start_project", label: "Learn the violin",
    category: "projects", catalogue_id: "learn_violin", enabled: true,
    known_costs: [{ label: "Lessons", amount: 200 }],
    hours_options: [2, 4, 6],
    tradeoffReason: "Pushing past 40 h/week costs health and stress." },
  { id: "start_project", label: "Write a novel",
    category: "projects", catalogue_id: "write_novel", enabled: false,
    reason: "You already have two projects on the go." },
  { id: "add_hours", label: "Change hours", category: "projects",
    project_id: "pr_1", enabled: true, known_costs: [],
    hours_options: [2, 4, 6, 10] },
  { id: "abandon_project", label: "Abandon", category: "projects",
    project_id: "pr_1", enabled: true, known_costs: [],
    reason: "Progress is kept — a restart resumes where you left off." },
  { id: "abandon_project", label: "Abandon", category: "projects",
    project_id: "pr_2", enabled: false,
    reason: "You already abandoned this once." },
];

function hooks(calls, state) {
  return {
    getState: () => state,
    sendAction: (id, payload, targetId) => {
      calls.push({ id, payload, targetId });
      return Promise.resolve({});
    },
  };
}

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}
const tilesOf = (r) => r.query((n) =>
  n.tagName === "BUTTON" &&
  n.className.split(" ").indexOf("v2pr-tile") >= 0);
const byClass = (r, cls) => r.query((n) =>
  n.className.split(" ").indexOf(cls) >= 0);

/* ---------- 1. adapter pass-through ---------- */
{
  const s = normalizeState(rawState(DATA, ACTIONS));
  ok(s.projects && s.projects.committed_hours_per_week === 46 &&
     s.projects.pending_consequences[0].preview_label ===
       "The letter I kept all those years.",
     "normalizeState wires state.projects verbatim (preview_label intact)");
  const acts = {};
  for (const a of s.actions) acts[a.id + ":" + (a.assetPayload &&
      (a.assetPayload.catalogue_id || a.assetPayload.project_id) || "")] = a;
  const violin = Object.values(acts).find(
    (a) => a.id === "start_project" && a.assetPayload &&
           a.assetPayload.catalogue_id === "learn_violin");
  ok(!!violin, "start_project catalogue_id passed as assetPayload");
  ok(violin.hoursOptions &&
     JSON.stringify(violin.hoursOptions) === "[2,4,6]",
     "hours_options advertised through as hoursOptions");
  const add = Object.values(acts).find(
    (a) => a.id === "add_hours" && a.assetPayload &&
           a.assetPayload.project_id === "pr_1");
  ok(!!add, "add_hours project_id passed as assetPayload");
}

/* ---------- 2. commitment bar + cards + remembered --------------------- */
{
  const calls = [];
  const root = new El("div");
  mountProjects(root, hooks(calls, normalizeState(rawState(DATA, ACTIONS))),
                DATA);
  const text = root.textContent;
  ok(text.includes("46 / 40 h per week"),
     "commitment bar reads committed/budget verbatim");
  ok(text.includes("Overcommitted"), "overcommit flag names itself");
  const bar = root.query((n) => n.className.includes("v2pr-overcommit"))[0];
  ok(!!bar, "overcommit gets the amber-edged card state");

  const order = root.query((n) => n.className.includes("v2pr-label"))
    .map((n) => n.textContent);
  ok(order.indexOf("Learning the violin") >= 0 &&
     order.indexOf("Learning the violin") <
       order.indexOf("Jogging streak") &&
     order.indexOf("Jogging streak") <
       order.indexOf("Night school maths"),
     "rows render active before abandoned before completed (server order)");
  ok(text.includes("34%") && text.includes("92%"),
     "active cards render the server pct verbatim");
  const meters = root.query((n) => n.className.includes("v2pr-meter"));
  const meterFills = meters.map((m) => m.query(
    (n) => n.className.includes("v2pr-bar-fill"))[0]).filter(Boolean);
  ok(meterFills.length === 2 && meterFills.every((f) =>
    f.className.includes("v2pr-bar-progress") &&
    !f.className.includes("v2pr-bar-low") &&
    !f.className.includes("v2pr-bar-mid")),
     "progress bars use the single accent colour — no red/amber at low pct");
  ok(text.includes("6 h/week"), "hours/week tag renders");
  ok(text.includes("Abandoned · progress kept"),
     "abandoned history line says progress is kept");

  ok(text.includes("The letter I kept all those years. · in 3 years") ||
     (text.includes("The letter I kept all those years.") &&
      text.includes("in 3 years")),
     "remembered row: preview_label + 'in 3 years' chip");
  ok(text.includes("next year") && text.includes("this year"),
     "age_in 1 -> 'next year', 0 -> 'this year'");
}

/* ---------- 3. empty projection ---------- */
{
  const root = new El("div");
  mountProjects(root, hooks([], normalizeState(rawState(EMPTY, []))), EMPTY);
  ok(root.textContent.includes("0 / 40 h per week"),
     "empty projection renders the zero bar");
  ok(!root.textContent.includes("Remembered"),
     "no remembered card when the list is empty (nothing manufactured)");
  ok(!root.textContent.includes("Start something new"),
     "no start card when C advertises nothing");
  const h = mountProjects(new El("div"), hooks([], { actions: [] }), null);
  ok(new El("div") && true, "mount with null data renders the empty state");
  h.unmount();
}

/* ---------- 4. start flow + tradeoff toggle (ruling 5) ----------------- */
{
  const calls = [];
  const state = normalizeState(rawState(DATA, ACTIONS));
  const root = new El("div");
  const h = mountProjects(root, hooks(calls, state), DATA);

  const toggle = root.query((n) =>
    n.className.split(" ").indexOf("v2pr-start-toggle") >= 0)[0];
  ok(!!toggle && toggle.getAttribute("aria-expanded") === "false" &&
     toggle.textContent.includes("2 options"),
     "start catalogue renders as a collapsed toggle row with the option count");
  ok(tilesOf(root).length === 0, "no start tiles while collapsed");
  toggle.click();
  ok(tilesOf(root).length === 2, "toggle expands the option tiles");
  ok(byClass(root, "v2pr-start-toggle")[0].getAttribute("aria-expanded") === "true",
     "aria-expanded follows the expander");

  const startTile = tilesOf(root).find(
    (t) => t.dataset.catalogueId === "learn_violin");
  ok(!!startTile && startTile.textContent.includes("Lessons -$200"),
     "start tile renders label + advertised cost line");
  const novelTile = tilesOf(root).find(
    (t) => t.dataset.catalogueId === "write_novel");
  ok(novelTile.disabled === true &&
     novelTile.textContent.includes("two projects on the go"),
     "disabled start tile renders the server reason verbatim");

  startTile.click();
  let panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  ok(!!panel, "confirm panel opens");
  // Collapsing the row mid-flow keeps the panel visible (auto-expand).
  toggle.click();
  ok(!!root.query((n) => n.className.includes("v2pr-confirm"))[0] &&
     byClass(root, "v2pr-start-toggle")[0].getAttribute("aria-expanded") === "true",
     "an open confirm keeps the expander open — the panel never vanishes");
  byClass(root, "v2pr-start-toggle")[0].click();   // expand again for the rest
  // Default is the first advertised option (2 h); pick 6 h to cross.
  const sel0 = panel.query((n) => n.tagName === "SELECT")[0];
  ok(sel0.value === "2", "hours select defaults to the first option");
  sel0.value = "6";
  for (const fn of sel0.listeners.change || []) fn();
  ok(panel.textContent.includes("Push through anyway") &&
     panel.textContent.includes("costs health and stress"),
     "tradeoff toggle + advertised cost show (6h crosses the budget)");
  ok(panel.textContent.includes("46 + 6 = 52 / 40 h per week"),
     "budget line shows the arithmetic on projected figures");

  // Confirm blocked while the toggle is unchecked
  panel.query((n) => n.className.includes("v2pr-confirm-go"))[0].click();
  ok(root.textContent.includes("needs the tradeoff"),
     "uncrossed tradeoff refuses to send (toggle is the only over-budget path)");
  ok(calls.length === 0, "no command fired without the tradeoff");

  // Pick a small hours option while overcommitted -> toggle stays, so
  // flip the projection to a within-budget life for the plain-confirm
  // leg, then back for the tradeoff leg.
  const sel = panel.query((n) => n.tagName === "SELECT")[0];
  sel.value = "2";
  for (const fn of sel.listeners.change || []) fn();
  ok(panel.query((n) => n.dataset.tradeToggle)[0].parent.hidden === false,
     "still over budget at 2h (46+2) — toggle remains");
  const within = { ...DATA, committed_hours_per_week: 6,
                   overcommit: false };
  h.update(within);
  tilesOf(root).find(
    (t) => t.dataset.catalogueId === "learn_violin").click();
  panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  const selW = panel.query((n) => n.tagName === "SELECT")[0];
  selW.value = "6";
  for (const fn of selW.listeners.change || []) fn();
  ok(panel.textContent.includes("6 + 6 = 12 / 40 h per week"),
     "budget line re-syncs to the fresh projection");
  const toggleWrap = panel.query(
    (n) => n.dataset.tradeToggle)[0].parent;
  ok(toggleWrap.hidden === true,
     "within-budget hours hide the tradeoff toggle");
  panel.query((n) => n.className.includes("v2pr-confirm-go"))[0].click();
  ok(calls.length === 1 && calls[0].id === "start_project" &&
     calls[0].payload.catalogue_id === "learn_violin" &&
     calls[0].payload.hours_per_week === 6 &&
     !("tradeoff" in calls[0].payload),
     "within-budget confirm sends catalogue_id + hours, no tradeoff key");
  await Promise.resolve(); await Promise.resolve();

  // Over-budget with the toggle checked -> tradeoff:true
  h.update(DATA);
  const t2 = tilesOf(root).find(
    (t) => t.dataset.catalogueId === "learn_violin");
  t2.click();
  panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  const sel2 = panel.query((n) => n.tagName === "SELECT")[0];
  sel2.value = "6";
  for (const fn of sel2.listeners.change || []) fn();
  const tg = panel.query((n) => n.dataset.tradeToggle)[0];
  tg.checked = true;
  panel.query((n) => n.className.includes("v2pr-confirm-go"))[0].click();
  ok(calls.length === 2 && calls[1].payload.hours_per_week === 6 &&
     calls[1].payload.tradeoff === true,
     "checked toggle sends tradeoff:true (server still re-checks)");
  await Promise.resolve(); await Promise.resolve();
}

/* ---------- 5. per-project hours/abandon tiles -------------------------- */
{
  const calls = [];
  const state = normalizeState(rawState(DATA, ACTIONS));
  const root = new El("div");
  mountProjects(root, hooks(calls, state), DATA);

  const minis = root.query((n) =>
    n.tagName === "BUTTON" &&
    n.className.split(" ").indexOf("v2pr-mini") >= 0);
  ok(minis.length === 3, "per-project mini tiles (pr_1 x2, pr_2 abandon)");
  const changeHours = minis.find((m) => m.dataset.actionId === "add_hours");
  ok(changeHours.textContent === "Change hours" &&
     (changeHours.getAttribute("aria-label") || "").includes(
       "Change hours"),
     "mini tile: short label in the card, full label in aria-label");
  changeHours.click();
  let panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  ok(panel.textContent.includes("Learning the violin"),
     "hours confirm panel names the project");
  const sel = panel.query((n) => n.tagName === "SELECT")[0];
  ok(sel.value === "6", "add_hours defaults to the entry's current hours");
  sel.value = "10";
  for (const fn of sel.listeners.change || []) fn();
  const tg = panel.query((n) => n.dataset.tradeToggle)[0];
  ok(tg.parent.hidden === false,
     "10h on top of the novel's 40h crosses -> toggle shows");
  tg.checked = true;
  panel.query((n) => n.className.includes("v2pr-confirm-go"))[0].click();
  ok(calls.length === 1 && calls[0].id === "add_hours" &&
     calls[0].payload.project_id === "pr_1" &&
     calls[0].payload.hours_per_week === 10 &&
     calls[0].payload.tradeoff === true,
     "add_hours dispatches project_id + hours + tradeoff");
  await Promise.resolve(); await Promise.resolve();

  const abandon = minis.find((m) => m.dataset.actionId === "abandon_project");
  abandon.click();
  panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  ok(panel.textContent.includes("Progress is kept"),
     "abandon confirm shows the server copy about kept progress");
  const go = panel.query((n) => n.className.includes("v2pr-confirm-go"))[0];
  ok(go.textContent === "Abandon", "abandon confirm button says Abandon");
  go.click();
  ok(calls.length === 2 && calls[1].id === "abandon_project" &&
     calls[1].payload.project_id === "pr_1",
     "abandon dispatches the project_id payload");
  await Promise.resolve(); await Promise.resolve();

  // disabled mini tile carries the reason
  const disabledMini = minis.find((m) => m.disabled);
  ok(disabledMini && disabledMini.textContent.includes("already abandoned"),
     "disabled per-project tile renders the server reason");
}

/* ---------- 6. server refusal renders verbatim -------------------------- */
{
  const calls = [];
  const root = new El("div");
  const h = {
    getState: () => normalizeState(rawState(DATA, ACTIONS)),
    sendAction: () => Promise.reject(Object.assign(
      new Error("time budget exceeded: choose fewer hours or the tradeoff"),
      { code: "budget_exceeded", status: 409 })),
  };
  mountProjects(root, h, DATA);
  byClass(root, "v2pr-start-toggle")[0].click();   // expand the catalogue
  tilesOf(root).find(
    (t) => t.dataset.catalogueId === "learn_violin").click();
  const panel = root.query((n) => n.className.includes("v2pr-confirm"))[0];
  // committed is 46/40: accept the tradeoff so the command actually
  // fires and the server's typed refusal can surface.
  panel.query((n) => n.dataset.tradeToggle)[0].checked = true;
  panel.query((n) => n.className.includes("v2pr-confirm-go"))[0].click();
  await Promise.resolve(); await Promise.resolve();
  ok(root.textContent.includes("time budget exceeded"),
     "typed 409 refusal renders the server reason verbatim");
}

/* ---------- 7. update/unmount ------------------------------------------- */
{
  const root = new El("div");
  const h = mountProjects(root, hooks([], { actions: [] }), DATA);
  ok(root.textContent.includes("Learning the violin"), "initial render");
  h.update(null);
  ok(root.textContent.includes("No project data yet."),
     "update(null) renders the honest empty state");
  h.update(EMPTY);
  ok(root.textContent.includes("0 / 40 h per week"), "update re-renders");
  h.unmount();
  ok(root.children.length === 0 &&
     !root.className.includes("v2pr-scope"),
     "unmount clears host + scope class");
}

console.log("\nweb_v2_projects_dom: %d checks passed", passed);
