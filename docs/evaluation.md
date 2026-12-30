# How the normalizer is measured

This page was written on 2026-12-30, before the first rule of the normalizer, so that the way to
count does not depend on the result. Only [the result](#the-result) and what follows were added after it.

## What is known of the 300 labels before measuring

- The 300 texts and their labels were not opened while the rules were written. The code reads
  them only to leave them out, or to measure, and prints counts.
- The [guide](labelling-guide.md) was read, because it says what counts as an answer. Its rules R1
  to R12 were written after seeing the 300, so what they say about them reached the rules of the
  normalizer that way.
- The counts of the data card were read too: how many names have no substance or no form.

## What is counted

A description has items of three fields. Precision is how many of the items that the normalizer
gives are right, recall how many of the ones of the label it gives, and F1 joins the two.

- **Substances**: each substance that the text names, once. Only the ones that the normalizer marks
  as `written` count here. One that it knows through the brand is never in the label, and is
  counted apart.
- **Strengths**: in a name, each amount with its unit and what it comes in, all as one item: 30 mg
  per 5 mL. In a raw material, the amount before "equivalente a" and the one after it are two
  items, and an amount on the other side is wrong.
- **Form**: the form of the list that the text says, only in the names. When the label has a form
  that is not in the list, the normalizer cannot give it, and it counts as missed.

Two things count as the same when:

- **Substance**: the two names lead to the same ingredient of the list, by its `id`, its name or a
  synonym, or have the same words. The names of the label are looked up as they are, without the
  rules.
- **Strength**: the numbers are equal and the UCUM codes are the same. 0.5 g is not 500 mg here,
  because the label copies the unit of the text.
- **Form**: it is the same `id`. A form that says less or more is wrong.

**How the components are paired.** Each item is paired with one of the label, one to one. When the
label names two substances or more, a strength also has to be with its substance. When it names one
or none, the strength is compared alone, so an error in the substance does not count twice.

**Whole description**: the part of the descriptions with the three fields right, with nothing
missing and nothing more. An empty field is right when the label is empty.

**Abstention**: the part of the descriptions where the normalizer leaves a field empty. Next to it is
the part where the label is empty, which is what it should be.

**Intervals**, all of 95%: Wilson's for the parts, precision and recall, and for F1 the percentiles of
2,000 samples of the descriptions with a fixed seed. Wilson's treats the items of one description as
independent, which they are not, so the interval is a little narrow for texts with several.

## The doubtful labels

3 labels say that the text can be read in another way. They stay in the measure as they are, and the
same measure without them is given next to it.

## Through the brand

For the 200 names, all the ingredients that the normalizer gives, written or through the brand, are
compared with the ones that the CUM registers for the product. The CUM is not an independent judge
there: the list of brands is made from it.

## What the lists may know

The lists were made with all the CUM, held-out registrations included. So the measure uses the lists
without what only those registrations have: the texts of the composition, the ingredients and the
brands with `split` = `held_out`, and whether a brand is ambiguous is worked out again without them. That
is the number for the README. The one with the whole lists is given next to it, to show how much they
would add.

## What it is compared with

1. **The same name in the CUM.** Looks for the same text among the registrations that are not held out
   and copies what the CUM registers. Looking in the whole CUM would find the very product that is
   measured. So it can only answer the names that repeat, and none of the raw materials.
2. **The most similar name.** The same, with the text that shares the most groups of three letters. It
   always answers, so it says how much of the work the CUM does by itself.
3. **Simple rules.** The names of the lists, whole words only, and the first pattern of number and
   unit. It is what a first afternoon of work gives.

The plan had two: the first one, which in the whole CUM would copy the answer, and "the rules and lists
of the first version", which is this normalizer and will be the one to compare the next versions with.

## The second measure

The names of the registrations held out, without the 300 nor any other with the same text, are compared
with the fields of the CUM. These are not labels of the text: the CUM registers what the product has,
and not what its name says. So the numbers say how often the two go together, and not how often the
normalizer is right.

- **Ingredients**: all, written or through the brand. The judge is not independent, because the lists
  come from the same field of other registrations.
- **Strengths**: whether the number of the name is the one of the CUM, also in another unit or by
  another volume. The CUM can have the amount of the salt or of the base.
- **Form**: whether it is the same form, and whether one of them only says less, such as TABLETA for a
  coated tablet.

## The order

1. This page.
2. The rules, with the registrations that are not held out.
3. The rules are frozen, and the SHA-256 of their files is written down.
4. One measure with the 300. It is the one published, good or bad.
5. If an error is corrected after seeing the 300, the new number is not blind and says so next to the
   first.

## The result

Measured on 2026-12-30, once, with the rules as they are in this version. No rule has changed since.
The SHA-256 of their files, written down before measuring:

```text
6ff99423f4277d09cb4986d1cddc67e206d3a6cea894bf0ce284ea991ad29383  strengths.py
b086e39e3ffae00a124cdc1a6215dd58996c8fefbf9ecd5c162613e19ec260ff  form_rules.py
a8a9dbf088d0144e0cf5e0c7fa3c0dac29fe4e48315c7f82b3e578e70dcb1401  normalizer.py
```

What is not as clean as it should be:

- Two data of two labels, a unit and a volume without their text, were seen in the tests of the
  labelled set before the rules were finished. No rule comes from them.
- The comparison with the whole lists through the brand was added to the report after measuring. It
  does not change any other number.
- The rules and the labels come from the same language model, as the
  [data card](data-card.md#how-they-were-labelled) says. A mistake that it makes in both is not seen
  here.

```text
                                given label right  precision           recall              F1
names of products (200)
  substances                       65    67    61  0.94 (0.85 to 0.98) 0.91 (0.82 to 0.96) 0.92 (0.85 to 0.98)
  strengths                       142   138   137  0.96 (0.92 to 0.98) 0.99 (0.96 to 1.00) 0.98 (0.96 to 1.00)
  form                            115   122   114  0.99 (0.95 to 1.00) 0.93 (0.88 to 0.97) 0.96 (0.93 to 0.99)
  everything right                            183  0.92 (0.87 to 0.95)
raw materials (100)
  substances                      100   100    86  0.86 (0.78 to 0.91) 0.86 (0.78 to 0.91) 0.86 (0.79 to 0.93)
  strengths                        76    80    75  0.99 (0.93 to 1.00) 0.94 (0.86 to 0.97) 0.96 (0.93 to 0.99)
  everything right                             83  0.83 (0.74 to 0.89)

F1                              names of products                               raw materials
                                substances  strengths   form        all right   substances  strengths   all right
the normalizer                  0.92        0.98        0.96        0.92        0.86        0.96        0.83
  with the whole lists          0.93        0.98        0.96        0.92        0.86        0.96        0.83
  without the 3 doubtful labels 0.92        0.98        0.96        0.91        0.88        0.97        0.85
  without the 28 known names    0.89        0.98        0.96        0.91        0.86        0.96        0.83
simple rules                    0.85        0.76        0.88        0.66        0.79        0.39        0.38

Left empty                      normalizer  label
names of products: substances   70%         70%
names of products: strengths    34%         36%
names of products: form         42%         39%
raw materials: substances       0%          0%
raw materials: strengths        31%         29%

All the ingredients of the names, next to the ones that the CUM registers
  names                         200
  ingredients, precision        0.94 (0.88 to 0.97)
  ingredients, recall           0.43 (0.37 to 0.48)
  only the written, precision   0.92 (0.83 to 0.97)
  all of them and no more       0.56 (0.50 to 0.63)
  no ingredient                 0.39 (0.33 to 0.46)
  With the whole lists, which were made with these products too
  ingredients, precision        0.98 (0.95 to 0.99)
  ingredients, recall           0.80 (0.76 to 0.85)
  only the written, precision   0.92 (0.83 to 0.97)
  all of them and no more       0.88 (0.82 to 0.91)
  no ingredient                 0.10 (0.06 to 0.14)
```

`uv run colnorm evaluate` prints this, and a test fails if the text above is not what the code gives.
The number for each field is precision, recall or F1 with its interval of 95%.

With a release of the CUM, `uv run colnorm evaluate --release FOLDER` adds the two methods that copy the
CUM and the second measure. These are the ones of the release of 2026-12-16. The CI does not have
the release, so it does not check them:

```text
F1
                                substances  strengths   form        all right   substances  strengths   all right
same name in the CUM            0.40        0.16        0.15        0.16        0.00        0.00        0.00
most similar name               0.31        0.24        0.43        0.04        0.87        0.07        0.02

The names held out, next to the fields of the CUM
  names                         6918
  ingredients, precision        0.93 (0.92 to 0.93)
  ingredients, recall           0.47 (0.46 to 0.48)
  only the written, precision   0.95 (0.94 to 0.96)
  all of them and no more       0.60 (0.58 to 0.61)
  no ingredient                 0.35 (0.34 to 0.37)
  strength: same                  3151 (76%)
  strength: different             564 (14%)
  strength: other unit or volume  452 (11%)
  form: empty                     2691 (39%)
  form: same                      2312 (34%)
  form: says less                 1539 (22%)
  form: different                 251 (4%)
  form: says more                 83 (1%)
```

## What the numbers say

- **The rules are worth it for the strengths.** Copying the CUM or looking for the first number gets much
  less. In the raw materials, the substance is another story: the most similar text gets 0.87 and the
  rules 0.86, so there they add nothing yet.
- **A name seldom says its substance.** 61 of the 200 do. For the others only the brand is left, and a
  registration never seen often has a new one: 39% of the names get no ingredient, and the normalizer
  gives 43% of the ingredients that the CUM registers. What it does give is right 94% of the time.
- **The lists with the held-out rows would look much better there**: 80% of the ingredients. They were made
  with those same products, so that number only says that the list is read well.
- **"Everything right" counts the empty fields.** A name with only a brand and nothing else is right
  when the three fields are empty. That is what the text says, but it helps the number.
- **In the second measure, "different" does not mean wrong.** The CUM often registers the amount of the
  salt, of the whole vial or of the powder where the name has another one. In 110 like that from the
  registrations that are not held out, read quickly, one number was read wrong, and it was corrected
  before measuring.

## What went wrong

The errors were looked at after the measure: 17 names and 17 raw materials. They are not corrected
here.

| Names of products | How many |
| --- | --- |
| The form is not in the list, 5 of them "gotas" and one a kit. The normalizer cannot give it | 6 |
| A number of the name read as a strength: COVID-19, 131 I, a brand that ends in 3 | 3 |
| Alcohol antiséptico, another ingredient in the list, where the label says etanol | 2 |
| A substance only in held-out rows, a vaccine and an isotope | 3 |
| Another form, or a form said with one word | 2 |
| How many tablets it has, read as a strength | 1 |
| What the amount comes in is missing | 1 |
| The same substance spelled another way, that the count does not join | 1 |

| Raw materials | How many |
| --- | --- |
| The name before "equivalente a" where the label has the one after it, 3 of them vitamin E | 10 |
| An amount not found, or the one of the mixture instead of the salt | 5 |
| The same substance spelled another way, that the count does not join | 2 |
| Part of the name of an extract or of a dipeptide | 2 |

Some descriptions have two errors. In the three spelled another way, such as norfloxacino for norfloxacina, the
answer was right. They still count as wrong, because the way to count was fixed before.

**These 300 are not blind any more** for whoever corrects these errors. The next version needs other
descriptions, from the registrations held out that nobody has read, to have a number like this one.
