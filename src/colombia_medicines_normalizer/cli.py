"""Command-line entry point."""

import argparse
from collections.abc import Sequence

from colombia_medicines_normalizer import __version__

PROG = "colnorm"
DESCRIPTION = (
    "Turn descriptions of medicines registered in Colombia into active "
    "ingredients, strengths and dosage forms."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PROG, description=DESCRIPTION)
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_subparsers(dest="command", title="commands")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code.

    argparse exits with 2 when the command itself is wrong. A bare call
    prints the help text.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
    return 0
