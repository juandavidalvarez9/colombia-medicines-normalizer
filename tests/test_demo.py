"""Building the test page: `colnorm demo` writes a static site.

Pyodide is replaced here by a small package with the same file names, so no test needs
the network. The page is opened with the real one in test_demo_browser.py.
"""

import gzip
import io
import json
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from colombia_medicines_normalizer import demo, evaluation, ingredients, labelling
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.normalizer import Lists, Normalizer, normalize
from colombia_medicines_normalizer.output import as_json

SITE = Path(demo.__file__).parent / "site"
INDEX = (SITE / "index.html").read_text(encoding="utf-8")
APP = (SITE / "app.js").read_text(encoding="utf-8")
EXAMPLES = re.findall(r'data-text="(.+)"', INDEX)

# Texts that each test a part of the answer; the browser tests use them too.
TEXTS = (
    *EXAMPLES,
    "loratadina 10 mg tabletas",  # lower case
    "FENERGAN® AMPOLLAS",  # a sign, and only what it comes in
    "DOPARKINEL 250/25 MG COMPRIMIDOS",  # amounts with no ingredient of their own
    "VITA D MK® 2000 UI CAPSULA BLANDA",  # a unit that the page writes its own way
    "RIBOFLAVINA 98% (EQUIVALENTE A 3.4 MG DE VITAMINA B12)",
    "UNA MARCA QUE NO EXISTE 20 MG",
    "CIPROFLOXACINO PARA INFUSION 2 MG/ML",  # a form that is not in the list
    '<b>LORATADINA</b> & "10 MG"',
)


def npm_package(**files: bytes) -> bytes:
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name, data in files.items():
            entry = tarfile.TarInfo(f"package/{name}")
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    return packed.getvalue()


PYODIDE = npm_package(**{name: name.encode() for name in demo.PYODIDE_FILES})


def test_the_site_has_what_the_page_loads(tmp_path: Path) -> None:
    dest = tmp_path / "new" / "site"

    report = demo.build_site(dest, PYODIDE)

    found = {
        path.relative_to(dest).as_posix() for path in dest.rglob("*") if path.is_file()
    }
    assert found == {
        *demo.PAGE,
        demo.META,
        demo.OVERVIEW,
        demo.PACKAGE,
        "pyodide/pyodide.mjs",
        "pyodide/pyodide.asm.mjs",
        "pyodide/pyodide.asm.wasm.gz",
        "pyodide/python_stdlib.zip",
        "pyodide/pyodide-lock.json",
    }
    wasm = (dest / "pyodide" / "pyodide.asm.wasm.gz").read_bytes()
    assert gzip.decompress(wasm) == b"pyodide.asm.wasm"
    meta = json.loads((dest / demo.META).read_text(encoding="utf-8"))
    assert meta["pyodide"] == demo.PYODIDE
    assert meta["first_visit_bytes"] == report.first_visit_bytes > 500_000
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["snapshot"])


def test_a_new_site_replaces_the_old_one_and_nothing_else(tmp_path: Path) -> None:
    dest = tmp_path / "site"
    demo.build_site(dest, PYODIDE)
    (dest / "old.txt").write_text("old", encoding="utf-8")
    demo.build_site(dest, PYODIDE)
    assert not (dest / "old.txt").exists()

    other = tmp_path / "work"
    other.mkdir()
    (other / "thesis.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(demo.DemoError, match="would be lost"):
        demo.build_site(other, PYODIDE)
    assert (other / "thesis.txt").exists()


def test_a_package_that_is_not_pyodide_is_refused(tmp_path: Path) -> None:
    with pytest.raises(demo.DemoError, match="cannot be read"):
        demo.build_site(tmp_path / "site", b"not a package")
    with pytest.raises(demo.DemoError, match=re.escape("pyodide.asm.mjs")):
        demo.build_site(tmp_path / "site", npm_package(**{"pyodide.mjs": b""}))
    assert not (tmp_path / "site").exists()


def test_pyodide_is_checked_against_its_hash() -> None:
    def answer(*_: object, **__: object) -> io.BytesIO:
        return io.BytesIO(PYODIDE)

    with pytest.raises(demo.DemoError, match="has the SHA-512"):
        demo.fetch_pyodide(open_url=answer)


def test_the_package_reads_the_same_with_python_alone(tmp_path: Path) -> None:
    """The browser has no DuckDB and no other package: only Python."""
    with zipfile.ZipFile(io.BytesIO(demo.package_zip())) as archive:
        archive.extractall(tmp_path)
    script = (
        "import sys, json; sys.path.insert(0, sys.argv[1])\n"
        "from colombia_medicines_normalizer import normalizer, output\n"
        "texts = json.loads(sys.stdin.read())\n"
        "print(json.dumps([output.as_json(normalizer.normalize(t)) for t in texts]))\n"
        "print('duckdb' in sys.modules, normalizer.__file__)"
    )

    # -I and -S leave out the installed packages.
    ran = subprocess.run(
        [sys.executable, "-I", "-S", "-c", script, str(tmp_path)],
        input=json.dumps(TEXTS),
        capture_output=True,
        text=True,
        check=False,
    )

    assert ran.returncode == 0, ran.stderr
    answers, where = ran.stdout.splitlines()
    assert json.loads(answers) == [as_json(normalize(text)) for text in TEXTS]
    assert where.startswith(f"False {tmp_path}")


def test_the_package_leaves_out_the_labels_and_is_always_the_same() -> None:
    first = demo.package_zip()
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        data = [name for name in archive.namelist() if "/data/" in name]
    assert len(data) == len(demo.LISTS)
    assert not any("labelling" in name for name in data)
    assert demo.package_zip() == first


# The page ------------------------------------------------------------------------


def test_the_page_says_the_measured_numbers() -> None:
    method = Normalizer(Lists.load(held_out=False)).normalize
    cases = evaluation.cases()
    tallies = evaluation.measure(method, cases)

    def precision(group: str, field: str) -> str:
        return f"{evaluation.score(tallies, group, field).precision.value:.0%}"

    nothing = evaluation.through_the_brand(method, cases).no_ingredient.value
    text = " ".join(INDEX.split())
    assert f"never seen, {nothing:.0%} of the names got none." in text
    assert (
        f"right in {precision('product', 'substances')} of the substances that it "
        f"read, {precision('product', 'strengths')} of the strengths and "
        f"{precision('product', 'form')} of the forms." in text
    )
    raw = precision("composition", "substances")
    assert f"In 100 texts of raw materials, in {raw} of the substances." in text


def test_the_examples_are_not_of_the_labelled_descriptions() -> None:
    labelled = {
        row.text
        for folder, _ in labelling.SETS.values()
        for row in labelling.read(labelling.DESCRIPTIONS, folder)
    }
    assert len(EXAMPLES) >= 5
    assert labelled.isdisjoint(EXAMPLES)


def test_the_page_explains_every_reason() -> None:
    reasons = {flag for flag in ingredients.FLAGS if flag not in ("", "typo")}
    for text in TEXTS:
        reasons.update(normalize(text).missing.values())
    assert {"ambiguous_brand", "unknown_brand", "not_paired", "not_in_list"} <= reasons
    assert {reason for reason in reasons if reason not in APP} == set()


def test_the_page_is_always_light() -> None:
    for name in ("portfolio.css", "style.css"):
        style = (SITE / name).read_text(encoding="utf-8")
        assert "prefers-color-scheme" not in style
    assert '<meta name="color-scheme" content="only light">' in INDEX


def test_the_page_warns_only_before_a_version_is_published() -> None:
    assert '<p id="candidate" hidden>' in INDEX
    (rule,) = re.findall(r'"candidate"\).hidden = /(.+)/\.test\(meta\.version\)', APP)
    assert re.search(rule, "1.0.0") and re.search(rule, "1.10.2")
    assert not re.search(rule, "1.0.0rc1")


def test_the_page_loads_nothing_from_another_site() -> None:
    loaded = re.findall(r'<(?:script|link)[^>]*(?:src|href)="([^"]+)"', INDEX)
    assert loaded
    assert not [address for address in loaded if "//" in address]
    assert "http" not in (SITE / "worker.js").read_text(
        encoding="utf-8"
    ).lower().replace("http ${", "")


# The command ---------------------------------------------------------------------


def test_the_command_builds_the_site(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(demo, "fetch_pyodide", lambda: PYODIDE)

    assert main(["demo", "--dest", str(tmp_path / "site")]) == 0
    assert "The first visit downloads about" in capsys.readouterr().out
    assert (tmp_path / "site" / "index.html").exists()

    assert main(["demo", "--dest", str(tmp_path)]) == 1
    assert "could not be built" in capsys.readouterr().out
