"""The review page: one self-contained HTML file per masekhet.

It shows the Pointed text, the Base text and the result side by side, and every word that was handled
the same way together. This module works out what the page shows; `page/` holds how it looks and
behaves. The same page is opened as a file or a website (answers are downloaded) or served by
`review.py` (answers are saved directly)."""

import base64
import collections
import difflib
import html
import json
import os
import re

from .hebrew import clusters, has_vowels, letters, reading_key, strip_marks
from .transfer import adapt, transfer

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page")
LINE = 40  # letters and spaces that fit on one line of a column
# Flags that mean the two texts differ at the word itself, not just near it.
DIFFERS = {
    "no-counterpart", "different-word", "suggested", "spelling-unresolved", "abbreviation-mismatch", "join",
    "article",
}
# Groups of places to review, in the order they are listed.
OPEN = {
    "word": "Different word",
    "missing": "Missing from pointed edition",
    "extra": "Extra words in pointed edition",
    "spelling": "Spelling",
    "abbreviation": "Abbreviations",
    "article": "\u05e9\u05dc + article",
    "source": "No nikkud in pointed edition",
    "variant": "Other manuscript",
    "reading": "Two readings",
    "near": "Next to a difference",
}
# Groups of words a rule has settled, by Outcome.status.
SETTLED = {
    "reading": "Two readings",
    "spelling": "Spelling",
    "abbreviation": "Abbreviations",
    "equivalence": "Interchangeable spellings",
    "fixed": "Fixed nikkud",
    "vgu": "Completed verses",
    "single": "Single letters",
    "acronym": "Acronyms",
    "deleted": "Deleted by Lieberman",
    "colophon": "Closing lines",
}


def _note_text(raw):
    t = re.sub(r"<big>(.*?)</big>", r"\1:", raw, flags=re.S)
    t = re.sub(r":\s*(?=\S+:)", " ", t)  # sigla that share a reading
    return re.sub(r"<[^>]+>", "", t).strip()


def options(o, frequency) -> list:
    """The pointings to offer for a word, the same way round wherever it appears.
    `frequency`: how often the masekhet uses each reading."""
    out = []

    def add(form):
        if form and form != o.word.text and reading_key(form) not in [reading_key(f) for f in out]:
            # Show the word as it is pointed now, not a form that differs only in an initial dagesh.
            same = o.pointed and reading_key(o.pointed) == reading_key(form)
            out.append(o.pointed if same else form)

    for reading in sorted(o.homographs, key=lambda r: -frequency[reading_key(r)]):
        r = transfer(o.word.text, clusters(reading))
        add(r and r[0])
    if o.pointed and reading_key(o.pointed) not in [reading_key(f) for f in out]:
        out.insert(0, o.pointed)
    if o.cp_clusters and has_vowels(o.cp_clusters) and (o.pointed is None or o.correction):
        add(adapt(o.word.text, o.cp_clusters))
    return out


def group_of(words) -> str:
    """The OPEN group of a place: the plainest reason it needs a look."""
    flags = {f for o in words for f in o.flags}
    lacking = [o for o in words if {"no-counterpart", "suggested", "different-word"} & set(o.flags)]
    if lacking:
        return "word" if any(o.source for o in lacking) else "missing"
    for group, reasons in (
        ("spelling", {"spelling-unresolved", "join"}),
        ("abbreviation", {"unknown-abbreviation", "abbreviation-mismatch"}),
        ("article", {"article"}),
        ("source", {"unpointed-source"}),
    ):
        if reasons & flags:
            return group
    if any(o.gap_before or o.gap_after for o in words):
        return "extra"
    return "variant" if "follows-variant" in flags else "reading" if "homograph" in flags else "near"


def letter_difference(o) -> str:
    """What our spelling adds (+), leaves out (\u2212) or changes (\u2192), or "" for unlike words."""
    a, b = "".join(c.letter for c in o.cp_clusters or []), letters(o.word.text)
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if m.ratio() < 0.6:
        return ""
    parts = []
    for op, i, j, k, l in m.get_opcodes():
        if op == "insert":
            parts.append("+" + b[k:l])
        elif op == "delete":
            parts.append("\u2212" + a[i:j])
        elif op == "replace":
            parts.append(f"{a[i:j]}\u2192{b[k:l]}")
    return "  ".join(parts)


def _units(raw, halakhot):
    """The words of some halakhot as [text before, word, punctuation after, halakhah number or ""]."""
    def between(a, b):
        t = re.sub(r"<tn>.*?</tn>", "", raw[a:b], flags=re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t))

    units = []
    for h in halakhot:
        pos = h.start
        for n, w in enumerate(h.words):
            gap = between(pos, w.start)
            if n:
                units[-1][2] = re.match(r"\S*", gap).group()
                gap = gap[len(units[-1][2]):]
            units.append([gap, w.text, "", "" if n else h.label])
            pos = w.end
        if h.words:
            units[-1][2] = between(pos, h.end).rstrip()
    return units


def _cuts(sources, count):
    """Where both texts can start a new line together: [(Base word, Pointed word)].
    `sources`: the Pointed word matched with each Base word, or None. `count`: Pointed words in all."""
    following, after = count, [0] * len(sources)
    for k in range(len(sources) - 1, -1, -1):
        following = after[k] = following if sources[k] is None else sources[k]
    cuts, last = [], -1
    for k, s in enumerate(sources):
        # An unmatched word has no place of its own in the Pointed text, unless nothing is skipped there.
        if k and after[k] > last and (s is not None or after[k] == last + 1):
            cuts.append((k, after[k]))
        last = last if s is None else s
    return cuts


def _lines(base, pointed, sources):
    """Break a halakhah into short lines that start with the same word in both texts, at punctuation
    where possible. Returns [(Base units, Pointed units)]."""
    cuts = [(0, 0)] + _cuts(sources, len(pointed)) + [(len(base), len(pointed))]

    def length(units):
        return sum(len(strip_marks("".join(u[:3]))) for u in units)

    def pause(i):
        k, s = cuts[i]
        if k == len(base) or base[k][3]:
            return "."
        marks = base[k - 1][2] + (pointed[s - 1][2] if s else "")
        return "." if "." in base[k - 1][2] else "," if re.search("[.,:;?!]", marks) else ""

    pauses = [pause(i) if i else "." for i in range(len(cuts))]
    best = [(0, 0)] + [None] * (len(cuts) - 1)  # (cost, previous cut)
    for j in range(1, len(cuts)):
        for i in range(j - 1, -1, -1):
            size = max(length(base[cuts[i][0]:cuts[j][0]]), length(pointed[cuts[i][1]:cuts[j][1]]))
            if best[j] and size > 2 * LINE:
                break
            cost = best[i][0] + (1 - min(size, LINE) / LINE) ** 2 + max(0, size - LINE)
            cost += {".": 0, ",": 0.2, "": 3}[pauses[j]] + 1.5 * pauses[i + 1:j].count(".")
            if not best[j] or cost < best[j][0]:
                best[j] = (cost, i)
    lines, j = [], len(cuts) - 1
    while j:
        i = best[j][1]
        lines.append((base[cuts[i][0]:cuts[j][0]], pointed[cuts[i][1]:cuts[j][1]]))
        j = i
    return lines[::-1]


def _rows(result, source_index):
    """The two texts, one row per group of matched halakhot. Fills source_index: id(PWord) -> position."""
    source_of = {id(o.word): o.source for o in result.outcomes}
    rows = []
    for perek, pairing in zip(result.base.perakim, result.pairings):
        phals = result.pointed.perakim[perek.label]
        for g in pairing.groups:
            base = [perek.halakhot[i] for i in g.base]
            pointed = [phals[j] for j in g.pointed]
            position = {id(w): n for n, w in enumerate(w for h in pointed for w in h.words)}
            for i in position:
                source_index[i] = len(source_index)
            sources = [position.get(id(source_of[id(w)])) for h in base for w in h.words]
            bl, pl = [h.label for h in base], [h.label for h in pointed]
            rows.append({
                "perek": perek.label,
                "lines": _lines(_units(result.base.raw, base), _units(result.pointed.raw, pointed), sources),
                "check": not g.overridden and not (len(bl) == 1 and bl == pl and g.ratio >= 0.5),
            })
    return rows


def _split(pairs, smallest):
    """[(label, item)] -> [{label, items}], largest first; rarer labels share an unlabelled group."""
    by = collections.defaultdict(list)
    for label, item in pairs:
        by[label].append(item)
    rest = [i for label, items in by.items() if not label or len(items) < smallest for i in items]
    subs = [{"label": label, "items": i} for label, i in by.items() if label and len(i) >= smallest]
    subs.sort(key=lambda s: -len(s["items"]))
    return subs + ([{"label": "", "items": sorted(rest)}] if rest else [])


def _settled_as(o):
    """(SETTLED group, pattern within it) of a word nobody is asked about, or None."""
    if o.settled:
        return "reading", " / ".join(o.homographs)
    if o.flags or o.status not in SETTLED:
        return None
    if o.status in ("spelling", "equivalence"):
        return o.status, letter_difference(o)
    if o.status in ("abbreviation", "fixed", "single", "acronym"):
        return o.status, o.word.text
    return o.status, ""


def data(result) -> dict:
    """Everything the page shows, as plain data. Words are referred to by their position in the text."""
    outs = result.outcomes
    source_index = {}
    rows = _rows(result, source_index)
    frequency = collections.Counter(reading_key(o.counterpart) for o in outs if o.settled)
    notes_for = collections.defaultdict(list)
    for note, mapping in result.notes:
        for _, k in mapping:
            if k is not None:
                notes_for[k].append(_note_text(note.raw))

    words = []
    for k, o in enumerate(outs):
        w = {"loc": o.word.id, "text": o.text}
        extra = {
            "src": source_index[id(o.source)] if o.source else None,
            "gap": [source_index[id(p)] for p in o.gap_before + o.gap_after],
            "vc": o.completion,
            "corrected": bool(o.correction),
            "options": options(o, frequency) if o.flags or o.homographs else [],
            # Bare words need an answer of their own; pointed ones can be kept together.
            "ask": bool(o.flags) and o.pointed is None and not o.correction,
            "differs": bool(DIFFERS & set(o.flags)),
            "notes": list(dict.fromkeys(notes_for[k])) if o.flags else [],
        }
        words.append(dict(w, **{key: v for key, v in extra.items() if v not in (None, "", False, [])}))

    places, by_group = [], collections.defaultdict(list)
    for item in result.items:
        at = [outs[k] for k in item]
        differing = [o for o in at if DIFFERS & set(o.flags)]
        pattern = ""
        if len(differing) == 1 and differing[0].source and "article" not in differing[0].flags:
            pattern = letter_difference(differing[0])
        group = group_of(at)
        by_group[group].append((pattern, len(places)))
        places.append({"group": group, "words": item})
    settled = collections.defaultdict(list)
    for k, o in enumerate(outs):
        s = _settled_as(o)
        if s:
            settled[s[0]].append((s[1], k))

    return {
        "name": result.name,
        "title": result.name.replace("-", " ").title(),
        "file": result.corrections_text,
        "problems": result.correction_problems,
        "rows": rows,
        "words": words,
        "places": places,
        "open": [{"id": g, "title": t, "subs": _split(by_group[g], 2)} for g, t in OPEN.items() if g in by_group],
        "settled": [{"id": g, "title": t, "subs": _split(settled[g], 1)} for g, t in SETTLED.items() if g in settled],
    }


def _read(name):
    with open(os.path.join(PAGE, name), encoding="utf-8") as f:
        return f.read()


def _font(name):
    with open(os.path.join(PAGE, "fonts", name), "rb") as f:
        return "data:font/woff2;base64," + base64.b64encode(f.read()).decode()


def build(result, token=None) -> str:
    """The page. With a `token` it saves answers to the server that sent it."""
    payload = dict(data(result), token=token)
    css = re.sub(r"url\(fonts/([^)]+)\)", lambda m: f"url({_font(m.group(1))})", _read("review.css"))
    parts = {
        "TITLE": html.escape(payload["title"]),
        "CSS": css,
        "DATA": json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c"),
        "JS": _read("review.js"),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: parts[m.group(1)], _read("review.html"))
