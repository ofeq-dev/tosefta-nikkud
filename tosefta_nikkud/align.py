"""Pairing halakhot, and matching the words of the Base text with those of the Pointed text."""

import difflib
import re
from dataclasses import dataclass

from .hebrew import final_to_regular, is_abbreviation, is_acronym, letters
from .texts import FormatError


def skeleton(word: str) -> str:
    """Letters without vav/yod (which full spelling adds) and without final forms."""
    return "".join(ch for ch in final_to_regular(letters(word)) if ch not in "וי")


def plain(word: str) -> str:
    return final_to_regular(letters(word))


# ---------------------------------------------------------------- halakhah pairing


@dataclass
class Group:
    """Halakhot of the Base text paired with halakhot of the Pointed text (either side may be empty)."""

    base: list  # indices into the perek's Base halakhot
    pointed: list  # indices into the perek's Pointed halakhot
    shared: int = 0  # words matched between the two sides
    size: int = 0  # words on both sides together
    overridden: bool = False

    @property
    def ratio(self):
        return 2 * self.shared / self.size if self.size else 0.0


def pair_halakhot(base_hals, pointed_hals, override=None) -> list:
    """`base_hals`/`pointed_hals`: lists of (label, [word keys]). Returns ordered Groups."""
    bkeys, bown = [], []
    for i, (_, keys) in enumerate(base_hals):
        bkeys += keys
        bown += [i] * len(keys)
    pkeys, pown = [], []
    for j, (_, keys) in enumerate(pointed_hals):
        pkeys += keys
        pown += [j] * len(keys)
    votes = {}
    sm = difflib.SequenceMatcher(None, bkeys, pkeys, autojunk=False)
    for blk in sm.get_matching_blocks():
        for d in range(blk.size):
            key = (bown[blk.a + d], pown[blk.b + d])
            votes[key] = votes.get(key, 0) + 1

    def sizes(g):
        return sum(len(base_hals[i][1]) for i in g.base) + sum(len(pointed_hals[j][1]) for j in g.pointed)

    def finish(groups):
        for g in groups:
            g.shared = sum(votes.get((i, j), 0) for i in g.base for j in g.pointed)
            g.size = sizes(g)
        return groups

    if override is not None:
        return finish(_override_groups(base_hals, pointed_hals, override))

    # Strong links between halakhot, then merge into groups whose ranges don't overlap.
    comps = []
    for (i, j), v in votes.items():
        small = min(len(base_hals[i][1]), len(pointed_hals[j][1]))
        if v >= max(3, 0.15 * small):
            comps.append([i, i, j, j])
    merged = True
    while merged:
        merged = False
        comps.sort()
        out = []
        for c in comps:
            if out and (c[0] <= out[-1][1] or c[2] <= out[-1][3]):
                p = out[-1]
                out[-1] = [min(p[0], c[0]), max(p[1], c[1]), min(p[2], c[2]), max(p[3], c[3])]
                merged = True
            else:
                out.append(c)
        comps = out
    groups = []
    i = j = 0
    for b0, b1, p0, p1 in comps:
        while i < b0:
            groups.append(Group([i], []))
            i += 1
        while j < p0:
            groups.append(Group([], [j]))
            j += 1
        groups.append(Group(list(range(b0, b1 + 1)), list(range(p0, p1 + 1))))
        i, j = b1 + 1, p1 + 1
    groups += [Group([x], []) for x in range(i, len(base_hals))]
    groups += [Group([], [x]) for x in range(j, len(pointed_hals))]
    return finish(groups)


def _override_groups(base_hals, pointed_hals, override):
    bidx = {lab: i for i, (lab, _) in enumerate(base_hals)}
    pidx = {lab: j for j, (lab, _) in enumerate(pointed_hals)}
    groups, seen_b, seen_p = [], [], []
    for blabs, plabs in override:
        for lab in blabs:
            if lab not in bidx:
                raise FormatError(f"halakhot.tsv: Base text has no halakhah ({lab})")
        for lab in plabs:
            if lab not in pidx:
                raise FormatError(f"halakhot.tsv: Pointed text has no halakhah ({lab})")
        g = Group([bidx[x] for x in blabs], [pidx[x] for x in plabs], overridden=True)
        seen_b += g.base
        seen_p += g.pointed
        groups.append(g)
    if sorted(seen_b) != list(range(len(base_hals))) or seen_b != sorted(seen_b):
        raise FormatError("halakhot.tsv: every Base halakhah of the perek must appear once, in order")
    if sorted(seen_p) != list(range(len(pointed_hals))) or seen_p != sorted(seen_p):
        raise FormatError("halakhot.tsv: every Pointed halakhah of the perek must appear once, in order")
    return groups


# ---------------------------------------------------------------- word alignment

EXACT, COMPATIBLE, SIMILAR, UNRELATED, GAP, JOIN = 3.0, 2.0, 0.5, -1.5, -1.0, 4.5


def word_score(b: str, p: str, equivalences=frozenset()) -> float:
    """How well a Base word `b` matches a Pointed word `p` (letters of both)."""
    bp, pp = plain(b), plain(p)
    if bp == pp:
        return EXACT
    if is_acronym(b):
        return UNRELATED
    if is_abbreviation(b):
        bl = plain(b)
        if bl == "ה" and pp.endswith("יי") and len(pp) <= 3:
            return COMPATIBLE
        if pp.startswith(bl) or skeleton(p).startswith(skeleton(b)) and skeleton(b):
            return COMPATIBLE
        if len(bl) == 2 and pp.startswith(bl[0]) and bl[1] in "רה" and len(pp) > 2:
            return SIMILAR  # prefix + single-letter abbreviation, e.g. ור' / וְרַבִּי
        return UNRELATED
    if skeleton(b) == skeleton(p) or (letters(b), letters(p)) in equivalences:
        return COMPATIBLE
    if difflib.SequenceMatcher(None, bp, pp).ratio() >= 0.6:
        return SIMILAR
    return UNRELATED


SHEL = re.compile("^[ובכלמ]{0,2}של$")


def is_join(b1: str, b2: str, p: str) -> bool:
    """Base `של` (perhaps with a prefix: `בשל`, `ושל`) + word written as one word in the Pointed text (`שֶׁלְּמֹשֶׁה`)."""
    shel = plain(b1)
    if not SHEL.match(shel) or is_acronym(b2):
        return False
    rest = plain(p)
    if not rest.startswith(shel) or len(rest) <= len(shel):
        return False
    rest = rest[len(shel):]
    b2p = plain(b2)
    if is_abbreviation(b2):
        return rest.startswith(b2p)
    return rest == b2p or skeleton(rest) == skeleton(b2)


def align_words(base: list, pointed: list, equivalences=frozenset()) -> list:
    """Needleman-Wunsch over two word lists (strings). Returns ops in order:
    ('m', i, j) pair, ('j', i, j) base i and i+1 joined in pointed j, ('b', i) base only,
    ('p', j) pointed only."""
    n, m = len(base), len(pointed)
    NEG = float("-inf")
    score = [[NEG] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    score[0][0] = 0.0
    for i in range(n + 1):
        row, brow = score[i], back[i]
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best, how = NEG, None
            if i and j:
                s = score[i - 1][j - 1] + word_score(base[i - 1], pointed[j - 1], equivalences)
                if s > best:
                    best, how = s, "m"
            if i >= 2 and j and is_join(base[i - 2], base[i - 1], pointed[j - 1]):
                s = score[i - 2][j - 1] + JOIN
                if s > best:
                    best, how = s, "j"
            if i:
                s = score[i - 1][j] + GAP
                if s > best:
                    best, how = s, "b"
            if j:
                s = row[j - 1] + GAP
                if s > best:
                    best, how = s, "p"
            row[j], brow[j] = best, how
    ops = []
    i, j = n, m
    while i or j:
        how = back[i][j]
        if how == "m":
            ops.append(("m", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif how == "j":
            ops.append(("j", i - 2, j - 1))
            i, j = i - 2, j - 1
        elif how == "b":
            ops.append(("b", i - 1))
            i -= 1
        else:
            ops.append(("p", j - 1))
            j -= 1
    ops.reverse()
    return ops
