/* v2 World DOM tests (Kimi B, M13 §B, FROZEN 03-freeze.md). Exercises
 * web/static/features/world/world.js (mountWorld, worldIsRelevant,
 * worldStatusLine) against a minimal DOM stub with no server, using A's
 * FROZEN world_view projection shape (02-contracts.md §A:
 * {year, state, label, reason_line, history:[{year,kind,title,line,
 * effects}]} newest first, max 40). The module is pure presentation:
 * projection text verbatim, zero client math, no ids leaked to the view.
 * Run: node tests/web_v2_world_dom.mjs */

import assert from "node:assert/strict";
import { mountWorld, worldIsRelevant, worldStatusLine }
  from "../web/static/features/world/world.js";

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
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); }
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

/* ---------- fixtures (A's FROZEN world_view shape) ---------- */
const DOWNTURN = {
  year: 2041,
  state: "downturn",
  label: "Downturn",
  reason_line: "Downturn: new salaries 10% lower, new home prices 15% lower.",
  history: [
    { year: 2041, kind: "condition", title: "The economy slumps",
      line: "Hiring freezes and falling prices mark the year.",
      effects: ["New salaries 10% lower", "New home prices 15% lower"] },
    { year: 2037, kind: "event", title: "The port strike ends",
      line: "After a long stoppage, ships move again.", effects: [] },
    { year: 2033, kind: "condition", title: "A boom takes hold",
      line: "Business is brisk and wages climb.",
      effects: ["New salaries 12% higher"] },
  ],
};
const FRESH = {
  year: 2026, state: "steady", label: "Steady",
  reason_line: null, history: [],
};

function stateWith(world) {
  return { game_id: "g_1", player_id: "p_1", world };
}
function hooks(state) {
  return { getState: () => state };
}

let passed = 0;
function ok(cond, msg) {
  assert.ok(cond, msg);
  passed += 1;
  console.log("  ok -", msg);
}
const byClass = (r, cls) => r.query((n) =>
  n.className.split(" ").indexOf(cls) >= 0);
const firstText = (r, cls) => {
  const n = byClass(r, cls)[0];
  return n ? n.textContent : null;
};

/* ---------- 1. relevance + status line ---------- */
{
  ok(worldIsRelevant(null) === false,
     "no projection: not relevant (pre-M13 save sees nothing)");
  ok(worldIsRelevant({}) === false,
     "projection without a numeric year: not relevant");
  ok(worldIsRelevant(DOWNTURN) === true && worldIsRelevant(FRESH) === true,
     "any migrated world with a year is relevant (freeze ruling 7)");
  ok(worldStatusLine(DOWNTURN) ===
     "2041 · Downturn · Downturn: new salaries 10% lower, " +
     "new home prices 15% lower.",
     "status line renders year, label and reason verbatim");
  ok(worldStatusLine(FRESH) === "2026 · Steady",
     "null reason_line is omitted, not stringified");
  ok(worldStatusLine(null) === "", "no projection: empty status line");
}

/* ---------- 2. current condition card ---------- */
{
  const root = new El("div");
  mountWorld(root, hooks(stateWith(DOWNTURN)));
  ok(firstText(root, "v2wo-year") === "2041",
     "year renders verbatim");
  const chip = byClass(root, "v2wo-chip")[0];
  ok(chip && chip.textContent === "Downturn" &&
     chip.dataset.state === "downturn",
     "condition chip renders label verbatim with state hook");
  ok(firstText(root, "v2wo-reason") === DOWNTURN.reason_line,
     "reason line renders verbatim (freeze ruling 10 honest UI)");
  ok(!root.textContent.includes("case_") &&
     !root.textContent.includes("t_000"),
     "no internal ids reach the player view");
}

/* ---------- 3. history, newest first, effects ---------- */
{
  const root = new El("div");
  mountWorld(root, hooks(stateWith(DOWNTURN)));
  const years = byClass(root, "v2wo-row-year").map((n) => n.textContent);
  ok(years.join(",") === "2041,2037,2033",
     "history rows keep the projection's newest-first order");
  const fx = byClass(root, "v2wo-row-effect").map((n) => n.textContent);
  ok(fx.indexOf("New salaries 10% lower") >= 0 &&
     fx.indexOf("New home prices 15% lower") >= 0,
     "effect lines render verbatim");
  const firstRow = byClass(root, "v2wo-row")[0];
  ok(firstRow.dataset.kind === "condition",
     "history row carries its kind for styling/testing");
  ok(byClass(root, "v2wo-row").length === 3,
     "one DOM row per projected history row");
}

/* ---------- 4. friendly empty state ---------- */
{
  const root = new El("div");
  mountWorld(root, hooks(stateWith(FRESH)));
  const line = firstText(root, "v2wo-empty-line");
  ok(typeof line === "string" && line.length > 10,
     "empty history renders a friendly empty state (no dead card)");
  ok(byClass(root, "v2wo-row").length === 0,
     "empty history renders zero rows");
  ok(firstText(root, "v2wo-year") === "2026",
     "year still renders with an empty history");
}

/* ---------- 5. missing projection (defensive) ---------- */
{
  const root = new El("div");
  mountWorld(root, hooks(stateWith(null)));
  ok(byClass(root, "v2wo-empty").length === 1,
     "missing projection falls back to the friendly empty state");
}

/* ---------- 6. update + unmount lifecycle (§Shell mount API) ---------- */
{
  const root = new El("div");
  const state = stateWith(FRESH);
  const h = mountWorld(root, hooks(state));
  ok(typeof h.update === "function" && typeof h.unmount === "function",
     "mountWorld returns {update, unmount} like other feature modules");
  state.world = DOWNTURN;
  h.update();
  ok(firstText(root, "v2wo-year") === "2041",
     "update() re-renders from the current state");
  h.unmount();
  ok(root.textContent === "" &&
     root.className.split(" ").indexOf("v2wo-scope") < 0,
     "unmount() clears the host and the scope class");
}

/* ---------- 7. long/edge content stays string-only ---------- */
{
  const root = new El("div");
  const busy = {
    year: 9999, state: "boom", label: "Boom — a very long condition label",
    reason_line: "Boom: demand is high and every quote is up.",
    history: Array.from({ length: 45 }, (_, i) => ({
      year: 9999 - i, kind: "event",
      title: "Year event " + i, line: null, effects: null,
    })),
  };
  mountWorld(root, hooks(stateWith(busy)));
  ok(byClass(root, "v2wo-row").length === 45,
     "module does not cap rows itself (A caps at 40; all rows render)");
  ok(byClass(root, "v2wo-row-line").length === 0 &&
     byClass(root, "v2wo-row-effects").length === 0,
     "null line/effects render nothing, never the string 'null'");
}

console.log("\nweb_v2_world_dom: %d checks passed", passed);
