# colombia-medicines-normalizer

[![CI](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml/badge.svg)](https://github.com/juandavidalvarez9/colombia-medicines-normalizer/actions/workflows/ci.yml)

Turn descriptions of medicines registered in Colombia into active
ingredients, strengths and dosage forms, each with the source it comes from.

## Problem

The same medicine is written in many ways, even inside the CUM, the register
of medicines of INVIMA: 21,018 different texts for active ingredients, 194
for units and 111 for dosage forms. Prices and purchases cannot be compared,
and sources cannot be joined, until each description is reduced to its
active ingredient, strength and dosage form.

This project is being built. It does not normalize descriptions yet.

## Data

Not written yet. The [data card](docs/data-card.md) will describe each source.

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

## License

The code is under the [MIT license](LICENSE). The data has its own terms,
described in the [data card](docs/data-card.md).
