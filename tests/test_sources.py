"""The sources of forms, units, ingredients and brands: as published, with their origin.

The INVIMA, FDA and NCI copies in tests/data/sources were downloaded on
GitHub's servers on 2026-12-09 and cut to the parts the reader uses.
"""

import csv
import io
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import duckdb
import pytest
from colombia_medicines_catalog.sql import quote_text

from colombia_medicines_normalizer import sources
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.sources import (
    CumAtc,
    CumForm,
    CumIngredient,
    CumProduct,
    CumUnit,
    FdaForm,
    FdaUnit,
    InvimaCode,
    InvimaForm,
    SourceError,
)

DATA = Path(__file__).parent / "data" / "sources"
INVIMA = (DATA / "invima_circular_420.html").read_text(encoding="utf-8")
FDA_PAGE = (DATA / "fda_dosage_forms.html").read_text(encoding="utf-8")
NCI = (DATA / "nci_spl_subsets.txt").read_text(encoding="utf-8")
NCI_HEADER = NCI.splitlines()[0]


# The INVIMA circular -----------------------------------------------------------


def test_invima_vocabulary_has_each_form_as_published() -> None:
    vocabulary, _codes = sources.read_invima_circular(INVIMA)

    assert len(vocabulary) == 30
    assert vocabulary[0] == InvimaForm(
        name="Gas",
        synonyms="Gases medicinales",
        citation=(
            "SWARBRIDE A., BOYLAN. Editores BUERKI ROBERT, HIGBY GREGORY. "
            "ENCICLOPEDY OF PHARMACEUTICAL TECHNOLOGY. VOL 7. Págs. 299-339. "
            "History of Dosage Forms and Basic Preparations"
        ),
    )
    assert [form.name for form in vocabulary[-3:]] == ["Tiras", "Implantes", "Sistemas"]


def test_a_source_cell_across_two_columns_is_the_source_not_a_synonym() -> None:
    # Forms with no synonyms have one cell under "Sinónimos" and "Fuente".
    vocabulary, _codes = sources.read_invima_circular(INVIMA)
    solution = next(form for form in vocabulary if form.name == "Solución")

    assert solution.synonyms == ""
    assert solution.citation.startswith("USP 29 NF 24.")


def test_definitions_are_not_kept() -> None:
    vocabulary, _codes = sources.read_invima_circular(INVIMA)

    assert not any("Definición omitida" in str(form) for form in vocabulary)


def test_invima_codes_are_read_in_order() -> None:
    _vocabulary, codes = sources.read_invima_circular(INVIMA)

    assert len(codes) == 34
    assert codes[0] == InvimaCode(name="GASES", code="GA")
    assert codes[20] == InvimaCode(name="TABLETA MASTICABLE", code="TM")
    assert codes[-1] == InvimaCode(name="S. DISPOSITIVOS INTRAUTERINOS", code="DI")


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (("Sin&oacute;nimos", "Sinonimias"), "no table of dosage forms"),
        (("TABLA FINAL DE FORMAS", "TABLA DE FORMAS"), "no table of codes"),
        ((">TM<", ">TABLETA<"), "'TABLETA' is not a two-letter code"),
        ((">TD<", ">TM<"), "the code 'TM' appears twice"),
    ],
)
def test_a_changed_circular_is_refused(change: tuple[str, str], problem: str) -> None:
    changed = INVIMA.replace(*change)
    assert changed != INVIMA

    with pytest.raises(SourceError) as raised:
        sources.read_invima_circular(changed)

    assert any(problem in line for line in raised.value.problems), raised.value


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # A form with one cell more than the header.
        (
            ">Gases medicinales<br/></SPAN></td>",
            ">Gases medicinales<br/></SPAN></td><td>extra</td>",
        ),
        # A code with a third cell.
        (">GA</SPAN></td>", ">GA</SPAN></td><td>extra</td>"),
    ],
)
def test_a_row_that_does_not_fit_is_refused(old: str, new: str) -> None:
    changed = INVIMA.replace(old, new, 1)
    assert changed != INVIMA

    with pytest.raises(SourceError, match="row 2 of the"):
        sources.read_invima_circular(changed)


def test_a_table_inside_a_cell_adds_no_rows_of_its_own() -> None:
    nested = "<table><tr><td>XX</td><td>YY</td></tr></table>"
    changed = INVIMA.replace(">GA</SPAN>", f">GA{nested}</SPAN>", 1)

    # Its text joins the cell it is in, which then holds no two-letter code.
    with pytest.raises(SourceError, match="'GA XX YY' is not a two-letter code"):
        sources.read_invima_circular(changed)


# The FDA and the NCI ------------------------------------------------------------


def test_fda_page_has_each_term_with_its_code_and_its_date() -> None:
    terms, content_date = sources.read_fda_page(FDA_PAGE)

    assert len(terms) == 158
    assert terms["C42887"] == "AEROSOL"
    assert terms["C43003"] == "WAFER"
    assert content_date == date(2022, 2, 3)


def test_fda_page_without_a_date_still_gives_its_terms() -> None:
    page = FDA_PAGE.replace("Content current as of:", "Updated:")

    terms, content_date = sources.read_fda_page(page)

    assert len(terms) == 158
    assert content_date is None


def test_fda_page_without_terms_is_refused() -> None:
    with pytest.raises(SourceError, match="no dosage form terms"):
        sources.read_fda_page("<html><body><table></table></body></html>")


def test_nci_file_gives_only_the_dosage_form_subset() -> None:
    terms = sources.read_nci_subset(NCI)

    assert len(terms) == 168
    assert terms["C42998"] == "TABLET"
    assert "C38193" not in terms  # BUCCAL, a route of administration


def test_nci_file_with_other_columns_is_refused() -> None:
    changed = NCI.replace(NCI_HEADER, NCI_HEADER.replace("Source PT", "Preferred"))

    with pytest.raises(SourceError, match="columns"):
        sources.read_nci_subset(changed)


def test_nci_file_without_the_subset_is_refused() -> None:
    with pytest.raises(SourceError, match="C54456"):
        sources.read_nci_subset(NCI_HEADER + "\n")


def test_nci_file_with_a_repeated_code_is_refused() -> None:
    tablet = next(line for line in NCI.splitlines() if "\tC42998\t" in line)

    with pytest.raises(SourceError, match="the code C42998 appears twice"):
        sources.read_nci_subset(NCI + tablet + "\n")


def test_fda_forms_say_where_each_term_appears() -> None:
    forms = sources.fda_forms(
        sources.read_nci_subset(NCI), sources.read_fda_page(FDA_PAGE)[0]
    )

    assert len(forms) == 168
    by_code = {form.code: form for form in forms}
    assert by_code["C42998"] == FdaForm("C42998", "TABLET", "TABLET")
    # Only in the NCI file, which is newer than the page.
    assert by_code["C87541"] == FdaForm("C87541", "POWDER, LYOPHILIZED", "")
    # Spelled two ways.
    assert by_code["C17423"] == FdaForm("C17423", "DRUG DELIVERY SYSTEM", "SYSTEM")
    assert [form.nci_term for form in forms][:2] == ["AEROSOL", "AEROSOL, FOAM"]


def test_a_term_only_on_the_page_is_kept() -> None:
    forms = sources.fda_forms({}, {"C99999": "NEW FORM"})

    assert forms == [FdaForm("C99999", "", "NEW FORM")]


def test_nci_file_gives_the_fda_ucum_units_in_order_of_their_code() -> None:
    units = sources.read_nci_units(NCI)

    assert len(units) == 61
    assert FdaUnit("C48579", "[iU]", "INTERNATIONAL UNITS") in units
    assert FdaUnit("C28253", "mg", "MILLIGRAM") in units
    assert [unit.ucum for unit in units] == sorted(unit.ucum for unit in units)


def test_nci_file_without_the_ucum_subset_is_refused() -> None:
    forms_only = "\n".join(
        line for line in NCI.splitlines() if "\tC168632\t" not in line
    )

    with pytest.raises(SourceError, match="C168632"):
        sources.read_nci_units(forms_only)


def test_nci_file_with_a_repeated_unit_is_refused() -> None:
    gram = next(line for line in NCI.splitlines() if "\tC48155\t" in line)

    with pytest.raises(SourceError, match="the code C48155 appears twice"):
        sources.read_nci_units(NCI + gram + "\n")


# The CUM ------------------------------------------------------------------------


def make_release(folder: Path) -> Path:
    """A release with the tables the forms and units are read from."""
    folder.mkdir(parents=True)
    with duckdb.connect() as connection:
        connection.execute(
            "COPY (SELECT * FROM (VALUES "
            "('ds1', '1', 'TABLETA'), ('ds1', '2', 'TABLETA'), "
            "('ds2', '1', 'CREMA TOPICA'), ('ds2', '3', NULL), "
            "('ds2', '4', 'TABLETA')) "
            "AS t(source_dataset, expediente, formafarmaceutica)) "
            f"TO {quote_text((folder / 'registros.parquet').as_posix())}"
        )
        connection.execute(
            "COPY (SELECT * FROM (VALUES "
            "('ds1', '1', '1', 'IBUFEN'), ('ds1', '1', '2', 'IBUFEN'), "
            "('ds1', '2', '1', 'IBUFEN'), ('ds2', '1', '1', 'IBUFEN'), "
            "('ds2', '3', '1', NULL)) "
            "AS t(source_dataset, expediente, consecutivocum, producto)) "
            f"TO {quote_text((folder / 'presentaciones.parquet').as_posix())}"
        )
        connection.execute(
            "COPY (SELECT * FROM (VALUES "
            "('ds1', '1', '1', 'mg', 'IBUPROFENO'), "
            "('ds1', '1', '2', 'mg', 'IBUPROFENO'), "
            "('ds1', '2', '1', 'mg', 'Ibuprofeno'), "
            "('ds2', '1', '1', 'MG', 'IBUPROFENO'), "
            "('ds2', '3', '1', NULL, 'EXCESO 6.0%'), "
            "('ds2', '4', '1', 'IU', NULL)) "
            "AS t(source_dataset, expediente, consecutivocum, unidadmedida, "
            "principioactivo)) "
            f"TO {quote_text((folder / 'composicion.parquet').as_posix())}"
        )
        connection.execute(
            "COPY (SELECT * FROM (VALUES "
            "('ds1', '1', '1', 'M01AE01', 'IBUPROFENO'), "
            "('ds1', '1', '2', 'M01AE01', 'IBUPROFENO'), "
            "('ds1', '2', '1', 'M01AE01', 'IBUPROFENO'), "
            "('ds2', '1', '1', 'V08AA05', 'OTRO ACIDO')) "
            "AS t(source_dataset, expediente, consecutivocum, atc, "
            "descripcionatc)) "
            f"TO {quote_text((folder / 'atc.parquet').as_posix())}"
        )
    (folder / "manifest.json").write_text(
        json.dumps({"snapshot": "2026-11-16"}), encoding="utf-8"
    )
    (folder / "SHA256SUMS").write_text(
        "aa  registros.parquet\nbb  presentaciones.parquet\ncc  atc.parquet\n"
        "dd  composicion.parquet\n",
        encoding="utf-8",
    )
    return folder


def test_cum_forms_are_counted_by_registration_and_presentation(
    tmp_path: Path,
) -> None:
    forms, without_form = sources.cum_forms(make_release(tmp_path / "release"))

    # A registration with no presentation still counts.
    assert forms == [
        CumForm("TABLETA", registrations=3, presentations=3),
        CumForm("CREMA TOPICA", registrations=1, presentations=1),
    ]
    assert without_form == 1


def test_cum_units_are_counted_by_component_and_registration(
    tmp_path: Path,
) -> None:
    units, without_unit = sources.cum_units(make_release(tmp_path / "release"))

    # Each spelling is its own unit: "MG" is not merged with "mg".
    assert units == [
        CumUnit("mg", components=3, registrations=2),
        CumUnit("IU", components=1, registrations=1),
        CumUnit("MG", components=1, registrations=1),
    ]
    assert without_unit == 1


def test_cum_ingredients_are_counted_as_written(tmp_path: Path) -> None:
    texts, without_text = sources.cum_ingredients(make_release(tmp_path / "release"))

    held_out = {number: int(sources.held_out(number)) for number in "123"}
    assert texts == [
        # The same number in two datasets is two registrations.
        CumIngredient("IBUPROFENO", 3, 2, 2 * held_out["1"]),
        CumIngredient("EXCESO 6.0%", 1, 1, held_out["3"]),
        CumIngredient("Ibuprofeno", 1, 1, held_out["2"]),
    ]
    assert without_text == 1


def test_cum_ingredients_need_the_composition_table(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    (release / "composicion.parquet").unlink()

    with pytest.raises(SourceError, match=r"composicion\.parquet"):
        sources.cum_ingredients(release)


def test_cum_products_come_with_the_texts_of_their_ingredients(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sources, "held_out", lambda _number: False)
    products, apart = sources.cum_products(make_release(tmp_path / "release"))

    # Two presentations of one registration count once.
    assert products == [
        CumProduct("IBUFEN", "IBUPROFENO", 2, 0),
        CumProduct("IBUFEN", "Ibuprofeno", 1, 0),
    ]
    assert apart == 0


def test_cum_products_count_the_registrations_held_out(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")

    products, apart = sources.cum_products(release)

    assert sources.held_out("1")
    assert products == [
        CumProduct("IBUFEN", "IBUPROFENO", 2, 2),
        CumProduct("IBUFEN", "Ibuprofeno", 1, 0),
    ]
    assert apart == 2


def test_cum_products_need_the_composition_table(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    (release / "composicion.parquet").unlink()

    with pytest.raises(SourceError, match=r"composicion\.parquet"):
        sources.cum_products(release)


def test_cum_atc_says_which_texts_the_name_of_the_code_names(tmp_path: Path) -> None:
    rows = sources.cum_atc(make_release(tmp_path / "release"))

    assert sources.held_out("1")
    assert rows == [
        CumAtc("EXCESO 6.0%", "", "", 1, int(sources.held_out("3"))),
        CumAtc("IBUPROFENO", "M01AE01", "IBUPROFENO", 1, 1),
        CumAtc("IBUPROFENO", "V08AA05", "", 1, 1),
        CumAtc("Ibuprofeno", "M01AE01", "Ibuprofeno", 1, 0),
    ]


def test_cum_atc_needs_the_table_of_codes(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    (release / "atc.parquet").unlink()

    with pytest.raises(SourceError, match=r"atc\.parquet"):
        sources.cum_atc(release)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("GABAPENTIN", "GABAPENTINA 300 MG"),
        ("SODIO CLORURO", "CLORURO DE SODIO"),
        ("TRIHEXIFENIDIL", "TRIHEXIFENIDILO CLORHIDRATO"),
        # The salt of the name does not have to be in the text.
        ("MIDAZOLAM MALEATO", "MIDAZOLAM"),
        # Words written together, a letter that is missing and two swapped.
        ("CLORHEXIDINA", "CLORHEXIDINAGLUCONATO"),
        ("ACETILCISTEINA", "ACETIL CISTEINA"),
        ("METOCLOPRAMIDA", "METOCLORPAMIDA HCL METOCLOPAMIDA"),
        ("ALPRAZOLAM", "ALPARZOLAM"),
        ("TOCOFEROL (VIT E)", "ALFA TOCOFEROL"),
    ],
)
def test_the_name_of_a_code_names_its_substance(name: str, text: str) -> None:
    assert sources.names_text(name, text)


@pytest.mark.parametrize(
    ("name", "text"),
    [
        # A group and a combination name no substance.
        ("OTRAS VACUNAS VIRALES", "VACUNA"),
        ("AMLODIPINO Y DIURETICOS", "AMLODIPINO"),
        # A shared salt or word is not enough.
        ("POTASIO CLORURO", "CLORURO DE SODIO"),
        ("CEFALEXINA", "CEFADROXILO"),
        ("INSULINA GLARGINA", "INSULINA HUMANA"),
        # Short names are not corrected.
        ("TACRINA", "TAURINA"),
        ("", "IBUPROFENO"),
    ],
)
def test_the_name_of_a_code_does_not_name_another_substance(
    name: str, text: str
) -> None:
    assert not sources.names_text(name, text)


@pytest.mark.parametrize(
    "texts",
    [[], ["IBUPROFENO"], ["ZINC", "IODO; YODO", "A;B"], ["CALCIO;", "ZINC"]],
)
def test_joined_texts_split_back(texts: list[str]) -> None:
    assert sources.split_texts(sources.join_texts(texts)) == texts


def test_a_registration_is_always_on_the_same_side() -> None:
    # The split is published, so it can never change.
    assert sources.held_out("19900008")
    assert sources.held_out("19900010")
    assert not sources.held_out("19900000")
    assert not sources.held_out("19900001")
    held_out = sum(sources.held_out(str(number)) for number in range(10_000))
    assert 0.19 < held_out / 10_000 < 0.21


def test_cum_forms_are_read_from_a_folder_with_a_quote_in_its_name(
    tmp_path: Path,
) -> None:
    forms, _without_form = sources.cum_forms(make_release(tmp_path / "O'Brien"))

    assert [form.form for form in forms] == ["TABLETA", "CREMA TOPICA"]


def test_cum_units_are_read_from_a_folder_with_a_quote_in_its_name(
    tmp_path: Path,
) -> None:
    units, _without_unit = sources.cum_units(make_release(tmp_path / "O'Brien"))

    assert [unit.unit for unit in units] == ["mg", "IU", "MG"]


def test_cum_units_need_the_composition_table(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    (release / "composicion.parquet").unlink()

    with pytest.raises(SourceError, match=r"composicion\.parquet"):
        sources.cum_units(release)


def test_cum_forms_need_the_two_tables(tmp_path: Path) -> None:
    release = make_release(tmp_path / "release")
    (release / "presentaciones.parquet").unlink()

    with pytest.raises(SourceError, match=r"presentaciones\.parquet"):
        sources.cum_forms(release)


def test_latest_release_is_the_newest_published_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from colombia_medicines_catalog import fetch

    calls: list[tuple[Path, str | None]] = []

    def latest_published(cache: Path, token: str | None = None) -> fetch.Fetched:
        calls.append((cache, token))
        return fetch.Fetched(tmp_path, "data-2026-11-16", downloaded=False)

    monkeypatch.setattr(fetch, "latest_published", latest_published)

    assert sources.latest_release("secret") == tmp_path
    assert calls == [(fetch.cache_dir(), "secret")]


def test_latest_release_says_why_there_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    from colombia_medicines_catalog import fetch

    def latest_published(cache: Path, token: str | None = None) -> fetch.Fetched:
        raise fetch.FetchError(("GitHub could not be reached",))

    monkeypatch.setattr(fetch, "latest_published", latest_published)

    with pytest.raises(SourceError, match="GitHub could not be reached"):
        sources.latest_release(None)


# Downloads ----------------------------------------------------------------------


class Response(io.BytesIO):
    def __enter__(self) -> "Response":
        return self


def opener(*answers: bytes | Exception) -> tuple[list[str], Callable[..., Any]]:
    """An opener that gives `answers` in turn and logs each request."""
    asked: list[str] = []
    queue: Iterator[bytes | Exception] = iter(answers)

    def open_url(request: urllib.request.Request, timeout: float) -> Response:
        asked.append(request.full_url)
        assert request.get_header("User-agent", "").startswith(
            "colombia-medicines-normalizer/"
        )
        assert timeout > 0
        answer = next(queue)
        if isinstance(answer, Exception):
            raise answer
        return Response(answer)

    return asked, open_url


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", code, "error", {}, io.BytesIO())  # type: ignore[arg-type]


def test_download_returns_the_body() -> None:
    asked, open_url = opener(b"body")

    body = sources.download("https://example.org/a", open_url=open_url, pause=0)

    assert body == b"body"
    assert asked == ["https://example.org/a"]


def test_download_tries_again_after_a_server_error() -> None:
    asked, open_url = opener(http_error(503), urllib.error.URLError("reset"), b"ok")

    assert sources.download("https://example.org/a", open_url=open_url, pause=0) == (
        b"ok"
    )
    assert len(asked) == 3


def test_download_stops_at_a_missing_page() -> None:
    asked, open_url = opener(http_error(404))

    with pytest.raises(SourceError, match="HTTP 404"):
        sources.download("https://example.org/a", open_url=open_url, pause=0)
    assert len(asked) == 1


def test_download_gives_up_after_three_attempts() -> None:
    errors = [urllib.error.URLError(f"timeout {n}") for n in range(3)]
    _asked, open_url = opener(*errors)

    with pytest.raises(SourceError, match=r"3 attempts.*timeout 2"):
        sources.download("https://example.org/a", open_url=open_url, pause=0)


# Building the files -------------------------------------------------------------

RETRIEVED = datetime(2026, 12, 9, 3, 51, tzinfo=UTC)


def fake_downloads(monkeypatch: pytest.MonkeyPatch, nci: str = NCI) -> None:
    bodies = {
        sources.INVIMA_URL: INVIMA.encode(),
        sources.FDA_PAGE_URL: FDA_PAGE.encode(),
        sources.NCI_URL: nci.encode(),
    }
    monkeypatch.setattr(sources, "download", lambda url: bodies[url])
    monkeypatch.setattr(sources, "now", lambda: RETRIEVED)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_build_writes_each_list_and_where_it_came_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")

    report = sources.build(tmp_path / "out", release)

    out = tmp_path / "out"
    assert report.rows == {
        "invima_circular_420_vocabulary.csv": 30,
        "invima_circular_420_codes.csv": 34,
        "fda_dosage_forms.csv": 168,
        "cum_dosage_forms.csv": 2,
        "fda_units.csv": 61,
        "cum_units.csv": 3,
        "cum_ingredients.csv": 3,
        "cum_products.csv": 2,
        "cum_atc.csv": 4,
    }
    assert read_csv(out / "invima_circular_420_codes.csv")[0] == {
        "name": "GASES",
        "code": "GA",
    }
    assert read_csv(out / "cum_dosage_forms.csv")[0] == {
        "form": "TABLETA",
        "registrations": "3",
        "presentations": "3",
    }
    manifest = json.loads((out / "sources.json").read_text(encoding="utf-8"))
    assert manifest["invima_circular_420"] == {
        "url": sources.INVIMA_URL,
        "retrieved_at": "2026-12-09T03:51:00Z",
        "bytes": len(INVIMA.encode()),
        "sha256": sources.sha256(INVIMA.encode()),
    }
    assert manifest["fda_dosage_forms_page"]["content_date"] == "2022-02-03"
    assert manifest["nci_spl_subsets"]["subsets"] == ["C54456", "C168632"]
    assert manifest["cum"] == {
        "release": "data-2026-11-16",
        "sha256": {
            "registros.parquet": "aa",
            "presentaciones.parquet": "bb",
            "composicion.parquet": "dd",
            "atc.parquet": "cc",
        },
        "registrations_without_form": 1,
        "components_without_unit": 1,
        "components_without_ingredient": 1,
        "registrations_held_out": 2,
    }
    assert read_csv(out / "cum_units.csv")[0] == {
        "unit": "mg",
        "components": "3",
        "registrations": "2",
    }
    assert read_csv(out / "fda_units.csv")[0] == {
        "code": "C66832",
        "ucum": "1",
        "name": "1*",
    }
    assert manifest["files"] == report.rows


def test_files_are_the_same_on_every_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)

    sources.build(tmp_path / "out", make_release(tmp_path / "release"))

    for path in (tmp_path / "out").iterdir():
        data = path.read_bytes()
        assert b"\r" not in data, path.name
        assert data.endswith(b"\n"), path.name
        data.decode("utf-8")


def test_build_reports_every_source_it_cannot_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forms_only = "\n".join(
        line for line in NCI.splitlines() if "\tC168632\t" not in line
    )
    bodies = {
        sources.INVIMA_URL: b"<html></html>",
        sources.FDA_PAGE_URL: b"<html></html>",
        sources.NCI_URL: forms_only.encode(),
    }
    monkeypatch.setattr(sources, "download", lambda url: bodies[url])
    release = make_release(tmp_path / "release")
    (release / "registros.parquet").unlink()
    (release / "composicion.parquet").unlink()

    with pytest.raises(SourceError) as raised:
        sources.build(tmp_path / "out", release)

    assert [problem.split(":")[0] for problem in raised.value.problems] == [
        "INVIMA",
        "INVIMA",
        "FDA",
        "NCI",
        "CUM",
        "CUM",
        "CUM",
        "CUM",
        "CUM",
    ]
    assert not (tmp_path / "out").exists()


def test_retrieval_time_is_now_in_utc() -> None:
    assert sources.now().tzinfo is UTC


def test_check_finds_no_change_in_files_just_built(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    sources.build(tmp_path / "out", release)

    assert sources.check(tmp_path / "out", release) == []


def test_check_names_each_list_that_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    sources.build(tmp_path / "out", release)
    # A term that is only in the NCI file, not on the FDA page.
    powder = next(line for line in NCI.splitlines() if "\tC87541\t" in line)
    fake_downloads(monkeypatch, NCI.replace(powder + "\n", ""))

    changes = sources.check(tmp_path / "out", release)

    assert changes == ["fda_dosage_forms.csv: 1 row removed"]


def test_check_reports_changed_columns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    sources.build(tmp_path / "out", release)
    codes = tmp_path / "out" / "invima_circular_420_codes.csv"
    codes.write_text(
        codes.read_text(encoding="utf-8").replace("name,code", "nombre,codigo"),
        encoding="utf-8",
    )

    assert sources.check(tmp_path / "out", release) == [
        "invima_circular_420_codes.csv: columns changed"
    ]


def test_check_reports_rows_in_another_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    sources.build(tmp_path / "out", release)
    codes = tmp_path / "out" / "invima_circular_420_codes.csv"
    header, first, second, *rest = codes.read_text(encoding="utf-8").splitlines()
    codes.write_text("\n".join([header, second, first, *rest]) + "\n", encoding="utf-8")

    assert sources.check(tmp_path / "out", release) == [
        "invima_circular_420_codes.csv: rows reordered"
    ]


def test_check_reports_a_list_that_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    sources.build(tmp_path / "out", release)
    (tmp_path / "out" / "cum_dosage_forms.csv").unlink()

    assert sources.check(tmp_path / "out", release) == ["cum_dosage_forms.csv: missing"]


def test_read_list_returns_the_rows_build_wrote(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_downloads(monkeypatch)
    sources.build(tmp_path / "out", make_release(tmp_path / "release"))

    cum = sources.read_list(tmp_path / "out", "cum_dosage_forms.csv")
    codes = sources.read_list(tmp_path / "out", "invima_circular_420_codes.csv")

    assert cum[0] == CumForm(form="TABLETA", registrations=3, presentations=3)
    assert codes[0] == InvimaCode(name="GASES", code="GA")
    assert len(codes) == 34


def test_read_list_refuses_a_list_with_other_columns(tmp_path: Path) -> None:
    (tmp_path / "invima_circular_420_codes.csv").write_text(
        "nombre,codigo\nGASES,GA\n", encoding="utf-8"
    )

    with pytest.raises(SourceError) as raised:
        sources.read_list(tmp_path, "invima_circular_420_codes.csv")

    assert raised.value.problems == (
        "invima_circular_420_codes.csv: the columns should be name, code",
    )


def test_committed_lists_are_listed_in_their_manifest() -> None:
    manifest = json.loads(
        (sources.DEFAULT_DEST / "sources.json").read_text(encoding="utf-8")
    )

    for name, rows in manifest["files"].items():
        assert len(read_csv(sources.DEFAULT_DEST / name)) == rows, name


# The command line ---------------------------------------------------------------


def test_cli_sources_writes_the_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")

    code = main(["sources", "--release", str(release), "--dest", str(tmp_path / "o")])

    assert code == 0
    assert capsys.readouterr().out.splitlines() == [
        f"Wrote the sources to {tmp_path / 'o'}:",
        "  invima_circular_420_vocabulary.csv  30 rows",
        "  invima_circular_420_codes.csv       34 rows",
        "  fda_dosage_forms.csv                168 rows",
        "  cum_dosage_forms.csv                2 rows",
        "  fda_units.csv                       61 rows",
        "  cum_units.csv                       3 rows",
        "  cum_ingredients.csv                 3 rows",
        "  cum_products.csv                    2 rows",
        "  cum_atc.csv                         4 rows",
    ]


def test_cli_sources_check_says_when_the_lists_are_current(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    dest = tmp_path / "o"
    main(["sources", "--release", str(release), "--dest", str(dest)])
    capsys.readouterr()

    code = main(["sources", "--check", "--release", str(release), "--dest", str(dest)])

    assert code == 0
    assert capsys.readouterr().out == "The sources are up to date.\n"


def test_cli_sources_check_fails_when_a_list_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    dest = tmp_path / "o"
    main(["sources", "--release", str(release), "--dest", str(dest)])
    (dest / "invima_circular_420_codes.csv").write_text("name,code\n", encoding="utf-8")
    capsys.readouterr()

    code = main(["sources", "--check", "--release", str(release), "--dest", str(dest)])

    assert code == 1
    assert capsys.readouterr().out.splitlines() == [
        "The sources changed:",
        "  - invima_circular_420_codes.csv: 34 rows added",
        "Run `colnorm sources` and commit the result.",
    ]


def test_cli_sources_reports_a_source_it_cannot_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_downloads(monkeypatch, nci=NCI_HEADER + "\n")
    release = make_release(tmp_path / "release")

    code = main(["sources", "--release", str(release), "--dest", str(tmp_path / "o")])

    assert code == 1
    out = capsys.readouterr().out
    assert out.startswith("The sources could not be read:\n  - ")
    assert "C54456" in out
    assert not (tmp_path / "o").exists()


def test_cli_sources_downloads_the_newest_release_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_downloads(monkeypatch)
    release = make_release(tmp_path / "release")
    asked: list[str | None] = []

    def latest(token: str | None) -> Path:
        asked.append(token)
        return release

    monkeypatch.setattr(sources, "latest_release", latest)
    monkeypatch.setenv("GITHUB_TOKEN", "secret")

    assert main(["sources", "--dest", str(tmp_path / "o")]) == 0
    assert asked == ["secret"]
