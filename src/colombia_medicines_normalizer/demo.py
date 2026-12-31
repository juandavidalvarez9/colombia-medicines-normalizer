"""The test page: a static site that runs the normalizer in the browser.

`build_site` writes the page and what it needs, so it loads nothing from another site:

- pyodide/: Python for the browser, from the package that Pyodide publishes on npm. The
  largest file is compressed here, and the page unpacks it, so its weight does not
  depend on what the server compresses.
- normalizer.zip: the code of this package and the lists that `normalize` reads.
- meta.json: the versions and the weight of the first visit, which the page shows.
- overview.json: the numbers of its cards and charts. See `overview.py`.

The page runs the same code as `colnorm normalize`, so both give the same. DuckDB is
not needed: it only reads the releases that the lists are made from.
"""

import base64
import gzip
import hashlib
import io
import json
import shutil
import tarfile
import zipfile
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from colombia_medicines_normalizer import __version__, sources
from colombia_medicines_normalizer.overview import overview

DEFAULT_DEST = Path("out") / "site"
PAGE = (
    "index.html",
    "app.js",
    "overview.js",
    "worker.js",
    "style.css",
    # The style that the pages of the products share, copied from the repository
    # juandavidalvarez9.github.io. It is changed there, not here.
    "portfolio.css",
    "portfolio.js",
    "atkinson.woff2",
    "atkinson-license.txt",
)
META = "meta.json"
OVERVIEW = "overview.json"
PACKAGE = "normalizer.zip"

PYODIDE = "314.0.8"
PYODIDE_URL = f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE}.tgz"
# The one that npm publishes: `npm view pyodide@314.0.8 dist.integrity`.
PYODIDE_SHA512 = (
    "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41"
    "dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
)
WASM = "pyodide.asm.wasm"
PYODIDE_FILES = (
    "pyodide.mjs",
    "pyodide.asm.mjs",
    WASM,
    "python_stdlib.zip",
    "pyodide-lock.json",
)

# What `normalize` reads. The labelled descriptions and the other sources stay out.
LISTS = (
    "brands/brands.csv",
    "brands/brand_overrides.csv",
    "forms/dosage_forms.csv",
    "forms/dosage_form_variants.csv",
    "ingredients/ingredients.csv",
    "ingredients/ingredient_variants.csv",
    "ingredients/overrides.csv",
    "sources/cum_ingredients.csv",
)
# A fixed date keeps the bytes of the zip the same for the same files.
DATE = (2026, 1, 1, 0, 0, 0)


class DemoError(Exception):
    """The site could not be built."""


@dataclass(frozen=True)
class DemoReport:
    """What a built site holds."""

    folder: Path
    first_visit_bytes: int


def fetch_pyodide(*, open_url: sources.Opener | None = None) -> bytes:
    """The npm package of Pyodide, checked against the hash written here."""
    package = (
        sources.download(PYODIDE_URL, open_url=open_url)
        if open_url
        else sources.download(PYODIDE_URL)
    )
    found = base64.b64encode(hashlib.sha512(package).digest()).decode()
    if found != PYODIDE_SHA512:
        raise DemoError(f"{PYODIDE_URL} has the SHA-512 {found}, not {PYODIDE_SHA512}")
    return package


def build_site(dest: Path, pyodide: bytes) -> DemoReport:
    """Write the site to `dest`, with the npm package of Pyodide in `pyodide`.

    The site is written next to `dest` and then put in its place, so `dest` is either
    the old site or the whole new one. A folder with anything else is not touched.
    """
    if dest.exists() and any(dest.iterdir()) and not (dest / META).exists():
        raise DemoError(f"{dest} has files that are not of a site, and would be lost")
    runtime = _runtime(pyodide)
    work = dest.with_name(f"{dest.name}.tmp")
    shutil.rmtree(work, ignore_errors=True)
    (work / "pyodide").mkdir(parents=True)
    page = files("colombia_medicines_normalizer") / "site"
    for name in PAGE:
        (work / name).write_bytes((page / name).read_bytes())
    for name, data in runtime.items():
        (work / "pyodide" / name).write_bytes(data)
    (work / PACKAGE).write_bytes(package_zip())
    (work / OVERVIEW).write_text(
        json.dumps(overview(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    weight = sum(download_size(path) for path in work.rglob("*") if path.is_file())
    cum = json.loads(
        (sources.DEFAULT_DEST / sources.MANIFEST).read_text(encoding="utf-8")
    )["cum"]
    meta = {
        "version": __version__,
        "pyodide": PYODIDE,
        "snapshot": cum["release"].removeprefix("data-"),
        "first_visit_bytes": weight,
    }
    (work / META).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    shutil.rmtree(dest, ignore_errors=True)
    work.rename(dest)
    return DemoReport(folder=dest, first_visit_bytes=weight)


def download_size(path: Path) -> int:
    """What a file of the site weighs when it is downloaded: servers compress text."""
    data = path.read_bytes()
    packed = path.name.endswith((".gz", ".zip", ".woff2"))
    return len(data if packed else gzip.compress(data))


def _runtime(package: bytes) -> dict[str, bytes]:
    """The files of Pyodide that the page loads, with the largest one compressed."""
    found: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(package), mode="r:gz") as archive:
            for name in PYODIDE_FILES:
                file = archive.extractfile(f"package/{name}")
                if file is None:
                    raise DemoError(f"the package of Pyodide has no file {name}")
                found[name] = file.read()
    except (tarfile.TarError, OSError, EOFError, KeyError) as error:
        raise DemoError(f"the package of Pyodide cannot be read: {error}") from None
    found[f"{WASM}.gz"] = gzip.compress(found.pop(WASM), mtime=0)
    return found


def package_zip() -> bytes:
    """This package as the browser needs it: its code and the lists it reads."""
    root = files("colombia_medicines_normalizer")
    code = sorted(each.name for each in root.iterdir() if each.name.endswith(".py"))
    names = [*code, *(f"data/{name}" for name in LISTS)]
    info = f"colombia_medicines_normalizer-{__version__}.dist-info/METADATA"
    metadata = (
        "Metadata-Version: 2.1\n"
        "Name: colombia-medicines-normalizer\n"
        f"Version: {__version__}\n"
    )
    content = {
        f"colombia_medicines_normalizer/{name}": (root / name).read_bytes()
        for name in names
    }
    content[info] = metadata.encode()
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name, data in content.items():
            entry = zipfile.ZipInfo(name, DATE)
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, data, compresslevel=9)
    return packed.getvalue()
