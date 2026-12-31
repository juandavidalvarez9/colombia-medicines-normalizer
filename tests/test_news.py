"""What is new in the sources: each source changed on purpose, and each one down."""

import io
import json
import shutil
from collections.abc import Callable
from datetime import date
from http.client import IncompleteRead
from pathlib import Path

import duckdb
import pytest
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import cli, ingredients, news, sources
from colombia_medicines_normalizer.news import Finding, News, Unread
from colombia_medicines_normalizer.sources import SourceError

from .test_sources import FDA_PAGE, INVIMA, NCI, fake_downloads, make_release

TODAY = date(2026, 12, 1)
Bodies = dict[str, bytes | Exception]


@pytest.fixture
def lists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The lists of the sources as they are, with nothing new."""
    fake_downloads(monkeypatch)
    sources.build(tmp_path / "lists", make_release(tmp_path / "release"))
    return tmp_path / "lists"


def serve(
    monkeypatch: pytest.MonkeyPatch,
    invima: str | bytes | Exception = INVIMA,
    fda_page: str | bytes | Exception = FDA_PAGE,
    nci: str | bytes | Exception = NCI,
) -> None:
    bodies = {
        sources.INVIMA_URL: invima,
        sources.FDA_PAGE_URL: fda_page,
        sources.NCI_URL: nci,
    }

    def download(url: str) -> bytes:
        body = bodies[url]
        if isinstance(body, Exception):
            raise body
        return body.encode() if isinstance(body, str) else body

    monkeypatch.setattr(sources, "download", download)


def add(release: Path, table: str, *rows: tuple[str | None, ...]) -> None:
    """Write more rows in a table of a release."""
    path = release / f"{table}.parquet"
    old = quote_text(path.as_posix())
    new = path.with_name("new.parquet")
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE t AS FROM read_parquet({old})")
        marks = ", ".join("?" * len(rows[0]))
        connection.executemany(f"INSERT INTO t VALUES ({marks})", rows)
        connection.execute(f"COPY t TO {quote_text(new.as_posix())}")
    new.replace(path)


def look(lists: Path, release: Path | None = None, today: date = TODAY) -> News:
    return news.look(lists, lambda: release or lists.parent / "release", today)


def told(found: News) -> list[tuple[str, str]]:
    return [(each.kind, each.text) for each in found.findings]


def test_nothing_is_new_in_the_same_sources(lists: Path) -> None:
    found = look(lists)

    assert found == News(
        release="data-2026-11-16", read=["cum", "nci", "fda_page", "invima"]
    )
    assert "Nothing new" in news.report(found)


# The CUM ------------------------------------------------------------------------


def test_a_new_form_and_a_new_unit_of_the_cum_are_told(lists: Path) -> None:
    release = lists.parent / "release"
    add(release, "registros", ("ds1", "9", "TABLETA MASTICABLE"))
    add(release, "composicion", ("ds1", "9", "1", "mg/dosis", "IBUPROFENO"))

    assert told(look(lists)) == [
        ("New dosage forms", "TABLETA MASTICABLE"),
        ("New units", "mg/dosis"),
    ]


def test_only_the_counts_of_the_cum_are_not_news(lists: Path) -> None:
    """Every release has other counts, products and codes."""
    release = lists.parent / "release"
    add(release, "registros", ("ds1", "9", "TABLETA"))
    add(release, "presentaciones", ("ds1", "9", "1", "OTRA MARCA"))
    add(release, "composicion", ("ds1", "9", "1", "mg", "IBUPROFENO"))
    add(release, "atc", ("ds1", "9", "1", "M01AE02", "NAPROXENO"))

    assert sources.check(lists, release) != []
    assert look(lists).findings == []


def test_a_new_ingredient_is_told_once_with_its_texts(lists: Path) -> None:
    release = lists.parent / "release"
    add(
        release,
        "composicion",
        ("ds1", "7", "1", "mg", "ZUTANOLIMAB"),
        ("ds1", "8", "1", "mg", "ZUTANOLIMAB 10.5 MG"),
    )

    found = look(lists)

    assert told(found) == [
        (
            "New active ingredients, as the rules read them",
            "Zutanolimab: ZUTANOLIMAB | ZUTANOLIMAB 10.5 MG",
        )
    ]
    assert found.findings[0].key == "ingredient zutanolimab"


def test_another_way_to_write_an_ingredient_is_not_news(lists: Path) -> None:
    release = lists.parent / "release"
    text = "ACETAMINOFEN MICRONIZADO EQUIVALENTE A ACETAMINOFEN 500 MG"
    add(
        release,
        "composicion",
        ("ds1", "7", "1", "mg", text),
        ("ds1", "8", "1", "mg", "BUTILHIDROXITOLUENO"),
    )

    found = look(lists)

    assert found.findings == []
    assert found.other_texts == [
        (text, "Paracetamol"),
        ("BUTILHIDROXITOLUENO", "not an active ingredient"),
    ]
    assert f"{text} -> Paracetamol" in news.report(found)


def test_a_text_that_leads_to_no_ingredient_is_told(lists: Path) -> None:
    variants = ingredients.read()[1]
    unclear = next(row for row in variants if row.flag == "unclear")
    add(lists.parent / "release", "composicion", ("ds1", "7", "1", "mg", unclear.text))

    assert told(look(lists)) == [
        ("New texts that lead to no ingredient", f"{unclear.text} (unclear)")
    ]


def test_the_ingredients_are_compared_with_the_list_given(
    lists: Path, tmp_path: Path
) -> None:
    """Without tebentafusp in the list, its text is a new ingredient again."""
    folder = tmp_path / "ingredients"
    shutil.copytree(ingredients.DEFAULT_DIR, folder)
    for name in (ingredients.INGREDIENTS, ingredients.VARIANTS):
        path = folder / name
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        path.write_text(
            "".join(line for line in lines if "tebentafusp" not in line.lower()),
            encoding="utf-8",
            newline="",
        )
    release = lists.parent / "release"
    add(release, "composicion", ("ds1", "7", "1", "mg", "TEBENTAFUSP"))

    assert look(lists).findings == []
    again = news.look(lists, lambda: release, TODAY, folder)
    assert [each.text for each in again.findings] == ["Tebentafusp: TEBENTAFUSP"]


def test_a_cum_with_no_release_for_two_months_is_said(lists: Path) -> None:
    assert look(lists, today=date(2027, 1, 20)).unread == []

    found = look(lists, today=date(2027, 1, 21))

    assert [(each.source, each.state) for each in found.unread] == [("cum", "old")]
    assert "cum" in found.read, "it was compared, although it is old"


# The FDA and INVIMA -------------------------------------------------------------


def edited(line: str, column: int, value: str) -> str:
    cells = line.split("\t")
    cells[column] = value
    return "\t".join(cells)


def nci_line(code: str) -> str:
    return next(line for line in NCI.splitlines() if f"\t{code}\t" in line)


def test_a_term_added_removed_and_changed_in_the_nci_file(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    aerosol, powder = nci_line("C42887"), nci_line("C87541")
    name = powder.split("\t")[4]
    added = edited(edited(aerosol, 3, "C999999"), 4, "TABLET, FOR A TEST")
    text = NCI.replace(powder, added).replace(
        aerosol, edited(aerosol, 4, "AEROSOL, OTHER")
    )
    serve(monkeypatch, nci=text)

    assert told(look(lists)) == [
        ("New dosage form terms of the FDA", "C999999: TABLET, FOR A TEST"),
        ("Removed dosage form terms of the FDA", f"C87541: {name}"),
        ("Changed dosage form terms of the FDA", "C42887: AEROSOL -> AEROSOL, OTHER"),
    ]


def test_a_unit_changed_in_the_nci_file(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    celsius = nci_line("C42559")
    serve(monkeypatch, nci=NCI.replace(celsius, edited(celsius, 4, "[degF]")))

    assert told(look(lists)) == [
        (
            "Changed units of the FDA",
            "C42559: Cel (degree Celsius) -> [degF] (degree Celsius)",
        )
    ]


def test_a_term_changed_on_the_fda_page(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    known = sources.read_fda_page(FDA_PAGE)[0]["C42888"]
    serve(monkeypatch, fda_page=FDA_PAGE.replace(known, "AEROSOL, NEW FOAM"))

    found = look(lists)

    assert ("fda_page", f"C42888: {known} -> AEROSOL, NEW FOAM") in [
        (each.source, each.text) for each in found.findings
    ]
    assert {each.source for each in found.findings} == {"fda_page"}


def test_a_code_changed_in_the_circular(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    changed = INVIMA.replace(">GA<", ">GZ<")
    assert changed != INVIMA
    serve(monkeypatch, invima=changed)

    assert told(look(lists)) == [("Changed codes of the circular", "GASES: GA -> GZ")]


# A source that cannot be read ---------------------------------------------------

DOWN = SourceError(("the server answered HTTP 503",))


@pytest.mark.parametrize("source", ["cum", "nci", "fda_page", "invima"])
def test_a_source_that_is_down_is_not_a_change(
    lists: Path, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    find: Callable[[], Path] = lambda: lists.parent / "release"  # noqa: E731
    if source == "cum":

        def find() -> Path:
            raise DOWN

    else:
        serve(monkeypatch, **{source: DOWN})

    found = news.look(lists, find, TODAY)

    assert found.findings == []
    assert found.unread == [Unread(source, "down", "the server answered HTTP 503")]
    assert sorted([*found.read, source]) == ["cum", "fda_page", "invima", "nci"]


def test_a_source_that_is_down_does_not_hide_the_others(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add(lists.parent / "release", "registros", ("ds1", "9", "TABLETA MASTICABLE"))
    serve(monkeypatch, nci=DOWN, fda_page=IncompleteRead(b""), invima=TimeoutError())

    found = look(lists)

    assert told(found) == [("New dosage forms", "TABLETA MASTICABLE")]
    assert [(each.source, each.state) for each in found.unread] == [
        ("nci", "down"),
        ("fda_page", "down"),
        ("invima", "down"),
    ]
    assert found.unread[2].why == "TimeoutError"


@pytest.mark.parametrize("body", ["<html>Under maintenance</html>", b"\xff\xfe\xfa"])
@pytest.mark.parametrize("source", ["nci", "fda_page", "invima"])
def test_another_page_in_place_of_the_source_is_not_a_change(
    lists: Path, monkeypatch: pytest.MonkeyPatch, source: str, body: str | bytes
) -> None:
    serve(monkeypatch, **{source: body})

    found = look(lists)

    assert found.findings == []
    assert [(each.source, each.state) for each in found.unread] == [
        (source, "unexpected")
    ]


def test_half_a_file_is_not_a_hundred_removed_terms(
    lists: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = NCI.splitlines()
    forms = [n for n, line in enumerate(lines) if "\tC54456\t" in line]
    serve(monkeypatch, nci="\n".join([*lines[: forms[20]], nci_line("C42559")]))

    found = look(lists)

    assert found.findings == []
    assert found.unread[0].state == "unexpected"
    assert "looks incomplete" in found.unread[0].why


def test_a_release_without_a_table_is_not_a_change(lists: Path) -> None:
    (lists.parent / "release" / "composicion.parquet").unlink()

    found = look(lists)

    assert found.findings == []
    assert found.unread[0].state == "unexpected"
    assert "composicion.parquet" in found.unread[0].why


def test_a_table_with_other_columns_is_not_a_change(lists: Path) -> None:
    release = lists.parent / "release"
    shutil.copy(release / "atc.parquet", release / "registros.parquet")

    assert look(lists).unread[0].state == "unexpected"


# Saying it ----------------------------------------------------------------------


def test_too_many_of_one_kind_are_one_finding() -> None:
    many = [Finding("cum", "New units", f"unit {n}", f"u{n}") for n in range(201)]
    few = [Finding("cum", "New dosage forms", "form A", "A")]

    kept = news._not_too_many([*few, *many])

    assert kept[0] == few[0]
    assert [each.key for each in kept[1:]] == ["many New units"]
    assert kept[1].text.startswith("201, too many")
    assert news._not_too_many(many[:200]) == many[:200]


def test_the_command_says_it_and_writes_it_for_the_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    found = News(
        release="data-2026-12-16",
        read=["cum"],
        findings=[
            Finding("cum", "New dosage forms", "form ÓVULO X", "ÓVULO X"),
            Finding("cum", "New dosage forms", "form Y", "Y"),
        ],
        unread=[Unread("nci", "down", "HTTP 503")],
    )
    asked: list[Path] = []

    def fake(dest: Path, find: Callable[[], Path], today: date) -> News:
        asked.extend([dest, find()])
        return found

    monkeypatch.setattr(news, "look", fake)
    out = tmp_path / "news.json"

    assert cli.main(["news", "--release", str(tmp_path), "--json", str(out)]) == 0

    assert asked == [sources.DEFAULT_DEST, tmp_path]
    assert capsys.readouterr().out.splitlines() == [
        "CUM release: data-2026-12-16",
        "New in the sources:",
        "  New dosage forms:",
        "    - ÓVULO X",
        "    - Y",
        "Could not be compared, and this is not a change:",
        "  - The NCI file of FDA terms (down): HTTP 503",
    ]
    written = json.load(io.BytesIO(out.read_bytes()))
    assert written["read"] == ["cum"]
    assert written["findings"][0]["key"] == "form ÓVULO X"
    assert written["unread"][0]["name"] == "The NCI file of FDA terms"
    assert written["other_texts"] == 0
