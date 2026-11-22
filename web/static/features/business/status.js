/* Business status helpers (Kimi B, M10 §UI) — pure functions, no DOM and
 * no common.js dependency, so both the Business module and the Home
 * module (v2/home.js) can import them without dragging in the money
 * machinery. Every word is either frozen UI chrome or A's verbatim
 * FROZEN §8 projection value; never an invented financial fact. */

/* Home-card relevance (kickoff ruling 6): the Home card appears ONLY
 * when insolvency or tax arrears exist — a healthy business life (and
 * every pre-M10 save) never gets a front-page business card. */
function arrearsOf(b) {
  if (!b) return 0;
  // A's landed projection names the counter tax_arrears (draft said
  // tax_deferred — both accepted, arrears first).
  const v = (typeof b.tax_arrears === "number") ? b.tax_arrears
                                                : b.tax_deferred;
  return Number.isFinite(v) ? v : 0;
}

export function businessIsRelevant(b) {
  if (!b) return false;
  if (arrearsOf(b) > 0) return true;
  const list = b.businesses || [];
  return list.some((x) => x && x.status === "bankrupt");
}

/* Short status line for the Home card. */
export function businessHomeLine(b) {
  if (!b) return "";
  const parts = [];
  const busted = (b.businesses || []).filter(
    (x) => x && x.status === "bankrupt" && x.label);
  if (busted.length) {
    parts.push(busted.length === 1
      ? busted[0].label + " went bankrupt"
      : busted.length + " businesses went bankrupt");
  }
  if (arrearsOf(b) > 0) {
    parts.push("tax arrears carried forward");
  }
  return parts.join(" · ");
}
