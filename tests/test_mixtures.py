"""Tests of the measure of the mixtures, with a small release made here."""

from pathlib import Path

import duckdb
import pytest

from colombia_medicines_normalizer import mixtures, sources
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.normalizer import Component, Lists, Normalizer

NAME = "CODEINA 8 MG + CAFEINA 65 MG XQZ"
AGAIN = "CODEINA 8 MG + CAFEINA 65 MG WXQ"


@pytest.fixture(scope="module")
def release(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Two mixtures held out, one of them also in a registration that is not."""
    folder = tmp_path_factory.mktemp("release")
    apart = [str(n) for n in range(100) if sources.held_out(str(n))][:3]
    other = next(str(n) for n in range(100) if not sources.held_out(str(n)))
    products = [(apart[0], NAME), (apart[1], AGAIN), (other, AGAIN), (apart[2], "XQZ")]
    parts = [("CODEINA", "8"), ("CAFEINA", "65")]
    tables: dict[str, tuple[str, list[tuple[str, ...]]]] = {
        "registros": (
            "source_dataset, expediente, formafarmaceutica",
            [("v", number, "TABLETA") for number, _ in products],
        ),
        "presentaciones": (
            "source_dataset, expediente, consecutivocum, producto",
            [("v", number, "1", name) for number, name in products],
        ),
        "composicion": (
            "source_dataset, expediente, consecutivocum, principioactivo, "
            "cantidad, unidadmedida, unidadreferencia",
            [
                ("v", number, "1", text, amount, "mg", "TABLETA")
                for number, _ in products
                for text, amount in parts
            ],
        ),
    }
    with duckdb.connect() as connection:
        for name, (columns, rows) in tables.items():
            values = ", ".join(
                "(" + ", ".join(f"'{cell}'" for cell in row) + ")" for row in rows
            )
            connection.execute(
                f"COPY (SELECT * FROM (VALUES {values}) AS t({columns})) "
                f"TO '{(folder / f'{name}.parquet').as_posix()}' (FORMAT parquet)"
            )
    return folder


def test_only_the_names_that_nobody_else_has_are_measured(release: Path) -> None:
    (one,) = mixtures.mixtures(release)
    assert one.text == NAME
    assert [each.text for each in mixtures.mixtures(release, held_out=False)] == [AGAIN]


def test_hiding_a_substance_does_not_move_the_amount_of_the_other(
    release: Path,
) -> None:
    found = mixtures.mixtures(release)
    owned = mixtures.read(found)
    hidden = [
        (row.hidden, row.ingredient, row.amount, row.verdict)
        for row in owned
        if row.way == "hidden"
    ]
    assert hidden == [
        ("cafeina", "codeina", "8 mg", "right"),
        ("codeina", "cafeina", "65 mg", "right"),
    ]
    text = mixtures.report(found, owned)
    assert text.startswith("The names of 1 mixtures held out")
    assert text.count("crossed: it is of another one               0") == 3


def test_what_is_hidden_is_not_in_the_lists() -> None:
    lists = mixtures.hide(Lists.load(), "lidocaina")
    assert "lidocaina" not in lists.names.values()
    found = Normalizer(lists).normalize("ROXICAINA 2%")
    assert [each.ingredient for each in found.components] == [""]


@pytest.mark.parametrize(
    ("ingredient", "amount", "expected"),
    [
        ("codeina", "8", "right"),
        ("codeina", "65", "crossed"),
        ("codeina", "73", "different"),
        ("ibuprofeno", "8", "not_registered"),
    ],
)
def test_the_verdict_of_an_amount(ingredient: str, amount: str, expected: str) -> None:
    parts = [
        Component(ingredient="codeina", amount="8", unit="mg"),
        Component(ingredient="cafeina", amount="0.065", unit="g"),
    ]
    given = Component(ingredient=ingredient, amount=amount, unit="mg")
    assert mixtures.verdict(given, parts) == expected


def test_the_command_prints_the_measure(
    release: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["mixtures", "--release", str(release)]) == 0
    assert "without one of their substances, 2 readings" in capsys.readouterr().out
    assert main(["mixtures", "--release", str(tmp_path)]) == 1
    assert "could not be read" in capsys.readouterr().out
