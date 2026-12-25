<p align="center"><img src="docs/icon.svg" width="96" alt=""></p>

<h1 align="center">tosefta-nikkud</h1>

Adds nikkud to Lieberman's Tosefta (MS Vienna) by taking it from a separate pointed edition. The
Lieberman text, notes included, is never changed. Anything uncertain is flagged for review.

```
in:   ויש <tn>…</tn>או', אף לשכר בתים. כיצד למלכים, מת באדר
out:  וְיֵשׁ <tn>…</tn>אוֹ', אַף לִשְׂכַר בָּתִּים. כֵּיצַד לַמְּלָכִים, מֵת בַּאֲדַר
```

Built for [AlHaTorah.org](https://alhatorah.org). **[Open the review page](https://ofeq-dev.github.io/tosefta-nikkud/)**

## Run it

Needs Python 3.9 or later; nothing to install.

```sh
python -m tosefta_nikkud texts/rosh-hashanah
```

This writes two files to `out/rosh-hashanah/`:

- **`pointed.txt`**: the text with nikkud added.
- **`report.html`**: the review page, as a file you can send to someone.

## Add a masekhet

Add a folder under `texts/` with two files:

```
texts/<masekhet>/
  vienna-lieberman.txt   Lieberman's text, with notes, no nikkud
  menukad.txt            a pointed edition of the same text
```

If a file doesn't match the expected layout, the tool stops and names the line rather than guessing.

## Review

```sh
python -m tosefta_nikkud texts/rosh-hashanah --review
```

This opens the pointed edition, Lieberman and the result side by side, and saves each answer as you go.

![The three texts side by side, with the choices for one word open under it](docs/review.png)

More detail: [docs/review.md](docs/review.md).

## Guarantees

- **The base text is never changed.** With the nikkud stripped, the output matches the input exactly; every run checks this.
- **No silent guesses.** Every word is either pointed by a rule or flagged. Where a spelling has more than one reading but the
  words around it match, the pointed edition's choice is used and listed in the report.
- **One addition, clearly marked.** Where `וגו'` cuts a verse short, the rest of the verse is added in `<vc>…</vc>`.

How each kind of word is handled: [docs/rules.md](docs/rules.md).

## Status

On the Rosh HaShanah sample, 95% of words are pointed and 4% are flagged, in 38 places to review. Rosh
HaShanah is the only masekhet tested so far.

```sh
python -m unittest   # run the tests
```

## License

The code is [MIT](LICENSE). The fonts in `tosefta_nikkud/page/fonts/` are under the SIL Open Font License. The texts in `texts/` are not covered by it: they keep the licenses of
their original sources (they are published on AlHaTorah.org and Sefaria).
