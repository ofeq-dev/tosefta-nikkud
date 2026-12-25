"""Moving the pointing of one word onto the letters of another."""

import difflib

from .hebrew import (
    BEGEDKEFET, DAGESH, HIRIQ, HOLAM, PATAH, QAMATS, QUBUTS, SHEVA, TSERE, VOWELS,
    Cluster, final_to_regular, letters, render, same_letter,
)

EXACT, SPELLING, EQUIVALENCE = "exact", "spelling", "equivalence"


def transfer(base_word: str, pcl: list, equivalences=frozenset()):
    """Point `base_word` with the marks of the clusters `pcl`.

    Returns (pointed text, kind) or None when the letters can't be matched by the rules:
    identical letters, an approved equivalence, or full spelling (an extra vav or yod on one
    side, converted in the usual way)."""
    bl = letters(base_word)
    pl = "".join(c.letter for c in pcl)
    if len(bl) == len(pcl) and all(same_letter(a, c.letter) for a, c in zip(bl, pcl)):
        return render(base_word, [Cluster(a, c.marks) for a, c in zip(bl, pcl)]), EXACT
    if (bl, pl) in equivalences and len(bl) == len(pcl):
        return render(base_word, [Cluster(a, c.marks) for a, c in zip(bl, pcl)]), EQUIVALENCE
    out = full_spelling(bl, pcl)
    if out is not None:
        return render(base_word, out), SPELLING
    return None


def full_spelling(bl: str, pcl: list):
    """Match base letters to pointed clusters where one side has an extra vav or yod.

    Base has the extra letter:   qubuts + ו → shuruq (כֻּלָּן → כּוּלָּן); holam + ו → holam male
                                 (לָבֹא → לָבוֹא); hiriq/tsere + י → bare yod (אֵלּוּ → אֵילּוּ);
                                 a doubled yod keeps the marks on the first (חַיָּבִין → חַיָּיבִין).
    Pointed has the extra letter: holam male / shuruq move back as holam / qubuts; a bare yod
                                 after hiriq or tsere is dropped.
    Anything else fails."""
    out, i, j, changed = [], 0, 0, False
    while i < len(bl) or j < len(pcl):
        if i < len(bl) and j < len(pcl) and same_letter(bl[i], pcl[j].letter):
            out.append(Cluster(bl[i], pcl[j].marks))
            i, j = i + 1, j + 1
            continue
        if i < len(bl) and bl[i] in "וי" and out:
            prev = out[-1]
            if bl[i] == "ו" and QUBUTS in prev.marks:
                prev.marks.discard(QUBUTS)
                out.append(Cluster("ו", {DAGESH}))
            elif bl[i] == "ו" and HOLAM in prev.marks:
                prev.marks.discard(HOLAM)
                out.append(Cluster("ו", {HOLAM}))
            elif bl[i] == "י" and (prev.marks & {HIRIQ, TSERE} or prev.letter == "י"):
                out.append(Cluster("י"))
            else:
                return None
            i, changed = i + 1, True
            continue
        if j < len(pcl) and pcl[j].letter in "וי" and out:
            c, prev = pcl[j], out[-1]
            if c.letter == "ו" and c.marks == {HOLAM} and not prev.marks & VOWELS:
                prev.marks.add(HOLAM)
            elif c.letter == "ו" and c.marks == {DAGESH} and not prev.marks & VOWELS:
                prev.marks.add(QUBUTS)
            elif c.letter == "י" and not c.marks & (VOWELS | {DAGESH}) and prev.marks & {HIRIQ, TSERE}:
                pass
            else:
                return None
            j, changed = j + 1, True
            continue
        return None
    return out if changed else None


def adapt(base_word: str, pcl: list):
    """A starting point for a reviewer: the marks of a similar word on whatever letters it shares.

    Unlike `transfer` this guesses, so its result is only ever offered as a choice."""
    bl = letters(base_word)
    a, b = final_to_regular(bl), final_to_regular("".join(c.letter for c in pcl))
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if sm.ratio() < 0.6:
        return None
    marks = [set() for _ in bl]
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or op == "replace" and i2 - i1 == j2 - j1:
            for i, j in zip(range(i1, i2), range(j1, j2)):
                marks[i] = set(pcl[j].marks)
    return render(base_word, [Cluster(ch, m) for ch, m in zip(bl, marks)])


def split_join(pcl: list, shel_len: int = 2):
    """Split `שֶׁלְּX` into the clusters for `של` and for X, as two separate words.

    Returns (shel clusters, rest clusters, has_article) or None if it can't be split:
    `shel_len` is the number of letters of the Base word (`של` = 2, `בשל` = 3).
    A lamed with sheva splits cleanly; with hiriq it gives its sheva back to X (`שֶׁלִּירֻבַּעַל` →
    `יְרֻבַּעַל`); with patah/qamats it hides an article (the article's doubling dagesh is removed
    from X). Anything else doesn't split."""
    if len(pcl) <= shel_len:
        return None
    head = [c.copy() for c in pcl[: shel_len - 1]]
    lamed = pcl[shel_len - 1]
    rest = [c.copy() for c in pcl[shel_len:]]
    vowel = lamed.marks & VOWELS
    if vowel == {SHEVA} or not vowel:
        article = False
    elif vowel == {HIRIQ}:
        # שֶׁלִּשְׁמוּאֵל, שֶׁלִּירֻבַּעַל: the hiriq comes from the next letter's sheva.
        article = False
        if not rest[0].marks & VOWELS:
            rest[0].marks.add(SHEVA)
    elif vowel <= {PATAH, QAMATS}:
        article = True
        if rest[0].letter not in BEGEDKEFET:
            rest[0].marks.discard(DAGESH)
    else:
        return None
    if rest[0].letter in BEGEDKEFET:
        rest[0].marks.add(DAGESH)  # dagesh lene at the start of a separate word after של
    return head + [Cluster("ל")], rest, article
