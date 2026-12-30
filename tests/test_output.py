"""Tests of what `colnorm normalize` and `colnorm evaluate` show and write."""

import csv
from pathlib import Path

import pytest

from colombia_medicines_normalizer import output
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.normalizer import normalize


def test_show_says_every_datum_and_every_reason() -> None:
    assert output.show(normalize("NORVAS 10 MG")).splitlines() == [
        "NORVAS 10 MG",
        "  Amlodipino (through the brand NORVAS): 10 mg",
        "  No form: not_written",
    ]
    assert "  Amoxicilina: 250 mg in 5 mL" in output.show(
        normalize("AMOXICILINA 250 MG/5 ML")
    )
    assert "  Cefixima: equivalent to 4 g" in output.show(
        normalize("CEFIXIMA TRIHIDRATO EQUIVALENTE A 4 G DE CEFIXIMA")
    )


def test_a_file_gives_one_row_for_each_ingredient(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source, dest = tmp_path / "in.csv", tmp_path / "out.csv"
    source.write_text(
        "code,product\n1,LORATADINA 10 MG TABLETAS\n2,HELIO + OXIGENO\n3,\n",
        encoding="utf-8",
    )
    arguments = ["--input", str(source), "--column", "product", "--output", str(dest)]

    assert main(["normalize", *arguments]) == 0

    assert "Read 3 descriptions and wrote 4 rows" in capsys.readouterr().out
    with dest.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert tuple(rows[0]) == output.COLUMNS
    assert [(row["row"], row["ingredient"]) for row in rows] == [
        ("1", "loratadina"),
        ("2", "helio"),
        ("2", "oxigeno"),
        ("3", ""),
    ]
    assert rows[0]["form"] == "tableta"
    assert rows[3]["missing"].startswith("ingredient: not_written")


def test_a_file_that_cannot_be_used_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "in.csv"
    source.write_text("a,b\n1,2\n", encoding="utf-8")
    other = str(tmp_path / "out.csv")

    assert (
        main(["normalize", "--input", str(source), "--column", "c", "--output", other])
        == 1
    )
    assert "has no column 'c', it has a, b" in capsys.readouterr().out
    same = ["--input", str(source), "--column", "a", "--output", str(source)]
    assert main(["normalize", *same]) == 1
    assert "would replace the input" in capsys.readouterr().out
    assert source.read_text(encoding="utf-8") == "a,b\n1,2\n"


@pytest.mark.parametrize(
    "arguments", [[], ["--input", "a.csv"], ["X", "--column", "a"]]
)
def test_normalize_needs_a_text_or_a_whole_file(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["normalize", *arguments])
    assert excinfo.value.code == 2


def test_the_command_shows_each_text(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["normalize", "LORATADINA", "CAFEINA"]) == 0
    assert capsys.readouterr().out.count("No strength: not_written") == 2


def test_evaluate_says_when_the_release_is_not_there(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["evaluate", "--release", str(tmp_path)]) == 1
    assert "could not be measured" in capsys.readouterr().out
