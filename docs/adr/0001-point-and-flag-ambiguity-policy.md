# Pointing never settles a reading on the Pointed text's say-so alone

The main risk in this project is that nikkud silently decides between readings that the **Base text** leaves open, because the **Pointed text** often follows a different witness. In Rosh HaShanah it follows a note's **Variant** rather than the Base text at 129 of 616 single-word notes. We therefore decided:

- A word whose letters match the Pointed text is pointed. If its pointing might decide a reading, it also gets a **Flag**: the spelling is pointed more than one way in the Pointed texts, a neighbouring word differs, or the Pointed text follows a Variant there.
- An **Abbreviation** gets only the vowels shared by every full word it can stand for (`אמ'` → `אָמ'`, not `אָמַ'`), taken from `data/abbreviations.tsv`. Single-letter abbreviations and **Acronyms** stay bare. An abbreviation not in the table stays bare and is flagged, never guessed from the Pointed text.
- `של` + noun, which the Pointed text joins with a hidden article (`שֶׁלַּתּוֹרָה`), is pointed `שֶׁל תּוֹרָה` and flagged "article?".

## Considered Options

- **Leave every uncertain word bare until reviewed.** This is safer, but it leaves much of the text unpointed and gives the reviewer nothing to accept. We rejected it because the output is not final until review anyway.
- **Take the Pointed text's full word for abbreviations** (`אמ'` → `אָמַ'`). We rejected it because it silently picks אָמַר over אָמְרוּ.

## Amended 2026-12-25

- **Homographs.** A spelling that is pointed more than one way no longer gets a Flag when nothing else at the spot is in doubt (107 of 114 cases in Rosh HaShanah): the surrounding words match, so the Pointed text is reading the same sentence. These words are listed in the report instead. The cost is that a mistake in the Pointed text itself is easier to miss.
- **Missing words.** A word the Pointed text lacks at a spot, or replaces with another, is pointed the one way that word is pointed elsewhere in the Pointed texts, and always flagged "suggested". Words with several readings, and Abbreviations, are still left as before.
