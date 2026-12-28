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

The package carries seven source lists. Four are of dosage forms: the
vocabulary and the codes of INVIMA's Circular 420 of 2006, the FDA's dosage
form terms, and the forms written in the CUM. Two are of units: the UCUM
codes the FDA accepts and the units written in the CUM. The last one has the
texts of the CUM that name an active ingredient. Each list says where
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
20,709 texts lead to one of 3,733 ingredients. The other 338 name several
ingredients, an excipient or nothing that can be read, and say why. Names
that mean the same, such as "Dipirona" and "Metamizol", are still two
ingredients: the WHO's names come later.

A person reviewed the names of the 500 most used ingredients, which cover 84%
of the rows of the composition, and 398 texts. The rest of the list is not
reviewed. Two samples say how good it is:

- 195 of 200 texts drawn at random from the whole list (97.5%) led to the right
  ingredient. This is the reviewed sample; its five errors are fixed.
- 173 of 200 texts that neither the rules nor the exceptions had seen (86.5%)
  did. This sample was read while building the list, not by the reviewer. It is
  what to expect from a text of a new release.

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
- The source lists keep each source as published, errors included.
- The form each text leads to is reviewed, but no relation to the FDA and no
  code of the circular is reviewed yet.
- The list of forms follows what each text of the CUM says, not the
  products filed under it.
- About one in seven texts that the rules had not seen led to a wrong or
  untidy ingredient: glued words, misspellings, vaccines and words about the
  quality that the rules did not know.
- An ingredient is named as the CUM names it. Synonyms are not joined, and
  there is no INN, UNII or ATC code yet.
- 17 units of the CUM have two readings or none, such as KIU, and lead to
  no UCUM code.
- The definitions of the circular are not copied: the page carries a
  copyright notice.

## License

The code is under the [MIT license](LICENSE). The data has its own terms,
described in the [data card](docs/data-card.md).
