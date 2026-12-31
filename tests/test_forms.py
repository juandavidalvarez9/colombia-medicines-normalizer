"""One list of dosage forms, built from INVIMA's and the FDA's.

Most tests build a small list that follows every rule, break one rule and
look for the problem `forms.check` reports. The last tests check the list the
package carries.
"""

import csv
import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from colombia_medicines_normalizer import forms, sources
from colombia_medicines_normalizer.forms import Form, FormsError, Variant
from colombia_medicines_normalizer.sources import (
    CumForm,
    FdaForm,
    InvimaCode,
    InvimaForm,
)

CUM = [
    CumForm("TABLETA", 10, 20),
    CumForm("COMPRIMIDO", 2, 3),
    CumForm("CREMAS. GELES", 1, 1),
    CumForm("SOLUCION OFTALMICA", 5, 5),
]
VOCABULARY = [InvimaForm("Solución", "", "USP")]
CODES = [InvimaCode("TABLETAS", "TN"), InvimaCode("SOLUCIONES", "SH")]
FDA = [
    FdaForm("C42998", "TABLET", "TABLET"),
    FdaForm("C42986", "SOLUTION", "SOLUTION"),
    FdaForm("C28944", "CREAM", "CREAM"),
]
FORMS = [
    Form(
        "tableta", "Tableta", "cum", "cum+circular_420+fda", "TN",
        "C42998", "TABLET", "exact", "", "no",
    ),
    Form(
        "solucion", "Solución", "circular_420", "circular_420+fda", "SH",
        "C42986", "SOLUTION", "exact", "", "no",
    ),
    Form(
        "solucion-oftalmica", "Solución oftálmica", "cum", "cum", "SH",
        "C42986", "SOLUTION", "fda_broader", "", "no",
    ),
    Form("crema", "Crema", "fda", "fda", "", "C28944", "CREAM", "exact", "", "no"),
]  # fmt: skip
VARIANTS = [
    Variant("TABLETA", "cum", "tableta", "", "", "no"),
    Variant("COMPRIMIDO", "cum", "tableta", "synonym", "", "no"),
    Variant("CREMAS. GELES", "cum", "", "groups", "Cremas y geles", "no"),
    Variant("SOLUCION OFTALMICA", "cum", "solucion-oftalmica", "", "", "no"),
    Variant("Solución", "circular_420_vocabulary", "solucion", "", "", "no"),
    Variant("TABLETAS", "circular_420_codes", "tableta", "", "", "no"),
    Variant("SOLUCIONES", "circular_420_codes", "solucion", "", "", "no"),
]


def write(path: Path, kind: type, items: list[Any]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow([field.name for field in dataclasses.fields(kind)])
        writer.writerows(dataclasses.astuple(item) for item in items)


Check = Callable[..., list[str]]


@pytest.fixture
def check(tmp_path: Path) -> Check:
    """Write a small list and its sources, with changes, and check them."""

    def run(
        *,
        forms_list: list[Form] = FORMS,
        variants: list[Variant] = VARIANTS,
        cum: list[CumForm] = CUM,
        codes: list[InvimaCode] = CODES,
        fda: list[FdaForm] = FDA,
    ) -> list[str]:
        source_dir = tmp_path / "sources"
        forms_dir = tmp_path / "forms"
        source_dir.mkdir(exist_ok=True)
        forms_dir.mkdir(exist_ok=True)
        write(source_dir / "cum_dosage_forms.csv", CumForm, cum)
        write(source_dir / "invima_circular_420_vocabulary.csv", InvimaForm, VOCABULARY)
        write(source_dir / "invima_circular_420_codes.csv", InvimaCode, codes)
        write(source_dir / "fda_dosage_forms.csv", FdaForm, fda)
        write(forms_dir / forms.FORMS, Form, forms_list)
        write(forms_dir / forms.VARIANTS, Variant, variants)
        return forms.check(forms_dir, source_dir)

    return run


def changed(items: list[Any], index: int, **changes: str) -> list[Any]:
    return [
        dataclasses.replace(item, **changes) if number == index else item
        for number, item in enumerate(items)
    ]


# A list that follows every rule ------------------------------------------------


def test_a_list_that_follows_every_rule_has_no_problems(check: Check) -> None:
    assert check() == []


def test_read_returns_the_forms_and_variants_as_written(tmp_path: Path) -> None:
    write(tmp_path / forms.FORMS, Form, FORMS)
    write(tmp_path / forms.VARIANTS, Variant, VARIANTS)

    assert forms.read(tmp_path) == (FORMS, VARIANTS)


def test_read_refuses_a_file_with_other_columns(tmp_path: Path) -> None:
    write(tmp_path / forms.FORMS, Form, FORMS)
    (tmp_path / forms.VARIANTS).write_text("text,form\nTABLETA,tableta\n")

    with pytest.raises(FormsError) as error:
        forms.read(tmp_path)

    assert error.value.problems == (
        "dosage_form_variants.csv: the columns should be "
        "text, source, form, flag, note, reviewed",
    )


# The forms ---------------------------------------------------------------------


def test_an_id_is_lowercase_words_joined_by_hyphens(check: Check) -> None:
    problems = check(forms_list=changed(FORMS, 3, id="Crema topica"))

    assert "'Crema topica': the id should be lowercase words joined by hyphens" in (
        problems
    )


def test_ids_and_names_are_not_repeated(check: Check) -> None:
    repeated = [*FORMS, dataclasses.replace(FORMS[3], fda_relation="fda_broader")]

    problems = check(forms_list=repeated)

    assert "crema: the id is repeated" in problems
    assert "crema: the name 'Crema' is repeated" in problems


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("name_source", "invima", "crema: unknown name_source 'invima'"),
        ("fda_relation", "close", "crema: unknown fda_relation 'close'"),
        ("reviewed", "maybe", "crema: reviewed should be yes or no, not 'maybe'"),
    ],
)
def test_coded_fields_take_known_values(
    check: Check, field: str, value: str, problem: str
) -> None:
    assert problem in check(forms_list=changed(FORMS, 3, **{field: value}))


@pytest.mark.parametrize(
    ("relation", "codes", "problem"),
    [
        ("exact", "C42998 C28944", "exact needs one FDA code, not 2"),
        ("fda_broader", "", "fda_broader needs one FDA code, not 0"),
        ("fda_narrower", "", "fda_narrower needs at least one FDA code"),
        ("none", "C28944", "none takes no FDA code"),
    ],
)
def test_each_relation_takes_its_number_of_fda_codes(
    check: Check, relation: str, codes: str, problem: str
) -> None:
    form = changed(FORMS, 2, fda_relation=relation, fda_codes=codes)

    assert f"solucion-oftalmica: {problem}" in check(forms_list=form)


def test_fda_codes_are_fda_dosage_forms_with_their_terms(check: Check) -> None:
    unknown = changed(FORMS, 2, fda_relation="fda_narrower", fda_codes="C42986 C99999")
    problems = check(forms_list=changed(unknown, 3, fda_terms="CREMA"))

    assert "solucion-oftalmica: C99999 is not an FDA dosage form" in problems
    assert "crema: fda_terms should be 'CREAM'" in problems


def test_several_fda_terms_are_listed_in_the_order_of_their_codes(
    check: Check,
) -> None:
    narrower = changed(
        FORMS,
        2,
        fda_relation="fda_narrower",
        fda_codes="C42986 C28944",
        fda_terms="SOLUTION; CREAM",
    )

    assert check(forms_list=narrower) == []


def test_each_fda_term_matches_exactly_one_form(check: Check) -> None:
    none = changed(FORMS, 3, fda_relation="none", fda_codes="", fda_terms="")
    two = changed(FORMS, 2, fda_relation="exact", sources="cum+fda")

    assert "C28944 CREAM: no form matches it exactly" in check(forms_list=none)
    assert "C42986 SOLUTION: several forms match it exactly: solucion, " + (
        "solucion-oftalmica"
    ) in check(forms_list=two)


def test_circular_420_code_is_a_code_of_the_circular(check: Check) -> None:
    problems = check(forms_list=changed(FORMS, 2, circular_420_code="XX"))

    assert "solucion-oftalmica: 'XX' is not a code of Circular 420" in problems


def test_sources_are_the_sources_whose_texts_lead_to_the_form(check: Check) -> None:
    problems = check(forms_list=changed(FORMS, 0, sources="cum+fda"))

    assert "tableta: sources should be 'cum+circular_420+fda'" in problems


def test_the_name_comes_from_a_source_that_lists_the_form(check: Check) -> None:
    problems = check(forms_list=changed(FORMS, 2, name_source="circular_420"))

    assert (
        "solucion-oftalmica: the name comes from circular_420, "
        "which does not list this form"
    ) in problems


def test_a_form_of_the_names_of_products_says_where_it_is_written(
    check: Check,
) -> None:
    drops = Form(
        "gotas", "Gotas", "cum_names", "cum_names", "", "C42986", "SOLUTION",
        "fda_narrower", "Lo dicen 300 nombres de productos del CUM", "yes",
    )  # fmt: skip

    assert check(forms_list=[*FORMS, drops]) == []
    without = dataclasses.replace(drops, note="")
    assert "gotas: a form that only the names of products say needs a note" in check(
        forms_list=[*FORMS, without]
    )


def test_a_form_that_no_source_lists_is_refused(check: Check) -> None:
    lost = changed(FORMS, 2, fda_relation="fda_broader", sources="", name_source="fda")
    no_text = [v for v in VARIANTS if v.form != "solucion-oftalmica"]

    assert "solucion-oftalmica: no source lists this form" in check(
        forms_list=lost, variants=no_text, cum=CUM[:3]
    )


# The variants ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("source", "sismed", "sismed 'COMPRIMIDO': unknown source 'sismed'"),
        ("flag", "rare", "cum 'COMPRIMIDO': unknown flag 'rare'"),
        ("reviewed", "", "cum 'COMPRIMIDO': reviewed should be yes or no, not ''"),
    ],
)
def test_variant_fields_take_known_values(
    check: Check, field: str, value: str, problem: str
) -> None:
    assert problem in check(variants=changed(VARIANTS, 1, **{field: value}))


def test_a_variant_leads_to_a_form_of_the_list(check: Check) -> None:
    problems = check(variants=changed(VARIANTS, 1, form="pildora"))

    assert "cum 'COMPRIMIDO': unknown form 'pildora'" in problems


def test_only_a_text_that_groups_several_forms_may_lead_to_none(
    check: Check,
) -> None:
    problems = check(variants=changed(VARIANTS, 1, form=""))

    assert "cum 'COMPRIMIDO': no form; only a text flagged groups may have none" in (
        problems
    )
    assert check(variants=changed(VARIANTS, 2, form="tableta")) == [], (
        "a text that groups forms may lead to the form that covers them"
    )


def test_every_text_of_the_sources_has_exactly_one_variant(check: Check) -> None:
    problems = check(
        variants=[*VARIANTS[:1], *VARIANTS[2:], VARIANTS[4]],
        cum=[*CUM, CumForm("GOMAS", 1, 1)],
    )

    assert "cum 'COMPRIMIDO': no variant for this text of the source" in problems
    assert "cum 'GOMAS': no variant for this text of the source" in problems
    assert "circular_420_vocabulary 'Solución': the text has 2 variants" in problems


def test_a_variant_of_a_text_the_source_no_longer_has_is_refused(
    check: Check,
) -> None:
    problems = check(cum=CUM[1:])

    assert "cum 'TABLETA': the source no longer has this text" in problems


def test_texts_that_read_the_same_lead_to_the_same_form(check: Check) -> None:
    # Case, accents, spacing and a final period do not make another text.
    same = Variant("Solución oftálmica.", "cum", "solucion", "", "", "no")
    problems = check(variants=[*VARIANTS, same], cum=[*CUM, CumForm(same.text, 1, 1)])

    assert (
        "'SOLUCION OFTALMICA': texts that read the same lead to different forms: "
        "solucion, solucion-oftalmica"
    ) in problems


def test_a_form_has_the_code_the_circular_gives_its_text(check: Check) -> None:
    problems = check(variants=changed(VARIANTS, 6, form="tableta"))

    assert problems == ["tableta: circular_420_code should be SH, as for 'SOLUCIONES'"]


def test_key_reads_texts_without_case_accents_spacing_or_final_period() -> None:
    assert forms.key("  Cápsula de Liberación   Retardada del fármaco. ") == (
        "CAPSULA DE LIBERACION RETARDADA DEL FARMACO"
    )


# The list the package carries ----------------------------------------------------


def test_the_package_list_follows_every_rule() -> None:
    assert forms.check() == []


def test_the_package_list_covers_every_fda_term_once() -> None:
    package_forms, _variants = forms.read(forms.DEFAULT_DIR)
    fda: list[FdaForm] = sources.read_list(sources.DEFAULT_DEST, "fda_dosage_forms.csv")

    exact = sorted(f.fda_codes for f in package_forms if f.fda_relation == "exact")
    assert exact == sorted(row.code for row in fda)


@pytest.mark.parametrize(
    ("text", "form"),
    [
        ("LOCION", "suspension-topica"),
        ("POMADA", "unguento-topico"),
        ("SOLUCION PARA USO TRANSDERMICO(PARCHE)", "sistema-transdermico"),
        ("CÁPSULA BLANDA TWIST OFF", "capsula-blanda"),
        (
            "TABLETA CON CUBIERTA ENTERICA CON PELICULA",
            "tableta-con-cubierta-enterica-de-liberacion-retardada",
        ),
        ("SUSPENSION PARA INHALACION", "suspension-para-inhalacion"),
        ("TABLETA VAGINAL", "tableta-vaginal"),
        (
            "TABLETA CON CUBIERTA ENTERICA(GRAGEA)",
            "tableta-con-cubierta-enterica-de-liberacion-retardada",
        ),
        (
            "TABLETAS CON O SIN RECUBRIMIENTO QUE NO MODIFIQUEN LA LIBERACIÓN "
            "DEL FARMACO",
            "tableta",
        ),
    ],
)
def test_the_package_list_keeps_what_the_review_decided(text: str, form: str) -> None:
    _forms, variants = forms.read(forms.DEFAULT_DIR)

    assert [(v.form, v.reviewed) for v in variants if v.text == text] == [(form, "yes")]


def test_the_documentation_counts_the_reviewed_texts() -> None:
    _forms, variants = forms.read(forms.DEFAULT_DIR)
    reviewed = [variant for variant in variants if variant.reviewed == "yes"]
    root = Path(__file__).parent.parent
    count = f"{len(reviewed)} of the {len(variants)} texts"

    for name in ("README.md", "docs/data-card.md", "CHANGELOG.md"):
        assert count in (root / name).read_text(encoding="utf-8")
