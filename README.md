# tosefta-nikkud

Merge the nikkud (vowel points) of a pointed but less precise Tosefta text into the
annotated Vienna/Lieberman text, without changing the Vienna text or its annotations.

## Inputs (per masekhet)

- `vienna-lieberman.txt`: Lieberman's text following MS Vienna, with apparatus notes
  inline as `<tn>…</tn>`. No nikkud. **This is the base text; its letters are never changed.**
- `menukad.txt`: a pointed text, less faithful to the manuscript, no annotations.

Samples for Rosh HaShanah are in `samples/rosh-hashanah/`.

## Status

Design stage: requirements are being settled in a grilling session.
