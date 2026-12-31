"""The version is declared once, in pyproject.toml, and the package reports it.

And what a version keeps: docs/decisions/0005-versions.md says what that is.
"""

import subprocess
import sys
import tomllib
from dataclasses import fields
from pathlib import Path

import colombia_medicines_normalizer
from colombia_medicines_normalizer import Component, Normalized, normalize

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_version_matches_metadata() -> None:
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))

    assert colombia_medicines_normalizer.__version__ == pyproject["project"]["version"]


def test_the_package_gives_the_names_that_a_version_keeps() -> None:
    read = normalize("NORVAS 10 MG TABLETAS")

    assert set(colombia_medicines_normalizer.__all__) == {
        "Component",
        "Normalized",
        "__version__",
        "normalize",
    }
    assert [each.name for each in fields(Normalized)] == [
        "text",
        "components",
        "form",
        "form_name",
        "form_text",
        "brand",
        "missing",
    ]
    assert [each.name for each in fields(Component)] == [
        "ingredient",
        "name",
        "found",
        "ingredient_text",
        "amount",
        "unit",
        "per_amount",
        "per_unit",
        "reference_amount",
        "reference_unit",
        "strength_text",
    ]
    assert isinstance(read, Normalized) and isinstance(read.components[0], Component)


def test_a_description_is_read_without_duckdb() -> None:
    """DuckDB only reads the releases of the CUM, and loading it takes time."""
    script = (
        "import sys\n"
        "from colombia_medicines_normalizer.cli import main\n"
        "main(['normalize', 'NORVAS 10 MG'])\n"
        "print('duckdb' in sys.modules)"
    )
    ran = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=False
    )

    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.splitlines()[-1] == "False"
