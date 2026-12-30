"""Tests of the rules that read the form. The texts are not of the labelled set."""

import pytest

from colombia_medicines_normalizer import forms
from colombia_medicines_normalizer.form_rules import Reader, apart
from colombia_medicines_normalizer.strengths import spaced


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(forms.read()[0])


@pytest.mark.parametrize(
    ("text", "form"),
    [
        ("LORATADINA 10 MG TABLETAS", "tableta"),
        ("LORATADINA 10 MG COMPRIMIDOS", "tableta"),
        ("CLARITROMICINA 500 MG TABLETAS RECUBIERTAS.", "tableta-recubierta"),
        ("CLARITROMICINA 500 MG TABLETASRECUBIERTAS", "tableta-recubierta"),
        ("MARCA GRAGEAS", "tableta-recubierta"),
        ("ALBENDAZOL SUSPENSION", "suspension"),
        ("ALBENDAZOL SUSPENSION ORAL", "suspension-oral"),
        ("CIPROFLOXACINO SOLUCION OFTALMICA", "solucion-oftalmica"),
        ("CEFRADINA INYECTABLE 1 G", "inyectable"),
        ("DICLOFENACO TABLETAS RETARD", "tableta-de-liberacion-prolongada"),
        # The list has no "emulsion oftálmica": the closest that adds nothing.
        ("MARCA EMULSION OFTALMICA", "emulsion"),
    ],
)
def test_the_form_that_the_text_says(reader: Reader, text: str, form: str) -> None:
    assert reader.read(apart(spaced(text))).form == form


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("LORATADINA 10 MG", "not_written"),
        ("LORATADINA AMPOLLAS 10 MG", "only_a_container"),
        ("LORATADINA GOTAS", "not_in_list"),
        ("LORATADINA PARA INFUSION", "not_in_list"),
    ],
)
def test_a_missing_form_says_why(reader: Reader, text: str, reason: str) -> None:
    found = reader.read(apart(spaced(text)))
    assert (found.form, found.reason) == ("", reason)


def test_two_forms_are_compared_by_what_they_say(reader: Reader) -> None:
    assert reader.compare("tableta", "tableta") == "same"
    assert reader.compare("tableta", "tableta-recubierta") == "says less"
    assert reader.compare("tableta-recubierta", "tableta") == "says more"
    assert reader.compare("tableta", "jarabe") == "different"
    assert reader.compare("tableta", "no-such-form") == "different"


def test_a_plain_form_of_the_list_leads_to_itself(reader: Reader) -> None:
    # The rules read the name of a form as the form, or as one that says as much.
    for id in ("tableta", "capsula", "crema", "jarabe", "gel", "ovulo", "locion"):
        name = next(form.name for form in forms.read()[0] if form.id == id)
        assert reader.read(apart(spaced(name))).form == id
