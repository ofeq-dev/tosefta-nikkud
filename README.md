<p align="center"><img src="docs/icon.svg" width="96" alt=""></p>

<h1 align="center">tosefta-nikkud</h1>

Adds nikkud to Lieberman's Tosefta (MS Vienna) by taking it from a separate pointed edition. The
Lieberman text, notes included, is never changed. Anything uncertain is flagged for review.

```
in:   ויש <tn>…</tn>או', אף לשכר בתים. כיצד למלכים, מת באדר
out:  וְיֵשׁ <tn>…</tn>אוֹ', אַף לִשְׂכַר בָּתִּים. כֵּיצַד לַמְּלָכִים, מֵת בַּאֲדַר
```

Built for [AlHaTorah.org](https://alhatorah.org).

## Run it

Needs Python 3.9 or later; nothing to install.

```sh
python -m tosefta_nikkud texts/rosh-hashanah
```

This writes two files to `out/rosh-hashanah/`:

- **`pointed.txt`**: the text with nikkud added.
- **`report.html`**: everything that needs a human look.

## Add a masekhet

Add a folder under `texts/` with two files:

```
texts/<masekhet>/
  vienna-lieberman.txt   Lieberman's text, with notes, no nikkud
  menukad.txt            a pointed edition of the same text
```

If a file doesn't match the expected layout, the tool stops and names the line rather than guessing.

## Review

1. Open `report.html`. Each flag shows the word in context, both texts' versions, and why it was flagged.
2. To fix one, press **copy**, paste the line into `texts/<masekhet>/corrections.tsv`, and change the last column to the pointing you want (or `bare`).
3. Run again. Corrections are reapplied on every run.

More detail: [docs/review.md](docs/review.md).

## Guarantees

- **The base text is never changed.** With the nikkud stripped, the output matches the input exactly; every run checks this.
- **No silent guesses.** Every word is either pointed by a rule or flagged.
- **One addition, clearly marked.** Where `וגו'` cuts a verse short, the rest of the verse is added in `<vc>…</vc>`.

How each kind of word is handled: [docs/rules.md](docs/rules.md).

## Status

On the Rosh HaShanah sample, 93% of words are pointed and 11% are flagged for review. Rosh
HaShanah is the only masekhet tested so far. The front end (web app or command line) is still to be
decided.

```sh
python -m unittest   # run the tests
```

## License

The code is [MIT](LICENSE). The texts in `texts/` are not covered by it: they keep the licenses of
their original sources (they are published on AlHaTorah.org and Sefaria).
