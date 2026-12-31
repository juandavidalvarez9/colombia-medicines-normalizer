"""The script that runs the README's command as a stranger would.

The workflows run it on Linux, macOS and Windows: on pull requests with the package
built from the change, and after a release with the one on PyPI. Here, a fake `uvx`
stands in for the real one.
"""

import importlib.util
import json
import shlex
import sys
from pathlib import Path
from types import ModuleType

import pytest

from colombia_medicines_normalizer.cli import main

from .conftest import ROOT

NAME = "colombia-medicines-normalizer"
REAL = (ROOT / "README.md").read_text(encoding="utf-8")
README = f"""# A product

```console
uvx --from {NAME} colnorm normalize "CAFEINA 65 MG"
```

It prints:

```text
CAFEINA 65 MG
  Cafeína: 65 mg
```

```console
uv sync
```

```text
something else
```
"""
GOOD = "CAFEINA 65 MG\n  Cafeína: 65 mg\n"


def load() -> ModuleType:
    script = ROOT / "scripts" / "readme_command.py"
    spec = importlib.util.spec_from_file_location("readme_command", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


readme_command = load()


class FakeUvx:
    """A `uvx` that writes down how it was called and prints one answer in each turn."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.program = folder / "fake_uvx.py"
        self.program.write_text(
            "import json, os, sys\n"
            "from pathlib import Path\n"
            f"folder = Path({str(folder)!r})\n"
            "calls = folder / 'calls.txt'\n"
            "with calls.open('a', encoding='utf-8') as file:\n"
            "    print(json.dumps([sys.argv[1:], os.listdir()]), file=file)\n"
            "turn = len(calls.read_text(encoding='utf-8').splitlines()) - 1\n"
            "answers = json.loads((folder / 'answers.json').read_text('utf-8'))\n"
            "code, out = answers[min(turn, len(answers) - 1)]\n"
            "sys.stdout.write(out)\n"
            "sys.exit(code)\n",
            encoding="utf-8",
        )

    def answers(self, *each: tuple[int, str]) -> None:
        text = json.dumps(each)
        (self.folder / "answers.json").write_text(text, encoding="utf-8")

    def calls(self) -> list[tuple[list[str], list[str]]]:
        text = (self.folder / "calls.txt").read_text(encoding="utf-8")
        return [(args, files) for args, files in map(json.loads, text.splitlines())]


@pytest.fixture
def uvx(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FakeUvx:
    fake = FakeUvx(tmp_path)
    monkeypatch.setattr(
        readme_command, "uvx", lambda: [sys.executable, str(fake.program)]
    )
    monkeypatch.setattr(readme_command.time, "sleep", lambda _seconds: None)
    (tmp_path / "README.md").write_text(README, encoding="utf-8")
    monkeypatch.setattr(readme_command, "README", tmp_path / "README.md")
    return fake


def test_the_readme_shows_what_its_command_prints(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The same command without uvx: the workflows run it with the real one."""
    words, expected = readme_command.shown(REAL, spec=None)

    assert words[:2] == ["uvx", "--from"]
    assert words[2].endswith(NAME)
    assert words[3] == "colnorm"
    assert main(words[4:]) == 0
    assert capsys.readouterr().out.splitlines() == expected


def test_the_package_can_come_from_elsewhere(tmp_path: Path) -> None:
    words, expected = readme_command.shown(README, spec=f"{NAME}==1.0.0")
    rest = ["colnorm", "normalize", "CAFEINA 65 MG"]
    assert words == ["uvx", "--from", f"{NAME}==1.0.0", *rest]
    assert expected == GOOD.splitlines()

    wheel = tmp_path / "one.whl"
    wheel.write_bytes(b"")
    words, _ = readme_command.shown(README, spec=str(wheel))
    assert words[2] == str(wheel.resolve())


def test_the_readme_must_have_one_such_command() -> None:
    for text in (README + README, "# Nothing\n"):
        with pytest.raises(
            ValueError, match="exactly one line that starts with `uvx `"
        ):
            readme_command.shown(text, spec=None)


def test_it_runs_in_an_empty_folder(uvx: FakeUvx) -> None:
    uvx.answers((0, GOOD))

    assert readme_command.main([]) == 0
    line = f'--from {NAME} colnorm normalize "CAFEINA 65 MG"'
    assert uvx.calls() == [(shlex.split(line), [])]


def test_another_output_fails(uvx: FakeUvx, capsys: pytest.CaptureFixture[str]) -> None:
    uvx.answers((0, "CAFEINA 65 MG\n  Cafeína: 6 mg\n"))

    assert readme_command.main([]) == 1
    assert "does not print what the README says" in capsys.readouterr().out


def test_a_failed_attempt_is_tried_again(
    uvx: FakeUvx, capsys: pytest.CaptureFixture[str]
) -> None:
    uvx.answers((1, "No solution found\n"), (0, GOOD))

    assert readme_command.main(["--attempts", "3"]) == 0
    # A later try asks uv to read the index again.
    assert [args[0] for args, _ in uvx.calls()] == ["--from", "--refresh"]

    uvx.answers((1, ""))
    assert readme_command.main(["--attempts", "2"]) == 1
    assert "did not work after 2 attempts" in capsys.readouterr().out
