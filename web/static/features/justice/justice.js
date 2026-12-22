/* v2 Justice module (Kimi B, M9 §UI, FROZEN 02-contracts-B.md + kickoff
 * rulings 1-12). Three surfaces, NO new tab (ruling 4):
 *
 *   1. Home "Legal troubles" status card (v2/home.js, hidden until
 *      relevant — free + no case + zero record shows nothing).
 *   2. Activities "Risky choices" card (mountCrimes) — C's advertised
 *      commit_crime specs ONLY; the whole card hides when C advertises
 *      none (minors never see it — ruling 7/12). No odds, no payouts.
 *   3. The Justice full screen from the header ⋯ menu
 *      (mountJustice, M8 Legacy pattern, Back support) — case file,
 *      sentence/prison, record, and C's lawful interaction tiles
 *      (hire_lawyer / prison_activity / parole), all advertised-spec
 *      bound with verbatim reasons and typed 409s.
 *
 * A's projection (FROZEN A §10) renders verbatim: custody
 * free|serving|paroled, active_case {case_id,label,phase}, record
 * {convictions,juvenile,last_label}, years_left. Ruling 5 consequences
 * lines render verbatim when A projects them. Zero client eligibility,
 * zero invented legal figures, one ledger, no verdict simulation —
 * court outcomes arrive only through the server decision pipeline.
 * Prison years ride the normal Age button (ruling 6); every prison
 * pending keeps an enabled $0 option (ruling 11, server-guaranteed).
 */

import { formatMoney } from "../../common.js";
import { CASE_PHASES, justiceCustodyLine, justiceIsRelevant,
         justiceStatusLine } from "./status.js";

export { CASE_PHASES, justiceCustodyLine, justiceIsRelevant,
         justiceStatusLine };

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function stateOf(hooks) {
  return (typeof hooks.getState === "function" && hooks.getState()) || {};
}
function actionsOf(hooks) { return stateOf(hooks).actions || []; }

/* ---------- shared tile + confirm panel (M5 dialect) -------------------- */

function actionTile(a, pendingConfirm, onOpen) {
  const t = el("button", "v2ju-tile", "");
  t.type = "button";
  t.dataset.actionId = a.id;
  if (a.assetPayload && a.assetPayload.crime_id) {
    t.dataset.crimeId = a.assetPayload.crime_id;
  }
  if (a.assetPayload && a.assetPayload.activity_id) {
    t.dataset.activityId = a.assetPayload.activity_id;
  }
  t.setAttribute("aria-label", a.label || a.id);
  t.appendChild(el("span", "v2ju-tile-label", a.label || a.id));
  if (a.description) {
    t.appendChild(el("span", "v2ju-tile-desc", a.description));
  }
  if (pendingConfirm && pendingConfirm.action === a) {
    t.classList.add("v2ju-tile-on");
  }
  if (!a.enabled) {
    t.disabled = true;
    t.setAttribute("aria-disabled", "true");
    if (a.reason) {
      t.title = a.reason;
      t.appendChild(el("span", "v2ju-reason", a.reason));
    }
  } else {
    t.addEventListener("click", () => onOpen(a));
  }
  return t;
}

function confirmPanel(action, confirmError, onCancel, onConfirm) {
  const panel = el("div", "v2ju-confirm");
  panel.appendChild(el("div", "v2ju-confirm-title", action.label || action.id));
  if (action.description) {
    panel.appendChild(el("div", "v2ju-note", action.description));
  }
  for (const c of action.knownCosts || []) {
    if (!c) continue;
    const fig = Number.isFinite(c.amount)
      ? (c.amount > 0 ? formatMoney(-c.amount) : "Free") : "";
    panel.appendChild(el("div", "v2ju-cost-line",
      c.label ? c.label + (fig ? " " + fig : "") : fig));
  }
  for (const lim of action.limits || []) {
    panel.appendChild(el("div", "v2ju-note", lim));
  }
  if (confirmError) {
    panel.appendChild(el("div", "v2ju-error", confirmError));
  }
  const row = el("div", "v2ju-confirm-btns");
  const ok = el("button", "v2ju-confirm-go", "Confirm");
  ok.type = "button";
  const cancel = el("button", "v2ju-cancel", "Cancel");
  cancel.type = "button";
  cancel.addEventListener("click", onCancel);
  ok.addEventListener("click", onConfirm);
  row.appendChild(cancel);
  row.appendChild(ok);
  panel.appendChild(row);
  return panel;
}

/* ---------- Activities card: "Risky choices" ---------------------------- */

export function mountCrimes(root, hooks, data) {
  if (!root) throw new TypeError("mountCrimes(root, hooks, data)");
  root.classList.add("v2ju-crimes-scope");

  let pendingConfirm = null;
  let confirmError = "";
  let busy = false;

  function openConfirm(a) {
    if (busy) return;
    pendingConfirm = { action: a };
    confirmError = "";
    render();
  }
  function confirmDispatch() {
    if (busy || !pendingConfirm) return;
    busy = true;
    confirmError = "";
    render();
    const action = pendingConfirm.action;
    hooks.sendAction(action.id, Object.assign({}, action.assetPayload || {}),
                     action.targetId)
      .then(() => {
        busy = false;
        pendingConfirm = null;
        render();
      })
      .catch((err) => {
        busy = false;
        confirmError = (err && err.message) || String(err);
        render();
      });
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    // Ruling 7/12: minors see no crime tiles, and the card hides entirely
    // whenever C advertises none — C's gating is the single source.
    const specs = actionsOf(hooks).filter((a) => a.id === "commit_crime");
    if (!specs.length) {
      pendingConfirm = null;
      root.hidden = true;
      return;
    }
    root.hidden = false;
    const card = el("section", "v2ju-card");
    card.id = "v2ju-crimes";
    card.appendChild(el("h2", "v2ju-card-title", "Risky choices"));
    const grid = el("div", "v2ju-tiles");
    for (const a of specs) grid.appendChild(
      actionTile(a, pendingConfirm, openConfirm));
    card.appendChild(grid);
    if (pendingConfirm) {
      card.appendChild(confirmPanel(
        pendingConfirm.action, confirmError,
        () => {
          if (busy) return;
          pendingConfirm = null;
          confirmError = "";
          render();
        },
        confirmDispatch));
    }
    root.appendChild(card);
  }

  render();

  return {
    update() { render(); },
    unmount() {
      pendingConfirm = null;
      confirmError = "";
      busy = false;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2ju-crimes-scope");
    },
  };
}

/* ---------- Justice full screen ---------------------------------------- */

export function mountJustice(root, hooks) {
  if (!root) throw new TypeError("mountJustice(root, hooks)");
  root.classList.add("v2ju-scope");

  let pendingConfirm = null;
  let confirmError = "";
  let busy = false;

  const LAWFUL_IDS = new Set(["hire_lawyer", "prison_activity",
                              "accept_parole", "pay_fine", "post_bail"]);

  function lawfulActions() {
    return actionsOf(hooks).filter(
      (a) => LAWFUL_IDS.has(a.id) || a.category === "justice")
      .filter((a) => a.id !== "commit_crime");
  }

  function openConfirm(a) {
    if (busy) return;
    pendingConfirm = { action: a };
    confirmError = "";
    render();
  }
  function confirmDispatch() {
    if (busy || !pendingConfirm) return;
    busy = true;
    confirmError = "";
    render();
    const action = pendingConfirm.action;
    hooks.sendAction(action.id, Object.assign({}, action.assetPayload || {}),
                     action.targetId)
      .then(() => {
        busy = false;
        pendingConfirm = null;
        render();
      })
      .catch((err) => {
        busy = false;
        confirmError = (err && err.message) || String(err);
        render();
      });
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const justice = stateOf(hooks).justice || null;
    if (!justice) {
      root.appendChild(el("p", "v2ju-empty", "No justice data yet."));
      return;
    }
    const frag = document.createDocumentFragment();
    frag.appendChild(el("h1", "v2ju-title", "Justice"));

    // Case file card — the open case verbatim (phase vocabulary is A's).
    const c = justice.active_case;
    if (c) {
      const card = el("section", "v2ju-card");
      card.id = "v2ju-case";
      card.appendChild(el("h2", "v2ju-card-title", "Case file"));
      const head = el("div", "v2ju-case-head");
      head.appendChild(el("span", "v2ju-case-label", c.label || ""));
      if (CASE_PHASES.has(c.phase)) {
        head.appendChild(el("span", "v2ju-tag v2ju-tag-" + c.phase, c.phase));
      }
      card.appendChild(head);
      if (c.phase === "court") {
        card.appendChild(el("p", "v2ju-note",
                            "The court's decision arrives in its own time — " +
                            "answer any summons that reaches you."));
      }
      frag.appendChild(card);
    }

    // Sentence / prison card (ruling 6: the Age button serves the years;
    // this card is the prison-year view's home).
    if (justice.custody === "serving" || justice.custody === "paroled") {
      const card = el("section", "v2ju-card");
      card.id = "v2ju-sentence";
      card.appendChild(el("h2", "v2ju-card-title",
                          justice.custody === "serving"
                            ? "Sentence" : "Parole"));
      const line = justiceCustodyLine(justice);
      if (line) card.appendChild(el("p", "v2ju-sentence-line", line));
      card.appendChild(el("p", "v2ju-note",
                          "Age up to live the year. The days pass one at " +
                          "a time — keep to what is allowed."));
      frag.appendChild(card);
    }

    // Lawful interaction tiles: C's advertised specs (lawyer, prison
    // activities, parole, fines) — enabled/reason verbatim, free exits
    // visible (ruling 11 is server-guaranteed; B renders what arrives).
    const lawful = lawfulActions();
    if (lawful.length) {
      const card = el("section", "v2ju-card");
      card.id = "v2ju-actions";
      card.appendChild(el("h2", "v2ju-card-title", "Your options"));
      const grid = el("div", "v2ju-tiles");
      for (const a of lawful) grid.appendChild(
        actionTile(a, pendingConfirm, openConfirm));
      card.appendChild(grid);
      frag.appendChild(card);
    }

    // Record card — historical facts, verbatim counts and C's last label.
    const rec = justice.record;
    const hasRecord = rec && ((rec.convictions || 0) > 0 ||
                              (rec.juvenile || 0) > 0);
    if (hasRecord) {
      const card = el("section", "v2ju-card");
      card.id = "v2ju-record";
      card.appendChild(el("h2", "v2ju-card-title", "Criminal record"));
      const rows = [];
      if ((rec.convictions || 0) > 0) {
        rows.push(rec.convictions + (rec.convictions === 1
          ? " conviction" : " convictions") +
          (rec.last_label ? " — last: " + rec.last_label : ""));
      }
      if ((rec.juvenile || 0) > 0) {
        rows.push(rec.juvenile + (rec.juvenile === 1
          ? " juvenile case (sealed at adulthood)"
          : " juvenile cases (sealed at adulthood)"));
      }
      for (const r of rows) card.appendChild(el("p", "v2ju-record-line", r));
      frag.appendChild(card);
    }

    // Ruling 5 (ratified): consequence lines, server text, verbatim.
    if (Array.isArray(justice.consequences) && justice.consequences.length) {
      const card = el("section", "v2ju-card");
      card.id = "v2ju-consequences";
      card.appendChild(el("h2", "v2ju-card-title", "What it changes"));
      for (const con of justice.consequences) {
        if (con && con.line) {
          card.appendChild(el("p", "v2ju-consequence", con.line));
        }
      }
      frag.appendChild(card);
    }

    if (pendingConfirm) {
      frag.appendChild(confirmPanel(
        pendingConfirm.action, confirmError,
        () => {
          if (busy) return;
          pendingConfirm = null;
          confirmError = "";
          render();
        },
        confirmDispatch));
    }
    if (frag.childNodes && frag.childNodes.length === 1) {
      const card = el("section", "v2ju-card");
      card.appendChild(el("h2", "v2ju-card-title", "Clean record"));
      card.appendChild(el("p", "v2ju-note",
                          "No cases, no convictions. Nothing to answer for."));
      frag.appendChild(card);
    }
    root.appendChild(frag);
  }

  render();

  return {
    update() { render(); },
    unmount() {
      pendingConfirm = null;
      confirmError = "";
      busy = false;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2ju-scope");
    },
  };
}
