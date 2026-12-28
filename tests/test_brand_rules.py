"""How the rules read the brand in the name of a product.

Every name here is in the CUM or is a small change of one that is. The other
products are the ones that show which words are companies.
"""

import pytest

from colombia_medicines_normalizer.brand_rules import Product, Reader

INGREDIENTS = (
    "AMLODIPINO LOSARTAN IBUPROFENO NAPROXENO CLORFENIRAMINA HIALURONATO SODIO "
    "HIDROCLOROTIAZIDA TELMISARTAN CARBONATO CALCIO MAGNESIO VITAMINA ALUMINIO"
)
# "DISPENSARIA" is written next to four different ingredients: it is a company.
OTHERS = [
    Product(f"{name} DISPENSARIA 50 MG TABLETAS", (name,))
    for name in ("AMLODIPINO", "LOSARTAN", "IBUPROFENO", "NAPROXENO")
]


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(OTHERS, INGREDIENTS.split())


@pytest.mark.parametrize(
    ("name", "ingredient", "brand"),
    [
        # The strength, the form and the pack are not the brand.
        ("NORVAS® 10 MG TABLETAS", "AMLODIPINO BESILATO", "NORVAS"),
        ("CONVERTAL D 100", "LOSARTAN POTASICO", "CONVERTAL D"),
        ("ZENIBE ® 10 MG + 40 MG TABLETAS RECUBIERTAS", "EZETIMIBA", "ZENIBE"),
        ("UNGUENTO ALMIPRO 40", "OXIDO DE ZINC", "ALMIPRO"),
        # The words that tell two products of a brand apart are.
        ("ADORLAN® FORTE", "DICLOFENACO", "ADORLAN FORTE"),
        ("MICARDIS ® PLUS COMPRIMIDOS80 / 12.5 MG", "TELMISARTAN", "MICARDIS PLUS"),
        ("DOLEX NIÑOS JARABE", "ACETAMINOFEN", "DOLEX NINOS"),
        ("SITAZIT-M® 50 MG/850 MG TABLETAS", "METFORMINA", "SITAZIT-M"),
        # The CUM leaves out spaces.
        ("LYVELSACOMPRIMIDOS RECUBIERTOS", "CLOPIDOGREL", "LYVELSA"),
        ("ARTRICLOX15 MG TABLETAS", "MELOXICAM", "ARTRICLOX"),
        ("EFRIMELJARABE", "BROMHEXINA", "EFRIMEL"),
        # The brand before, after or beside the ingredient.
        ("STRIZOLIN CEFAZOLINA 1 G.", "CEFAZOLINA", "STRIZOLIN"),
        ("HIALURONATO DE SODIO EUFLEXXA®", "HIALURONATO DE SODIO", "EUFLEXXA"),
        ("FLUOXETINA 20 MG (PRAGMATEN 20 MG)", "FLUOXETINA", "PRAGMATEN"),
        ("APO-IBUPROFEN 400 MG TABLETAS", "IBUPROFENO", "APO-IBUPROFEN"),
        ("ALLPARNITAZOXANIDA 500 MG", "NITAZOXANIDA", "ALLPAR"),
        ("RAINFOREST VALERIANA", "VALERIANA", "RAINFOREST"),
        # The route and the pack end it too, in Spanish or in English.
        ("MIGRAGESIN SUBCUTANEO", "SUMATRIPTAN", "MIGRAGESIN"),
        ("G-MET G-TABS", "METFORMINA", "G-MET"),
        ("DRISTAN SINUS CAPLETS", "IBUPROFENO", "DRISTAN SINUS"),
        ("APRONAX\u00ae LIQUID-GELS", "NAPROXENO", "APRONAX"),
        ("FRAGMIN\u00ae 10000 UIANTI FACTOR - XA / 0.4 ML", "DALTEPARINA", "FRAGMIN"),
        ("POMADA MONTA\u00d1A", "ACIDO SALICILICO", "MONTANA"),
        # A company is not part of the brand.
        ("SUPRADYN ROCHE TABLETAS", "VITAMINA A", "SUPRADYN"),
        ("PROCAPS NEUKIN® 3.0 MG", "PRAMIPEXOL", "NEUKIN"),
        ("NEXT GL GENOMMA LAB®", "IBUPROFENO", "NEXT GL"),
        # Common words may come before the brand.
        ("INYECCION DE TRAVASOL 8.5%", "ALANINA", "TRAVASOL"),
        ("LAGENIL ®EMULSION TOPICA", "CROTAMITON", "LAGENIL"),
        ("WOMAINGEL\u00b4S®", "CLOTRIMAZOL", "WOMAINGELS"),
    ],
)
def test_a_name_with_a_brand(
    reader: Reader, name: str, ingredient: str, brand: str
) -> None:
    assert reader.read(Product(name, (ingredient,))) == brand


@pytest.mark.parametrize(
    ("name", "ingredient"),
    [
        ("IBUPROFENO 800 MG TABLETAS RECUBIERTAS", "IBUPROFENO"),
        # With the company in place of a brand.
        ("IBUPROFENO MK 200 MG GRAGEAS.", "IBUPROFENO"),
        ("NAPROXENO DISPENSARIA 250 MG", "NAPROXENO SODICO"),
        ("FLUTICASONA PROPIONATOSANDOZ ® 250 MCG", "FLUTICASONA PROPIONATO"),
        # Misspelled, in another language or with two ingredients.
        ("NAPROXEN 250 MG", "NAPROXENO"),
        ("BETAHISTINE 8 MG TABLETAS", "BETAHISTINA"),
        ("TELMISARTAN HCT 80-12.5 MG", "TELMISARTAN HIDROCLOROTIAZIDA"),
        # What the product is, not a brand.
        ("ALCOHOL ANTISEPTICO 70%", "ALCOHOL ETILICO"),
        ("VITAMINA B-12 INYECTABLE", "CIANOCOBALAMINA"),
        ("SUERO FISIOLOGICO", "CLORURO DE SODIO"),
        ("ANTIGRIPAL CAPSULA", "ACETAMINOFEN"),
        ("SULFATO DE MAGNESIO 20 % (POLVO)", "SULFATO DE MAGNESIO"),
        ("LEUCOCYTE LABELLING KIT EQUIPO DE LEUCOCITOS", "FLUORURO ESTANOSO"),
        ("HUMAN RABIES IMMUNOGLOBULIN", "INMUNOGLOBULINA HUMANA"),
        ("", "IBUPROFENO"),
    ],
)
def test_a_name_without_a_brand(reader: Reader, name: str, ingredient: str) -> None:
    assert reader.read(Product(name, (ingredient,))) == ""


def test_a_word_beside_few_ingredients_is_no_company() -> None:
    reader = Reader(OTHERS[:3], INGREDIENTS.split())

    assert "DISPENSARIA" not in reader.companies
    assert "MK" in reader.companies


def test_the_same_word_can_be_a_brand_with_other_ingredients(reader: Reader) -> None:
    # The ingredients decide: "CALCIO" is no brand of a product with calcium.
    assert reader.read(Product("CALCIOMAX", ("CARBONATO DE CALCIO",))) == "CALCIOMAX"
    assert reader.read(Product("CALCIO", ("CARBONATO DE CALCIO",))) == ""
