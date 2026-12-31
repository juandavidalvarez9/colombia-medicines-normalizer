# Data card

[Who to credit and the terms of use](../LICENSE-DATA.md) are also inside the package.

The package carries nine source lists, each read from a public source by
`colnorm sources`: four of dosage forms, two of units, one of active
ingredients, one of products and one of ATC codes. Next to them, `sources.json` records the
address, time, size and SHA-256 of each download, and the CUM release the forms,
units, ingredients, products and codes were counted in. The
source lists are in `src/colombia_medicines_normalizer/data/sources/`. The
list of forms joined from them is in
`src/colombia_medicines_normalizer/data/forms/`, and the list of units, with
each unit of the CUM written as a UCUM code, is in
`src/colombia_medicines_normalizer/data/units/`. The list of active
ingredients is in `src/colombia_medicines_normalizer/data/ingredients/`, and the
list of brands in `src/colombia_medicines_normalizer/data/brands/`. The labelled
descriptions are in `src/colombia_medicines_normalizer/data/labelling/`, and the counts of the
measures outside the CUM in `src/colombia_medicines_normalizer/data/external/`.

## Sources

| List | Source | Terms of use | Updated |
| --- | --- | --- | --- |
| `invima_circular_420_vocabulary.csv`, `invima_circular_420_codes.csv` | [INVIMA, Circular 420 of 2006](https://normograma.invima.gov.co/normograma/compilacion/docs/circular_invima_0420_2006.htm) | The page carries a copyright notice of INVIMA and Avance Jurídico Casa Editorial. Only names, synonyms, sources and codes are copied; the definitions are not. | The circular is from 2006 |
| `fda_dosage_forms.csv` | The [NCI file of FDA terms](https://evs.nci.nih.gov/ftp1/FDA/SPL/FDA-SPL_NCIt_Subsets.txt), subset C54456, and the FDA's [Dosage Forms page](https://www.fda.gov/industry/structured-product-labeling-resources/dosage-forms) | Works of the US government; the NCI asks to be credited as the source | The NCI file monthly; the FDA page says it is current as of 2022-02-03 |
| `cum_dosage_forms.csv` | The newest release of [colombia-medicines-catalog](https://github.com/juandavidalvarez9/colombia-medicines-catalog), made from the CUM of INVIMA | CC BY-SA 4.0, like the CUM | When INVIMA publishes a new version |
| `fda_units.csv` | The same NCI file of FDA terms, subset C168632 | Works of the US government; the NCI asks to be credited as the source | Monthly |
| `cum_units.csv`, `cum_ingredients.csv`, `cum_products.csv`, `cum_atc.csv` | The same release of colombia-medicines-catalog | CC BY-SA 4.0, like the CUM | When INVIMA publishes a new version |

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

### `cum_ingredients.csv`

The texts that name an active ingredient in the CUM's composition: 21,047
texts, most used first. Each spelling counts as a text. 17,027 of them are in
a single registration.

| Field | Meaning |
| --- | --- |
| `text` | The text, as the CUM writes it |
| `components` | Rows of the composition with that text |
| `registrations` | Registrations with that text |
| `held_out_registrations` | How many of those registrations are set apart to measure the rules |

### `cum_products.csv`

The names of the products of the CUM, each with its ingredients: 35,120 rows,
most used first.

| Field | Meaning |
| --- | --- |
| `product` | The name, as the CUM writes it, with its brand, strength and form |
| `ingredients` | The texts of its active ingredients, in alphabetical order, separated by `; `; a semicolon inside a text is written `\;` |
| `registrations` | Registrations with that name and those ingredients |
| `held_out_registrations` | How many of those registrations are set apart to measure the rules |

### `cum_atc.csv`

The ATC codes that the products of the CUM declare, each with their ingredients: 18,626
rows and 2,519 codes. 247 rows are products without a code.

| Field | Meaning |
| --- | --- |
| `ingredients` | The texts of the active ingredients, as in `cum_products.csv` |
| `atc` | The code, as the CUM declares it; empty when the product has none |
| `named` | Which of those texts the CUM's own name for the code names; empty when it names none |
| `registrations` | Registrations with those ingredients and that code |
| `held_out_registrations` | How many of those registrations are set apart to measure the rules |

The CUM's name for the code is not copied, because the names of the ATC belong to the
WHO Collaborating Centre.

## The list of forms

Two files join the four lists of forms into one list of 235 forms. 110 are forms
that INVIMA writes, in the CUM or in Circular 420; 120 are forms that only
the FDA has, and 5 are the drops. Every FDA term is the exact match of one form, and every text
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
| `name_source` | The source the name is written from: `cum`, `circular_420`, `cum_names`, or `fda` for a translation of the FDA term |
| `sources` | The sources that list the form, joined by `+`, from `cum`, `circular_420` and `fda`. `cum_names` is alone, for a form that only the names of products say |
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
- The drops, "Gotas" and with the routes oral, ótica, oftálmica and nasal, are in no list of
  forms, but 284 names of products of registrations that are not held out say them and no
  other form. They do not say if they are a solution or a suspension, and the CUM registers
  both. So they are forms of their own, related to the FDA's SOLUTION/DROPS and
  SUSPENSION/DROPS as `fda_narrower`. A name with another form, such as "solución oral
  gotas", keeps that one.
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

## The list of active ingredients

Two files lead each text of the CUM to an active ingredient, named without
its salt. Rules make them from the CUM and from three files written by hand:
`overrides.csv` holds the exceptions, `synonyms.csv` the names of one substance
and `names.csv` the names to show. A sixth file, `ingredient_codes.csv`, has the
FDA's code of each ingredient, and `ingredient_atc.csv` the ATC codes that the CUM
declares, with two files written by hand of its own. The list is CC BY-SA 4.0, like the CUM it
comes from.

The chemical structures and the spelling of 81 names were read in December 2026 in
[ChEMBL](https://www.ebi.ac.uk/chembl/), of EMBL-EBI, which is CC BY-SA 3.0. The
other sources of a synonym are pages that `synonyms.csv` links; nothing else is
copied from them.

20,714 of the 21,047 texts lead to one of 3,729 names. 224 of them are another
name of an ingredient of the list, which leaves 3,505 ingredients. The 500 most
used names cover 84% of the composition rows. 2,060 names come from a single text.

A person who knows the regulation reviewed, on 2026-12-27, the names of the 500
most used ingredients and what 400 texts lead to: 398 texts are reviewed. The
other two were corrected after the review and are not. Two of the names have
changed since, "Ácido acetilsalicílico" and "Trimetoprima", so 498 are reviewed. A reviewed name does not mean that
every text that leads to it is reviewed. The `reviewed` column of each file
says which rows are.

### `ingredients.csv`

One row per active ingredient.

| Field | Meaning |
| --- | --- |
| `id` | The name the CUM used most when the ingredient entered the list, in lowercase, without accents, with hyphens between the words; it never changes later |
| `name` | The ingredient's name in Spanish |
| `name_source` | Where the name comes from: `chembl` when ChEMBL lists it with that spelling, `cum` for the rest |
| `same_as` | The `id` of the ingredient this is another name of; empty when the row is the ingredient itself |
| `note` | The reason for a choice, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### `ingredient_variants.csv`

One row per text of the CUM: 21,047 rows. A text leads to the name it uses, also
when that name is a synonym. To group by substance, change each `ingredient` for
its `same_as` in `ingredients.csv` when it has one: it is always one step.

| Field | Meaning |
| --- | --- |
| `text` | The text, as the CUM writes it |
| `ingredient` | The `id` of the ingredient it leads to; empty when the flag says it is not one ingredient |
| `declared` | What the text says the product has, without amounts or words about its quality |
| `salt` | The salt or ester of what is declared; empty when the text gives none |
| `reference` | What the text says it is equivalent to; empty when it says nothing |
| `stated_amount` | The amounts written in the text, as written; two are separated by `; ` |
| `stated_unit` | The UCUM code of the unit of each amount |
| `amount_of` | The side each amount measures: `declared`, `reference` or `both` |
| `method` | `rule` when the rules lead the text to its ingredient, `manual` when an override does |
| `flag` | What is special about the text: `typo`, `groups`, `not_active`, `contradiction` or `unclear`; empty for nothing |
| `split` | `held_out` when every registration with the text is held out, `train` for the rest |
| `note` | The reason, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

### `overrides.csv`

1,334 names or texts that the rules cannot lead to the right ingredient:
misspellings, other ways to write a name and texts that name several
substances. They come from reading, one by one, the names that at most three
texts share, except the texts that are only in held-out registrations, and from
the errors that the reviews found. When a
misspelling could be more than one medicine, the ATC code of the same
registration settled it, and the text is left `unclear` when it did not.

| Field | Meaning |
| --- | --- |
| `scope` | `name` when `text` is a name the rules give, `text` when it is a whole text of the CUM |
| `text` | The name or the text |
| `ingredient` | The `id` of the ingredient it leads to; empty when the flag says it is not one ingredient |
| `flag` | The flag of the texts it applies to; empty for nothing |
| `note` | The reason, in Spanish; empty when there is nothing to explain |

### `synonyms.csv`

224 names of the CUM that are another name of one of 168 ingredients.

| Field | Meaning |
| --- | --- |
| `id` | The `id` of the name |
| `same_as` | The `id` of the ingredient; it is never a synonym itself |
| `basis` | The kind of evidence, one of the list below |
| `salt` | The salt or ester that the name has and the ingredient does not; it goes to the texts that do not give one |
| `evidence` | What shows that the two names are one substance, in Spanish |

The kinds of evidence, with the names that each one joins:

- `structure`, 113: both names have the same InChIKey, without the salt.
- `record`, 3: ChEMBL has both names in one record.
- `ester`, 4: the name is the ingredient with an ester, as in tenofovir disoproxil.
- `source`, 37: a page that was read gives the two names, or the old name with the
  formula of the other; the row links it.
- `cum_text`, 23: a text of the CUM gives both names.
- `product`, 5: the CUM has the same product under both names, such as WILATE. The products
  called "alcohol antiséptico" register etanol in 48 of 51.
- `same_words`, 11: the same words in another order, or with one more or one less that
  does not change the substance, such as "de".
- `spelling`, 28: a misspelling of the other name. The row says what else shows it, most
  often the ATC code of the registration.

How names are joined:

- Isomers, isotopes and prodrugs with a name of their own stay apart:
  salbutamol and levosalbutamol, aciclovir and valaciclovir.
- An ester that keeps the name of its base goes with it. That is a choice of this
  list: tenofovir disoproxil is given in other amounts than tenofovir.
- Vitamins A, B6, B12, D, E and K, named only by the letter, stay apart from
  retinol, piridoxina or colecalciferol, because each can be several substances.
- Vitamin B3 stays apart too: it can be nicotinic acid or nicotinamide.
- Three groups that look like synonyms stay apart because nothing that was read
  settles them: hydroxyethyl starch, panthenol and dimethicone. Chromium chloride was
  the fourth. The texts of the CUM that give its valence say chromium (III), which is
  what "crómico" means, so "Cloruro crómico" is joined to it.
- Two names with the same UNII are not joined for that alone. The code says where to
  look, and each of these joins has other evidence.
- 40 of the 224 names are only in held-out registrations. A join does not change what
  the rules read, and the samples below are from before these joins. A new measure of
  the rules has to judge the `ingredient` of each text and not its `same_as`.
- One ingredient does not mean that two medicines can replace each other.

**The pairs are not reviewed.** A person went through the first 163 on 2026-12-29, but
that reading did not pass its own control: it did not find the wrong pairs put
there to test it. So no pair rests on it and no row is `reviewed` because of it.
The wrong pairs are not joined. Nobody has reviewed the 60 joined later.

### `names.csv`

126 names to show, with where each comes from.

| Field | Meaning |
| --- | --- |
| `id` | The `id` of the ingredient |
| `name` | The name to show |
| `source` | `chembl` when ChEMBL lists the name with that spelling, `cum` when it is the one the CUM uses |
| `note` | The reason, in Spanish; it says when nothing confirms that the name is the Spanish INN |

The aim is the international nonproprietary name (INN) in Spanish. 45 of the 126
could not be confirmed and keep the CUM's name. ChEMBL lists the names of a
substance without their language and without saying which is the INN, so `chembl` is
a good sign and not a proof. An `id` never changes, so "Tiamazol" has the `id`
`metimazol`.

### `ingredient_codes.csv`

The FDA's code of each ingredient, its
[UNII](https://www.fda.gov/industry/fda-data-standards-advisory-board/fdas-global-substance-registration-system):
3,505 rows, one per ingredient that is not a synonym. 2,102 have a code, and they
cover 95.2% of the composition rows of the CUM. Another 0.8% of the rows have a text that
leads to no ingredient, so they cannot have a code.

| Field | Meaning |
| --- | --- |
| `id` | The `id` of the ingredient |
| `unii` | The UNII of the ingredient; empty when no code is sure |
| `parent_unii` | The substance that the source relates the UNII to; empty when `unii` is |
| `basis` | The kind of evidence, one of the list below; empty when `unii` is |
| `evidence` | The ChEMBL ID with the same structure, or the FDA's name for the UNII; empty for `translated_name` |
| `reason` | Why there is no UNII, one of the list below; empty when there is one |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then |

The codes and the relation come from a copy of the FDA's Global Substance
Registration System (GSRS), made for another project. The date of that copy is not
known. It has the names translated into Spanish and is not in this repository:
only the UNII and the relation were taken from it.

The FDA's page of a code is `https://precision.fda.gov/uniisearch/srs/unii/` followed
by the UNII. Some pages did not open when the list was made.

The kinds of evidence, from the strongest, and the rows of the CUM they cover:

- `structure`, 1,288 (80.1%): the structure of the UNII gives the same InChIKey as
  a ChEMBL substance with the name of the ingredient.
- `fda_name`, 353 (13.2%): the FDA's page of the UNII was read and its name is the
  ingredient's.
- `translated_name`, 461 (1.9%): only the name matches, mostly the translated one.
  These are the weakest.

Why the other 1,403 have none:

- `not_found`, 1,344 (2.6%): no name or structure that was tried leads to a code. Most
  are extracts, vaccines and names that say more than the substance.
- `several`, 40 (1.3%): the name fits more than one code and nothing settles which,
  as in vitamin B12, vitamin B3 or chondroitin.
- `not_confirmed`, 17 (0.1%): a code has a similar name, but neither its structure
  nor the FDA's page confirms it.
- `other_substance`, 2 (0.05%): the code found is another substance's. What the source
  calls diosmectite is bentonite.
- `not_looked_up`: a new ingredient that nobody has looked up. There is none now.

How to read a code:

- **The UNII is the one of the base**, without water and without the salt that a
  product declares. Losartan has one code here, and losartan potassium, which has
  another, is not in the file. An ingredient named by its compound, such as "Carbonato de
  calcio", has the code of that compound.
- `parent_unii` is the relation as the source gives it, not always a base. It is the same
  UNII in 1,867 rows. In the other 235 it can be an ion of a salt or the substance
  that the body turns a prodrug into.
- Four codes are in more than one row, ten rows in all. They are not synonyms:
  - Epoetin beta, erythropoietin alfa and erythropoietin with no form stated: the FDA
    has one code for every epoetin, but alfa and beta are two INN, and the texts of
    the third do not always say which one they are.
  - Pancreatin and pancrelipase: the FDA has one code for both, and the USP asks for at
    least 2 units of lipase per mg in one and 24 in the other.
  - Vitamin E and alpha-tocopherol: a vitamin named only by its letter stays apart.
  - Dimethicone, dimethylpolysiloxane and simethicone, which is explained below.
- 132 of the codes were found by a similar spelling or another name, as in
  "Clavulato de potasio" for potassium clavulanate, and nobody has reviewed them. Each was kept only when the structure, the FDA's page or, for the
  few whose page did not open, a public list of UNII confirmed it.

Five codes are a choice, because the CUM does not say enough:

- **Simethicone has the code of dimethicone**, `92RU3N3Y1O`. It is the code of its
  active component: the FDA's page lists "SIMETHICONE COMPONENT DIMETHICONE". No code of
  simethicone itself was found. They stay apart, and so
  does "Dimetilpolisiloxano", because the CUM writes that name for both.
- Camphor has `5TJD82A1ET`, the synthetic one, because the FDA's page lists the plain
  name "CAMPHOR" there. The CUM does not say whether it is natural.
- Vitamin E has the code of alpha-tocopherol, lactose the one with no form
  stated, and magnesium carbonate the one with water, which is the one that the FDA
  calls by that name.

**86 codes are reviewed.** A person who knows the regulation chose, on 2026-12-29,
between two substances for 108 ingredients. 100 were drawn at random from the
links, and in the other 8 both substances were wrong, to test the review:

- Of the 100, 87 answers were the code of this list. 12 were the salt or the hydrate instead of the
  base, and one was another substance. Those 13 codes stay as they were, not reviewed.
- One of the 87, mifamurtide, had the code of its sodium salt. It was found afterwards,
  is corrected and is not reviewed. So 99 of the 100 codes drawn were right.
- In none of the 8 did the answer say that both were wrong: three took a wrong
  substance and five said "I do not know". So the 86 do not rest on the answers alone.
  Each was also checked against its structure, the FDA's page or, for tinzaparin, a public list.

### `ingredient_atc.csv`

The ATC codes that the CUM declares for each ingredient: 2,750 rows, one per
ingredient and code. The ATC is the classification of medicines of the World Health
Organization (WHO).

| Field | Meaning |
| --- | --- |
| `id` | The `id` of the ingredient |
| `atc` | The code, as the CUM declares it |
| `registrations` | Registrations that declare the code for a product with this ingredient alone |
| `warning` | Why the code may not be the ingredient's, one of the list below; empty when something confirms that it is |
| `other` | With `other_ingredient`, the `id` of the ingredient that the code names; empty when the list does not have it |
| `basis` | What confirms the code, one of the list below, or what the warning rests on when it was looked up by hand; empty for the other warnings |
| `retired` | `yes` when the ATC no longer uses the code for the substance, `no` for the rest |
| `split` | `held_out` when only registrations set apart to measure the rules declare the pair, `train` for the rest |
| `note` | The evidence of `atc_checks.csv`, in Spanish; empty when nobody looked the pair up |
| `reviewed` | `yes` when a person has reviewed the row, `no` until then. There is none now |

**What the list has.** 2,186 of the 3,505 ingredients have a code: 1,824 have one and
362 several. They cover 87.3% of the rows of the composition. 1,809 have at least one
code without a warning (84.2% of the rows). Of the other 1,319, 1,277 are only in
combinations and 42 are alone in products without a code. Nothing is filled in for
them.

**Only products with one ingredient count.** The code of "Losartan with
hydrochlorothiazide" is of the pair, so it says nothing about either one. Excipients do
not count as an ingredient. A registration that writes the ingredient in two ways, in
two presentations, is counted twice: that adds between 1 and 3 registrations to 12
rows.

**A code is not corrected.** It is published as declared, also when it is wrong, and
the warning says so. An ATC code never joins two ingredients or changes the ingredient
of a text.

2,070 rows, with 27,619 declarations, have no warning: something confirms that the code
is the ingredient's. The other 680 have one of these, with 1,027 declarations:

- `other_ingredient`, 387 rows and 549 declarations: the code names another
  ingredient, which `other` has.
- `unconfirmed`, 194 and 303: nothing says which of the ingredients of the list the
  code names.
- `combination`, 94 and 135: the CUM uses the code mostly for combinations.
- `malformed`, 5 and 40: the code does not have the shape of an ATC code of a substance,
  such as `V07ABX1`.

116 of the 387 are one code, `V08AA05`. It is of a contrast agent, and the CUM declares
it for products as different as cilostazol, aspartame and coal tar.

What confirms a code, or gives a warning by hand:

- `cum_name`, 1,881 rows: the CUM has a name for each code, and that name is in the
  text of the ingredient. The name is only compared: it is not in this repository.
- `synonym`, 59: the code has another name of the ingredient.
- `group`, 49: the code is of a group that the ingredient belongs to, such as artificial
  tears or factor VIII.
- `who`, 56: the ATC index gives the code to the ingredient, or another code when there is
  a warning.
- `chembl`, 23: ChEMBL gives the code to the substance or to one of its salts.
- `misspelled`, 9: the CUM writes the name of the code or of the ingredient wrong.

**How the rule reads a code.** Every word of the CUM's name for the code has to be in the
text of the product, without its ending, so "GABAPENTIN" is "GABAPENTINA". From 7
letters, one missing letter or two that changed places are allowed. When a text has
the names of two ingredients, as in "ESZOPICLONA (ISOMERO DE LA ZOPICLONA)", the code is
of the one that the CUM uses it for most, and the other has a warning. Two ingredients
that share a word that is not a salt, as in "Insulina" and "Insulina humana", do not.

**How good the warnings are.** Every pair was read while building the list, not by the
reviewer, and compared with the ATC index of the WHO and with ChEMBL:

| Measure | Result |
| --- | --- |
| The rule alone, on the 142 pairs without a warning that only held-out registrations declare | 1 had the code of another substance |
| The 2,070 pairs without a warning, against ChEMBL, which has codes for 990 of them | 913 agree, 63 are codes that the ATC has retired, and the other 14 were looked up: none is of another substance |
| 100 pairs without a warning, drawn at random from the whole list | None had the code of another substance; 3 had a code that is not in the index |
| 100 pairs with a warning, drawn at random | 67 were right to warn, 29 had a code that is good for the ingredient, and 4 could not be settled |

- With none in 100, the real share can still be up to about 4%.
- The rule alone let 7 wrong codes through, all found with these measures. The CUM
  calls the code of propanol, an antiseptic, "PROPANOL", and writes propranolol
  "PROPANOLOL". It calls a code "NORETISTERONA" that is of allylestrenol. All 7 have a
  warning now, so the numbers of the rule alone are from before.
- `other_ingredient` is the most reliable warning: 45 of 58 were right. `unconfirmed` was
  right in 12 of 28 and `combination` in 10 of 14. So a warning means that nobody has
  confirmed the code, and not that the code is wrong. Many false ones are vaccines, blood
  products and radiopharmaceuticals, which each text names in its own words.
- 1,080 of the pairs without a warning are of substances that ChEMBL has no code for
  or that have no link to it. Only the sample says how good those are.

**What a code without a warning does not say:**

- That it is the code for the route or the use of a product. The CUM gives simple
  mistakes of route too, and the list does not look at the route.
- That it is still in the ATC. `retired` has the codes that the WHO's list of changes
  from 2005 to 2027 gives as replaced. 35 more rows without a warning have a code
  that ends in 90 or above. The four that were looked up are not in the index.
- That it is the code of the exact salt or ester. "Metilprednisolona" also has the code
  of its aceponate, because the list joins them.

The errors of the list of ingredients reach this one. "VITAMINA A ACIDA (TRETINOINA)" leads
to vitamin A, so vitamin A has the code of tretinoin, with a warning.

**Terms of use of the ATC.** The codes come from the CUM, which is CC BY-SA 4.0. The ATC
index belongs to the [WHO Collaborating Centre for Drug Statistics
Methodology](https://atcddd.fhi.no/copyright_disclaimer/), which asks to be cited, does
not allow the index to be copied or distributed for commercial purposes, and does not allow it
to be changed. So only codes that the CUM declares are here. The names, the defined daily
doses and the texts of the index are not, the whole index is not, and a retired code does
not say which one replaced it. The Centre was asked for permission on 2026-12-31 and has not
answered yet: version 1.0.0 waits for its answer. The official source of a code is the index.

### `atc_checks.csv`

The pairs looked up by hand: 196 rows. 189 take a warning away and 7 give one that the
rule did not.

| Field | Meaning |
| --- | --- |
| `id` | The `id` of the ingredient |
| `atc` | The code |
| `warning` | The warning that the pair should have; empty when the code is the ingredient's |
| `other` | With `other_ingredient`, the `id` of the ingredient that the code names |
| `basis` | What it rests on: `synonym`, `misspelled`, `group`, `chembl` or `who` |
| `evidence` | The evidence, in Spanish |

The index was read page by page in December 2026, from copies that a reading service had
saved between October and December. The codes of ChEMBL were read in the same month, and
ChEMBL is CC BY-SA 3.0. Only the codes that the CUM also declares were used from it, to
confirm them. One of the pairs, "Ranitidina bismuto", is held out: it is the error that the
measure of the rule found.

### `atc_retired.csv`

The codes that the CUM declares and the ATC has replaced: 121 rows.

| Field | Meaning |
| --- | --- |
| `atc` | The code |

They come from the WHO's list of changes, read on 2026-12-30. A code that still
exists for part of what it had is not here, such as `N02BE51`.

### How the rules read a text

- The name is the active part, without its salt: metoprolol succinate and
  metoprolol tartrate lead to "Metoprolol", each with its salt.
- A mineral is named by its compound: "Carbonato de calcio", not "Calcio".
  A text that names only the element leads to the element.
- The salt may be written among words about the product, as in "PELLETS DE
  ESOMEPRAZOL MAGNESICO". A text with two forms of one acid has no single salt.
- What follows "equivalente a" is not always the base. "METOPROLOL SUCCINATO
  EQUIVALENTE A METOPROLOL TARTRATO" is measured as another salt, so both
  sides are kept as written.
- The amounts are kept with the side they measure and are not converted.
  Percentages are left out: they say how pure the substance is. A number
  written in pieces, such as "98 .00 MG", gives no amount.
- Words that say how the substance was prepared, its quality or its strain,
  such as "micronizado", "USP" or "cepa Oka", are not part of the name.
- A word of 9 letters or more used in at most 2 registrations is read as a
  common one when they are one letter apart; from 13 letters, two letters. In a
  shorter word one letter tells medicines apart, as in tacrina and taurina, so
  only salts and other common words are corrected. Pairs of real words that look
  alike, such as inulina and insulina, are listed in the rules and stay apart.
- Texts that differ only in accents, spaces or signs lead to the same place.
- Different endings of a name, such as ciprofloxacino and ciprofloxacina, are one
  name. Different names, such as dipirona and metamizol, are joined by
  `synonyms.csv`.
- The flags:
  - `typo`: the text is misspelled.
  - `groups`: the text names several ingredients.
  - `not_active`: the text is an excipient, a color or a flavor.
  - `contradiction`: the text says two things that cannot both be true.
    "RIBOFLAVINA 98% (EQUIVALENTE A 3.4 MG DE VITAMINA B12)" is one:
    riboflavin is vitamin B2.
  - `unclear`: no single ingredient can be read in the text.

### How the rules were measured

A registration is held out when the SHA-256 of its number, as an integer, is a
multiple of 5: 7,323 of 36,267 registrations. It depends on nothing else, so a
registration is on the same side in every release. 3,488 texts are only in
held-out registrations. The rules, the overrides and the words the rules know
come from the rest.

Four samples of held-out texts were read one by one, each used once:

| Sample | Right ingredient or flag | When |
| --- | --- | --- |
| First | 119 of 150 (79%) | Before the rules corrected misspelled words |
| Second | 126 of 150 (84%) | After that; the errors it showed were then fixed |
| Third | 175 of 200 (87.5%) | Before the review of 2026-12-27 |
| Fourth | 173 of 200 (86.5%) | After the rules took in what the review asked for |

With 200 texts, the margin is about 5 points. So a text that is new to the
rules has led to the right ingredient about six times in seven, and more rules
have not changed that: what is left are rare cases, each one different.

The list also has the exceptions, so it does better than the rules alone. Three
samples of 200 texts were drawn at random from the whole list, each without the
texts of the ones before:

| Sample | Right ingredient or flag | Who read it |
| --- | --- | --- |
| First | 179 of 200 (89.5%) | The reviewer; the errors led to new rules |
| Second | 193 of 200 (96.5%) | Whoever built the list |
| Third | 195 of 200 (97.5%) | The reviewer |

In the third sample the reviewer approved the ingredient of the 200 texts. A
second look found five errors among them: the reviewer confirmed four, and the
fifth, a text on colistimethate that led to colistin, is corrected and not yet
reviewed. The errors of the three samples are fixed.

The four samples of held-out texts were read while building the list, not by the
reviewer. The texts read are not new to the rules any more: another
measure needs other texts.

## The list of brands

One file says which active ingredients each brand of the CUM has. Rules make it
from `cum_products.csv` and the list of active ingredients, and
`brand_overrides.csv` holds the exceptions, written by hand. The list is
CC BY-SA 4.0, like the CUM it comes from.

24,800 of the 35,120 rows of `cum_products.csv` (71%) have a brand, and they lead
to 15,068 brands. The rest name only the ingredient, alone or with a company. 9,458
brands are in a single registration.

The list covers every registration, also the fifth of them held out to measure the
rules. The rules still take the companies and the words of the ingredients only from
the rest. 2,444 rows, with 2,134 brands that no other registration has, come only
from registrations held out and have `split` = `held_out`. Nobody read them to look
for errors, except the names of the three samples below. The rules alone give the
brand; its ingredients also follow `synonyms.csv`.

A person who knows the regulation reviewed 200 rows on 2026-12-27, 190 brands: 40
that sound like another medicine or have several sets of ingredients, and the 160
most used of the rest. They are the ones with `reviewed` = `yes`. The review came
before the registrations held out were in the list. They gave other ingredients to
three of its brands, which are now flagged `ambiguous`: EXELON, NAFAZOL and SERVAMOX.
The 200 rows are 199 since the synonyms were joined: ACTRON had one with
acetaminofen and another with paracetamol.

### `brands.csv`

One row per brand and set of ingredients: 16,090 rows.

| Field | Meaning |
| --- | --- |
| `brand` | The brand in capitals, with its Ñ but without accents; of several spellings, the one most registrations use |
| `ingredients` | The `id` of each of its active ingredients, never of a synonym, in alphabetical order, joined by `+` |
| `registrations` | Registrations with that brand and those ingredients |
| `flag` | `ambiguous`, `incomplete` or empty |
| `split` | `held_out` when every registration of the row is held out, `train` for the rest |
| `note` | The reason for an exception, in Spanish; empty when there is nothing to explain |
| `reviewed` | `yes` when a person has reviewed that the brand has those ingredients, `no` until then; it does not cover the flag |

### `brand_overrides.csv`

266 names that the rules read wrong. They come from reading the brands that the
rules gave without the registrations held out, except POMADA MONTAÑA, which the
review of the third sample corrected.

| Field | Meaning |
| --- | --- |
| `scope` | `brand` when `text` is a brand the rules give, `product` when it is a whole name of the CUM |
| `text` | The brand or the name |
| `brand` | The right brand; empty when the name has none |
| `note` | The reason, in Spanish |

### How the rules read a name

- The brand ends where the strength, the form, the pack or the ingredient
  begins: "UNICLOX CAPSULAS 500 MG" is UNICLOX.
- The words that tell products of a brand apart stay in it: FORTE, PLUS, HCT, XR
  or NIÑOS. The ingredients often change with them.
- A name with only the ingredient has no brand, also when a company follows it:
  "IBUPROFENO MK". A word is taken as a company when it is next to four or more
  different sets of ingredients, or when it is on a list in the rules.
- The ingredients of the registration say which words are not a brand, even when
  the name spells them wrong or in English.
- The sign ® shows where a brand ends, but it is not proof of one: the CUM also
  writes it after an ingredient or a company.
- Spellings that differ only in spaces or signs are one brand. When two are used
  as much, the one with a hyphen stays: PIRE-FEN.
- The flags:
  - `ambiguous`: other rows have the same brand with other ingredients, so the
    brand alone does not say what a product has. 831 brands are.
  - `incomplete`: an ingredient of the product could not be named, so the row
    does not have them all. 147 rows are.

### How the reading was measured

The registrations held out are the same as for the ingredients. Three samples of
200 names that are only in them were read one by one, each used once:

| Sample | Right brand, or right to give none | Who read it |
| --- | --- | --- |
| First | 188 of 200 (94%) | Whoever built the list; its errors led to new rules |
| Second | 195 of 200 (97.5%) | Whoever built the list; the same |
| Third | 187 of 200 (93.5%) | The reviewer, with a second look |

In the third sample the reviewer marked 198 names as right, one as wrong and one
as doubtful, which was right. A second look, not by the reviewer, found 12 errors
among the 198, and the reviewer agreed. Eight of them kept words that are not the
brand, such as the route in MIGRAGESIN SUBCUTANEO. The 187 is from before the 13
errors were corrected. They are now, and so are the ones like them found in the
rest of the list. The three samples are not new to the rules any more: another
measure needs other names.

Reading the brand is one thing and finding it in the list is another. Without the
registrations held out, 78 of the 139 names of the second sample with a brand had
one that was in the list, and 68 also had the same ingredients there. It is what to
expect from the names that a new release brings.

## The labelled descriptions

Two sets of 300 descriptions of the CUM, each one with a label that says what it says, to
measure the normalizer. They are CC BY-SA 4.0, like the CUM. The first set measured the first
version of the rules. The second one is in the folder `second`, has the same files and
measures this version.

**The labels were made by a language model that also helped to write the normalizer. They
were checked against the CUM, and no person has reviewed them one by one.** They are not a
reference made by an expert, and a measure with them has to say so.

A label says what the text says and no more, by a [written guide](labelling-guide.md). So a
name with only a brand is labelled without its substance: 139 of the 200 names of the first
set are, and 122 of the second. What the
CUM registers for each product is in another field, `registered`, and what the normalizer
finds through a brand has to be compared with it and reported apart.

[How the normalizer is measured](evaluation.md) has the result with these labels. The errors
of both have been looked at since, so none of the 600 is new for whoever changes the rules.

### How they were labelled

The first set:

1. **Two readings.** Each text was read twice with version 0.4 of the guide, in separate
   sessions that had the texts, the guide and the names of the forms, and nothing of the CUM,
   of the other lists or of the normalizer's rules.
   The two readings were saved, with their SHA-256, before the CUM was opened.
2. **The CUM.** Each label was compared with what the CUM registers for the same product or
   raw material: the substances, the amounts and the form. 115 of the 300 texts were looked
   at one by one with that in view, because the readings differed, one of them had a doubt
   or the CUM did not say the same.
3. **The open cases.** The readers said what the guide did not settle. Rules R1 to R12 were
   written then, knowing the cases, and applied to all the labels.
4. **A review.** Another session went through the 300 with 11 mistakes put there on purpose.
   It found the 11, and one case more that the guide left open. The mistakes were plain ones,
   such as g for mg, so this says little of the subtle ones. Three labels changed after it, to
   follow the CUM where the list of forms has no form for the whole text, or to keep the more
   exact name.

In how many texts the two readings said the same, before anything was settled:

| Datum | Names of products | Raw materials |
| --- | --- | --- |
| Substances | 198 of 200 | 99 of 100 |
| Amounts | 199 of 200 | 100 of 100 |
| Form | 195 of 200 | not asked |

**The two readings are of the same model, so this says that it is steady, not that it is
right.** 786 of the 800 data follow both readings, 9 follow only one and 5 follow neither.

What the CUM says next to the final labels:

| Datum | `agrees` | `other_side` | `less_exact` | `differs` | `silent` | `not_written` | `same_text` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Substances, names | 61 | 0 | 0 | 0 | 0 | 139 | 0 |
| Amounts, names | 117 | 6 | 0 | 4 | 0 | 73 | 0 |
| Form, names | 71 | 0 | 47 | 2 | 2 | 78 | 0 |
| Substances, raw materials | 0 | 0 | 0 | 0 | 0 | 0 | 100 |
| Amounts, raw materials | 17 | 50 | 0 | 4 | 0 | 29 | 0 |

- `agrees`: it says the same, with another spelling, another unit or by another volume.
- `other_side`: the text has the amount of the salt and the CUM the one of the base, or the
  reverse, or the CUM has the parts of a total, and the two amounts are credible together.
- `less_exact`: the form of the text says less, such as TABLETA for a coated tablet.
- `differs`: it says something else. Some are errors of the CUM, such as 800 UI for 800.000.
- `silent`: it has nothing to compare with.
- `not_written`: the text does not say it.
- `same_text`: the text to label is itself the CUM's field for the ingredient, so it cannot
  confirm the name.

3 labels have a doubt: N185, C007, C034. The text can be read in another way, and `note` says
which.

**The limits:**

- The same model read the texts, settled them and helped to write the normalizer. A mistake
  that it makes every time is in the labels and in the normalizer, and makes the normalizer
  look better than it is.
- The CUM is not an independent judge. The lists of ingredients and brands are made from it,
  so agreeing with it is partly agreeing with oneself, and it has errors of its own.
- The sessions had some notes of this project in view, though none with an answer.
- 75 texts of the first reading were read again from scratch before comparing, because the
  files of two readers had crossed. The discarded answers differed from the new ones in 4.
- The model that writes the rules had seen the texts while labelling, and nothing here can
  prove that it had no effect.
- Labelling by hand was tried first with a part of the texts. It did not reach the agreement
  that had been fixed before comparing, so it was left, and those answers are not in the
  labels.

### How the second set was labelled

The same way, with version 0.5 of the guide, before the rules were frozen. What was
different:

- **Eight sessions**, four for each reading, with 75 texts each. They had the texts, the guide
  and the names of the forms. The two readings were saved, with their SHA-256, before the
  CUM was opened.
- **The CUM.** Another session looked at 112 of the 300 texts one by one. In N123 and C079
  it had put a number that is not in the text. The digits of the text were put back, and
  both labels stay doubtful.
- **The review** had 15 mistakes put there on purpose. The two sessions found the 15 and no
  other. They were plain ones here too.
- **The rules were written in another session**, which did not open the texts or the labels
  until the rules were frozen, except those two.

In how many texts the two readings said the same:

| Datum | Names of products | Raw materials |
| --- | --- | --- |
| Substances | 199 of 200 | 96 of 100 |
| Amounts | 200 of 200 | 99 of 100 |
| Form | 200 of 200 | not asked |

792 of the 800 data follow both readings, 6 follow only one and 2 follow neither.

What the CUM says next to the final labels:

| Datum | `agrees` | `other_side` | `less_exact` | `differs` | `silent` | `not_written` | `same_text` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Substances, names | 78 | 0 | 0 | 0 | 0 | 122 | 0 |
| Amounts, names | 113 | 10 | 0 | 1 | 0 | 76 | 0 |
| Form, names | 78 | 0 | 52 | 5 | 0 | 65 | 0 |
| Substances, raw materials | 0 | 0 | 0 | 0 | 0 | 0 | 100 |
| Amounts, raw materials | 14 | 64 | 0 | 3 | 1 | 18 | 0 |

8 labels have a doubt: N037, N059, N123, N192, C023, C037, C073, C079.

### `descriptions.csv`

300 rows in each set: 200 names of products and 100 long texts of the composition.

| Field | Meaning |
| --- | --- |
| `id` | `N001` to `N200` for the names and `C001` to `C100` for the composition |
| `group` | `product` or `composition` |
| `text` | The text, as the CUM writes it |
| `registration` | The number of a registration that has it |
| `known` | `yes` when a registration that is not held out has the same text, `no` for the rest |

How they were drawn, from the release of 2026-12-16 and with no one reading them:

- **The names** come from 200 registrations drawn at random among the ones held out, one
  from each. 28 of the 200 are also the name of a registration that is not held out,
  because a new release repeats names too. `known` marks them, to report them apart.
- **The composition texts** were drawn at random among the 657 that say "equivalente",
  have 60 characters or more, are only in registrations held out and had not been read.
- The order of the draw is a SHA-256 of a fixed word and the number or the text, so
  `colnorm labelling` gives the same descriptions on any computer.
- The second set was drawn with another fixed word, among what the first one and everything
  read until then left. 25 of its 200 names are also the name of a registration that is
  not held out.
- A registration with a name that was read while building the lists does not enter. In the
  first set that leaves out 607 of the 7,323, all with names that only registrations held
  out have, so the 200 have slightly fewer new names than the CUM: 88.4% of the
  registrations drawn from have a new name, and it was 89.2% before.

The lists also have rows that come only from registrations held out, with `split` =
`held_out`. A measure with these descriptions has to leave those rows out.

### `labels.csv`

One row for each description.

| Field | Meaning |
| --- | --- |
| `id` | The description |
| `form` | The form that the text says, an `id` of `dosage_forms.csv`. Empty when it says none, and in the composition |
| `other_form` | The words of the text, when no form of the list is close |
| `registered` | The active ingredients that the CUM registers for the product, as it writes them, joined with "; ". It is not in the text. Empty in the composition |
| `doubt` | `yes` when the text can be read in another way |
| `note` | What the other way is |

### `label_components.csv`

One row for each substance that the text names, and for each amount without its substance.
A text with neither has no row.

| Field | Meaning |
| --- | --- |
| `id` | The description |
| `position` | The order in the text, from 1 |
| `name` | The substance, in Spanish and without the salt. Empty when the text does not name it |
| `amount` | The amount, with a point for the decimals. In the composition, the one before "equivalente a" |
| `unit` | Its unit, in UCUM. Empty when the text has none |
| `per_amount` | In a name, what the amount comes in: the 5 of 30 MG/5 ML |
| `per_unit` | The unit of `per_amount` |
| `reference_amount` | In the composition, the amount after "equivalente a" |
| `reference_unit` | The unit of `reference_amount` |

### `label_evidence.csv`

One row for each datum: the substances, the amounts and, in the names, the form.

| Field | Meaning |
| --- | --- |
| `id` | The description |
| `field` | `names`, `amounts` or `form` |
| `first` | What the first reading said. In the amounts, "=" is between the two sides of an equivalence |
| `second` | What the second reading said |
| `source` | Which one the label follows: `both`, `first`, `second` or `neither` |
| `cum` | What the CUM says next to the label, with the values of the table above |
| `note` | How it was settled and with what evidence, for the ones looked at one by one |

### `read_texts.csv`

The texts of registrations held out that had been read before the draw: 1,683 for the first
set, and 2,039 for the second, which adds the first 300 and 56 more. None of them can be
drawn.

| Field | Meaning |
| --- | --- |
| `group` | `product` or `composition` |
| `text` | The text, as the CUM writes it |
| `sample` | `rules-1` to `rules-4` for the samples that measured the rules, `list` for the ones drawn from a whole list, `set-1` for the first 300, `other` for the rest |

The ones read in passing, to check one synonym or one code, were not written down, so a few
may be missing.

## The measures outside the CUM

[The normalizer against lists that are not the CUM](external-validation.md) uses three sources more. No list of the
package is made from them.

| Source | What is here | Terms of use |
| --- | --- | --- |
| INVIMA, Listado de medicamentos vitales no disponibles, 17 November 2026 | Only counts by row number | Its policy does not let it be copied for many people without its approval. It does not say that it is under INVIMA's licence for open data |
| INVIMA, Listado de medicamentos de venta libre, September 2026 | Only counts by row number | The same |
| Ministry of Health, [Consulta pública de precios de medicamentos](https://www.datos.gov.co/d/3he6-m866) of SISMED | The units and the value of each CUM, added up | CC BY-SA 4.0 |

The labels of the two lists were made by a program that shares no code with the normalizer and, where the text was not
enough, by a language model that also helped to write the normalizer. No person has reviewed them one by one.

### `readings.csv`

A row for each of the 1,349 rows of the two lists, with its number and no text. They are the counts of the first measure, before
the correction of "/1U".

| Field | Meaning |
| --- | --- |
| `list` | `vital` for the unavailable vital medicines, `otc` for the ones without a prescription |
| `row` | The number of the row in the list |
| `combination` | The same number in the rows with the same substances |
| `unlisted` | How many of its substances the package does not have |
| `odd` | `yes` when what the list says can be read but looks wrong |
| `substances_out` | Why the substances were set aside before measuring, empty when they were not |
| `strengths_out` | The same for the strengths |
| `form_out` | The same for the form |
| `normalizer` | The items given, the ones of the label and the right ones, as 2/2/1, of the substances, the strengths and the form |
| `other_order` | The same, with the form before the strength in the text |
| `simple_rules` | The same, with the simple rules |

### `sales.csv`

A row for each of the 12,577 CUM with units sold by a laboratory between June 2018 and May 2019. It is CC BY-SA 4.0,
like the data of SISMED and the CUM.

| Field | Meaning |
| --- | --- |
| `expediente` | The number of the registration |
| `consecutivo` | The number of the presentation: the two together are the CUM |
| `units` | The units reported in the twelve months, with each repeated row once |
| `value` | Their value in Colombian pesos |
| `state` | `in_force`, `not_in_force` or `not_in_release`, in the release of the CUM of 2026-12-16 |
| `columns` | The data that the columns of the CUM lead to: `i` the ingredients, `s` the strengths, `f` the form |
| `name` | The same, reading only the name of the product |
| `agrees` | `yes` when the ingredients read in the name are the ones that the CUM registers |
| `simple_rules` | The same as `name`, with the simple rules |

### `each_unit.csv`

The strengths before and after [the correction of "/1U"](external-validation.md#the-correction-of-1u): a row for each of the 348 vital
medicines and for 228 of the 298 products that the same document says were taken out of the list, with no text. The 1,001 without a
prescription are not here because none changes.

| Field | Meaning |
| --- | --- |
| `list` | `vital` for the unavailable vital medicines, `excluded` for the products taken out |
| `row` | The number of the row in the list, or among the products taken out |
| `each_unit` | `yes` when the text has "/1U", also as "/1 U" or "/1unidad" |
| `out` | Why the strengths were set aside before measuring, empty when they were not |
| `before` | The strengths given, the ones of the label and the right ones, as 2/1/1, with the rule before |
| `after` | The same, with the rule after |
| `all_before` | `yes` when the substances, the strengths and the form are right with the rule before. Empty when one was set aside or has no label |
| `all_after` | The same, with the rule after |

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
- The CUM is the only source of the ingredients, so an error of the CUM shows
  only when a text contradicts itself.
- Vaccines, blood factors and immunoglobulins keep the words of each text, so
  one substance can have several names.
- An isotope is part of the name: "molibdato de sodio Mo-99" is a
  radiopharmaceutical and "molibdato de sodio" a trace element.
- Joining the synonyms took the flag `ambiguous` from 70 brands, such as DOLEX
  NIÑOS, and 831 keep it. Some of those still have one ingredient under two names
  that are not joined, such as "vitamina-d" and "colecalciferol", or the names of a
  vaccine or a blood factor.
- The rules drop the numbers of a chemical name, so two substances can share a
  name. The list has "Ácido N imino diacético" for a text on mebrofenin.
- Some brands sound like an ingredient they do not have. GABAPENTAX is
  thiopental, CLOTRICAP itraconazole and OSIMERTYK trabectedin. The ATC code of
  their registrations says the same, so they are not errors of the CUM.
- A brand that is also a common word, or a company that names a product as a
  brand, can be read wrong.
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
for every pull request that changes how the sources are read. A new release of the CUM
always changes the counts, so from that day the check fails until the lists are written again.

`uv run colnorm news` says only what somebody has to look at: the dosage forms, units and
active ingredients that the CUM did not have, and any change in the FDA's terms, in its units
and in Circular 420. It reads the new texts of the CUM with the rules, and gives apart the ones
that only write a known ingredient in another way. The same workflow runs it every week and
[tells what is new in an issue](decisions/0006-weekly-look.md), which is closed when the lists have it. It
does not look at the products, the brands or the ATC codes, nor at what the CUM no longer has.

`uv run colnorm ingredients` makes the list of active ingredients again from
`cum_ingredients.csv`, `overrides.csv`, `synonyms.csv` and `names.csv`. The tests
fail when the list is not what the rules and those files give. Rows that a person has reviewed stay as
they are, and the tests fail if a new rule would lead them somewhere else.

`ingredient_codes.csv` is not made again by any command, because the copy of the
GSRS is not here. `uv run colnorm ingredients` keeps its rows, adds one with
`not_looked_up` for each new ingredient and drops the ones that become synonyms.

`uv run colnorm atc` makes `ingredient_atc.csv` again from `cum_atc.csv`, the list of
active ingredients, `atc_checks.csv` and `atc_retired.csv`. A new pair has a warning
until something confirms it. The tests fail when the list is not what those files give,
and when a pair has neither a warning nor what confirms it.

`uv run colnorm brands` makes the list of brands again from `cum_products.csv`,
the list of active ingredients and `brand_overrides.csv`. It stops, and the
tests fail, when a row that a person has reviewed would disappear.

`uv run colnorm labelling --release FOLDER` draws the descriptions again from a release. The
labels are not made by any command. The tests fail when a label breaks a rule that can be
checked, such as an amount that is not in the text, or when the counts of this page are not
the ones of `label_evidence.csv`.

`uv run colnorm external` adds up again the counts of `readings.csv`, `sales.csv` and `each_unit.csv`. To make the first one again it
needs the rows and the labels of the two lists, which are not here. For the second one, it needs a release of the CUM.

The lists of forms and units are written by hand. When a source list gains
or loses a text, the tests fail until `dosage_form_variants.csv` or
`unit_variants.csv` has a row for each text of the sources and no other.
