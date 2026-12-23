"""Hebrew letters, nikkud marks and the per-letter clusters pointing is moved in."""

import re
import unicodedata

LETTERS = "\u05d0-\u05ea"
GERESH = "'\u05f3"
GERSHAYIM = '"\u05f4'

# Marks that count as nikkud. Maqaf (05BE), paseq (05C0), sof pasuq (05C3) and nun hafukha (05C6)
# are punctuation, not marks.
MARKS = set(
    [chr(c) for c in range(0x0591, 0x05BE)]
    + ["\u05bf", "\u05c1", "\u05c2", "\u05c4", "\u05c5", "\u05c7"]
)
MARK_CLASS = "".join(sorted(MARKS))

SHEVA = "\u05b0"
HATAF = {"\u05b1", "\u05b2", "\u05b3"}
HIRIQ = "\u05b4"
TSERE = "\u05b5"
SEGOL = "\u05b6"
PATAH = "\u05b7"
QAMATS = "\u05b8"
HOLAM = "\u05b9"
QUBUTS = "\u05bb"
DAGESH = "\u05bc"
METEG = "\u05bd"
SHIN_DOT = "\u05c1"
SIN_DOT = "\u05c2"
QAMATS_QATAN = "\u05c7"
VOWELS = {SHEVA, HIRIQ, TSERE, SEGOL, PATAH, QAMATS, HOLAM, "\u05ba", QUBUTS, QAMATS_QATAN} | HATAF
CANTILLATION = {chr(c) for c in range(0x0591, 0x05B0)}
BEGEDKEFET = set("בגדכפת")
MATRES = set("וי")

# A word of the Base text: letters, optionally joined by geresh/gershayim (acronyms), and an
# optional final geresh (abbreviations).
BASE_WORD = re.compile(
    f"[{LETTERS}]+(?:[{GERESH}{GERSHAYIM}][{LETTERS}]+)*[{GERESH}]?"
)
# A word of the Pointed text: letters with their marks; a geresh or gershayim only between letters.
POINTED_WORD = re.compile(
    f"[{LETTERS}][{LETTERS}{MARK_CLASS}]*(?:[{GERESH}{GERSHAYIM}][{LETTERS}][{LETTERS}{MARK_CLASS}]*)*"
)


def strip_marks(text: str) -> str:
    return "".join(ch for ch in text if ch not in MARKS)


def letters(word: str) -> str:
    """Only the Hebrew letters of a word (no marks, no geresh)."""
    return "".join(ch for ch in word if "\u05d0" <= ch <= "\u05ea")


def final_to_regular(s: str) -> str:
    return s.translate(str.maketrans("ךםןףץ", "כמנפצ"))


def same_letter(a: str, b: str) -> bool:
    return final_to_regular(a) == final_to_regular(b)


def is_acronym(word: str) -> bool:
    return any(ch in GERSHAYIM for ch in word)


def is_abbreviation(word: str) -> bool:
    return bool(word) and word[-1] in GERESH and not is_acronym(word)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


class Cluster:
    """One letter and the marks on it."""

    __slots__ = ("letter", "marks")

    def __init__(self, letter: str, marks=()):
        self.letter = letter
        self.marks = set(marks)

    def copy(self):
        return Cluster(self.letter, self.marks)

    def vowel(self):
        v = self.marks & VOWELS
        return next(iter(v)) if len(v) == 1 else (None if not v else frozenset(v))

    def text(self) -> str:
        return nfc(self.letter + "".join(sorted(self.marks)))

    def __repr__(self):
        return f"Cluster({self.text()!r})"


def clusters(pointed_word: str) -> list:
    """Split a pointed word into letter clusters; geresh/gershayim are dropped."""
    out = []
    for ch in pointed_word:
        if ch in MARKS:
            if out:
                out[-1].marks.add(ch)
        elif "\u05d0" <= ch <= "\u05ea":
            out.append(Cluster(ch))
    return out


def has_vowels(cl: list) -> bool:
    return any(c.marks & (VOWELS | {DAGESH, SHIN_DOT, SIN_DOT}) for c in cl)


def render(base_word: str, cl: list) -> str:
    """Write the letters of `base_word` (keeping its geresh etc.) with the marks of `cl`.

    `cl` has one cluster per letter of the base word, in order.
    """
    out = []
    it = iter(cl)
    for ch in base_word:
        if "\u05d0" <= ch <= "\u05ea":
            c = next(it)
            out.append(ch + "".join(sorted(c.marks)))
        else:
            out.append(ch)
    return nfc("".join(out))


def reading_key(pointed_word: str) -> str:
    """The pointing of a word with differences that never change the reading removed:
    cantillation, meteg, and the dagesh lene on an initial begedkefet letter."""
    cl = clusters(pointed_word)
    if cl and cl[0].letter in BEGEDKEFET:
        cl[0].marks.discard(DAGESH)
    for c in cl:
        c.marks -= CANTILLATION
        c.marks.discard(METEG)
    return "".join(c.text() for c in cl)
