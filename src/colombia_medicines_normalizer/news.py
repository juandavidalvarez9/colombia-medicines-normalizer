"""What the sources say today that the lists of the package do not have.

`sources.check` compares whole files, so a new release of the CUM always differs: its
counts change every month. Here only what somebody has to look at is news: a dosage
form, a unit or an active ingredient that the CUM did not have, and any change in the
terms of the FDA or in Circular 420.

Each source is read apart from the others, so one that is down does not hide what is new
in the rest, and is never taken for a change. Nothing is written in any list.
"""

import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from http.client import HTTPException
from pathlib import Path

from colombia_medicines_normalizer import ingredients, sources
from colombia_medicines_normalizer.sources import CumIngredient, SourceError

CUM, NCI, FDA_PAGE, INVIMA = "cum", "nci", "fda_page", "invima"
SOURCES = {
    CUM: "The CUM, in the newest release of colombia-medicines-catalog",
    NCI: "The NCI file of FDA terms",
    FDA_PAGE: "The FDA page of dosage forms",
    INVIMA: "INVIMA's Circular 420",
}
# INVIMA publishes the CUM every month: two in a row are missing.
OLD_DAYS = 65
# With more than these of one kind, the source writes in another way and nobody can
# look at them one by one.
MANY = 200


@dataclass(frozen=True)
class Finding:
    """Something to look at. `key` is the same every week that it is found."""

    source: str
    kind: str
    key: str
    text: str


@dataclass(frozen=True)
class Unread:
    """A source that could not be compared, and why: this is not a change.

    `state` is "down" when it could not be downloaded, "unexpected" when what came is
    not what the source used to be, and "old" when the CUM has no new release.
    """

    source: str
    state: str
    why: str


@dataclass
class News:
    """What was found, the sources that were compared and the ones that were not."""

    release: str = ""
    read: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    unread: list[Unread] = field(default_factory=list)
    # New texts of the CUM that the rules can read, with what they lead to.
    other_texts: list[tuple[str, str]] = field(default_factory=list)


class _Unexpected(Exception):
    """What was downloaded does not look like the source."""


def look(
    dest: Path,
    find_release: Callable[[], Path],
    today: date,
    ingredients_dir: Path = ingredients.DEFAULT_DIR,
) -> News:
    """Compare each source, as it is today, with the lists in `dest`."""
    news = News()
    readers: dict[str, Callable[[], list[Finding]]] = {
        CUM: lambda: _cum(dest, find_release, today, ingredients_dir, news),
        NCI: lambda: _nci(dest),
        FDA_PAGE: lambda: _fda_page(dest),
        INVIMA: lambda: _invima(dest),
    }
    for source, read in readers.items():
        try:
            found = read()
        except _Unexpected as error:
            news.unread.append(Unread(source, "unexpected", str(error)))
        except (SourceError, OSError, HTTPException) as error:
            news.unread.append(Unread(source, "down", _one_line(error)))
        else:
            news.read.append(source)
            news.findings += _not_too_many(found)
    return news


# Each source --------------------------------------------------------------------


def _cum(
    dest: Path,
    find_release: Callable[[], Path],
    today: date,
    ingredients_dir: Path,
    news: News,
) -> list[Finding]:
    import duckdb

    release = find_release()
    try:
        tag = sources._release_tag(release)
        forms = [row.form for row in sources.cum_forms(release)[0]]
        units = [row.unit for row in sources.cum_units(release)[0]]
        texts = sources.cum_ingredients(release)[0]
        published = date.fromisoformat(tag.removeprefix("data-"))
    except (SourceError, duckdb.Error, ValueError, KeyError) as error:
        raise _Unexpected(_one_line(error)) from None
    known_forms = [row.form for row in sources.read_list(dest, "cum_dosage_forms.csv")]
    known_units = [row.unit for row in sources.read_list(dest, "cum_units.csv")]
    known_texts = sources.read_list(dest, "cum_ingredients.csv")
    _whole("dosage forms", known_forms, forms)
    _whole("units", known_units, units)
    _whole("ingredients", [row.text for row in known_texts], [r.text for r in texts])

    news.release = tag
    days = (today - published).days
    if days > OLD_DAYS:
        why = (
            f"the newest release is {tag}, and INVIMA publishes every month: either it "
            "has not, or the catalog has stopped making releases"
        )
        news.unread.append(Unread(CUM, "old", why))
    return [
        *(
            Finding(CUM, "New dosage forms", f"form {text}", text)
            for text in _new(known_forms, forms)
        ),
        *(
            Finding(CUM, "New units", f"unit {text}", text)
            for text in _new(known_units, units)
        ),
        *_ingredients(known_texts, texts, ingredients_dir, news),
    ]


def _ingredients(
    known: list[CumIngredient], today: list[CumIngredient], folder: Path, news: News
) -> list[Finding]:
    """The ingredients that the list does not have, read in the new texts.

    Most new texts only write a known ingredient in another way, and some name what is
    not active, such as a flavour. They are not news: they go to `news.other_texts`.
    """
    before = {row.text for row in known}
    new = {row.text for row in today} - before
    if not new:
        return []
    listed, variants, overrides = ingredients.read(folder)
    synonyms, names = ingredients.read_synonyms(folder)
    everything = [*known, *(row for row in today if row.text in new)]
    made, led = ingredients.generate(
        everything, overrides, (listed, variants), synonyms, names
    )
    ids = {row.id for row in listed}
    shown = {row.id: row.name for row in [*listed, *made]}
    same = ingredients.current(listed)
    found: dict[str, list[str]] = {}
    without = []
    for row in led:
        if row.text not in new:
            continue
        if row.flag == "not_active":
            news.other_texts.append((row.text, "not an active ingredient"))
        elif not row.ingredient:
            without.append(
                Finding(
                    CUM,
                    "New texts that lead to no ingredient",
                    f"text {row.text}",
                    f"{row.text} ({row.flag})",
                )
            )
        elif row.ingredient in ids:
            each = same.get(row.ingredient, row.ingredient)
            news.other_texts.append((row.text, shown[each]))
        else:
            found.setdefault(row.ingredient, []).append(row.text)
    return [
        *(
            Finding(
                CUM,
                "New active ingredients, as the rules read them",
                f"ingredient {each}",
                f"{shown[each]}: {' | '.join(texts)}",
            )
            for each, texts in sorted(found.items())
        ),
        *without,
    ]


def _nci(dest: Path) -> list[Finding]:
    body = sources.download(sources.NCI_URL)
    terms, units = _expected(
        lambda: (
            sources.read_nci_subset(body.decode("utf-8")),
            sources.read_nci_units(body.decode("utf-8")),
        )
    )
    rows = sources.read_list(dest, "fda_dosage_forms.csv")
    known = {row.code: row.nci_term for row in rows if row.nci_term}
    known_units = {
        row.code: f"{row.ucum} ({row.name})"
        for row in sources.read_list(dest, "fda_units.csv")
    }
    today_units = {row.code: f"{row.ucum} ({row.name})" for row in units}
    return [
        *_changes(NCI, "dosage form terms of the FDA", known, terms),
        *_changes(NCI, "units of the FDA", known_units, today_units),
    ]


def _fda_page(dest: Path) -> list[Finding]:
    body = sources.download(sources.FDA_PAGE_URL)
    terms, _ = _expected(lambda: sources.read_fda_page(body.decode("utf-8")))
    rows = sources.read_list(dest, "fda_dosage_forms.csv")
    known = {row.code: row.fda_page_term for row in rows if row.fda_page_term}
    return _changes(FDA_PAGE, "dosage form terms on the FDA page", known, terms)


def _invima(dest: Path) -> list[Finding]:
    body = sources.download(sources.INVIMA_URL)
    forms, codes = _expected(lambda: sources.read_invima_circular(body.decode("utf-8")))
    known_forms = sources.read_list(dest, "invima_circular_420_vocabulary.csv")
    known_codes = sources.read_list(dest, "invima_circular_420_codes.csv")
    return [
        *_changes(
            INVIMA,
            "forms of the circular",
            {row.name: f"{row.synonyms} [{row.citation}]" for row in known_forms},
            {row.name: f"{row.synonyms} [{row.citation}]" for row in forms},
        ),
        *_changes(
            INVIMA,
            "codes of the circular",
            {row.name: row.code for row in known_codes},
            {row.name: row.code for row in codes},
        ),
    ]


# Comparing ----------------------------------------------------------------------


def _expected[T](read: Callable[[], T]) -> T:
    try:
        return read()
    except (SourceError, UnicodeDecodeError) as error:
        raise _Unexpected(_one_line(error)) from None


def _whole(what: str, known: Iterable[str], today: Iterable[str]) -> None:
    """Refuse a list that lost half of what it had: it came incomplete."""
    before, now = set(known), set(today)
    kept = len(before & now)
    if kept * 2 < len(before):
        raise _Unexpected(
            f"only {kept} of the {len(before)} {what} of the list are there, so it "
            "looks incomplete or written in another way"
        )


def _new(known: Iterable[str], today: Iterable[str]) -> list[str]:
    return sorted(set(today) - set(known))


def _changes(
    source: str, what: str, known: Mapping[str, str], today: Mapping[str, str]
) -> list[Finding]:
    """What was added, removed and written in another way, by code or by name."""
    _whole(what, known, today)
    found = []
    for each in _new(known, today):
        text = f"{each}: {today[each]}"
        found.append(Finding(source, f"New {what}", f"new {what} {text}", text))
    for each in _new(today, known):
        text = f"{each}: {known[each]}"
        found.append(Finding(source, f"Removed {what}", f"removed {what} {text}", text))
    for each in sorted(known.keys() & today.keys()):
        if known[each] != today[each]:
            text = f"{each}: {known[each]} -> {today[each]}"
            found.append(
                Finding(source, f"Changed {what}", f"changed {what} {text}", text)
            )
    return found


def _not_too_many(findings: list[Finding]) -> list[Finding]:
    """One finding in place of the ones of a kind that has too many."""
    kinds: dict[str, list[Finding]] = {}
    for each in findings:
        kinds.setdefault(each.kind, []).append(each)
    kept: list[Finding] = []
    for kind, found in kinds.items():
        if len(found) > MANY:
            text = (
                f"{len(found)}, too many to say one by one. The source may write in "
                f"another way now. The first one is {found[0].text}"
            )
            found = [Finding(found[0].source, kind, f"many {kind}", text)]
        kept += found
    return kept


def _one_line(error: Exception) -> str:
    return " ".join(str(error).split()) or type(error).__name__


# Saying it ----------------------------------------------------------------------


def report(news: News) -> str:
    """What was found, for a person."""
    lines = [f"CUM release: {news.release or 'not read'}"]
    if news.findings:
        lines.append("New in the sources:")
        kind = ""
        for each in news.findings:
            if each.kind != kind:
                kind = each.kind
                lines.append(f"  {kind}:")
            lines.append(f"    - {each.text}")
    elif news.read:
        lines.append("Nothing new in the sources that were compared.")
    if news.other_texts:
        lines.append(
            "New texts of the CUM that the rules can already read "
            f"({len(news.other_texts)}):"
        )
        lines += [f"    - {text} -> {name}" for text, name in news.other_texts]
    if news.unread:
        lines.append("Could not be compared, and this is not a change:")
        lines += [
            f"  - {SOURCES[each.source]} ({each.state}): {each.why}"
            for each in news.unread
        ]
    return "\n".join(lines)


def to_json(news: News) -> str:
    """The same for scripts/tell_news.py."""
    return (
        json.dumps(
            {
                "release": news.release,
                "read": news.read,
                "findings": [vars(each) for each in news.findings],
                "unread": [
                    {"name": SOURCES[each.source], **vars(each)} for each in news.unread
                ],
                "other_texts": len(news.other_texts),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
