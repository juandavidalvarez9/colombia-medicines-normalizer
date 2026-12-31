# 3. How the test page runs the normalizer

- **Date:** 2026-12-30
- **Status:** accepted

## Context

Anyone should be able to try the normalizer without installing it, and with no server to
pay for or keep. The page also has to give the same as the command, or it would show
another product.

## Decision

| Topic | Chosen | Not chosen | Why |
| --- | --- | --- | --- |
| Where it runs | The package itself, in the browser, with Pyodide in a web worker | Writing the rules again in JavaScript; an API | One set of rules. The page is static, and what a person writes stays on their computer. |
| DuckDB | It is imported only when a release of the CUM is read | Loading it in the page | `normalize` does not use it. Pyodide 314.0.8 has DuckDB 1.5.1, and this package needs 2.0.1 or newer. |
| Pyodide | A copy in the site, from its npm package, with its version and its hash fixed in `demo.py` | Loading it from a content network | The page depends on no other site and tells none about its visitors. The tests open exactly what is published. |
| Its largest file | Compressed in the site, and unpacked by the page | Leaving it to the server | 3.5 MB instead of 9.6 MB, whatever the server compresses. |
| Lists | The eight files that `normalize` reads, in a zip | The whole package | 1 MB. The labelled descriptions are not published in the page. |
| Cards and charts | Counted by `overview.py` when the page is built, in a small file | Numbers written in the page; counting them in the browser | They are always the ones of the lists and of `docs/evaluation.md`, and they show before Python loads. |

## Consequences

- The first visit downloads about 7 MB and then takes some seconds to start Python and read
  the lists. The page says so while it loads.
- Measured on 2026-12-31, with what a server compresses: 7.4 MB. Python for the browser is
  6.4 MB of them (3.5 its program, 2.5 its library and 0.3 the rest), the rules and the lists
  1.0 MB, and the page with its typeface and its numbers less than 0.1 MB. So making the lists
  smaller would hardly be noticed: the weight is the price of having one set of rules. A test
  in Chrome checks that the page downloads what it says, and fails over 8 MB.
- Dependabot does not see the version of Pyodide. To update it, change the version and the
  hash in `demo.py`, and `uv run poe test-browser` says whether it still works.
- The lists of the page are the whole ones, so with the products of the CUM it does better
  than the published numbers, which leave out what it had not seen.
