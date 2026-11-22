/* Fame status helpers (Kimi B, M11 §UI) — pure functions, no DOM and
 * no common.js dependency, so the shell header (v2/shell.js) and the
 * Fame module can both import them without dragging in heavy machinery.
 * Every value is either frozen UI chrome or A's verbatim FROZEN §9
 * projection value; never an invented fame fact. */

/* The header chip (kickoff ruling 6) appears ONLY when famous AND with
 * an audience: a projected fame_level that is not the baseline band,
 * and followers > 0. A never-famous life (and every pre-M11 save)
 * shows nothing — no dead chip. */
const BASELINE_BANDS = new Set(["unknown", "none", ""]);

export function fameIsRelevant(fame) {
  if (!fame) return false;
  const followers = fame.total_followers;
  if (typeof followers !== "number" || followers <= 0) return false;
  const band = fame.fame_level;
  if (!band || BASELINE_BANDS.has(String(band).toLowerCase())) return false;
  return true;
}

/* Compact chip text for the header, e.g. "★ Known · 12,400". */
export function fameChipText(fame) {
  if (!fame) return "";
  const parts = [];
  if (fame.fame_level) parts.push(String(fame.fame_level));
  if (typeof fame.total_followers === "number") {
    parts.push(fame.total_followers.toLocaleString());
  }
  return parts.join(" · ");
}

/* Short status line for any at-a-glance surface (the chip's title). */
export function fameBandLine(fame) {
  if (!fame) return "";
  const parts = [];
  if (fame.fame_level) parts.push(String(fame.fame_level));
  const accounts = fame.accounts || [];
  if (accounts.length) {
    parts.push(accounts.length + (accounts.length === 1
      ? " account" : " accounts"));
  }
  return parts.join(" · ");
}
