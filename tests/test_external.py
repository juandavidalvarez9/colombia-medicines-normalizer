"""Tests of the measures outside the CUM, with rows made here."""

from collections import Counter
from pathlib import Path

import pytest

from colombia_medicines_normalizer import cli, external
from colombia_medicines_normalizer.evaluation import Part, score, whole

from .conftest import ROOT
from .test_baselines import release  # noqa: F401

ROWS = """list,row,page,substances,strength,form,note
vital,1,1,ACETAMINOFEN,500 mg,Tableta,
vital,2,1,ACETAMINOFEN,1 g / 100 mL,Solución inyectable,
vital,3,1,ACETAMINOFEN + CAFEINA,500 mg + 65 mg,Tableta recubierta,
vital,4,1,ACETAMINOFEN,250 mg y 500 mg,Tableta,
otc,1,1,Piridoxina clorhidrato,50 mg,Tableta / Jarabe,
otc,2,1,Substancia inventada,5 mg,Tableta,
otc,3,1,Cloruro de sodio equivalente a Sodio,9 g / 100 mL,Solución,
"""
LABELS = """list,row,form,substances_out,strengths_out,form_out,odd
vital,1,tableta,,,,no
vital,2,solucion-inyectable,,,,no
vital,3,tableta-recubierta,,,,no
vital,4,tableta,,several_strengths,,no
otc,1,,,,several_forms,no
otc,2,capsula|tableta,,,,yes
otc,3,solucion,,,,no
"""
COMPONENTS = """list,row,position,name,amount,unit,per_amount,per_unit
vital,1,1,paracetamol,500,mg,,
vital,2,1,paracetamol,1,g,100,mL
vital,3,1,paracetamol,65,mg,,
vital,3,2,cafeina,500,mg,,
vital,4,1,paracetamol,,,,
otc,1,1,vitamina-b6|piridoxina,50.0,mg,,
otc,2,1,~substancia inventada,5,mg,,
otc,3,1,cloruro-de-sodio,9,g,,
"""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for name, text in zip(external.NEEDED, (ROWS, LABELS, COMPONENTS), strict=True):
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_the_columns_are_read_as_one_text(folder: Path) -> None:
    row = external.rows(folder)[1]
    assert row.texts == {
        "normalizer": "ACETAMINOFEN 1 g / 100 mL Solución inyectable",
        "other_order": "ACETAMINOFEN Solución inyectable 1 g / 100 mL",
    }


def test_each_datum_is_counted_against_the_label(folder: Path) -> None:
    found = {(row.list, row.row): row for row in external.read_lists(folder)}
    right = found["vital", 1]
    assert right.normalizer == "1/1/1 1/1/1 1/1/1"
    assert right.other_order == "1/1/1 1/1/1 1/1/1"
    # The amounts of the label are swapped, so none goes with its substance.
    assert found["vital", 3].normalizer == "2/2/2 2/2/0 1/1/1"
    # The simple rules give the volume of nothing and only one amount.
    assert found["vital", 2].simple_rules == "1/1/1 1/1/0 1/1/1"
    # What is set aside is not counted, and the rest of the row is.
    assert found["vital", 4].normalizer == "1/1/1 0/0/0 1/1/1"
    # Any of the names, or of the forms, of the label is right.
    assert found["otc", 1].counts("normalizer", "substances") == (1, 1, 1)
    assert found["otc", 2].counts("normalizer", "form") == (1, 1, 1)


def test_a_substance_that_is_not_in_the_lists_is_missed(folder: Path) -> None:
    row = external.read_lists(folder)[5]
    assert row.unlisted == 1
    assert row.counts("normalizer", "substances") == (0, 1, 0)
    assert row.odd == "yes"


def test_an_amount_after_an_equivalence_counts(folder: Path) -> None:
    row = external.read_lists(folder)[6]
    assert row.counts("normalizer", "strengths") == (1, 1, 1)


def test_the_same_substances_are_one_combination(folder: Path) -> None:
    found = external.read_lists(folder)
    assert [row.combination for row in found] == [1, 1, 2, 1, 3, 4, 5]
    vital = [row for row in found if row.list == "vital"]
    assert len(external.clear(vital)) == 3
    counted = external.tallies(external.clear(vital), "normalizer")
    assert whole(counted, "vital") == Part(2, 3)
    middle, low, high = external.by_combination(vital, "normalizer")
    assert middle == 0.5  # Both rows of one are right, and the one of the other is not.
    assert (low, high) == (0, 1)


def test_the_details_have_only_what_is_wrong(folder: Path) -> None:
    details = folder / "out" / "errors.csv"
    external.read_lists(folder, details)
    lines = details.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "list,row,method,field,extra,missed,text"
    assert any(line.startswith("vital,3,normalizer,strengths,") for line in lines)
    assert not any(line.startswith("vital,1,normalizer") for line in lines)


def test_the_counts_are_written_and_read(folder: Path) -> None:
    found = external.read_lists(folder)
    external.write_readings(found, folder)
    assert external.readings(folder) == found


def test_without_the_rows_it_says_what_is_missing(tmp_path: Path) -> None:
    with pytest.raises(external.ExternalError, match=r"rows\.csv, labels\.csv"):
        external.rows(tmp_path)


# What is sold -------------------------------------------------------------------------


def _sold(units: float, state: str, columns: str, number: str = "1") -> external.Sold:
    return external.Sold(number, "1", units, units * 10, state, columns, "", "no", "")


def test_a_cum_is_covered_with_the_three_data() -> None:
    rows = [_sold(30, "in_force", "isf"), _sold(10, "not_in_release", "is", "2")]
    text = external.sales_report(rows)
    three = next(line for line in text.splitlines() if "the three  " in line)
    assert three.split() == ["the", "three", "75.0%", "75.0%", "50.0%"]
    low, high = external.coverage_interval(rows, "columns")
    assert (low, high) == (0, 1)


def test_what_is_sold_is_looked_up_in_the_release(
    release: Path,  # noqa: F811
    tmp_path: Path,
) -> None:
    products = external._products(release)
    (number, pack), product = next(
        (id, each) for id, each in products.items() if "NORVAS" in each.name
    )
    sales = tmp_path / "sales.csv"
    sales.write_text(
        "expediente,consecutivo,units,value\n"
        f"{number},{pack},1234567.5,10\n"
        "999999999,1,0.25,20\n",
        encoding="utf-8",
    )
    found = external.weigh_sales(sales, release)
    assert found[0].state == product.state
    assert "i" in found[0].name
    assert found[1].state == "not_in_release"
    assert found[1].columns == ""
    external.write_sales(found, tmp_path)
    assert external.sales(tmp_path) == found


def test_a_release_without_its_tables_is_refused(tmp_path: Path) -> None:
    with pytest.raises(external.ExternalError, match="registros"):
        external.weigh_sales(tmp_path / "sales.csv", tmp_path)


# The command --------------------------------------------------------------------------


def test_the_command_measures_again(
    folder: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["external", "--lists", str(folder), "--dest", str(folder)]) == 0
    printed = capsys.readouterr().out
    assert "unavailable vital medicines (4)" in printed
    assert (folder / external.READINGS).is_file()
    assert "Sales" not in printed


def test_the_command_says_what_it_could_not_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["external", "--lists", str(tmp_path)]) == 1
    assert "It could not be measured" in capsys.readouterr().out


def test_the_command_needs_the_sales_and_the_release_together() -> None:
    with pytest.raises(SystemExit) as stopped:
        cli.main(["external", "--sales", "sales.csv"])
    assert stopped.value.code == 2


# What the documents say ---------------------------------------------------------------


def test_the_page_has_what_the_counts_give() -> None:
    page = (ROOT / "docs" / "external-validation.md").read_text(encoding="utf-8")
    lists = external.lists_report(external.readings())
    sales = external.sales_report(external.sales())

    assert f"```text\n{lists}\n```" in page
    assert f"```text\n{sales}\n```" in page
    reread = external.rereading_report(external.rereadings())
    assert f"```text\n{reread}\n```" in page


def test_the_readme_has_the_same_numbers() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    found = external.readings()
    titles = {
        "substances": "Substance",
        "strengths": "Strength with its unit",
        "form": "Dosage form",
    }
    cells: dict[str, list[str]] = {}
    for kind in external.LISTS:
        rows = [row for row in found if row.list == kind]
        for field, title in titles.items():
            one = score(external.tallies(rows, "normalizer"), kind, field)
            cells.setdefault(f"{title}, precision and recall", []).append(
                f"{one.precision.value:.2f} and {one.recall.value:.2f}"
            )
        for title, method in (
            ("The three right, in the rows that are clear", "normalizer"),
            ("The same with simple rules", "simple_rules"),
        ):
            part = whole(external.tallies(external.clear(rows), method), kind)
            said = str(part) if method == "normalizer" else f"{part.value:.2f}"
            cells.setdefault(title, []).append(said)
    for title, values in cells.items():
        assert f"| {title} | {' | '.join(values)} |" in readme

    sold = external.sales()
    for column, title in (
        ("columns", "With the columns of the CUM"),
        ("name", "With the name of the product alone"),
        ("simple_rules", "With the name alone and simple rules"),
    ):
        units, *_ = external.covered(sold, column, external.ALL)
        low, high = external.coverage_interval(sold, column)
        assert f"| {title} | {units:.1%} | {low:.1%} to {high:.1%} |" in readme


def test_the_readme_says_what_the_correction_changed() -> None:
    readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    said = {}
    for kind in external.REREAD:
        rows = [
            row for row in external.rereadings() if row.list == kind and not row.out
        ]
        for when in ("before", "after"):
            counts = [external._counts(row, when) for row in rows]
            given, _, right = map(sum, zip(*counts, strict=True))
            said[kind, when] = f"{right / given:.2f}"
    new, seen = (
        f"from {said[kind, 'before']} to {said[kind, 'after']}"
        for kind in ("excluded", "vital")
    )
    assert f"the precision of the strengths goes {new}, and" in readme
    assert f"The vital medicines go {seen}, but" in readme


def test_only_the_rows_with_each_unit_changed() -> None:
    measured = {
        row.row: "/".join(map(str, row.counts("normalizer", "strengths")))
        for row in external.readings()
        if row.list == "vital"
    }
    rows = external.rereadings()
    assert Counter(row.list for row in rows) == {"vital": 348, "excluded": 228}
    for row in rows:
        for when in ("before", "after"):
            given, label, right = external._counts(row, when)
            assert 0 <= right <= min(given, label)
            assert not row.out or given == label == 0
        assert row.each_unit == "yes" or row.before == row.after
        # The numbers from before are the ones that were measured.
        assert row.list == "excluded" or row.before == measured[row.row]


def test_the_counts_are_possible() -> None:
    found = external.readings()
    assert Counter(row.list for row in found) == {"vital": 348, "otc": 1001}
    for row in found:
        for method in external.METHODS:
            for field in external.FIELDS:
                given, label, right = row.counts(method, field)
                assert 0 <= right <= min(given, label)
                assert not row.out(field) or given == label == 0
    sold = external.sales()
    assert len({(row.expediente, row.consecutivo) for row in sold}) == 12577
    assert round(sum(row.units for row in sold) / 1e6) == 633
