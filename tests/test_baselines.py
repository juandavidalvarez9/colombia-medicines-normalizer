"""Tests of the simpler methods, with a small release made here."""

from pathlib import Path

import duckdb
import pytest

from colombia_medicines_normalizer import evaluation, sources
from colombia_medicines_normalizer.baselines import (
    MostSimilar,
    SameName,
    SimpleRules,
    products,
    raw_materials,
    without,
)
from colombia_medicines_normalizer.normalizer import Lists, Normalized, normalize

SALT = "AMLODIPINO BESILATO 13.87 MG EQUIVALENTE A AMLODIPINO"


def _numbers(*, held_out: bool) -> list[str]:
    return [str(n) for n in range(100) if sources.held_out(str(n)) == held_out]


@pytest.fixture(scope="module")
def release(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Two registrations to copy from and one held out."""
    folder = tmp_path_factory.mktemp("release")
    one, two, *_ = _numbers(held_out=False)
    apart = _numbers(held_out=True)[0]
    tables: dict[str, tuple[str, list[tuple[str, ...]]]] = {
        "registros": (
            "source_dataset, expediente, formafarmaceutica",
            [("v", one, "TABLETA"), ("v", two, "JARABE"), ("v", apart, "TABLETA")],
        ),
        "presentaciones": (
            "source_dataset, expediente, consecutivocum, producto",
            [
                ("v", one, "1", "NORVAS 5 MG TABLETAS"),
                ("v", two, "1", "LORATADINA JARABE"),
                ("v", apart, "1", "NORVAS 10 MG TABLETAS"),
            ],
        ),
        "composicion": (
            "source_dataset, expediente, consecutivocum, principioactivo, "
            "cantidad, unidadmedida, unidadreferencia",
            [
                ("v", one, "1", SALT, "5", "mg", "TABLETA"),
                ("v", two, "1", "LORATADINA", "0.1", "g", "CADA 100 ML DE JARABE"),
                ("v", apart, "1", "AMLODIPINO", "10", "mg", "TABLETA"),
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


def said(read: Normalized) -> tuple[list[tuple[str, str, str]], str]:
    parts = [(each.ingredient, each.amount, each.unit) for each in read.components]
    return parts, read.form


def test_the_same_name_copies_only_what_is_not_held_out(release: Path) -> None:
    method = SameName(products(release))
    assert said(method("Norvas 5 mg tabletas")) == (
        [("amlodipino", "5", "mg")],
        "tableta",
    )
    assert said(method("NORVAS 10 MG TABLETAS")) == ([], "")


def test_the_most_similar_name_always_answers(release: Path) -> None:
    method = MostSimilar(products(release), raw_materials(release))
    assert said(method("NORVAS 10 MG TABLETA")) == (
        [("amlodipino", "5", "mg")],
        "tableta",
    )
    (one,) = method("LORATADINA JARABES").components
    assert (one.amount, one.unit, one.per_amount, one.per_unit) == (
        "0.1",
        "g",
        "100",
        "mL",
    )
    (raw,) = method("ENALAPRIL 6 MG EQUIVALENTE A ENALAPRIL").components
    assert (raw.amount, raw.reference_amount, raw.reference_unit) == ("", "5", "mg")
    assert said(method("¿?")) == ([], "")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("LORATADINA 10 MG TABLETAS", ([("loratadina", "10", "mg")], "tableta")),
        ("LORATADINA 0,5 MG", ([("loratadina", "0.5", "mg")], "")),
        ("MARCA 100 U.I.", ([("", "100", "[iU]")], "")),
        ("NADA", ([], "")),
    ],
)
def test_the_simple_rules(text: str, expected: object) -> None:
    assert said(SimpleRules(Lists.load())(text)) == expected


def test_the_names_held_out_are_the_second_measure(release: Path) -> None:
    rows = without(products(release), [])
    assert [row.text for row in rows] == ["NORVAS 10 MG TABLETAS"]
    assert without(products(release), ["NORVAS 10 MG TABLETAS"]) == []

    found = evaluation.against_the_cum(normalize, rows)
    assert (found.names, found.ingredients.right) == (1, 1)
    assert found.strengths == {"same": 1}
    assert found.forms == {"same": 1}


def test_the_report_with_a_release_has_every_method(release: Path) -> None:
    text = evaluation.report(release)
    for title in ("same name in the CUM", "most similar name", "The names held out"):
        assert title in text


def test_a_folder_without_the_tables_says_which(tmp_path: Path) -> None:
    with pytest.raises(sources.SourceError, match=r"no composicion\.parquet"):
        raw_materials(tmp_path)
