"""One run over a masekhet: pair, match, point, flag, correct, and write the output text."""

import collections
import glob
import os
import re
from dataclasses import dataclass, field

from . import align as A
from .hebrew import (
    GERESH, Cluster, clusters, has_vowels, is_abbreviation, is_acronym, letters, nfc, reading_key,
    render, strip_marks,
)
from .tables import (
    read_abbreviations, read_corrections, read_equivalences, read_halakhah_overrides,
)
from .texts import FormatError, read_base, read_pointed
from .transfer import split_join, transfer

# Reasons a word is flagged. Words flagged with a BARE reason are left unpointed.
BARE_REASONS = {
    "no-counterpart": "The word is missing from the Pointed text.",
    "different-word": "The Pointed text has a different word here.",
    "spelling-unresolved": "Same word, but the spelling difference doesn't fit the full-spelling rules.",
    "unknown-abbreviation": "Abbreviation not in data/abbreviations.tsv.",
    "unpointed-source": "The Pointed text leaves this word unpointed.",
    "join": "The Pointed text joins של to this word in a way that can't be split.",
}
POINTED_REASONS = {
    "homograph": "This spelling is pointed more than one way in the Pointed texts.",
    "neighbour-differs": "A neighbouring word differs between the two texts.",
    "follows-variant": "The Pointed text follows a variant of the note here.",
    "article": "The Pointed text reads של with the article (שֶׁלַּ…); pointed without it.",
    "abbreviation-mismatch": "The Pointed text's word is not one of this abbreviation's expansions.",
}
REASONS = {**BARE_REASONS, **POINTED_REASONS}

VGU = {"וגו", "וגומ"}
SINGLE_LETTER_PREFIXES = set("ובלשהמכד")


@dataclass
class Outcome:
    word: object  # texts.Word
    pointed: str = None  # output form; None = left bare
    status: str = ""
    flags: list = field(default_factory=list)
    counterpart: str = None  # the Pointed text's word, as written
    cp_clusters: list = None  # clusters the pointing came from
    homographs: list = field(default_factory=list)
    variant_sigla: list = field(default_factory=list)
    correction: object = None

    @property
    def text(self):
        return self.pointed if self.pointed is not None else self.word.text

    @property
    def open_flags(self):
        return [] if self.correction else self.flags


@dataclass
class PerekPairing:
    perek: str
    base_labels: list
    pointed_labels: list
    groups: list


@dataclass
class Result:
    name: str
    output: str
    outcomes: list  # every running word, in order
    pairings: list
    notes: list  # (Note, [(NoteWord, outcome index or None)])
    vc_count: int
    spelling: list  # outcomes pointed by the full-spelling rules
    abbreviation_candidates: dict  # abbreviation -> Counter of Pointed text words
    equivalence_candidates: collections.Counter
    correction_problems: list


def run(masekhet_dir, data_dir=None) -> Result:
    masekhet_dir = os.path.normpath(masekhet_dir)
    name = os.path.basename(masekhet_dir)
    data_dir = data_dir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(masekhet_dir))), "data")
    base = read_base(os.path.join(masekhet_dir, "vienna-lieberman.txt"))
    pointed = read_pointed(os.path.join(masekhet_dir, "menukad.txt"))
    abbreviations = read_abbreviations(os.path.join(data_dir, "abbreviations.tsv"))
    equivalences = frozenset(read_equivalences(os.path.join(data_dir, "equivalences.tsv")))
    corrections, correction_problems = read_corrections(os.path.join(masekhet_dir, "corrections.tsv"))
    overrides = read_halakhah_overrides(os.path.join(masekhet_dir, "halakhot.tsv"))
    readings = _reading_index(os.path.dirname(masekhet_dir), pointed)

    missing = [p.label for p in base.perakim if p.label not in pointed.perakim]
    extra = [lab for lab in pointed.perakim if lab not in {p.label for p in base.perakim}]
    if missing or extra:
        raise FormatError(
            f"{name}: perakim don't match (only in Base text: {missing or '-'}; "
            f"only in Pointed text: {extra or '-'})"
        )

    outcomes, pairings, notes_out = [], [], []
    inserts = []  # (offset, text)
    abbr_cands = collections.defaultdict(collections.Counter)
    equiv_cands = collections.Counter()

    for perek in base.perakim:
        phals = pointed.perakim[perek.label]
        groups = A.pair_halakhot(
            [(h.label, [A.skeleton(w.text) for w in h.words if not w.deleted]) for h in perek.halakhot],
            [(h.label, [A.skeleton(w.text) for w in h.words]) for h in phals],
            overrides.get(perek.label),
        )
        pairings.append(PerekPairing(perek.label, [h.label for h in perek.halakhot], [h.label for h in phals], groups))
        for g in groups:
            words = [w for i in g.base for w in perek.halakhot[i].words]
            pwords = [w for j in g.pointed for w in phals[j].words]
            outs = [Outcome(w) for w in words]
            live = [k for k, w in enumerate(words) if not w.deleted]
            ops = A.align_words([words[k].text for k in live], [p.text for p in pwords], equivalences)
            # Re-index ops onto all words (deleted words take no part in matching).
            ops = [(op[0], live[op[1]]) + op[2:] if op[0] in "mjb" else op for op in ops]
            _point_group(outs, words, pwords, ops, abbreviations, equivalences, inserts, abbr_cands, equiv_cands)
            _flag_homographs(outs, readings)
            outcomes += outs
            for i in g.base:
                for note in perek.halakhot[i].notes:
                    notes_out.append((note, perek.halakhot[i]))

    index_of = {id(o.word): k for k, o in enumerate(outcomes)}
    by_hal = collections.defaultdict(list)
    for o in outcomes:
        by_hal[(o.word.perek, o.word.halakhah)].append(o)

    # Notes: map lemmas to running words, flag where the Pointed text follows a variant.
    mapped_notes = []
    for note, hal in notes_out:
        hal_outs = by_hal[(hal.perek, hal.label)]
        mapping = _map_lemma(note, hal_outs)
        mapped_notes.append((note, [(lw, index_of[id(hal_outs[r].word)] if r is not None else None) for lw, r in mapping]))
        _flag_followed_variant(note, mapping, hal_outs)

    # Corrections.
    unused = dict(corrections)
    for o in outcomes:
        c = corrections.get(o.word.id)
        if not c:
            continue
        del unused[o.word.id]
        if c.word != o.word.text:
            correction_problems.append(
                f"line {c.line}: {c.location} is {o.word.text}, not {c.word} (stale correction, skipped)"
            )
            continue
        o.correction = c
        o.pointed = c.pointed or None
    for c in unused.values():
        correction_problems.append(f"line {c.line}: no word at {c.location}")

    # Build the output.
    edits = []
    for o in outcomes:
        if o.pointed is not None and o.pointed != o.word.text:
            edits.append((o.word.start, o.word.end, o.pointed))
    for note, mapping in mapped_notes:
        edits += _point_note(note, mapping, outcomes, abbreviations, equivalences, abbr_cands)
    output = _apply(base.raw, edits, inserts)
    _check_output(base.raw, output, outcomes)

    return Result(
        name, output, outcomes, pairings, mapped_notes, len(inserts),
        [o for o in outcomes if o.status == "spelling" and o.pointed],
        dict(abbr_cands), equiv_cands, correction_problems,
    )


# ---------------------------------------------------------------- pointing the running text


def _point_group(outs, words, pwords, ops, abbreviations, equivalences, inserts, abbr_cands, equiv_cands):
    consumed = set()  # op indices of pointed-only words that are expected (verse completions etc.)

    # Verse completions: Pointed words around a Base וגו' that the Base text cut short.
    op_of = {}
    for k, op in enumerate(ops):
        if op[0] in "mb":
            op_of[op[1]] = k
        elif op[0] == "j":
            op_of[op[1]] = op_of[op[1] + 1] = k
    for i, w in enumerate(words):
        if w.deleted or A.plain(w.text) not in VGU or i not in op_of:
            continue
        k = op_of[i]
        js = []
        if ops[k][0] == "m" and A.plain(pwords[ops[k][2]].text) not in VGU:
            js.append(ops[k][2])
            ops[k] = ("b", i)
        a = k - 1
        while a >= 0 and ops[a][0] == "p":
            js.append(ops[a][1])
            consumed.add(a)
            a -= 1
        a = k + 1
        while a < len(ops) and ops[a][0] == "p":
            js.append(ops[a][1])
            consumed.add(a)
            a += 1
        if js:
            text = " ".join(pwords[j].text for j in sorted(js))
            inserts.append((w.attach, f"<vc>{text}</vc> "))
        outs[i].status = "vgu"

    # Pointed-only words next to an acronym are its expansion (אע"פ / אַף עַל פִּי).
    for k, op in enumerate(ops):
        if op[0] == "p":
            for d in (-1, 1):
                if 0 <= k + d < len(ops) and ops[k + d][0] in "mb" and is_acronym(words[ops[k + d][1]].text):
                    consumed.add(k)

    for i, w in enumerate(words):
        if w.deleted:
            outs[i].status = "deleted"

    for k, op in enumerate(ops):
        if op[0] == "m":
            i, j = op[1], op[2]
            if outs[i].status == "vgu":
                continue
            _point_word(outs[i], pwords[j].text, pwords[j].clusters, abbreviations, equivalences, abbr_cands, equiv_cands)
        elif op[0] == "j":
            i, j = op[1], op[2]
            split = split_join(pwords[j].clusters, len(letters(words[i].text)))
            if split is None:
                for x in (i, i + 1):
                    outs[x].status, outs[x].counterpart = "bare", pwords[j].text
                    outs[x].flags.append("join")
                continue
            shel, rest, article = split
            _point_word(outs[i], pwords[j].text, shel, abbreviations, equivalences, abbr_cands, equiv_cands)
            _point_word(outs[i + 1], pwords[j].text, rest, abbreviations, equivalences, abbr_cands, equiv_cands)
            if article:
                outs[i + 1].flags.append("article")
        elif op[0] == "b":
            o = outs[op[1]]
            if o.status in ("vgu", "deleted"):
                if o.status == "vgu":
                    _point_word(o, None, None, abbreviations, equivalences, abbr_cands, equiv_cands)
                    o.status = "vgu"
                continue
            _point_word(o, None, None, abbreviations, equivalences, abbr_cands, equiv_cands)

    # Neighbouring differences.
    def is_difference(k):
        op = ops[k]
        if op[0] == "p":
            return k not in consumed
        o = outs[op[1]]
        if op[0] == "b":
            return o.status not in ("vgu", "deleted", "acronym")
        if op[0] == "m":
            return "different-word" in o.flags
        return False

    for k, op in enumerate(ops):
        if op[0] not in "mj":
            continue
        near = [x for x in (k - 1, k + 1) if 0 <= x < len(ops)]
        if any(is_difference(x) for x in near):
            targets = [op[1]] if op[0] == "m" else [op[1], op[1] + 1]
            for i in targets:
                if outs[i].pointed and outs[i].status in ("exact", "spelling", "equivalence"):
                    outs[i].flags.append("neighbour-differs")


def _point_word(o, cp_text, cp_clusters, abbreviations, equivalences, abbr_cands, equiv_cands):
    w = o.word.text
    o.counterpart = cp_text
    o.cp_clusters = cp_clusters
    if is_acronym(w):
        o.status = "acronym"
        return
    if is_abbreviation(w):
        _point_abbreviation(o, abbreviations, abbr_cands)
        return
    if cp_clusters is None:
        o.status = "bare"
        o.flags.append("no-counterpart")
        return
    if not has_vowels(cp_clusters):
        o.status = "bare"
        o.flags.append("unpointed-source")
        return
    r = transfer(w, cp_clusters, equivalences)
    if r:
        o.pointed, o.status = r
        return
    o.status = "bare"
    cpl = "".join(c.letter for c in cp_clusters)
    if A.skeleton(w) == A.skeleton(cpl):
        o.flags.append("spelling-unresolved")
    else:
        o.flags.append("different-word")
        bl = letters(w)
        if len(bl) == len(cpl) and sum(a != b for a, b in zip(A.plain(bl), A.plain(cpl))) == 1:
            equiv_cands[(bl, cpl)] += 1


def _point_abbreviation(o, abbreviations, abbr_cands):
    w = o.word.text
    bl = letters(w)
    cpl = "".join(c.letter for c in o.cp_clusters) if o.cp_clusters else None
    if len(bl) == 1:
        o.status = "single"
        return
    entry = abbreviations.get(w) or abbreviations.get(w.replace("\u05f3", "'"))
    if entry:
        o.status = "abbreviation"
        o.pointed = entry.pointed if entry.pointed != w else None
        if cpl and not any(
            A.skeleton(cpl) == A.skeleton(e) or A.plain(cpl) == A.plain(letters(e)) for e in entry.expansions
        ):
            o.flags.append("abbreviation-mismatch")
        elif cpl is None and A.plain(w) not in VGU:
            o.flags.append("no-counterpart")
        return
    prefix, core = bl[:-1], bl[-1]
    if core in "רה" and set(prefix) <= SINGLE_LETTER_PREFIXES:
        # A prefix + a single-letter abbreviation: point only the prefix, from the Pointed text.
        rest = A.plain(cpl or "")[len(prefix):]
        if cpl and A.plain(cpl).startswith(A.plain(prefix)) and (
            rest.startswith(core) or (core == "ה" and rest == "יי")
        ):
            marks = [c.marks for c in o.cp_clusters[: len(prefix)]]
            o.pointed = render(w, [Cluster(ch, m) for ch, m in zip(prefix, marks)] + [Cluster(core)])
            o.status = "abbreviation"
            return
        o.status = "bare"
        o.flags.append("no-counterpart" if cpl is None else "different-word")
        return
    o.status = "bare"
    o.flags.append("unknown-abbreviation")
    abbr_cands[w][o.counterpart or "—"] += 1


def _reading_index(texts_dir, current):
    """letters -> set of distinct readings, over every Pointed text in texts/."""
    index = collections.defaultdict(set)
    words = [w for hals in current.perakim.values() for h in hals for w in h.words]
    for path in glob.glob(os.path.join(texts_dir, "*", "menukad.txt")):
        try:
            other = read_pointed(path)
        except FormatError:
            continue
        if other is not current:
            words += [w for hals in other.perakim.values() for h in hals for w in h.words]
    seen = set()
    for w in words:
        if has_vowels(w.clusters):
            key = reading_key(w.text)
            if (w.letters, key) not in seen:
                seen.add((w.letters, key))
                index[w.letters].add(w.text)
    # Distinct readings per spelling (reading_key collapses non-distinctive differences).
    return {k: sorted(v) for k, v in index.items() if len({reading_key(x) for x in v}) > 1}


def _flag_homographs(outs, readings):
    for o in outs:
        if o.pointed and o.status in ("exact", "spelling", "equivalence") and o.counterpart:
            lets = letters(o.counterpart)
            if o.cp_clusters is not None and lets in readings:
                o.flags.append("homograph")
                o.homographs = readings[lets]


# ---------------------------------------------------------------- notes


def _map_lemma(note, hal_outs):
    """[(NoteWord, index into hal_outs or None)] for the lemma's words."""
    out, r, searching = [], note.word_index, False
    ok = True
    for lw in note.lemma:
        if lw is None:
            searching = True
            continue
        found = None
        if ok:
            if searching:
                for k in range(r, min(r + 60, len(hal_outs))):
                    if hal_outs[k].word.text == lw.text:
                        found = k
                        break
            elif r < len(hal_outs) and hal_outs[r].word.text == lw.text:
                found = r
        if found is None:
            ok = False
        else:
            r = found + 1
            searching = False
        out.append((lw, found))
    return out


def _variant_key(words):
    return "".join(A.skeleton(w) for w in words)


def _flag_followed_variant(note, mapping, hal_outs):
    idx = [r for _, r in mapping if r is not None]
    if not idx or len(idx) != len(mapping):
        return
    span = range(idx[0], idx[-1] + 1)
    lemma_words = [hal_outs[k].word.text for k in span]
    cps = []
    for k in span:
        o = hal_outs[k]
        if o.counterpart is None:
            continue
        if not cps or cps[-1] != o.counterpart:  # a join gives two words one counterpart
            cps.append(o.counterpart)
    cp_key = _variant_key(cps)
    lemma_key = _variant_key(lemma_words)
    if not cp_key or cp_key == lemma_key:
        return
    for v in note.variants:
        vwords = [w.text for w in v.words]
        if not vwords or vwords == ["ח'"]:
            continue
        vkey = _variant_key(vwords)
        if vkey == lemma_key:
            continue
        if any(is_abbreviation(x) for x in lemma_words) and vkey.startswith(
            _variant_key([x.rstrip("'" + GERESH) for x in lemma_words])
        ):
            continue  # the variant just writes out the lemma's abbreviation
        if vkey == cp_key:
            for k in range(max(0, span[0] - 1), min(len(hal_outs), span[-1] + 2)):
                o = hal_outs[k]
                if o.pointed and "follows-variant" not in o.flags:
                    o.flags.append("follows-variant")
                    o.variant_sigla = v.sigla
            return


def _point_note(note, mapping, outcomes, abbreviations, equivalences, abbr_cands):
    edits = []
    lemma = []
    for lw, k in mapping:
        if k is None:
            continue
        o = outcomes[k]
        lemma.append((lw, o))
        if o.pointed and strip_marks(o.pointed) == lw.text:
            edits.append((lw.start, lw.end, o.pointed))
    if not lemma:
        return edits
    for v in note.variants:
        if not v.words:
            continue
        ops = A.align_words([w.text for w in v.words], [o.word.text for _, o in lemma], equivalences)
        for op in ops:
            if op[0] != "m":
                continue
            vw, o = v.words[op[1]], lemma[op[2]][1]
            text = _point_variant_word(vw.text, o, abbreviations, equivalences)
            if text and text != vw.text:
                edits.append((vw.start, vw.end, text))
    return edits


def _point_variant_word(v, o, abbreviations, equivalences):
    if is_acronym(v) or len(letters(v)) <= 1:
        return None
    if is_abbreviation(v):
        entry = abbreviations.get(v)
        return entry.pointed if entry else None
    if o.pointed and A.skeleton(v) == A.skeleton(o.word.text) and not is_abbreviation(o.word.text):
        r = transfer(v, clusters(o.pointed), equivalences)
        if r:
            return r[0]
    if o.cp_clusters and has_vowels(o.cp_clusters):
        r = transfer(v, o.cp_clusters, equivalences)
        if r:
            return r[0]
    return None


# ---------------------------------------------------------------- output


def _apply(raw, edits, inserts):
    for a, b, text in edits:
        if strip_marks(text) != raw[a:b]:
            raise AssertionError(f"edit at {a} changes letters: {raw[a:b]!r} -> {text!r}")
    changes = [(a, b, t) for a, b, t in edits] + [(a, a, t) for a, t in inserts]
    changes.sort(key=lambda c: (c[0], c[1]))
    out, pos = [], 0
    for a, b, t in changes:
        if a < pos:
            raise AssertionError(f"overlapping edits at {a}")
        out.append(raw[pos:a])
        out.append(t)
        pos = b
    out.append(raw[pos:])
    return nfc("".join(out))


VC = re.compile(r"<vc>[^<]*</vc> ")


def unpoint(output: str) -> str:
    """The output with its additions removed: what must equal the Base text."""
    return strip_marks(VC.sub("", output))


def _check_output(raw, output, outcomes):
    if unpoint(output) != nfc(raw):
        a, b = unpoint(output), nfc(raw)
        k = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
        raise AssertionError(f"output differs from the Base text near offset {k}: {a[k-40:k+40]!r}")
    for o in outcomes:
        if not o.status:
            raise AssertionError(f"{o.word.id} {o.word.text} was neither pointed nor flagged")
        if o.pointed is None and not o.flags and not o.correction and o.status not in (
            "acronym", "single", "deleted", "vgu", "abbreviation"
        ):
            raise AssertionError(f"{o.word.id} {o.word.text} left bare without a flag")
