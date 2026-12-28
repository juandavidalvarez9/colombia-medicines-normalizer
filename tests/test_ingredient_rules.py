"""How the rules read a text of the CUM that names an active ingredient.

Every text here is in the CUM or is a small change of one that is. The
vocabulary is a small one, with the words the rest of the CUM would give.
"""

import pytest

from colombia_medicines_normalizer.ingredient_rules import (
    Reader,
    Split,
    plain,
    squash,
    vocabulary,
)

COMMON = (
    "QUETIAPINA FUMARATO EQUIVALENTE A BASE",
    "AMLODIPINO BESILATO METOPROLOL SUCCINATO TARTRATO",
    "CLORHIDRATO DE METFORMINA CIPROFLOXACINO CLINDAMICINA FOSFATO",
    "CARBONATO DE CALCIO CLORURO DE SODIO SULFATO FERROSO HIERRO ZINC OXIDO",
    "RIBOFLAVINA PIRIDOXINA TIAMINA VITAMINA PALMITATO ACETATO ACIDO ASCORBICO",
    "AMPICILINA SODICA SULBACTAM SODICO OLMESARTAN HIDROCLOROTIAZIDA",
    "IBUPROFENO ESOMEPRAZOL MAGNESICO ALENDRONICO VALPROICO ACETAMINOFEN",
)


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(vocabulary((text, 100) for text in COMMON))


# The hard cases of the proposal ---------------------------------------------------


def test_the_reference_can_be_another_salt(reader: Reader) -> None:
    split = reader.read("METOPROLOL SUCCINATO EQUIVALENTE A METOPROLOL TARTRATO")

    assert split.name == "METOPROLOL"
    assert split.salt == "SUCCINATO"
    assert split.reference == "METOPROLOL TARTRATO"


@pytest.mark.parametrize(
    "text",
    [
        "EXCESO 6.0%",
        "SABOR FRAMBUESA OLEOSOLUBLE",
        "CROSCARMELOSA SODICA",
        "DIOXIDO DE TITANIO E171 (OPADRY 03B34190 ROSADO)",
    ],
)
def test_an_excipient_is_not_an_active_ingredient(reader: Reader, text: str) -> None:
    split = reader.read(text)

    assert (split.name, split.flag) == ("", "not_active")


def test_a_text_that_contradicts_itself_is_flagged_and_not_solved(
    reader: Reader,
) -> None:
    split = reader.read("RIBOFLAVINA 98% (EQUIVALENTE A 3.4 MG DE VITAMINA B12)")

    assert (split.name, split.flag) == ("", "contradiction")
    assert split.note == "RIBOFLAVINA es la vitamina B2, y el texto dice B12"


def test_glued_words_are_taken_apart(reader: Reader) -> None:
    split = reader.read("QUETIAPINA FUMARATOEQUIVALENTEAQUETIAPINA")

    assert split == Split(
        name="QUETIAPINA",
        declared="QUETIAPINA FUMARATO",
        salt="FUMARATO",
        reference="QUETIAPINA",
    )


# The salt -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "name", "salt"),
    [
        ("BESILATO DE AMLODIPINO", "AMLODIPINO", "BESILATO"),
        ("AMLODIPINO BESILATO", "AMLODIPINO", "BESILATO"),
        ("METFORMINA HCL", "METFORMINA", "CLORHIDRATO"),
        ("METFORMINAHCL", "METFORMINA", "CLORHIDRATO"),
        ("METFORMINA (COMO CLORHIDRATO)", "METFORMINA", "CLORHIDRATO"),
        ("AMPICILINA SODICA ESTERIL", "AMPICILINA", "SODICO"),
        ("ESOMEPRAZOL MAGNESICO TRIHIDRATO", "ESOMEPRAZOL", "MAGNESICO"),
        ("CLINDAMICINA FOSFATO", "CLINDAMICINA", "FOSFATO"),
        ("ALENDRONATO MONOSODICO TRIHIDRATO", "ACIDO ALENDRONICO", "SODICO"),
        ("VALPROATO DE SODIO", "ACIDO VALPROICO", "SODICO"),
        ("VITAMINA A PALMITATO", "VITAMINA A", "PALMITATO"),
    ],
)
def test_the_salt_is_not_part_of_the_name(
    reader: Reader, text: str, name: str, salt: str
) -> None:
    split = reader.read(text)

    assert (split.name, split.salt) == (name, salt)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("CARBONATO DE CALCIO EQUIVALENTE A CALCIO", "CARBONATO DE CALCIO"),
        ("CALCIO (CARBONATO DE CALCIO)", "CARBONATO DE CALCIO"),
        ("CLORURO DE SODIO", "CLORURO DE SODIO"),
        ("CLORURO SODICO", "CLORURO DE SODIO"),
        ("SULFATO FERROSO ANHIDRO EQUIVALENTE A HIERRO", "SULFATO FERROSO"),
        ("FERROSO SULFATO", "SULFATO FERROSO"),
        ("HIERRO COMO SULFATO FERROSO", "SULFATO FERROSO"),
        ("ZINC (EQUIVALENTE A 17 MG DE OXIDO DE ZINC)", "OXIDO DE ZINC"),
    ],
)
def test_a_mineral_is_named_by_its_compound(
    reader: Reader, text: str, name: str
) -> None:
    split = reader.read(text)

    assert (split.name, split.salt) == (name, "")


# The amounts ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "amounts"),
    [
        (
            "AMLODIPINO BESILATO 6.94 MG EQUIVALENTE A AMLODIPINO",
            ("6.94", "mg", "declared"),
        ),
        (
            "AMLODIPINO BESILATO EQUIVALENTE A 5 MG DE AMLODIPINO",
            ("5", "mg", "reference"),
        ),
        (
            "AMLODIPINO BESILATO 6,94 MG EQUIVALENTE A 5000 MCG DE AMLODIPINO",
            ("6.94; 5000", "mg; ug", "both"),
        ),
        ("IBUPROFENO 85%", ("", "", "")),
        ("VITAMINA A 5000 UI", ("5000", "[iU]", "declared")),
    ],
)
def test_an_amount_says_which_side_it_measures(
    reader: Reader, text: str, amounts: tuple[str, str, str]
) -> None:
    split = reader.read(text)

    assert (split.stated_amount, split.stated_unit, split.amount_of) == amounts


# Misspellings ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("CLINDAMIICINA", "CLINDAMICINA"),  # one letter more
        ("CLINDMICINA", "CLINDAMICINA"),  # one letter less
        ("CLINDAMIZINA", "CLINDAMICINA"),  # another letter
        ("CLINDAMCIINA", "CLINDAMICINA"),  # two letters swapped
    ],
)
def test_a_rare_word_one_letter_from_a_common_one_is_a_typo(
    reader: Reader, text: str, name: str
) -> None:
    split = reader.read(text)

    assert (split.name, split.flag) == (name, "typo")
    assert split.note == f"El CUM escribe {text}"


def test_another_ending_is_no_typo(reader: Reader) -> None:
    split = reader.read("CLINDAMICINE")

    assert (split.name, split.flag) == ("CLINDAMICINA", "")


@pytest.mark.parametrize("name", ["CLONDAMOCINA", "INULINA"])
def test_a_word_that_is_only_alike_stays(name: str) -> None:
    reader = Reader(vocabulary([("CLINDAMICINA INSULINA", 100)]))

    assert reader.read(name).name == name


def test_a_word_near_two_common_ones_stays() -> None:
    reader = Reader(vocabulary([("CEFAZOLINA NAFAZOLINA", 100)]))

    assert reader.read("ZEFAZOLINA").name == "CEFAZOLINA"
    assert reader.read("NEFAZOLINA").name == "NEFAZOLINA"


# Several ingredients, or none -------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "AMPICILINA + SULBACTAM",
        "AMPICILINA SODICA + SULBACTAM SODICO (2:1)",
        "OLMESARTAN MEDOXOMILO 40 MG + HIDROCLOROTIAZIDA 12.5 MG",
        "CARBONATO DE CALCIO Y OXIDO DE ZINC",
    ],
)
def test_a_text_with_several_ingredients_leads_to_none(
    reader: Reader, text: str
) -> None:
    split = reader.read(text)

    assert (split.name, split.flag) == ("", "groups")
    assert split.note.startswith("Nombra varios principios: ")


def test_a_carrier_is_not_a_second_ingredient(reader: Reader) -> None:
    split = reader.read("METFORMINA CLORHIDRATO + ESTEARATO DE MAGNESIO 0.5%")

    assert (split.name, split.flag) == ("METFORMINA", "")


@pytest.mark.parametrize("text", ["COMO SULFATO MONOHIDRATO", "CLORURO", "MG"])
def test_a_text_without_a_name_is_unclear(reader: Reader, text: str) -> None:
    split = reader.read(text)

    assert (split.name, split.flag) == ("", "unclear")
    assert split.note


# Vitamins, vaccines and extracts ------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("VITAMINA B 12", "VITAMINA B12"),
        ("VITAMINAB12", "VITAMINA B12"),
        ("VIT. B12", "VITAMINA B12"),
        ("VITAMINAE ACETATO", "VITAMINA E"),
        ("PIRIDOXINA CLORHIDRATO (VITAMINA B6)", "PIRIDOXINA"),
        ("B/BRISBANE/60/2008- VIRUS ANALOGO", "VIRUS DE LA INFLUENZA B"),
        (
            "VIRUS DE VARICELA ATENUADO VIVO. CEPA OKA",
            "VIRUS DE VARICELA ATENUADO VIVO",
        ),
        (
            "VIRUS DE POLIO INACTIVADO TIPO 1 (CEPA MAHONEY)",
            "VIRUS DE POLIO INACTIVADO TIPO 1",
        ),
        ("EXTRACTO FLUIDO DE BOLDO AL 20%", "EXTRACTO FLUIDO DE BOLDO"),
        ("GINKGO BILOBA EXTRACTO SECO", "EXTRACTO DE GINKGO BILOBA"),
    ],
)
def test_weak_groups_of_the_first_prototype(
    reader: Reader, text: str, name: str
) -> None:
    assert reader.read(text).name == name


# What the review of 200 texts asked for ----------------------------------------------


@pytest.fixture(scope="module")
def wide() -> Reader:
    """A reader that also knows the words of the texts of the review."""
    words = (
        "FLUTICASONA PROPIONATO FUROATO HIDROGENO PEROXIDO ERITROMICINA PENICILINA",
        "GENTAMICINA SULFATO CEFTRIAXONA BUPIVACAINA LEVOBUPIVACAINA CONESTAT ALFA",
        "PRAVASTATINA SODICA HEPATITIS VIRUS ANTICUERPOS GINKGO BILOBA EXTRACTO",
        "HIDROXIDO POLIMALTOSADO COMPLEJO ANFOTERICINA HESPERIDINA CHALCONA METIL",
        "DICLOFENACO DIETILAMINA OMEGA ACIDOS PEGFILGRASTIM INMUNOGLOBULINA HUMANA",
        "ANTIRRABICA ACEITE AJO GADOVERSETAMIDA GADOLINIO OXCARBAZEPINA ALBUMINA",
        "PROTEINA PLASMA CEFAZOLINA LACTOSA BIOTINA YODURO SODIO POTASIO SILDENAFILO",
        "FACTOR TOXOIDE DIFTERICO LISINA PURIFICADO ESTREPTOMICINA CITRATO COBRE",
    )
    return Reader(vocabulary((text, 100) for text in (*COMMON, *words)))


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("ANTICUERPOS HEPATITIS A (AL MENOS)", "ANTICUERPOS HEPATITIS A"),
        ("BLÍSTER 1*: FLUTICASONA FUROATO MICRONIZADO", "FLUTICASONA"),
        ("PEROXIDO DE HIDROGENO50% P/ P", "PEROXIDO DE HIDROGENO"),
        ("UN VIAL CONTIENE 2.100 UNIDADES DE CONESTAT ALFA.", "CONESTAT ALFA"),
        ("VIAL 2 (SOLUCION ESTERIL): GENTAMICINA", "GENTAMICINA"),
        ("PRAVASTATINA SODICA BP100%", "PRAVASTATINA"),
        ("COMPLEJO DE HIDRÓXIDO DE HIERRO POLIMALTOSADO III",
         "HIDROXIDO DE HIERRO III POLIMALTOSADO"),
        ("ANFOTERICINA B 100.0 MG EN COMPLEJO CON COLESTEROL SULFATO",
         "ANFOTERICINA B"),
        ("METIL CHALCONA DE HESPERIDINA COMO FRACCIÓN FLAVONOIDE",
         "METIL CHALCONA DE HESPERIDINA"),
        ("GIINKO BILOBA EXTRACTO SECO", "EXTRACTO DE GINKGO BILOBA"),
        ("ACIDOS OMEGA 3 AL 60%", "OMEGA 3"),
        ("VITAMINA E NATURAL E-567 EQUIVALENTE AVITAMINA E 100 U.I.", "VITAMINA E"),
        ("VITAMINA D (VITAMINA D3 TIPO 100 CWS)", "VITAMINA D3"),
        ("VITAMINA D COMO VITAMINA D3", "VITAMINA D3"),
        ("VITAMINA D32000 UI", "VITAMINA D3"),
        ("PEGFILGRASTIM-CBQV", "PEGFILGRASTIM"),
        ("FRAGMENTOS F(AB')2 DE LA INMUNOGLOBULINA ANTIRRABICA",
         "INMUNOGLOBULINA ANTIRRABICA"),
        ("ACEITE DE AJO MACERADO", "ACEITE DE AJO"),
        ("EXTRACTO DE AJO PY102", "EXTRACTO DE AJO"),
        ("TOXOIDE DIFTERICO PURIFICADO Y ADSORBIDO", "TOXOIDE DIFTERICO"),
        ("AMINOACIDOS", ""),
    ],
)  # fmt: skip
def test_what_is_not_the_substance_leaves_the_name(
    wide: Reader, text: str, name: str
) -> None:
    assert wide.read(text).name == name


@pytest.mark.parametrize(
    "text",
    [
        "BUPIVACAINA (L) CLORHIDRATO ANHIDRA",
        "BUPIVACAINALEVOGIRACLORHIDRATO ANHIDRA",
    ],
)
def test_the_left_handed_form_has_its_own_name(wide: Reader, text: str) -> None:
    split = wide.read(text)

    assert (split.name, split.salt) == ("LEVOBUPIVACAINA", "CLORHIDRATO")


@pytest.mark.parametrize(
    ("text", "name", "salt"),
    [
        ("GENTAMICINA BASE (EN FORMA DE SULFATO)", "GENTAMICINA", "SULFATO"),
        ("AMPICILINA (EN FORMA DE SAL SODICA)", "AMPICILINA", "SODICO"),
        ("CEFTRIAXONA(EN FORMA DE CEFTRIAXONA DISODICA)", "CEFTRIAXONA", "DISODICO"),
        ("ERITROMICINA ETIL SUCCINATO", "ERITROMICINA", "ETILSUCCINATO"),
        ("QUETIAPINE FUMARATE", "QUETIAPINA", "FUMARATO"),
        ("DICLOFENACO DIETIL AMONIO", "DICLOFENACO", "DIETILAMINA"),
        ("FLUTICASONA 17-PROPIONATO", "FLUTICASONA", "PROPIONATO"),
        ("METFORMINA CLORHIIDRATO", "METFORMINA", "CLORHIDRATO"),
        ("LISINA (ACETATO DE LISINA)", "LISINA", "ACETATO"),
        ("ESOMEPRAZOL MAGNESIO TRIHIDRATO", "ESOMEPRAZOL", "MAGNESICO"),
        # The sodium is of an excipient, too far from the name.
        (
            "IBUPROFENO (IBUPROFENO 85% + CELULOSA 6% + CROSCARMELOSA SODICA 3%)",
            "IBUPROFENO",
            "",
        ),
    ],
)
def test_the_salt_can_be_in_other_words(
    wide: Reader, text: str, name: str, salt: str
) -> None:
    split = wide.read(text)

    assert (split.name, split.salt) == (name, salt)


@pytest.mark.parametrize(
    ("text", "reference"),
    [
        ("PROPIONATO DE FLUTICASONA EQUIVALENTE A 50 MCG POR DOSIS", ""),
        ("PENICILINA G SODICA EQUIVALENTE A PENCILINA G", "PENICILINA G"),
        ("PENICILINA G SODICA EQUIVALENTE A PENICILINA", "PENICILINA"),
    ],
)
def test_the_reference_is_a_substance_spelled_like_the_name(
    wide: Reader, text: str, reference: str
) -> None:
    split = wide.read(text)

    assert split.reference == reference
    assert split.name == ("FLUTICASONA" if not reference else "PENICILINA G")


@pytest.mark.parametrize(
    ("text", "amount", "unit"),
    [
        ("GENTAMICINA (675.000 - 832. 500 IU) 7.5- 9", "675.000 - 832.500", "[iU]"),
        ("AMLODIPINO BESILATO 6. 945 MG", "6.945", "mg"),
        ("AMLODIPINO BESILATO 11. 8 MG", "11.8", "mg"),
        ("GADOVERSETAMIDA EQUIVALENTE A 0.5 MMOL GADOLINIO/ML", "0.5", "mmol"),
        ("PENICILINA G SODICA 5'000.000 U.I.", "5.000.000", "[iU]"),
    ],
)
def test_an_amount_is_read_whole(
    wide: Reader, text: str, amount: str, unit: str
) -> None:
    split = wide.read(text)

    assert (split.stated_amount, split.stated_unit) == (amount, unit)


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("YODURO DE SODIO (131I) 37 - 5500 MBQ", "YODURO DE SODIO I-131"),
        ("I 131 COMO YODURO DE SODIO", "YODURO DE SODIO I-131"),
        ("YODURO DE SODIO NA 131I", "YODURO DE SODIO I-131"),
        ("YODURO DE SODIO", "YODURO DE SODIO"),
    ],
)
def test_radioactive_iodine_is_not_the_salt_of_the_diet(
    wide: Reader, text: str, name: str
) -> None:
    assert wide.read(text).name == name


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("PROTEINA PLASMATICA CON 96% DE ALBUMINA HUMANA", "ALBUMINA HUMANA"),
        (
            "PROTEINA DE PLASMA HUMANO DE LA CUAL INMUNOGLOBULINA 95%",
            "INMUNOGLOBULINA HUMANA",
        ),
        ("PROTEINA S ACTIVIDAD (12-38UI)", "PROTEINA S HUMANA"),
    ],
)
def test_a_protein_of_the_plasma_is_named(wide: Reader, text: str, name: str) -> None:
    assert wide.read(text).name == name


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("BIOTIN", "BIOTINA"),
        ("POTASSIUM CHLORIDE", "CLORURO DE POTASIO"),
        ("STREPTOMICINA", "ESTREPTOMICINA"),
        ("COPPER CITRATE", "CITRATO DE COBRE"),
    ],
)
def test_an_english_name_is_read_in_spanish(wide: Reader, text: str, name: str) -> None:
    assert wide.read(text).name == name


def test_two_letters_only_correct_a_long_word(wide: Reader) -> None:
    long, short = wide.read("OXACAEBAZEPINA"), wide.read("CEFTAROLINA")

    assert (long.name, long.flag) == ("OXCARBAZEPINA", "typo")
    # Another antibiotic, two letters away from "CEFAZOLINA".
    assert (short.name, short.flag) == ("CEFTAROLINA", "")


def test_a_code_stands_for_what_the_text_says_it_is(wide: Reader) -> None:
    assert wide.read("TAK -390 MR EQUIVALENTE A GENTAMICINA").name == "GENTAMICINA"


def test_a_word_is_not_taken_apart_into_letters(wide: Reader) -> None:
    assert wide.read("GALACTOSA").name == "GALACTOSA"


@pytest.mark.parametrize(
    ("text", "name", "salt"),
    [
        ("BOLSA DE GRANUDIAL AF 00: CLORURO DE SODIO", "CLORURO DE SODIO", ""),
        ("PARTE A: CLORURO DE SODIO", "CLORURO DE SODIO", ""),
        ("CLORURO DE SODIO 2H2OION SODIO 134 MMOL/L", "CLORURO DE SODIO", ""),
        ("SULFATO DE POTASIO GRADO REACTIVO", "SULFATO DE POTASIO", ""),
        ("PENICILINA G CLEMIZOL", "PENICILINA G", "CLEMIZOL"),
        ("GENTAMICINA HIDROCLORHIDRATO", "GENTAMICINA", "CLORHIDRATO"),
        ("GENTAMICINA (COMO SOLVATO ACETONICO)", "GENTAMICINA", ""),
        ("INSULINA GLARGINA EQUIVALENTE A INSULINA", "INSULINA GLARGINA", ""),
        ("INMUNOGLOBULINA SEROGRUPO A", "INMUNOGLOBULINA SEROGRUPO A", ""),
        ("CERTOLIZUMABPEGOL", "CERTOLIZUMAB PEGOL", ""),
        ("EXTRACTOSECODEHOJASDEMELISA", "EXTRACTO SECO DE HOJAS DE MELISA", ""),
        ("EXTRACTOSECODEMELISA", "EXTRACTO SECO DE MELISA", ""),
        ("VIRUSDE POLIOMIELITIS", "VIRUS DE POLIOMIELITIS", ""),
    ],
)
def test_what_the_single_texts_of_the_cum_ask_for(
    wide: Reader, text: str, name: str, salt: str
) -> None:
    split = wide.read(text)

    assert (split.name, split.salt) == (name, salt)


def test_the_isotope_of_the_molybdate_stays_in_the_name(wide: Reader) -> None:
    assert wide.read("MOLIBDATO DE SODIO").name == "MOLIBDATO DE SODIO"
    for text in ("MOLIBDATO DE SODIO 99MO", "MOLIBDATO (99MO) DE SODIO"):
        assert wide.read(text).name == "MOLIBDATO DE SODIO MO-99"


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("ETINILESTRADIOL. MICRO20", "ETINILESTRADIOL"),
        ("LACTOBACILLUS ACIDOPHILUS. LIOFILIZADO EN LECHE MANITADA",
         "LACTOBACILLUS ACIDOPHILUS"),
        ("COLISTIMETATO SODICO 384.61 MG EQUIVALENTE A COLISTINA 150 MG",
         "COLISTIMETATO DE SODIO"),
        ("COLISTIMETHATE SODIUM", "COLISTIMETATO DE SODIO"),
    ],
)  # fmt: skip
def test_what_the_second_review_asked_for(wide: Reader, text: str, name: str) -> None:
    split = wide.read(text)

    assert (split.name, split.salt) == (name, "")


def test_acetil_is_a_misspelling_only_in_cefuroxime(wide: Reader) -> None:
    ester = wide.read("CEFUROXIMA ACETIL EQUIVALENTE A CEFUROXIMA BASE")

    assert (ester.name, ester.salt, ester.flag) == ("CEFUROXIMA", "AXETILO", "typo")
    assert wide.read("ACETIL CISTEINA").flag == ""
    assert wide.read("BENZOIL-METRONIDAZOL").salt == "BENZOATO"


@pytest.mark.parametrize(
    ("text", "name", "salt"),
    [
        ("PELLETS DE ESOMEPRAZOL MAGNÉSICO TRIHIDRATO22.5% CON CUBIERTA ENTÉRICA",
         "esomeprazol", "MAGNESICO"),
        ("DL-ALFATOCOFERIL ACETATO/VITAMINA E SINTETICA", "alfa tocoferol", "ACETATO"),
        ("CLAVULANATO DE POTASIO + SYLOID 1:1 EQUIVALENTE A ACIDO CLAVULANICO",
         "acido clavulanico", "POTASICO"),
        ("DEXAMETASONA FOSFATO DE SODIO", "dexametasona", "FOSFATO SODICO"),
        ("SUMATRIPTAN (CONTIENE SUCCINATO DE SUMATRIPTAN 70 MG)", "sumatriptan",
         "SUCCINATO"),
        ("LOSARTAN SAL MONO-POTASICA", "losartan", "POTASICO"),
        # Two forms of the same acid: no single salt.
        ("ACIDO ASCORBICO 218 MG + ASCORBATO DE SODIO 317 MG", "acido ascorbico", ""),
        ("MEZCLA ESTERIL DE CEFEPIMA CLORHIDRATO Y L-ARGININA", "cefepima", ""),
        # The sulfate and the bisulfate are not the same salt.
        ("CLOPIDOGREL SULFATO DE HIDROGENO", "clopidogrel", ""),
        # The salt is part of the name, or the name is the compound.
        ("BUTIL BROMURO DE HIOSCINA", "butilbromuro de hioscina", ""),
        ("CITRATO DE COBRE", "citrato de cobre", ""),
        ("MONONITRATO DE GLUCOSA", "glucosa", ""),
        ("IBUPROFENO", "ibuprofeno", ""),
    ],
)  # fmt: skip
def test_the_salt_next_to_the_name(
    wide: Reader, text: str, name: str, salt: str
) -> None:
    assert wide.salt_beside(text, name) == salt


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("DORZOLAMIDA HCL22.248 MG", "22.248"),
        ("ATORVASTATINA EQUIVALENTE A20.00 MG DE ATORVASTATINA", "20.00"),
        ("OMEPRAZOL MICROGRANULOS 8.5% -235.29 MG", "235.29"),
        ("ATROPINA SULFATO 1. 0266 MG", "1.0266"),
        ("ACICLOVIR 203. 97 MGEQUIVALENTE A ACICLOVIR", "203.97"),
        # Only a piece of the number can be read, so there is no amount.
        ("CLOPIDOGREL BISULFATO 98 .00 MG", ""),
    ],
)
def test_an_amount_is_never_cut_at_its_decimal_point(
    wide: Reader, text: str, amount: str
) -> None:
    assert wide.read(text).stated_amount == amount


def test_a_short_medicine_is_never_corrected_into_another() -> None:
    reader = Reader(vocabulary([("TAURINA", 100), ("ACETATO", 100)]))
    medicine, salt = reader.read("TACRINA"), reader.read("TAURINA ACETADO")

    # One letter away, and another medicine.
    assert (medicine.name, medicine.flag) == ("TACRINA", "")
    assert (salt.name, salt.salt, salt.flag) == ("TAURINA", "ACETATO", "typo")


# Pieces ---------------------------------------------------------------------------


def test_plain_and_squash_leave_what_texts_share() -> None:
    assert plain("  Ácido  fólico® ") == "ACIDO FOLICO"
    assert squash("L-Ácido fólico, 5 mg.") == "LACIDOFOLICO5MG"


def test_vocabulary_counts_registrations_and_not_repetitions() -> None:
    assert vocabulary([("A de A", 2), ("De B", 3)]) == {"A": 2, "DE": 5, "B": 3}
