/* v2 Legacy module (Kimi B, M8 §UI, FROZEN 02-contracts-B.md + kickoff
 * rulings 1-12). The Legacy screen is a full screen opened from the
 * header "⋯" menu (ruling 1: no new tab), also reachable from
 * Relationships via the "Family tree" row (ruling 1). Follows the
 * §Shell mount API:
 *
 *   const handle = mountLegacy(root, hooks);
 *   handle.update(); handle.unmount();
 *
 * The module reads the whole normalized state through hooks.getState()
 * each render: A's state.legacy / state.familyTree / state.lifeRecords
 * (FROZEN A §9 + ruling 3 uncover_count) and C's advertised adopt_goal /
 * abandon_goal specs (ruling 9). Everything renders verbatim — no client
 * eligibility, no client math on figures, typed 409s verbatim, M5
 * confirm dialect. Tapping a living tree node leaves to the M4 Person
 * page; the deceased open a read-only record sheet built from the
 * life_record (ruling 2) — never a fabricated fact, ids never shown.
 */

import { formatMoney } from "../../common.js";

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

export function mountLegacy(root, hooks) {
  if (!root) throw new TypeError("mountLegacy(root, hooks)");
  root.classList.add("v2lg-scope");

  let pendingConfirm = null;   // {action}
  let confirmError = "";
  let busy = false;
  let sheet = null;            // life-record person_id (read-only sheet)

  function state() {
    return (typeof hooks.getState === "function" && hooks.getState()) || {};
  }

  function actions() { return state().actions || []; }

  function render() {
    for (const n of [...root.children]) n.remove();
    const s = state();
    const legacy = s.legacy || null;
    const tree = s.familyTree || null;
    const records = s.lifeRecords || [];

    if (!legacy && !tree && !records.length) {
      root.appendChild(el("p", "v2lg-empty",
                          "No legacy data yet — live a little first."));
      return;
    }
    const frag = document.createDocumentFragment();
    frag.appendChild(el("h1", "v2lg-title", "Legacy"));

    // Read-only record sheet (ruling 2) sits on top while open.
    if (sheet) {
      const rec = records.find((r) => r && r.person_id === sheet);
      if (rec) {
        frag.appendChild(recordSheet(rec));
      } else {
        sheet = null;   // no record for this person — honest close
      }
    }

    if (legacy) {
      frag.appendChild(goalsCard(legacy));
      frag.appendChild(achievementsCard(legacy));
      frag.appendChild(heirloomsCard(legacy));
      frag.appendChild(willCard(legacy));
      frag.appendChild(memoryCard(legacy));
    }
    if (tree) frag.appendChild(treeCard(tree, records));
    if (records.length) frag.appendChild(recordsCard(records));

    if (pendingConfirm) frag.appendChild(confirmPanel(pendingConfirm));
    root.appendChild(frag);
  }

  /* ---------- goals (ruling 9: C owns adopt_goal / abandon_goal) -------- */

  function goalsCard(legacy) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-goals";
    card.appendChild(el("h2", "v2lg-card-title", "Life goals"));

    const goals = legacy.goals || [];
    const active = goals.filter((g) => g.status === "active");
    const past = goals.filter((g) => g.status !== "active");
    const abandons = actions().filter((a) => a.id === "abandon_goal");

    const adopts = actions().filter((a) => a.id === "adopt_goal");
    if (!active.length && !past.length) {
      card.appendChild(el("p", "v2lg-muted",
                          adopts.length ? "No goals yet — adopt one below."
                                        : "No goals yet."));
    }
    for (const g of active) {
      const row = el("div", "v2lg-goal");
      const head = el("div", "v2lg-goal-head");
      head.appendChild(el("span", "v2lg-goal-label", g.label));
      head.appendChild(el("span", "v2lg-tag v2lg-tag-active", "Active"));
      row.appendChild(head);
      // Abandon is always legal (free exit visible); the tile binds C's
      // advertised abandon_goal spec for this catalogue goal.
      const spec = abandons.find(
        (a) => a.assetPayload && a.assetPayload.goal_id === g.catalogue_id);
      if (spec) {
        const minis = el("div", "v2lg-minis");
        minis.appendChild(actionTile(spec));
        row.appendChild(minis);
      }
      card.appendChild(row);
    }
    if (past.length) {
      const toggle = el("button", "v2lg-history-toggle", "");
      toggle.type = "button";
      toggle.setAttribute("aria-expanded", "false");
      const label = el("span", "", "Past goals");
      const count = el("span", "v2lg-count", String(past.length));
      const chev = el("span", "v2lg-chev", "▸");
      toggle.append(label, count, chev);
      const list = el("div", "v2lg-history");
      list.hidden = true;
      toggle.addEventListener("click", () => {
        list.hidden = !list.hidden;
        toggle.setAttribute("aria-expanded", String(!list.hidden));
        chev.textContent = list.hidden ? "▸" : "▾";
      });
      for (const g of past) {
        const row = el("div", "v2lg-history-row");
        row.appendChild(el("span", "", g.label));
        row.appendChild(el("span", "v2lg-tag v2lg-tag-" + g.status, g.status));
        list.appendChild(row);
      }
      card.appendChild(toggle);
      card.appendChild(list);
    }

    // Adopt tiles: one per C-advertised spec, enabled/reason verbatim.
    if (adopts.length) {
      const grid = el("div", "v2lg-tiles");
      for (const a of adopts) grid.appendChild(actionTile(a));
      card.appendChild(grid);
    } else if (pendingConfirm && pendingConfirm.action.id === "adopt_goal") {
      pendingConfirm = null;
    }
    return card;
  }

  /* ---------- achievements (save-wide, ruling 12) ------------------------ */

  function achievementsCard(legacy) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-achievements";
    card.appendChild(el("h2", "v2lg-card-title", "Achievements"));
    const list = legacy.achievements || [];
    if (!list.length) {
      card.appendChild(el("p", "v2lg-muted",
                          "No achievements yet — they unlock as you live."));
    } else {
      const grid = el("div", "v2lg-badges");
      for (const a of list) {
        const b = el("div", "v2lg-badge", "");
        b.appendChild(el("span", "v2lg-badge-ic", "✦"));
        b.appendChild(el("span", "v2lg-badge-label", a.label));
        if (typeof a.generation === "number") {
          b.appendChild(el("span", "v2lg-muted", "Generation " + a.generation));
        }
        grid.appendChild(b);
      }
      card.appendChild(grid);
    }
    return card;
  }

  /* ---------- heirlooms (M5 possessions flagged heirloom, ruling 11;
   * Codex M8 R3: A Amendment 4 projects frozen provenance
   * {origin_name, origin_generation} preserved across holders — render
   * it beside the label, omitting absent values honestly) ------------- */

  function heirloomsCard(legacy) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-heirlooms";
    card.appendChild(el("h2", "v2lg-card-title", "Heirlooms"));
    const list = legacy.heirlooms || [];
    if (!list.length) {
      card.appendChild(el("p", "v2lg-muted",
                          "No heirlooms yet — some things are worth keeping."));
    }
    for (const h of list) {
      const row = el("div", "v2lg-heirloom");
      row.appendChild(el("span", "v2lg-heirloom-label", h.label));
      // Provenance: only what A projected, verbatim — a missing origin
      // name or generation is an omitted line, never a placeholder.
      const prov = [];
      if (h.origin_name) prov.push("from " + h.origin_name);
      if (typeof h.origin_generation === "number") {
        prov.push("Generation " + h.origin_generation);
      }
      if (prov.length) {
        row.appendChild(el("span", "v2lg-heirloom-prov", prov.join(" · ")));
      }
      card.appendChild(row);
    }
    return card;
  }

  /* ---------- will (read-only until C advertises a write command) -------- */

  function willCard(legacy) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-will";
    card.appendChild(el("h2", "v2lg-card-title", "Will"));
    const will = legacy.will;
    if (!will) {
      card.appendChild(el("p", "v2lg-muted", "No will written yet."));
      return card;
    }
    if (will.heir_name) {
      const line = el("p", "v2lg-will-line", "");
      line.append("Leaves everything to ");
      line.appendChild(el("b", "", will.heir_name));
      card.appendChild(line);
    } else {
      // heir_id null is the frozen M2 default succession (A §2) — a real
      // state, not a missing value.
      card.appendChild(el("p", "v2lg-will-line",
                          "Leaves everything to the default succession."));
    }
    if (typeof will.bequests === "number" && will.bequests > 0) {
      card.appendChild(el("p", "v2lg-muted",
                          will.bequests + (will.bequests === 1
                            ? " bequest" : " bequests")));
    }
    return card;
  }

  /* ---------- family memory (ruling 6: text only, never spoilers) -------- */

  function memoryCard(legacy) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-memory";
    card.appendChild(el("h2", "v2lg-card-title", "Family memory"));
    const list = legacy.family_memory || [];
    if (!list.length) {
      card.appendChild(el("p", "v2lg-muted",
                          "No family memories yet."));
    }
    for (const m of list) {
      const row = el("blockquote", "v2lg-memory", "");
      row.appendChild(el("span", "v2lg-memory-text", m.text));
      if (typeof m.generation === "number") {
        row.appendChild(el("span", "v2lg-tag", "Generation " + m.generation));
      }
      card.appendChild(row);
    }
    // Ruling 3 (ratified): A projects the int; the hidden lines' text
    // never renders — a count only, never spoilers.
    if (typeof legacy.uncover_count === "number" &&
        legacy.uncover_count > 0) {
      card.appendChild(el("p", "v2lg-uncover",
                          legacy.uncover_count +
                          " more family memor" +
                          (legacy.uncover_count === 1 ? "y" : "ies") +
                          " to uncover"));
    }
    return card;
  }

  /* ---------- family tree (ruling 4: per-generation vertical lists) ------ */

  function treeCard(tree, records) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-tree";
    card.appendChild(el("h2", "v2lg-card-title", "Family tree"));
    const nodes = Array.isArray(tree.nodes) ? tree.nodes : [];
    const edges = Array.isArray(tree.edges) ? tree.edges : [];
    if (!nodes.length) {
      card.appendChild(el("p", "v2lg-muted", "No family recorded yet."));
      return card;
    }
    const adoptive = new Set();
    for (const e of edges) {
      if (e && e.kind === "adoptive" && e.child_id) adoptive.add(e.child_id);
    }
    const byGen = {};
    for (const n of nodes) {
      const g = typeof n.generation === "number" ? n.generation : 0;
      (byGen[g] ||= []).push(n);
    }
    const generations = Object.keys(byGen).map(Number).sort((a, b) => a - b);
    for (const g of generations) {
      const block = el("div", "v2lg-gen");
      block.appendChild(el("h3", "v2lg-gen-title", "Generation " + g));
      const list = el("div", "v2lg-gen-chips");
      for (const n of byGen[g]) list.appendChild(treeNode(n, adoptive, records));
      block.appendChild(list);
      card.appendChild(block);
    }
    return card;
  }

  function treeNode(n, adoptive, records) {
    const dead = n.alive === false;
    const rec = dead ? records.find(
      (r) => r && r.person_id === n.person_id) : null;
    const chip = el("button", "v2lg-node", "");
    chip.type = "button";
    chip.setAttribute("data-person-id", n.person_id || "");
    const name = el("span", "v2lg-node-name",
                    (n.name || "?") + (dead ? " †" : ""));
    chip.appendChild(name);
    const meta = [];
    if (n.relation_role) meta.push(n.relation_role);
    if (adoptive.has(n.person_id)) meta.push("adopted");
    if (dead && typeof n.died_age === "number") {
      meta.push("died at " + n.died_age);
    }
    if (meta.length) {
      chip.appendChild(el("span", "v2lg-node-meta", meta.join(" · ")));
    }
    if (!dead && typeof hooks.leaveToPerson === "function") {
      chip.addEventListener("click", () => hooks.leaveToPerson(n.person_id));
    } else if (dead && rec) {
      // Ruling 2: the deceased open a read-only record sheet.
      chip.addEventListener("click", () => { sheet = n.person_id; render(); });
    } else {
      chip.disabled = true;   // living stranger or dead without a record
    }
    return chip;
  }

  /* ---------- life records ("previous generations", never pruned) -------- */

  function recordSummary(rec) {
    const row = el("button", "v2lg-record", "");
    row.type = "button";
    row.setAttribute("data-person-id", rec.person_id || "");
    const head = el("span", "v2lg-record-head", "");
    head.appendChild(el("b", "", rec.name || ""));
    if (typeof rec.generation === "number") {
      head.appendChild(el("span", "v2lg-tag", "Gen " + rec.generation));
    }
    row.appendChild(head);
    const meta = [];
    if (typeof rec.age_at_death === "number") {
      meta.push("lived to " + rec.age_at_death);
    }
    if (rec.cause) meta.push(rec.cause);
    if (meta.length) {
      row.appendChild(el("span", "v2lg-record-meta", meta.join(" · ")));
    }
    const money = [];
    if (typeof rec.money_at_death === "number") {
      money.push(formatMoney(rec.money_at_death) + " in cash");
    }
    if (typeof rec.net_worth_at_death === "number") {
      money.push(formatMoney(rec.net_worth_at_death) + " net worth");
    }
    if (money.length) {
      row.appendChild(el("span", "v2lg-record-money", money.join(" · ")));
    }
    return row;
  }

  function recordSheet(rec) {
    const sheetEl = el("section", "v2lg-sheet");
    sheetEl.setAttribute("data-record-sheet", rec.person_id || "");
    const back = el("button", "v2lg-sheet-back", "‹ Back");
    back.type = "button";
    back.addEventListener("click", () => { sheet = null; render(); });
    sheetEl.appendChild(back);
    sheetEl.appendChild(el("h2", "v2lg-card-title",
                           (rec.name || "") + " — life record"));
    const meta = [];
    if (typeof rec.generation === "number") meta.push("Generation " + rec.generation);
    if (typeof rec.age_at_death === "number") {
      meta.push("lived to " + rec.age_at_death);
    }
    if (rec.cause) meta.push(rec.cause);
    if (meta.length) sheetEl.appendChild(el("p", "", meta.join(" · ")));
    if (typeof rec.money_at_death === "number") {
      sheetEl.appendChild(el("p", "v2lg-muted",
                             "Cash at death: " + formatMoney(rec.money_at_death)));
    }
    if (typeof rec.net_worth_at_death === "number") {
      sheetEl.appendChild(el("p", "v2lg-muted",
                             "Net worth at death: " +
                             formatMoney(rec.net_worth_at_death)));
    }
    sheetEl.appendChild(el("p", "v2lg-muted",
                           "This life is complete — its record stays with the family."));
    return sheetEl;
  }

  function recordsCard(records) {
    const card = el("section", "v2lg-card");
    card.id = "v2lg-records";
    card.appendChild(el("h2", "v2lg-card-title", "Previous generations"));
    for (const rec of records) {
      const row = recordSummary(rec);
      row.addEventListener("click", () => { sheet = rec.person_id; render(); });
      card.appendChild(row);
    }
    return card;
  }

  /* ---------- shared tile + M5-dialect confirm panel --------------------- */

  function actionTile(a) {
    const t = el("button", "v2lg-tile", "");
    t.type = "button";
    t.dataset.actionId = a.id;
    if (a.assetPayload && a.assetPayload.goal_id) {
      t.dataset.goalId = a.assetPayload.goal_id;
    }
    t.setAttribute("aria-label", a.label || a.id);
    t.appendChild(el("span", "v2lg-tile-label", a.label || a.id));
    if (a.description) {
      t.appendChild(el("span", "v2lg-tile-desc", a.description));
    }
    const confirming = pendingConfirm && pendingConfirm.action === a;
    if (!a.enabled) {
      t.disabled = true;
      t.setAttribute("aria-disabled", "true");
      if (a.reason) {
        t.title = a.reason;
        t.appendChild(el("span", "v2lg-reason", a.reason));
      }
    } else if (confirming) {
      t.classList.add("v2lg-tile-on");
    }
    if (a.enabled) {
      t.addEventListener("click", () => {
        if (busy) return;
        pendingConfirm = { action: a };
        confirmError = "";
        render();
      });
    }
    return t;
  }

  function confirmPanel(confirm) {
    const { action } = confirm;
    const panel = el("div", "v2lg-confirm");
    panel.appendChild(el("div", "v2lg-confirm-title", action.label || action.id));
    if (action.description) {
      panel.appendChild(el("div", "v2lg-note", action.description));
    }
    for (const c of action.knownCosts || []) {
      if (!c) continue;
      const fig = Number.isFinite(c.amount)
        ? (c.amount > 0 ? formatMoney(-c.amount) : "Free") : "";
      panel.appendChild(el("div", "v2lg-cost-line",
        c.label ? c.label + (fig ? " " + fig : "") : fig));
    }
    for (const lim of action.limits || []) {
      panel.appendChild(el("div", "v2lg-note", lim));
    }
    if (confirmError) {
      panel.appendChild(el("div", "v2lg-error", confirmError));
    }
    const row = el("div", "v2lg-confirm-btns");
    const ok = el("button", "v2lg-confirm-go", "Confirm");
    ok.type = "button";
    const cancel = el("button", "v2lg-cancel", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      if (busy) return;
      pendingConfirm = null;
      confirmError = "";
      render();
    });
    ok.addEventListener("click", () => {
      if (busy) return;
      busy = true;
      confirmError = "";
      render();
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
    });
    row.appendChild(cancel);
    row.appendChild(ok);
    panel.appendChild(row);
    return panel;
  }

  render();

  return {
    update() { render(); },
    unmount() {
      pendingConfirm = null;
      confirmError = "";
      busy = false;
      sheet = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2lg-scope");
    },
  };
}
