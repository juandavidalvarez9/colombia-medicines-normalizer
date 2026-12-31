# The normalizer against lists that are not the CUM

The [first measures](evaluation.md) use descriptions of the CUM, which is also what the lists of the
package are made from. This page looks outside in two ways:

- **[Two lists of INVIMA](#two-lists-of-invima)** with the substance, the strength and the form in
  separate columns: can the normalizer read them when they are put in one text?
- **[The sales reported to SISMED](#the-sales-reported-to-sismed)**: how much of what is sold has a CUM
  that the package takes to an ingredient, a strength and a form?

What follows, up to [the result](#the-result), was written on 2026-12-31, before running the normalizer
on any row of the two lists and before counting any coverage. The rules and the lists are the ones of the version
that [the second 300](evaluation.md#the-second-300) measured: nothing changes in them for this page. One rule was
corrected after it, and [has its own measure](#the-correction-of-1u).

## Two lists of INVIMA

| | Unavailable vital medicines | Medicines without a prescription |
| --- | --- | --- |
| Title | Listado de medicamentos vitales no disponibles | Listado de medicamentos de venta libre |
| Version | 17 November 2026 | September 2026 |
| Rows | 348 | 1,001 |

They are the newest ones, and close to the release of the CUM of 16 December 2026. The older ones that the
plan had in mind have several strengths in one row.

### Why they are a different test, and an easier one

- **The label is INVIMA's.** It is the content of three columns, and nobody read it from a sentence.
- **Many vital medicines are not registered in Colombia**, so their substances may be missing from lists
  made from the CUM.
- **The text is made here**, by putting the columns together, and that makes it easier than a real
  description. It always names the substance, it has no brand, no pack and no company, and the three
  things come in the same order. In the names of the CUM, only 78 of 200 say their substance.
- So these numbers say how the normalizer reads tidy text about other medicines. They cannot be compared
  with the ones of the names of the CUM, nor put in their place.

### The text

`substance strength form`, with the three columns as they are written, joined with one space. That is the
usual order of a name in the CUM, and the numbers are the ones of this order.

The same rows are also read as `substance form strength`, which is how INVIMA writes the excluded
products in the same document. It says how much depends on the order.

### From the columns to the label

- **The rows** were taken from the PDF. The ones of vital medicines are compared, cell by cell, with the
  Excel file that INVIMA publishes with it. The ones without a prescription exist only as a PDF, so two
  programs read them, one by the lines of the table and one by the place of each word, and the cells
  that differ were looked at on the page.
- **The label** has each substance with its amount, its unit and what it comes in, and the form, by the rules
  of the [guide](labelling-guide.md). A program that shares no code with the normalizer reads the
  numbers. The substances and the forms that are not written exactly as in the lists of the package were
  decided one by one, by a language model that also helped to write the normalizer.
- **A container is not what an amount comes in**: "10 mg / vial" is 10 mg. When it gives its volume, as in
  "ampolla (3 mL)", it is.
- **Two answers are right** when the row says both, as in "vitamina B6 (piridoxina)", or when two forms of the
  list say the same with other words.
- **A substance that the package does not have** stays in the label, and counts as missed.
- **The labels were audited** before measuring by three separate sessions that did not know what the
  normalizer answers, with 48 mistakes put there on purpose.

### The rows that the list leaves unclear

The columns are not corrected. When one of them cannot have a single answer, **that datum of that row is set
aside** before measuring, with its reason, and the other data of the row stay:

- the amounts are not as many as the substances, or one has no unit or a sign is missing;
- the row has several strengths or several forms;
- the strength is explained in a sentence, or is given by its equivalence;
- a count of microorganisms, or a potency against venoms.

An amount that can be read but looks wrong, such as 140 g of bromhexine in 100 mL of syrup, stays as INVIMA
writes it: what is measured is the reading. Those rows are listed apart.

### What is counted

The same as in [the evaluation](evaluation.md#what-is-counted): substances, strengths and form, with their
precision and recall and the same intervals. With these differences:

- When the text says an equivalence, the amount that the normalizer gives as the one after it counts too.
- **Everything right** uses only the rows with the three data clear.
- The two lists are not added up, because one has three times the rows of the other.
- Many rows repeat the same substances with another strength, so the rows are not independent and the
  intervals are narrow. For that reason everything right is given again with **each combination of substances
  counted once**.
- The whole lists of the package are used, because none was made from these documents.
- It is compared with the [simple rules](evaluation.md#what-it-is-compared-with) on the same texts.

No goal was set. It is measured once and published as it comes out. The errors are listed and not corrected.

## The sales reported to SISMED

The [public prices of SISMED](https://www.datos.gov.co/d/3he6-m866), of the Ministry of Health, have the
CUM and the units of each transaction. **They are not a test of reading**: their text is the one of the CUM. They
say how much each CUM weighs in what is sold.

### Which rows are sales

- **The last twelve whole months** of the file: June 2018 to May 2019. It ends in June 2019, with a quarter
  of the usual rows.
- **`VENTA`, and not `COMPRA` nor `RECOBRO`.** The purchase of a clinic is the sale of someone else, already in the
  file.
- **Reported by a `LABORATORIO`.** Wholesalers, clinics and insurers also report sales, and what they sell
  was sold to them before. The first sale counts each unit once. All the rows of the file are of
  what it calls a primary institutional transaction, so what is bought in a drugstore without the health
  system may be missing.
- **Rows with units.** Most have zero.
- **Each different row once.** The file repeats rows with the same CUM, month, units and prices, two or three
  times: 35% of the units of May 2019 are in such copies.

That leaves 633 million units and 9.6 billion (10¹²) pesos in 12,577 CUM. A unit is what each laboratory
reports, sometimes a box and sometimes a tablet, and the file does not say which. So the same share is
also given by value and by number of CUM.

### What is covered

A CUM is covered when its ingredients, its strengths and its form are normalized, the three:

- **By its columns in the CUM.** Each text of its composition leads to an ingredient of the package, each amount
  has a unit with a UCUM code, and its form leads to one of the list. This is the number of the plan.
- **By its name alone.** The normalizer reads the name of the product and gives an ingredient, a strength with
  its unit and a form. This is what someone would get with a list of purchases that has no CUM. Next to it is
  how often the ingredients are the ones that the CUM registers, and what the simple rules give.

The whole lists are used, and they were made with these products, so this says how much they cover and not how
right they are.

The release of the CUM is the one of 16 December 2026, seven years later. The coverage is given apart for the
registrations in force, the ones that are not any more, and the CUM that are not in the release, which count as
not covered.

All the sales are counted, so there is no error of sampling. The interval says how much the result rests on
a few products: 2,000 samples of the registrations.

## The order

1. This page, and the labels.
2. The SHA-256 of the labels, the rules and the lists are written down.
3. One measure of each part, published whatever it says.

## The result

Measured on 2026-12-31, once, with the rules and the lists of the second 300. These are the numbers from before
[the correction of "/1U"](#the-correction-of-1u) and from before [the one of the
mixtures](evaluation.md#whose-is-each-amount-in-a-mixture), the two rules that have changed since.

### Two lists of INVIMA, result

**It reads everything right in 59% of the unavailable vital medicines and in 84% of the ones without a
prescription.** The form is almost always right. The strengths are what fails most.

```text
                                given label right  precision           recall              F1
unavailable vital medicines (348)
  substances                      324   381   309  0.95 (0.93 to 0.97) 0.81 (0.77 to 0.85) 0.88 (0.84 to 0.91)
  strengths                       418   351   314  0.75 (0.71 to 0.79) 0.89 (0.86 to 0.92) 0.82 (0.78 to 0.85)
  form                            345   345   342  0.99 (0.97 to 1.00) 0.99 (0.97 to 1.00) 0.99 (0.98 to 1.00)
  everything right, of 323                    189  0.59 (0.53 to 0.64)
  each combination once                            0.53 (0.46 to 0.60)
without a prescription (1001)
  substances                     2106  2183  2028  0.96 (0.95 to 0.97) 0.93 (0.92 to 0.94) 0.95 (0.94 to 0.96)
  strengths                      1827  1857  1488  0.81 (0.80 to 0.83) 0.80 (0.78 to 0.82) 0.81 (0.76 to 0.85)
  form                            957   960   927  0.97 (0.96 to 0.98) 0.97 (0.95 to 0.98) 0.97 (0.95 to 0.98)
  everything right, of 892                    746  0.84 (0.81 to 0.86)
  each combination once                            0.74 (0.69 to 0.78)

F1                                  substances  strengths   form        all right
unavailable vital medicines
  the normalizer                    0.88        0.82        0.99        0.59
    with the form before the strength0.87        0.82        0.99        0.59
  simple rules                      0.82        0.34        0.90        0.20
without a prescription
  the normalizer                    0.95        0.81        0.97        0.84
    with the form before the strength0.95        0.81        0.97        0.84
  simple rules                      0.93        0.37        0.92        0.28

Set aside before measuring                   vital   otc
  substances: antivenom                         10     0
  substances: free_text                          0     4
  substances: missing_sign                       0     1
  strengths: counts_differ                       1    18
  strengths: equivalence                         3    10
  strengths: free_text                           1     9
  strengths: microorganisms                      0    16
  strengths: missing_unit                        1    12
  strengths: percent_per_volume                  2     0
  strengths: several_strengths                   6     8
  strengths: unclear_number                      0     1
  strengths: unit_without_code                   0     1
  strengths: with_its_substance                  8     1
  strengths: written_twice                       1     1
  strengths: wrong_unit                          0     1
  form: several_forms                            1    29
  form: unclear                                  0     6
```

- **Two things explain most of the errors in the vital medicines.** The package does not have 39 of the 381
  substances, because it was made from the medicines registered in Colombia. And INVIMA writes "10 mg/1U" for 10 mg
  in each unit, and the normalizer takes the "1U" for another amount, of one unit: that alone is in 59 of the
  96 rows with a wrong strength, and is the only error of 35 rows.
- **One missed substance costs all the strengths of its row.** In a mixture, when there are not as many substances
  as amounts, the normalizer does not say whose each one is. The list of medicines without a prescription has
  many mixtures.
- **The order of the text makes no difference**: with the form before the strength the numbers are the same but
  for one hundredth.
- **The rules are worth it for the strengths**: 0.82 and 0.81 of F1, and 0.34 and 0.37 the simple ones. For the
  substances of the second list they add little, 0.95 against 0.93.
- **Each combination of substances counted once** gives less, 53% and 74%, because the substances with many
  rows are the ones that it reads best.

The names of the second 300 have everything right in 92%. The two numbers cannot be compared one by one, because of
what the texts have inside: every row has a substance and a strength, and a name of the CUM often has
neither, which is right when it is left empty.

### What is not as clean as it should be

- The same language model wrote the rules and made the labels. The session that made them had read the rules, though no
  answer of the normalizer.
- The three sessions that audited the labels found the 48 planted mistakes, and two real ones: a number with a space
  after the comma, read as ten times more. Those two and twelve other rows were changed before measuring. The planted mistakes
  were plain ones, so this says little of the subtle ones.
- After measuring, eight labels look arguable, and they stay. In three rows of hydrocortisone, "tópico" is next to the
  substance and the form says only "crema" or "gel": the normalizer answers the topical one. In five of *Bacillus
  clausii* it also gives its spores, which the text names.
- The code that counts was sealed too. After measuring, only an import, some names and the list of its files
  changed, and it gives the same result.

### The SHA-256, written down before measuring

The rows and the labels are not in this repository (see [below](#why-the-rows-are-not-here)). The rules and the lists
have the ones of [the second 300](evaluation.md#what-is-not-as-clean-as-it-should-be).

```text
20707a8685a34d3a5277b683c5158982ccfc7c373d9c8e2e038e4c817fee1413  the PDF of the vital medicines
3bbd1557e232cd280330e935d57ef49fb1831f45471b46ebec16918e701a1eb3  its Excel file
3d88f76f03c004ca3659807fbbb694fa6be9ece2f2d41cc8159bad7faab0ed8e  the PDF of the ones without a prescription
33cadf613de883b7f47aa803cf93c1a7bb1e26cd3d4b2b89e16aba82c2a393e1  rows.csv
ef9709846664ce89e7d54c974a0212dcd99008152f38d56f4617e4f32e258f03  labels.csv
995b1065aaeb597cc4b625b998531886ad6480febd28c78c42be5ed5f1df20b5  label_components.csv
d8012fa912229318c2bed175a9a84322901fa6f0120571ce3fdcd49a70a31dd5  the sales of each CUM, before looking them up
```

### What went wrong

The errors were looked at after the measure. Only the first one of this table has been
[corrected since](#the-correction-of-1u). A row can have errors in several data.
[`readings.csv`](data-card.md#readingscsv) has the counts of each row by its number in the list.

| Strengths, in the rows that have one wrong | Vital | Without a prescription |
| --- | --- | --- |
| "/1U" read as another amount | 59 | 0 |
| The volume of the ampoule, in brackets, is not linked to the amount | 21 | 0 |
| The same strength in % and in mg, or in meq, and it gives both or the other one | 6 | 0 |
| The area of a patch, in cm², is lost | 4 | 4 |
| The weight of the sachet or of the dose, after the slash, read as another amount | 2 | 14 |
| "Equivalente a" in one of the substances, so the rest of the text is not read | 0 | 13 |
| An amount in mL of a liquid substance is not read | 0 | 7 |
| A substance is missed or added in the same row, and most often the amounts are left without an owner | 0 | 62 |
| Others | 4 | 12 |

| Substances, in the rows that have one wrong | Vital | Without a prescription |
| --- | --- | --- |
| One or more that the package does not have | 38 | 34 |
| "Eucalipto", which it does not have either, read as eucaliptol, only a part of it | 0 | 10 |
| The gelatin of a capsule taken for an ingredient | 0 | 6 |
| Interferon with the Greek letter α | 8 | 0 |
| Others: another way to write a name, misspelled words, a salt or a synonym that is taken for another substance | 25 | 76 |

The form is wrong in 3 and 34 rows. In the second list, most are words of the substance that are also a form, such as "ruibarbo
polvo" or "tintura", and "crema dental", which it reads as a cream.

### The rows of the list that look wrong

They can be read, so they count as they are written. By their number:

- **Vital medicines**: 213 and 292, tablets with their amount per mL, and 239, a patch with 36 mg in each cm².
- **Without a prescription**: amounts that are too big or too small for the medicine, many of them g for mg or mg for g (17, 220, 336, 434,
  464, 496, 497, 759, 777, 856, 919, 965), two amounts that look swapped (84, 963), an effervescent tablet with 1 mg of
  what others have 1 g (170), and a "vitamina D4" (376).

### The sales reported to SISMED, result

**99.5% of the units sold have a CUM that the package takes to an ingredient, a strength and a form. With the name
alone it is 34.8%.**

```text
Sales with the data normalized               units   value     CUM
by the columns of the CUM
  ingredient                                 99.5%   99.4%   99.5%
  strength                                  100.0%   99.8%   99.8%
  form                                      100.0%   99.7%   99.6%
  the three                                  99.5%   99.1%   99.0%
  interval of the three                     98.9% to 99.9%
by the name alone
  ingredient                                 89.7%   90.5%   91.0%
  strength                                   61.5%   58.7%   57.0%
  form                                       57.3%   53.4%   61.7%
  the three                                  34.8%   33.0%   37.1%
  interval of the three                     29.8% to 40.1%
by the name alone, with the simple rules
  ingredient                                 51.4%   15.2%   27.5%
  strength                                   57.9%   57.1%   57.9%
  form                                       50.7%   47.2%   55.0%
  the three                                  23.5%    7.6%   15.2%
  interval of the three                     19.6% to 27.9%

Of the names that give an ingredient         units   value     CUM
  exactly the ingredients of the CUM         95.7%   98.2%   98.3%

By the columns, the three                    units   value     CUM    sold
  in force                                   99.5%   99.1%   99.0%   83.4%
  not in force any more                      99.7%   99.1%   99.2%   16.6%
  not in the release                          0.0%    0.0%    0.0%    0.0%
```

- **The first number is about the lists, not about reading.** The CUM already has the ingredient, the amount and the form in
  columns, and the lists were made to take each of those texts to a code. What is left out is above all one product
  whose ingredient is cod liver oil with vitamins, in a text that names several.
- **The second one is about the names.** For 41.5% of the units the name says no form, and for 36.0% no strength: "ACETAMINOFEN
  500 MG" says no form, and nothing is guessed. So whoever has only names of products will not get the three data for
  two of each three units, and needs the CUM.
- **When it gives an ingredient, it is the one that the CUM registers** in 95.7% of the units. The most sold name with a
  difference is an oral rehydration solution: it says "con zinc" and not the salts nor the glucose.
- **Seven years do not matter much.** Of the 12,577 CUM sold in 2018 and 2019, 6 are not in the release of December 2026. But
  17% of the units are of registrations that are not in force any more: without the lists of the expired ones, they
  would not be found.

It says nothing of what is sold today, nor of the sales outside the health system.

## The correction of "/1U"

This section, up to [its result](#the-correction-of-1u-result), was written on 2026-12-31 before changing any
rule.

INVIMA writes "10 mg/1U" for 10 mg in each unit, and the normalizer takes the "1U" for another amount. It is
the mistake that repeats most in the strengths of the vital medicines, and the only one that changes here. The
other mistakes of [the list](#what-went-wrong) stay as they are.

- **Where it is.** 59 of the 348 vital medicines have it, written "/1U", "/1 U" or "/1unidad", and none of the
  1,001 without a prescription. In the CUM, none of the 35,120 names of products nor of the 21,047 texts of
  raw materials. The rules were written with the CUM, so they never met it.
- **What changes.** After an amount or a volume and a slash, exactly one "U", "unid" or "unidad" is each unit
  of the product, as a tablet or a vial would be. It is not an amount, nor what the amount comes in.
- **What cannot change.** "U" is also a unit of activity: "100 U/mL" of insulin, "10000 U/1U" of asparaginase,
  where only the second one is the unit of the product. "1 UI" is always an activity.

### How it is measured

- **The rows that showed the mistake are not blind any more.** They are read again, and the number is given as
  before and after on texts already seen. It does not replace [the first one](#two-lists-of-invima-result).
- **228 texts that nobody had read.** The document of the vital medicines ends with 298 products that were
  taken out of the list, each as one text with its substance, its form and its strength. 60 were seen while
  preparing this page, 4 are the same as a row already read and 6 repeat another one. The rest have not been
  opened by who changes the rule. A search counted, without showing them, that 15 have a "/1U". They are few,
  so the interval will be wide.
- **Their labels** have only the strengths, by the [guide](labelling-guide.md): two sessions of a language
  model read them apart, without knowing the rules nor what is being corrected, and a third one settles what
  they read in two ways. An amount that cannot have a single answer is set aside with its reason, before
  measuring.
- **An amount is compared alone**, with its unit and what it comes in, and not with its substance, because the
  substances of these texts are not labelled. In the two lists it is compared as before.
- **Nothing else can get worse**: the two sets of 300, the names of the CUM and the two lists are read with
  the rule before and after, and every text that changes is counted.
- The labels and the rule are sealed with their SHA-256, and the 228 are measured once. No goal was set.

### The correction of "/1U", result

Measured on 2026-12-31, once.

**Of the 14 texts never read before that have "/1U" and a clear strength, 13 are right now, and none was.**
They are few: the interval of that 93% goes from 69% to 99%. In the 228 texts, the precision of the strengths
goes from 0.87 to 0.92, and the recall is the same.

```text
Strengths                       given label right  precision           recall
unavailable vital medicines, already read (348)
  before                          418   351   314  0.75 (0.71 to 0.79) 0.89 (0.86 to 0.92)
  after                           358   351   314  0.88 (0.84 to 0.91) 0.89 (0.86 to 0.92)
  rows with "/1U" right, of 59                  0 before, 56 after
  rows with their strengths right, of 325     229 before, 285 after
  everything right, of 323                    189 before, 223 after
taken out of that list, never read before (228)
  before                          234   214   203  0.87 (0.82 to 0.91) 0.95 (0.91 to 0.97)
  after                           220   214   203  0.92 (0.88 to 0.95) 0.95 (0.91 to 0.97)
  rows with "/1U" right, of 14                  0 before, 13 after
  rows with their strengths right, of 206     176 before, 189 after
```

- **In the vital medicines already read**, the precision goes from 0.75 to 0.88, and the rows with everything
  right from 189 to 223 of 323, 69%. The rule was written looking at them, so this says that the correction
  does what it should, and not how it does with new texts. Of their 59 rows, 3 are still wrong: two have their
  amount in mL, which is another mistake, and in the other one the package lacks one of the two substances.
- **Nothing else changes.** None of the 56,167 texts of the CUM gives another answer, and neither do the 1,001
  rows without a prescription, nor any row without "/1U". So the numbers of [the evaluation](evaluation.md)
  and the ones of [the sales](#the-sales-reported-to-sismed-result) are the same, and whoever reads only names
  of the CUM gains nothing.
- **The two sessions that labelled the 228 never took the "1U" for an amount**, and nobody had told them what
  it was.

What is not as clean as it should be:

- The same language model wrote the rule and made the labels, and no person has reviewed them. The two
  readings differ in the amounts of 2 texts of 228, and in the reason of 16 that both set aside. No mistakes
  were planted this time.
- The search that counted the "/1U" was made before writing the rule, so it was known that they are written
  like the ones already read. 68 of the 228 start with a substance of the main list.
- 22 of the 228 were set aside, 15 of them because an amount has no unit.
- The other mistakes of the 228 have not been looked at, so that they can measure the correction of another
  one.

The SHA-256, written down before measuring:

```text
2b17d2fb8d2110bf26c5259265d8ca8dd2ad556ded4108e452fb560b8dfc9413  texts.csv, the 228
0a2d5f35546c1c08199859d65d82ee0d7e9eadb20987f4df474e3ba437b3495e  labels.csv
5f67858b8366327cf01b0ce8a0aafbdba0a42b06258dc3a96ba5147c1a6498d3  label_components.csv
2279ed183ffd20390dfc13b2244384c291d39654a43316dc1412ae641568f215  strengths.py
```

## Why the rows are not here

INVIMA's [policy of use](https://www.invima.gov.co) (GDI-DIE-PL009) lets its information be used to inform, teach and
research, and does not let it be copied to be available to many people without its approval. It also has a licence
for open data, which would allow it with attribution, but the two lists do not say that they are under it. So this repository has
only where they are, their SHA-256 and the counts of each row, by its number.

That means that **the measure cannot be repeated from this repository alone**: the counts can be added up again, which
`uv run colnorm external` does, but whoever wants to check a label has to make the rows again from the PDF. If INVIMA
approves it, the rows and the labels can be added.

The data of SISMED is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), so
[`sales.csv`](data-card.md#salescsv) has the units and the value of each CUM, and that part can be repeated:

```text
uv run colnorm external --sales src/colombia_medicines_normalizer/data/external/sales.csv --release FOLDER
```
