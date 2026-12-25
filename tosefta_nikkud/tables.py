"""The shared tables in `data/` and the per-masekhet `corrections.tsv` and `halakhot.tsv`."""

import os
from dataclasses import dataclass

from .hebrew import Cluster, clusters, letters, nfc, render, same_letter, strip_marks
from .texts import FormatError


def _rows(path, ncols_min):
    """Rows of a TSV file, skipping the header, blank lines and `#` comments."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        lines = f.read().lstrip("\ufeff").split("\n")
    for i, line in enumerate(lines, 1):
        if i == 1 or not line.strip() or line.lstrip().startswith("#"):
            continue
        cols = [nfc(c.strip()) for c in line.split("\t")]
        while len(cols) < ncols_min:
            cols.append("")
        yield i, cols


@dataclass
class Abbreviation:
    text: str
    expansions: list  # pointed full words
    pointed: str  # what the abbreviation is written as, pointed


def shared_pointing(abbr: str, expansions: list) -> str:
    """Point the letters of `abbr` with only the marks every expansion gives them."""
    n = len(letters(abbr))
    per_letter = None
    for exp in expansions:
        cl = clusters(exp)[:n]
        marks = [c.marks for c in cl]
        per_letter = marks if per_letter is None else [a & b for a, b in zip(per_letter, marks)]
    return render(abbr, [Cluster(ch, m) for ch, m in zip(letters(abbr), per_letter)])


def read_abbreviations(path) -> dict:
    table = {}
    for i, (abbr, exps, pointed) in _rows(path, 3):
        expansions = [e for e in exps.split("|") if e]
        if not expansions:
            raise FormatError(f"{path}:{i}: no expansions for {abbr}")
        n = letters(abbr)
        for e in expansions:
            el = letters(e)
            if len(el) < len(n) or not all(same_letter(a, b) for a, b in zip(n, el)):
                raise FormatError(f"{path}:{i}: {e} does not start with the letters of {abbr}")
        if pointed:
            if strip_marks(pointed) != abbr:
                raise FormatError(f"{path}:{i}: pointed form {pointed} is not {abbr}")
        else:
            pointed = shared_pointing(abbr, expansions)
        table[abbr] = Abbreviation(abbr, expansions, pointed)
    return table


def read_equivalences(path) -> set:
    pairs = set()
    for i, (a, b) in _rows(path, 2):
        if not a or not b:
            raise FormatError(f"{path}:{i}: needs two spellings")
        pairs.add((a, b))
        pairs.add((b, a))
    return pairs


def read_fixed_words(path) -> dict:
    """Base spelling -> its one fixed pointing."""
    out = {}
    for i, (word, pointed) in _rows(path, 2):
        if not word or strip_marks(pointed) != word or pointed == word:
            raise FormatError(f"{path}:{i}: {pointed} is not the word {word} with nikkud")
        out[word] = pointed
    return out


@dataclass
class Correction:
    line: int
    location: str
    word: str
    pointed: str  # pointed form, or "" for bare


def read_corrections(path) -> tuple:
    """(corrections by location, list of problems)."""
    out, problems = {}, []
    for i, (loc, word, pointed) in _rows(path, 3):
        if not loc or not word or not pointed:
            problems.append(f"line {i}: needs location, word and pointed form (or `bare`)")
            continue
        if pointed == "bare":
            pointed = ""
        elif strip_marks(pointed) != word:
            problems.append(f"line {i}: {pointed} is not the word {word} with nikkud")
            continue
        if loc in out:
            problems.append(f"line {i}: {loc} is corrected twice")
        out[loc] = Correction(i, loc, word, pointed)
    return out, problems


def update_corrections(path, changes):
    """Write a reviewer's answers into corrections.tsv, leaving its other lines alone.

    `changes`: location -> (word, pointed form or "bare"), or None to remove the correction."""
    for loc, change in changes.items():
        if any(ch in "\t\r\n" for part in (loc, *(change or ())) for ch in part):
            raise ValueError(f"{loc}: tab or newline in a correction")
        if change and change[1] != "bare" and strip_marks(change[1]) != change[0]:
            raise ValueError(f"{loc}: {change[1]} is not the word {change[0]} with nikkud")
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = f.read().lstrip("\ufeff").splitlines()
    kept = lines[:1] or ["location\tword\tpointed"]
    kept += [
        ln for ln in lines[1:]
        if ln.lstrip().startswith("#") or nfc(ln.split("\t")[0].strip()) not in changes
    ]
    kept += ["\t".join((loc, *change)) for loc, change in changes.items() if change]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(kept) + "\n")
    os.replace(tmp, path)


def read_halakhah_overrides(path) -> dict:
    """perek -> list of (base labels, pointed labels) groups, in order."""
    out = {}
    for i, (perek, base, pointed) in _rows(path, 3):
        if not perek:
            raise FormatError(f"{path}:{i}: no perek")

        def labels(s):
            return [] if s in ("", "-") else [x.strip() for x in s.split(",")]

        out.setdefault(perek, []).append((labels(base), labels(pointed)))
    return out
