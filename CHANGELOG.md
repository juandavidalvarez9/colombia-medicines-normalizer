# Changelog

All notable changes to this project are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Project started from the data product template.
- `colnorm sources` downloads the dosage forms of INVIMA's Circular 420 of
  2006, the FDA's dosage form terms and the forms written in the CUM, and
  writes one list per source with where each came from. With `--check`, it
  says which lists differ from the sources today. The "Sources"
  workflow runs the check on GitHub's servers.
- One list of 235 dosage forms joined from the four sources, with the sources
  that list each form, its code in Circular 420 and its relation to the FDA's
  terms. Every text of the CUM and of the circular leads to a form, and every
  FDA term matches one form exactly. The form that 172 of the 175 texts lead
  to is reviewed; the relations to the FDA and the codes are not.
- `colnorm sources` also writes two lists of units: the UCUM codes the FDA
  accepts, from the same NCI file, and the 194 units written in the CUM.
- A list of units: each of the 194 units of the CUM leads to one of 78 UCUM
  codes, or is flagged as not a unit or unclear, with the source of each
  code: the FDA's list or UCUM alone. No row is reviewed yet.
- `colnorm sources` also writes the 21,047 texts of the CUM that name an active
  ingredient, with the registrations held out to measure the rules.
- A list of 3,729 active ingredients. `colnorm ingredients` makes it with rules
  that split each text into ingredient, salt, reference and stated amounts, and
  with a file of exceptions written by hand. A text that is not one ingredient is
  flagged instead. 498 names of the most used ingredients and what 398 texts
  lead to are reviewed; the rest is not.
- `colnorm sources` also writes the names of the products of the CUM, each with
  its ingredients and the registrations held out to measure the rules.
- A list of 15,068 brands, each with its active ingredients. `colnorm brands`
  makes it with rules that read the brand in the name of each product, and with
  a file of exceptions written by hand. A brand with products of different
  ingredients is flagged `ambiguous`. 199 rows are reviewed.
- The names of one substance are joined: 224 of the 3,729 names say in the new
  column `same_as` which of the 3,505 ingredients they are. `synonyms.csv` has the
  evidence of each. The ids do not change. The pairs are not reviewed.
- `names.csv` has the names to show for 126 ingredients. 81 are in ChEMBL with
  that spelling, such as "Tiamazol" for metimazol; the other 45 are the CUM's, not
  confirmed as the INN.
- `ingredient_codes.csv` has the FDA's UNII of 2,102 of the 3,505 ingredients, the
  substance that the FDA relates each to and what the code rests on. The other
  1,403 say why they have none. 86 codes are reviewed.

- `colnorm sources` also writes the ATC codes that the products of the CUM declare,
  with their ingredients and which of them the CUM's own name for the code names.
- `ingredient_atc.csv` has the 2,750 pairs of ingredient and ATC code that the CUM
  declares for products with one ingredient. `colnorm atc` makes it. 680 pairs have
  a warning because nothing confirms that the code is the ingredient's, and 140 have
  a code that the ATC has retired. `atc_checks.csv` has the evidence of the 196 pairs
  looked up by hand. No row is reviewed.
- 300 descriptions with labels, to measure the normalizer: 200 names of products and 100
  texts of the composition, drawn from the registrations held out. A language model made
  the labels in two separate readings, with a written guide, and they were checked against
  the CUM. No person has reviewed them one by one. `label_evidence.csv` has where each
  datum comes from, and `colnorm labelling` draws the descriptions again.
- `colnorm normalize` reads the description of a medicine and gives its active
  ingredients, strengths and dosage form, from a text or from a column of a CSV
  file. Each ingredient says whether the text names it or only its brand does, and
  each datum that is missing says why. It uses rules and the lists, and guesses
  nothing.
- `colnorm evaluate` measures it against 300 labelled descriptions, next to three
  simpler methods. `docs/evaluation.md` says how, written before the rules, and has the
  result of the first set: precision of 0.94 for the substances that a name says, 0.96 for
  the strengths and 0.99 for the forms, and of 0.86 for the substances of the raw materials.
- A [test page](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/) that
  runs the normalizer in the browser with Pyodide, so what a person writes stays on
  their computer. It shows its limits and the reason of each datum that is missing.
  `colnorm demo` builds it, and the "Test page" workflow compares it with the command in
  headless Chrome before it publishes it.
- The test page has cards and charts: what the lists have, how well it reads next to simple
  rules, what is still missing and why, and the ingredients and dosage forms that the
  register has most. A text or a brand of the charts is read by the normalizer when it is
  selected. `colnorm demo` counts them from the files of the package.

- A second set of 300 labelled descriptions, that nobody had read when the rules changed, and
  goals for the names of products. Measured once: precision of 0.99 for the substances, 0.93
  for the strengths and 0.97 for the forms, and an ingredient in 91% of the names with the
  whole lists. The goal of the strengths, 0.95, is not reached. `colnorm evaluate --set`
  chooses the set.
- The drops are five forms of the list, "Gotas" and four with their route. They do not say if
  they are a solution or a suspension.
- `docs/external-validation.md` and `colnorm external`: the normalizer against two lists of INVIMA that no list of
  the package comes from, and how much of what is sold it covers. It reads everything right in 59% of the
  unavailable vital medicines and in 84% of the ones without a prescription. 99.5% of the units that SISMED has as sold are of a
  CUM whose columns lead to an ingredient, a strength and a form, and 34.8% with the name alone. No rule changes.
- `each_unit.csv`: the strengths of two lists of INVIMA before and after the correction of "/1U", which `colnorm external` adds up.
- What a version keeps: `normalize`, `Normalized` and `Component` can be imported from the package itself, and
  `docs/decisions/0005-versions.md` says what can change and how a version is published.
- The README has one command to read a description with nothing downloaded before. `scripts/readme_command.py` runs it as a
  stranger would and compares what it prints, and the "Read with one command" workflow does it on Linux, macOS and Windows.
- The "Publish to PyPI" workflow publishes the package when a release named `v<version>` is published on GitHub. It stops
  when the version of the code is another one or a candidate, such as `1.0.0rc1`.
- `LICENSE-DATA.md`, inside the package too: the lists are CC BY-SA 4.0 and not MIT, and it says who to credit.
- `colnorm news` says which dosage forms, units and active ingredients of the CUM are new, and what changed in the terms
  of the FDA and in Circular 420. The "Sources" workflow runs it every week and tells it once, in an issue. A source that
  cannot be read goes in another issue, because it is not a change. No list is changed.
- An API, for other programs. `colnorm serve` starts it, and `POST /normalize` takes up to 1,000 descriptions and gives
  the same as the library and the command, with what could not be read and why. Its OpenAPI documentation is made from
  the code, and `/` leads to it. Its packages are in the extra `[api]`, so the rest does not need them. A `Dockerfile` builds an image of it,
  and the "Image" workflow builds it, runs it and compares it with the package.

### Changed

- The rules read more misspelled and English names, brands glued to their form, kits,
  irrigations and infusions. In a raw material with two names, they give the one that the
  medicine is known by. On the second set the version before gets almost the same.
- "Alcohol antiséptico" is another name of etanol, so 224 names are joined and there are 3,505
  ingredients.
- The page is not a test version any more. It says "Not published yet" while its version is a candidate, each UNII is a link to
  its page of the FDA, and a test in Chrome checks what the first visit downloads: 7.4 MB.
- The README is shorter: what each list has is in the data card. It has the comparison with the simpler methods.
- DuckDB and the catalog are loaded only to read a release of the CUM. The normalizer
  needs only Python, and starts faster.
- The list of brands uses the current name of each ingredient, so 831 brands are
  ambiguous and not 901.
- 60 of the joins come from the ingredients that shared a UNII. Of the 56 codes
  that were in more than one ingredient, 4 still are, and a test lists them.
- The lists of the CUM come from the release of 2026-12-16. The forms and the
  units are the same as in November; their counts are not.

### Fixed

- In a mixture, an amount goes only with its own substance. When the lists did not have one of the substances, its amount
  could go to another one: a wrong datum, and not an empty one. Now an unknown substance takes its place too, and an amount
  that can be of several, as in "AMPICILINA + SULBACTAM 3 G", has no owner. In 207 readings of names held out, with one
  substance taken out of the lists, the ones with a crossed amount go from 57 to 2. `colnorm mixtures` measures it.
- `colnorm normalize` does not load DuckDB. It did, although only the commands that read a release use it.
- "10 mg/1U" is 10 mg, and "1U" is each unit of the product and not another amount. INVIMA writes it so in its list
  of unavailable vital medicines, and no text of the CUM does. In 228 of its texts that nobody had read, the precision
  of the strengths goes from 0.87 to 0.92. "100 U/mL" is still an activity.
- "VITAMINA A ACIDA (TRETINOINA) (ACIDO RETINOICO)" leads to tretinoína and not to vitamina A,
  and "ACETATO DE ALUMINIO HIDRÓXIDO" to the basic aluminium acetate.
- The UNII cover 95.2% of the rows of the composition, not 95.9%: that number left out the
  rows with a text that leads to no ingredient. No code changes.
- "Vitamina B3" had the UNII of nicotinic acid, and its two texts say nicotinamide.
  It has no code now, and says why.

### Removed

- The template's sample pipeline: the CSV contract, the `run` command, its
  sample files and its benchmark.
