// The test page: writes what the normalizer reads in a description.
//
// worker.js runs the normalizer. This file sends it the text and shows the answer: one
// row for each ingredient or amount and one for the form, that open to say which words
// each was read from. What is missing is always shown, with the reason.

import { draw } from "./overview.js";
import { copy, dropdown } from "./portfolio.js";

const form = document.getElementById("read");
const input = document.getElementById("text");
const status = document.getElementById("status");
const result = document.getElementById("result");
const data = document.getElementById("data");
const openAll = document.getElementById("open-all");
const copies = { text: "copy-text", json: "copy-json" };

const CATALOG = "https://juandavidalvarez9.github.io/colombia-medicines-catalog/";

const REASONS = {
  ingredient: {
    not_written: "The text names no ingredient and no brand.",
    unknown_brand:
      "No word of the text is in the lists of ingredients and brands. It can be a " +
      "brand that the lists do not have.",
    groups: "The text names several substances together.",
    not_active: "What the text names is not an active ingredient.",
    contradiction: "The text names two substances that do not agree.",
    unclear: "What the text names is not clear.",
  },
  strength: {
    not_written: "The text gives no amount.",
    not_paired: "The text does not say which ingredient each amount is of.",
  },
  form: {
    not_written: "The text does not say the form.",
    only_a_container: "The text says only what the medicine comes in.",
    not_in_list: "The list of forms does not have the one of the text yet.",
  },
};
const FIELDS = { ingredient: "ingredient", strength: "strength", form: "dosage form" };

const waiting = new Map();
let asked = 0;
let ready = false;
let last = null;
let megabytes = "7";

function element(tag, className, text, language) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  if (language) {
    node.lang = language;
  }
  return node;
}

// The units are UCUM codes. The two most common ones are shown as people write them.
function unit(code) {
  return code
    .replace("[iU]", "IU")
    .replace("[arb'U]", "U")
    .replace("10*6.", "million ");
}

function amount(number, code) {
  return `${number} ${unit(code)}`.trim();
}

function strength(part) {
  let text = part.amount ? amount(part.amount, part.unit) : "";
  if (part.per_unit) {
    text += ` in ${amount(part.per_amount, part.per_unit)}`;
  }
  if (part.reference_amount) {
    const reference = amount(part.reference_amount, part.reference_unit);
    text = `${text} equivalent to ${reference}`.trim();
  }
  return text;
}

function reason(field, code, brand) {
  if (code === "ambiguous_brand") {
    return `The brand ${brand} has products with different ingredients.`;
  }
  return REASONS[field][code] ?? code;
}

function rows() {
  return [...data.querySelectorAll("details")];
}

// The button that opens every row stays pressed while all of them are open.
function tellOpen() {
  const open = rows().length > 0 && rows().every((each) => each.open);
  openAll.setAttribute("aria-pressed", String(open));
}

// A row that opens: what was read, and under it, from what.
function row(kind, title, language, value, badge, details) {
  const node = element("details", `datum ${kind}`);
  node.addEventListener("toggle", tellOpen);
  const summary = element("summary", "arrow");
  summary.append(element("span", "name", title, language));
  if (value) {
    summary.append(element("span", "value", value));
  }
  if (badge) {
    summary.append(element("span", badge[0], badge[1]));
  }
  const list = element("dl");
  for (const [term, description] of details) {
    if (description) {
      const cell = element("dd");
      cell.append(description);
      list.append(element("dt", "", term), cell);
    }
  }
  node.append(summary, list);
  return node;
}

function quoted(text) {
  return text && element("q", "", text, "es");
}

function code(text) {
  return text && element("code", "", text);
}

// The words that the catalog has too: the ones of the text, not the name of the list. A
// text with "equivalente a" is read whole, so there the name is the one to look for.
function search(part, read) {
  const raw = /E[QC]\w{0,3}VAL|E?UIVALENTE|EQUIV/i.test(part.ingredient_text);
  const words =
    part.found === "brand" ? read.brand : raw ? part.name : part.ingredient_text;
  if (!words) {
    return "";
  }
  const link = element("a", "", `Search “${words}” in the register`);
  link.href = `${CATALOG}?q=${encodeURIComponent(words)}`;
  return link;
}

function component(part, read) {
  const brand = part.found === "brand";
  const said = strength(part);
  const codes = [part.unit, part.per_unit, part.reference_unit].filter(Boolean);
  const badge = brand
    ? ["badge", `Only through the brand ${read.brand}`]
    : part.found && ["badge good", "Named in the text"];
  return row(
    part.found ? "ingredient" : "unnamed",
    part.found ? part.name : "Amount with no ingredient",
    part.found ? "es" : "",
    said,
    badge,
    [
      ["Ingredient read from", quoted(part.ingredient_text)],
      ["Amount read from", quoted(part.strength_text)],
      ["Unit codes (UCUM)", code([...new Set(codes)].join(", "))],
      [
        "In the list of ingredients",
        part.ingredient
          ? code(part.ingredient)
          : part.found && "No. This is the name as the text says it.",
      ],
      ["In the catalog", part.found && search(part, read)],
    ],
  );
}

function show(answer) {
  const read = JSON.parse(answer.json);
  last = { json: JSON.stringify(read, null, 2), text: answer.shown };
  document.getElementById("read-text").textContent = read.text;
  const shown = read.components.map((part) => component(part, read));
  if (read.form) {
    shown.push(
      row("form", read.form_name, "es", "", ["kind", "Dosage form"], [
        ["Read from", quoted(read.form_text)],
        ["In the list of forms", code(read.form)],
      ]),
    );
  }
  const missing = element("ul", "missing");
  for (const [field, why] of Object.entries(read.missing)) {
    const item = element("li");
    item.dataset.field = field;
    item.dataset.reason = why;
    item.append(
      element("strong", "", `No ${FIELDS[field] ?? field}. `),
      reason(field, why, read.brand),
    );
    missing.append(item);
  }
  data.replaceChildren(...shown);
  if (missing.childElementCount) {
    data.append(missing);
  }
  openAll.hidden = !shown.length;
  tellOpen();
  result.hidden = false;
  bringIntoView();
  const found = read.components.filter((part) => part.found).length;
  status.textContent = found
    ? `${found} ${found === 1 ? "ingredient" : "ingredients"} read. Open a row to see ` +
      "the words it comes from."
    : "No ingredient was recognized. The reason is below.";
  status.dataset.text = read.text;
}

// On a phone, the keyboard and the start of the page would hide the answer.
function bringIntoView() {
  if (matchMedia("(pointer: coarse)").matches) {
    input.blur();
  }
  if (result.getBoundingClientRect().top > innerHeight * 0.7) {
    status.scrollIntoView();
  }
}

function run(text) {
  if (document.body.dataset.state === "error") {
    return;
  }
  const wanted = text.trim();
  asked += 1;
  waiting.clear();
  result.hidden = true;
  last = null;
  delete status.dataset.text;
  if (!wanted) {
    status.textContent = "Write a description, such as loratadina 10 mg tabletas.";
    return;
  }
  waiting.set(asked, wanted);
  if (ready) {
    status.textContent = "Reading…";
  } else if (document.body.dataset.state === "loading") {
    status.textContent = "Still loading. The description will be read when it is done.";
  }
  worker.postMessage({ id: asked, text: wanted });
}

function fail(message) {
  document.body.dataset.state = "error";
  status.classList.add("bad");
  status.textContent =
    `The normalizer could not be loaded (${message}). ` +
    "Load the page again, or use a newer version of the browser.";
}

const STEPS = {
  download: () =>
    `Downloading the normalizer: about ${megabytes} MB, only the first time…`,
  lists: () => "Reading the lists of medicines…",
};

setTimeout(() => {
  if (document.body.dataset.state === "loading") {
    status.textContent =
      "It is taking longer than usual. With a slow connection, wait a little more. " +
      "If it does not finish, use a newer version of the browser.";
  }
}, 45_000);

const worker = new Worker("worker.js", { type: "module" });
worker.addEventListener("error", (event) => {
  fail(event.message || "the browser did not start it");
});
worker.addEventListener("message", ({ data: message }) => {
  if (message.failed) {
    fail(message.failed);
  } else if (message.step === "ready") {
    ready = true;
    document.body.dataset.state = "ready";
    if (!waiting.size) {
      status.textContent = "Ready. Write a description or choose an example.";
    }
  } else if (message.step) {
    document.body.dataset.step = message.step;
    if (!waiting.size) {
      status.textContent = STEPS[message.step]();
    }
  } else if (waiting.delete(message.id)) {
    if (!message.error) {
      show(message);
    } else if (document.body.dataset.state !== "error") {
      status.textContent = `The description could not be read: ${message.error}`;
    }
  }
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  run(input.value);
});
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    run(input.value);
  }
});
const examples = document.getElementById("examples");
const { close } = dropdown(examples);
for (const example of examples.querySelectorAll(".example")) {
  example.addEventListener("click", () => {
    close();
    examples.querySelector("button").focus();
    input.value = example.dataset.text;
    run(input.value);
  });
}
document.getElementById("clear").addEventListener("click", () => {
  input.value = "";
  run("");
  input.focus();
});

// The texts and brands of the numbers are links that read them here. The browser
// follows them itself when they are opened in another tab.
const overview = document.getElementById("overview");
overview.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='?q=']");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey) {
    return;
  }
  event.preventDefault();
  input.value = link.textContent;
  run(input.value);
  status.focus({ preventScroll: true });
  form.scrollIntoView();
});
draw(overview);

openAll.addEventListener("click", () => {
  const open = openAll.getAttribute("aria-pressed") !== "true";
  for (const each of rows()) {
    each.open = open;
  }
});
for (const [kind, id] of Object.entries(copies)) {
  const button = document.getElementById(id);
  button.addEventListener("click", () => copy(button, last[kind]));
}

try {
  const response = await fetch("meta.json");
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  const meta = await response.json();
  megabytes = (meta.first_visit_bytes / 1e6).toFixed(0);
  document.getElementById("version").textContent = meta.version;
  // 1.0.0 is a published version, and 1.0.0rc1 the one that is being prepared.
  document.getElementById("candidate").hidden = /^[\d.]+$/.test(meta.version);
  document.getElementById("snapshot").textContent = meta.snapshot;
  document.getElementById("pyodide").textContent = meta.pyodide;
} catch {
  // The versions are only information: the page works without them.
}

// The home page of the products can open this one with a text.
const given = new URLSearchParams(location.search).get("q");
if (given) {
  input.value = given.slice(0, input.maxLength);
  run(input.value);
}
