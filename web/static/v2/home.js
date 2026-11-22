/* v2 Home module (Kimi B, redesign-v2): the Life timeline screen's own
 * content. The Age button and the stats dock moved into the shell chrome
 * (feel-pass F3/F7): one big Age button centred in the bottom bar, stats
 * pinned above it — always reachable one-handed. This module keeps only
 * what is unique to the timeline screen: the honest ended-life note and
 * the M9 (ruling 4) "Legal troubles" status card, shown only while A
 * projects a relevant justice state. The timeline itself is rendered by
 * game.js: a viewport-filling chronological feed (oldest → newest) per
 * §Journal v2. */

import { justiceIsRelevant, justiceStatusLine } from
  "../features/justice/status.js";
import { businessHomeLine, businessIsRelevant } from
  "../features/business/status.js";

const homeContexts = new WeakMap();

function el(tag, className, text) {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

export function mountHome(root, hooks) {
  if (!root || !hooks || typeof hooks.getState !== "function") {
    throw new TypeError("mountHome(root, hooks) requires a root and hooks");
  }
  if (homeContexts.has(root)) unmountHome(root);
  root.classList.add("v2h-root");

  const deadNote = el("div", "v2h-dead v2-error");
  deadNote.hidden = true;
  root.appendChild(deadNote);

  // M9 (ruling 4): at-a-glance justice state, only when relevant — a
  // clean life (and every pre-M9 save) never sees this card.
  const justiceCard = el("section", "v2h-justice");
  justiceCard.hidden = true;
  const justiceHead = el("div", "v2h-justice-head");
  justiceHead.appendChild(el("h2", "v2h-justice-title", "Legal troubles"));
  const justiceLine = el("p", "v2h-justice-line");
  const justiceOpen = el("button", "v2h-justice-open", "Open case file");
  justiceOpen.type = "button";
  if (typeof hooks.openJustice === "function") {
    justiceOpen.addEventListener("click", () => hooks.openJustice());
  }
  justiceCard.append(justiceHead, justiceLine, justiceOpen);
  root.appendChild(justiceCard);

  // M10 (kickoff ruling 6): the Home business card appears ONLY when
  // insolvency or tax arrears exist — a healthy business life (and every
  // pre-M10 save) never sees it.
  const bizCard = el("section", "v2h-justice v2h-business");
  bizCard.hidden = true;
  const bizHead = el("div", "v2h-justice-head");
  bizHead.appendChild(el("h2", "v2h-justice-title", "Business matters"));
  const bizLine = el("p", "v2h-justice-line");
  const bizOpen = el("button", "v2h-justice-open", "Open Business");
  bizOpen.type = "button";
  if (typeof hooks.openBusiness === "function") {
    bizOpen.addEventListener("click", () => hooks.openBusiness());
  }
  bizCard.append(bizHead, bizLine, bizOpen);
  root.appendChild(bizCard);

  const ctx = { mounted: true };
  homeContexts.set(root, ctx);

  function render(state) {
    const dead = state && state.status === "dead";
    deadNote.hidden = !dead;
    if (dead) {
      deadNote.textContent = "This life has ended. The record remains — " +
        "open the More menu to continue as a child or view the archive.";
    }
    const j = state && state.justice;
    const relevant = justiceIsRelevant(j);
    justiceCard.hidden = !relevant;
    if (relevant) justiceLine.textContent = justiceStatusLine(j);
    const bz = state && state.business;
    const bizRelevant = businessIsRelevant(bz);
    bizCard.hidden = !bizRelevant;
    if (bizRelevant) bizLine.textContent = businessHomeLine(bz);
  }

  render(hooks.getState());
  return {
    update(state) { if (ctx.mounted) render(state); },
    unmount() {
      if (homeContexts.get(root) === ctx) unmountHome(root);
    },
  };
}

export function unmountHome(root) {
  if (!root) return;
  const ctx = homeContexts.get(root);
  if (ctx) ctx.mounted = false;
  homeContexts.delete(root);
  root.textContent = "";
  root.classList.remove("v2h-root");
}
