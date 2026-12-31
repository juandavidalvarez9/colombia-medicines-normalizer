# How the normalizer is measured

This page was written on 2026-12-30, before the first rule of the normalizer, so that the way to
count does not depend on the result. Two sets of 300 labels have measured it:

- **[The second 300](#the-second-300)** measure this version. How was written before changing the rules,
  and [the result](#the-result) and what follows were added after measuring.
- **[The first 300](#the-first-300)** measured the version before. Their errors were read to correct the
  rules, so they are not blind any more, and their numbers stay here as they were.

All of these descriptions come from the CUM. [Another page](external-validation.md) measures it with two lists of
INVIMA that are not the CUM, and says how much of what is sold it covers.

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

3 labels of the first set and 8 of the second say that the text can be read in another way. They stay in
the measure as they are, and the same measure without them is given next to it.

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

## The names held out, next to the CUM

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

## The second 300

This section was written on 2026-12-30, before the first change to the rules of this version.

### Its descriptions

Another 300, 200 names and 100 raw materials, drawn in the same way from the registrations held
out, with another word for the order. None is one of the first 300, has the same text as one, or was
read while building the lists or preparing this version. They were drawn, and their SHA-256 written
down, before any rule was changed.

- **Who writes the rules does not open them**, nor their labels, until the rules are frozen. The code
  prints only counts.
- **The labels** are made like the first ones: two readings in separate sessions, with version 0.5 of
  the [guide](labelling-guide.md) and nothing of the rules or of what the normalizer answers; then
  the CUM, by another session; then a review with mistakes put there on purpose. They are sealed
  before measuring. The guide does not change: what it does not settle is a doubt.
- **They come from a language model**, the same that writes the rules, and no person reviews them one by
  one.

The first 300 are now used to find errors, together with the registrations that are not held out.

### What changes in the count

Only one thing, because in the first measure three right answers counted as wrong: two names of a
substance are also the same when they have the same words but for "de", their order and the last
vowel of each one, as in norfloxacino and norfloxacina, or fosfato de calcio dibásico and fosfato
dibásico de calcio. It is not used when that leads to more than one ingredient of the list.

Added when the list of forms got "Gotas", before measuring: the guide of the labels says that the
list has no such form, so a label writes the words of the text. Words that are the name of a form of
the list count as that form.

### The goals

For the names of products, with the value of the measure and not with the end of its interval:

- **Precision** of 0.95 or more in the strengths, 0.95 in the form and 0.90 in the substances, with the
  lists without what only the registrations held out have.
- **Coverage**: 90% of the names or more get an ingredient, written or through the brand, with the whole
  lists. With brands that are not in the lists the number is given next to it and has no goal,
  because no rule can know a brand that it has never seen.

A goal that is not reached is published as not reached. The raw materials have no goal.

### What it is compared with

- **The version before**, on the same 300 and counted in the same way. Its number on the first 300 is not
  compared directly, because they are other descriptions.
- The simple rules and the two methods that copy the CUM, as before.

### The order

1. The descriptions and this section.
2. The rules, with the first 300 and the registrations that are not held out. Meanwhile, other sessions
   label.
3. The rules, the lists and the count are frozen, and the SHA-256 of their files is written down.
4. One measure, published whatever it says. No rule changes after it.

## The result

Measured on 2026-12-30, once. Two rules have changed since: [the one of "/1U"](external-validation.md#the-correction-of-1u),
which is in no text of the CUM, and [the one of the mixtures](#whose-is-each-amount-in-a-mixture). This version gives the
same numbers.

**Three of the four goals are reached, and the one of the strengths is not**: 0.932, and the goal is 0.95.

```text
                                given label right  precision           recall              F1
names of products (200)
  substances                       82    89    81  0.99 (0.93 to 1.00) 0.91 (0.83 to 0.95) 0.95 (0.90 to 0.98)
  strengths                       133   132   124  0.93 (0.88 to 0.96) 0.94 (0.88 to 0.97) 0.94 (0.88 to 0.98)
  form                            134   135   130  0.97 (0.93 to 0.99) 0.96 (0.92 to 0.98) 0.97 (0.94 to 0.99)
  everything right                            185  0.93 (0.88 to 0.95)
raw materials (100)
  substances                       99   102    91  0.92 (0.85 to 0.96) 0.89 (0.82 to 0.94) 0.91 (0.85 to 0.97)
  strengths                        89    96    87  0.98 (0.92 to 0.99) 0.91 (0.83 to 0.95) 0.94 (0.88 to 0.98)
  everything right                             87  0.87 (0.79 to 0.92)

The goals for the names of products     goal  value
  substances, precision                 0.90  0.988  reached
  strengths, precision                  0.95  0.932  not reached
  form, precision                       0.95  0.970  reached
  with an ingredient, whole lists       0.90  0.910  reached

F1                              names of products                               raw materials
                                substances  strengths   form        all right   substances  strengths   all right
the normalizer                  0.95        0.94        0.97        0.93        0.91        0.94        0.87
  with the whole lists          0.97        0.96        0.97        0.94        0.91        0.94        0.87
  without the 8 doubtful labels 0.95        0.94        0.97        0.93        0.92        0.95        0.88
  without the 25 known names    0.94        0.93        0.96        0.91        0.91        0.94        0.87
simple rules                    0.86        0.78        0.89        0.72        0.82        0.51        0.42

Left empty                      normalizer  label
names of products: substances   62%         61%
names of products: strengths    38%         38%
names of products: form         33%         32%
raw materials: substances       1%          0%
raw materials: strengths        21%         18%

All the ingredients of the names, next to the ones that the CUM registers
  names                         200
  ingredients, precision        0.93 (0.87 to 0.96)
  ingredients, recall           0.56 (0.50 to 0.62)
  only the written, precision   1.00 (0.96 to 1.00)
  all of them and no more       0.63 (0.56 to 0.69)
  no ingredient                 0.31 (0.25 to 0.38)
  With the whole lists, which were made with these products too
  ingredients, precision        1.00 (0.98 to 1.00)
  ingredients, recall           0.88 (0.83 to 0.91)
  only the written, precision   1.00 (0.96 to 1.00)
  all of them and no more       0.90 (0.85 to 0.93)
  no ingredient                 0.09 (0.06 to 0.14)
```

`uv run colnorm evaluate` prints this, and a test fails if the text above is not what the code gives.
The number for each field is precision, recall or F1 with its interval of 95%.

### Next to the version before

The version before read the same 300, and was counted in the same way:

| | The version before | This one |
| --- | --- | --- |
| Substances of the names, precision | 0.988 | 0.988 |
| Strengths of the names, precision | 0.939 | 0.932 |
| Form of the names, precision | 0.969 | 0.970 |
| Names with an ingredient, whole lists | 0.905 | 0.910 |
| Names with everything right | 181 of 200 | 185 of 200 |
| Raw materials with everything right | 87 of 100 | 87 of 100 |

**The corrections add little on texts that nobody had read.** On the first 300, which they come from, the
same count goes from 186 to 195 names and from 84 to 95 raw materials. On these ones, 4 more names are
right, three for their form and one for a misspelled substance, and no raw material. So most of what was
corrected were cases of those texts, and not mistakes that repeat.

The strengths have one wrong amount more: in a name with a second substance that the medicine is mixed
in, this version gives the 0.9 % of that one, without saying whose it is.

### With the release

With a release of the CUM, `uv run colnorm evaluate --release FOLDER` adds the two methods that copy the
CUM and the names held out. These are the ones of the release of 2026-12-16. The CI does not have
the release, so it does not check them:

```text
F1
                                substances  strengths   form        all right   substances  strengths   all right
same name in the CUM            0.28        0.15        0.11        0.12        0.00        0.00        0.00
most similar name               0.46        0.23        0.43        0.06        0.86        0.08        0.04

The names held out, next to the fields of the CUM
  names                         6718
  ingredients, precision        0.93 (0.92 to 0.93)
  ingredients, recall           0.48 (0.47 to 0.49)
  only the written, precision   0.95 (0.94 to 0.96)
  all of them and no more       0.60 (0.59 to 0.61)
  no ingredient                 0.35 (0.34 to 0.36)
  strength: same                  3074 (76%)
  strength: different             546 (13%)
  strength: other unit or volume  430 (11%)
  form: empty                     2547 (38%)
  form: same                      2245 (34%)
  form: says less                 1562 (23%)
  form: different                 229 (3%)
  form: says more                 95 (1%)
```

### What is not as clean as it should be

- The labels and the rules come from the same language model, as the
  [data card](data-card.md#how-they-were-labelled) says. A mistake that it makes in both is not seen
  here.
- The sessions that labelled had some notes of this project in view, with its goals and the numbers of
  the first measure. None has an answer, and they were told not to use them.
- The session that wrote the rules had the digits of two labels put back, N123 and C079, before the rules
  were frozen, so those two are not blind for it. No rule comes from them.
- While preparing this version, a search showed 56 texts of registrations held out. They were written
  down before drawing, so none of them is in the 300.

The SHA-256 of the main files, written down before measuring. `strengths.py` is another one since the correction of "/1U", and
`normalizer.py` since the one of the mixtures:

```text
3ef0cc60dc2a07641928bcdf105eb251cd8aa044552834a6b4dc6bea9eeca162  normalizer.py
52879c6c6c60887497e1e95817642be331703d94c09e28e1ce9caac77ac7eace  strengths.py
972cfe73cd26f47eb9a51532d265232dec03ec3b22506113224365b26a9f81ae  form_rules.py
61cff015b5c01bf90832db119bee914dd822fa74ecb06ee0b1a3bc50a6491b10  ingredient_rules.py
41d9a889ec65bcc79183b4abe9ca4dac40cd87c00d44ec281bcb342d6c5dfffc  brand_rules.py
9cc6ba81564db46b1db5030d66d12923b4347e66a809f5fc811740263964cadb  evaluation.py
9db0f179227683f5f4122282187d8655e9f9bd5c49c08669027ea2163213356a  data/ingredients/ingredients.csv
d8916061b8ee90b649359f170c622e8d807a8f1348d25ae0ea51cf3d79efd47b  data/ingredients/ingredient_variants.csv
8b2f83f774c24a4b69eb1d4ab2ec016b17d2ac74c467064d8737dfc8672bce9f  data/brands/brands.csv
01f10a4ed3093f96c5ea2b397ed1097e2b7a5ba46b015a728a5355f44d28e5a7  data/forms/dosage_forms.csv
```

## What the numbers say

- **When the name says the substance, it is almost always read well**: 81 of the 82 that it gives are
  right. It misses 8 of 89.
- **The number is seldom the problem in the strengths.** Of the 9 wrong ones, 4 have the right amount
  but not its substance, which was not recognized, 3 take what the pack holds for what the amount comes
  in, and 2 are a number read wrong.
- **A new brand is still a wall.** With brands that are not in the lists,
  31% of the names get no ingredient, and what it gives is right 93% of the time. With the whole lists,
  which have these products too, 9% get none.
- **In the raw materials, copying is as good for the substance and useless for the rest.** The most
  similar text of the CUM gets 0.86 in the substance and the rules 0.91, and 0.08 against 0.94 in the
  strengths.
- **"Everything right" counts the empty fields.** A name with only a brand and nothing else is right
  when the three fields are empty. That is what the text says, but it helps the number.
- **Next to the CUM, "different" does not mean wrong.** It often registers the amount of the salt, of the
  whole vial or of the powder where the name has another one.

## What went wrong

The errors were looked at after the measure: 15 names and 13 raw materials. They are not corrected
here.

| Names of products | How many |
| --- | --- |
| A substance that is misspelled or not in the lists used, so its amount has no owner | 3 |
| A plant, an alcohol and a vaccine that the list names in another way or not at all | 3 |
| The form is glued to another word or misspelled | 3 |
| "POR 10 ML" read as what the amount comes in, or a number that is not a strength | 3 |
| The form can be said in two ways | 2 |
| The solution that the medicine is mixed in is an ingredient too | 1 |

| Raw materials | How many |
| --- | --- |
| Words that are not of the name stay in it, or a part of it is missing | 4 |
| An amount without its unit | 3 |
| The same substance under another name, that the count does not join | 3 |
| Two substances in one text | 2 |
| An amount in % after "equivalente a" | 1 |

## What was changed

The rules changed with the first 300 and the registrations that are not held out:

- **Forms**: drops and kits are in the list or read from the text, an irrigation is a solution, and what
  goes into a vein is injected.
- **Names**: a word one letter away from a single name of the list is that name, also when it is in English,
  if it is long and has no sign of a brand. A brand is found when the form is glued to it.
- **Strengths**: the 19 of COVID-19 and the 131 of an isotope are not amounts. "5 MG (5 MG/ML)" is one.
- **Raw materials**: when the two sides of "equivalente a" have different names, it gives the one after,
  as the guide does, unless it is only a part of the other or says less. The list of ingredients keeps
  the name that each text declares.
- **Lists**: alcohol antiséptico is etanol, and two texts lead to tretinoína and to an aluminium acetate.

One idea was tried and left out: guessing the ingredient of a brand with several compositions by its
strength and its form. In a part of the registrations that are not held out it was right 35 times and
wrong 43. Those brands stay without an ingredient, with the reason.

**These 300 are not blind any more either** for whoever corrects these errors. The next version needs
other descriptions, from the registrations held out that nobody has read.

## Whose is each amount in a mixture

This section, up to [its result](#whose-is-each-amount-in-a-mixture-result), was written on 2026-12-31 before
changing any rule.

In "SUBSTANCE-X 1 MG + SULFADIAZINA DE PLATA 1 G", when the lists do not have the first substance, the
normalizer gives its 1 mg to the silver sulfadiazine. **It is a wrong datum, and not an empty one**, so nobody notices.
A search among the registrations that are not held out shows how it happens:

- **Only the names that it knows are counted.** With one known name, the first amount is its own even when it is
  written before the name. With fewer names than amounts, the first amount goes to the last name before it.
- **It also happens when every substance is known.** In "AMPICILINA + SULBACTAM 3 G" the 3 g are of the two together, and
  it gives them to sulbactam. In "ROXICAINA 2% CON EPINEFRINA" it gives the 2% of the brand to the epinephrine.

What changes: a substance that the lists do not have takes its place too, and an amount that can be of more than one
substance stays without an owner, with the reason `not_paired`. The amount itself is still given.

### How it is measured

- **The names of mixtures of the registrations held out**: the ones with a number, whose product has two
  ingredients or more in the CUM. The ones of the two sets of 300, and the ones that are written the same in a registration that is not
  held out, are left out. That leaves 422, which who changes the rule has not opened: they were only counted.
- **Each one is read in three ways**: with the whole lists; without what only the registrations held out have; and with the whole lists
  but for one of its substances, once for each substance that the text names. The third way makes the mistake happen on
  purpose, because the CUM has few substances that the lists do not have.
- **The judge is the CUM**, which registers the amount of each ingredient. An amount with its owner is *right* when it is the one of that
  ingredient, also in another unit or by another volume; *crossed* when it is not, but is the one of another ingredient of the product;
  and *different* when it is of none, which often is the salt, the whole vial or the total of the mixture.
- **25 mixtures of INVIMA**, of the [228 texts](external-validation.md#the-correction-of-1u) taken out of its list. They were read once, by the
  code, and their mistakes have not been looked at. Two sessions of a language model had written the amounts of each one next to the
  substance as the text names it, and that is the judge here.
- **What is lost is counted too**: the amounts that were right and now have no owner. The same, before and after, in the two sets of 300, in all
  the texts of the CUM and in the two lists of INVIMA, which are not blind.
- The rule and the code that counts are sealed with their SHA-256, and it is measured once. No goal was set.

### Whose is each amount in a mixture, result

Measured on 2026-12-31, once.

**When the lists do not have one of the substances, the readings that give an amount to the wrong one go from 57 to 2, of
207.** Of the amounts with an owner, the ones that are right go from 54% to 79%. With the whole lists, where the substances are
almost always known, little changes.

| The 422 names of mixtures held out | Before | After |
| --- | --- | --- |
| **Without one of their substances**, 207 readings | | |
| Readings with a crossed amount | 57 (28%) | 2 (1%) |
| Amounts with an owner that are right | 138 of 256 | 187 of 238 |
| **With the whole lists**, 367 readings | | |
| Readings with a crossed amount | 1 | 1 |
| Amounts with an owner that are right | 170 of 224 | 169 of 213 |
| **Without what only they have**, 313 readings | | |
| Readings with a crossed amount | 2 | 2 |
| Amounts with an owner that are right | 176 of 234 | 175 of 223 |

`uv run colnorm mixtures --release FOLDER` gives the numbers after, with the release of 2026-12-16. The CI does not have the
release, so it does not check them:

```text
The names of 422 mixtures held out
with the whole lists, 367 readings that name something
  amounts with an owner                     213
  right                                     169  0.79 (0.73 to 0.84)
  crossed: it is of another one               1  0.00 (0.00 to 0.03)
  different: it is of none                   30  0.14 (0.10 to 0.19)
  of a substance not registered              13  0.06 (0.04 to 0.10)
  readings with a crossed amount              1  0.00 (0.00 to 0.02)
without what only they have, 313 readings that name something
  amounts with an owner                     223
  right                                     175  0.78 (0.73 to 0.83)
  crossed: it is of another one               2  0.01 (0.00 to 0.03)
  different: it is of none                   32  0.14 (0.10 to 0.20)
  of a substance not registered              14  0.06 (0.04 to 0.10)
  readings with a crossed amount              2  0.01 (0.00 to 0.02)
without one of their substances, 207 readings that name something
  amounts with an owner                     238
  right                                     187  0.79 (0.73 to 0.83)
  crossed: it is of another one               2  0.01 (0.00 to 0.03)
  different: it is of none                   26  0.11 (0.08 to 0.16)
  of a substance not registered              23  0.10 (0.07 to 0.14)
  readings with a crossed amount              2  0.01 (0.00 to 0.03)
```

- **What is lost is little.** In these names, one right amount has no owner now: "LOPIMUNE ® + RITONAVIR 10 MG", where a brand
  takes the place of a substance. In the 35,120 names of products of the CUM, held out or not, 109 give another answer: 12 right
  amounts are lost, 11 of them without an owner and one changed for another one, and 7 are gained. 84 that were crossed, of no ingredient or of one that the product does not register have
  no owner now.
- **The 25 mixtures of INVIMA do not change**: 45 of the 48 amounts with an owner are right before and after, and one is still
  crossed. In them the normalizer already knew the substances, so they say nothing of the correction.
- **In the list of medicines without a prescription**, already read, the amounts given to a substance that is not theirs go from 94
  to 28, and the precision of the strengths from 0.81 to 0.84. The rows with everything right are the same, 746 of 892. The
  ones that are left are mostly a substance read as another one, and not an amount that is crossed. In the vital medicines the
  numbers are the same.
- **It does not bring the goal of the strengths closer.** The two sets of 300 give the same numbers, 0.932 for the names of the
  second one, because their mixtures were already read well.
- **By the name alone**, the units sold that have the three data are the same 34.8%, and the CUM go from 37.1% to 37.0%.

What still goes wrong:

- A name without any sign between the substances can cross them, as in "UNKNOWN 2% EPINEFRINA": nothing says whether the first
  word is a brand or a substance.
- When what the medicine is mixed in is written between the substance and its amount, as in "CLORURO DE POTASIO EN DEXTROSA AL 5% Y
  CLORURO DE SODIO 0.9% 20 MEQ/L".
- A company in the place of a substance, as in "(HIDROCORTIZONA / ITALMEX) 1%", leaves the amount without an owner.

What is not as clean as it should be:

- Hiding a substance is not the same as meeting a new one: the rest of the text is still of the CUM, whose names the rules know well.
- The judge does not read the name. In 14% of the amounts with an owner the CUM has another number, and nobody has looked at which
  ones are a mistake of the normalizer.
- The code that counts was tried before with the names that are not held out, to see that it worked.

The SHA-256, written down before measuring:

```text
919cfbea79ec7b516b87d9e7aed56c7df92c6ed21733812e242f6bb25e5b9cb5  pairing.py
708839cc6afd35105ee1f9dbc02a2670ea0df0776d90b2a3269c7a5b95b7afeb  normalizer.py
606a3a49aa9a94d65a056c8a305961ec5a81ab8984f068e9bfa1f6174b2ad340  mixtures.py
```

## The first 300

They measured the version before, on 2026-12-30, once. This is what was published then, counted as it
was then: without [what changed in the count](#what-changes-in-the-count) and without goals. The SHA-256 of
those rules, written down before measuring:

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

`uv run colnorm evaluate --set first` measures this version with them. It gives more, 195 names and 95 raw
materials with everything right, but its rules were corrected with these texts, so that number says
nothing of new ones.

With the release of 2026-12-16:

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

### What those numbers said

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
- **Next to the CUM, "different" does not mean wrong.** The CUM often registers the amount of the
  salt, of the whole vial or of the powder where the name has another one. In 110 like that from the
  registrations that are not held out, read quickly, one number was read wrong, and it was corrected
  before measuring.

### What went wrong then

The errors were looked at after the measure: 17 names and 17 raw materials. With this version, 10
of the 34 are still wrong.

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
