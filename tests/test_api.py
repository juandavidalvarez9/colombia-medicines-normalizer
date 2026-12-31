"""The API: it gives the same as the package and answers as its documentation says."""

import json
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest
import uvicorn
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from colombia_medicines_normalizer import __version__, api, labelling
from colombia_medicines_normalizer.cli import main
from colombia_medicines_normalizer.normalizer import Component, Normalized, normalize
from colombia_medicines_normalizer.output import as_json, show

from .test_demo import TEXTS

# Two texts with something that could not be read, and nothing hides it.
NO_OWNER = "AMPICILINA + SULBACTAM 3 G"
NO_INGREDIENT = "ACTRON 400 MG CAPSULAS"


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    with TestClient(api.app) as made:
        yield made


@pytest.fixture(scope="module")
def openapi(client: TestClient) -> dict[str, Any]:
    found: dict[str, Any] = client.get("/openapi.json").json()
    return found


def results(client: TestClient, *texts: str) -> list[dict[str, Any]]:
    answer = client.post("/normalize", json={"descriptions": texts})
    assert answer.status_code == 200, answer.text
    found: list[dict[str, Any]] = answer.json()["results"]
    return found


def as_read(result: dict[str, Any]) -> Normalized:
    """What the package gives, made again from an answer."""
    components = tuple(Component(**each) for each in result["components"])
    return Normalized(**{**result, "components": components})


# The same as the package and the command -------------------------------------------


def test_it_gives_what_the_package_gives_in_the_same_order(client: TestClient) -> None:
    texts = [
        *TEXTS,
        *(
            row.text
            for folder, _ in labelling.SETS.values()
            for row in labelling.read(labelling.DESCRIPTIONS, folder)
        ),
    ]
    assert len(texts) > 600

    found = results(client, *texts)

    assert found == [json.loads(as_json(normalize(text))) for text in texts]


def test_it_gives_what_the_command_prints(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["normalize", *TEXTS]) == 0

    shown = [show(as_read(each)) for each in results(client, *TEXTS)]

    assert "\n".join(shown) == capsys.readouterr().out.rstrip("\n")


def test_what_could_not_be_read_is_said(client: TestClient) -> None:
    mixture, brand = results(client, NO_OWNER, NO_INGREDIENT)

    assert mixture["missing"]["strength"] == "not_paired"
    assert [
        (each["name"], each["amount"], each["unit"]) for each in mixture["components"]
    ] == [("Ampicilina", "", ""), ("Sulbactam", "", ""), ("", "3", "g")]
    assert brand["missing"] == {"ingredient": "ambiguous_brand"}
    assert [each["amount"] for each in brand["components"]] == ["400"]


def test_a_description_that_says_nothing_has_its_result(client: TestClient) -> None:
    (empty,) = results(client, "")

    assert empty["components"] == []
    assert set(empty["missing"]) == {"ingredient", "strength", "form"}
    assert results(client) == []


# As its documentation says ---------------------------------------------------------


def problems(openapi: dict[str, Any], operation: Any, answer: Any) -> list[str]:
    """What an answer has that the documentation does not say."""
    said = operation["responses"].get(str(answer.status_code))
    if said is None:
        return [f"{answer.status_code} is not documented"]
    if "content" not in said:
        return []
    schema = said["content"]["application/json"]["schema"]
    validator = Draft202012Validator({**schema, "components": openapi["components"]})
    return [error.message for error in validator.iter_errors(answer.json())]


BODIES: dict[str, tuple[bytes, int]] = {
    "as it should be": (json.dumps({"descriptions": TEXTS}).encode(), 200),
    "no description": (b'{"descriptions": []}', 200),
    "not JSON": (b"LORATADINA 10 MG", 422),
    "not an object": (b'["LORATADINA 10 MG"]', 422),
    "another name": (b'{"texts": ["LORATADINA 10 MG"]}', 422),
    "one text and not a list": (b'{"descriptions": "LORATADINA 10 MG"}', 422),
    "a number": (b'{"descriptions": [10]}', 422),
    "half a character": (b'{"descriptions": ["\\ud800"]}', 422),
    "not UTF-8": (b'{"descriptions": ["\xe1"]}', 400),
    "the most texts": (
        json.dumps({"descriptions": ["X"] * api.MOST_TEXTS}).encode(),
        200,
    ),
    "too many texts": (
        json.dumps({"descriptions": ["X"] * (api.MOST_TEXTS + 1)}).encode(),
        422,
    ),
    "the longest text": (
        json.dumps({"descriptions": ["X 1 " * (api.LONGEST_TEXT // 4)]}).encode(),
        200,
    ),
    "too long a text": (
        json.dumps({"descriptions": ["X" * (api.LONGEST_TEXT + 1)]}).encode(),
        422,
    ),
    "too many bytes": (b" " * (api.LARGEST_BODY + 1), 413),
}


@pytest.mark.parametrize("body", BODIES)
def test_every_answer_is_as_documented(
    client: TestClient, openapi: dict[str, Any], body: str
) -> None:
    content, status = BODIES[body]
    answer = client.post(
        "/normalize", content=content, headers={"Content-Type": "application/json"}
    )

    assert answer.status_code == status, answer.text[:500]
    assert problems(openapi, openapi["paths"]["/normalize"]["post"], answer) == []


def test_a_body_that_does_not_say_its_size_has_the_same_limit(
    client: TestClient,
) -> None:
    pieces = (b" " * 1_000_000 for _ in range(api.LARGEST_BODY // 1_000_000 + 1))

    answer = client.post(
        "/normalize", content=pieces, headers={"Content-Type": "application/json"}
    )

    assert answer.status_code == 413


def test_the_documentation_has_every_field_and_limit(openapi: dict[str, Any]) -> None:
    schemas = openapi["components"]["schemas"]
    read = json.loads(as_json(normalize("LORATADINA 10 MG TABLETAS")))
    asked = schemas["Descriptions"]["properties"]["descriptions"]

    assert set(openapi["paths"]) == {"/normalize", "/health"}
    assert set(schemas["Normalized"]["properties"]) == set(read)
    assert set(schemas["Component"]["properties"]) == set(read["components"][0])
    assert asked["maxItems"] == api.MOST_TEXTS
    assert asked["items"]["maxLength"] == api.LONGEST_TEXT


def test_an_error_does_not_send_the_text_back(client: TestClient) -> None:
    answer = client.post("/normalize", json={"descriptions": ["SECRETO" * 1_000]})

    assert answer.status_code == 422
    assert "SECRETO" not in answer.text
    assert answer.json()["detail"][0]["loc"] == ["body", "descriptions", 0]


def test_health_says_the_versions(client: TestClient, openapi: dict[str, Any]) -> None:
    answer = client.get("/health")

    assert answer.json() == {"version": __version__, "cum_release": "2026-12-16"}
    assert problems(openapi, openapi["paths"]["/health"]["get"], answer) == []


def test_the_page_of_the_documentation_opens(client: TestClient) -> None:
    assert "/openapi.json" in client.get("/docs").text


def test_the_root_leads_to_the_documentation(
    client: TestClient, openapi: dict[str, Any]
) -> None:
    """It is the address that `colnorm serve` prints, and what a person opens first."""
    answer = client.get("/", follow_redirects=False)

    assert (answer.status_code, answer.headers["location"]) == (307, "/docs")
    assert client.get("/").text == client.get("/docs").text
    assert "/" not in openapi["paths"]


# The command -----------------------------------------------------------------------


def test_serve_listens_only_on_this_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[object] = []
    monkeypatch.setattr(
        uvicorn, "run", lambda app, host, port: asked.append((app, host, port))
    )

    assert main(["serve"]) == 0
    assert main(["serve", "--host", "0.0.0.0", "--port", "9000"]) == 0
    assert asked == [(api.app, "127.0.0.1", 8000), (api.app, "0.0.0.0", 9000)]


def test_serve_answers_a_real_request() -> None:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = subprocess.Popen(
        [
            *(sys.executable, "-m", "colombia_medicines_normalizer"),
            *("serve", "--port", str(port)),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    asked = Request(
        f"http://127.0.0.1:{port}/normalize",
        data=json.dumps({"descriptions": [NO_OWNER]}).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        for _ in range(300):
            try:
                with urlopen(asked, timeout=30) as answer:
                    found = json.load(answer)["results"]
                break
            except URLError:
                assert server.poll() is None, "the server stopped"
                time.sleep(0.1)
        else:
            pytest.fail("the server did not start")
    finally:
        server.terminate()
        server.wait(timeout=30)

    assert found == [json.loads(as_json(normalize(NO_OWNER)))]


def run_python(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=False
    )


def test_without_the_extra_serve_says_what_to_install() -> None:
    result = run_python(
        "import sys; sys.modules['fastapi'] = None\n"
        "from colombia_medicines_normalizer.cli import main\n"
        "sys.exit(main(['serve']))"
    )

    assert result.returncode == 1, result.stderr
    assert "colombia-medicines-normalizer[api]" in result.stdout


def test_the_command_does_not_load_what_only_the_api_needs() -> None:
    result = run_python(
        "import sys\n"
        "from colombia_medicines_normalizer.cli import main\n"
        "main(['normalize', 'LORATADINA 10 MG'])\n"
        "print({'fastapi', 'uvicorn', 'pydantic'} & set(sys.modules))"
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines()[-1] == "set()"
