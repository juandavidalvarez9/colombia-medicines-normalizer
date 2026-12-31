"""The labelled descriptions: how they are drawn, and what holds in their labels."""

import csv
import dataclasses
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb
import pytest
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import labelling, sources
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.ingredient_rules import plain
from colombia_medicines_normalizer.labelling import (
    Component,
    Description,
    Evidence,
    Label,
    LabellingError,
    ReadText,
)

ROOT = Path(__file__).resolve().parents[1]
DESCRIPTIONS: list[Description] = labelling.read(labelling.DESCRIPTIONS)
LABELS: list[Label] = labelling.read(labelling.LABELS)
EVIDENCE: list[Evidence] = labelling.read(labelling.EVIDENCE)


# The files of the package --------------------------------------------------------


@pytest.fixture(params=labelling.SETS)
def folder(request: pytest.FixtureRequest) -> Path:
    """The folder of each set."""
    folder, _ = labelling.SETS[request.param]
    return folder


def test_the_set_breaks_no_rule(folder: Path) -> None:
    assert labelling.check(folder) == []


def test_the_names_are_in_the_cum_in_held_out_registrations(folder: Path) -> None:
    held: dict[str, int] = {}
    train: set[str] = set()
    for row in sources.read_list(sources.DEFAULT_DEST, "cum_products.csv"):
        held[row.product] = held.get(row.product, 0) + row.held_out_registrations
        if row.registrations > row.held_out_registrations:
            train.add(plain(row.product))
    for item in labelling.read(labelling.DESCRIPTIONS, folder):
        if item.group == "product":
            assert held[item.text], item.id
            assert (item.known == "yes") == (plain(item.text) in train), item.id


def test_the_long_texts_are_only_in_held_out_registrations(folder: Path) -> None:
    rows = {
        row.text: row
        for row in sources.read_list(sources.DEFAULT_DEST, "cum_ingredients.csv")
    }
    for item in labelling.read(labelling.DESCRIPTIONS, folder):
        if item.group == "composition":
            row = rows[item.text]
            assert row.registrations == row.held_out_registrations, item.id
            assert len(item.text) >= labelling.LONG, item.id


def test_each_product_name_is_of_another_registration(folder: Path) -> None:
    items: list[Description] = labelling.read(labelling.DESCRIPTIONS, folder)
    numbers = [item.registration for item in items if item.group == "product"]

    assert len(set(numbers)) == labelling.PRODUCTS


def test_what_the_cum_registers_is_the_one_of_the_product(folder: Path) -> None:
    registered: dict[str, set[str]] = {}
    for row in sources.read_list(sources.DEFAULT_DEST, "cum_products.csv"):
        registered.setdefault(row.product, set()).add(row.ingredients)
    items: list[Description] = labelling.read(labelling.DESCRIPTIONS, folder)
    labels: list[Label] = labelling.read(labelling.LABELS, folder)
    for item, label in zip(items, labels, strict=True):
        if item.group == "product":
            assert label.registered in registered[item.text], item.id


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("first", "### How they were labelled\n"),
        ("second", "### How the second set was labelled\n"),
    ],
)
def test_the_docs_have_the_counts_of_the_evidence(name: str, title: str) -> None:
    folder, _ = labelling.SETS[name]
    evidence: list[Evidence] = labelling.read(labelling.EVIDENCE, folder)
    labels: list[Label] = labelling.read(labelling.LABELS, folder)
    card = (ROOT / "docs" / "data-card.md").read_text(encoding="utf-8")
    part = card.split(title, 1)[1].split("\n### ", 1)[0]
    counts = labelling.agreement(evidence)
    names = {"names": "Substances", "amounts": "Amounts", "form": "Form"}
    for field, title in names.items():
        cells = [
            f"{counts[group, field][0]} of {counts[group, field][1]}"
            if (group, field) in counts
            else "not asked"
            for group in labelling.GROUPS
        ]
        assert f"| {title} | {cells[0]} | {cells[1]} |" in part
    for (group, field), total in _by_cum(evidence).items():
        cells = [str(total[value]) for value in labelling.CUM]
        label = f"{names[field]}, {'names' if group == 'product' else 'raw materials'}"
        assert f"| {label} | {' | '.join(cells)} |" in part
    doubts = [label.id for label in labels if label.doubt == "yes"]
    assert f"{len(doubts)} labels have a doubt: {', '.join(doubts)}." in part
    sources_of = Counter(row.source for row in evidence)
    assert (
        f"{sources_of['both']} of the {len(evidence)} data follow both readings" in part
    )


def _by_cum(evidence: list[Evidence]) -> dict[tuple[str, str], Counter[str]]:
    found: dict[tuple[str, str], Counter[str]] = {}
    for row in evidence:
        group = "product" if row.id.startswith("N") else "composition"
        found.setdefault((group, row.field), Counter())[row.cum] += 1
    return found


def test_the_rules_that_the_evidence_names_are_in_the_guide(folder: Path) -> None:
    guide = (ROOT / "docs" / "labelling-guide.md").read_text(encoding="utf-8")
    rules = re.findall(r"^- \*\*([A-Z]\d+)\.\*\*", guide, re.MULTILINE)
    evidence: list[Evidence] = labelling.read(labelling.EVIDENCE, folder)
    named = {rule for row in evidence for rule in re.findall(r"\b[R]\d+\b", row.note)}

    assert len(set(rules)) == len(rules)
    assert named
    assert named <= set(rules)


def replace(rows: list[Any], id: str, change: dict[str, str]) -> list[Any]:
    """The rows with a change in the first one of a description."""
    index = next(n for n, row in enumerate(rows) if row.id == id)
    return [
        *rows[:index],
        dataclasses.replace(rows[index], **change),
        *rows[index + 1 :],
    ]


@pytest.mark.parametrize(
    ("file", "id", "change", "problem"),
    [
        ("descriptions", "N001", {"group": "form"}, "there is no group 'form'"),
        ("descriptions", "N001", {"known": "maybe"}, "known is yes or no"),
        ("descriptions", "N001", {"registration": "2"}, "is not held out"),
        (
            "descriptions",
            "N001",
            {"text": DESCRIPTIONS[1].text},
            "the text is repeated",
        ),
        (
            "descriptions",
            "N001",
            {"text": "LORAZEPAM 2 MG COMPRIMIDOS"},
            "the text was read while building the lists",
        ),
        ("labels", "N003", {"form": "nube"}, "there is no form 'nube'"),
        ("labels", "N003", {"other_form": "nube"}, "it has two forms"),
        ("labels", "N003", {"doubt": "yes"}, "a doubt has a note"),
        ("labels", "N003", {"note": "Why."}, "a doubt has a note"),
        ("labels", "N003", {"registered": ""}, "what the CUM registers is missing"),
        ("labels", "C001", {"form": "tableta"}, "has no form"),
        ("labels", "C001", {"id": "C999"}, "not one for each description"),
        ("label_components", "N003", {"position": "2"}, "the positions are not 1"),
        ("label_components", "N003", {"amount": "11"}, "11 is not a number of the"),
        ("label_components", "N003", {"per_amount": "7"}, "7 is not a number of the"),
        ("label_components", "N003", {"unit": "mgs"}, "the unit 'mgs' is not in the"),
        ("label_components", "N003", {"amount": ""}, "the unit mg has no amount"),
        ("label_components", "N003", {"reference_amount": "10"}, "of the other group"),
        ("label_components", "N003", {"id": "N999"}, "a component of no description"),
        ("label_components", "N014", {"amount": "2"}, "2 is a volume, not an amount"),
        (
            "label_components",
            "N003",
            {"name": "", "amount": "", "unit": ""},
            "a component says nothing",
        ),
        ("label_evidence", "N003", {"first": "x"}, "the source of names is second"),
        ("label_evidence", "N003", {"source": "first"}, "the source of names is both"),
        ("label_evidence", "N003", {"cum": "yes"}, "there is no value 'yes'"),
        ("label_evidence", "N003", {"cum": "not_written"}, "only when it is empty"),
        ("label_evidence", "N003", {"cum": "differs"}, "does not say how names was"),
        ("label_evidence", "N003", {"field": "form"}, "not one row for each datum"),
    ],
)
def test_check_finds_a_broken_rule(
    tmp_path: Path, file: str, id: str, change: dict[str, str], problem: str
) -> None:
    folder = copy_set(tmp_path)
    assert not sources.held_out("2")
    name = f"{file}.csv"
    write_rows(folder / name, replace(labelling.read(name), id, change))

    assert any(problem in found for found in labelling.check(folder))


def test_check_counts_the_texts_of_each_group(tmp_path: Path) -> None:
    folder = copy_set(tmp_path)
    write_rows(folder / labelling.DESCRIPTIONS, DESCRIPTIONS[1:])

    assert "product: there are 199 texts, not 200" in labelling.check(folder)


def test_a_file_with_other_columns_is_refused(tmp_path: Path) -> None:
    (tmp_path / labelling.LABELS).write_text("id,text\n", encoding="utf-8")

    with pytest.raises(LabellingError, match="the columns should be id, form, other"):
        labelling.read(labelling.LABELS, tmp_path)


def copy_set(folder: Path) -> Path:
    for path in labelling.DEFAULT_DIR.glob("*.csv"):
        (folder / path.name).write_bytes(path.read_bytes())
    return folder


def write_rows(path: Path, rows: Sequence[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(field.name for field in dataclasses.fields(rows[0]))
        writer.writerows(map(dataclasses.astuple, rows))


# The readings -------------------------------------------------------------------


def part(name: str = "", **more: str) -> Component:
    empty = {field.name: "" for field in dataclasses.fields(Component)}
    return Component(**{**empty, "id": "N001", "position": "1", "name": name, **more})


def test_a_label_is_said_in_one_text() -> None:
    parts = [
        part("ambroxol", amount="7.5", unit="mg", per_amount="5", per_unit="mL"),
        part("clenbuterol"),
        part(amount="400"),
    ]
    sides = part("glucosa", amount="5.5", unit="g", reference_amount="5")

    assert labelling.say_names(parts) == "ambroxol + clenbuterol"
    assert labelling.say_amounts(parts) == "7.5 mg/5 mL + 400"
    assert labelling.say_amounts([sides]) == "5.5 g = 5"
    assert labelling.say_amounts([part("x", reference_amount="5")]) == "= 5"


@pytest.mark.parametrize(
    ("field", "one", "other", "equal"),
    [
        ("names", "Ácido fólico + hierro", "hierro + acido folico", True),
        ("names", "ibuprofeno", "naproxeno", False),
        ("names", "ibuprofeno", "", False),
        ("amounts", "15.0 mg", "15 mg", True),
        ("amounts", "0.50 mg/5 mL", "0.5 mg/5 mL", True),
        ("amounts", "10 mg", "100 mg", False),
        ("amounts", "10 mg", "10 g", False),
        ("amounts", "10 mg + 5 mg", "5 mg + 10 mg", False),
        ("amounts", "5 mg", "= 5 mg", False),
        ("form", "Gotas óticas", "gotas oticas", True),
        ("form", "tableta", "tableta-recubierta", False),
    ],
)
def test_two_readings_are_compared(
    field: str, one: str, other: str, equal: bool
) -> None:
    assert labelling.same(field, one, other) is equal


# Drawing ------------------------------------------------------------------------


def make_release(folder: Path, names: int = 1500, texts: int = 900) -> Path:
    """A small release: one name and one long text in each registration."""
    folder.mkdir()
    products = [(str(n), f"MARCA{n} {n} MG TABLETAS") for n in range(names)]
    long = "EQUIVALENTE A UNA SUSTANCIA CON UN NOMBRE MUY MUY LARGO"
    ingredients = [(str(n), f"SAL {n} {n} MG {long}") for n in range(texts)]
    for table, column, rows in (
        ("presentaciones", "producto", products),
        ("composicion", "principioactivo", ingredients),
    ):
        with duckdb.connect() as connection:
            connection.execute(f"CREATE TABLE t (expediente VARCHAR, {column} VARCHAR)")
            connection.execute(
                "INSERT INTO t SELECT unnest($1), unnest($2)",
                [[row[0] for row in rows], [row[1] for row in rows]],
            )
            target = quote_text((folder / f"{table}.parquet").as_posix())
            connection.execute(f"COPY t TO {target} (FORMAT parquet)")
    return folder


def test_the_draw_is_the_same_every_time_and_only_of_held_out(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")

    drawn = labelling.draw(release, [])

    assert drawn == labelling.draw(release, [])
    assert all(sources.held_out(item.registration) for item in drawn)
    assert [item.id for item in drawn[:2]] == ["N001", "N002"]
    assert drawn[200].id == "C001"


def test_a_text_that_was_read_is_not_drawn(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    before = labelling.draw(release, [])
    read = [ReadText(item.group, item.text.lower(), "x") for item in before[199:201]]

    after = labelling.draw(release, read)

    texts = {item.text for item in after}
    assert before[199].text not in texts
    assert before[200].text not in texts
    # The rest stays: a text that leaves does not change who else is drawn.
    assert [i.text for i in after[:199]] == [i.text for i in before[:199]]


def test_the_second_set_is_another_draw(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release", names=3000, texts=1800)
    first = labelling.draw(release, [])
    read = [ReadText(item.group, item.text, "set-1") for item in first]

    second = labelling.draw(release, read, labelling.SETS["second"][1])

    assert {item.text for item in first}.isdisjoint(item.text for item in second)
    # Its order is its own, and not what was left of the first one.
    left = labelling.draw(release, read)
    assert [item.text for item in second] != [item.text for item in left]


def test_a_name_that_the_lists_know_is_marked(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    first = labelling.draw(release, [])[0]
    path = quote_text((release / "presentaciones.parquet").as_posix())
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE t AS SELECT * FROM read_parquet({path})")
        # Registration 2 is not held out.
        connection.execute("INSERT INTO t VALUES ('2', $1)", [first.text.lower()])
        connection.execute(f"COPY t TO {path} (FORMAT parquet)")

    assert labelling.draw(release, [])[0] == dataclasses.replace(first, known="yes")


def test_a_release_without_enough_texts_is_refused(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release", names=20, texts=20)

    with pytest.raises(LabellingError) as raised:
        labelling.draw(release, [])

    assert len(raised.value.problems) == 2
    assert "texts of product to draw from, not 200" in raised.value.problems[0]


def test_draw_command_writes_the_descriptions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "set"
    folder.mkdir()
    write_rows(folder / labelling.READ_TEXTS, [ReadText("product", "X", "x")])
    release = make_release(tmp_path / "release")

    args = ["labelling", "--set", "first", "--release", str(release)]
    assert main([*args, "--dest", str(folder)]) == 0

    assert "Wrote 300 rows" in capsys.readouterr().out
    assert b"\r" not in (folder / labelling.DESCRIPTIONS).read_bytes()
    assert labelling.read(labelling.DESCRIPTIONS, folder) == labelling.draw(release, [])


def test_draw_command_says_what_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["labelling", "--release", str(tmp_path)]) == 1

    assert "has no presentaciones.parquet" in capsys.readouterr().out
