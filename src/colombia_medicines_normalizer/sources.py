"""The sources of forms, units, ingredients and brands, as published.

Three public lists name the dosage forms, and the CUM shows the ones in use:

- INVIMA, Circular 420 of 2006: a vocabulary of 30 forms with their synonyms
  and the book or pharmacopoeia each comes from, and a final table of 34
  two-letter codes. The page carries a copyright notice, so the definitions
  are not copied: only names, synonyms, sources and codes.
- The FDA's Structured Product Labeling terms for dosage forms, each with its
  NCI Thesaurus code. The NCI file, updated monthly, is the list; the FDA's
  own page, older, says which terms it shows and how it spells them.
- The CUM, through the newest release of colombia-medicines-catalog: each
  form in use, with its number of registrations and presentations.

For units, the same NCI file has the UCUM codes the FDA accepts in its
labels, and the CUM shows each unit as it is written, with how much uses it.

For active ingredients, the CUM is the only source: each text as written, with
how much uses it. The brands are read in the names of the products, each with its
ingredients.

The CUM also gives the ATC code that each registration declares, and a name for
each code. That name says which ingredient the code is for. It is compared with
the ingredients of the product here and is not written in any list: the names of
the ATC belong to the WHO Collaborating Centre, whose index cannot be copied.

`build` downloads them and writes one CSV file per list, plus sources.json
with the address, time, size and SHA-256 of each download. `check` builds
them again and says which lists changed.
"""

import csv
import hashlib
import io
import json
import re
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import astuple, dataclass, fields
from datetime import UTC, date, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

from colombia_medicines_normalizer import __version__
from colombia_medicines_normalizer.ingredient_rules import (
    CATIONS,
    METAL_ADJECTIVES,
    METAL_OF,
    METALS,
    SALTS,
    plain,
)

if TYPE_CHECKING:
    import duckdb

INVIMA_URL = (
    "https://normograma.invima.gov.co/normograma/compilacion/docs/"
    "circular_invima_0420_2006.htm"
)
FDA_PAGE_URL = (
    "https://www.fda.gov/industry/structured-product-labeling-resources/dosage-forms"
)
NCI_URL = "https://evs.nci.nih.gov/ftp1/FDA/SPL/FDA-SPL_NCIt_Subsets.txt"
DOSAGE_FORM_SUBSET = "C54456"  # SPL Pharmaceutical Dosage Form Terminology
UCUM_SUBSET = "C168632"  # SPL UCUM Terminology
NCI_COLUMNS = (
    "Source",
    "Subset Code",
    "Subset Name",
    "Concept Code",
    "Source PT",
    "Source Definition",
    "Source Synonyms(s)",
)
VOCABULARY_HEADER = ("Forma Farmacéutica", "Definición", "Sinónimos", "Fuente")
CODES_TITLE = "TABLA FINAL DE FORMAS FARMACEUTICAS"
USER_AGENT = (
    f"colombia-medicines-normalizer/{__version__} "
    "(+https://github.com/juandavidalvarez9/colombia-medicines-normalizer)"
)
ATTEMPTS = 3
TIMEOUT_SECONDS = 60.0
FORM_TABLES = ("registros.parquet", "presentaciones.parquet")
UNIT_TABLES = ("composicion.parquet",)
PRODUCT_TABLES = ("presentaciones.parquet", "composicion.parquet")
ATC_TABLES = ("composicion.parquet", "atc.parquet")
CUM_TABLES = (*FORM_TABLES, *UNIT_TABLES, "atc.parquet")
DEFAULT_DEST = Path(__file__).parent / "data" / "sources"
MANIFEST = "sources.json"


class SourceError(Exception):
    """A source could not be downloaded or does not look as expected."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class InvimaForm:
    """A form of the Circular 420 vocabulary, without its definition."""

    name: str
    synonyms: str
    citation: str


@dataclass(frozen=True)
class InvimaCode:
    """A row of the Circular 420 final table of codes."""

    name: str
    code: str


@dataclass(frozen=True)
class FdaForm:
    """An FDA dosage form term, as the NCI file and the FDA page spell it.

    A term missing from one of the two is an empty string there.
    """

    code: str
    nci_term: str
    fda_page_term: str


@dataclass(frozen=True)
class CumForm:
    """A dosage form as written in the CUM, with how much uses it."""

    form: str
    registrations: int
    presentations: int


@dataclass(frozen=True)
class FdaUnit:
    """A UCUM code that the FDA accepts in its labels, with its NCI code."""

    code: str
    ucum: str
    name: str


@dataclass(frozen=True)
class CumUnit:
    """A unit as written in the CUM's composition, with how much uses it."""

    unit: str
    components: int
    registrations: int


@dataclass(frozen=True)
class CumIngredient:
    """A text of the CUM's composition that names an active ingredient.

    A registration is held out when it is one of the fifth of them that
    `held_out` sets apart to measure the rules on texts never seen.
    """

    text: str
    components: int
    registrations: int
    held_out_registrations: int


@dataclass(frozen=True)
class CumProduct:
    """A name of a product in the CUM, with the texts of its ingredients.

    `ingredients` joins the texts with "; ", in alphabetical order. A
    registration is held out as in `CumIngredient`.
    """

    product: str
    ingredients: str
    registrations: int
    held_out_registrations: int


@dataclass(frozen=True)
class CumAtc:
    """An ATC code that the CUM declares for products with these ingredients.

    `ingredients` joins the texts as in `CumProduct`. `named` joins, of those
    texts, the ones that the CUM's own name for the code names; it is empty when
    that name is another one. `atc` is empty when the product has no code.
    """

    ingredients: str
    atc: str
    named: str
    registrations: int
    held_out_registrations: int


@dataclass(frozen=True)
class Report:
    """The lists written, with their number of rows."""

    dest: Path
    rows: dict[str, int]


# Reading the INVIMA circular ----------------------------------------------------


class _Tables(HTMLParser):
    """Every table of a page as rows of (text, colspan) cells."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[tuple[str, int]]]] = []
        self._depth = 0
        self._row: list[tuple[str, int]] | None = None
        self._cell: list[str] | None = None
        self._span = 1

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self.tables.append([])
        elif self._depth != 1:
            # A table inside a cell adds no rows; its text joins the cell.
            if tag in ("td", "th", "br") and self._cell is not None:
                self._cell.append(" ")
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            span = dict(attrs).get("colspan") or "1"
            self._span = int(span) if span.isdigit() else 1
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self._depth -= 1
        elif self._depth != 1:
            return
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append((" ".join("".join(self._cell).split()), self._span))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.tables[-1].append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def _tables(html: str) -> list[list[list[tuple[str, int]]]]:
    parser = _Tables()
    parser.feed(html)
    parser.close()
    return parser.tables


def read_invima_circular(html: str) -> tuple[list[InvimaForm], list[InvimaCode]]:
    """The vocabulary and the table of codes of Circular 420, in page order.

    Raises `SourceError` when either table is missing or looks different.
    """
    vocabulary_rows: list[list[tuple[str, int]]] | None = None
    code_rows: list[list[tuple[str, int]]] | None = None
    for table in _tables(html):
        first = tuple(text for text, _span in table[0]) if table else ()
        if first == VOCABULARY_HEADER:
            vocabulary_rows = table[1:]
        elif first == (CODES_TITLE,):
            code_rows = table[1:]
    problems = []
    if vocabulary_rows is None:
        problems.append(
            "the page has no table of dosage forms with the columns "
            + ", ".join(VOCABULARY_HEADER)
        )
    if code_rows is None:
        problems.append(f"the page has no table of codes titled {CODES_TITLE!r}")
    if vocabulary_rows is None or code_rows is None:
        raise SourceError(problems)
    vocabulary = [
        _vocabulary_form(row, number) for number, row in _numbered(vocabulary_rows)
    ]
    codes = [_code(row, number) for number, row in _numbered(code_rows)]
    problems = [
        *_repeated("name", [form.name for form in vocabulary]),
        *_repeated("code", [row.code for row in codes]),
        *_repeated("name", [row.name for row in codes]),
    ]
    if problems:
        raise SourceError(problems)
    return vocabulary, codes


def _numbered(
    rows: list[list[tuple[str, int]]],
) -> list[tuple[int, list[tuple[str, int]]]]:
    # Row 1 is the header, so the first data row is row 2.
    return [(number, row) for number, row in enumerate(rows, start=2)]


def _vocabulary_form(row: list[tuple[str, int]], number: int) -> InvimaForm:
    columns: list[str] = []
    for text, span in row:
        # A cell across "Sinónimos" and "Fuente" holds the source: the form
        # has no synonyms.
        columns.extend([""] * (span - 1))
        columns.append(text)
    if len(columns) != len(VOCABULARY_HEADER) or not columns[0]:
        raise SourceError((f"row {number} of the dosage forms does not fit the table",))
    name, _definition, synonyms, citation = columns
    return InvimaForm(name=name, synonyms=synonyms, citation=citation)


def _code(row: list[tuple[str, int]], number: int) -> InvimaCode:
    texts = [text for text, _span in row]
    if len(texts) != 2 or not texts[0]:
        raise SourceError(
            (f"row {number} of the codes does not have a name and a code",)
        )
    name, code = texts
    if not re.fullmatch(r"[A-Z]{2}", code):
        raise SourceError((f"row {number}: {code!r} is not a two-letter code",))
    return InvimaCode(name=name, code=code)


def _repeated(what: str, values: list[str]) -> list[str]:
    seen: set[str] = set()
    twice = []
    for value in values:
        if value in seen and value not in twice:
            twice.append(value)
        seen.add(value)
    return [f"the {what} {value!r} appears twice" for value in twice]


# Reading the FDA page and the NCI file ------------------------------------------


def read_fda_page(html: str) -> tuple[dict[str, str], date | None]:
    """The page's terms by NCI code, and the date the page says it is current."""
    terms: dict[str, str] = {}
    for table in _tables(html):
        for row in table:
            texts = [text for text, _span in row]
            if len(texts) == 2 and texts[0] and re.fullmatch(r"C\d+", texts[1]):
                terms[texts[1]] = texts[0]
    if not terms:
        raise SourceError(("the FDA page has no dosage form terms with an NCI code",))
    found = re.search(
        r"Content current as of:.*?<time[^>]*datetime=\"(\d{4}-\d{2}-\d{2})", html, re.S
    )
    return terms, date.fromisoformat(found.group(1)) if found else None


def read_nci_subset(text: str, subset: str = DOSAGE_FORM_SUBSET) -> dict[str, str]:
    """The terms of one subset of the NCI file of FDA terms, by NCI code."""
    return {row[3]: row[4] for row in _nci_rows(text, subset)}


def read_nci_units(text: str) -> list[FdaUnit]:
    """The UCUM codes of the NCI file of FDA terms, in order of their code."""
    units = [
        FdaUnit(code=row[3], ucum=row[4], name=row[6])
        for row in _nci_rows(text, UCUM_SUBSET)
    ]
    return sorted(units, key=lambda unit: (unit.ucum, unit.code))


def _nci_rows(text: str, subset: str) -> list[list[str]]:
    rows = list(csv.reader(text.splitlines(), delimiter="\t"))
    if not rows or tuple(rows[0]) != NCI_COLUMNS:
        raise SourceError(
            ("the NCI file does not have the columns " + ", ".join(NCI_COLUMNS),)
        )
    found: list[list[str]] = []
    seen: set[str] = set()
    problems = []
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(NCI_COLUMNS) or row[1] != subset:
            continue
        if row[3] in seen:
            problems.append(f"line {number}: the code {row[3]} appears twice")
        seen.add(row[3])
        found.append(row)
    if not found:
        problems.append(f"the NCI file has no terms in the subset {subset}")
    if problems:
        raise SourceError(problems)
    return found


def fda_forms(nci: dict[str, str], page: dict[str, str]) -> list[FdaForm]:
    """Every term of the NCI file or the FDA page, in alphabetical order."""
    forms = [
        FdaForm(code=code, nci_term=nci.get(code, ""), fda_page_term=page.get(code, ""))
        for code in nci.keys() | page.keys()
    ]
    return sorted(
        forms, key=lambda form: ((form.nci_term or form.fda_page_term), form.code)
    )


# Reading the CUM ----------------------------------------------------------------
#
# DuckDB and the catalog are imported when a release is read. The lists of the package
# are read without them, so the normalizer runs in a browser with Python alone.


def connect() -> "duckdb.DuckDBPyConnection":
    """A database in memory, to read a release."""
    import duckdb

    return duckdb.connect()


def quoted(path: Path) -> str:
    """The path of a file as SQL writes it."""
    from colombia_medicines_catalog.sql import quote_text

    return quote_text(path.as_posix())


def cum_forms(release: Path) -> tuple[list[CumForm], int]:
    """Each form in the release, most used first, and the registrations with none."""
    _need(release, FORM_TABLES)
    registros = quoted(release / "registros.parquet")
    presentaciones = quoted(release / "presentaciones.parquet")
    with connect() as connection:
        rows = connection.execute(
            "WITH p AS (SELECT source_dataset, expediente, count(*) AS n "
            f"FROM read_parquet({presentaciones}) GROUP BY ALL) "
            "SELECT formafarmaceutica, count(*), coalesce(sum(p.n), 0) "
            f"FROM read_parquet({registros}) "
            "LEFT JOIN p USING (source_dataset, expediente) "
            "WHERE formafarmaceutica IS NOT NULL "
            "GROUP BY formafarmaceutica ORDER BY 2 DESC, 1"
        ).fetchall()
        empty = connection.execute(
            f"SELECT count(*) FROM read_parquet({registros}) "
            "WHERE formafarmaceutica IS NULL"
        ).fetchone()
    forms = [CumForm(str(form), int(n), int(p)) for form, n, p in rows]
    return forms, int(empty[0]) if empty else 0


def cum_units(release: Path) -> tuple[list[CumUnit], int]:
    """Each unit in the release, most used first, and the components with none.

    A unit is counted as written: "mg" and "MG" are two units here.
    """
    _need(release, UNIT_TABLES)
    composicion = quoted(release / "composicion.parquet")
    with connect() as connection:
        rows = connection.execute(
            "SELECT unidadmedida, count(*), "
            "count(DISTINCT (source_dataset, expediente)) "
            f"FROM read_parquet({composicion}) "
            "WHERE unidadmedida IS NOT NULL "
            "GROUP BY unidadmedida ORDER BY 2 DESC, 1"
        ).fetchall()
        empty = connection.execute(
            f"SELECT count(*) FROM read_parquet({composicion}) "
            "WHERE unidadmedida IS NULL"
        ).fetchone()
    units = [CumUnit(str(unit), int(n), int(r)) for unit, n, r in rows]
    return units, int(empty[0]) if empty else 0


def cum_ingredients(release: Path) -> tuple[list[CumIngredient], int]:
    """Each text of an ingredient, most used first, and the components with none."""
    _need(release, UNIT_TABLES)
    composicion = quoted(release / "composicion.parquet")
    with connect() as connection:
        rows = connection.execute(
            "SELECT principioactivo, count(*), "
            "list(DISTINCT (source_dataset, expediente)) "
            f"FROM read_parquet({composicion}) "
            "WHERE principioactivo IS NOT NULL "
            "GROUP BY principioactivo ORDER BY 2 DESC, 1"
        ).fetchall()
        empty = connection.execute(
            f"SELECT count(*) FROM read_parquet({composicion}) "
            "WHERE principioactivo IS NULL"
        ).fetchone()
    texts = [
        CumIngredient(
            text=str(text),
            components=int(n),
            registrations=len(found),
            held_out_registrations=sum(held_out(str(number)) for _, number in found),
        )
        for text, n, found in rows
    ]
    return texts, int(empty[0]) if empty else 0


def cum_products(release: Path) -> tuple[list[CumProduct], int]:
    """Each product with its ingredients, most used first.

    Also returns how many registrations are held out.
    """
    _need(release, PRODUCT_TABLES)
    presentaciones = quoted(release / "presentaciones.parquet")
    composicion = quoted(release / "composicion.parquet")
    with connect() as connection:
        rows = connection.execute(
            "WITH c AS (SELECT source_dataset, expediente, consecutivocum, "
            "list_sort(list(DISTINCT principioactivo)) AS texts "
            f"FROM read_parquet({composicion}) "
            "WHERE principioactivo IS NOT NULL GROUP BY ALL) "
            "SELECT producto, texts, list(DISTINCT (source_dataset, expediente)) "
            f"FROM read_parquet({presentaciones}) "
            "LEFT JOIN c USING (source_dataset, expediente, consecutivocum) "
            "WHERE producto IS NOT NULL GROUP BY producto, texts"
        ).fetchall()
    products = []
    set_apart: set[tuple[str, str]] = set()
    for product, texts, found in rows:
        apart = {row for row in found if held_out(str(row[1]))}
        set_apart |= apart
        joined = join_texts(sorted(map(str, texts or ())))
        products.append(CumProduct(str(product), joined, len(found), len(apart)))
    products.sort(key=lambda row: (-row.registrations, row.product, row.ingredients))
    return products, len(set_apart)


def cum_atc(release: Path) -> list[CumAtc]:
    """Each code with the ingredients of the products that declare it."""
    _need(release, ATC_TABLES)
    composicion = quoted(release / "composicion.parquet")
    atc = quoted(release / "atc.parquet")
    with connect() as connection:
        rows = connection.execute(
            "WITH c AS (SELECT source_dataset, expediente, consecutivocum, "
            "list_sort(list(DISTINCT principioactivo)) AS texts "
            f"FROM read_parquet({composicion}) "
            "WHERE principioactivo IS NOT NULL GROUP BY ALL), "
            "a AS (SELECT source_dataset, expediente, consecutivocum, atc, "
            "list_sort(list(DISTINCT descripcionatc)) AS names "
            f"FROM read_parquet({atc}) GROUP BY ALL) "
            "SELECT texts, atc, names, list(DISTINCT (source_dataset, expediente)) "
            "FROM c LEFT JOIN a USING (source_dataset, expediente, consecutivocum) "
            "GROUP BY ALL"
        ).fetchall()
    found: dict[tuple[str, str], tuple[set[str], set[tuple[str, str]]]] = {}
    for texts, code, names, numbers in rows:
        ordered = sorted(map(str, texts))
        named, registrations = found.setdefault(
            (join_texts(ordered), str(code or "")), (set(), set())
        )
        registrations.update(numbers)
        named.update(
            text
            for text in ordered
            if any(names_text(str(name), text) for name in names or ())
        )
    lists = [
        CumAtc(
            ingredients=joined,
            atc=code,
            named=join_texts(sorted(named)),
            registrations=len(numbers),
            held_out_registrations=sum(held_out(str(number)) for _, number in numbers),
        )
        for (joined, code), (named, numbers) in found.items()
    ]
    return sorted(lists, key=lambda row: (row.ingredients, row.atc))


# Words of the name of a code that do not say which substance it is.
LINKS = frozenset(
    {"DE", "DEL", "LA", "EL", "LOS", "LAS", "EN", "PARA", "POR"}
    | {"ACIDO", "ACID", "BASE", "COAGULACION"}
)
# What the name of a code adds to a substance that is already named.
ASIDE = re.compile(r"\( ?(?:VIT [A-Z]\d*|LEVOROTATORIA|99MTC) ?\)")
SALT_WORDS = (
    SALTS
    | CATIONS
    | METALS
    | METAL_ADJECTIVES
    | {"MEDOXIMIL", "MONOHIDRATO", "SULFONATO"}
)
# Letters that Spanish, English and misspelled names change for one another.
SOUNDS = (
    ("PH", "F"), ("TH", "T"), ("CH", "C"), ("QU", "C"), ("SC", "C"),
    ("Y", "I"), ("Z", "C"), ("K", "C"), ("S", "C"),
)  # fmt: skip
ENDING = re.compile(r"(?:ICO|ICA|ATO|INA|INO|INE|IN|IDO|IDA|IDE|UM|O|A|E)$")
# A shorter word tells substances apart with one letter.
LONG = 7


def names_text(name: str, text: str) -> bool:
    """Whether the CUM's name of an ATC code names the substance of a text.

    Every word of the name has to be in the text, without its ending: "GABAPENTIN"
    names "GABAPENTINA". So the name of a group or of a combination names no text.
    A salt counts only when the name has nothing else, as in "SODIO CLORURO".
    """
    wanted = _name_words(ASIDE.sub(" ", plain(name)))
    wanted = [word for word in wanted if word not in SALT_WORDS] or wanted
    words = _name_words(plain(text))
    stems = {_stem(word) for word in words}
    # "ACETIL COLINA" and "CLORHEXIDINAGLUCONATO" are written without care.
    glued = [_stem("".join(words[start : start + 2])) for start in range(len(words))]

    def there(word: str) -> bool:
        stem = _stem(word)
        if stem in stems:
            return True
        return len(stem) >= LONG and (
            any(each.startswith(stem) for each in glued)
            or any(len(each) >= LONG and _slip(stem, each) for each in stems)
        )

    return bool(wanted) and all(there(word) for word in wanted)


def _name_words(text: str) -> list[str]:
    found = re.findall(r"[A-Z]+|\d+[A-Z]?", text)
    return [word for word in found if word not in LINKS]


def _stem(word: str) -> str:
    """The word without its ending, with one letter for each sound."""
    word = METAL_OF.get(word, word)
    if len(word) < 4 or not word.isalpha():
        return word
    word = re.sub(r"(?<=[A-Z]{4}[AEIO])S$", "", word)
    for letters, one in SOUNDS:
        word = word.replace(letters, one)
    word = re.sub(r"(.)\1", r"\1", word)
    short = ENDING.sub("", word)
    return short if len(short) >= 4 else word


def _slip(one: str, other: str) -> bool:
    """Whether a letter is missing or two letters are in each other's place."""
    short, long = sorted((one, other), key=len)
    if len(long) == len(short) + 1:
        return any(long[:at] + long[at + 1 :] == short for at in range(len(long)))
    apart = [at for at in range(len(short)) if short[at] != long[at]]
    return (
        len(short) == len(long)
        and len(apart) == 2
        and apart[1] == apart[0] + 1
        and short[apart[0]] == long[apart[1]]
        and short[apart[1]] == long[apart[0]]
    )


def join_texts(texts: Sequence[str]) -> str:
    """Several texts in one field; a semicolon of a text is written "\\;"."""
    return "; ".join(text.replace(";", "\\;") for text in texts)


def split_texts(joined: str) -> list[str]:
    """The texts that `join_texts` joined."""
    parts = re.split(r"(?<!\\); ", joined) if joined else []
    return [part.replace("\\;", ";") for part in parts]


def held_out(expediente: str) -> bool:
    """Whether a registration is in the fifth never used to write the rules.

    It depends only on the registration number, so all the texts of a
    registration are always on the same side, in every release.
    """
    return int(hashlib.sha256(expediente.encode()).hexdigest(), 16) % 5 == 0


def _need(release: Path, tables: Sequence[str]) -> None:
    missing = [name for name in tables if not (release / name).is_file()]
    if missing:
        raise SourceError(
            [f"the release in {release} has no {name}" for name in missing]
        )


def latest_release(token: str | None) -> Path:
    """A checked copy of the newest published release of the CUM catalog."""
    from colombia_medicines_catalog import fetch

    try:
        return fetch.latest_published(fetch.cache_dir(), token=token).folder
    except fetch.FetchError as error:
        raise SourceError(error.problems) from None


# Downloading --------------------------------------------------------------------

Opener = Callable[..., IO[bytes]]


def download(
    url: str,
    *,
    open_url: Opener = urllib.request.urlopen,
    pause: float = 5.0,
) -> bytes:
    """The body at `url`, trying up to three times when the server fails.

    A missing page (HTTP 4xx) is not tried again. Raises `SourceError`.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last = ""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with open_url(request, timeout=TIMEOUT_SECONDS) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            error.close()
            last = f"HTTP {error.code}"
            if error.code < 500:
                raise SourceError((f"{url} answered {last}",)) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            last = str(getattr(error, "reason", error))
        if attempt < ATTEMPTS:
            time.sleep(pause)
    raise SourceError(
        (f"{url} could not be downloaded in {ATTEMPTS} attempts: {last}",)
    )


def now() -> datetime:
    return datetime.now(UTC)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# Writing the lists --------------------------------------------------------------

# Each list and the kind of row it holds.
LISTS: dict[str, type] = {
    "invima_circular_420_vocabulary.csv": InvimaForm,
    "invima_circular_420_codes.csv": InvimaCode,
    "fda_dosage_forms.csv": FdaForm,
    "cum_dosage_forms.csv": CumForm,
    "fda_units.csv": FdaUnit,
    "cum_units.csv": CumUnit,
    "cum_ingredients.csv": CumIngredient,
    "cum_products.csv": CumProduct,
    "cum_atc.csv": CumAtc,
}


def build(dest: Path, release: Path) -> Report:
    """Download the sources, read them and write the lists to `dest`.

    Every source is read before anything is written, so a source that cannot
    be read leaves `dest` as it was. Raises `SourceError`.
    """
    downloads: dict[str, tuple[str, datetime, bytes]] = {}
    for key, url in (
        ("invima_circular_420", INVIMA_URL),
        ("fda_dosage_forms_page", FDA_PAGE_URL),
        ("nci_spl_subsets", NCI_URL),
    ):
        downloads[key] = (url, now(), download(url))
    problems: list[str] = []
    vocabulary: list[InvimaForm] = []
    codes: list[InvimaCode] = []
    page: dict[str, str] = {}
    page_date: date | None = None
    nci: dict[str, str] = {}
    try:
        vocabulary, codes = read_invima_circular(
            _text(downloads["invima_circular_420"])
        )
    except SourceError as error:
        problems.extend(f"INVIMA: {problem}" for problem in error.problems)
    try:
        page, page_date = read_fda_page(_text(downloads["fda_dosage_forms_page"]))
    except SourceError as error:
        problems.extend(f"FDA: {problem}" for problem in error.problems)
    try:
        nci = read_nci_subset(_text(downloads["nci_spl_subsets"]))
    except SourceError as error:
        problems.extend(f"NCI: {problem}" for problem in error.problems)
    fda_units: list[FdaUnit] = []
    try:
        fda_units = read_nci_units(_text(downloads["nci_spl_subsets"]))
    except SourceError as error:
        problems.extend(f"NCI: {problem}" for problem in error.problems)
    cum: list[CumForm] = []
    without_form = 0
    try:
        cum, without_form = cum_forms(release)
    except SourceError as error:
        problems.extend(f"CUM: {problem}" for problem in error.problems)
    units: list[CumUnit] = []
    without_unit = 0
    try:
        units, without_unit = cum_units(release)
    except SourceError as error:
        problems.extend(f"CUM: {problem}" for problem in error.problems)
    ingredients: list[CumIngredient] = []
    without_ingredient = 0
    try:
        ingredients, without_ingredient = cum_ingredients(release)
    except SourceError as error:
        problems.extend(f"CUM: {problem}" for problem in error.problems)
    products: list[CumProduct] = []
    products_held_out = 0
    try:
        products, products_held_out = cum_products(release)
    except SourceError as error:
        problems.extend(f"CUM: {problem}" for problem in error.problems)
    atc: list[CumAtc] = []
    try:
        atc = cum_atc(release)
    except SourceError as error:
        problems.extend(f"CUM: {problem}" for problem in error.problems)
    if problems:
        raise SourceError(problems)

    lists: dict[str, list[Any]] = {
        "invima_circular_420_vocabulary.csv": vocabulary,
        "invima_circular_420_codes.csv": codes,
        "fda_dosage_forms.csv": fda_forms(nci, page),
        "cum_dosage_forms.csv": cum,
        "fda_units.csv": fda_units,
        "cum_units.csv": units,
        "cum_ingredients.csv": ingredients,
        "cum_products.csv": products,
        "cum_atc.csv": atc,
    }
    manifest: dict[str, Any] = {
        key: {
            "url": url,
            "retrieved_at": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bytes": len(body),
            "sha256": sha256(body),
        }
        for key, (url, moment, body) in downloads.items()
    }
    manifest["fda_dosage_forms_page"]["content_date"] = (
        page_date.isoformat() if page_date else None
    )
    manifest["nci_spl_subsets"]["subsets"] = [DOSAGE_FORM_SUBSET, UCUM_SUBSET]
    manifest["cum"] = {
        "release": _release_tag(release),
        "sha256": _release_checksums(release),
        "registrations_without_form": without_form,
        "components_without_unit": without_unit,
        "components_without_ingredient": without_ingredient,
        "registrations_held_out": products_held_out,
    }
    rows = {name: len(items) for name, items in lists.items()}
    manifest["files"] = rows

    dest.mkdir(parents=True, exist_ok=True)
    for name, items in lists.items():
        _write_csv(dest / name, LISTS[name], items)
    _write_text(
        dest / MANIFEST, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    return Report(dest=dest, rows=rows)


def check(dest: Path, release: Path) -> list[str]:
    """How each list in `dest` differs from the sources today; empty if none."""
    with tempfile.TemporaryDirectory() as scratch:
        fresh = Path(scratch)
        build(fresh, release)
        changes = []
        for name in LISTS:
            if not (dest / name).is_file():
                changes.append(f"{name}: missing")
                continue
            old = (dest / name).read_text(encoding="utf-8").splitlines()
            new = (fresh / name).read_text(encoding="utf-8").splitlines()
            if old == new:
                continue
            if old[:1] != new[:1]:
                changes.append(f"{name}: columns changed")
                continue
            added = len(set(new[1:]) - set(old[1:]))
            removed = len(set(old[1:]) - set(new[1:]))
            parts = [
                f"{count} {'row' if count == 1 else 'rows'} {verb}"
                for count, verb in ((added, "added"), (removed, "removed"))
                if count
            ]
            changes.append(f"{name}: {', '.join(parts) or 'rows reordered'}")
        return changes


def read_list(dest: Path, name: str) -> list[Any]:
    """Read back a list that `build` wrote, one item per row.

    Raises `SourceError` if the file does not have the list's columns.
    """
    kind = LISTS[name]
    columns = fields(kind)
    with (dest / name).open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        header = next(rows, [])
        if header != [column.name for column in columns]:
            expected = ", ".join(column.name for column in columns)
            raise SourceError([f"{name}: the columns should be {expected}"])
        return [
            kind(
                *(
                    int(value) if column.type is int else value
                    for column, value in zip(columns, row, strict=True)
                )
            )
            for row in rows
        ]


def _text(download: tuple[str, datetime, bytes]) -> str:
    return download[2].decode("utf-8")


def _release_tag(release: Path) -> str:
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    return f"data-{manifest['snapshot']}"


def _release_checksums(release: Path) -> dict[str, str]:
    sums = {}
    for line in (release / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        sums[name] = digest
    return {name: sums.get(name, "") for name in CUM_TABLES}


def _write_csv(path: Path, kind: type, items: list[Any]) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([field.name for field in fields(kind)])
    writer.writerows(astuple(item) for item in items)
    _write_text(path, buffer.getvalue())


def _write_text(path: Path, text: str) -> None:
    # Written next to the file and then put in its place.
    partial = path.with_name(path.name + ".partial")
    partial.write_bytes(text.encode("utf-8"))
    partial.replace(path)
