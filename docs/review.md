# Reviewing a masekhet

## Two ways to open it

| | Command | Answers |
|---|---|---|
| On your own computer | `python -m tosefta_nikkud texts/<masekhet> --review` | saved into `corrections.tsv` as you go; the pointed text is updated when you open it or press Ctrl+C |
| Sent to someone else | send them `out/<masekhet>/report.html` | kept in their browser; **Download answers** gives a `corrections.tsv` to put in `texts/<masekhet>/` before the next run |

`--site <folder>` writes the same pages as a website; `.github/workflows/site.yml` publishes it with
GitHub Pages on every push to `main`. Visitors' answers stay in their own browser until they download them.

The downloaded file includes the corrections that were there when the page was made.

## The page

- **Text**: the pointed edition, Lieberman, and Lieberman with nikkud, in short lines that hold the same words in all three. **Next** goes to the next open place; neighbouring words that differ for the same reason are one place. Any word in the third text can be clicked and changed.
- **Groups**: every place to review and every word a rule settled, by kind, with repeated patterns together. A large group under "To review" is a candidate for a new rule or a line in `data/`.

A halakhah whose number is red was matched to one it has little in common with; see `halakhot.tsv` below.

The letters of the text can't be changed anywhere on the page.

## Flag reasons

Used inside the tool; the review page groups them.

🔴 means the word was **left bare**; 🟡 means it was **pointed, but check it**.

| | Reason | Meaning |
|---|---|---|
| 🔴 | `no-counterpart` | The word is missing from the pointed text. |
| 🔴 | `different-word` | The pointed text has another word here. |
| 🔴 | `spelling-unresolved` | Same word, but the spelling difference isn't covered by the rules (e.g. `ליקצר` / `לְקַצֵּר`). |
| 🔴 | `unknown-abbreviation` | The abbreviation isn't in `data/abbreviations.tsv` yet. |
| 🔴 | `unpointed-source` | The pointed text doesn't point this word. |
| 🔴 | `join` | `של` is joined to the next word in a way that can't be split. |
| 🟡 | `homograph` | The spelling has more than one possible reading (e.g. `אֵלּוּ` / `אִלּוּ`), and something else at the spot is in doubt. |
| 🟡 | `suggested` | The pointed text lacks the word here; it is pointed the one way that text points it elsewhere. |
| 🟡 | `neighbour-differs` | A neighbouring word differs between the two texts. |
| 🟡 | `follows-variant` | Nearby, the pointed text follows a variant from the note. |
| 🟡 | `article` | The pointed text reads `שֶׁלַּ…` with an article; the word was pointed without it. |
| 🟡 | `abbreviation-mismatch` | The pointed text's word isn't one of the abbreviation's expansions. |

The closing `סליק פירקא…` line is left bare and not flagged.

## corrections.tsv

The review page writes this file for you; it can also be edited by hand.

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
