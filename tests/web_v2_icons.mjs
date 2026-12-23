/* Icons (web/static/v2/icons.js): every catalogue item has its own
 * fitting icon, names never pick one, unknown headings stay plain.
 * Run: node tests/web_v2_icons.mjs */
import assert from "node:assert";
import { readFileSync } from "node:fs";
import { itemIcon, jobIcon, titleIcon } from "../web/static/v2/icons.js";

const data = (name) => JSON.parse(readFileSync(new URL(
  `../src/game/content/${name}.json`, import.meta.url), "utf8"));
const label = (x) => x.label || x.name;

for (const [file, key] of [["assets/cars", "cars"],
  ["assets/homes", "listings"], ["assets/possessions", "possessions"],
  ["projects/projects", "projects"], ["business/businesses", "businesses"],
  ["business/market", "instruments"], ["places/pets", "species"],
  ["places/holidays", "packages"], ["places/venues", "venues"],
  ["education/programs", "programs"], ["social/clubs", "clubs"]]) {
  for (const row of Object.values(data(file)[key])) {
    assert.notEqual(itemIcon(label(row)), "✨",
      `${file}: no icon for "${label(row)}"`);
  }
}

const roles = Object.values(data("careers/careers").roles);
assert.ok(roles.length >= 12);
for (const role of roles) assert.ok(jobIcon(role.label));
assert.notEqual(jobIcon("Electrician"), jobIcon("Electrical apprentice"));
assert.equal(jobIcon("Something new"), "💼");

// A person's name must not decide the icon.
for (const name of ["Violin", "Barb Carr", "Rose Beach", "Rob"]) {
  assert.equal(itemIcon("Spend time with " + name), "☕");
  assert.equal(itemIcon("Befriend " + name), "👋");
}
// Whole words only: no "bar" in "Barbara", no "car" in "care".
assert.notEqual(itemIcon("Call Barbara"), "🍸");
assert.notEqual(itemIcon("Care home shift"), "🚗");

assert.equal(titleIcon(" Job openings "), "📋");
assert.equal(titleIcon("The Meeting Invite"), null);
assert.equal(itemIcon("Zzz", "v2ry-tile-label"), "👑");
console.log("icons: OK");
