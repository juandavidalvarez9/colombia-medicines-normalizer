"""Rules that read the dosage form that the description of a medicine says.

A form is a set of things: "TABLETAS CUBIERTAS CON PELICULA" is a tablet, coated, with
film. `Reader` writes each form of the list as such a set, and the text too, and gives
the form that says the most without adding anything to the text. So "POLVO PARA
SUSPENSION ORAL" and "POLVO PARA RECONSTITUIR A SUSPENSION ORAL" are the same form.

What only holds the medicine, such as a vial, is not a form, and a word for the route or
the release is not one either when it is alone.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from colombia_medicines_normalizer.forms import Form
from colombia_medicines_normalizer.ingredient_rules import plain

# What a form is, before saying anything else of it: the first of these in the text
# rules.
BASES = {
    "tableta": r"TABLETAS?|TABLETS?|TABLESTAS?|TABS?|"
    r"COMPRIMIDOS?|COMPRIMDOS?|COMPROMIDOS?|"
    r"COMP(?= REC)|CAPLETAS?|CAPLETS?|TABLEATAS?|TABLTEAS?|TABELTAS?|FILMTABS?",
    "gragea": r"GRAGEAS?",
    "capsula": r"CAPSULAS?|CAPSULES?|CAPS?|CPSULAS?|CASPULAS?|SOFTGELS?",
    "solucion": r"SOLUCION(?:ES)?|SOLUTION|SOLUSION|SOLIUCION|SOLUCIO|SOLUICION|"
    r"SOL(?=\.? ?(?:INY|ORAL|OFT|TOP|NASAL|OTICA))",
    "suspension": r"SUSPENSION(?:ES)?|SUPENSION|SUSPENCION|SUSP",
    "emulsion": r"EMULSION(?:ES)?",
    "jarabe": r"JARABES?|SYRUP",
    "elixir": r"ELIXIR",
    "polvo": r"POLVOS?|POWDER|PLOVO|LIOFILIZAD[OA]S?|LIPFILIZAD[OA]|LIOF",
    "granulado": r"GRANULOS|GRANULAD[OA]S?",
    "crema": r"CREMAS?|CREAM",
    "unguento": r"UNGUENTOS?|OINTMENT|UNG|UNGENTO|POMADAS?",
    "gel": r"GEL|GELES",
    "jalea": r"JALEA",
    "pasta": r"PASTA",
    "locion": r"LOCION(?:ES)?|LOTION",
    "linimento": r"LINIMENTO|LINEMENTO",
    "espuma": r"ESPUMAS?",
    "champu": r"CHAMPU|SHAMPOO|CHAMPOO|SHAMPU",
    "jabon": r"JABON",
    "aerosol": r"AEROSOL(?:ES)?",
    "spray": r"SPRAY",
    "supositorio": r"SUPOSITORIOS?",
    "ovulo": r"OVULOS?",
    "parche": r"PARCHES?",
    "sistema": r"SISTEMAS?(?= (?:DE LIBERACION )?TRANSD| INTRAUT| OCULAR)",
    "implante": r"IMPLANTES?",
    "tintura": r"TINTURAS?",
    "enema": r"ENEMA",
    "enjuague": r"ENJUAGUES?|ENJUAGE",
    "goma": r"GOMAS? (?:DE )?MASCAR|CHICLES?",
    "lamina": r"LAMINAS?|PELICULAS?(?= (?:ORAL|BUCO|DISPERS|ORODIS))",
    "pastilla": r"PASTILLAS?",
    "trocisco": r"TROCISCOS?",
    "anillo": r"ANILLOS?",
    "dispositivo": r"DISPOSITIVOS?(?= INTRAUT)",
    "gas": r"GAS(?:ES|EOS[OA])?",
    "esponja": r"ESPONJA",
    "liquido": r"LIQUIDO",
}
# A form that goes in another one: a powder to make a solution.
MADE_OF = {
    "polvo": ("solucion", "suspension", "emulsion", "jarabe", "aerosol"),
    "granulado": ("solucion", "suspension", "jarabe"),
    "tableta": ("solucion", "suspension"),
    "gragea": (),
    "emulsion": ("champu",),
    "locion": ("champu",),
    "jabon": ("liquido", "pasta"),
    "pasta": ("jabon",),
    "solucion": ("gel",),
    "champu": ("suspension",),
    "gas": (),
    "sistema": ("parche",),
    "parche": ("sistema",),
}
# What else a text says of its form.
MORE = {
    "recubierta": r"RECUBIERT[OA]S?|CUBIERT[OA]S?|RECUBRIMIENTO|LACAD[OA]S?|COATED|"
    r"RECUBIETAS?|RECUBERTAS?",
    "pelicula": r"(?:CON|DE) (?:UNA )?PELICULA|PELICULAR(?:ES)?|FILM",
    "enterica": r"ENTERIC[OA]S?|GASTROR?-?RESISTENTES?",
    "prolongada": r"(?:LIBERACION|ACCION) (?:PROLONGADA|SOSTENIDA|EXTENDIDA|CONTROLADA|"
    r"LENTA|PROGRESIVA)|(?<=TABLETAS )RETARD|(?<=TABLETA )RETARD|"
    r"(?<=CAPSULAS )RETARD|(?<=CAPSULA )RETARD|(?<=COMPRIMIDOS )RETARD",
    "retardada": r"LIBERACION RETARDADA",
    "modificada": r"LIBERACION MODIFICADA",
    "masticable": r"MASTICABLES?",
    "efervescente": r"EFERVE?SCENTES?|EFERVECENTES?",
    "dispersable": r"DISPERSABLES?|DISPERSIBLES?",
    "orodispersable": r"(?:ORO|BUCO)-?DISPERSABLES?|DESINTEGRACION ORAL",
    "sublingual": r"SUBLINGUAL(?:ES)?",
    "vaginal": r"VAGINAL(?:ES)?",
    "blanda": r"BLANDAS?|SOFTGELS?",
    "dura": r"DURAS?",
    "oral": r"ORAL(?:ES)?|BEBIBLES?",
    "inyectable": r"INYECTABLES?|INYECTABE|INYCTABLE|NYECTABLE|INYECCION|INJECTION|INY|"
    r"INTRAVENOS[OA]|INTRAMUSCULAR|PARENTERAL|SUBCUTANE[OA]",
    "infusion": r"INFUSION|PERFUSION",
    "concentrada": r"CONCENTRAD[OA]",
    "oftalmica": r"OFTALMIC[OA]S?",
    "otica": r"OTIC[OA]S?",
    "nasal": r"NASAL(?:ES)?",
    "topica": r"TOPIC[OA]S?|DERMIC[OA]|CUTANE[OA]",
    "bucal": r"BUCAL(?:ES)?",
    "bucofaringea": r"BUCOFARING(?:E|UE)[OA]S?",
    "rectal": r"RECTAL",
    "proctologica": r"PROCTOLOGIC[OA]",
    "inhalacion": r"INHALACION|INHALAR|INHALADA",
    "nebulizacion": r"NEBULIZACION|NEBULIZAR",
    "irrigacion": r"IRRIGACION",
    "dialisis": r"DIALISIS",
    "peritoneal": r"PERITONEAL",
    "transdermico": r"TRANSDERMIC[OA]S?",
    "intrauterino": r"INTRAUTERINOS?",
    "gotas": r"(?<!DOS )GOTAS|DROPS",
    "kit": r"(?<!-)KIT",
    "liofilizado": r"LIOFILIZAD[OA]S?|LIPFILIZAD[OA]|LIOF",
    "ocular": r"OCULAR",
    "dental": r"DENTAL|DENTIFRICA",
    "multicapa": r"MULTICAPAS?|BICAPAS?|DOBLE CAPA",
}
# What is taken for granted, so saying it adds nothing: an injection is sterile.
IGNORED = re.compile(
    r"\b(?:ESTERIL|RECONSTITUIR|RECONSTITUIDA|DEL? FARMACO|DE GELATINA|PARA USO|"
    r"PARA ADMINISTRAR|VIA|DE DISPERSION RAPIDA|MEDICAD[OA])\b"
)
# Not read as a form: the words after them say a taste, a diluent or another product.
SKIPPED = re.compile(
    r"\bSABOR .*?(?=[,;()+]|$)|\bCOMPLEJO DE |\bLIOFILIZADA? DE\b|"
    r"\bGEL DE (?:HID|SIL|ALU)\w+|(?:/|=|\bPOR|\bCADA|\bEN) ?\d+ GOTAS\b"
)
CONTAINERS = re.compile(
    r"\b(?:AMPOLLAS?|AMP|VIAL(?:ES)?|FRASCOS?|SOBRES?|SACHETS?|JERINGAS?|BOLSAS?|"
    r"CARTUCHOS?|PLUMAS?|INHALADOR(?:ES)?)\b"
)
# An id of the list whose name has words that the rules read another way.
FIXED = {
    "sistema-ocular": {"sistema", "ocular"},
    "tableta-con-cubierta-enterica-de-liberacion-retardada": {"tableta", "enterica"},
    "capsula-con-cubierta-enterica": {"capsula", "enterica"},
    "capsula-de-liberacion-retardada-del-farmaco": {"capsula", "retardada"},
    "sistema-transdermico-de-liberacion-prolongada-parche": {
        *("sistema", "parche", "transdermico", "prolongada"),
    },
    "emulsion-champu": {"emulsion", "champu"},
    "dispositivo-intrauterino": {"dispositivo", "intrauterino"},
    "solucion-para-administrar-por-via-rectal": {"solucion", "rectal"},
    "suspension-para-administrar-por-via-rectal": {"suspension", "rectal"},
    "gel-esteril-intraocular": set[str](),
    "liquido-esteril-para-inyeccion-agua": set[str](),
    "polvo-medicado-para-uso-topico": {"polvo", "topica"},
    "granulado": {"granulado"},
    "gas": {"gas"},
}
# What a text without any of the bases says its form with, the first one that it has.
ALONE = {
    "inyectable": "inyectable",
    "gotas": "gotas",
    "irrigacion": "solucion",
    "kit": "kit",
}
# The bases that are injected when they are for an infusion.
INFUSED = frozenset({"solucion", "polvo", "emulsion"})
# With two forms that say as much, the one that INVIMA writes goes first.
FIRST = ("cum", "circular_420", "fda", "cum_names")


@dataclass(frozen=True)
class Reading:
    """The form of a text, or the reason why it has none.

    `form` is an id of the list and `text` the words it was read from.
    """

    form: str
    text: str
    reason: str = ""


NOTHING = Reading("", "", "not_written")


def _compiled(words: dict[str, str]) -> list[tuple[str, re.Pattern[str]]]:
    return [
        (name, re.compile(rf"\b(?:{found})(?![A-Z])")) for name, found in words.items()
    ]


BASE_PATTERNS = _compiled(BASES)
MORE_PATTERNS = _compiled(MORE)


def apart(text: str) -> str:
    """The text with the glued words of its form apart: "TABLETARECUBIERTA"."""
    text = re.sub(
        r"(?<=[A-Z])(?=(?:RECUBIERT|DE LIBERACION|LIBERACION PROL|INYECTABLE\b|"
        r"OFTALMIC|"
        r"MASTICABLE|EFERVESCENTE|VAGINALES?\b|PARA RECONST|PARAINY))",
        " ",
        text,
    )
    text = re.sub(
        r"\b(PARA|DE|CON|A)(?=(?:INYECC|INYECT|RECONST|INFUS|SUSPENS|SOLUCION|LIBERAC))",
        r"\1 ",
        text,
    )
    text = re.sub(
        r"(?<=[A-Z]{3})(?=(?:TABLETAS?|CAPSULAS?|COMPRIMIDOS?|SUSPENSION|SOLUCION|"
        r"JARABE|UNGUENTO|SUPOSITORIOS?|OVULOS?|GRAGEAS?)\b)",
        " ",
        text,
    )
    # "DIFAST FTABLETAS": the letter is of the brand.
    text = re.sub(
        r"\b([A-Z])(?=(?:TABLETAS?|CAPSULAS?|COMPRIMIDOS?|JARABE|CREMA|GOTAS)\b)",
        r"\1 ",
        text,
    )
    text = re.sub(
        r"\b(TABLETAS?|CAPSULAS?|COMPRIMIDOS?|INYECTABLES?|SOLUCION|SUSPENSION|INYECCION|"
        r"POLVO|GRANULOS|LIOFILIZADO)(?=(?:X|CON|DE|PARA|RETARD|DISPERS|MASTIC|BLANDAS?|DURAS?|"
        r"CONCENTR|RECUB|CUBIERT|USP|INYEC|ORAL|OFTAL|NASAL|TOPIC|OTIC|VAGIN|LIOF|ESTER)"
        r"[A-Z]*\b)",
        r"\1 ",
        text,
    )
    return " ".join(text.replace("ORO DISPERSABLE", "ORODISPERSABLE").split())


def _said(text: str) -> tuple[list[tuple[int, int, str]], list[tuple[int, int, str]]]:
    """The forms and what else the text says of them, in the order they are written."""
    bases = sorted(
        (match.start(), match.end(), name)
        for name, pattern in BASE_PATTERNS
        for match in pattern.finditer(text)
    )
    more = sorted(
        (match.start(), match.end(), name)
        for name, pattern in MORE_PATTERNS
        for match in pattern.finditer(text)
    )
    return bases, more


def _set(text: str) -> frozenset[str]:
    """What a text says of its form, as the set that two texts are compared with."""
    bases, more = _said(IGNORED.sub(" ", text))
    names = {name for _, _, name in more}
    if not bases:
        alone = next((name for name in ALONE if name in names), "")
        if alone in ("", "inyectable", "kit"):
            return frozenset({alone} - {""})
        return frozenset(names | {ALONE[alone]})
    names.discard("kit")
    first = bases[0][2]
    names |= {first} | {name for _, _, name in bases if name in MADE_OF.get(first, ())}
    if first == "gragea":
        names = (names - {"gragea"}) | {"tableta", "recubierta"}
    if "infusion" in names and first in INFUSED:
        names.add("inyectable")
    if "pelicula" in names:
        names.add("recubierta")
    if "enterica" in names:
        names -= {"recubierta", "retardada", "pelicula"}
    if "orodispersable" in names:
        names.discard("oral")
    return frozenset(names)


class Reader:
    """Reads the form of a text with the forms of the list."""

    def __init__(self, forms: Iterable[Form]) -> None:
        self.sets: list[tuple[frozenset[str], str, int]] = []
        for form in forms:
            found = (
                frozenset(FIXED[form.id])
                if form.id in FIXED
                else _set(plain(form.name.replace("(", " ").replace("/", " ")))
            )
            unread = self._unread(form)
            if found and not unread:
                rank = next(i for i, name in enumerate(FIRST) if name in form.sources)
                self.sets.append((found, form.id, rank))

    def compare(self, one: str, other: str) -> str:
        """How the form of a name goes with the one that the CUM registers."""
        if one == other:
            return "same"
        said = {id: found for found, id, _ in self.sets}
        mine, theirs = said.get(one, frozenset()), said.get(other, frozenset())
        if "gotas" in mine and theirs & {"solucion", "suspension"}:
            mine = mine - {"gotas"}
            return "says less" if mine <= theirs else "different"
        if mine and mine < theirs:
            return "says less"
        if theirs and theirs < mine:
            return "says more"
        return "different"

    @staticmethod
    def _unread(form: Form) -> bool:
        """Whether the name has a word that says more than the rules can read."""
        if form.id in FIXED:
            return not FIXED[form.id]
        left = IGNORED.sub(" ", plain(re.sub(r"[()/]", " ", form.name)))
        for _, pattern in (*BASE_PATTERNS, *MORE_PATTERNS):
            left = pattern.sub(" ", left)
        return bool(
            re.search(r"\b(?!PARA|CON|QUE|DE\b|DEL|POR|LIBERACION)[A-Z]{3,}", left)
        )

    def read(self, text: str) -> Reading:
        """The form of a text in plain capitals, with its words apart."""
        text = SKIPPED.sub(lambda match: " " * len(match[0]), text)
        bases, more = _said(text)
        said = _set(text)
        if not bases and re.search(r"\bTRANSDERMIC[OA]S?\b", text):
            return Reading("sistema-transdermico", _words(text, bases, more))
        if not bases and not said:
            if any(name == "infusion" for _, _, name in more):
                return Reading("", _words(text, [], more), "not_in_list")
            if CONTAINERS.search(text):
                return Reading("", "", "only_a_container")
            return NOTHING
        first = (
            bases[0][2]
            if bases
            else next(ALONE[name] for name in ALONE if name in said)
        )
        first = "tableta" if first == "gragea" else first
        best = [
            (-len(found), rank, id)
            for found, id, rank in self.sets
            if first in found and found <= said
        ]
        words = _words(text, bases, more)
        if not best:
            return Reading("", words, "not_in_list")
        return Reading(min(best)[2], words)


def _words(
    text: str, bases: list[tuple[int, int, str]], more: list[tuple[int, int, str]]
) -> str:
    """The piece of the text from the first word of the form to the last one."""
    spans = [*bases, *more]
    start, end = min(each[0] for each in spans), max(each[1] for each in spans)
    return text[start:end].strip()
