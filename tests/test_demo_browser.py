"""The test page in headless Chrome: it must read what `colnorm normalize` reads.

Each test opens the built site in Chrome, served from this machine, with the real
Pyodide. They run only when asked for: `uv run poe test-browser`. They need Google
Chrome and the network, to download Pyodide once. With DEMO_SHOTS, a folder, they also
save pictures of the page there.
"""

import functools
import json
import os
import shutil
import threading
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest
from playwright.sync_api import Browser, Page, Route, sync_playwright

from colombia_medicines_normalizer import demo, output
from colombia_medicines_normalizer.normalizer import normalize

from .test_demo import EXAMPLES, TEXTS

pytestmark = pytest.mark.browser

SECONDS = (
    60_000  # to load, in milliseconds; a slow machine takes longer than a person's
)
WIDTHS = {"phone": 320, "tablet": 768, "computer": 1280}
# What the first visit may download, in bytes. It was 7.4 MB when this was written.
HEAVIEST = 8_000_000


class QuietHandler(SimpleHTTPRequestHandler):
    # Windows can give scripts another type, and then the browser does not run them.
    extensions_map = {  # noqa: RUF012
        **SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".mjs": "text/javascript",
    }
    sent: ClassVar[set[str]] = set()

    def do_GET(self) -> None:
        self.sent.add(self.path.partition("?")[0])
        super().do_GET()

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the test output free of one line per request."""


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    site = tmp_path_factory.mktemp("demo") / "site"
    demo.build_site(site, demo.fetch_pyodide())
    return site


@pytest.fixture(scope="module")
def address(site: Path) -> Iterator[str]:
    # The same site without the normalizer, to see what the page says then.
    shutil.copytree(site, site / "broken", ignore=shutil.ignore_patterns(demo.PACKAGE))
    handler = functools.partial(QuietHandler, directory=str(site))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_address[1]}/"
        server.shutdown()
        thread.join()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
    with sync_playwright() as playwright:
        if chrome:
            launched = playwright.chromium.launch(executable_path=chrome)
        else:
            launched = playwright.chromium.launch(channel="chrome")
        yield launched
        launched.close()


def answer_empty(route: Route) -> None:
    script = route.request.url.endswith(".js")
    route.fulfill(content_type="text/javascript" if script else "text/css", body="")


@pytest.fixture
def page(browser: Browser, address: str) -> Iterator[Page]:
    context = browser.new_context()
    # The shared menu is published by another repository, so it is not here.
    context.route(f"{address}menu.*", answer_empty)
    opened = context.new_page()
    problems: list[str] = []
    opened.on("pageerror", lambda error: problems.append(str(error)))
    opened.on(
        "console",
        lambda message: (
            problems.append(message.text) if message.type == "error" else None
        ),
    )
    yield opened
    context.close()
    assert problems == []


def wait_ready(page: Page) -> None:
    page.wait_for_function("document.body.dataset.state !== 'loading'", timeout=SECONDS)
    assert page.get_attribute("body", "data-state") == "ready", page.inner_text(
        "#status"
    )


def read(page: Page, text: str) -> None:
    page.fill("#text", text)
    page.press("#text", "Enter")
    wait_for(page, text)


def wait_for(page: Page, text: str) -> None:
    page.wait_for_function(
        "text => document.getElementById('status').dataset.text === text",
        arg=text,
        timeout=SECONDS,
    )


def test_the_page_reads_what_the_command_reads(page: Page, address: str) -> None:
    page.goto(address)
    wait_ready(page)

    for text in TEXTS:
        read(page, text)

        expected = normalize(text)
        assert page.inner_text("#read-text") == text
        assert page.locator(".datum.ingredient .name").all_inner_texts() == [
            part.name for part in expected.components if part.found
        ]
        assert page.locator(".datum.unnamed").count() == sum(
            not part.found for part in expected.components
        )
        forms = page.locator(".datum.form .name").all_inner_texts()
        assert forms == ([expected.form_name] if expected.form else [])
        missing: dict[str, str] = page.eval_on_selector_all(
            ".missing li",
            "rows => Object.fromEntries("
            "rows.map(row => [row.dataset.field, row.dataset.reason]))",
        )
        assert missing == expected.missing


def test_the_copy_buttons_copy_the_whole_answer(browser: Browser, address: str) -> None:
    context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
    context.route(f"{address}menu.*", answer_empty)
    page = context.new_page()
    page.goto(address)
    wait_ready(page)
    text = TEXTS[0]
    read(page, text)

    page.click("#copy-text")
    page.wait_for_function("document.getElementById('copy-text').innerText == 'Copied'")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.splitlines() == output.show(normalize(text)).splitlines()
    page.click("#copy-json")
    page.wait_for_function("document.getElementById('copy-json').innerText == 'Copied'")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert json.loads(copied) == json.loads(output.as_json(normalize(text)))
    context.close()


def test_a_text_written_while_it_loads_is_read_after(page: Page, address: str) -> None:
    page.goto(address)
    page.fill("#text", "NORVAS 10 MG")
    page.click("#read button[type=submit]")
    wait_for(page, "NORVAS 10 MG")

    assert "through the brand NORVAS" in page.inner_text("#data")


def test_a_row_opens_with_the_words_it_was_read_from(page: Page, address: str) -> None:
    page.goto(f"{address}?q=NORVAS%2010%20MG")
    wait_for(page, "NORVAS 10 MG")
    row = page.locator(".datum.ingredient")
    link = row.locator("dd a")

    assert link.is_hidden()
    row.locator("summary").click()
    assert link.is_visible()
    assert (link.get_attribute("href") or "").endswith("catalog/?q=NORVAS")


def test_the_examples_and_the_clear_button(page: Page, address: str) -> None:
    page.goto(address)
    wait_ready(page)

    page.click("#examples > button")
    page.click(f'.example[data-text="{EXAMPLES[1]}"]')
    wait_for(page, EXAMPLES[1])
    assert page.input_value("#text") == EXAMPLES[1]
    assert page.is_hidden("#examples .panel")

    page.click("#clear")
    assert page.input_value("#text") == ""
    assert page.is_hidden("#result")


def test_the_charts_change_and_read_what_is_selected(page: Page, address: str) -> None:
    page.goto(address)
    chart = page.locator("[data-chart=ingredients]")
    chart.locator("[data-key=texts]").click()  # It does not wait for the normalizer.
    assert chart.locator("[data-key=texts]").get_attribute("aria-pressed") == "true"
    chart.locator(".pair button.bar").nth(1).click()
    name = chart.locator(".pair button.bar .bar-name").nth(1).inner_text()
    assert chart.locator(".detail h4").inner_text() == name

    text = chart.locator(".try").first.inner_text()
    chart.locator(".try").first.click()
    wait_for(page, text)
    assert page.input_value("#text") == text
    assert name in page.locator(".datum.ingredient .name").all_inner_texts()
    top = "Math.abs(document.getElementById('read').getBoundingClientRect().top)"
    assert page.evaluate(f"{top} < innerHeight")
    assert page.evaluate("document.activeElement.id") == "status"

    for view in ("recall", "simple", "precision"):
        page.click(f"[data-chart=accuracy] [data-key={view}]")
        assert page.locator(".dot-row").count() == 5


def test_the_page_asks_nothing_of_another_site(page: Page, address: str) -> None:
    asked: list[str] = []
    page.context.on("request", lambda request: asked.append(request.url))
    page.goto(address)
    wait_ready(page)
    read(page, "LORATADINA 10 MG")

    assert asked
    assert [url for url in asked if not url.startswith((address, "blob:"))] == []
    assert not any("LORATADINA" in url for url in asked)


def test_the_first_visit_weighs_what_the_page_says(
    page: Page, address: str, site: Path
) -> None:
    said = json.loads((site / demo.META).read_text(encoding="utf-8"))
    QuietHandler.sent.clear()
    page.goto(address)
    wait_ready(page)
    page.wait_for_function("document.getElementById('version').innerText !== '…'")

    files = [site / (name.strip("/") or "index.html") for name in QuietHandler.sent]
    weight = sum(demo.download_size(path) for path in files if path.is_file())
    assert weight == pytest.approx(said["first_visit_bytes"], rel=0.01)
    assert weight < HEAVIEST


def answer_version(version: str, route: Route) -> None:
    said = {"version": version, "pyodide": "0", "snapshot": "2026-01-01"}
    route.fulfill(json={**said, "first_visit_bytes": 7_000_000})


def test_the_page_says_that_a_candidate_is_not_published(
    page: Page, address: str
) -> None:
    for version, warned in (("1.0.0rc1", True), ("1.0.0", False)):
        page.route(f"{address}meta.json", functools.partial(answer_version, version))
        page.goto(address)
        page.wait_for_function(
            "said => document.getElementById('version').innerText === said",
            arg=version,
        )
        assert page.is_visible("#candidate") == warned
        wait_ready(page)  # Before leaving, so that no download is cut.
        page.unroute(f"{address}meta.json")


def test_a_code_of_a_substance_opens_its_page_of_the_fda(
    page: Page, address: str
) -> None:
    page.goto(address)
    wait_ready(page)
    chart = page.locator("[data-chart=ingredients]")
    chart.locator(".pair button.bar").first.click()
    link = chart.locator(".detail dd a").first

    unii = link.inner_text()
    assert len(unii) == 10
    assert link.get_attribute("href") == (
        f"https://precision.fda.gov/uniisearch/srs/unii/{unii}"
    )


def test_the_page_says_when_it_cannot_load(browser: Browser, address: str) -> None:
    context = browser.new_context()
    context.route(f"{address}menu.*", answer_empty)
    page = context.new_page()
    page.goto(f"{address}broken/")
    page.wait_for_function("document.body.dataset.state === 'error'", timeout=SECONDS)

    assert "could not be loaded" in page.inner_text("#status")
    assert "404" in page.inner_text("#status")
    context.close()


@pytest.mark.parametrize("name", WIDTHS)
def test_the_page_fits_the_screen(page: Page, address: str, name: str) -> None:
    page.set_viewport_size({"width": WIDTHS[name], "height": 800})
    page.goto(address)
    wait_ready(page)
    read(page, EXAMPLES[0])
    page.click("#open-all")
    page.click("[data-chart=ingredients] [data-key=texts]")
    page.click(".part summary")
    for table in page.locator(".as-table > summary").all():
        table.click()
    assert page.locator(".datum[open]").count() == page.locator(".datum").count() == 3

    wide = page.evaluate("document.documentElement.scrollWidth - innerWidth")
    page.click("#examples > button")
    panel = page.locator("#examples .panel").bounding_box()
    page.click("#examples > button")
    for table in page.locator(".as-table > summary").all():
        table.click()  # The pictures have the charts, without the long tables.
    if shots := os.environ.get("DEMO_SHOTS"):
        page.screenshot(path=Path(shots) / f"{name}.png", full_page=True)
    assert wide <= 0
    assert panel and panel["x"] >= 0 and panel["x"] + panel["width"] <= WIDTHS[name]
    assert page.is_visible(".notice")
    assert page.is_visible(".limits li")
