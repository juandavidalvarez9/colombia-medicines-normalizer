"""The documentation says what the code does.

These tests run the commands the README shows and compare their output with
what the README prints. Two commands are left out on purpose. `uv run poe check`:
CI runs exactly that command, and running it here would start this test suite
again from inside itself. And the one that starts with `uvx`, which needs the
internet: test_readme_command.py runs what it calls, and the "Read with one command"
workflow runs it whole on Linux, macOS and Windows.
"""

import dataclasses
import datetime
import json
import re
import shlex
import subprocess
import tomllib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from colombia_medicines_normalizer import (
    atc,
    brands,
    external,
    forms,
    ingredients,
    labelling,
    sources,
    units,
)
from colombia_medicines_normalizer.api import app

from .conftest import ROOT, copy_project, is_generated, run_uv

README = ROOT / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
PYPROJECT = ROOT / "pyproject.toml"
DATA_CARD = ROOT / "docs" / "data-card.md"
CHECK = "uv run poe check"
REPOSITORY = "https://github.com/juandavidalvarez9/colombia-medicines-normalizer/"
IN_REPOSITORY = re.compile(re.escape(REPOSITORY) + r"(?:blob|tree)/main/([^)\s#]+)")
LINK = re.compile(r"\]\(([^)\s]+)\)")
RELEASE_HEADING = re.compile(r"^## \[([^\]]+)\](?: - (\S+))?$", re.MULTILINE)


def section(markdown: str, title: str) -> str:
    """Return the text under a `## title` heading, up to the next one."""
    match = re.search(
        rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)",
        markdown,
        flags=re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"no '## {title}' section"
    return match.group(1)


def code_blocks(markdown: str, language: str) -> list[str]:
    return re.findall(rf"^```{language}\n(.*?)^```", markdown, re.MULTILINE | re.DOTALL)


def console_examples(markdown: str) -> list[tuple[str, list[str]]]:
    """Return each `$ command` shown in the README with the output under it."""
    examples: list[tuple[str, list[str]]] = []
    for block in code_blocks(markdown, "console"):
        output: list[str] | None = None  # output belongs to the `$` line above it
        for line in block.splitlines():
            if line.startswith("$ "):
                output = []
                examples.append((line.removeprefix("$ "), output))
            elif output is not None:
                output.append(line)
    return examples


def without_comments(markdown: str) -> str:
    return re.sub(r"<!--.*?-->", "", markdown, flags=re.DOTALL)


def markdown_files(root: Path = ROOT) -> list[Path]:
    """Return the project's Markdown files, leaving out what tools created.

    They are sorted by their relative path as text. Sorting the paths
    themselves would give another order on Windows, which ignores case.
    """
    return sorted(
        (path for path in root.rglob("*.md") if not is_generated(path, root)),
        key=lambda path: path.relative_to(root).as_posix(),
    )


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A fresh copy of this project with its dependencies installed."""
    root = copy_project(tmp_path_factory.mktemp("docs") / "project")
    sync = run_uv(root, "sync", "--locked")
    assert sync.returncode == 0, sync.stderr
    return root


def run_readme_command(project: Path, command: str) -> subprocess.CompletedProcess[str]:
    words = shlex.split(command)
    assert words[0] == "uv", f"README commands should start with uv: {command!r}"
    return run_uv(project, *words[1:])


def lines_of(output: str) -> list[str]:
    # Windows prints paths with backslashes; the README shows forward slashes.
    return output.replace("\\", "/").splitlines()


def test_quickstart_commands_run(project: Path) -> None:
    quick_start = section(README.read_text(encoding="utf-8"), "Quick start")
    (block,) = code_blocks(quick_start, "console")
    commands = [line for line in block.splitlines() if line.strip()]
    lock_before = (project / "uv.lock").read_bytes()

    assert CHECK in commands
    result = None
    for command in commands:
        if command == CHECK:
            continue
        result = run_readme_command(project, command)
        assert result.returncode == 0, f"{command}\n{result.stderr}"

    (expected,) = code_blocks(quick_start, "text")
    assert result is not None
    assert lines_of(result.stdout) == expected.splitlines()
    assert (project / "uv.lock").read_bytes() == lock_before


def test_readme_examples_show_real_output(project: Path) -> None:
    # A README may show no `$` example yet; every one it shows must be true.
    examples = console_examples(README.read_text(encoding="utf-8"))

    for command, expected in examples:
        result = run_readme_command(project, command)
        assert lines_of(result.stdout + result.stderr) == expected, command


def test_readme_shows_what_the_api_answers() -> None:
    blocks = code_blocks(section(README.read_text(encoding="utf-8"), "API"), "json")
    (asked, answered) = (json.loads(block) for block in blocks)

    with TestClient(app) as client:
        assert client.post("/normalize", json=asked).json() == answered


def test_readme_shows_how_to_use_it_from_python() -> None:
    """Each line of the example gives what its comment says."""
    part = section(README.read_text(encoding="utf-8"), "Use it")
    (example,) = code_blocks(part, "python")
    code, _, lines = example.partition("\n\n")
    first, *shown = lines.splitlines()
    names: dict[str, object] = {}
    exec(f"{code}\n{first}", names)

    assert len(shown) == 6
    for line in shown:
        expression, _, comment = line.partition("  # ")
        said, _ = json.JSONDecoder().raw_decode(comment)
        assert eval(expression, names) == said, line


def test_readme_links_work_outside_the_repository() -> None:
    """PyPI shows the README too, where a relative link leads nowhere."""
    for name in ("README.md", "LICENSE-DATA.md"):
        targets = LINK.findall((ROOT / name).read_text(encoding="utf-8"))

        assert [
            link for link in targets if not link.startswith(("https://", "#"))
        ] == []


def test_links_to_this_repository_point_to_existing_files() -> None:
    for document in markdown_files():
        found = IN_REPOSITORY.findall(document.read_text(encoding="utf-8"))
        assert [path for path in found if not (ROOT / path).exists()] == [], document


def test_a_candidate_is_not_a_version_of_the_changelog() -> None:
    """Its section gets the number and the date in the change that publishes it."""
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    version = pyproject["project"]["version"]
    releases = [
        name for name, _ in RELEASE_HEADING.findall(CHANGELOG.read_text("utf-8"))
    ]
    readme = README.read_text(encoding="utf-8")

    if re.fullmatch(r"\d+\.\d+\.\d+", version):
        assert version in releases
        assert "not on PyPI yet" not in readme
    else:
        assert re.sub(r"rc\d+$", "", version) not in releases
        assert "not on PyPI yet" in readme


def test_readme_states_its_limits() -> None:
    limits = without_comments(section(README.read_text(encoding="utf-8"), "Limits"))

    assert [line for line in limits.splitlines() if line.startswith("- ")]


@pytest.mark.parametrize(
    "document", markdown_files(), ids=lambda path: str(path.relative_to(ROOT))
)
def test_relative_links_point_to_existing_files(document: Path) -> None:
    # A file that becomes README.md is read from where it will be.
    base = document.parent
    targets = LINK.findall(document.read_text(encoding="utf-8"))

    broken = [
        target
        for target in targets
        if not target.startswith(("http://", "https://", "#", "mailto:"))
        and not (base / target.split("#")[0]).exists()
    ]

    assert broken == []


def test_generated_folders_are_not_checked_for_links(tmp_path: Path) -> None:
    for relative in (
        "README.md",
        "docs/guide.md",
        ".pytest_cache/README.md",
        ".ruff_cache/notes.md",
        ".venv/lib/package/README.md",
        "out/report.md",
        "dist/package/README.md",
        "build/notes.md",
        "src/package/__pycache__/notes.md",
    ):
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text("# notes\n", encoding="utf-8")

    found = [path.relative_to(tmp_path).as_posix() for path in markdown_files(tmp_path)]

    assert found == ["README.md", "docs/guide.md"]


FILES: dict[str, type] = {
    **sources.LISTS,
    **forms.FILES,
    **units.FILES,
    **ingredients.FILES,
    **brands.FILES,
    **atc.FILES,
    **labelling.FILES,
    **external.FILES,
}


@pytest.mark.parametrize("name", list(FILES))
def test_data_card_lists_every_field_of_each_list(name: str) -> None:
    card = DATA_CARD.read_text(encoding="utf-8")
    part = card.split(f"### `{name}`\n", 1)[1].split("\n#", 1)[0]
    fields = [
        line.split("|")[1].strip().strip("`")
        for line in part.splitlines()
        if line.startswith("| `")
    ]

    assert fields == [field.name for field in dataclasses.fields(FILES[name])]


def test_changelog_releases_match_the_version() -> None:
    changelog = CHANGELOG.read_text(encoding="utf-8")
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    (unreleased, *releases) = RELEASE_HEADING.findall(changelog)

    assert unreleased == ("Unreleased", ""), "the first section must be [Unreleased]"
    for version, date in releases:
        assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
        datetime.date.fromisoformat(date)
        assert f"\n[{version}]: https://" in changelog, f"no link for [{version}]"
    numbers = [tuple(map(int, version.split("."))) for version, _ in releases]
    assert numbers == sorted(numbers, reverse=True), "newest release first"
    dates = [date for _, date in releases]
    assert dates == sorted(dates, reverse=True), "newest date first"
    if releases:
        newest, _ = releases[0]
        assert newest == pyproject["project"]["version"]
