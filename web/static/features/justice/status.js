/* Justice status helpers (Kimi B, M9 §UI) — pure functions, no DOM and
 * no common.js dependency, so both the Justice module and the Home
 * module (v2/home.js) can import them without dragging in the avatar
 * machinery. Every word is either frozen UI chrome or A's verbatim
 * FROZEN §10 projection value; never an invented legal fact. */

const CASE_PHASES = new Set(["reported", "charged", "court", "sentenced",
                             "dismissed", "acquitted", "closed"]);

export { CASE_PHASES };

/* Criminal-record relevance (ruling 4: the Home card shows only when
 * relevant). A clean projected life returns false — the game never
 * advertises trouble on the front page. */
export function justiceIsRelevant(justice) {
  if (!justice) return false;
  if (justice.custody && justice.custody !== "free") return true;
  if (justice.active_case) return true;
  const rec = justice.record;
  if (rec && ((rec.convictions || 0) > 0 || (rec.juvenile || 0) > 0)) {
    return true;
  }
  return false;
}

/* Custody-only line for the Justice screen's sentence card (the Home
 * card uses the full justiceStatusLine). */
export function justiceCustodyLine(justice) {
  if (!justice) return "";
  if (justice.custody === "serving") {
    return typeof justice.years_left === "number"
      ? "Serving " + justice.years_left + " more year" +
        (justice.years_left === 1 ? "" : "s")
      : "Serving a sentence";
  }
  if (justice.custody === "paroled") {
    return typeof justice.years_left === "number"
      ? "On parole — " + justice.years_left + " year" +
        (justice.years_left === 1 ? "" : "s") + " left"
      : "On parole";
  }
  return "";
}

/* Short status line for the Home card. */
export function justiceStatusLine(justice) {
  if (!justice) return "";
  const parts = [];
  if (justice.custody === "serving") {
    parts.push(typeof justice.years_left === "number"
      ? "Serving " + justice.years_left + " more year" +
        (justice.years_left === 1 ? "" : "s")
      : "Serving a sentence");
  } else if (justice.custody === "paroled") {
    parts.push(typeof justice.years_left === "number"
      ? "On parole — " + justice.years_left + " year" +
        (justice.years_left === 1 ? "" : "s") + " left"
      : "On parole");
  }
  const c = justice.active_case;
  if (c && c.label) {
    parts.push("Case: " + c.label +
               (CASE_PHASES.has(c.phase) ? " (" + c.phase + ")" : ""));
  }
  const rec = justice.record;
  if (rec && (rec.convictions || 0) > 0) {
    parts.push(rec.convictions + (rec.convictions === 1
      ? " conviction" : " convictions") +
      (rec.last_label ? " — last: " + rec.last_label : ""));
  } else if (rec && (rec.juvenile || 0) > 0) {
    parts.push(rec.juvenile + (rec.juvenile === 1
      ? " juvenile case" : " juvenile cases"));
  }
  return parts.join(" · ");
}
