"""Command-line entry point."""

import argparse
import os
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from colombia_medicines_normalizer import (
    __version__,
    atc,
    brands,
    demo,
    evaluation,
    external,
    ingredients,
    labelling,
    mixtures,
    news,
    normalizer,
    output,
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
    _add_normalize(
        commands.add_parser("normalize", help="read the descriptions of medicines")
    )
    _add_serve(commands.add_parser("serve", help="start the API, for other programs"))
    _add_evaluate(
        commands.add_parser(
            "evaluate", help="measure the normalizer against the labelled descriptions"
        )
    )
    _add_mixtures(
        commands.add_parser(
            "mixtures", help="measure whose is each amount in the names of mixtures"
        )
    )
    _add_external(
        commands.add_parser(
            "external", help="measure it against two lists of INVIMA and what is sold"
        )
    )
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
    _add_news(
        commands.add_parser(
            "news", help="say what the sources have today that the lists do not"
        )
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
    demo_parser = commands.add_parser(
        "demo",
        help="build the test page that runs the normalizer in the browser",
        description=(
            "Download Python for the browser (Pyodide) and write a static site with it "
            "and the normalizer. Open it through a web server, not as a file."
        ),
    )
    demo_parser.add_argument(
        "--dest",
        type=Path,
        default=demo.DEFAULT_DEST,
        help=f"folder of the site, replaced if it exists "
        f"(default: {demo.DEFAULT_DEST.as_posix()})",
    )
    return parser


def _add_normalize(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Say the active ingredients, the strengths and the dosage form of each "
        "description. What the text does not say, or can be read in two ways, stays "
        "empty with the reason."
    )
    parser.add_argument("text", nargs="*", help="a description, in quotes")
    parser.add_argument(
        "--input", type=Path, help="a CSV file in UTF-8 with descriptions, instead"
    )
    parser.add_argument("--column", help="the column of the file with the descriptions")
    parser.add_argument("--output", type=Path, help="the CSV file to write")


def _add_serve(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Answer POST /normalize, which takes a list of descriptions and gives the same "
        "as `normalize`, until it is stopped with Ctrl+C. Its documentation is in "
        "/docs. It asks nobody who they are: do not open it to the internet as it is."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="the address to listen on (default: 127.0.0.1, only this computer)",
    )
    parser.add_argument(
        "--port", type=int, default=8000, help="the port (default: 8000)"
    )


def _add_evaluate(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Compare what the normalizer reads in 300 labelled descriptions with their "
        "labels, as docs/evaluation.md says, using the lists without what only the "
        "registrations held out have."
    )
    parser.add_argument(
        "--release",
        type=Path,
        help="a release folder of colombia-medicines-catalog, to measure also two "
        "baselines that copy the CUM and the names of the registrations held out",
    )
    parser.add_argument(
        "--details", type=Path, help="a CSV file to write with every datum compared"
    )
    _add_set(parser)


def _add_set(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--set",
        choices=tuple(labelling.SETS),
        default="second",
        help="which 300 descriptions (default: the second ones)",
    )


def _add_mixtures(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Read the names of the mixtures held out, and say whether each amount goes "
        "with its own substance in the CUM, as docs/evaluation.md says."
    )
    parser.add_argument(
        "--release",
        metavar="FOLDER",
        type=Path,
        required=True,
        help="a release folder of colombia-medicines-catalog",
    )


def _add_external(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Print how the normalizer reads two lists of INVIMA and how much of what is "
        "sold it covers, as docs/external-validation.md says. Without options it "
        "counts again what the package has. With them it measures again."
    )
    parser.add_argument(
        "--lists",
        type=Path,
        help="a folder with rows.csv, labels.csv and label_components.csv, which are "
        "not in the package",
    )
    parser.add_argument(
        "--details", type=Path, help="with --lists, a CSV file to write with the errors"
    )
    parser.add_argument(
        "--sales",
        type=Path,
        help="a CSV file with expediente, consecutivo, units and value",
    )
    parser.add_argument(
        "--release",
        type=Path,
        help="with --sales, a release folder of colombia-medicines-catalog",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        help="with --lists or --sales, a folder to write the counts",
    )


def _add_news(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Download the sources and say which dosage forms, units and active ingredients "
        "of the CUM are new, and what changed in the terms of the FDA and in Circular "
        "420. A source that cannot be read is said apart, because it is not a change. "
        "It writes in no list."
    )
    parser.add_argument(
        "--release",
        type=Path,
        help="a release folder of colombia-medicines-catalog "
        "(default: download the newest published one)",
    )
    parser.add_argument(
        "--json", type=Path, help="a file to write with the same, for another program"
    )


def _add_labelling(parser: argparse.ArgumentParser) -> None:
    parser.description = (
        "Draw one of the two sets of 300 descriptions that measure the normalizer from "
        "the registrations held out, always the same for one release."
    )
    parser.add_argument(
        "--release",
        type=Path,
        required=True,
        help="a release folder of colombia-medicines-catalog",
    )
    _add_set(parser)
    parser.add_argument(
        "--dest",
        type=Path,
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
    if args.command == "normalize":
        file = (args.input, args.column, args.output)
        if bool(args.text) == any(file) or (any(file) and not all(file)):
            parser.error(
                "normalize needs a text, or --input, --column and --output together"
            )
        return _normalize_file(*file) if any(file) else _normalize(args.text)
    if args.command == "serve":
        return _serve(args.host, args.port)
    if args.command == "evaluate":
        return _evaluate(args.set, args.release, args.details)
    if args.command == "mixtures":
        return _mixtures(args.release)
    if args.command == "external":
        if bool(args.sales) != bool(args.release) or (args.details and not args.lists):
            parser.error(
                "external needs --sales with --release, and --lists for --details"
            )
        return _external(args.lists, args.details, args.sales, args.release, args.dest)
    if args.command == "news":
        return _news(args.release, args.json)
    if args.command == "ingredients":
        return _ingredients(args.dest)
    if args.command == "brands":
        return _brands(args.dest)
    if args.command == "atc":
        return _atc(args.dest)
    if args.command == "labelling":
        return _labelling(args.set, args.dest, args.release)
    if args.command == "demo":
        return _demo(args.dest)
    return _sources(args.dest, args.release, check=args.check)


def _normalize(texts: Sequence[str]) -> int:
    print("\n".join(output.show(normalizer.normalize(text)) for text in texts))
    return 0


def _normalize_file(source: Path, column: str, dest: Path) -> int:
    try:
        read, written = output.write(source, column, dest, normalizer.normalize)
    except (output.InputError, OSError, UnicodeDecodeError) as error:
        print(f"The descriptions could not be read: {error}")
        return 1
    print(f"Read {read} descriptions and wrote {written} rows to {dest}")
    return 0


def _serve(host: str, port: int) -> int:
    try:
        from colombia_medicines_normalizer import api
    except ModuleNotFoundError as error:
        print(
            f"The API needs {error.name}, which is not installed. Install the package "
            "with its extra: colombia-medicines-normalizer[api]"
        )
        return 1
    api.serve(host, port)
    return 0


def _evaluate(name: str, release: Path | None, details: Path | None) -> int:
    folder, _ = labelling.SETS[name]
    try:
        print(evaluation.report(release, details, folder))
    except (sources.SourceError, OSError) as error:
        print(f"The normalizer could not be measured: {error}")
        return 1
    return 0


def _mixtures(release: Path) -> int:
    try:
        found = mixtures.mixtures(release)
    except (sources.SourceError, OSError) as error:
        print(f"The mixtures could not be read: {error}")
        return 1
    print(mixtures.report(found, mixtures.read(found)))
    return 0


def _external(
    lists: Path | None,
    details: Path | None,
    sales: Path | None,
    release: Path | None,
    dest: Path | None,
) -> int:
    parts = []
    try:
        if lists or not sales:
            read = external.read_lists(lists, details) if lists else external.readings()
            if lists and dest:
                external.write_readings(read, dest)
            parts.append(external.lists_report(read))
        if sales and release:
            sold = external.weigh_sales(sales, release)
            if dest:
                external.write_sales(sold, dest)
            parts.append(external.sales_report(sold))
        elif not lists:
            parts.append(external.sales_report(external.sales()))
            parts.append(external.rereading_report(external.rereadings()))
    except (external.ExternalError, OSError) as error:
        print(f"It could not be measured: {error}")
        return 1
    print("\n\n".join(parts))
    return 0


def _sources(dest: Path, release: Path | None, *, check: bool) -> int:
    try:
        if release is None:
            release = sources.latest_release(_token())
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


def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def _news(release: Path | None, dest: Path | None) -> int:
    found = news.look(
        sources.DEFAULT_DEST,
        lambda: release or sources.latest_release(_token()),
        datetime.now(UTC).date(),
    )
    if dest:
        dest.write_text(news.to_json(found), encoding="utf-8", newline="\n")
    print(news.report(found))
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


def _labelling(name: str, dest: Path | None, release: Path) -> int:
    folder, seed = labelling.SETS[name]
    dest = dest or folder
    try:
        rows = labelling.write(release, dest, seed)
    except (labelling.LabellingError, OSError) as error:
        print(f"The descriptions could not be written: {error}")
        return 1
    print(f"Wrote {rows} rows to {dest / labelling.DESCRIPTIONS}")
    return 0


def _demo(dest: Path) -> int:
    try:
        report = demo.build_site(dest, demo.fetch_pyodide())
    except (demo.DemoError, sources.SourceError, OSError) as error:
        print(f"The site could not be built: {error}")
        return 1
    weight = report.first_visit_bytes / 1e6
    print(f"Wrote the site to {report.folder}")
    print(f"The first visit downloads about {weight:.1f} MB")
    print(f"To open it: uv run python -m http.server --directory {report.folder}")
    return 0
