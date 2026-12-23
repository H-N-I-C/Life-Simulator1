/* Decorative icons for headings, jobs, buttons and items.
 *
 * The icon is stored in a `data-ic` attribute and drawn by icons.css as a
 * ::before with empty alternative text. Labels, textContent and what a
 * screen reader says therefore never change. One observer covers every
 * screen, so feature modules need no icon code of their own. */

/* Headings and menu items: exact text only, so unknown ones stay plain. */
const TITLES = {
  "work": "💼", "job openings": "📋", "career history": "🗂️",
  "work actions": "🛠️", "electrical": "⚡", "office": "🏢",
  "healthcare": "🏥", "music": "🎵",
  "education": "🎓", "programs": "📚", "qualifications": "📜",
  "past enrollments": "🗂️", "education actions": "✏️", "skills": "🧠",
  "business & investing": "📈", "business": "🏪", "start a business": "🚀",
  "investing": "📈", "rentals": "🔑", "tax": "🧾",
  "home": "🏠", "cars": "🚗", "possessions": "🎒", "loans": "🏦",
  "housing, cars & loans": "🏘️", "finances": "💰", "ledger": "📒",
  "finance actions": "💵", "family": "👪", "friends": "🤝",
  "family actions": "🏡", "relationship actions": "💬", "clubs": "🎯",
  "start something new": "🌱", "adopt a companion": "🐾", "pets": "🐾",
  "holidays": "🏖️", "nightlife": "🌃", "activities": "🎯", "health": "❤️",
  "general": "✨", "projects": "🌱", "places": "📍",
  "legacy": "🏛️", "life goals": "🎯", "achievements": "🏆",
  "heirlooms": "🏺", "will": "📜", "family memory": "📖",
  "family tree": "🌳", "previous generations": "🕰️",
  "justice": "⚖️", "risky choices": "🎲", "case file": "📁",
  "criminal record": "🗃️", "clean record": "✅", "what it changes": "🔎",
  "your options": "🧭", "fame": "🌟", "you": "👤", "your feed": "📱",
  "post": "📣", "music track": "🎵", "the music track": "🎵",
  "the costs of fame": "📸",
  "royal household": "👑", "royal identity": "👑",
  "duties and public approval": "🎗️", "royal duty actions": "📜",
  "all lives": "👥", "your lives": "👥", "character editor": "🎨",
  "dating & weddings": "💍", "world": "🌍", "timeline": "📅",
  "what happened": "📣",
};

const JOBS = [
  [/supervis/, "👷"], [/apprentice/, "🧰"],
  [/senior electric/, "🔌"], [/electric/, "⚡"], [/office assistant/, "📎"],
  [/coordinator/, "📋"], [/specialist/, "📊"], [/manager/, "💼"],
  [/senior nurse/, "🏥"], [/nurse/, "🩺"], [/qualified care/, "❤️"],
  [/care/, "🤲"], [/music|busker|band|singer|record/, "🎵"],
];

/* Items and actions. The first match wins: verbs that carry a person's
 * name come first, so a name can never pick the icon. */
const ITEMS = [
  [/^spend time/, "☕"], [/^(befriend|make friends)/, "👋"],
  [/^(have a )?conversation|^talk/, "💬"], [/^compliment/, "😊"],
  [/^insult/, "😠"], [/^ask .*money/, "💵"], [/^surrender/, "🕊️"],
  [/^(break up|divorce)/, "💔"], [/^(propose|marry)/, "💍"],
  [/^(date|flirt|ask out|find love)/, "💕"],
  [/baby|child(ren)?\b|raise a family/, "👶"],
  /* money and work */
  [/lottery/, "🎟️"], [/index fund/, "📈"], [/food-sector/, "🌽"],
  [/works-sector/, "🏗️"], [/mortgage|loan|debt|repay/, "🏦"],
  [/^(find|look for|apply|get) .*(job|work)|^seek promotion/, "💼"],
  [/^(resign|quit|retire)/, "🚪"], [/hours|overtime/, "⏰"],
  [/^work hard/, "💪"],
  /* businesses */
  [/bakery/, "🥐"], [/bike|bicycle/, "🚲"], [/craft store/, "🧶"],
  [/food truck/, "🚚"], [/bookkeeping/, "🧮"], [/orchard/, "🍎"],
  /* homes */
  [/bedsit/, "🛏️"], [/garden apartment/, "🌿"], [/cottage/, "🏡"],
  [/high-rise/, "🏙️"], [/flat|apartment/, "🏢"], [/bungalow/, "🛖"],
  [/house|own a home|\bhome\b/, "🏠"], [/tenan|rental/, "🔑"],
  [/^move|city break/, "🏙️"],
  /* cars */
  [/banger/, "🚙"], [/work van/, "🚐"], [/coupe|convertible/, "🏎️"],
  [/four-wheel/, "🚙"], [/driving|licen[cs]e/, "🪪"],
  [/\bcar\b|hatch|sedan/, "🚗"],
  /* belongings */
  [/violin/, "🎻"], [/guitar/, "🎸"], [/piano/, "🎹"],
  [/console/, "🎮"], [/sewing|quilt/, "🧵"], [/stamp/, "✉️"],
  [/camera/, "📷"], [/cricket/, "🏏"], [/laptop/, "💻"],
  [/tool ?(set|box)|woodwork/, "🧰"], [/rowing/, "🚣"],
  [/fridge/, "🧊"], [/camping|tent\b/, "⛺"], [/watch\b/, "⌚"],
  [/compass/, "🧭"], [/vase|pottery/, "🏺"],
  [/painting|\bart\b/, "🎨"], [/edition|book club|memoir/, "📖"],
  /* learning and projects */
  [/novel|poem|\bwrit/, "✍️"], [/marathon|runners/, "🏃"],
  [/swim/, "🏊"], [/strength|gym|exercise|work ?out/, "🏋️"],
  [/sign language/, "🤟"], [/french|spanish|language/, "🗣️"],
  [/nursing|care diploma/, "🩺"], [/electrical/, "⚡"],
  [/business/, "💼"], [/^study|stud(y|ies) hard/, "📖"],
  [/^enroll|program|school|universit/, "🎓"], [/^practi[cs]al/, "🛠️"],
  [/^organi[sz]ation/, "🗂️"], [/^communication/, "💬"],
  [/^care$/, "🤲"], [/^musicianship/, "🎵"],
  /* pets, trips and evenings out */
  [/\bdog\b/, "🐶"], [/\bcat\b/, "🐱"], [/rabbit/, "🐰"],
  [/budgie|bird/, "🐦"], [/\bvet\b/, "🩺"], [/beach/, "🏖️"],
  [/visit to relatives/, "👪"], [/backpack/, "🎒"], [/\bpub\b/, "🍺"],
  [/\bbar\b/, "🍸"], [/live music|concert|\bgig/, "🎤"],
  [/caf[eé]/, "☕"], [/night/, "🌃"],
  /* clubs */
  [/chess/, "♟️"], [/football/, "⚽"], [/drama/, "🎭"],
  [/science/, "🔬"], [/debate/, "🎙️"], [/kitchen/, "🍲"],
  [/bowling/, "🎳"], [/\bclub\b/, "🎯"],
  /* health and wellbeing */
  [/witch/, "🔮"], [/plastic surgery/, "💉"],
  [/doctor|hospital|treat/, "🩺"], [/meditat|quiet day|rest\b/, "🧘"],
  [/listen to music/, "🎧"], [/movie|cinema/, "🎬"], [/library/, "📚"],
  /* goals, fame, justice, royalty */
  [/live to 100/, "💯"], [/see the world|abroad|travel/, "✈️"],
  [/rolling in it|million/, "🤑"], [/keep learning|lifelong/, "🎓"],
  [/chatterbox/, "💬"], [/lenswall/, "📸"], [/longform/, "📰"],
  [/\bpost\b|photo/, "📸"], [/shoplift|steal|rob|burgl|theft/, "🕶️"],
  [/lawyer|plead|appeal|court|trial/, "⚖️"], [/reception/, "🥂"],
  [/ferry/, "⛴️"], [/abdicat|throne|crown|heir/, "👑"],
  [/^sell/, "🏷️"], [/^(buy|shop)/, "🛍️"], [/walk/, "🚶"],
];

/* Tiles that match nothing still get their screen's icon. */
const SCREEN_FALLBACK = [
  ["v2ry-", "👑"], ["v2fm-", "🌟"], ["v2ju-", "⚖️"], ["v2bz-", "🏪"],
  ["v2lg-", "🎯"], ["v2pr-", "🌱"], ["v2li-", "✨"], ["v2pl-", "📍"],
  ["v2as-", "📦"],
];

function match(rules, text) {
  for (const [rule, icon] of rules) if (rule.test(text)) return icon;
  return null;
}

export function titleIcon(text) {
  return TITLES[String(text || "").trim().toLowerCase()] || null;
}

export function jobIcon(label) {
  return match(JOBS, String(label || "").toLowerCase()) || "💼";
}

export function itemIcon(label, className = "") {
  const text = String(label || "").trim().toLowerCase();
  const found = match(ITEMS, text);
  if (found) return found;
  const row = SCREEN_FALLBACK.find(([p]) => className.includes(p));
  return row ? row[1] : "✨";
}

const TITLE_SELECTOR = "h1, h2, h3, .v2-more button, " +
  ".v2pr-start-toggle-label, .v2li-start-toggle-label";
const JOB_SELECTOR = ".v2cw-opening-head, .v2cw-job-head";
const ITEM_SELECTOR = "[class*='-tile-label'], .actionlist > button, " +
  "#actionList > button, .v2as-label, .v2pr-label, .v2sk-skill-name, " +
  ".v2ed-program-head";

/* The label is the first text of the element; costs and reasons follow. */
function labelOf(node) {
  const first = node.firstChild;
  return first ? first.textContent : "";
}

function setIcon(node, icon) {
  if (!icon) {
    if (node.hasAttribute("data-ic")) node.removeAttribute("data-ic");
  } else if (node.getAttribute("data-ic") !== icon) {
    node.setAttribute("data-ic", icon);
  }
}

export function decorate(root) {
  for (const n of root.querySelectorAll(TITLE_SELECTOR)) {
    setIcon(n, titleIcon(labelOf(n)));
  }
  for (const n of root.querySelectorAll(JOB_SELECTOR)) {
    setIcon(n, jobIcon(labelOf(n)));
  }
  for (const n of root.querySelectorAll(ITEM_SELECTOR)) {
    setIcon(n, itemIcon(labelOf(n), n.className));
  }
}

/* Attribute changes are not observed, so decorating never re-triggers. */
export function startIcons(doc = document) {
  decorate(doc);
  new MutationObserver(() => decorate(doc))
    .observe(doc.body, { childList: true, subtree: true });
}
