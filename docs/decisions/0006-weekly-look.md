# 6. How a change in the sources is told

- **Date:** 2026-12-31
- **Status:** accepted

## Context

The lists are made from sources that change without telling anyone. INVIMA publishes the CUM
every month, and the NCI its file of FDA terms. `colnorm sources --check` says that a list is not what
its source says today, but somebody has to run it, and with a new CUM it always fails: the counts
of each text change. From the release of 2026-11-16 to the one of 2026-12-16, 36 texts of ingredients
are new. 30 of them write a known ingredient in another way or name what is not active, and
6 are ingredients that the list did not have. The forms and the units are the same.

## Decision

| Topic | Chosen | Not chosen | Why |
| --- | --- | --- | --- |
| What is news | A form, a unit or an ingredient that the CUM did not have; a term added, removed or changed by the FDA or in Circular 420 | Every row that differs | A notice every month with thousands of counts is not read. |
| A new text of an ingredient | It is read with the rules, and it is news only if it leads to an ingredient that is not in the list, or to none | Every new text | In December it would have been 36 lines for 6 ingredients. The other 30 are in the summary of the run. |
| Where it is told | An issue of this repository, assigned to its owner | A failed run; an email; a pull request with the lists changed | GitHub sends it to the owner, it stays open until somebody solves it, and no datum enters without a review. |
| How often the same is told | Once. The first line of the issue has a short hash of everything told | An issue every week | Something new later is a comment. If a person closes the issue, the same does not open another one. |
| When it is solved | The issue is closed when the lists have everything | Closing it by hand | It says by itself that the lists are up to date. |
| A source that is down | Another issue, closed when the source comes back. What was told of that source stays as it was | Taking it for a change; a failed run | "I could not look" and "it changed" ask for different things. |
| A page that is not the source | It counts as not read: another format, or less than half of what the list has | Telling a hundred terms as removed | It is almost always a page of error or half a file. |
| No new CUM | After 65 days without a release, it goes in the issue of the sources that were not read | Silence | If the catalog stopped, this look would say "nothing new" for ever. |
| Permissions | The job that reads the sources only reads. The one that writes can only write in issues, and installs nothing | One job with everything | A package that is changed by somebody else cannot write here. |
| When | Wednesdays at 07:43 in Bogotá | Mondays | The catalog looks for a new CUM on Mondays, and GitHub has started it up to a day late. |

## Consequences

- What a source writes is public, and in the issue it is shown as code: an @name in it calls
  nobody. An issue opened by another person with the same first line is not read.
- **GitHub stops the workflows with a schedule of a public repository after 60 days without
  activity.** This look cannot tell that it was stopped. To start it again: Actions, Sources,
  Enable workflow.
- The name of a new ingredient is how the rules read its text, and it can be wrong.
- The products, the brands and the ATC codes of a new CUM are not told, nor what the CUM no longer
  has. They change every month, and they are written again with the rest of the lists.
