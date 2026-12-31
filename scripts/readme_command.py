"""Run the README's command as a stranger would, and compare what it prints.

The README shows one line that starts with `uvx ` and, under it, what it prints. This
script runs that exact line in an empty folder, with the package installed by uvx, and
passes when the output is the one of the README. `--from` replaces where the package
comes from: the workflows give the wheel built from a change, or the version just
published on PyPI.

A version just published can take a minute to show up on PyPI, so a failed attempt is
tried again, after a pause, asking uv to read the index again.

    uv run python scripts/readme_command.py [--from SPEC] [--attempts N]
"""

import argparse
import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
SHOWN = re.compile(
    r"^```console\n(uvx [^\n]+)\n```\n.*?^```text\n(.*?)^```", re.MULTILINE | re.DOTALL
)
PAUSE_SECONDS = 30


def shown(readme: str, spec: str | None) -> tuple[list[str], list[str]]:
    """The README's command, with its package from `spec` if given, and its output."""
    found = SHOWN.findall(readme)
    if len(found) != 1:
        raise ValueError(
            "the README needs exactly one line that starts with `uvx `, with what it "
            f"prints under it, not {len(found)}"
        )
    words = shlex.split(found[0][0])
    if spec is not None:
        # A wheel given by path must still be found from another folder.
        path = Path(spec)
        words[words.index("--from") + 1] = str(
            path.resolve() if path.exists() else spec
        )
    return words, found[0][1].splitlines()


def uvx() -> list[str]:
    """How to start uvx on this machine; on Windows it is uvx.exe."""
    found = shutil.which("uvx")
    if found is None:
        raise SystemExit("uvx is not installed")
    return [found]


def main(argv: Sequence[str] | None = None) -> int:
    # What the README prints has accents, and a Windows log may not know them.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="spec", help="install the package from here")
    parser.add_argument("--attempts", type=int, default=1, help="tries before failing")
    args = parser.parse_args(argv)

    words, expected = shown(README.read_text(encoding="utf-8"), args.spec)
    print("$ " + shlex.join(words), flush=True)
    for attempt in range(1, args.attempts + 1):
        refresh = ["--refresh"] if attempt > 1 else []
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run(
                [*uvx(), *refresh, *words[1:]],
                cwd=empty,
                # A person sees the accents in the terminal. Here the output goes to a
                # pipe, where Windows would write them in another encoding.
                env={**os.environ, "PYTHONUTF8": "1"},
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        if result.returncode == 0 and result.stdout.splitlines() == expected:
            print("It prints what the README says.")
            return 0
        if result.returncode == 0:
            print("It does not print what the README says:")
            print("\n".join(expected))
        if attempt < args.attempts:
            time.sleep(PAUSE_SECONDS)
    print(f"the command did not work after {args.attempts} attempts")
    return 1


if __name__ == "__main__":
    sys.exit(main())
