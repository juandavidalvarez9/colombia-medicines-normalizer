"""The Docker image: it is built, and what it answers is what the package gives.

`uv run poe test-image` runs these. They need Docker, so the other checks leave them
out.
"""

import json
import subprocess
import time
from collections.abc import Iterator
from urllib.request import Request, urlopen

import pytest

from colombia_medicines_normalizer import __version__
from colombia_medicines_normalizer.normalizer import normalize
from colombia_medicines_normalizer.output import as_json

from .conftest import ROOT
from .test_demo import TEXTS

pytestmark = pytest.mark.image
IMAGE = "colnorm-test"


def docker(*args: str) -> str:
    result = subprocess.run(
        ["docker", *args], capture_output=True, text=True, check=False, timeout=600
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.fixture(scope="module")
def container() -> Iterator[str]:
    """The image running, once its own health check says that it is ready."""
    docker("build", "--tag", IMAGE, str(ROOT))
    name = docker("run", "--detach", "--publish", "127.0.0.1::8000", IMAGE)
    try:
        for _ in range(60):
            state = docker("inspect", "--format", "{{.State.Health.Status}}", name)
            if state == "healthy":
                break
            time.sleep(1)
        else:
            pytest.fail(f"it is {state}: {docker('logs', name)}")
        yield name
    finally:
        docker("rm", "--force", name)


@pytest.fixture(scope="module")
def address(container: str) -> str:
    return "http://" + docker("port", container, "8000/tcp")


def test_it_gives_what_the_package_gives(address: str) -> None:
    asked = Request(
        f"{address}/normalize",
        data=json.dumps({"descriptions": TEXTS}).encode(),
        headers={"Content-Type": "application/json"},
    )

    with urlopen(asked, timeout=30) as answer:
        found = json.load(answer)["results"]

    assert found == [json.loads(as_json(normalize(text))) for text in TEXTS]


def test_it_has_this_version(address: str) -> None:
    with urlopen(f"{address}/health", timeout=30) as answer:
        assert json.load(answer)["version"] == __version__


def test_it_does_not_run_as_root(container: str) -> None:
    assert docker("exec", container, "id", "-u") != "0"
