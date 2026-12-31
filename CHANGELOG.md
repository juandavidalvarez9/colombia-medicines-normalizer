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
- One list of 230 dosage forms joined from the four sources, with the sources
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
- A list of 3,730 active ingredients. `colnorm ingredients` makes it with rules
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
- The names of one substance are joined: 223 of the 3,730 names say in the new
  column `same_as` which of the 3,507 ingredients they are. `synonyms.csv` has the
  evidence of each. The ids do not change. The pairs are not reviewed.
- `names.csv` has the names to show for 126 ingredients. 81 are in ChEMBL with
  that spelling, such as "Tiamazol" for metimazol; the other 45 are the CUM's, not
  confirmed as the INN.
- `ingredient_codes.csv` has the FDA's UNII of 2,102 of the 3,507 ingredients, the
  substance that the FDA relates each to and what the code rests on. The other
  1,405 say why they have none. 86 codes are reviewed.

- `colnorm sources` also writes the ATC codes that the products of the CUM declare,
  with their ingredients and which of them the CUM's own name for the code names.
- `ingredient_atc.csv` has the 2,753 pairs of ingredient and ATC code that the CUM
  declares for products with one ingredient. `colnorm atc` makes it. 683 pairs have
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
- `colnorm evaluate` measures it against the 300 labelled descriptions, next to three
  simpler methods. `docs/evaluation.md` says how, written before the rules, and has the
  result: precision of 0.94 for the substances that a name says, 0.96 for the strengths
  and 0.99 for the forms, and of 0.86 for the substances of the raw materials.
- A [test page](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/) that
  runs the normalizer in the browser with Pyodide, so what a person writes stays on
  their computer. It shows its limits and the reason of each datum that is missing.
  `colnorm demo` builds it, and the "Test page" workflow compares it with the command in
  headless Chrome before it publishes it.
- The test page has cards and charts: what the lists have, how well it reads next to simple
  rules, what is still missing and why, and the ingredients and dosage forms that the
  register has most. A text or a brand of the charts is read by the normalizer when it is
  selected. `colnorm demo` counts them from the files of the package.

### Changed

- DuckDB and the catalog are loaded only to read a release of the CUM. The normalizer
  needs only Python, and starts faster.
- The list of brands uses the current name of each ingredient, so 831 brands are
  ambiguous and not 901.
- 60 of the 223 joins come from the ingredients that shared a UNII. Of the 56 codes
  that were in more than one ingredient, 4 still are, and a test lists them.
- The lists of the CUM come from the release of 2026-12-16. The forms and the
  units are the same as in November; their counts are not.

### Fixed

- The UNII cover 95.2% of the rows of the composition, not 95.9%: that number left out the
  rows with a text that leads to no ingredient. No code changes.
- "Vitamina B3" had the UNII of nicotinic acid, and its two texts say nicotinamide.
  "Aluminio hidróxido" had the one of aluminium hydroxide, and its text is an aluminium
  acetate. Both have no code now, and say why.

### Removed

- The template's sample pipeline: the CSV contract, the `run` command, its
  sample files and its benchmark.
