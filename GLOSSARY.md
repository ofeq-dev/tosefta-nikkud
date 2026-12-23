# Tosefta nikkud transfer

Adding the vowel points of a less precise pointed Tosefta text to Lieberman's annotated, unpointed text of MS Vienna, without changing that text.

## Texts

**Base text**:
Lieberman's edition of a masekhet following MS Vienna, with **Apparatus notes** inline and no nikkud; its letters, punctuation and notes are authoritative.
_Avoid_: Vienna, Lieberman text, source text

**Pointed text**:
A pointed (menukad) edition of the same masekhet, less faithful to the manuscript and without notes; used only as a source of nikkud.
_Avoid_: Menukad, nikkud text, secondary text

## Structure

**Masekhet**:
One tractate of the Tosefta, the unit for which a **Base text** and a **Pointed text** are paired.
_Avoid_: Tractate, file

**Perek**:
A chapter of a **Masekhet**, headed `פרק X`.
_Avoid_: Chapter

**Halakhah**:
A numbered paragraph within a **Perek**, headed `(X)` on its own line.
_Avoid_: Paragraph, section, mishnah

## Apparatus

**Apparatus note**:
A textual note in the **Base text** (`<tn>…</tn>`) placed immediately before the word or words it glosses, giving a **Lemma** and its **Variants**.
_Avoid_: Footnote, tn, annotation

**Lemma**:
The words of the **Base text** that an **Apparatus note** comments on, repeated in bold at the note's start.
_Avoid_: Headword, keyword

**Variant**:
A reading of the **Lemma** found in another witness, introduced by its **Siglum**.
_Avoid_: Alternative, reading

**Siglum**:
The letter naming a manuscript or print witness in an **Apparatus note** (e.g. `ד`, `א`, `ל`).
_Avoid_: Witness code, source letter

**Verse completion**:
The rest of a verse that the **Base text** cuts short with `וגו'`, taken pointed from the **Pointed text** and inserted, marked as an addition, before the kept `וגו'`.
_Avoid_: Verse expansion, filled-in verse

## Spelling

**Abbreviation**:
A word in the **Base text** cut short and marked with a geresh (`אומ'`, `ר'`), standing for one full word in the **Pointed text**.
_Avoid_: Short form, contraction

**Acronym**:
Several words written as initials with gershayim (`אע"פ`, `רשב"ג`); distinct from an **Abbreviation**, which stands for a single word.
_Avoid_: Rashei teivot, initialism

**Full spelling**:
Spelling a vowel with an extra vav or yod (כולן, אילו), as the **Base text** usually does where the **Pointed text** is defective (כֻּלָּן, אֵלּוּ).
_Avoid_: Plene, ktiv male (in code and docs, pick one: Full spelling)

## Review

**Flag**:
A record, with its reason, that a word of the **Base text** needs a reviewer: either it was left bare, or its pointing may settle a reading the text leaves open. Kept in the **Review report**, never in the output text.
_Avoid_: Warning, marker, error

**Review report**:
The per-**Masekhet** list of **Flags** that a person works through after a run.
_Avoid_: Log, diff, error list

**Correction**:
A reviewer's decision on one **Flag**: the pointing to use for a word of the **Base text**, or that it stays bare; kept per **Masekhet** and reapplied on every run.
_Avoid_: Override, fix, patch

**Halakhah pairing**:
The match between the **Halakhot** of the **Base text** and those of the **Pointed text** within a **Perek**, made by content and allowing splits, merges and halakhot found on one side only.
_Avoid_: Halakhah alignment, numbering map
