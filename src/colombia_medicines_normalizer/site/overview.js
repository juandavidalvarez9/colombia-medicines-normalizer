// The normalizer in numbers: cards and charts drawn from overview.json, which is made
// with the page (see overview.py). They do not wait for the normalizer to load.
// A text or a brand is a link that reads it above; app.js follows it.

const REPOSITORY =
  "https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/";
// The page of the FDA for a code of a substance.
const FDA_SUBSTANCE = "https://precision.fda.gov/uniisearch/srs/unii/";
const LISTED = 8; // dosage forms drawn; the table has them all

const FIELDS = { substances: "Substance", strengths: "Strength", form: "Dosage form" };
const GROUPS = { product: "Names of products", composition: "Raw materials" };

// The three ways to look at the measure.
const VIEWS = {
  precision: {
    button: "Is it right?",
    text: "Of what it reads, how much is right.",
    said: (part) => `${part.count} right of ${part.total} read`,
  },
  recall: {
    button: "Does it miss much?",
    text: "Of what the descriptions say, how much it finds.",
    said: (part) => `${part.count} found of ${part.total} written`,
  },
  simple: {
    button: "Are the rules worth it?",
    text: "Both things in one number (F1), next to simple rules: looking for the names " +
      "of the lists and the first number with a unit.",
  },
};

const RANKINGS = {
  registrations: {
    button: "Registrations",
    text: "The ingredients in most registrations of the CUM, in any status: also the " +
      "expired ones. It says how often the register has them, not how much they sell. A " +
      "registration that writes its name in two ways counts twice, so a few numbers are " +
      "a little high.",
    column: "Registrations",
  },
  brands: {
    button: "Brand names",
    text: "The ingredients with most different brand names. Vitamins are high because " +
      "many products mix them.",
    column: "Brand names",
  },
  texts: {
    button: "Ways to write it",
    text: "The ingredients that the CUM writes in most ways: another salt, the amount " +
      "in the name, an abbreviation or a typing mistake. Joining them is what the list " +
      "is for.",
    column: "Ways to write it",
  },
};

const COMPLETE = {
  texts: {
    name: "Texts of the CUM that lead to an ingredient",
    reasons: {
      groups: "The text names several substances together",
      not_active: "What it names is not an active ingredient",
      unclear: "It is not clear what it names",
      contradiction: "It names two substances that do not agree",
    },
  },
  brands: {
    name: "Brand names that say what the product has",
    reasons: {
      ambiguous: "The same brand has products with different ingredients",
      incomplete: "One of its ingredients could not be named",
    },
  },
  atc: {
    name: "Ingredients with an ATC code",
    reasons: {
      only_combined: "It is only in combinations, and their code is not its own",
      no_code: "Its products declare no code",
    },
    note: "The codes are the ones that the CUM declares. Some have a warning because " +
      "they may be of another substance.",
  },
  unii: {
    name: "Ingredients with a UNII, the code of the FDA",
    reasons: {
      not_found: "No code was found: most are extracts, vaccines or long names",
      several: "The name fits more than one code",
      not_confirmed: "A similar name has a code, but nothing confirms it",
      other_substance: "The code found is of another substance",
      not_looked_up: "Nobody has looked it up yet",
    },
  },
};

function element(tag, className, ...content) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  node.append(...content);
  return node;
}

function spanish(text, tag = "span", className = "") {
  const node = element(tag, className, text);
  node.lang = "es";
  return node;
}

const number = (count) => count.toLocaleString("en-US");
const percent = (value) => `${Math.round(100 * value)}%`;

function share(count, whole) {
  const part = count / whole;
  return part > 0 && part < 0.01 ? "under 1%" : percent(part);
}

function outside(path, text) {
  const node = element("a", "", text);
  node.href = REPOSITORY + path;
  return node;
}

// One bar: its name, its length out of `most` and its count. It is a button when it
// does something.
function bar({ name, meaning, count, shown, action, strong = true }, most) {
  const node = element(action ? "button" : "div", strong ? "bar" : "bar quiet");
  if (action) {
    node.type = "button";
    node.addEventListener("click", () => action(node));
  }
  const label = element("span", "bar-name", name);
  if (meaning) {
    label.append(" ", element("span", "meaning", meaning));
  }
  const track = element("span", "track", element("span", "fill"));
  track.firstChild.style.width = `${(100 * count) / most}%`;
  node.append(label, element("span", "bar-count", shown ?? number(count)), track);
  node.dataset.count = count;
  return element("li", "", node);
}

function bars(items, most = Math.max(...items.map((item) => item.count))) {
  return element("ul", "bars", ...items.map((item) => bar(item, most)));
}

function table(caption, heads, rows) {
  const cells = (tag, row) => element("tr", "", ...row.map((cell, index) => {
    const figure = typeof rows[0]?.[index] === "number";
    const node = element(tag, figure ? "figure" : "",
      typeof cell === "number" ? number(cell) : cell);
    if (tag === "th") {
      node.scope = "col";
    }
    return node;
  }));
  const body = element("table", "",
    element("caption", "sr-only", caption),
    element("thead", "", cells("th", heads)),
    element("tbody", "", ...rows.map((row) => cells("td", row))));
  return element("details", "as-table",
    element("summary", "button small arrow", "See as a table",
      element("span", "sr-only", `: ${caption}`)),
    element("div", "scroll", body));
}

function chart(name, title, ...content) {
  const node = element("section", `chart ${name}`, element("h3", "", title), ...content);
  node.dataset.chart = name;
  return node;
}

// Buttons of which one is always pressed. `choose` runs with its key.
function choices(label, options, choose) {
  const row = element("div", "row choices");
  row.setAttribute("role", "group");
  row.setAttribute("aria-label", label);
  const buttons = Object.entries(options).map(([key, { button }]) => {
    const node = element("button", "button small", button);
    node.type = "button";
    node.dataset.key = key;
    node.addEventListener("click", () => press(key));
    return node;
  });
  function press(key) {
    for (const each of buttons) {
      each.setAttribute("aria-pressed", String(each.dataset.key === key));
    }
    choose(key);
  }
  row.append(...buttons);
  return { row, press };
}

function tiles({ lists }) {
  const tile = (count, name, note) => element("div", "tile",
    element("dt", "", name), element("dd", "tile-count", number(count)),
    element("dd", "note", note));
  return element("dl", "tiles",
    tile(lists.ingredients, "Active ingredients", "each one with a single name"),
    tile(lists.texts, "Ways to write them", "texts of the CUM that the list knows"),
    tile(lists.brands, "Brand names", "read from the names of the products"),
    tile(lists.forms, "Dosage forms",
      `${number(lists.forms_invima)} that INVIMA writes, the FDA's and the drops`));
}

// Accuracy: a dot for each field, with the interval as a line behind it.
function accuracy({ accuracy: rows, described }) {
  const text = element("p", "said");
  const key = element("p", "key");
  const plot = element("div", "dots");

  function dot(value, className) {
    const node = element("span", `dot ${className}`);
    node.style.left = `${100 * value}%`;
    return node;
  }

  function line(row, view) {
    const scale = element("span", "scale");
    const values = element("span", "values");
    let said;
    if (view === "simple") {
      const between = element("span", "between");
      between.style.left = `${100 * Math.min(row.f1, row.simple_f1)}%`;
      between.style.width = `${100 * Math.abs(row.f1 - row.simple_f1)}%`;
      scale.append(between, dot(row.simple_f1, "other"), dot(row.f1, "mine"));
      values.append(element("strong", "", row.f1.toFixed(2)),
        ` against ${row.simple_f1.toFixed(2)}`);
      said = "";
    } else {
      const part = row[view];
      const interval = element("span", "interval");
      interval.style.left = `${100 * part.low}%`;
      interval.style.width = `${100 * (part.high - part.low)}%`;
      scale.append(interval, dot(part.value, "mine"));
      values.append(element("strong", "", percent(part.value)),
        ` (${percent(part.low)} to ${percent(part.high)})`);
      said = VIEWS[view].said(part);
    }
    return element("li", "dot-row", element("span", "bar-name", FIELDS[row.field],
      ...(said ? [" ", element("span", "meaning", said)] : [])), values, scale);
  }

  function draw(view) {
    text.textContent = VIEWS[view].text;
    key.replaceChildren(...(view === "simple"
      ? [element("span", "dot mine"), "The normalizer", element("span", "dot other"),
        "Simple rules"]
      : [element("span", "dot mine"), "What was measured",
        element("span", "interval"), "Where the real value may be (95% interval)"]));
    plot.replaceChildren(...Object.entries(GROUPS).map(([group, name]) =>
      element("div", "",
        element("h4", "", `${name} `, element("span", "meaning",
          `${number(described[group])} descriptions`)),
        element("ul", "bars",
          ...rows.filter((row) => row.group === group).map((row) => line(row, view))),
        element("div", "axis", ...[0, 25, 50, 75, 100].map((at) => {
          const tick = element("span", "",
            view === "simple" ? String(at / 100) : `${at}%`);
          tick.style.left = `${at}%`;
          return tick;
        })))));
  }

  const { row, press } = choices("What to look at", VIEWS, draw);
  press("precision");
  const say = (part) =>
    `${percent(part.value)} (${percent(part.low)} to ${percent(part.high)})`;
  return chart("accuracy", "How well does it read?", row, text, key, plot,
    element("p", "note",
      "It was measured once, with registrations kept apart from its lists. A language " +
      "model that helped to write the rules made the answers, and no person has reviewed " +
      "them one by one, so it may look better than it is. ",
      outside("docs/evaluation.md", "How it was measured")),
    table("how well it reads each field",
      ["Descriptions", "Field", "Right", "Found", "F1", "F1 of simple rules"],
      rows.map((each) => [GROUPS[each.group], FIELDS[each.field], say(each.precision),
        say(each.recall), each.f1.toFixed(2), each.simple_f1.toFixed(2)])));
}

function found({ found: how, described: { product: whole } }) {
  const items = [
    ["written", "The name says it", "loratadina 10 mg tabletas"],
    ["brand", "Only through the brand", "Norvas 10 mg"],
    ["none", "Not found", "a brand that is not in the list"],
  ];
  return chart("found", "Does it find what a product has?",
    element("p", "said",
      `In ${number(whole)} names of products that its lists had never seen, ` +
      `${percent(how.none / whole)} got no ingredient: most names say only a brand, and ` +
      "a new brand is not in the list."),
    bars(items.map(([key, name, example]) => ({
      name, meaning: `such as ${example}`, count: how[key], strong: key !== "none",
      shown: `${number(how[key])} (${percent(how[key] / whole)})`,
    })), whole),
    element("p", "note",
      `When it gives an ingredient, the CUM has it too in ${percent(how.right.value)} of ` +
      "the cases. With the products already in its lists, it finds more."),
    table("names of products by how the ingredient was found",
      ["The ingredient", "Names", "Share"],
      items.map(([key, name]) => [name, how[key], percent(how[key] / whole)])));
}

function ingredients({ rankings, ingredients: all }) {
  const text = element("p", "said");
  const list = element("div");
  const detail = element("div", "detail");
  detail.setAttribute("role", "status");
  const holder = element("div");

  // A link that reads the text above.
  const example = (words) => {
    const node = spanish(words, "a", "try");
    node.href = `?q=${encodeURIComponent(words)}`;
    return element("li", "", node);
  };
  const examples = (title, words) => (words.length
    ? [element("h5", "", title), element("ul", "tries", ...words.map(example))] : []);

  const substance = (unii) => {
    const node = element("a", "", element("code", "", unii));
    node.href = FDA_SUBSTANCE + unii;
    return node;
  };

  function choose(id, node) {
    for (const each of list.querySelectorAll("button")) {
      each.setAttribute("aria-pressed", String(each === node));
    }
    const one = all[id];
    const fact = (name, value) => [element("dt", "", name), element("dd", "", value)];
    const codes = one.atc.slice(0, 3).join(", ") + (one.atc.length > 3 ? "…" : "");
    detail.replaceChildren(
      spanish(one.name, "h4"),
      element("dl", "",
        ...fact("Registrations", number(one.registrations)),
        ...fact("Brand names", `${number(one.brands)}, ` +
          `${number(one.brands_alone)} of them with a product of this ingredient alone`),
        ...fact("Ways to write it", number(one.texts)),
        ...fact("UNII", one.unii ? substance(one.unii) : "No code"),
        ...fact("ATC", codes ? element("code", "", codes)
          : "No code that is surely its own")),
      ...examples("How the CUM writes it most", one.examples.texts),
      ...examples("Brands that have only this", one.examples.brands),
      element("p", "note", "Select a text or a brand to read it with the normalizer."),
    );
  }

  function draw(what) {
    text.textContent = RANKINGS[what].text;
    list.replaceChildren(bars(rankings[what].map(({ id, count }) => ({
      name: spanish(all[id].name),
      count,
      action: (node) => {
        choose(id, node);
        // On a narrow screen the detail is below the list.
        detail.scrollIntoView?.({ block: "nearest" });
      },
    }))));
    choose(rankings[what][0].id, list.querySelector("button"));
    const open = holder.querySelector("details")?.open ?? false;
    holder.replaceChildren(table(`ingredients by ${RANKINGS[what].column.toLowerCase()}`,
      ["Ingredient", "Registrations", "Brand names", "Ways to write it", "UNII"],
      rankings[what].map(({ id }) => {
        const one = all[id];
        return [spanish(one.name), one.registrations, one.brands, one.texts, one.unii];
      })));
    holder.querySelector("details").open = open;
  }

  const { row, press } = choices("Order the ingredients by", RANKINGS, draw);
  press("registrations");
  return chart("ingredients", "Which active ingredients stand out?", row, text,
    element("div", "pair", list, detail),
    element("p", "note", "The first ten of each list. A product with several ingredients " +
      "counts in all of them. ",
      outside("src/colombia_medicines_normalizer/data/ingredients/ingredients.csv",
        "The whole list")),
    holder);
}

function dosageForms({ forms, forms_without: without }) {
  const whole = forms.reduce((sum, { count }) => sum + count, 0);
  const top = forms.slice(0, LISTED);
  const rest = forms.slice(LISTED).reduce((sum, { count }) => sum + count, 0);
  return chart("forms", "Which dosage forms are most common?",
    element("p", "said", "Registrations of the CUM by dosage form, in any status. Next to " +
      "each one, the FDA's term for it or a wider one."),
    bars(top.map(({ name, fda, count }) => ({
      name: spanish(name), meaning: fda.toLowerCase(), count,
    }))),
    element("p", "note", `The other ${number(forms.length - LISTED)} forms, with ` +
      `${number(rest)} registrations, are in the table. ` +
      `${number(without.several + without.empty)} registrations name several forms or ` +
      "none. No person has reviewed the FDA's terms yet."),
    table("registrations by dosage form",
      ["Form", "FDA term", "Registrations", "Share"],
      forms.map(({ name, fda, exact, count }) =>
        [spanish(name), fda + (fda && !exact ? " (not the same)" : ""), count,
          share(count, whole)])));
}

// How much of each list has an answer. Each one opens to say why the rest has none.
function complete({ complete: lists }) {
  return chart("complete", "What is still missing?",
    element("p", "said", "How much of each list has an answer. Open one to see why the " +
      "rest does not."),
    ...lists.map(({ list, count, total, reasons, rows }) => {
      const { name, reasons: words, note } = COMPLETE[list];
      const track = element("span", "track", element("span", "fill"));
      track.firstChild.style.width = `${(100 * count) / total}%`;
      return element("details", "part",
        element("summary", "arrow",
          element("span", "bar-name", name),
          element("span", "bar-count", percent(count / total)), track),
        element("p", "", `${number(count)} of ${number(total)}.`,
          ...(rows ? [` They are ${percent(rows)} of the rows of the CUM's composition: ` +
            "the ones without an answer are little used."] : [])),
        element("ul", "reasons", ...reasons.map((each) => element("li", "",
          element("span", "", words[each.reason] ?? each.reason),
          element("span", "bar-count", number(each.count))))),
        ...(note ? [element("p", "note", note)] : []));
    }));
}

// Draws the numbers in `root`, which stays empty when they cannot be read: the page
// reads descriptions without them.
export async function draw(root) {
  let data;
  try {
    const response = await fetch("overview.json");
    if (!response.ok) {
      return;
    }
    data = await response.json();
  } catch {
    return;
  }
  const source = element("a", "", "These numbers as data");
  source.href = "overview.json";
  root.replaceChildren(
    element("h2", "", "The normalizer in numbers"),
    element("p", "note", "Counted from its lists and its measure. The lists " +
      `come from the snapshot of ${data.snapshot} of the CUM, the register of medicines ` +
      "that INVIMA publishes on datos.gov.co."),
    tiles(data),
    element("div", "charts", accuracy(data), found(data), complete(data),
      ingredients(data), dosageForms(data)),
    element("p", "note", source),
  );
}
