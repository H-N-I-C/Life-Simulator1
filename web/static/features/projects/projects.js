/* v2 Projects module (Kimi B, M6 §UI). Mounted by the shell at the top
 * of the Activities screen (B applies the registration per M6
 * 02-contracts-B.md + kickoff ruling 12). Follows the §Shell mount API:
 *
 *   const handle = mountProjects(root, hooks, data); // data=state.projects
 *   handle.update(data); handle.unmount();
 *
 * Renders the A-owned projection verbatim (frozen 02-contracts-A.md §7
 * + rulings 1-2): the commitment bar (committed/budget hours), project
 * cards (status, pct bar, hours/week), and the Remembered card
 * (pending_consequences with preview_label + "in N years" chips).
 * Start/add-hours/abandon flows are C's advertised specs (M5 dialect +
 * hours_options) with a confirm panel; crossing the time budget requires
 * the explicit tradeoff toggle — the ONLY over-budget path (kickoff
 * ruling 5); the server re-checks and its typed 409 renders verbatim.
 * Zero client-side progress math, zero stat spoilers.
 */

import { formatMoney } from "../../common.js";

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function bar(value) {
  const v = Math.max(0, Math.min(100, Math.round(value) || 0));
  const track = el("div", "v2pr-bar");
  const fill = el("div", "v2pr-bar-fill");
  fill.style.width = v + "%";
  if (v < 35) fill.classList.add("v2pr-bar-low");
  else if (v < 70) fill.classList.add("v2pr-bar-mid");
  track.appendChild(fill);
  return track;
}

/* Project progress is an achievement, not a warning: one neutral accent
 * colour regardless of pct (M6 review fix — red stays reserved for the
 * commitment-bar warnings and errors). */
function progressBar(value) {
  const v = Math.max(0, Math.min(100, Math.round(value) || 0));
  const track = el("div", "v2pr-bar");
  const fill = el("div", "v2pr-bar-fill v2pr-bar-progress");
  fill.style.width = v + "%";
  track.appendChild(fill);
  return track;
}

const STATUS_LABELS = {
  active: "Active", completed: "Done", abandoned: "Abandoned",
};

function yearsChip(ageIn) {
  if (ageIn === 0) return "this year";
  if (ageIn === 1) return "next year";
  return "in " + ageIn + " years";
}

export function mountProjects(root, hooks, data) {
  if (!root) throw new TypeError("mountProjects(root, hooks, data)");
  root.classList.add("v2pr-scope");

  let current = data || null;
  let pendingConfirm = null;   // {kind:"start"|"hours"|"abandon", action, entry}
  let startOpen = false;       // the Start row collapses to a compact toggle
  let confirmError = "";
  let busy = false;

  function stateActions() {
    const state = typeof hooks.getState === "function"
      ? hooks.getState() : null;
    return ((state && state.actions) || []).filter((a) =>
      a.id === "start_project" || a.id === "add_hours" ||
      a.id === "abandon_project");
  }

  function render() {
    for (const n of [...root.children]) n.remove();
    const projects = current;
    if (!projects) {
      root.appendChild(el("p", "v2pr-empty", "No project data yet."));
      return;
    }
    const frag = document.createDocumentFragment();

    frag.appendChild(commitmentBar(projects));

    const entries = Array.isArray(projects.entries) ? projects.entries : [];
    const active = entries.filter((e) => e.status === "active");
    if (active.length) {
      const card = el("section", "v2pr-card");
      card.appendChild(el("h2", "v2pr-title", "Projects"));
      for (const e of active) card.appendChild(projectRow(e, true));
      frag.appendChild(card);
    }

    const history = entries.filter((e) => e.status !== "active");
    if (history.length) {
      const card = el("section", "v2pr-card");
      card.appendChild(el("h2", "v2pr-title", "Past projects"));
      for (const e of history) card.appendChild(projectRow(e, false));
      frag.appendChild(card);
    }

    const remembered = el("section", "v2pr-card v2pr-remembered");
    const pending = Array.isArray(projects.pending_consequences)
      ? projects.pending_consequences : [];
    if (pending.length) {
      remembered.appendChild(el("h2", "v2pr-title", "Remembered"));
      for (const c of pending) {
        const row = el("div", "v2pr-csn");
        row.appendChild(el("span", "v2pr-csn-label",
                           c.preview_label || c.consequence_id));
        row.appendChild(el("span", "v2pr-csn-chip", yearsChip(c.age_in)));
        remembered.appendChild(row);
      }
    }

    const start = startCard();
    if (start) frag.appendChild(start);
    if (pending.length) frag.appendChild(remembered);

    root.appendChild(frag);
  }

  function commitmentBar(projects) {
    const budget = projects.budget_hours_per_week;
    const committed = projects.committed_hours_per_week;
    const wrap = el("section", "v2pr-card v2pr-commit");
    if (projects.overcommit) wrap.classList.add("v2pr-overcommit");
    const head = el("div", "v2pr-commit-head");
    head.appendChild(el("span", "v2pr-commit-label", "Time committed"));
    const val = el("span", "v2pr-commit-value",
                   committed + " / " + budget + " h per week");
    if (projects.overcommit) {
      val.appendChild(el("span", "v2pr-overcommit-tag", "Overcommitted"));
    }
    head.appendChild(val);
    wrap.appendChild(head);
    const pct = budget > 0 ? Math.round(committed / budget * 100) : 0;
    wrap.appendChild(bar(pct));
    return wrap;
  }

  function projectRow(entry, isActive) {
    const row = el("div", "v2pr-row");
    const body = el("div", "v2pr-row-body");
    const head = el("div", "v2pr-row-head");
    head.appendChild(el("span", "v2pr-label", entry.label));
    const status = el("span", "v2pr-tag v2pr-tag-" + entry.status,
                      STATUS_LABELS[entry.status] || entry.status);
    head.appendChild(status);
    body.appendChild(head);
    if (isActive) {
      const meter = el("div", "v2pr-meter");
      meter.appendChild(progressBar(entry.pct));
      meter.appendChild(el("span", "v2pr-pct", entry.pct + "%"));
      body.appendChild(meter);
      const meta = el("div", "v2pr-meta");
      meta.appendChild(el("span", "v2pr-tag",
                          entry.hours_per_week + " h/week"));
      body.appendChild(meta);
      // Per-project tiles: C advertises add_hours/abandon_project specs
      // with the project_id inline; matched 1:1 to this entry. Short
      // labels inside the card (the card already names the project);
      // the full server label stays in aria-label.
      const SHORT_LABEL = { add_hours: "Change hours",
                            abandon_project: "Abandon" };
      const acts = stateActions().filter((a) =>
        a.assetPayload && a.assetPayload.project_id === entry.project_id);
      const miniRow = el("div", "v2pr-minis");
      for (const a of acts) {
        const t = el("button", "v2pr-mini",
                     SHORT_LABEL[a.id] || a.label || a.id);
        t.type = "button";
        t.dataset.actionId = a.id;
        t.setAttribute("aria-label", a.label || a.id);
        if (!a.enabled) {
          t.disabled = true;
          t.title = a.reason || "";
          if (a.reason) t.appendChild(el("span", "v2pr-reason", a.reason));
        } else {
          t.addEventListener("click", () => {
            if (busy) return;
            pendingConfirm = { kind: a.id === "abandon_project"
                                      ? "abandon" : "hours",
                               action: a, entry };
            confirmError = "";
            render();
          });
        }
        miniRow.appendChild(t);
      }
      body.appendChild(miniRow);
    } else {
      body.appendChild(el("div", "v2pr-meta",
        entry.status === "abandoned"
          ? "Abandoned · progress kept"
          : "Completed"));
    }
    row.appendChild(body);
    return row;
  }

  function startCard() {
    const starts = stateActions().filter((a) => a.id === "start_project");
    if (!starts.length) return null;
    const card = el("section", "v2pr-card");
    // Compact toggle row (M7 review): the catalogue can be long, so the
    // tiles live behind an expander — auto-open while a confirm for one
    // of them is pending so the panel never vanishes mid-flow.
    const open = startOpen || !!pendingConfirm;
    const toggle = el("button", "v2pr-start-toggle", "");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.appendChild(el("span", "v2pr-start-toggle-label",
                          "Start something new"));
    toggle.appendChild(el("span", "v2pr-tag",
                          starts.length + (starts.length === 1
                                           ? " option" : " options")));
    toggle.appendChild(el("span", "v2pr-start-chev", open ? "\u25be" : "\u25b8"));
    toggle.addEventListener("click", () => {
      if (busy) return;
      startOpen = !startOpen;
      render();
    });
    card.appendChild(toggle);
    if (open) {
      const grid = el("div", "v2pr-tiles");
      for (const a of starts) grid.appendChild(startTile(a));
      card.appendChild(grid);
      if (pendingConfirm) card.appendChild(confirmPanel(pendingConfirm));
    }
    return card;
  }

  function startTile(a) {
    const t = el("button", "v2pr-tile", "");
    t.type = "button";
    t.dataset.actionId = a.id;
    t.dataset.catalogueId =
      (a.assetPayload && a.assetPayload.catalogue_id) || "";
    const lab = el("span", "v2pr-tile-label", a.label);
    t.appendChild(lab);
    const costs = (a.knownCosts || []).map((c) => {
      if (c && Number.isFinite(c.amount)) {
        const fig = c.amount > 0 ? formatMoney(-c.amount) : "Free";
        return c.label ? c.label + " " + fig : fig;
      }
      return c && c.label ? c.label : String(c);
    }).join(" · ");
    if (costs) t.appendChild(el("span", "v2pr-tile-cost", costs));
    const confirming = pendingConfirm && pendingConfirm.action === a;
    if (!a.enabled) {
      t.disabled = true;
      t.setAttribute("aria-disabled", "true");
      if (a.reason) {
        t.title = a.reason;
        t.appendChild(el("span", "v2pr-reason", a.reason));
      }
    } else if (confirming) {
      t.classList.add("v2pr-tile-on");
    }
    if (a.enabled) {
      t.addEventListener("click", () => {
        if (busy) return;
        pendingConfirm = { kind: "start", action: a, entry: null };
        confirmError = "";
        render();
      });
    }
    return t;
  }

  function confirmPanel(confirm) {
    const { action, entry, kind } = confirm;
    const panel = el("div", "v2pr-confirm");
    panel.appendChild(el("div", "v2pr-confirm-title",
      (action.label || action.id) +
      (entry ? " — " + entry.label : "")));

    const budget = current ? current.budget_hours_per_week : null;
    const committed = current ? current.committed_hours_per_week : 0;
    const othersCommitted = entry
      ? committed - (entry.hours_per_week || 0) : committed;

    // Hours selector: C's advertised hours_options win; without them the
    // panel shows the project's current hours read-only (abandon).
    let hoursSel = null;
    const opts = action.hoursOptions || null;
    if (kind !== "abandon" && opts && opts.length) {
      const wrap = el("label", "v2pr-input");
      wrap.appendChild(el("span", "v2pr-input-label", "Hours per week"));
      hoursSel = document.createElement("select");
      for (const o of opts) {
        const val = typeof o === "object" ? (o.id ?? o.value) : o;
        const lab = typeof o === "object" ? (o.label ?? String(val)) : o;
        const optEl = el("option", "", lab);
        optEl.setAttribute("value", String(val));
        hoursSel.appendChild(optEl);
      }
      // Default: the entry's current hours for add_hours, else the
      // first advertised option.
      const firstVal = typeof opts[0] === "object"
        ? (opts[0].id ?? opts[0].value) : opts[0];
      hoursSel.value = entry ? String(entry.hours_per_week)
                             : String(firstVal);
      wrap.appendChild(hoursSel);
      panel.appendChild(wrap);
    }

    // Budget line + the explicit tradeoff toggle — the ONLY over-budget
    // path (kickoff ruling 5). A re-checks server-side; this display is
    // arithmetic on projected figures, never eligibility math.
    let tradeToggle = null;
    const budgetLine = el("div", "v2pr-budget-line");
    function syncBudgetLine() {
      const h = hoursSel ? Number(hoursSel.value) : 0;
      const total = othersCommitted + h;
      budgetLine.textContent = "Time committed: " + othersCommitted +
        (h ? " + " + h + " = " + total : "") + " / " + budget +
        " h per week";
      const crosses = budget != null && total > budget;
      if (tradeWrap) tradeWrap.hidden = !crosses;
    }
    const tradeWrap = el("label", "v2pr-trade");
    tradeWrap.hidden = true;
    tradeToggle = document.createElement("input");
    tradeToggle.type = "checkbox";
    tradeToggle.dataset.tradeToggle = "1";
    tradeWrap.appendChild(tradeToggle);
    tradeWrap.appendChild(el("span", "", "Push through anyway"));
    if (action.tradeoffReason) {
      tradeWrap.appendChild(el("span", "v2pr-reason", action.tradeoffReason));
    }
    if (hoursSel) {
      hoursSel.addEventListener("change", syncBudgetLine);
    }
    if (kind !== "abandon") {
      panel.appendChild(budgetLine);
      panel.appendChild(tradeWrap);
      syncBudgetLine();
    }
    if (kind === "abandon" && action.reason) {
      panel.appendChild(el("div", "v2pr-note", action.reason));
    }

    if (confirmError) {
      panel.appendChild(el("div", "v2pr-error", confirmError));
    }
    const row = el("div", "v2pr-confirm-btns");
    const ok = el("button", "v2pr-confirm-go",
                  kind === "abandon" ? "Abandon" : "Confirm");
    ok.type = "button";
    const cancel = el("button", "v2pr-cancel", "Cancel");
    cancel.type = "button";
    cancel.addEventListener("click", () => {
      if (busy) return;
      pendingConfirm = null;
      confirmError = "";
      render();
    });
    ok.addEventListener("click", () => {
      if (busy) return;
      const payload = Object.assign({}, action.assetPayload || {});
      if (hoursSel) payload.hours_per_week = Number(hoursSel.value);
      const crosses = tradeWrap && !tradeWrap.hidden;
      if (crosses) {
        if (!tradeToggle.checked) {
          confirmError = "Crossing the time budget needs the tradeoff.";
          render();
          return;
        }
        payload.tradeoff = true;
      }
      busy = true;
      confirmError = "";
      render();
      hooks.sendAction(action.id, payload, action.targetId)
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
    update(projects) {
      current = projects || null;
      if (!current) pendingConfirm = null;
      render();
    },
    unmount() {
      current = null;
      pendingConfirm = null;
      for (const n of [...root.children]) n.remove();
      root.classList.remove("v2pr-scope");
    },
  };
}
