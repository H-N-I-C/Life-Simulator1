/* v2 World module (Kimi B, M13 §B, FROZEN 03-freeze.md rulings 1/10/14).
 * The World full screen from the header ⋯ menu — A's world_view projection
 * renders verbatim: {year, state, label, reason_line, history} (history
 * newest first, max 40 rows of {year, kind, title, line, effects}).
 *
 * Pure presentation: zero client eligibility, zero client math — the year,
 * condition, reason line and every history row are server text shown
 * exactly as projected. Pre-M13 saves have no state.world and see nothing
 * (the menu entry stays hidden until A projects, same pattern as
 * justice/fame). */

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function worldOf(hooks) {
  const s = (typeof hooks.getState === "function" && hooks.getState()) || {};
  return s.world || null;
}

/* Menu-entry gate, same contract as justiceIsRelevant/fameIsRelevant:
 * A projects state.world for every migrated save, so this is true for all
 * post-migration states and false only for a missing projection. */
export function worldIsRelevant(world) {
  return !!world && Number.isFinite(world.year);
}

/* One-line summary for surfaces that mention the world in passing
 * (Home card, header subtitle helpers). Server text verbatim. */
export function worldStatusLine(world) {
  if (!worldIsRelevant(world)) return "";
  const parts = [String(world.year)];
  if (world.label) parts.push(world.label);
  if (world.reason_line) parts.push(world.reason_line);
  return parts.join(" · ");
}

const EMPTY_LINE = "No world events yet — history starts when the year turns.";

/* ---------- history row -------------------------------------------------- */

function historyRow(r) {
  const row = el("div", "v2wo-row");
  if (r.kind) row.dataset.kind = r.kind;
  const head = el("div", "v2wo-row-head");
  head.appendChild(el("span", "v2wo-row-year", r.year));
  if (r.kind) head.appendChild(el("span", "v2wo-row-kind", r.kind));
  row.appendChild(head);
  if (r.title) row.appendChild(el("div", "v2wo-row-title", r.title));
  if (r.line) row.appendChild(el("div", "v2wo-row-line", r.line));
  if (Array.isArray(r.effects) && r.effects.length) {
    const fx = el("ul", "v2wo-row-effects");
    for (const e of r.effects) {
      if (!e) continue;
      fx.appendChild(el("li", "v2wo-row-effect", e));
    }
    row.appendChild(fx);
  }
  return row;
}

/* ---------- full screen --------------------------------------------------- */

export function mountWorld(root, hooks /*, data */) {
  if (!root) throw new TypeError("mountWorld(root, hooks)");
  root.classList.add("v2wo-scope");

  function render() {
    root.textContent = "";
    const world = worldOf(hooks);

    const screen = el("section", "screen v2wo-screen");
    screen.setAttribute("aria-label", "World");

    if (!worldIsRelevant(world)) {
      /* Friendly empty state — only reachable if the entry is somehow
       * opened without a projection (defensive; the menu hides first). */
      const card = el("div", "card v2wo-empty");
      card.appendChild(el("h2", "v2wo-title", "World"));
      card.appendChild(el("p", "v2wo-empty-line", EMPTY_LINE));
      screen.appendChild(card);
      root.appendChild(screen);
      return;
    }

    /* Current condition card: year leads (ruling 10 style), then the
     * condition label and A/C's reason line, all verbatim. */
    const now = el("div", "card v2wo-now");
    const nowHead = el("div", "v2wo-now-head");
    nowHead.appendChild(el("span", "v2wo-year", world.year));
    let chipText = null;
    if (world.state) {
      chipText = world.label || world.state;
      const chip = el("span", "v2wo-chip", chipText);
      chip.dataset.state = world.state;
      nowHead.appendChild(chip);
    }
    now.appendChild(nowHead);
    if (world.label && world.label !== chipText) {
      now.appendChild(el("div", "v2wo-cond", world.label));
    }
    if (world.reason_line) {
      now.appendChild(el("p", "v2wo-reason", world.reason_line));
    }
    screen.appendChild(now);

    /* History card, newest first exactly as projected (A caps at 40). */
    const hist = el("div", "card v2wo-history");
    hist.appendChild(el("h2", "v2wo-title", "World history"));
    const rows = Array.isArray(world.history) ? world.history : [];
    if (rows.length) {
      const list = el("div", "v2wo-rows");
      for (const r of rows) list.appendChild(historyRow(r));
      hist.appendChild(list);
    } else {
      hist.appendChild(el("p", "v2wo-empty-line", EMPTY_LINE));
    }
    screen.appendChild(hist);

    root.appendChild(screen);
  }

  render();

  return {
    update() { render(); },
    unmount() {
      root.classList.remove("v2wo-scope");
      root.textContent = "";
    },
  };
}
