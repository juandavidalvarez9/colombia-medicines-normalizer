"""The version is declared once, in pyproject.toml, and the package reports it."""

import tomllib
from pathlib import Path

import colombia_medicines_normalizer

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_version_matches_metadata() -> None:
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))

    assert colombia_medicines_normalizer.__version__ == pyproject["project"]["version"]
