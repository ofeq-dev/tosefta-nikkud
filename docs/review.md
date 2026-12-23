# Reviewing a masekhet

## The report

`out/<masekhet>/report.html` has four parts:

- **Summary**: counts, plus any problems with `corrections.tsv`.
- **Halakhah pairing**: which halakhot were matched. Unusual pairings are highlighted.
- **Flags**: every word that needs a look, in text order. You can filter them by reason.
- **Candidates**: abbreviations and spellings the tool doesn't know yet, to add to `data/`.

## Flag reasons

🔴 means the word was **left bare**; 🟡 means it was **pointed, but check it**.

| | Reason | Meaning |
|---|---|---|
| 🔴 | `no-counterpart` | The word is missing from the pointed text. |
| 🔴 | `different-word` | The pointed text has another word here. |
| 🔴 | `spelling-unresolved` | Same word, but the spelling difference isn't covered by the rules (e.g. `חייבין`). |
| 🔴 | `unknown-abbreviation` | The abbreviation isn't in `data/abbreviations.tsv` yet. |
| 🔴 | `unpointed-source` | The pointed text doesn't point this word. |
| 🔴 | `join` | `של` is joined to the next word in a way that can't be split. |
| 🟡 | `homograph` | The spelling has more than one possible reading (e.g. `אֵלּוּ` / `אִלּוּ`). |
| 🟡 | `neighbour-differs` | A neighbouring word differs between the two texts. |
| 🟡 | `follows-variant` | Nearby, the pointed text follows a variant from the note. |
| 🟡 | `article` | The pointed text reads `שֶׁלַּ…` with an article; the word was pointed without it. |
| 🟡 | `abbreviation-mismatch` | The pointed text's word isn't one of the abbreviation's expansions. |

## corrections.tsv

```
location	word	pointed
א/יז/15	בילתי	בִּילְתִּי
ב/ג/39	בשל	bare
```

- `location`: perek/halakhah/word number, as shown in the report.
- `word`: the word as written in the base text. If it no longer matches, the line is skipped and reported.
- `pointed`: the pointing to use, or `bare`. It must contain the same letters as `word`.

## halakhot.tsv (rarely needed)

Halakhot are paired by content, so splits and merges are handled automatically. To override the
pairing for a perek, list all of that perek's halakhot in order, using `-` for none:

```
perek	base	pointed
ב	יז	יז,יח
ב	יח	-
```

## Once reviewed

Copy `out/<masekhet>/pointed.txt` to `tests/golden/<masekhet>.txt`. After that, any code change that
alters the reviewed text fails the tests.
