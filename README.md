# colombia-medicines-normalizer

[![CI](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml)

Turn descriptions of medicines registered in Colombia into active
ingredients, strengths and dosage forms, each with the source it comes from.

**[Try the test page](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/)**:
write a description and see what the normalizer reads, with nothing to install.

## Problem

The same medicine is written in many ways, even inside the CUM, the register
of medicines of INVIMA: 21,047 different texts for active ingredients, 194
for units and 111 for dosage forms. Prices and purchases cannot be compared,
and sources cannot be joined, until each description is reduced to its
active ingredient, strength and dosage form.

This project is being built. It reads descriptions, and says [how often it is
right](#how-good-it-is). It has no published version yet.

```console
$ uv run colnorm normalize "ACETAMINOFEN 500 MG + CAFEINA 65 MG TABLETAS RECUBIERTAS" "NORVAS 10 MG" "ACTRON 400 MG CAPSULAS"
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

It uses rules and lists, not a trained model, and it does not guess. What the text
does not say, or can be read in two ways, stays empty with the reason: ACTRON is
ibuprofen in some registrations and acetaminophen in others. An ingredient that the
text names is marked apart from one that only its brand says.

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

- **The version before gets almost the same with these descriptions**: it reads
  everything right in 181 of the 200 names, and this one in 185. In the raw materials both
  do it in 87 of 100. This version corrects most of the errors of the first measure, but
  they were cases of those texts.
- **The labels were made by a language model that also helped to write the
  normalizer**, and no person has reviewed them one by one. So the numbers may look
  better than they are.
- **Only 78 of the 200 names say their substance.** Most of the others have a brand. With
  brands of registrations never seen, 31% of the names get no ingredient. The normalizer
  gives 56% of the ingredients that the CUM registers, and 93% of what it gives is right.
- **The numbers leave out of the lists what only the registrations held out have**, except
  the last goal. With the whole lists that 56% would be 88%, but the lists were made with
  those same products.
- **It is not much better at everything.** In the raw materials, copying the substance of
  the most similar text of the CUM gets an F1 of 0.86, and the rules 0.91.
- The errors have been looked at and not corrected. The next version needs other
  descriptions to be measured in the same way.

A first set of 300 measured the version before: 0.94, 0.96 and 0.99 of precision in the
names, and 0.86 and 0.99 in the raw materials. They are other descriptions, so the two sets
of numbers cannot be compared one by one.

[How it is measured](docs/evaluation.md) was written before the rules, and has the
other methods it is compared with, the errors, the first set and a comparison of 6,718
names with the CUM.
`uv run colnorm evaluate` gives these numbers again.

### Outside the CUM

The normalizer was also measured once with **two lists of INVIMA** that no list of this package was made from.
They have the substance, the strength and the form in separate columns, so the label is INVIMA's, and the text is the
three put together:

| | Unavailable vital medicines (348) | Without a prescription (1,001) |
| --- | --- | --- |
| Substance, precision and recall | 0.95 and 0.81 | 0.96 and 0.93 |
| Strength with its unit, precision and recall | 0.75 and 0.89 | 0.81 and 0.80 |
| Dosage form, precision and recall | 0.99 and 0.99 | 0.97 and 0.97 |
| The three right, in the rows that are clear | 0.59 (0.53 to 0.64) | 0.84 (0.81 to 0.86) |
| The same with simple rules | 0.20 | 0.28 |

- **The strengths are what fails most.** INVIMA writes "10 mg/1U" for 10 mg in each unit, and the normalizer
  read the "1U" as another amount. **It was corrected after this measure**, and the table has the numbers from
  before. In 228 texts of INVIMA that nobody had read, the precision of the strengths goes from 0.87 to 0.92, and
  13 of the 14 with a clear strength and "/1U" are right, when none was. The vital medicines go from 0.75 to 0.88,
  but the correction was made looking at them.
- **39 of the 381 vital substances are not in the package**, which only knows what is registered in Colombia.
- **It is not a test of real descriptions**, which are seldom this tidy, and these numbers cannot be compared one by
  one with the ones above: here every row has a substance and a strength.

And **how much of what is sold it covers**, with the units that the laboratories reported to SISMED from June 2018 to
May 2019, which are 633 million:

| The CUM has an ingredient, a strength and a form normalized | Units | Interval of 95% |
| --- | --- | --- |
| With the columns of the CUM | 99.5% | 98.9% to 99.9% |
| With the name of the product alone | 34.8% | 29.8% to 40.1% |
| With the name alone and simple rules | 23.5% | 19.6% to 27.9% |

The first number says that the lists cover the market. The second one, that most names do not say the three data: the
form is missing in 41.5% of the units and the strength in 36.0%.

[How it was measured](docs/external-validation.md) was written before the results, and has the rows set aside, the
errors and why the rows of INVIMA are not in this repository. `uv run colnorm external` adds the counts up again.

## Test page

The [page](https://juandavidalvarez9.github.io/colombia-medicines-normalizer/) runs this
package in the browser, with [Pyodide](https://pyodide.org/), so it gives the same as
`colnorm normalize`. What a person writes is read on their computer and is not sent
anywhere, unless they open a search in the catalog from it. The first visit downloads
about 7 MB.

Under the box, cards and charts say what the lists have, how well it reads, what is still
missing, and which ingredients and dosage forms the register has most. They are counted
from the files of this package when the page is built.

It is a test version: it says so, and shows the limits below. To build it and open it on
this computer:

```text
uv run colnorm demo
uv run python -m http.server --directory out/site
```

`uv run poe test-browser` opens it in headless Chrome and compares it with the command. It
needs Google Chrome. GitHub runs it on each pull request that changes the page, the rules
or the lists, and a merge to `main` publishes the page only if it passes. [Why it is made
like this](docs/decisions/0003-test-page.md).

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

While it runs, <http://127.0.0.1:8000/docs> explains each field and sends requests from the
browser, and `/openapi.json` has the same for a program, in OpenAPI. `GET /health` says that
it is ready, with the version and the date of the CUM.

It also runs in Docker:

```text
docker build --tag colnorm .
docker run --rm --publish 127.0.0.1:8000:8000 colnorm
```

The library and the command do not need its packages, which are in the extra `[api]`. The
API has no accounts and no limit of requests, so do not open it to the internet as it is.
[Why it is made like this](docs/decisions/0004-api.md).

## Data

The package carries nine source lists. Four are of dosage forms: the
vocabulary and the codes of INVIMA's Circular 420 of 2006, the FDA's dosage
form terms, and the forms written in the CUM. Two are of units: the UCUM
codes the FDA accepts and the units written in the CUM. The last three have the
texts of the CUM that name an active ingredient, the names of its products with
the ingredients of each one, and the ATC codes that those products declare. Each list says where
it came from, and `sources.json` records the address, time and SHA-256 of
each download. The
[data card](docs/data-card.md) describes each list and its terms of use.

`uv run colnorm sources --check` downloads the sources again and says which
lists changed.

From the four lists of forms, the package builds one list of 235 dosage forms. Each
form says which sources list it, its code in Circular 420 and how it relates
to the FDA's terms. Each text that INVIMA writes for a form, in the CUM or in
the circular, leads to its form, with a flag when it is misspelled, generic
or names several forms. A person reviewed the form that 172 of the 175 texts
lead to. The FDA terms and the codes of the circular are proposals. Five
more forms are the drops, which come from the names of the products: "gotas" does not say
if they are a solution or a suspension.

The package also writes each of the 194 units of the CUM as a code of
[UCUM](https://ucum.org/), the standard the FDA uses: "mg", "MG" and
"mg." are all `mg`, and "million IU" is `10*6.[iU]`. 171 units lead to a
code; 6 are not units and 17 have two readings or none, so they lead to no
code. These codes are also proposals.

Rules read each of the 21,047 texts of an active ingredient and take apart
its name, its salt, what it is equivalent to and the amounts written in it.
"BESILATO DE AMLODIPINO 6.94 MG EQUIVALENTE A AMLODIPINO" leads to
"Amlodipino", with its salt, and says that the 6.94 mg are of the salt.
20,714 texts lead to one of 3,729 names. The other 333 name several
ingredients, an excipient or nothing that can be read, and say why.

224 of the names are another name of an ingredient of the list: "Dipirona" says
in `same_as` that it is "Metamizol". That leaves 3,505 ingredients. Two names are
joined when something shows that they are one substance, most often the same
chemical structure, and each one carries its evidence. An isomer, an isotope or a
prodrug is another ingredient. So is a vitamin named only by its letter, such as
"Vitamina D", because it can be more than one substance. The same ingredient does
not mean that two medicines can replace each other.

A person reviewed the names of 498 of the most used ingredients, which cover
84% of the rows of the composition, and 398 texts. The rest of the list, with its
synonyms, is not reviewed. Two samples say how good it is:

- 195 of 200 texts drawn at random from the whole list (97.5%) led to the right
  ingredient. This is the reviewed sample; its five errors are fixed.
- 173 of 200 texts that neither the rules nor the exceptions had seen (86.5%)
  did. This sample was read while building the list, not by the reviewer. It is
  what to expect from a text of a new release.

2,102 of the 3,505 ingredients have the FDA's code for the substance, its UNII. They
cover 95.2% of the rows of the composition. Each row says what the code rests on: the
same chemical structure as in ChEMBL (80.1% of the rows), the name on the FDA's
page (13.2%) or only a matching name (1.9%). When no code is sure, the row has none
and says why. A person reviewed 86 of the codes; in a sample of 100 drawn at random,
99 were right.

The CUM declares ATC codes, the World Health Organization's classification of
medicines, for products with only one of 2,186 ingredients. 362 of them have several
codes, often because the ATC gives one for each use: metronidazole has five, for the
mouth, the skin, the vagina, bacteria and protozoa. The package has each code as the CUM
declares it, with a warning when nothing confirms that it is the ingredient's: 680 of
the 2,750 pairs of ingredient and code, which are 3.6% of the declarations.

- A code of another substance is not corrected, it is flagged. The CUM gives
  roxadustat, for anemia, the code of abiraterone, for cancer.
- A warning says "not confirmed", not "wrong". Of 100 drawn at random, 67 were right to
  warn, 29 were on a good code and 4 could not be settled.
- Of 100 codes without a warning drawn at random, none was another substance's, and 3
  were not in the ATC index. With 100, up to 4% could still be.

The CUM has no field for the brand: it writes "NORVAS® 10 MG TABLETAS" in one
text. Rules read the brand in the names of the products, and leave out the
strength, the form and the company. Seven in ten names have a brand; the others
only say the ingredient. The result is a list of 15,068 brands, each with the
active ingredients it is registered with.

A brand is not enough to know what a medicine has:

- 831 brands have products with different ingredients, and are flagged
  `ambiguous`. ACTRON is ibuprofen in some registrations and acetaminophen in
  others.
- Some names sound like another medicine. GABAPENTAX is thiopental, not
  gabapentin, and CLOTRICAP is itraconazole, not clotrimazole.

A person reviewed 199 of the 16,090 rows of the list: the most used brands, and some that
sound like another medicine or have several sets of ingredients. The rest is not
reviewed.

The rules were measured with 200 names they had not seen, of which 187 (93.5%)
were read right. The reviewer marked 198 as right; a second look, not by the
reviewer, found 12 errors among them, and the reviewer agreed. The number is from
before the errors were corrected. The [data card](docs/data-card.md) has the
other samples.

The normalizer is measured against two sets of 300 descriptions drawn at random from the
registrations held out: 200 names of products and 100 long texts of the composition in each.
The second set measures this version. Each description has a label with what it says, by a
written [guide](docs/labelling-guide.md).

- **The labels were made by a language model that also helped to write the normalizer.** It
  read each text twice, in separate sessions, before the CUM was opened. No person has
  reviewed them one by one, so they are not a reference made by an expert.
- **They were checked against the CUM**, which registers the substances, the amounts and the
  form of each product. Where the readings or the CUM did not agree, the evidence is written
  down. But the lists of this package are made from the CUM too, so agreeing with it is partly
  agreeing with oneself.

The [data card](docs/data-card.md#how-they-were-labelled) has the method, the counts and the
limits.

## Quick start

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.12 or newer
if it is missing.

```console
uv sync
uv run poe check
uv run colnorm --version
```

The last command prints:

```text
colnorm 0.1.0
```

## How it is tested

`uv run poe check` runs the format check, the linter, the type checker and the
tests, and fails if branch coverage is under 90%. CI runs it on Ubuntu and
Windows with Python 3.12, 3.13 and 3.14.

`uv run poe test-image` builds the Docker image, runs it and compares what the API answers
with the package. It needs Docker, and GitHub runs it when something of the image changes.

## Limits

<!-- What this product does not do, and where it can be wrong. -->

- It reads the names of products and the texts of raw materials as the CUM writes them.
  Outside the CUM it has only been measured with tidy lists of INVIMA, where it does worse, and
  not with real descriptions, such as a purchase.
- It does not know the medicines that are not registered in Colombia.
- The labels that measure it come from a language model and not from a person.
- A brand that is not in the list, or that has several compositions, gives no ingredient.
  With several ingredients known only through the brand, it does not say which strength
  is whose.
- Its strengths are under the goal. When it does not recognize a misspelled or new
  substance, it does not say whose the amount is. In a mixture without signs between
  its substances, it can still give that amount to another one. It can take what the pack holds, as in
  POR 10 ML, for what the amount comes in, and a number of a name, such as BRAND 2000, for
  a strength.
- In a raw material, words that are not of the name can stay in it, and an amount without
  a unit can be missed.
- It does not convert units, and it does not say whether two medicines can replace each
  other.
- The source lists keep each source as published, errors included.
- The form each text leads to is reviewed, but no relation to the FDA and no
  code of the circular is reviewed yet.
- The list of forms follows what each text of the CUM says, not the
  products filed under it.
- About one in seven texts that the rules had not seen led to a wrong or
  untidy ingredient: glued words, misspellings, vaccines and words about the
  quality that the rules did not know.
- The synonyms were looked for among the names the CUM uses, so some are still
  apart, above all of vaccines, blood products and biological medicines. No
  person has confirmed the pairs.
- 86 UNII are reviewed, and 1,403 ingredients have none: each says why. The
  codes are of the base, not of the salt. Simethicone has the code of dimethicone,
  its active component, and three more codes are in more than one ingredient.
- The ATC codes are the ones the CUM declares, not a classification made here. 1,319
  ingredients have none: 1,277 are only in combinations, whose code is not of each
  ingredient, and 42 are in products without a code. No code is reviewed. The names
  and the doses of the ATC are not copied, because its index cannot be.
- A code without a warning belongs to the ingredient, but it may not be the one for the
  route or the use of a product. 140 rows have a code that the ATC has retired, and
  say so. 35 more have a code that ends in 90 or above, and the ones looked up are
  not in the index.
- 81 names were checked against ChEMBL. The rest are the ones the CUM uses, and
  they are not always the international name (INN).
- 2,444 of the 16,090 rows of the list of brands come only from registrations
  held out to measure the rules, and have `split` = `held_out`. Except for
  the samples and the names joined by their code, nobody looked for errors in them.
- 17 units of the CUM have two readings or none, such as KIU, and lead to
  no UCUM code.
- The definitions of the circular are not copied: the page carries a
  copyright notice.

## License

The code is under the [MIT license](LICENSE). The data has its own terms,
described in the [data card](docs/data-card.md).
