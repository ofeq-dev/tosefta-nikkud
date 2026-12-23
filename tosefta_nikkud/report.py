"""The review report: one HTML page per masekhet."""

import collections
import html
import re

from .pipeline import BARE_REASONS, REASONS

CONTEXT = 7


def _e(s):
    return html.escape(s or "", quote=True)


def _note_text(raw):
    t = re.sub(r"<big>(.*?)</big>", r"⟨\1⟩", raw, flags=re.S)
    t = re.sub(r"<b>(.*?)</b>", r"\1", t, flags=re.S)
    t = re.sub(r"<small>(.*?)</small>", r"\1", t, flags=re.S)
    return re.sub(r"<[^>]+>", "", t).strip()


def build(result) -> str:
    outs = result.outcomes
    by_hal = collections.defaultdict(list)
    for k, o in enumerate(outs):
        by_hal[(o.word.perek, o.word.halakhah)].append(k)
    notes_for = collections.defaultdict(list)
    for note, mapping in result.notes:
        for _, k in mapping:
            if k is not None:
                notes_for[k].append(note)

    flagged = [k for k, o in enumerate(outs) if o.flags]
    open_count = sum(1 for k in flagged if not outs[k].correction)
    bare_flagged = sum(1 for o in outs if o.flags and o.pointed is None and not o.correction)
    pointed_count = sum(1 for o in outs if o.pointed)
    reason_counts = collections.Counter(r for k in flagged if not outs[k].correction for r in outs[k].flags)

    parts = [HEAD.replace("{title}", _e(result.name))]
    parts.append(f'<header><h1>{_e(result.name)}</h1><p class="sub">Review report</p></header>')

    # Summary
    parts.append('<section><h2>Summary</h2><div class="stats">')
    for label, value in [
        ("words in the running text", len(outs)),
        ("pointed", pointed_count),
        ("flags to review", open_count),
        ("left bare and flagged", bare_flagged),
        ("verse completions", result.vc_count),
        ("corrections applied", sum(1 for o in outs if o.correction)),
    ]:
        parts.append(f'<div class="stat"><b>{value}</b><span>{label}</span></div>')
    parts.append("</div>")
    if result.correction_problems:
        parts.append('<div class="warn"><b>corrections.tsv problems</b><ul>')
        parts += [f"<li>{_e(p)}</li>" for p in result.correction_problems]
        parts.append("</ul></div>")
    parts.append("</section>")

    # Halakhah pairing
    parts.append('<section><h2>Halakhah pairing</h2><p class="hint">Base halakhot paired with Pointed '
                 'halakhot by shared words. Rows needing a look are highlighted; override with '
                 '<code>halakhot.tsv</code>.</p><div class="scroll"><table class="pairing"><tr><th>Perek</th>'
                 '<th>Base</th><th>Pointed</th><th>Shared words</th><th></th></tr>')
    for p in result.pairings:
        for g in p.groups:
            bl = [p.base_labels[i] for i in g.base]
            pl = [p.pointed_labels[j] for j in g.pointed]
            ok = len(bl) == 1 and bl == pl and g.ratio >= 0.5
            note = "override" if g.overridden else ("" if ok else "check")
            parts.append(
                f'<tr class="{"" if ok else "hl"}"><td>{_e(p.perek)}</td><td>{_e(", ".join(bl) or "—")}</td>'
                f'<td>{_e(", ".join(pl) or "—")}</td><td>{g.ratio:.0%}</td><td>{note}</td></tr>'
            )
    parts.append("</table></div></section>")

    # Flags
    parts.append('<section><h2>Flags</h2><div class="filters" id="filters">')
    for r, n in sorted(reason_counts.items(), key=lambda x: -x[1]):
        kind = "bare" if r in BARE_REASONS else "pointed"
        parts.append(
            f'<label class="chip {kind}" title="{_e(REASONS[r])}"><input type="checkbox" checked value="{r}"> '
            f"{r} <span>{n}</span></label>"
        )
    parts.append('<label class="chip"><input type="checkbox" id="show-resolved"> show corrected</label></div>')
    parts.append('<p class="hint">Copy a row\'s line into <code>corrections.tsv</code>, then edit its last '
                 'column to the pointing you want, or <code>bare</code>. Red reasons left the word bare; '
                 'amber ones pointed it but want a check.</p>')
    current = None
    for k in flagged:
        o = outs[k]
        hal = (o.word.perek, o.word.halakhah)
        if hal != current:
            if current is not None:
                parts.append("</div>")
            current = hal
            parts.append(f'<div class="hal"><h3>Perek {_e(hal[0])}, halakhah {_e(hal[1])}</h3>')
        ks = by_hal[hal]
        pos = ks.index(k)
        before = " ".join(outs[x].text for x in ks[max(0, pos - CONTEXT):pos])
        after = " ".join(outs[x].text for x in ks[pos + 1:pos + 1 + CONTEXT])
        line = f"{o.word.id}\t{o.word.text}\t{o.pointed or 'bare'}"
        reasons = "".join(
            f'<span class="chip {"bare" if r in BARE_REASONS else "pointed"}" title="{_e(REASONS[r])}">{r}</span>'
            for r in o.flags
        )
        extra = []
        if o.homographs:
            extra.append("readings seen: " + " · ".join(o.homographs))
        if o.variant_sigla:
            extra.append("follows ⟨" + " ".join(o.variant_sigla) + "⟩")
        for note in notes_for.get(k, []):
            extra.append("note: " + _note_text(note.raw))
        if o.correction:
            extra.append("corrected to: " + (o.correction.pointed or "bare"))
        parts.append(
            f'<div class="flag{" resolved" if o.correction else ""}" data-reasons="{" ".join(o.flags)}">'
            f'<div class="meta"><code class="loc">{_e(o.word.id)}</code>{reasons}</div>'
            f'<div class="ctx" dir="rtl" lang="he">{_e(before)} <mark>{_e(o.text)}</mark> {_e(after)}</div>'
            f'<div class="cmp" dir="rtl" lang="he"><span>Base: <b>{_e(o.word.text)}</b></span>'
            f'<span>Pointed text: <b>{_e(o.counterpart or "—")}</b></span></div>'
            + "".join(f'<div class="extra" dir="rtl" lang="he">{_e(x)}</div>' for x in extra)
            + f'<div class="tsv"><input readonly value="{_e(line)}" dir="ltr"><button type="button">copy</button></div>'
            "</div>"
        )
    if current is not None:
        parts.append("</div>")
    if not flagged:
        parts.append("<p>No flags.</p>")
    parts.append("</section>")

    # Spelling conversions
    parts.append(f'<section><details><summary><h2>Full-spelling conversions ({len(result.spelling)})</h2></summary>'
                 '<p class="hint">Pointed by the full-spelling rules; listed for a quick look, not flagged.</p>'
                 '<div class="scroll"><table><tr><th>Location</th><th>Output</th><th>Pointed text</th></tr>')
    for o in result.spelling:
        parts.append(f'<tr><td><code>{_e(o.word.id)}</code></td><td dir="rtl" lang="he">{_e(o.pointed)}</td>'
                     f'<td dir="rtl" lang="he">{_e(o.counterpart)}</td></tr>')
    parts.append("</table></div></details></section>")

    # Candidates
    parts.append('<section><h2>Candidates for <code>data/</code></h2>')
    parts.append('<h3>abbreviations.tsv</h3>')
    if result.abbreviation_candidates:
        parts.append('<div class="scroll"><table><tr><th>Abbreviation</th><th>Pointed text has</th></tr>')
        for a, c in sorted(result.abbreviation_candidates.items(), key=lambda x: -sum(x[1].values())):
            seen = " · ".join(f"{w} ×{n}" for w, n in c.most_common())
            parts.append(f'<tr><td dir="rtl" lang="he">{_e(a)}</td><td dir="rtl" lang="he">{_e(seen)}</td></tr>')
        parts.append("</table></div>")
    else:
        parts.append("<p>None.</p>")
    parts.append('<h3>equivalences.tsv</h3>')
    if result.equivalence_candidates:
        parts.append('<div class="scroll"><table><tr><th>Base</th><th>Pointed text</th><th>Times</th></tr>')
        for (a, b), n in result.equivalence_candidates.most_common():
            parts.append(f'<tr><td dir="rtl" lang="he">{_e(a)}</td><td dir="rtl" lang="he">{_e(b)}</td><td>{n}</td></tr>')
        parts.append("</table></div>")
    else:
        parts.append("<p>None.</p>")
    parts.append("</section>")
    parts.append(SCRIPT)
    return "\n".join(parts)


HEAD = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}: review report</title>
<style>
:root{--bg:#fbfaf7;--fg:#1f1d1a;--muted:#6b665e;--line:#e4e0d8;--card:#fff;--hl:#fff6dd;
--bare:#b3261e;--bare-bg:#fbe9e7;--pt:#8a5a00;--pt-bg:#fdf0d5;--mark:#ffe28a;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--bg:#171614;--fg:#ece8e1;--muted:#a19b91;--line:#34312c;
--card:#201e1b;--hl:#3a3220;--bare:#ff8a80;--bare-bg:#3d1d1a;--pt:#ffc66b;--pt-bg:#3a2d14;--mark:#6b5a1e;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;padding:24px 16px 64px;background:var(--bg);color:var(--fg);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:980px;margin-inline:auto}
[lang=he]{font-family:"SBL Hebrew","Ezra SIL","Taamey Frank CLM","Noto Serif Hebrew","Times New Roman",serif;font-size:1.25em}
h1{margin:0;font-size:1.6em}.sub{margin:0;color:var(--muted)}
h2{font-size:1.15em;margin:32px 0 8px}h3{font-size:1em;margin:20px 0 8px;color:var(--muted)}
section{border-top:1px solid var(--line);margin-top:24px}
.hint{color:var(--muted);font-size:.9em}
code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.88em}
.stats{display:flex;flex-wrap:wrap;gap:12px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;min-width:120px}
.stat b{display:block;font-size:1.4em}.stat span{color:var(--muted);font-size:.85em}
.warn{background:var(--bare-bg);border-radius:8px;padding:8px 14px;margin-top:12px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%}th,td{text-align:start;padding:4px 10px;border-bottom:1px solid var(--line)}
th{font-weight:600;color:var(--muted);font-size:.85em}
tr.hl td{background:var(--hl)}
.filters{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.chip{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:1px 10px;font-size:.82em;
border:1px solid var(--line);background:var(--card);white-space:nowrap}
.chip.bare{color:var(--bare);background:var(--bare-bg);border-color:transparent}
.chip.pointed{color:var(--pt);background:var(--pt-bg);border-color:transparent}
.chip span{opacity:.75}
.flag{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;margin:8px 0}
.flag.resolved{opacity:.55}
.meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.loc{margin-inline-end:6px}
.ctx{margin:6px 0;line-height:1.9}
mark{background:var(--mark);color:inherit;border-radius:3px;padding:0 2px}
.cmp{display:flex;flex-wrap:wrap;gap:18px;font-size:.95em}.cmp span{color:var(--muted)}.cmp b{color:var(--fg);font-weight:600}
.extra{color:var(--muted);font-size:.9em}
.tsv{display:flex;gap:6px;margin-top:6px}
.tsv input{flex:1;min-width:0;font:inherit;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.85em;
padding:3px 6px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg)}
.tsv button{font:inherit;font-size:.85em;padding:2px 10px;border:1px solid var(--line);border-radius:6px;
background:var(--card);color:var(--fg);cursor:pointer}
details summary{cursor:pointer}details summary h2{display:inline}
</style></head><body>"""

SCRIPT = """<script>
(function(){
  const boxes=[...document.querySelectorAll('#filters input[value]')];
  const showResolved=document.getElementById('show-resolved');
  function apply(){
    const on=new Set(boxes.filter(b=>b.checked).map(b=>b.value));
    document.querySelectorAll('.flag').forEach(f=>{
      const rs=f.dataset.reasons.split(' ');
      const vis=rs.some(r=>on.has(r)) && (showResolved.checked || !f.classList.contains('resolved'));
      f.hidden=!vis;
    });
    document.querySelectorAll('.hal').forEach(h=>{h.hidden=![...h.querySelectorAll('.flag')].some(f=>!f.hidden)});
  }
  boxes.forEach(b=>b.addEventListener('change',apply));
  if(showResolved) showResolved.addEventListener('change',apply);
  document.querySelectorAll('.tsv button').forEach(btn=>btn.addEventListener('click',()=>{
    const inp=btn.previousElementSibling; inp.select();
    try{navigator.clipboard.writeText(inp.value).then(()=>{btn.textContent='copied';setTimeout(()=>btn.textContent='copy',1200)})}
    catch(e){document.execCommand('copy')}
  }));
  apply();
})();
</script></body></html>"""
