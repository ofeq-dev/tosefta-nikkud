# How words are pointed

Each base word is matched to a word in the pointed text (within the same halakhah), then handled
as follows:

| Case | Base ← Pointed | Output |
|---|---|---|
| Same letters | `ניסן` ← `נִיסָן` | `נִיסָן` |
| Extra vav in base | `כולן` ← `כֻּלָּן` | `כּוּלָּן` |
| Extra yod in base | `אילו` ← `אֵלּוּ` | `אֵילּוּ` |
| Doubled yod in base | `חייבין` ← `חַיָּבִין` | `חַיָּיבִין`: the first yod takes the marks |
| `ירושלם` without the second yod | `בירושלם` ← `בִּירוּשָׁלַיִם` | `בִּירוּשָׁלִַם`, as in Yehoshua 10:1 |
| Extra letter in pointed | `חדש` ← `חוֹדֶשׁ` | `חֹדֶשׁ` |
| Approved equivalence | `עקיבא` ← `עֲקִיבָה` | `עֲקִיבָא` |
| `של` written joined | `של משה` ← `שֶׁלְּמֹשֶׁה` | `שֶׁל מֹשֶׁה` |
| Abbreviation | `אמ'` (אָמַר / אָמְרוּ) | `אָמ'`: only the vowels shared by every expansion |
| One-letter abbreviation | `ר'`, `וה'` | `ר'`, `וַה'`: the prefix is pointed, the letter left bare |
| Acronym | `אע"פ` | bare |
| Deletion brackets | `(בימינו)` | bare |
| Missing from the pointed text here, pointed only one way elsewhere | `שעה` ← — | `שָׁעָה` + flagged `suggested` |
| Anything else | | bare + flagged |

**Notes (`<tn>`).** Lemmas copy the pointing of the words they gloss. A variant is pointed only
when it is a spelling variant of the lemma, or when the pointed text has that exact reading at
that spot. Sigla and comments are never pointed.

**Verse completions.** Where the base text has `וגו'` and the pointed text continues the verse,
the rest of the verse is inserted as `<vc>…</vc>` before the `וגו'`. The `וגו'` itself stays.

**Why so cautious.** The pointed text often follows a different manuscript, so its nikkud can
settle a reading that Lieberman's text leaves open. See
[ADR 0001](adr/0001-point-and-flag-ambiguity-policy.md).

## Shared tables (`data/`)

`abbreviations.tsv`: each abbreviation with its possible full forms, pointed and separated by `|`.
An optional third column gives the output verbatim; for example, it keeps `וגו'` bare.

```
abbreviation	expansions	pointed
אמ'	אָמַר|אָמְרוּ
וגו'	וְגוֹמֵר	וגו'
```

`equivalences.tsv`: pairs of spellings that count as the same word (`עקיבא` / `עקיבה`).

`fixed-words.tsv`: spellings with one fixed pointing (the forms of `ירושלם`), used when the pointed
text's spelling can't be carried over or it lacks the word.

## Open questions

- Doubled yod: the marks go on the first yod (`חַיָּיבִין`). Provisional until AlHaTorah confirms it.
- How `של` + article and the full-spelling conventions should be pointed is provisional.

## Code map

| Module | Role |
|---|---|
| `texts.py` | reads and validates the input |
| `align.py` | pairs halakhot and matches words |
| `transfer.py` | moves pointing onto the base letters |
| `pipeline.py` | runs everything and checks the output |
| `report.py` | works out what the review page shows |
| `page/` | the review page itself (HTML, CSS, JS, fonts) |
| `review.py` | serves the page and saves answers |
| `tables.py` | reads the TSV files |
