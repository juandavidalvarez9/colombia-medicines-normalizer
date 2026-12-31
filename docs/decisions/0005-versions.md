# 5. What a version promises and how it is published

- **Date:** 2026-12-31
- **Status:** accepted

## Context

Until now only this repository had the normalizer. Once a version is on PyPI, other programs
depend on it, and a file that was uploaded cannot be replaced by another with the same number.
So it has to be clear what stays the same between versions, and hard to publish by mistake.

## Decision

| Topic | Chosen | Not chosen | Why |
| --- | --- | --- | --- |
| What a version keeps | `normalize`, `Normalized` and `Component` as the package gives them, `colnorm normalize`, `colnorm serve` and the paths of the API, with the names of their fields and reasons | Everything in the package | The other modules make the lists and measure the rules, and change with them. |
| What can change in any version | What is read in a text, and the rows of the lists | Fixing the answers until 2.0.0 | Correcting a wrong answer is why a new version is made. Who needs the same answers has to fix the version. |
| The number | It says that the names above are stable. It does not say that the goals of quality are reached | A number that waits for every goal | The README has each goal with its result, reached or not. |
| Before publishing | The version is a candidate, `1.0.0rc1`, in the code, in the page and in the API | Writing `1.0.0` in the code before it is published | Two different copies of the code would have the same number. |
| Publishing | A GitHub release named `v<version>` starts "Publish to PyPI", and PyPI trusts that workflow | A password or a token of PyPI; publishing when something is merged | No secret is stored, and a merge publishes nothing. |
| A mistake | The workflow stops if the release is not the version of the code, or if that is a candidate | Trusting that nobody makes a release too early | A release `v1.0.0` made today fails before it uploads anything. |
| License in the package | `MIT AND CC-BY-SA-4.0 AND OFL-1.1`, with `LICENSE-DATA.md` inside | Only MIT | The package carries the lists and the typeface of the page, and they are not MIT. |

## Consequences

- To publish, a pull request changes the candidate for the final number in `pyproject.toml`,
  `uv.lock`, the README and the changelog. The tests fail if they do not agree.
- The command of the README takes the package from this repository until there is a version on
  PyPI. That needs git.
- Version 1.0.0 waits for the answer of the WHO Collaborating Centre about the ATC codes. To
  read a description the normalizer does not use them, so it gives the same with them or without
  them.
