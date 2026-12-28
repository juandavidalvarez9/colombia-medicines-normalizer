"""Rules that read the brand in the name of a product of the CUM.

INVIMA writes in one field the brand, the strength and the form: "NORVAS ® 10
MG TABLETAS". Many products have no brand: their name is the ingredient, alone
or with the company that sells it, as in "AMLODIPINO MK 5 MG". `Reader.read`
gives the brand, or nothing when the name has none.

A brand keeps the words that tell its products apart, such as FORTE or HCT,
because the ingredients often change with them. It leaves out the strength, the
form and the pack.
"""

import re
from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from colombia_medicines_normalizer.ingredient_rules import SALTS, plain

# Words -------------------------------------------------------------------------

# The form, the pack, the route and how to use the product: the brand ends here.
FORMS = frozenset(
    """
    TABLETA TABLETAS TABLET TABLETS TABS TAB COMPRIMIDO COMPRIMIDOS COMP CAPSULA
    CAPSULAS CAPSULE CAPSULES CAPS CAP GRAGEA GRAGEAS PASTILLA PASTILLAS TROCISCOS
    PILDORAS LAMINAS POLVO POLVOS POWDER GRANULOS GRANULADO GRANULADOS GRANULADA
    GRANULADAS SOBRE SOBRES SACHET SACHETS SOLUCION SOLUCIONES SOLUTION SUSPENSION
    SUSPENSIONES JARABE JARABES SYRUP ELIXIR GOTAS DROPS EMULSION INYECCION
    INYECTABLE INYECTABLES INJECTION INJECTABLE INY AMPOLLA AMPOLLAS AMP AMPOLLETAS
    VIAL VIALES FRASCO FRASCOS FCO JERINGA JERINGAS PRELLENADA PRELLENADAS PRECARGADA
    PRECARGADAS PLUMA CARTUCHO CARTUCHOS LIOFILIZADO LIOFILIZADA LIOFILIZADOS LIOF
    INFUSION PERFUSION CONCENTRADO CONCENTRADA CREMA CREMAS CREAM UNGUENTO UNGUENTOS
    UNG OINTMENT POMADA GEL GELES JALEA LOCION LOCIONES LOTION PASTA ESPUMA CHAMPU
    CHAMPOO SHAMPOO JABON LINIMENTO TINTURA ACEITE OVULO OVULOS SUPOSITORIO
    SUPOSITORIOS ENEMA PARCHE PARCHES IMPLANTE IMPLANTES AEROSOL INHALADOR
    INHALACION INHALADORA INHALAR NEBULIZACION NEBULIZAR SPRAY ATOMIZADOR COLIRIO
    COLUTORIO ENJUAGUE GARGARISMO DUCHA EFERVESCENTE EFERVESCENTES EFERVECENTES
    EFERVECENTE MASTICABLE MASTICABLES DISPERSABLE DISPERSABLES ORODISPERSABLE
    ORODISPERSABLES SUBLINGUAL SUBLINGUALES RECUBIERTA RECUBIERTAS RECUBIERTO
    RECUBIERTOS CUBIERTA CUBIERTAS LACADAS LACADA BLANDA BLANDAS DURA DURAS
    LIBERACION PROLONGADA RETARDADA MODIFICADA SOSTENIDA CONTROLADA GASTRORRESISTENTES
    GASTRORESISTENTES GASTRORRESISTENTE GASTRORESISTENTE ORAL ORALES TOPICA TOPICO
    TOPICAS TOPICOS NASAL NASALES OFTALMICA OFTALMICO OFTALMICAS OFTALMICOS OTICA
    OTICO OTICAS OTICOS VAGINAL VAGINALES RECTAL BUCAL BUCOFARINGEA BUCOFARINGEO
    INTRAVENOSA INTRAVENOSO INTRAMUSCULAR PARENTERAL IV ESTERIL ESTERILES
    TRANSDERMICO TRANSDERMICA PRESURIZADA PRESURIZADO RECONSTITUIR RECONSTRUIR
    RECONSTITUCION SABOR SABORES DOSIS UNIDADES USP BP PARA SISTEMA PELICULA USO
    VACUNA VACCINE TALCO SUERO AMINOACIDOS CAJA BLISTER EQUIVALENTE IMPLANTABLE
    MEDICADA TWIST FILMTAB LIPFILIZADA
    MICROGRANULOS MICROEMULSION BUCODISPERSABLE BUCODISPERSABLES
    SUBCUTANEO SUBCUTANEA INTRATECAL PARENTERICO CAPLET CAPLETS GELS GELCAP GELTAB
    LIQUIGELS LIQUID BEBIDA UNIDOSIS MULTIDOSIS MULTIDOSISPARA AUTOINYECTOR INYECTOR
    NEBULIZADOR ENJUAGATORIO MICROPELLETS SUSP
    POLVOPARA PLOVO CREMATOPICA CREMAAL GELTOPICO GOTASOTICAS OVULOSX UNGENTO CPSULAS
    COMPRIMDOS COMPROMIDOS INYCTABLE NYECTABLE SUPENSION SOLUSION SOLIUCION ENJUAGE
    ENJUEGUE EFFERVECENT LINEMENTO MGFRASCO MGOVULOS MLVIAL MIGROGRAMOS CAPSUBRRISS
    """.split()  # noqa: SIM905
)
# SISTEMA is left out: SISTEMAZOL is a brand.
LONG_FORMS = "|".join(
    sorted((w for w in FORMS - {"SISTEMA"} if len(w) > 6), key=lambda w: (-len(w), w))
)
# Common words that name a kind of product, never a brand on their own.
COMMON = (
    frozenset(
        """
    DE DEL LA EL LOS LAS Y E CON SIN EN AL A POR O MAS COMO THE AND OF FOR
    SAL SALES AGUA LECHE MAGNESIA ALCOHOL ANTISEPTICO ANTISEPTICA OXIGENADA
    FISIOLOGICO FISIOLOGICA SALINA SALINO NORMAL REHIDRATACION HIDRATANTE
    REHIDRATANTE ELECTROLITOS TOXOIDE ANTITETANICA ANTITETANICO
    ANTIRRABICA ANTIOFIDICO ANTIVENENO COMPLEJO VITAMINA VITAMINAS VITAMIN VITAMINICO
    MULTIVITAMINAS MULTIVITAMINICO MULTIVITAMINA MINERALES MINERAL PREPARACION
    RADIOFARMACEUTICA EQUIPO KIT GENERADOR ESTERILIZADA DESTILADA MEDICINAL
    MEDICINALES HEMODIALISIS DIALISIS PERITONEAL HARTMANN RINGER GLICERINA
    CARBONATADA EXPECTORANTE ANTITUSIVO EXTRACTO FLUIDO SECO NATURAL MEZCLA
    ANTIACIDO DIGESTIVO LAXANTE BALSAMO BALSAMICO MENTOLADO MENTOLADA
    ADULTOS ADULTO NINOS PEDIATRICO PEDIATRICA PEDIATRICAS PEDIATRICOS INFANTIL
    FORTE PLUS COMPUESTO COMPUESTA SIMPLE BASE HCL ANHIDRO ANHIDRA MONOHIDRATO
    TRIHIDRATO DIHIDRATO LAB LABS LABORATORIO LABORATORIOS PHARMA GENERICO
    GENERICOS GENERICS TIPO NO N X DENTAL DENTIFRICO DENTRIFICO DEPORTIVO LINIMENTO
    ISOTONICA ISOTONICO HIPERTONICA HIPERTONICO SALINAS IRRIGACION RUBEFACIENTE
    MASCARILLA DESMANCHADORA VAPORIZANTE VAPORIZANTES REMINERALIZANTE PURO MUCILAGO
    VISCOELASTICA POLIELECTROLITICA MULTIPLE UNICA UNICO UNGENTO UNGUEN UNG ENJUAGE
    LAGRIMAS ARTIFICIALES LUBRICANTE LUBRICANTES ELEMENTOS TRAZA OLIGOELEMENTOS ZINCICA
    ANTIMICOTICA ANTIMICOTICO ANTIPANALITICA ANTIPANALITIS ANTIPIOJOS ANTISOLAR
    ANTITOXINA ANTIGRIPAL ANTICORAL LONOMICO POLIVALENTE COLOIDAL COLLOID BALANCEADA
    BALANCED SALT ACID SODIUM POTASSIUM CALCIUM MAGNESIUM HYDROCHLORIDE BROMIDE
    ACNE CALLICIDA COMPLEX ESPINILLAS DESINFECTANTE JUNIOR OXIGENADO AZUL BLANCO ROJO
    VERDE NEGRO AMARILLO ORIGINAL SUAVE CLASICO CLASICA CUTIS VIVA VIVO HUMANA HUMANO
    CONJUGADA MONOVALENTE ADSORBICA TD DT DPT DIA NOCHE GRIPA CALIENTE CALZAS FORMULA
    UNNA HUMAN IMMUNOGLOBULIN RABIES LABELLING LEUCOCYTE
    """.split()  # noqa: SIM905
    )
    | SALTS
)
# Words that join others and do not end a brand.
JOINING = frozenset(
    """
    DE DEL LA EL LOS LAS Y E CON SIN EN AL A POR O MAS THE AND OF FOR MG MCG ML UI
    X N NO PARA TM
    """.split()  # noqa: SIM905
)
# What is left at the end of a brand when the rest of the name is cut.
LOOSE_ENDS = (JOINING - {"A", "E", "N"}) | {"LAB", "LABS", "LABORATORIO"}
# What goes before a brand: "ALCOHOL ANTISEPTICO OSA". The last ones start some.
LEADING = COMMON - {"LA", "EL", "AL", "SIN", "NATURAL", "X", "N", "E", "Y", "THE"}
# Companies written next to a brand, or to an ingredient in place of a brand.
COMPANIES = frozenset(
    """
    ALPHARMA AMERICANA BERNA BIOCHEMIE BIOTOSCANA BRAUN BUSSIE CHALVER CHINOIN
    DRUGTECH EBEWE ECAR FADA GARMISCH GCC GENFAR GLENMARK GRIFOLS HB HEIMDALL HEXAL
    HIGEA IFSA IPCA KGCC LAFRANCOL LAPROFF LEGRAND MASTERS MEGALABS MEMPHIS MERCK MERZ
    MK NOVARTIS PFIZER PISA PROCAPS RADPHARM ROBBIN ROCHE ROPIM ROPSOHN
    SANDOZ SCIENCE NUTRITION SIEGFRIED SOPHIA TECNOFAR TQ WINTHROP ANZG BIOLINE BIOPAS
    BRISTOL CHEPLAPHARM CRYOGAS DENK DISANFER ELEA EUROFARMA FARMET FERRING GOTLAND
    GENOMMA LILLY LINDE CARREFOUR IFASA
    HAMELN HUMAX KEDRION LABDOSA LISTER MEPHA NORMON NOVADERMA OSA PELGOR PHARNUT
    PUNISKA RODELG STRIDES SUIPHAR SYNTHESIS TRIDEX VELEZGO EXITO SADOZ THOMPSON GARMISH
    """.split()  # noqa: SIM905
)
# What joins the name of the ingredient to make a brand: "APO-IBUPROFEN".
PREFIXES = frozenset({"APO", "BIO"})
# Words of an ingredient's long name that are not enough to name it.
LOOSE = frozenset(
    """
    ALFA ALPHA BETA GAMMA DELTA VERA FLOR PLASMA LEVO CLORO QUIMI IRIS TIPO HUMANA
    HUMANO VIVA VIVO RADPHARM PYCNOGENOL GAMABENCENO ACTIVADO ACTIVA ACTIVO GRUPO
    FACTOR CELULA CELULAS UNICA VERDE BLANCO AZUL ROJO DOBLE LIBRE PURO PURA ALTA
    MONTANA
    """.split()  # noqa: SIM905
)
UNIT = (
    r"(?:MILLONES(?: DE)?|MIL )? ?(?:MG|MGS|MCG|UG|KG|GRS?|GRAMOS?|G|ML|CC|L|LT|MM|CM|"
    r"U\.? ?I\.?|I\.? ?U\.?|UI|IU|U|UD|MUI|MU|MEQ|MMOL|MCI|MBQ|GBQ|UFC|KIU|KCAL|M|"
    r"UNIDADES|MICROGRAMOS|MILIGRAMOS|PPM|DOSIS|HORAS|HRS?|H|DIAS|BAU|LF|AXA|ANTI)"
)
NUMBER = r"\d+(?:[.,]\d+)*"
STRENGTH = re.compile(
    rf"(?<![A-Z\d]){NUMBER}(?: ?[-/+X] ?{NUMBER})* ?(?:%|{UNIT}(?![A-Z]))\.?"
)
# "15MGCAPSULAS", "2.5 MGTABLETAS": the space after the unit is missing.
GLUED_UNIT = re.compile(
    rf"(\d ?(?:MG|MCG|ML|UI|G|%))(?={LONG_FORMS}|DE |POLVO|JARABE|GEL)"
)
GLUED_FORM = re.compile(rf"({LONG_FORMS})")
# "EFRIMELJARABE": a short word of the form joined to the brand.
JOINED_FORM = re.compile(
    r"(?<=[A-Z]{4})(JARABE|CREMA|POLVO|GOTAS|LOCION|OVULOS|JABON|CHAMPU|SOBRE|GRAGEA|PARCHE|SABOR)"
    r"(PARA|DE|TOPICA|LAXANTE|NASAL|ADULTOS)?S?\b"
)
# "ACETATODE": a salt joined to the next word.
JOINED_SALT = re.compile(r"\b([A-Z]{4,}(?:ATO|URO|IDO))(DE|SODIC[OA])\b")
# "B12" in "VITAMINA B12", and "B-12".
LETTER = re.compile(r"[A-Z]\d*|B-\d+")
PERIODS = re.compile(r"(?<![A-Z\d])(?:[A-Z]\.){2,}[A-Z]?(?![A-Z\d])")


@dataclass(frozen=True)
class Product:
    """A name of the CUM and the words of the ingredients it was registered with."""

    name: str
    ingredients: tuple[str, ...]


class Reader:
    """Reads brands with what the names of the other products show.

    `known` are the words of every ingredient. The companies are the ones in
    `COMPANIES` and the words written next to ingredients with little in common:
    "AMLODIPINO MK", "LOSARTAN MK".
    """

    def __init__(self, products: Iterable[Product], known: Collection[str]) -> None:
        self.known = frozenset(known) - LOOSE - COMMON
        beside: dict[str, set[tuple[str, ...]]] = defaultdict(set)
        for product in products:
            own = own_words(product.ingredients)
            parts = _words(_spaced(product.name), own, self.known)
            found = [w for w in _pieces(parts) if w not in COMMON]
            if found and _same(found[0], own):
                for word in found[1:]:
                    if not _same(word, own) and word not in self.known:
                        beside[word].add(product.ingredients)
        often = {word for word, seen in beside.items() if len(seen) >= 4}
        self.companies = COMPANIES | often

    def read(self, product: Product) -> str:
        """The brand of a product, or an empty text when its name has none."""
        own = own_words(product.ingredients)
        parts = _words(_spaced(product.name), own, self.known)
        found, marked = _pieces(parts), _marked(parts)
        if marked:
            before = self._after_ingredient(marked, own)
            if self._names(before):
                more = found[len(marked) :] if found[: len(marked)] == marked else []
                return self._tidy([*before, *self._until_ingredient(more, own)])
        brand = self._tidy(self._until_ingredient(found, own))
        return brand or self._in_parentheses(parts, own)

    def _in_parentheses(self, parts: list[str], own: Collection[str]) -> str:
        """The brand of "FLUOXETINA 20 MG (PRAGMATEN 20 MG)"."""
        for index, part in enumerate(parts):
            if part == "(":
                inside = _until_sign(parts[index + 1 :])
                found = [w for w in inside if w not in LOOSE]
                first = found[0] if found else ""
                other = found == self._until_ingredient(found, own)
                if other and len(first) > 5 and first not in COMMON:
                    return self._tidy(found)
        return ""

    def _after_ingredient(self, found: list[str], own: Collection[str]) -> list[str]:
        """The words after the last ingredient: "HIALURONATO DE SODIO EUFLEXXA"."""
        for index in range(len(found) - 1, -1, -1):
            word = found[index]
            if _spelled(word, own) or (word in self.known and len(word) > 3):
                return found[index + 1 :]
        return found

    def _until_ingredient(self, found: list[str], own: Collection[str]) -> list[str]:
        for index, word in enumerate(found):
            if _same(word, own) or (word in self.known and len(word) > 3):
                return found[:index]
        return found

    def _names(self, found: list[str]) -> bool:
        """Whether a word is neither common nor a company."""
        return any(
            w not in COMMON and w not in self.companies and not LETTER.fullmatch(w)
            for w in found
        )

    def _tidy(self, found: list[str]) -> str:
        """The brand without companies, and without the common words before it."""
        if not self._names(found):
            return ""
        while found[-1] in LOOSE_ENDS or found[-1] in COMPANIES:
            found = found[:-1]
        while found[0] in LEADING or found[0] in COMPANIES:
            found = found[1:]
        return " ".join(found)


def own_words(ingredients: Iterable[str]) -> frozenset[str]:
    return frozenset(
        w for text in ingredients for w in re.findall("[A-Z]{4,}", plain(text))
    )


def _spelled(word: str, own: Collection[str]) -> bool:
    """Whether a word is one of the ingredient, apart from how it ends."""
    if word in own:
        return True
    if len(word) < 6:
        return False
    stem = _stem(word)
    if any(len(other) >= 6 and _stem(other) == stem for other in own):
        return True
    # "KETOCONAZOLHIGEA", "ACIDOFOLICO": the ingredient joined to another word.
    return any(
        len(other) >= 7
        and (
            (word.startswith(other) and len(word) - len(other) >= 4)
            or word == other + "HCL"
            or word in ("ACIDO" + other, "SULFATO" + other)
        )
        for other in own
    )


def _same(word: str, own: Collection[str]) -> bool:
    """Whether a word is one of the ingredient, however it is spelled."""
    if _spelled(word, own):
        return True
    return len(word) >= 6 and any(_near(word, other) for other in own if len(other) > 5)


def _stem(word: str) -> str:
    return re.sub(r"(?:[AEO]|S)$", "", word)


def _near(word: str, other: str) -> bool:
    if word[:3] != other[:3]:
        return False
    allowed = 1 if min(len(word), len(other)) < 10 else 2
    return abs(len(word) - len(other)) <= allowed and _distance(word, other) <= allowed


def _distance(word: str, other: str) -> int:
    row = list(range(len(other) + 1))
    for i, letter in enumerate(word, 1):
        last, row[0] = row[0], i
        for j, against in enumerate(other, 1):
            last, row[j] = (
                row[j],
                min(row[j] + 1, row[j - 1] + 1, last + (letter != against)),
            )
    return row[-1]


def _spaced(name: str) -> str:
    """The name in plain capitals, with the glued words apart."""
    text = re.sub(r"[\u00b4`\u2019]", "'", name)
    text = plain(re.sub(r"\((?:R|MR|TM)\)", "®", text).replace("®", " { "))
    text = PERIODS.sub(lambda m: m[0].replace(".", ""), text)
    text = re.sub(r"(?<=[A-Z]) ?' ?S\b", "S", text)
    text = re.sub(r"\bUI(?=ANTI\b)", "UI ", text)
    text = GLUED_UNIT.sub(r"\1 ", text)
    text = GLUED_FORM.sub(r" \1 ", text)
    text = JOINED_FORM.sub(r" \1 \2 ", text)
    text = JOINED_SALT.sub(r"\1 \2", text)
    text = re.sub(r"(?<=[A-Z]{2})-?(?=\d)|(?<=[A-Z])-?(?=\d+ ?[/.]\d)", " ", text)
    text = re.sub(r"/ ?(HCT|H|D|F)\b", r" \1", text)
    return STRENGTH.sub(" | ", text)


PARTS = re.compile(r"[{|()+/,:;*]|[A-Z][A-Z']*(?:-?\d+)?(?:-[A-Z]+)*|\d[\d.,]*")


def _words(text: str, own: Collection[str], known: Collection[str]) -> list[str]:
    """The words and signs of a name, with a hyphen only inside a brand.

    "SIN-ATEROL" is one word, and "AMOXICILINA-CLAVULANATO" two.
    """
    found: list[str] = []
    for part in PARTS.findall(text):
        pieces = part.split("-")
        if found and len(pieces) == 2 and len(pieces[0]) == 1 and pieces[1] in FORMS:
            pieces = pieces[1:]  # "G-MET G-TABS"
        joined = len(pieces) == 2 and pieces[0] in PREFIXES
        apart = not joined and any(
            w in FORMS or w in COMPANIES or w in known or _same(w, own) for w in pieces
        )
        found.extend(pieces if apart else [_unglued(part, own, known)])
    return found


def _unglued(word: str, own: Collection[str], known: Collection[str]) -> str:
    """The brand of "AMINOXIDINSULBACTAM", joined to its ingredient."""
    if word in known or _spelled(word, own):
        return word
    ends = [other for other in own if len(other) >= 9 and word.endswith(other)]
    if ends and len(rest := word[: -max(map(len, ends))]) >= 6:
        return rest
    return word


def _pieces(parts: Iterable[str]) -> list[str]:
    """The words before the strength, the form or a parenthesis."""
    found: list[str] = []
    for part in parts:
        if part == "{" or part[0].isdigit():
            continue
        if part == "KIT" and found:
            return found
        if part in FORMS or not part[0].isalpha():
            if any(w not in COMMON for w in found):
                return found
            if part in FORMS or part in "|()":
                found = []
            continue
        found.append(part)
    return found


def _until_sign(parts: Iterable[str]) -> list[str]:
    """The words before the form, the strength or the end of a parenthesis."""
    found: list[str] = []
    for part in parts:
        if part in FORMS or not part[0].isalpha():
            break
        found.append(part)
    return found


def _marked(parts: list[str]) -> list[str]:
    """The words right before the sign of a registered mark."""
    if "{" not in parts:
        return []
    before = parts[: parts.index("{")]
    if "|" in before or "(" in before:
        return []
    return [w for w in before if w[0].isalpha() and w not in FORMS]
