# tosefta-nikkud

Adds vowel points (nikkud) to Saul Lieberman's annotated edition of the Tosefta, following MS
Vienna, by transferring them from a separate pointed edition. The Lieberman text stays exactly as it
is: every letter, punctuation mark and apparatus note is unchanged. Anything the tool can't point
reliably is listed for a person to review.

Built for AlHaTorah.org. This repository is a working command-line version. How it will finally be
delivered (web app, CLI or something else) is still to be decided.

## Contents

- [Why this exists](#why-this-exists)
- [Quick start](#quick-start)
- [What goes in](#what-goes-in)
- [What comes out](#what-comes-out)
- [Reviewing a masekhet](#reviewing-a-masekhet)
- [How words are pointed](#how-words-are-pointed)
- [Shared tables](#shared-tables)
- [Rosh HaShanah: first results](#rosh-hashanah-first-results)
- [Limits and open questions](#limits-and-open-questions)
- [For developers](#for-developers)

## Why this exists

For each masekhet there are two texts:

| | **Base text** (`vienna-lieberman.txt`) | **Pointed text** (`menukad.txt`) |
|---|---|---|
| Source | Lieberman, following MS Vienna | A popular pointed edition |
| Nikkud | none | full |
| Apparatus notes | inline, as `<tn>…</tn>` | none |
| Accuracy to the manuscript | authoritative | lower: it often follows other witnesses |

The goal is the Base text, pointed. Copying the nikkud across isn't simple. The two texts differ in
about one word in five: abbreviations (`אומ'` vs `אוֹמֵר`), spelling (`כולן` vs `כֻּלָּן`), verse
quotations (`וגו'` vs the full verse) and real differences of reading.

The main risk is that the nikkud quietly decides a reading the manuscript leaves open, because the
Pointed text often follows another witness. The tool is built around that risk: it points what it
can justify and flags the rest. The reasoning is recorded in
[docs/adr/0001](docs/adr/0001-point-and-flag-ambiguity-policy.md).

## Quick start

You need Python 3.9 or later. Nothing else needs installing.

```sh
git clone <this repo> && cd tosefta-nikkud
python -m tosefta_nikkud texts/rosh-hashanah
```

```
rosh-hashanah: 2069/2219 words pointed, 242 flagged, 14 verse completions -> out/rosh-hashanah/
```

Open `out/rosh-hashanah/report.html` in a browser to review, and see `out/rosh-hashanah/pointed.txt`
for the result. You can give several masekhtot at once
(`python -m tosefta_nikkud texts/*`) and choose another output folder with `--out`.

## What goes in

One folder per masekhet in `texts/`:

```
texts/rosh-hashanah/
  vienna-lieberman.txt   Base text (required)
  menukad.txt            Pointed text (required)
  corrections.tsv        reviewers' decisions (optional, see below)
  halakhot.tsv           manual halakhah pairing (optional, see below)
```

Both texts use the same layout: a title line, then `פרק א` headings, each halakhah starting with its
number on a line of its own, `(א)`, `(ב)`, …. In the Base text, each apparatus note comes
immediately before the word it glosses:

```
ויש <tn><b>או' </b>| <big>ד</big> אומרים <big>א</big> אומ'.</tn>או', אף …
```

`<b>` holds the lemma, `<big>` a siglum, and the text after it the variant. `<small>` marks a
cross-reference or a repeated-lemma number, and `<br>` a line break. A file that doesn't fit this
layout (an unknown tag, a note with no lemma, a perek missing from one of the texts) stops the run
with an error naming the line. The tool never guesses at an unfamiliar format.

The halakhah numbering doesn't need to agree between the two texts. See
[Halakhah pairing](#halakhah-pairing).

## What comes out

### `pointed.txt`

The Base text with nikkud added and nothing else changed. Its tags, notes, punctuation, line breaks
and numbering are exactly as before:

```
וְיֵשׁ <tn><b>אוֹ' </b>| <big>ד</big> אוֹמְרִים <big>א</big> אוֹמ'.</tn>אוֹ', אַף …
```

The output may contain one new element, `<vc>`, a **verse completion**. Where the Base text cuts a
verse short with `וגו'`, the rest of the verse from the Pointed text is inserted, pointed, just
before the `וגו'` (and before any note on it). The `וגו'` itself is kept:

```
… שֶׁנֶּ' הַיּוֹצֵר יַחַד לִבָּם <vc>הַמֵּבִין אֶל כָּל מַעֲשֵׂיהֶם</vc> <tn>…</tn>וגו' …
```

Every run checks that removing all nikkud and every `<vc>…</vc> ` from the output gives back the
Base text exactly, and refuses to write the output otherwise. The output is in Unicode NFC (marks in
standard order), as is the Pointed text.

Words the tool leaves bare stay bare in the output. There are no markers in the text: all review
information is in the report.

### `report.html`

A self-contained page for the reviewer, with:

- **Summary:** words pointed, open flags, words left bare, corrections applied, and any
  problems with `corrections.tsv`.
- **Halakhah pairing:** which Base halakhot were matched with which Pointed halakhot, with
  anything unusual highlighted.
- **Flags:** every word that needs a look, in text order, grouped by halakhah. Each shows its
  location, the word in context as it now reads, the Base and Pointed words side by side, the
  reasons, the note on it if there is one, and a line ready to paste into `corrections.tsv`. You can
  filter by reason.
- **Full-spelling conversions:** words pointed by the spelling rules, for a quick look. These are
  not flagged.
- **Candidates for `data/`:** abbreviations and spelling pairs the tool met but doesn't know,
  for someone to approve into the shared tables.

## Reviewing a masekhet

1. Run the tool and open `report.html`.
2. For each flag, decide the word's pointing. If the pointing shown is right, you can leave it. To
   change it, press **copy** on the flag and paste the line into
   `texts/<masekhet>/corrections.tsv`:

   ```
   location	word	pointed
   א/יז/15	בילתי	בִּילְתִּי
   ב/ג/39	בשל	bare
   ```

   `location` is perek/halakhah/word number in the Base text, and `word` is the Base word as
   written (used to catch a line that no longer fits). Change the last column to the pointing you
   want, or `bare`. The pointed form must have exactly the word's letters, or the line is rejected.
3. Approve any candidates you agree with into `data/abbreviations.tsv` or `data/equivalences.tsv`.
   Those apply to every masekhet.
4. Run the tool again. Corrections are applied on every run, so they survive later changes. Corrected
   flags are hidden in the report unless you tick **show corrected**.

The flag reasons:

| Reason | Word is | Meaning |
|---|---|---|
| `no-counterpart` | bare | The Pointed text doesn't have this word. |
| `different-word` | bare | The Pointed text has another word here (e.g. `ותבור` / `מִכְוָר`). |
| `spelling-unresolved` | bare | Same word, but the spelling difference doesn't fit the rules (e.g. `חייבין` / `חַיָּבִין`). |
| `unknown-abbreviation` | bare | An abbreviation not yet in `data/abbreviations.tsv`. |
| `unpointed-source` | bare | The Pointed text has the word but doesn't point it. |
| `join` | bare | The Pointed text joins `של` to the next word in a way the tool can't split. |
| `homograph` | pointed | This spelling is pointed more than one way in the Pointed texts (e.g. `אֵלּוּ` / `אִלּוּ`). The report lists the readings seen. |
| `neighbour-differs` | pointed | A neighbouring word differs between the texts, which may change the reading. |
| `follows-variant` | pointed | Nearby, the Pointed text follows one of the note's variants rather than the Base text. |
| `article` | pointed | The Pointed text reads `של` with a hidden article (`שֶׁלַּתּוֹרָה`). The Base text's separate `של תורה` is pointed without it. |
| `abbreviation-mismatch` | pointed | The Pointed text's word is not one of the abbreviation's expansions. |

Once a masekhet has been fully reviewed, store its output as `tests/golden/<masekhet>.txt`. A later
code change that alters a reviewed masekhet then fails the tests.

### Halakhah pairing

Before matching words, the tool pairs each perek's halakhot by content (shared words), not by
number. It therefore copes with a halakhah split in two, two merged into one, or a halakhah found
in only one text. Words are only ever matched within a pair. To override the automatic pairing
for a perek, list its full pairing in `texts/<masekhet>/halakhot.tsv`, using `-` for "none":

```
perek	base	pointed
ב	טז	טז
ב	יז	יז,יח
ב	יח	-
```

The output always keeps the Base text's numbering.

## How words are pointed

Each word of the running text is matched to a word of the Pointed text, then:

| Case | Example (Base ← Pointed) | Result |
|---|---|---|
| Same letters | `ניסן` ← `נִיסָן` | `נִיסָן` |
| Base has an extra vav (full spelling) | `כולן` ← `כֻּלָּן`, `לבוא` ← `לָבֹא` | `כּוּלָּן`, `לָבוֹא` |
| Base has an extra yod | `אילו` ← `אֵלּוּ` | `אֵילּוּ` (yod bare) |
| Pointed has the extra letter | `חדש` ← `חוֹדֶשׁ` | `חֹדֶשׁ` |
| Approved equivalence | `עקיבא` ← `עֲקִיבָה` | `עֲקִיבָא` |
| `של` written joined | `של משה` ← `שֶׁלְּמֹשֶׁה` | `שֶׁל מֹשֶׁה` |
| Abbreviation in the table | `אמ'` (אָמַר or אָמְרוּ) | `אָמ'`: only the vowels all its full forms share |
| Single-letter abbreviation | `ר'`, `ה'` | bare. A prefix is pointed: `וְר'`, `וַה'` |
| Acronym | `אע"פ`, `רשב"ג` | bare |
| Inside Lieberman's deletion brackets | `(בימינו)` | bare, not flagged |
| Anything else | | bare and flagged |

Inside the notes:

- **Lemmas** get exactly the pointing of the words they gloss.
- **Variants** that differ from the lemma only in spelling get the lemma's pointing, adjusted
  by the same rules.
- **Variants that are a different reading** are pointed only where the Pointed text has that
  reading at that place (e.g. `<big>ד</big> אוֹמְרִים`). Otherwise they stay bare.
- **Abbreviated variants** are pointed only from the table.
- **Sigla, `ח'` and Lieberman's comments** are never pointed.

The title, headings, halakhah numbers and `<small>` cross-references are never pointed.

## Shared tables

`data/abbreviations.tsv`: one line per abbreviation, with the pointed full words it can stand for,
separated by `|`. The tool keeps on each letter only the marks every full word gives it. A third
column, if filled in, is used verbatim instead (for example, to keep `וגו'` bare).

```
abbreviation	expansions	pointed
אמ'	אָמַר|אָמְרוּ
וגו'	וְגוֹמֵר	וגו'
```

`data/equivalences.tsv`: pairs of spellings treated as the same word (`עקיבא` / `עקיבה`). Add
entries only once they've been checked.

## Rosh HaShanah: first results

The sample masekhet, before any review:

- 2,219 words in the running text, 795 apparatus notes.
- 2,069 words pointed (93%). 150 are left bare: 71 flagged, and 79 bare by design (`ר'`,
  acronyms, `וגו'`, deletion brackets).
- 242 words flagged: 171 of them pointed but to be checked, and 71 bare. The most common
  reasons are homographs (114), a neighbouring word that differs (35) and places where the
  Pointed text follows a variant (27).
- All 36 halakhot pair one-to-one, except that the Pointed text's closing `(סיום)` joins ב/יח.
- 14 verse completions.

## Limits and open questions

- **Consonantal double yod** (`חייבין`, `קיימין`, `עניין`, `שמיי`) is not pointed yet, because the
  right convention needs a decision. These words are flagged as `spelling-unresolved`; once the
  convention is settled, it becomes one more rule.
- **`של` + article** (`שֶׁלַּתּוֹרָה`) and the **full-spelling convention** (`כּוּלָּן`, bare
  yod) are decisions marked "for now". Each is one isolated rule, and every case is visible in the
  report.
- **The divine name:** `ה'` is left bare and counts as matching `יי`. Other forms (`השם`, `אלקים`)
  are flagged where they differ.
- **Only Rosh HaShanah has been seen so far.** Other masekhtot may use formats the tool rejects.
  That is deliberate, so it fails loudly instead of producing a wrong result. Expect small
  changes to the parser as more texts arrive.
- **The final delivery form** (web app, CLI, batch process) is still open. The core logic is a
  library (`tosefta_nikkud.pipeline.run`) that a different front end can call.

## For developers

```sh
python -m unittest        # rule tests, a small synthetic masekhet, a full Rosh HaShanah run
```

| Module | Does |
|---|---|
| `texts.py` | Reads and validates both texts. |
| `align.py` | Halakhah pairing, and word matching (Needleman–Wunsch with spelling-aware scores). |
| `transfer.py` | Moves pointing onto other letters: full spelling, equivalences, splitting `של`. |
| `pipeline.py` | One run: pairing, pointing, flags, notes, corrections, verse completions, output checks. |
| `report.py` | The HTML report. |
| `tables.py` | The TSV files. |

Terms (Base text, Pointed text, lemma, variant, flag, …) are defined in [GLOSSARY.md](GLOSSARY.md).
