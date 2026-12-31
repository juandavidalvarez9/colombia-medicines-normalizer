# Colombian medicines normalizer

[![CI](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml)
[![Test page](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/demo.yml/badge.svg)](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/demo.yml)

Turn the description of a medicine registered in Colombia into its active
ingredients, strengths and dosage form, each one with the words it was read from.

**[Try it in your browser](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/)**,
with nothing to install.

## Problem

The same medicine is written in many ways, even inside the CUM, the register
of medicines of INVIMA: 21,047 different texts for active ingredients, 194
for units and 111 for dosage forms. Prices and purchases cannot be compared,
and sources cannot be joined, until each description is reduced to its
active ingredient, strength and dosage form.

It is for analysts who join prices or purchases with the
CUM, and developers of health software.

## Use it

You need only [uv](https://docs.astral.sh/uv/getting-started/installation/), which also
gets Python if it is missing. Then this one command reads descriptions:

```console
uvx --from git+https://github.com/juandavidalvarez9/colombia-medicines-normalizer colnorm normalize "ACETAMINOFEN 500 MG + CAFEINA 65 MG TABLETAS RECUBIERTAS" "NORVAS 10 MG" "ACTRON 400 MG CAPSULAS"
```

It prints:

```text
ACETAMINOFEN 500 MG + CAFEINA 65 MG TABLETAS RECUBIERTAS
  Paracetamol: 500 mg
  Cafeína: 65 mg
  Form: Tableta recubierta
NORVAS 10 MG
  Amlodipino (through the brand NORVAS): 10 mg
  No form: not_written
ACTRON 400 MG CAPSULAS
  (no ingredient): 400 mg
  Form: Cápsula
  No ingredient: ambiguous_brand
```

**This version is not on PyPI yet**, so the command takes it from this repository and
also needs [git](https://git-scm.com/).

It uses rules and lists, not a trained model, and it does not guess. What the text
does not say, or can be read in two ways, stays empty with the reason: ACTRON is
ibuprofen in some registrations and acetaminophen in others. An ingredient that the
text names is marked apart from one that only its brand says.

**A whole file**: `colnorm normalize --input purchases.csv --column description --output
read.csv` reads a column of a CSV file in UTF-8 and writes one row for each ingredient or
amount.

**In Python**, with the package installed:

```python
from colombia_medicines_normalizer import normalize

read = normalize("NORVAS 10 MG TABLETAS")
read.components[0].name  # "Amlodipino"
read.components[0].found  # "brand": only the brand says it
read.components[0].amount  # "10"
read.components[0].unit  # "mg", a code of UCUM
read.form_name  # "Tableta"
read.missing  # {}: nothing is missing
```

**From another program**, with the [API](#api).

The answer has the `id` of each ingredient and form in the lists of the package. Their
UNII, ATC codes and FDA terms are in [those lists](#data), and not in the answer.

## How good it is

Measured once against 300 descriptions that stayed closed while the rules were
written. Between parentheses, the interval of 95%:

| | Precision | Recall |
| --- | --- | --- |
| **200 names of products** | | |
| Substance, when the name says it | 0.99 (0.93 to 1.00) | 0.91 (0.83 to 0.95) |
| Strength with its unit | 0.93 (0.88 to 0.96) | 0.94 (0.88 to 0.97) |
| Dosage form | 0.97 (0.93 to 0.99) | 0.96 (0.92 to 0.98) |
| **100 texts of raw materials** | | |
| Substance | 0.92 (0.85 to 0.96) | 0.89 (0.82 to 0.94) |
| Strength with its unit | 0.98 (0.92 to 0.99) | 0.91 (0.83 to 0.95) |

The three fields are right in 92% of the names, and the two of a raw material in 87%.
An empty field is right when the text does not say it.

There are four goals for the names of products, written before measuring. Three are
reached and one is not:

| | Goal | This version | |
| --- | --- | --- | --- |
| Substance, precision | 0.90 | 0.988 | reached |
| Strength, precision | 0.95 | 0.932 | **not reached** |
| Dosage form, precision | 0.95 | 0.970 | reached |
| Names that get an ingredient, with the whole lists | 90% | 91% | reached |

- **The labels were made by a language model that also helped to write the
  normalizer**, and no person has reviewed them one by one. So the numbers may look
  better than they are.
- **Only 78 of the 200 names say their substance.** Most of the others have a brand. With
  brands of registrations never seen, 31% of the names get no ingredient. The normalizer
  gives 56% of the ingredients that the CUM registers, and 93% of what it gives is right.
- **The numbers leave out of the lists what only the registrations held out have**, except
  the last goal. With the whole lists that 56% would be 88%, but the lists were made with
  those same products.
- The errors have been looked at and not corrected. The next version needs other
  descriptions to be measured in the same way.

Next to simpler ways to do it, with precision and recall in one number (F1):

| | Substance | Strength | Form | Everything right |
| --- | --- | --- | --- | --- |
| **200 names of products** | | | | |
| This normalizer | 0.95 | 0.94 | 0.97 | 0.93 |
| Simple rules: a name of the lists and the first number with a unit | 0.86 | 0.78 | 0.89 | 0.72 |
| Copying the CUM's fields of the most similar name | 0.46 | 0.23 | 0.43 | 0.06 |
| Copying the ones of the same name, if there is one | 0.28 | 0.15 | 0.11 | 0.12 |
| **100 texts of raw materials** | | | | |
| This normalizer | 0.91 | 0.94 | | 0.87 |
| Simple rules | 0.82 | 0.51 | | 0.42 |
| Copying the most similar text | 0.86 | 0.08 | | 0.04 |

[How it is measured](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/evaluation.md)
was written before the rules, and has the errors, the first set of 300 and a comparison of
6,718 names with the CUM. `uv run colnorm evaluate` gives these numbers again.

### Outside the CUM

The normalizer was also measured once with **two lists of INVIMA** that no list of this
package was made from. They have the substance, the strength and the form in separate
columns, so the label is INVIMA's, and the text is the three put together:

| | Unavailable vital medicines (348) | Without a prescription (1,001) |
| --- | --- | --- |
| Substance, precision and recall | 0.95 and 0.81 | 0.96 and 0.93 |
| Strength with its unit, precision and recall | 0.75 and 0.89 | 0.81 and 0.80 |
| Dosage form, precision and recall | 0.99 and 0.99 | 0.97 and 0.97 |
| The three right, in the rows that are clear | 0.59 (0.53 to 0.64) | 0.84 (0.81 to 0.86) |
| The same with simple rules | 0.20 | 0.28 |

- **The strengths are what fails most.** INVIMA writes "10 mg/1U" for 10 mg in each unit,
  and the normalizer read the "1U" as another amount. **It was corrected after this
  measure**, and the table has the numbers from before. In 228 texts of INVIMA that nobody
  had read, the precision of the strengths goes from 0.87 to 0.92, and 13 of the 14 with a
  clear strength and "/1U" are right, when none was. The vital medicines go from 0.75 to
  0.88, but the correction was made looking at them.
- **39 of the 381 vital substances are not in the package**, which only knows what is
  registered in Colombia.
- **It is not a test of real descriptions**, which are seldom this tidy.

And **how much of what is sold it covers**, with the units that the laboratories reported
to SISMED from June 2018 to May 2019, which are 633 million:

| The CUM has an ingredient, a strength and a form normalized | Units | Interval of 95% |
| --- | --- | --- |
| With the columns of the CUM | 99.5% | 98.9% to 99.9% |
| With the name of the product alone | 34.8% | 29.8% to 40.1% |
| With the name alone and simple rules | 23.5% | 19.6% to 27.9% |

The first number says that the lists cover the market. The second one, that most names do
not say the three data: the form is missing in 41.5% of the units and the strength in 36.0%.

[How it was measured](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/external-validation.md)
was written before the results, and has the interval of every field and why the rows of
INVIMA are not in this repository. `uv run colnorm external` adds the counts up again.

## In the browser

The [page](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/) runs this
package in the browser, with [Pyodide](https://pyodide.org/), so it gives the same as
`colnorm normalize`. What a person writes is read on their computer and is not sent
anywhere, unless they open a search in the catalog from it. Under the box, cards and charts
say what the lists have, how well it reads and what is still missing.

The first visit downloads about 7 MB, and most of it is Python for the browser: 6.4 of the
7.4 MB measured. The browser can keep them for the next visits.

To build it and open it on this computer:

```text
uv run colnorm demo
uv run python -m http.server --directory out/site
```

[Why it is made like this](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/decisions/0003-test-page.md).

## API

For other programs, `colnorm serve` starts an API on this computer:

```text
uv run colnorm serve
```

`POST /normalize` takes a list of descriptions, up to 1,000:

```json
{"descriptions": ["ACTRON 400 MG CAPSULAS"]}
```

It gives one result for each description, in the same order, with the same as
`colnorm normalize`. What could not be read is said too: here the amount has no ingredient,
and `missing` says why.

```json
{
  "results": [
    {
      "text": "ACTRON 400 MG CAPSULAS",
      "components": [
        {
          "ingredient": "",
          "name": "",
          "found": "",
          "ingredient_text": "",
          "amount": "400",
          "unit": "mg",
          "per_amount": "",
          "per_unit": "",
          "reference_amount": "",
          "reference_unit": "",
          "strength_text": "400 MG"
        }
      ],
      "form": "capsula",
      "form_name": "Cápsula",
      "form_text": "CAPSULAS",
      "brand": "ACTRON",
      "missing": {"ingredient": "ambiguous_brand"}
    }
  ]
}
```

While it runs, <http://127.0.0.1:8000> leads to `/docs`, which explains each field and sends
requests from the browser, and `/openapi.json` has the same for a program, in OpenAPI.
`GET /health` says that it is ready, with the version and the date of the CUM.

It also runs in Docker:

```text
docker build --tag colnorm .
docker run --rm --publish 127.0.0.1:8000:8000 colnorm
```

The library and the command do not need its packages, which are in the extra `[api]`. The
API has no accounts and no limit of requests, so do not open it to the internet as it is.
[Why it is made like this](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/decisions/0004-api.md).

## Data

The package carries its lists as CSV files, in
[`data`](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/tree/main/src/colombia_medicines_normalizer/data).
The [data card](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/data-card.md)
has every file and column, how each list was made, the samples that say how good it is and
its terms of use.

| List | What it has | What a person has reviewed |
| --- | --- | --- |
| Ingredients | 3,505 ingredients, and the one that each of 20,714 of the CUM's 21,047 texts leads to. The other 333 say why they lead to none | 498 names, which cover 84% of the rows of the composition, and 398 texts |
| UNII, the FDA's code of a substance | 2,102 of the ingredients. They cover 95.2% of the rows of the composition. The rest say why they have none | 86 codes. 99 of 100 drawn at random were right |
| ATC codes, as the CUM declares them | 2,186 of the ingredients. 680 of the 2,750 pairs have a warning, because nothing confirms them | None |
| Brands | 15,068, each with the ingredients it is registered with. 831 have products with different ingredients, and say so | 199 of 16,090 rows |
| Dosage forms | 235, with the sources that list each one, its code in INVIMA's Circular 420 and its relation to the FDA's terms | The form that 172 of the 175 texts of INVIMA lead to. No code and no relation |
| Units | The CUM's 194 units: 171 lead to one of 78 codes of [UCUM](https://ucum.org/), and 23 say why they do not | None |
| Labelled descriptions | Two sets of 300, with a written [guide](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/labelling-guide.md) | None one by one |

- **A name is not always the international one (INN).** 81 are spelled as in ChEMBL, and
  the rest are the ones that the CUM uses. The list has no INN in English.
- **A brand is not enough to know what a medicine has.** GABAPENTAX is thiopental, not
  gabapentin, and CLOTRICAP is itraconazole, not clotrimazole.
- **The same ingredient does not mean that two medicines can replace each other.**

**Every week, a workflow looks for something new in the sources**: a dosage form, a unit or an
active ingredient that the CUM did not have, or a change in the FDA's terms or in Circular 420.
It tells it once, in an [issue](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/issues)
of this repository, and changes no list: a person has to look at it first. `uv run colnorm
news` says the same on any computer. [Why it is made like
this](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/decisions/0006-weekly-look.md).

## How it is made

Each step is a command. The lists are files of the repository, so to read a description
none of them has to run again:

| Command | What it does |
| --- | --- |
| `colnorm sources` | Downloads the forms, units, ingredients, products and codes of INVIMA, the FDA and the [catalog](https://github.com/juandavidalvarez9/colombia-medicines-catalog), with the SHA-256 of each download |
| `colnorm news` | Says what the sources have today that the lists do not |
| `colnorm ingredients` | Leads each text of the CUM to an ingredient, with rules and the exceptions written by hand |
| `colnorm brands` | Reads the brand in the name of each product |
| `colnorm atc` | Joins each ingredient with the ATC codes that its products declare |
| `colnorm normalize` | Reads descriptions |
| `colnorm serve` | Starts the API |
| `colnorm labelling` | Draws the descriptions that measure it |
| `colnorm evaluate`, `mixtures`, `external` | Measure it |
| `colnorm demo` | Builds the page |

## Quick start

To work on the project, clone it and run:

```console
uv sync
uv run poe check
uv run colnorm --version
```

The last command prints:

```text
colnorm 1.0.0rc1
```

## How it is tested

- `uv run poe check` runs the format check, the linter, the type checker and the tests, and
  fails if branch coverage is under 90%. CI runs it on Ubuntu and Windows with Python 3.12,
  3.13 and 3.14.
- The "Read with one command" workflow runs the command of [Use it](#use-it) as a stranger
  would, on Linux, macOS and Windows, in an empty folder and with the package built from each
  change, and compares what it prints with this page. When a version is published, the
  "Publish to PyPI" workflow runs it again with the package from PyPI.
- `uv run poe test-browser` opens the page in headless Chrome and compares it with the
  command. It needs Google Chrome. The page is published only when it passes.
- `uv run poe test-image` builds the Docker image, runs it and compares what the API answers
  with the package. It needs Docker.
- `uv run colnorm sources --check` downloads the sources and fails if a list is not what they
  say today, counts included. The "Sources" workflow runs it on the pull requests that change
  the lists or how the sources are read.
- The numbers of this page are checked against what the code gives.

[What a version promises and how it is published](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/decisions/0005-versions.md).

## Limits

- It reads the names of products and the texts of raw materials as the CUM writes them.
  Outside the CUM it has only been measured with tidy lists of INVIMA, where it does worse, and
  not with real descriptions, such as a purchase.
- It does not know the medicines that are not registered in Colombia.
- A brand that is not in the list, or that has several compositions, gives no ingredient.
  With several ingredients known only through the brand, it does not say which strength
  is whose.
- Its strengths are under the goal. When it does not recognize a misspelled or new
  substance, it does not say whose the amount is. In a mixture without signs between
  its substances, it can still give that amount to another one. It can take what the pack
  holds, as in POR 10 ML, for what the amount comes in, and a number of a name, such as
  BRAND 2000, for a strength.
- In a raw material, words that are not of the name can stay in it, and an amount without
  a unit can be missed.
- About one in seven texts that the rules had not seen led to a wrong or untidy ingredient:
  glued words, misspellings, vaccines and words about the quality.
- It does not convert units.
- The codes are not a classification made here, and most have not been reviewed by a person.
  An ATC code without a warning belongs to the ingredient, but it may not be the one for the
  route or the use of a product. The UNII is the one of the base, not of the salt.
- The sources are kept as published, errors included. The weekly look says that there is
  something new, but the lists do not have it until a person adds it. GitHub can start it up to
  a day late, and stops it when nothing happens in this repository for 60 days.
- This is not official INVIMA information and not medical advice. Do not use it to choose,
  change or replace a medicine.

The [data card](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/docs/data-card.md#known-problems)
has the known problems of each list.

## License

The code is under the [MIT license](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/LICENSE), and the lists under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), like the CUM they come from:
if you publish data made from them, give the same credit and use the same license.
[Who to credit and the terms of each source](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/blob/main/LICENSE-DATA.md).
