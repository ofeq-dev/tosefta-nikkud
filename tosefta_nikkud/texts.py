"""Reading the Base text and the Pointed text of a masekhet.

Both files are checked strictly: anything that doesn't fit the known format stops the run with
a `FormatError` naming the line, rather than being guessed at.
"""

import re
from dataclasses import dataclass, field

from .hebrew import BASE_WORD, POINTED_WORD, clusters, letters, nfc


class FormatError(Exception):
    pass


PEREK_LINE = re.compile(r"^פרק (\S+)[ \t]*$", re.M)
HALAKHAH_LINE = re.compile(r"^\((\S+)\)[ \t]*$", re.M)
ALLOWED_TAGS = {"tn", "b", "big", "small", "br"}


@dataclass
class NoteWord:
    text: str
    start: int
    end: int


@dataclass
class Variant:
    sigla: list
    words: list  # NoteWord


@dataclass
class Note:
    start: int
    end: int
    raw: str
    lemma: list  # NoteWord, or None for a "..." range
    variants: list
    word_index: int = -1  # index (within its halakhah) of the running word the note precedes


@dataclass
class Word:
    """A word of the running Base text."""

    text: str
    start: int
    end: int
    attach: int  # offset where something inserted "before the word" goes (before its notes)
    deleted: bool  # inside Lieberman's (...) deletion brackets
    perek: str = ""
    halakhah: str = ""
    n: int = 0

    @property
    def id(self):
        return f"{self.perek}/{self.halakhah}/{self.n}"


@dataclass
class Halakhah:
    perek: str
    label: str
    words: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    start: int = 0  # offsets of its text in the file
    end: int = 0


@dataclass
class Perek:
    label: str
    halakhot: list = field(default_factory=list)


@dataclass
class BaseText:
    raw: str
    perakim: list


@dataclass
class PWord:
    text: str  # pointed, NFC
    start: int = 0
    end: int = 0

    def __post_init__(self):
        self.clusters = clusters(self.text)
        self.letters = letters(self.text)


@dataclass
class PHalakhah:
    perek: str
    label: str
    words: list
    start: int = 0  # offsets of its text in PointedText.raw
    end: int = 0


@dataclass
class PointedText:
    perakim: dict  # perek label -> list of PHalakhah
    raw: str = ""


def _line_no(text, offset):
    return text.count("\n", 0, offset) + 1


def _sections(text, path):
    """Yield (kind, label, start, end) for perek and halakhah headings, in order;
    end is the offset where the heading line ends."""
    heads = [("perek", m.group(1), m.start(), m.end()) for m in PEREK_LINE.finditer(text)]
    heads += [("halakhah", m.group(1), m.start(), m.end()) for m in HALAKHAH_LINE.finditer(text)]
    heads.sort(key=lambda h: h[2])
    if not heads or heads[0][0] != "perek":
        raise FormatError(f"{path}: no `פרק` heading before the first halakhah")
    return heads


def _structure(text, path):
    """[(perek_label, [(halakhah_label, content_start, content_end), ...]), ...]"""
    heads = _sections(text, path)
    perakim = []
    for i, (kind, label, start, end) in enumerate(heads):
        nxt = heads[i + 1][2] if i + 1 < len(heads) else len(text)
        if kind == "perek":
            if any(p[0] == label for p in perakim):
                raise FormatError(f"{path}:{_line_no(text, start)}: perek {label} appears twice")
            if text[end:nxt].strip():
                raise FormatError(
                    f"{path}:{_line_no(text, end)}: text between `פרק {label}` and its first halakhah"
                )
            perakim.append((label, []))
        else:
            hal = perakim[-1][1]
            if any(h[0] == label for h in hal):
                raise FormatError(f"{path}:{_line_no(text, start)}: halakhah ({label}) appears twice")
            hal.append((label, end, nxt))
    return perakim


_CONTENT_TOKEN = re.compile(
    r"(?P<tn><tn>.*?</tn>)|(?P<small><small>.*?</small>)|(?P<tag><[^>]*>)"
    r"|(?P<open>\()|(?P<close>\))|(?P<word>" + BASE_WORD.pattern + r")|(?P<space>\s)|(?P<other>.)",
    re.S,
)


def _check_tags(text, path):
    for m in re.finditer(r"<(/?)([a-zA-Z]+)[^>]*>", text):
        if m.group(2) not in ALLOWED_TAGS:
            raise FormatError(f"{path}:{_line_no(text, m.start())}: unknown tag {m.group(0)}")
    if text.count("<tn>") != text.count("</tn>"):
        raise FormatError(f"{path}: unbalanced <tn> tags")
    for m in re.finditer(r"<tn>(.*?)</tn>", text, re.S):
        if "<tn>" in m.group(1):
            raise FormatError(f"{path}:{_line_no(text, m.start())}: nested <tn>")
        if not re.match(r"<b>.*?</b>\s*\|", m.group(1), re.S):
            raise FormatError(
                f"{path}:{_line_no(text, m.start())}: note does not start with `<b>lemma</b> |`"
            )


def read_base(path) -> BaseText:
    with open(path, encoding="utf-8", newline="") as f:
        raw = f.read()
    _check_tags(raw, path)
    perakim = []
    for plabel, hals in _structure(raw, path):
        perek = Perek(plabel)
        for hlabel, cstart, cend in hals:
            hal = Halakhah(plabel, hlabel, start=cstart, end=cend)
            depth = 0
            pending_attach = None
            pending_notes = []
            for m in _CONTENT_TOKEN.finditer(raw, cstart, cend):
                kind = m.lastgroup
                if kind == "tn":
                    note = _parse_note(raw, m.start(), m.end())
                    if pending_attach is None:
                        pending_attach = m.start()
                    pending_notes.append(note)
                elif kind == "word":
                    w = Word(
                        m.group(0), m.start(), m.end(),
                        attach=m.start() if pending_attach is None else pending_attach,
                        deleted=depth > 0, perek=plabel, halakhah=hlabel, n=len(hal.words) + 1,
                    )
                    for note in pending_notes:
                        note.word_index = len(hal.words)
                        hal.notes.append(note)
                    pending_notes = []
                    pending_attach = None
                    hal.words.append(w)
                elif kind == "open":
                    depth += 1
                    pending_attach = None
                elif kind == "close":
                    depth = max(0, depth - 1)
                    pending_attach = None
                elif kind in ("small", "other"):
                    pending_attach = None
                # tags and whitespace leave a pending attach point alone
            if pending_notes:
                raise FormatError(
                    f"{path}:{_line_no(raw, pending_notes[0].start)}: note with no word after it"
                )
            perek.halakhot.append(hal)
        perakim.append(perek)
    return BaseText(raw, perakim)


_LEMMA_TOKEN = re.compile(
    r"(?P<skip><small>.*?</small>|\([\u05d0-\u05ea]\"פ\))|(?P<range>\.\.\.|…)|(?P<tag><[^>]*>)"
    r"|(?P<word>" + BASE_WORD.pattern + r")|(?P<other>.)",
    re.S,
)
_BODY_TOKEN = re.compile(
    r"(?P<big><big>.*?</big>)|(?P<tag><[^>]*>)|(?P<open>\()|(?P<close>\))"
    r"|(?P<word>" + BASE_WORD.pattern + r")|(?P<other>.)",
    re.S,
)


def _parse_note(raw, start, end) -> Note:
    m = re.match(r"<tn><b>(.*?)</b>\s*\|", raw[start:end], re.S)
    lstart = start + len("<tn><b>")
    lend = lstart + len(m.group(1))
    lemma = []
    for t in _LEMMA_TOKEN.finditer(raw, lstart, lend):
        if t.lastgroup == "word":
            lemma.append(NoteWord(t.group(0), t.start(), t.end()))
        elif t.lastgroup == "range":
            lemma.append(None)
    variants = []
    current = None
    depth = 0
    last_was_big = False
    for t in _BODY_TOKEN.finditer(raw, start + m.end(), end - len("</tn>")):
        kind = t.lastgroup
        if kind == "open":
            depth += 1
        elif kind == "close":
            depth = max(0, depth - 1)
        elif kind == "big" and depth == 0:
            siglum = re.sub(r"<[^>]*>", "", t.group(0)).strip()
            if last_was_big and current is not None:
                current.sigla.append(siglum)
            else:
                current = Variant([siglum], [])
                variants.append(current)
            last_was_big = True
            continue
        elif kind == "word" and depth == 0 and current is not None:
            current.words.append(NoteWord(t.group(0), t.start(), t.end()))
        if kind not in ("tag",) and not (kind == "other" and t.group(0).isspace()):
            last_was_big = False
    return Note(start, end, raw[start:end], lemma, variants)


def read_pointed(path) -> PointedText:
    with open(path, encoding="utf-8") as f:
        raw = nfc(f.read().lstrip("\ufeff"))
    perakim = {}
    for plabel, hals in _structure(raw, path):
        lst = []
        for hlabel, cstart, cend in hals:
            # Bible references are blanked out, keeping every offset.
            content = re.sub(r"\([^()\n]*\)", lambda m: " " * len(m.group()), raw[cstart:cend])
            words = [PWord(m.group(), cstart + m.start(), cstart + m.end()) for m in POINTED_WORD.finditer(content)]
            lst.append(PHalakhah(plabel, hlabel, words, cstart, cend))
        perakim[plabel] = lst
    return PointedText(perakim, raw)
