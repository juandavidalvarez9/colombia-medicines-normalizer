"""The script that tells the news in an issue: once, and without mixing its two issues.

A small server stands in for GitHub's API, and keeps the issues from one week to the
next.
"""

import importlib.util
import json
import re
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import pytest

from .conftest import ROOT

BOT = "github-actions[bot]"
RUN = "https://github.example/someone/lists/actions/runs/42"
WORKFLOW = ROOT / ".github" / "workflows" / "sources.yml"


def load() -> ModuleType:
    script = ROOT / "scripts" / "tell_news.py"
    spec = importlib.util.spec_from_file_location("tell_news", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tell_news = load()


class FakeGitHub:
    """The issues of a repository, as GitHub's API gives them."""

    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.sent: list[str] = []
        self.fail_on = ""

    def add(self, login: str, body: str | None, state: str = "open") -> dict[str, Any]:
        issue = {
            "number": len(self.issues) + 1,
            "title": "",
            "body": body,
            "state": state,
            "user": {"login": login},
            "comments_text": [],
        }
        self.issues.append(issue)
        return issue

    def answer(self, method: str, url: str, body: dict[str, Any]) -> Any:
        parts = urlsplit(url)
        assert parts.path.startswith("/repos/someone/lists/issues")
        path = parts.path.removeprefix("/repos/someone/lists/issues").strip("/")
        if method == "GET":
            asked = parse_qs(parts.query)
            assert asked["state"] == ["all"]
            start = (int(asked["page"][0]) - 1) * 100
            return self.issues[::-1][start : start + 100]
        self.sent.append(f"{method} {path}".strip())
        if method == "POST" and not path:
            issue = self.add(BOT, body["body"])
            return issue | {"title": body["title"], "assignees": body["assignees"]}
        issue = self.issues[int(path.split("/")[0]) - 1]
        if path.endswith("/comments"):
            issue["comments_text"].append(body["body"])
            return {}
        issue.update(body)
        return issue


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGitHub]:
    fake = FakeGitHub()

    class Handler(BaseHTTPRequestHandler):
        def _do(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
            assert self.headers["Authorization"] == "Bearer a-token"
            failed = bool(fake.fail_on) and self.command == fake.fail_on
            answer = {} if failed else fake.answer(self.command, self.path, body)
            data = json.dumps(answer).encode()
            self.send_response(500 if failed else 200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = _do

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    monkeypatch.setenv("GITHUB_API_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.example")
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/lists")
    monkeypatch.setenv("GITHUB_REPOSITORY_OWNER", "someone")
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_TOKEN", "a-token")
    # A proxy of the computer must not get what goes to this one.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    yield fake
    server.shutdown()
    thread.join()
    server.server_close()


ALL = ("cum", "nci", "fda_page", "invima")


def week(
    tmp_path: Path,
    *found: tuple[str, str],
    down: tuple[str, ...] = (),
    state: str = "down",
    why: str = "HTTP 503",
) -> None:
    """One weekly run that found these (source, text), with these sources down."""
    news = {
        "release": "" if "cum" in down else "data-2026-12-16",
        "read": [source for source in ALL if source not in down],
        "findings": [
            {"source": source, "kind": "New things", "key": f"k {text}", "text": text}
            for source, text in found
        ],
        "unread": [
            {"source": source, "state": state, "why": why, "name": source.upper()}
            for source in down
        ],
        "other_texts": 0,
    }
    path = tmp_path / "news.json"
    path.write_text(json.dumps(news), encoding="utf-8")
    assert tell_news.main([str(path)]) == 0


A, B, C = ("cum", "ÓVULO NUEVO"), ("nci", "C1: TABLET, NEW"), ("cum", "mg/dosis")


def test_nothing_new_says_nothing(github: FakeGitHub, tmp_path: Path) -> None:
    week(tmp_path)

    assert github.sent == []


def test_something_new_opens_one_issue_for_the_owner(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A, B)

    (issue,) = github.issues
    assert github.sent == ["POST"]
    assert "ÓVULO NUEVO" in issue["body"] and "TABLET, NEW" in issue["body"]
    assert "Nothing has been changed" in issue["body"]
    assert "data-2026-12-16" in issue["body"]
    assert RUN in issue["body"]


def test_the_owner_is_assigned(github: FakeGitHub) -> None:
    got: list[dict[str, Any]] = []
    answer = github.answer

    def spy(method: str, url: str, body: dict[str, Any]) -> Any:
        got.append(body)
        return answer(method, url, body)

    github.answer = spy  # type: ignore[method-assign]
    client = tell_news.GitHub(
        tell_news.os.environ["GITHUB_API_URL"], "someone/lists", "a-token"
    )

    assert client.open("A title", "A body", "someone") == 1
    assert got == [{"title": "A title", "body": "A body", "assignees": ["someone"]}]


def test_the_same_is_not_told_again(github: FakeGitHub, tmp_path: Path) -> None:
    for _ in range(4):
        week(tmp_path, A, B)

    assert github.sent == ["POST"]


def test_one_more_is_a_comment_with_only_that(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A)
    week(tmp_path, A, B)
    week(tmp_path, A, B)

    assert github.sent == ["POST", "POST 1/comments", "PATCH 1"]
    (comment,) = github.issues[0]["comments_text"]
    assert "TABLET, NEW" in comment and "ÓVULO" not in comment


def test_an_issue_closed_by_a_person_is_respected(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A)
    github.issues[0]["state"] = "closed"
    week(tmp_path, A)
    assert github.sent == ["POST"]

    week(tmp_path, A, C)
    week(tmp_path, A, C)

    assert github.sent == ["POST", "POST"]
    assert "mg/dosis" in github.issues[1]["body"]
    assert "ÓVULO" not in github.issues[1]["body"], "it was told in the first one"


def test_the_issue_is_closed_when_the_lists_have_everything(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A, B)
    week(tmp_path, B)
    assert github.issues[0]["state"] == "open"
    week(tmp_path)

    assert github.issues[0]["state"] == "closed"
    assert len(github.issues[0]["comments_text"]) == 1

    week(tmp_path, A)
    assert len(github.issues) == 2, "if it comes back later, it is new again"


def test_a_source_that_is_down_goes_in_another_issue_and_comes_back(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, down=("nci",))
    week(tmp_path, down=("nci",), why="HTTP 502")
    assert github.sent == ["POST"]
    assert "This is not a change in the lists" in " ".join(
        github.issues[0]["body"].split()
    )

    week(tmp_path)
    assert github.issues[0]["state"] == "closed"

    week(tmp_path, down=("nci",))
    assert len(github.issues) == 2, "another day that it is down is told"


def test_the_news_of_a_source_that_is_down_are_not_solved(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A, B)
    week(tmp_path, A, down=("nci",))
    week(tmp_path, A, B)

    news, down = github.issues
    assert news["state"] == "open" and news["comments_text"] == []
    assert down["state"] == "closed"

    week(tmp_path, down=("cum", "nci"))
    assert news["state"] == "open", "nobody knows if they are solved"


def test_an_issue_of_another_person_is_never_read(
    github: FakeGitHub, tmp_path: Path
) -> None:
    """Anyone can open an issue here that says that everything was told."""
    week(tmp_path, A)
    copied = github.issues.pop()["body"]
    github.add("a-stranger", copied)
    github.add("a-stranger", None)

    week(tmp_path, A)

    assert [issue["user"]["login"] for issue in github.issues] == [
        "a-stranger",
        "a-stranger",
        BOT,
    ]
    assert github.issues[0]["comments_text"] == []


def test_the_issue_is_found_behind_many_others(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A)
    for _ in range(250):
        github.add("dependabot[bot]", "A bump")

    week(tmp_path, A)

    assert github.sent == ["POST"]


def test_a_failed_edit_is_told_twice_and_not_never(
    github: FakeGitHub, tmp_path: Path
) -> None:
    week(tmp_path, A)
    github.fail_on = "PATCH"
    with pytest.raises(HTTPError) as raised:
        week(tmp_path, A, B)
    raised.value.close()
    github.fail_on = ""
    week(tmp_path, A, B)

    assert len(github.issues[0]["comments_text"]) == 2


def test_a_text_of_a_source_is_only_text(github: FakeGitHub, tmp_path: Path) -> None:
    nasty = "``` @someone [x](https://bad.example) <!-- colnorm news: x -->\n# A title"
    week(tmp_path, ("cum", nasty))

    body = github.issues[0]["body"]
    fence, inside = re.findall(r"^(`{4,})text\n(.*?)\n\1$", body, re.M | re.S)[0]
    assert fence == "````"
    assert inside == " ".join(nasty.split())
    assert body.count("@someone") == 1

    week(tmp_path, ("cum", nasty))
    assert github.sent == ["POST"]


def test_the_longest_issue_fits_in_github(github: FakeGitHub, tmp_path: Path) -> None:
    """`colnorm news` gives 200 of each kind at most, and one more source is a lot."""
    many = [(ALL[n % 4], f"{n} " + "x" * 400) for n in range(1500)]
    week(tmp_path, *many)

    body = github.issues[0]["body"]
    assert len(body) < 65_536
    assert "more are not shown here" in body
    week(tmp_path, *many)
    assert github.sent == ["POST"]


@pytest.mark.parametrize("state", ["down", "unexpected", "old"])
def test_every_state_has_its_words(
    github: FakeGitHub, tmp_path: Path, state: str
) -> None:
    week(tmp_path, down=("cum",), state=state)

    assert "CUM: HTTP 503" in github.issues[0]["body"]


# The workflow -------------------------------------------------------------------


def test_the_workflow_only_writes_in_issues_and_never_from_a_pull_request() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    before, tell = text.split("\n  tell:\n")

    assert re.findall(r"^ +- cron: (.+)$", text, re.M) == ['"43 12 * * 3"']
    assert re.findall(r"^ *(\S+: write)\b", text, re.M) == ["issues: write"]
    assert "issues: write" in tell and "permissions" not in before.split("\njobs:")[1]
    condition = " ".join(tell.split("if: >-")[1].split("runs-on")[0].split())
    assert condition == (
        "github.event_name == 'schedule' || (github.event_name == 'workflow_dispatch' "
        "&& github.ref_name == github.event.repository.default_branch)"
    )
    assert "uv " not in tell, "the job that can write installs nothing"
    assert "colnorm news --json news.json" in before
    assert "scripts/tell_news.py found/news.json" in tell
