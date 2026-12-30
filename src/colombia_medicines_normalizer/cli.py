"""Command-line entry point."""

import argparse
import os
from collections.abc import Sequence
from pathlib import Path

from colombia_medicines_normalizer import (
    __version__,
    atc,
    brands,
    ingredients,
    labelling,
    sources,
)

PROG = "colnorm"
DESCRIPTION = (
    "Turn descriptions of medicines registered in Colombia into active "
    "ingredients, strengths and dosage forms."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PROG, description=DESCRIPTION)
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    commands = parser.add_subparsers(dest="command", title="commands")
    sources_parser = commands.add_parser(
        "sources",
        help="download the lists that the others are made from and write them",
        description=(
            "Download the dosage forms of INVIMA's Circular 420, the FDA and "
            "the CUM, the units of the FDA and the CUM, and the active "
            "ingredients and the products of the CUM, and write one list per "
            "source, with where each came from."
        ),
    )
    sources_parser.add_argument(
        "--dest",
        type=Path,
        default=sources.DEFAULT_DEST,
        help="folder of the lists (default: the package's own)",
    )
    sources_parser.add_argument(
        "--release",
        type=Path,
        help="a release folder of colombia-medicines-catalog "
        "(default: download the newest published one)",
    )
    sources_parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; fail if a list differs from the sources today",
    )
    ingredients_parser = commands.add_parser(
        "ingredients",
        help="make the list of active ingredients again from the CUM's texts",
        description=(
            "Read every text of an active ingredient in the CUM with the rules "
            "and the files written by hand, and write the ingredients and the "
            "ingredient each text leads to. Reviewed rows stay as they are."
        ),
    )
    ingredients_parser.add_argument(
        "--dest",
        type=Path,
        default=ingredients.DEFAULT_DIR,
        help="folder with overrides.csv, synonyms.csv and names.csv, for the lists "
        "(default: the package's own)",
    )
    brands_parser = commands.add_parser(
        "brands",
        help="make the list of brands again from the CUM's products",
        description=(
            "Read the brand in the name of every product of the CUM with the "
            "rules and the overrides, and write each brand with the active "
            "ingredients it has. A reviewed row stays reviewed."
        ),
    )
    brands_parser.add_argument(
        "--dest",
        type=Path,
        default=brands.DEFAULT_DIR,
        help="folder with brand_overrides.csv, for the list "
        "(default: the package's own)",
    )
    atc_parser = commands.add_parser(
        "atc",
        help="make the list of ATC codes again from the CUM's products",
        description=(
            "Write the ATC codes that the CUM declares for the products with one "
            "active ingredient, with a warning when a code may be another "
            "substance's. A reviewed row stays reviewed."
        ),
    )
    atc_parser.add_argument(
        "--dest",
        type=Path,
        default=atc.DEFAULT_DIR,
        help="folder with the list of ingredients, atc_checks.csv and "
        "atc_retired.csv, for the list (default: the package's own)",
    )
    _add_labelling(
        commands.add_parser(
            "labelling", help="draw again the descriptions that measure the normalizer"
        )
    )
    return parser


def _add_labelling(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Draw the 300 descriptions that measure the normalizer from the registrations "
        "held out, always the same for one release."
    )
    parser.add_argument(
        "--release",
        type=Path,
        required=True,
        help="a release folder of colombia-medicines-catalog",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=labelling.DEFAULT_DIR,
        help="folder with read_texts.csv, for the descriptions "
        "(default: the package's own)",
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code.

    0 means success, 1 means a file could not be read or a list changed,
    and argparse exits with 2 when the command itself is wrong. A bare call
    prints the help text.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "ingredients":
        return _ingredients(args.dest)
    if args.command == "brands":
        return _brands(args.dest)
    if args.command == "atc":
        return _atc(args.dest)
    if args.command == "labelling":
        return _labelling(args.dest, args.release)
    return _sources(args.dest, args.release, check=args.check)


def _sources(dest: Path, release: Path | None, *, check: bool) -> int:
    try:
        if release is None:
            token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            release = sources.latest_release(token)
        if check:
            changes = sources.check(dest, release)
        else:
            report = sources.build(dest, release)
    except sources.SourceError as error:
        print("The sources could not be read:")
        for problem in error.problems:
            print(f"  - {problem}")
        return 1
    if check:
        if not changes:
            print("The sources are up to date.")
            return 0
        print("The sources changed:")
        for change in changes:
            print(f"  - {change}")
        print("Run `colnorm sources` and commit the result.")
        return 1
    print(f"Wrote the sources to {report.dest}:")
    width = max(len(name) for name in report.rows)
    for name, rows in report.rows.items():
        print(f"  {name.ljust(width)}  {rows} {'row' if rows == 1 else 'rows'}")
    return 0


def _ingredients(dest: Path) -> int:
    try:
        rows = ingredients.write(dest)
    except (ingredients.IngredientsError, sources.SourceError, OSError) as error:
        print(f"The ingredients could not be written: {error}")
        return 1
    print(f"Wrote the ingredients to {dest}:")
    width = max(len(name) for name in rows)
    for name, count in rows.items():
        print(f"  {name.ljust(width)}  {count} {'row' if count == 1 else 'rows'}")
    return 0


def _brands(dest: Path) -> int:
    try:
        rows = brands.write(dest)
    except (
        brands.BrandsError,
        ingredients.IngredientsError,
        sources.SourceError,
        OSError,
    ) as error:
        print(f"The brands could not be written: {error}")
        return 1
    print(f"Wrote {rows} {'row' if rows == 1 else 'rows'} to {dest / brands.BRANDS}")
    return 0


def _atc(dest: Path) -> int:
    try:
        rows = atc.write(dest)
    except (
        atc.AtcError,
        ingredients.IngredientsError,
        sources.SourceError,
        OSError,
    ) as error:
        print(f"The ATC codes could not be written: {error}")
        return 1
    print(f"Wrote {rows} {'row' if rows == 1 else 'rows'} to {dest / atc.ATC}")
    return 0


def _labelling(dest: Path, release: Path) -> int:
    try:
        rows = labelling.write(release, dest)
    except (labelling.LabellingError, OSError) as error:
        print(f"The descriptions could not be written: {error}")
        return 1
    print(f"Wrote {rows} rows to {dest / labelling.DESCRIPTIONS}")
    return 0
