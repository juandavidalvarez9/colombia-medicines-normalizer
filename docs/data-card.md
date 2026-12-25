# Data card

The package carries six source lists, each read from a public source by
`colnorm sources`: four of dosage forms and two of units. Next to them,
`sources.json` records the address, time, size and SHA-256 of each
download, and the CUM release the forms and units were counted in. The
source lists are in `src/colombia_medicines_normalizer/data/sources/`. The
list of forms joined from them is in
`src/colombia_medicines_normalizer/data/forms/`, and the list of units, with
each unit of the CUM written as a UCUM code, is in
`src/colombia_medicines_normalizer/data/units/`.

## Sources

| List | Source | Terms of use | Updated |
| --- | --- | --- | --- |
| `invima_circular_420_vocabulary.csv`, `invima_circular_420_codes.csv` | [INVIMA, Circular 420 of 2006](https://normograma.invima.gov.co/normograma/compilacion/docs/circular_invima_0420_2006.htm) | The page carries a copyright notice of INVIMA and Avance Jurídico Casa Editorial. Only names, synonyms, sources and codes are copied; the definitions are not. | The circular is from 2006 |
| `fda_dosage_forms.csv` | The [NCI file of FDA terms](https://evs.nci.nih.gov/ftp1/FDA/SPL/FDA-SPL_NCIt_Subsets.txt), subset C54456, and the FDA's [Dosage Forms page](https://www.fda.gov/industry/structured-product-labeling-resources/dosage-forms) | Works of the US government; the NCI asks to be credited as the source | The NCI file monthly; the FDA page says it is current as of 2022-02-03 |
| `cum_dosage_forms.csv` | The newest release of [colombia-medicines-catalog](https://github.com/juandavidalvarez9/colombia-medicines-catalog), made from the CUM of INVIMA | CC BY-SA 4.0, like the CUM | When INVIMA publishes a new version |
| `fda_units.csv` | The same NCI file of FDA terms, subset C168632 | Works of the US government; the NCI asks to be credited as the source | Monthly |
| `cum_units.csv` | The same release of colombia-medicines-catalog | CC BY-SA 4.0, like the CUM | When INVIMA publishes a new version |

## Lists

### `invima_circular_420_vocabulary.csv`

The circular's vocabulary of dosage forms: 30 rows.

| Field | Meaning |
| --- | --- |
| `name` | The form, as the circular writes it |
| `synonyms` | Its synonyms, as written; empty when the circular gives none |
| `citation` | The book or pharmacopoeia the circular cites for it |

### `invima_circular_420_codes.csv`

The circular's final table of codes: 34 rows.

| Field | Meaning |
| --- | --- |
| `name` | The form, as the table writes it |
| `code` | Its two-letter code |

### `fda_dosage_forms.csv`

The FDA's dosage form terms: 168 rows, the 158 on the FDA page and 10 more
that only the NCI file has.

| Field | Meaning |
| --- | --- |
| `code` | The term's NCI Thesaurus code |
| `nci_term` | The term as the NCI file spells it; empty if only the page has it |
| `fda_page_term` | The term as the FDA page spells it; empty if only the NCI file has it |

### `cum_dosage_forms.csv`

The dosage forms written in the CUM: 111 forms, most used first. 156
registrations have no form and are not counted.

| Field | Meaning |
| --- | --- |
| `form` | The form, as the CUM writes it |
| `registrations` | Registrations with that form |
| `presentations` | The presentations of those registrations |

### `fda_units.csv`

The UCUM codes the FDA accepts in its labels: 61 rows, in order of their code.

| Field | Meaning |
| --- | --- |
| `code` | The unit's NCI Thesaurus code |
| `ucum` | The UCUM code |
| `name` | The name the NCI file gives it |

### `cum_units.csv`

The units written in the CUM's composition: 194 units, most used first. Each
spelling counts as a unit: "mg" and "MG" are two rows. 7 components have no
unit and are not counted.

| Field | Meaning |
| --- | --- |
| `unit` | The unit, as the CUM writes it |
| `components` | Rows of the composition with that unit; a row is one active ingredient of one presentation |
| `registrations` | Registrations with that unit |

## The list of forms

Two files join the four lists of forms into one list of 230 forms. 110 are forms
that INVIMA writes, in the CUM or in Circular 420; 120 are forms that only
the FDA has. Every FDA term is the exact match of one form, and every text
of the CUM and of the circular leads to a form.

A person who knows the regulation reviewed which form each text leads to:
172 of the 175 texts of INVIMA. The other 3 name several forms and lead to none.
The review did not cover the relations to the FDA or the codes of the circular,
so no row of `dosage_forms.csv` is reviewed yet: each relation and each code is
a proposal. The `reviewed` column of each file says which rows have been.

### `dosage_forms.csv`

One row per form.

| Field | Meaning |
| --- | --- |
| `id` | The form's Spanish name in lowercase, without accents, with hyphens between the words |
| `name` | The form's name in Spanish |
| `name_source` | The source the name is written from: `cum`, `circular_420`, or `fda` for a translation of the FDA term |
| `sources` | The sources that list the form, joined by `+`, from `cum`, `circular_420` and `fda` |
| `circular_420_code` | The form's two-letter code in Circular 420; empty when no code fits |
| `fda_codes` | The NCI codes of the FDA terms the form is related to, separated by spaces |
| `fda_terms` | Those FDA terms, in the same order, separated by `; ` |
| `fda_relation` | How the form relates to those terms: `exact`, `fda_broader`, `fda_narrower` or `none` |
| `note` | The reason for a choice, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### `dosage_form_variants.csv`

One row per text that INVIMA writes for a dosage form: the 111 texts of the
CUM, the 30 of the circular's vocabulary and the 34 of its table of codes.

| Field | Meaning |
| --- | --- |
| `text` | The text, as the source writes it |
| `source` | `cum`, `circular_420_vocabulary` or `circular_420_codes` |
| `form` | The `id` of the form the text leads to; empty only for a text that names several forms when no form covers them all |
| `flag` | What is special about the text: `typo`, `synonym`, `generic` or `groups`; empty for nothing |
| `note` | The reason, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### How the forms were chosen

- Two texts lead to the same form only when they name the same form. They
  may differ in accents, plural, spacing or a typo, or use a synonym, such
  as COMPRIMIDO for TABLETA. A text that adds something, such as a route or
  a coating, is a form of its own.
- The review joined six texts to a wider or a more common form. LOCION leads to
  "Suspensión tópica" and POMADA to "Ungüento tópico", as the circular groups
  them, though a few of their products have another route. The transdermal
  solution (patch) leads to "Sistema transdérmico", the twist-off capsule to
  "Cápsula blanda", and the circular's tablet "con o sin recubrimiento" to
  "Tableta". The enteric tablet with a film leads to "Tableta con cubierta
  entérica de liberación retardada". The FDA terms LOTION and OINTMENT keep a form of their own.
- Most of the FDA's terms do not include the route of administration:
  labels give the route in another field. So a form with a route, such as "Solución
  oftálmica", is related to the term without it, SOLUTION, as
  `fda_broader`. The FDA does the same when it
  [maps its older terms](https://www.fda.gov/drugs/drug-approvals-and-databases/dosage-forms-df-are-being-remapped-spl-terms)
  to the current ones: SUSPENSION, FOR INHALATION became SUSPENSION.
- An enteric coating delays the release, so enteric forms are related to
  the FDA's DELAYED RELEASE terms. The same page maps GRANULE, ENTERIC
  COATED to GRANULE, DELAYED RELEASE.
- The relations:
  - `exact`: the FDA term names the same form. Each FDA term is the exact
    match of one form only.
  - `fda_broader`: the FDA term covers this form and others.
  - `fda_narrower`: each FDA term covers a part of this form.
  - `none`: no FDA term fits.
- The flags:
  - `typo`: the text is misspelled.
  - `synonym`: the text uses another word for the form.
  - `generic`: the text names a class of forms, such as INYECTABLES. The
    description of the product may say which form it is.
  - `groups`: the text names several forms. It leads to the form that
    covers them all, or to none.
- The code of Circular 420 follows the circular, synonyms included. They
  put cream, paste, ointment and pomade under emulsions (EM), lotion under
  suspensions (SS) and jelly under gels (GS). A form with a route keeps the
  code of the form without it.
- The names follow the CUM, written with accents. When the CUM writes a
  form only with a synonym, as part of a group or with an unclear word, the
  name comes from the circular, or else from the FDA term.
- The forms that only the FDA has are there so that every FDA term has a
  form. Their Spanish names are translations.

## The list of units

Two files write each unit of the CUM as a code of
[UCUM](https://ucum.org/), the Unified Code for Units of Measure, which the
FDA also uses in its labels. 171 of the CUM's 194 units lead to one of 78
codes, and those units cover 99.9% of the composition rows that have a
unit. 21 of the codes are on the FDA's list; they alone cover 98.8% of the
rows.

No row of this list is reviewed yet.

### `units.csv`

One row per UCUM code that a unit of the CUM leads to.

| Field | Meaning |
| --- | --- |
| `ucum` | The UCUM code |
| `name` | The unit's name in Spanish |
| `source` | `fda` when the FDA's list of UCUM codes has the code, `ucum` when only UCUM has it |
| `fda_code` | The code's NCI code on the FDA's list; empty when the FDA does not list it |
| `note` | The reason for a choice, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### `unit_variants.csv`

One row per unit as the CUM writes it: 194 rows.

| Field | Meaning |
| --- | --- |
| `text` | The unit, as the CUM writes it |
| `ucum` | The UCUM code it leads to; empty only for a text flagged `not_a_unit` or `unclear` |
| `flag` | What is special about the text: `typo`, `encoding`, `generic`, `incomplete`, `log10`, `not_a_unit` or `unclear`; empty for nothing |
| `note` | The reason, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### How the codes were chosen

- A code says what the text says and no more. "million IU" is 10*6.[iU];
  the amount is not converted.
- Percentages with a basis become ratios: % w/w (or p/p) is g/100.g, % w/v
  is g/100.mL and % v/v is mL/100.mL. A % with no basis stays %.
- In UCUM, U is the unit of enzyme activity. The CUM writes U for heparin,
  insulin and botulinum toxin too, so a bare U becomes [arb'U], UCUM's
  arbitrary unit, flagged `generic`.
- A unit that UCUM does not define, such as the FIP units of enzymes,
  becomes [arb'U] with the unit's name as an annotation: [arb'U]{FIP}.
  UCUM ignores annotations when it converts, and arbitrary units cannot be
  converted.
- A text that has two readings leads to no code and is flagged `unclear`,
  with both readings in the note. KIU means thousands of IU for factor VIIa
  and kallikrein inhibitor units for aprotinin.
- The flags:
  - `typo`: the text is misspelled.
  - `encoding`: a character was broken when the text was stored, as "æg"
    for µg.
  - `generic`: the text names no particular unit, such as U.
  - `incomplete`: the text says how many but not of what, such as
    "millones".
  - `log10`: the amount is the base-10 logarithm of the quantity, as in
    "log10 CCID50".
  - `not_a_unit`: the text is not a unit, such as "c.s.p.", quantity
    sufficient.
  - `unclear`: the text has two readings or none.
- The tests check every code with [ucumvert](https://github.com/dalito/ucumvert),
  a parser of UCUM's full grammar. ucumvert is used only by the tests; the
  package does not carry it.

### Terms of use of UCUM

UCUM is copyright 1999-2024 Regenstrief Institute, Inc., under the
[UCUM License, Version 1.1](https://unitsofmeasure.org/license). The license
allows the use of UCUM to exchange data and forbids changing UCUM or making
works derived from it. This list uses UCUM codes to say which unit each text
of the CUM names, which is what UCUM is for. It does not copy UCUM's table
or its definitions. The license does not say whether a list like this one
counts as a derived work.

## Known problems

- The circular is from 2006 and coarser than current use: 34 codes against
  111 forms in the CUM. It names neither creams nor injectables.
- The circular's vocabulary and its table of codes spell the forms in
  different ways ("Gas" and "GASES"). The lists keep both as published, and
  the list of forms leads both to the same form.
- Some forms in the CUM are generic ("INYECTABLES"), group several forms
  ("CREMAS. GELES. UNGUENTOS Y PASTAS") or are misspelled
  ("SUSPENSIONINYECTABLE"). The source list keeps them as written, and the
  list of forms flags them.
- The circular has no code for 13 of the forms INVIMA writes, such as
  injectables in general, oils and soaps.
- The list of forms follows what each text says, not the products filed
  under it. The CUM files some products under a form that does not fit
  them: ESPONJA MEDICADA includes alcohol wipes and a box of tablets.
- The CUM writes the same unit in many ways: 194 texts lead to 78 codes.
  The microgram is broken as "æg" in 3,153 rows.
- 17 units of the CUM are unclear and lead to no code, such as KIU and UT.
  The normalizer cannot use their amounts.
- The FDA's list of UCUM codes has no %, megabecquerel or gigabecquerel, so
  57 of the 78 codes come from UCUM alone.
- The NCI file has terms that no medicine in the CUM uses, such as TAG and
  SMOKE STICK, one route of administration, INTRACAMERAL, and NOT
  APPLICABLE. The list of forms keeps them, so every FDA term has a form.
- The NCI file and the FDA page spell 7 terms differently, such as SYSTEM and
  DRUG DELIVERY SYSTEM. The list keeps both spellings.

## How to refresh it

`uv run colnorm sources` downloads the sources and writes the lists, and
`uv run colnorm sources --check` says which lists differ from the sources
today. The "Sources" workflow runs the check on GitHub's servers
for every pull request that changes how the sources are read.

The lists of forms and units are written by hand. When a source list gains
or loses a text, the tests fail until `dosage_form_variants.csv` or
`unit_variants.csv` has a row for each text of the sources and no other.
