# colombia-medicines-normalizer

[![CI](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml)

Turn descriptions of medicines registered in Colombia into active
ingredients, strengths and dosage forms, each with the source it comes from.

## Problem

The same medicine is written in many ways, even inside the CUM, the register
of medicines of INVIMA: 21,047 different texts for active ingredients, 194
for units and 111 for dosage forms. Prices and purchases cannot be compared,
and sources cannot be joined, until each description is reduced to its
active ingredient, strength and dosage form.

This project is being built. It does not normalize descriptions yet.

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

From the four lists of forms, the package builds one list of 230 dosage forms. Each
form says which sources list it, its code in Circular 420 and how it relates
to the FDA's terms. Each text that INVIMA writes for a form, in the CUM or in
the circular, leads to its form, with a flag when it is misspelled, generic
or names several forms. A person reviewed the form that 172 of the 175 texts
lead to. The FDA terms and the codes of the circular are proposals.

The package also writes each of the 194 units of the CUM as a code of
[UCUM](https://ucum.org/), the standard the FDA uses: "mg", "MG" and
"mg." are all `mg`, and "million IU" is `10*6.[iU]`. 171 units lead to a
code; 6 are not units and 17 have two readings or none, so they lead to no
code. These codes are also proposals.

Rules read each of the 21,047 texts of an active ingredient and take apart
its name, its salt, what it is equivalent to and the amounts written in it.
"BESILATO DE AMLODIPINO 6.94 MG EQUIVALENTE A AMLODIPINO" leads to
"Amlodipino", with its salt, and says that the 6.94 mg are of the salt.
20,714 texts lead to one of 3,730 names. The other 333 name several
ingredients, an excipient or nothing that can be read, and say why.

223 of the names are another name of an ingredient of the list: "Dipirona" says
in `same_as` that it is "Metamizol". That leaves 3,507 ingredients. Two names are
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

2,102 of the 3,507 ingredients have the FDA's code for the substance, its UNII. They
cover 95.9% of the rows of the composition. Each row says what the code rests on: the
same chemical structure as in ChEMBL (80.7% of the rows), the name on the FDA's
page (13.3%) or only a matching name (1.9%). When no code is sure, the row has none
and says why. A person reviewed 86 of the codes; in a sample of 100 drawn at random,
99 were right.

The CUM declares ATC codes, the World Health Organization's classification of
medicines, for products with only one of 2,188 ingredients. 362 of them have several
codes, often because the ATC gives one for each use: metronidazole has five, for the
mouth, the skin, the vagina, bacteria and protozoa. The package has each code as the CUM
declares it, with a warning when nothing confirms that it is the ingredient's: 683 of
the 2,753 pairs of ingredient and code, which are 3.6% of the declarations.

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

The normalizer will be measured against 300 descriptions drawn at random from the
registrations held out: 200 names of products and 100 long texts of the composition. Each has
a label with what it says, by a written [guide](docs/labelling-guide.md).

- **The labels were made by a language model that also helped to write the normalizer.** It
  read each text twice, in separate sessions, before the CUM was opened. No person has
  reviewed them one by one, so they are not a reference made by an expert.
- **They were checked against the CUM**, which registers the substances, the amounts and the
  form of each product. Where the readings or the CUM did not agree, the evidence is written
  down. But the lists of this package are made from the CUM too, so agreeing with it is partly
  agreeing with oneself.
- There is no measure yet, because the normalizer does not read descriptions yet.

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

## Limits

<!-- What this product does not do, and where it can be wrong. -->

- It does not normalize descriptions yet.
- The 300 labels to measure it come from a language model and not from a person.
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
- 86 UNII are reviewed, and 1,405 ingredients have none: each says why. The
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
