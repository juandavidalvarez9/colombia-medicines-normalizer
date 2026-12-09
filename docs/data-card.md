# Data card

The package carries four lists of dosage forms, each read from a public
source by `colnorm sources`. Next to them, `sources.json` records the
address, time, size and SHA-256 of each download, and the CUM release the
forms were counted in. The lists are in
`src/colombia_medicines_normalizer/data/sources/`.

## Sources

| List | Source | Terms of use | Updated |
| --- | --- | --- | --- |
| `invima_circular_420_vocabulary.csv`, `invima_circular_420_codes.csv` | [INVIMA, Circular 420 of 2006](https://normograma.invima.gov.co/normograma/compilacion/docs/circular_invima_0420_2006.htm) | The page carries a copyright notice of INVIMA and Avance Jurídico Casa Editorial. Only names, synonyms, sources and codes are copied; the definitions are not. | The circular is from 2006 |
| `fda_dosage_forms.csv` | The [NCI file of FDA terms](https://evs.nci.nih.gov/ftp1/FDA/SPL/FDA-SPL_NCIt_Subsets.txt), subset C54456, and the FDA's [Dosage Forms page](https://www.fda.gov/industry/structured-product-labeling-resources/dosage-forms) | Works of the US government; the NCI asks to be credited as the source | The NCI file monthly; the FDA page says it is current as of 2022-02-03 |
| `cum_dosage_forms.csv` | The newest release of [colombia-medicines-catalog](https://github.com/juandavidalvarez9/colombia-medicines-catalog), made from the CUM of INVIMA | CC BY-SA 4.0, like the CUM | When INVIMA publishes a new version |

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

## Known problems

- The circular is from 2006 and coarser than current use: 34 codes against
  111 forms in the CUM. It names neither creams nor injectables.
- The circular's vocabulary and its table of codes spell the forms in
  different ways ("Gas" and "GASES"). The lists keep both as published;
  joining them is a later step.
- Some forms in the CUM are generic ("INYECTABLES"), group several forms
  ("CREMAS. GELES. UNGUENTOS Y PASTAS") or are misspelled
  ("SUSPENSIONINYECTABLE"). The list keeps them as written.
- The NCI file has terms that are not human dosage forms, such as TAG and
  PENDANT, and one route of administration, INTRACAMERAL. The list keeps
  them as published.
- The NCI file and the FDA page spell 7 terms differently, such as SYSTEM and
  DRUG DELIVERY SYSTEM. The list keeps both spellings.

## How to refresh it

`uv run colnorm sources` downloads the sources and writes the lists, and
`uv run colnorm sources --check` says which lists differ from the sources
today. The "Dosage form sources" workflow runs the check on GitHub's servers
for every pull request that changes how the sources are read.
