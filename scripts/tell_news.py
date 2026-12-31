"""Tell what `colnorm news` found in an issue of this repository, once.

    python scripts/tell_news.py news.json

There are two issues, because they ask for different things: one with what is new in the
sources, and one with the sources that could not be compared. Each issue keeps, in its
first line, a short hash of everything it has told. So each week:

- something that was not told before opens an issue, or a comment if one is open;
- the same as last week says nothing, also if a person has closed the issue;
- when nothing of what was told is left, the issue is closed.

A source that could not be read this week says nothing about what was told of it. The
hashes are read only in the issues that this workflow opened: anyone can open one here.

It needs only Python, so the job that can write in issues installs nothing else.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BOT = "github-actions[bot]"
NEWS, UNREAD = "news", "unread"
MARKER = re.compile(r"\A<!-- colnorm (news|unread):([^>]*)-->")
# GitHub takes 65,536 characters in an issue. The hashes need about 30,000 at most.
SHOWN_CHARACTERS = 25_000
LINE_CHARACTERS = 300
REPOSITORY = "https://github.com/juandavidalvarez9/colombia-medicines-normalizer"
REFRESH = f"{REPOSITORY}/blob/main/docs/data-card.md#how-to-refresh-it"


@dataclass(frozen=True)
class Item:
    """Something to tell: its source, its group, its hash and its text."""

    source: str
    kind: str
    mark: str
    text: str


@dataclass(frozen=True)
class Issue:
    number: int
    is_open: bool
    body: str
    told: frozenset[str]


class GitHub:
    """The few requests to the issues of one repository that this needs."""

    def __init__(self, api: str, repository: str, token: str) -> None:
        self.issues = f"{api}/repos/{repository}/issues"
        self.token = token

    def _send(self, method: str, url: str, body: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(
            url,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.load(response)

    def _all(self) -> Iterator[dict[str, Any]]:
        page = 1
        while True:
            # The newest first. GitHub lists the pull requests here too.
            found = self._send(
                "GET", f"{self.issues}?state=all&per_page=100&page={page}"
            )
            yield from found
            if len(found) < 100:
                return
            page += 1

    def newest(self, kind: str) -> Issue | None:
        """The last issue of this kind that this workflow opened."""
        for each in self._all():
            body = (each["body"] or "").replace("\r\n", "\n")
            marker = MARKER.match(body)
            if each["user"]["login"] == BOT and marker and marker[1] == kind:
                told = frozenset(marker[2].split())
                return Issue(each["number"], each["state"] == "open", body, told)
        return None

    def open(self, title: str, body: str, assignee: str) -> int:
        new = {"title": title, "body": body, "assignees": [assignee]}
        return int(self._send("POST", self.issues, new)["number"])

    def comment(self, number: int, body: str) -> None:
        self._send("POST", f"{self.issues}/{number}/comments", {"body": body})

    def edit(self, number: int, **changes: str) -> None:
        self._send("PATCH", f"{self.issues}/{number}", changes)


# What to tell -------------------------------------------------------------------


def _mark(source: str, key: str) -> str:
    return f"{source}:{hashlib.sha256(key.encode()).hexdigest()[:12]}"


def news_items(news: dict[str, Any]) -> list[Item]:
    return [
        Item(row["source"], row["kind"], _mark(row["source"], row["key"]), row["text"])
        for row in news["findings"]
    ]


def unread_items(news: dict[str, Any]) -> list[Item]:
    # The reason is not in the hash: "HTTP 503" and "HTTP 502" are the same news.
    states = {
        "down": "Could not be downloaded",
        "unexpected": "Came, but is not what it used to be",
        "old": "Has no new release",
    }
    return [
        Item(
            row["source"],
            states[row["state"]],
            _mark(row["source"], row["state"]),
            f"{row['name']}: {row['why']}",
        )
        for row in news["unread"]
    ]


def show(items: Sequence[Item]) -> str:
    """The items by group, as code: a text of a source is never read as Markdown.

    So a text with an @name or a link calls nobody and leads nowhere.
    """
    groups: dict[str, list[str]] = {}
    for item in items:
        line = " ".join(item.text.split())
        if len(line) > LINE_CHARACTERS:
            line = line[: LINE_CHARACTERS - 1] + "…"
        groups.setdefault(item.kind, []).append(line)
    left = SHOWN_CHARACTERS
    parts = []
    for kind, lines in groups.items():
        shown = []
        for line in lines:
            left -= len(line) + 1
            if left > 0:
                shown.append(line)
        ticks = re.findall(r"`+", "\n".join(shown))
        fence = "`" * max([3, *(len(run) + 1 for run in ticks)])
        part = [f"**{kind}** ({len(lines)})", "", fence + "text", *shown, fence]
        if len(shown) < len(lines):
            part += ["", f"{len(lines) - len(shown)} more are not shown here."]
        parts.append("\n".join(part))
    return "\n\n".join(parts)


def first_text(kind: str, items: Sequence[Item], news: dict[str, Any], run: str) -> str:
    """The text of a new issue, without its first line."""
    if kind == UNREAD:
        return "\n\n".join(
            [
                "The weekly look at the sources could not compare all of them. **This "
                "is not a change in the lists**: it only says that nobody knows if "
                "there is one.",
                show(items),
                "A source that is down usually comes back alone, and then this issue "
                "is closed. If it stays open for several weeks, or what came is not "
                "what it used to be, its address or its format may have changed: they "
                "are in `sources.py`.",
                f"[The run that found it]({run})",
            ]
        )
    return "\n\n".join(
        [
            "The weekly look at the sources found what the lists do not have. "
            "**Nothing has been changed**: a person has to look at it first.",
            f"CUM release: {news['release'] or 'not read this week'}",
            show(items),
            "The names of the ingredients are how the rules read the texts, and can be "
            f"wrong. [How to refresh the lists]({REFRESH}). When they have all "
            "this, the issue is closed. If a person closes it before, the same is not "
            "told again.",
            f"[The run that found it]({run})",
        ]
    )


def title(kind: str, items: Sequence[Item]) -> str:
    if kind == UNREAD:
        return "A source of the lists could not be compared"
    return f"New in the sources of the lists: {len(items)} to look at"


# Telling it ---------------------------------------------------------------------


def with_marker(kind: str, marks: frozenset[str], text: str) -> str:
    return f"<!-- colnorm {kind}:{' '.join(['', *sorted(marks), ''])}-->\n{text}"


def tell(
    github: GitHub,
    kind: str,
    items: Sequence[Item],
    not_read: frozenset[str],
    news: dict[str, Any],
    run: str,
    owner: str,
) -> str:
    """Open, comment, close or leave the issue of this kind. Returns what it did."""
    issue = github.newest(kind)
    told = issue.told if issue else frozenset()
    kept = {mark for mark in told if mark.partition(":")[0] in not_read}
    now = frozenset({item.mark for item in items} | kept)
    new = [item for item in items if item.mark not in told]
    if new and (issue is None or not issue.is_open):
        body = with_marker(kind, now, first_text(kind, new, news, run))
        return f"{kind}: opened #{github.open(title(kind, new), body, owner)}"
    if issue is None or now == told:
        return f"{kind}: nothing to say"
    text = issue.body.partition("\n")[2]
    if new:
        # The comment goes first: if the edit fails, it is told twice and not never.
        github.comment(
            issue.number,
            f"New since the last time:\n\n{show(new)}\n\n[The run]({run})",
        )
        github.edit(issue.number, body=with_marker(kind, now, text))
        return f"{kind}: commented in #{issue.number}"
    if now or not issue.is_open:
        github.edit(issue.number, body=with_marker(kind, now, text))
        return f"{kind}: some of #{issue.number} is solved"
    done = {
        NEWS: "Nothing of this is new any more: the lists have it, or the source "
        "took it back.",
        UNREAD: "Every source could be compared this week.",
    }
    github.comment(issue.number, f"{done[kind]} [The run]({run})")
    github.edit(issue.number, body=with_marker(kind, now, text), state="closed")
    return f"{kind}: closed #{issue.number}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("news", type=Path, help="the file of `colnorm news --json`")
    args = parser.parse_args(argv)
    news = json.loads(args.news.read_text(encoding="utf-8"))

    environ = os.environ
    repository = environ["GITHUB_REPOSITORY"]
    run = (
        f"{environ['GITHUB_SERVER_URL']}/{repository}/actions/runs/"
        f"{environ['GITHUB_RUN_ID']}"
    )
    github = GitHub(environ["GITHUB_API_URL"], repository, environ["GITHUB_TOKEN"])
    not_read = frozenset(row["source"] for row in news["unread"]) - {*news["read"]}
    owner = environ["GITHUB_REPOSITORY_OWNER"]
    for kind, items, pending in (
        (NEWS, news_items(news), not_read),
        (UNREAD, unread_items(news), frozenset[str]()),
    ):
        print(tell(github, kind, items, pending, news, run, owner))
    return 0


if __name__ == "__main__":
    sys.exit(main())
