(function () {
  'use strict';
  const D = JSON.parse(document.getElementById('data').textContent);
  const $ = id => document.getElementById(id);
  const nfc = s => s.normalize('NFC');
  const MARKS = /[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]/g;
  const strip = s => s.replace(MARKS, '');

  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    if (tag === 'button') e.type = 'button';
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k === 'onclick') e.addEventListener('click', v);
      else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
    }
    e.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
    return e;
  }
  /** A Hebrew word: letters in ink, nikkud in its own colour. */
  const he = text => el('span', {class: 'w' + (strip(text) === text ? ' none' : ''), lang: 'he', 'data-letters': strip(text)}, text);
  // ------------------------------------------------------------ the texts
  // Words are known by their position: W for the Base text, S (elements only) for the Pointed text.
  const W = D.words;
  const words = {};
  W.forEach(w => { w.word = strip(w.text); words[w.loc] = w; });
  const placeOf = {};
  D.places.forEach(p => p.words.forEach(k => { placeOf[k] = p; }));
  const S = [], B = [], N = [];

  // ------------------------------------------------------------ answers
  // location -> pointed form or 'bare'. Served pages send each one on; a page opened as a file keeps
  // them in the browser until they are downloaded.
  const KEY = 'tosefta-nikkud:' + D.name;
  const answers = {};
  const fileLines = D.file.split('\n').map(l => l.replace(/\r$/, '')).filter(l => l.trim());
  const inFile = {};
  fileLines.slice(1).filter(l => !l.startsWith('#')).forEach(l => {
    const c = l.split('\t').map(x => nfc(x.trim()));
    inFile[c[0]] = c[2];
  });
  if (!D.token) {
    try {
      const old = JSON.parse(localStorage.getItem(KEY)) || {};
      for (const loc in old) {
        const [word, pointed] = old[loc].split('\t');
        if (words[loc] && words[loc].word === word && inFile[loc] !== pointed) answers[loc] = pointed;
      }
    } catch (e) { /* private window */ }
  }

  const value = w => w.loc in answers ? (answers[w.loc] === 'bare' ? w.word : answers[w.loc]) : w.text;
  const isDone = p => p.words.every(k => W[k].loc in answers || W[k].corrected);

  let unsent = {}, sending = false, downloaded = true;
  function change(changes) { // location -> pointed | 'bare' | null (no answer)
    for (const loc in changes) {
      if (changes[loc] === null) delete answers[loc]; else answers[loc] = changes[loc];
      unsent[loc] = changes[loc] === null
        ? (inFile[loc] ? [words[loc].word, inFile[loc]] : null)
        : [words[loc].word, changes[loc]];
    }
    save();
  }
  async function save() {
    if (!D.token) {
      const keep = {};
      for (const loc in answers) keep[loc] = words[loc].word + '\t' + answers[loc];
      try { localStorage.setItem(KEY, JSON.stringify(keep)); } catch (e) { /* still in memory */ }
      downloaded = false;
      return savedState();
    }
    if (sending) return;
    sending = true;
    let ok = true;
    while (ok && Object.keys(unsent).length) {
      const batch = unsent;
      unsent = {};
      try {
        const r = await fetch('/answers', {method: 'POST', headers: {'X-Token': D.token}, body: JSON.stringify(batch)});
        ok = r.ok;
      } catch (e) { ok = false; }
      if (!ok) unsent = Object.assign(batch, unsent);
    }
    sending = false;
    savedState(ok);
  }
  function savedState(ok = true) {
    const s = $('saved'), n = Object.keys(answers).length;
    s.classList.toggle('bad', !ok);
    if (!ok) s.replaceChildren('Not saved. Is the tool still running? ', el('button', {onclick: save}, 'Try again'));
    else s.replaceChildren(...!D.token ? [] : [n ? 'Saved ' : '', el('a', {href: '/pointed.txt', target: '_blank'}, 'Pointed text')]);
    $('download').hidden = !!D.token || !n;
  }
  function download() {
    const kept = fileLines.length
      ? fileLines.filter((l, k) => !k || l.startsWith('#') || !(nfc(l.split('\t')[0].trim()) in answers))
      : ['location\tword\tpointed'];
    const text = kept.concat(Object.keys(answers).map(l => [l, words[l].word, answers[l]].join('\t'))).join('\n') + '\n';
    const a = el('a', {href: URL.createObjectURL(new Blob([text], {type: 'text/tab-separated-values'})), download: 'corrections.tsv'});
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    downloaded = true;
  }
  $('download').addEventListener('click', download);
  addEventListener('beforeunload', e => {
    if (D.token ? Object.keys(unsent).length : !downloaded) e.preventDefault();
  });

  function drawText() {
    const cell = (kind, units, out, word) => el('div', {class: kind + ' he', lang: 'he'}, units.flatMap(([before, t, stop, label]) => {
      const e = word(t, out.length);
      out.push(e);
      // Punctuation stays on the line of the word it follows.
      return [label && el('span', {class: 'label'}, label), before, stop ? el('span', {class: 'nb'}, e, stop) : e];
    }));
    const plain = t => el('span', {class: 't'}, t);
    let perek;
    $('rows').replaceChildren(...D.rows.flatMap(r => {
      const heading = r.perek !== perek && el('h2', {class: 'he', lang: 'he'}, `פרק ${r.perek}`);
      perek = r.perek;
      return [heading, el('div', {class: 'hal' + (r.check ? ' check' : '')}, r.lines.map(([base, pointed]) => el('div', {class: 'line'},
        cell('pointed', pointed, S, plain),
        cell('base', base, B, plain),
        cell('new', base, N, (t, k) => el('span', {class: 't', 'data-k': k, role: 'button', tabindex: k in placeOf ? 0 : -1})))))];
    }).filter(Boolean));
    W.forEach((w, k) => { if (w.vc) (N[k].closest('.nb') || N[k]).before(el('span', {class: 'vc'}, w.vc), ' '); });
    W.forEach((w, k) => drawWord(k));
  }
  function drawWord(k) {
    const w = W[k], p = placeOf[k];
    N[k].replaceChildren(he(value(w)));
    // Words that only stand next to a difference are part of the place, but not what it is about.
    const own = p && (w.differs || w.ask || p.words.length === 1 || !p.words.some(x => W[x].differs || W[x].ask));
    N[k].classList.toggle('open', !!own && !isDone(p));
    N[k].classList.toggle('gapless', !!own && !!w.ask);
  }
  const redraw = ks => { ks.forEach(k => { (placeOf[k] ? placeOf[k].words : [k]).forEach(drawWord); }); drawFilter(); drawGroups(); };

  // ------------------------------------------------------------ one place at a time
  let sel = null;      // {p: place or null, k: the word asked about, or null when it's about all of them}
  let draft = {};      // position -> pointed | 'bare', chosen but the place isn't answered yet
  let editor = null;   // {cs, i} while pointing letter by letter
  let filter = 'all';

  const shown = k => k in draft ? (draft[k] === 'bare' ? W[k].word : draft[k]) : value(W[k]);
  const inFilter = p => filter === 'all' || p.group === filter;
  const nextToAsk = p => p.words.find(k => W[k].ask && !(k in draft) && !(W[k].loc in answers));

  /** Where the reader is: the selected word, or the first one on screen. */
  function here() {
    if (sel) return sel.p ? sel.p.words[0] : sel.k;
    const k = N.findIndex(e => e.getBoundingClientRect().bottom > 110);
    return k < 0 || scrollY < 10 ? -1 : k - 1;
  }
  function step(dir) {
    const from = here();
    let list = D.places.filter(p => inFilter(p) && (dir < 0 || !isDone(p)));
    if (dir < 0) list = list.reverse();
    const p = list.find(q => dir > 0 ? q.words[0] > from : q.words[0] < from) || list[0];
    if (p) open(p); else close();
  }
  function open(p, k) {
    tab('text');
    draft = {}; editor = null;
    sel = {p, k: k !== undefined ? k : nextToAsk(p)};
    if (sel.k === undefined) sel.k = p.words.length === 1 ? p.words[0] : null;
    drawPop(true);
  }
  function openWord(k) {
    if (sel && sel.p && sel.p === placeOf[k]) { sel.k = k; editor = null; return drawPop(); }
    if (placeOf[k]) return open(placeOf[k], k);
    draft = {}; editor = null; sel = {p: null, k};
    drawPop();
  }
  function close() {
    if (sel) (sel.p ? sel.p.words : [sel.k]).forEach(drawWord);
    sel = null; editor = null; draft = {};
    light();
    if ($('pop')) $('pop').remove();
  }

  /** Mark the selection in all three texts. */
  function light(ks = []) {
    document.querySelectorAll('.lit,.on').forEach(e => e.classList.remove('lit', 'on', 'differs'));
    for (const k of ks) {
      const w = W[k];
      B[k].classList.add('lit'); N[k].classList.add('lit');
      if (w.src !== undefined) { S[w.src].classList.add('lit'); if (w.differs) S[w.src].classList.add('differs'); }
      (w.gap || []).forEach(i => S[i].classList.add('lit', 'differs'));
    }
  }

  function choose(pointed) {
    const {p, k} = sel;
    editor = null;
    if (!p) {
      const now = pointed === 'bare' ? W[k].word : pointed;
      if (now !== value(W[k])) save1({[k]: now === W[k].text ? null : pointed});
      return close();
    }
    draft[k] = pointed;
    const next = nextToAsk(p);
    if (next === undefined && !p.words.some(x => W[x].differs && !W[x].ask && !(x in draft))) return finish();
    sel.k = next === undefined ? null : next;
    N[k].replaceChildren(he(shown(k)));
    drawPop();
  }
  /** Save answers by position and offer to take them back. */
  function save1(now, label, more) {
    const ks = Object.keys(now).map(Number), before = {}, after = {};
    ks.forEach(k => { const loc = W[k].loc; before[loc] = loc in answers ? answers[loc] : null; after[loc] = now[k]; });
    change(after);
    redraw(ks);
    toast(label || el('span', {class: 'he'}, he(value(W[ks[0]]))), () => { change(before); close(); redraw(ks); }, more);
  }
  const keepAll = places => {
    const now = {};
    places.forEach(p => p.words.forEach(k => { const v = shown(k); now[k] = v === W[k].word ? 'bare' : v; }));
    return now;
  };
  /** Open places of the same kind that already have nikkud, so they can be kept in one go. */
  const keepable = places => places.filter(p => !isDone(p) && !p.words.some(k => W[k].ask));

  function finish() {
    const p = sel.p, untouched = p.words.every(k => shown(k) === W[k].text);
    const now = keepAll([p]);
    sel = null; draft = {};
    const like = p.group === 'article' && untouched ? keepable(D.places.filter(q => q.group === p.group && q !== p)) : [];
    save1(now, p.words.length > 1 && el('span', {class: 'he'}, he(value(W[p.words[0]])), ' …'),
      like.length && [`Keep ${like.length} more`, () => { close(); save1(keepAll(like), `Kept ${like.length}`); sel = {p, k: null}; step(1); }]);
    sel = {p, k: null};
    step(1);
  }

  let toastTimer;
  function toast(text, undo, more) {
    const t = $('toast');
    t.replaceChildren(el('span', null, text), el('button', {onclick: () => { t.hidden = true; undo(); }}, 'Undo'));
    if (more) t.append(el('button', {onclick: more[1]}, more[0]));
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, more ? 20000 : 6000);
  }

  function drawPop(scroll, focus) {
    if ($('pop')) $('pop').remove();
    const {p, k} = sel, at = k === null ? p.words[0] : k, ks = p ? p.words : [k];
    light(ks);
    N[at].classList.add('on');
    if (k !== null && !editor && !(W[k].options || []).length && shown(k) === W[k].word) startEditor(k);
    const src = [...new Set(ks.flatMap(x => [...(W[x].src === undefined ? [] : [W[x].src]), ...(W[x].gap || [])]))].sort((a, b) => a - b);
    const notes = [...new Set(ks.flatMap(x => W[x].notes || []))];
    const skip = p ? el('button', {class: 'end', onclick: () => step(1)}, 'Skip') : el('button', {class: 'end', onclick: close}, 'Close');
    const pop = el('div', {id: 'pop', class: 'he', role: 'dialog', 'aria-label': k === null ? 'Keep' : W[k].word},
      src.length > 0 && el('div', {class: 'src'}, src.map(i => S[i].textContent).join(' ')),
      k === null ? el('div', {class: 'acts', style: 'margin:0'}, el('button', {class: 'main', onclick: finish}, 'Keep'), skip)
        : editor ? drawEditor(k, skip) : drawChoices(k, skip),
      notes.length > 0 && el('div', {class: 'notes'}, notes.map(n => el('p', null, n))));
    const col = N[at].closest('.new');
    col.append(pop);
    if (getComputedStyle(pop).position === 'absolute') {
      pop.style.top = N[at].getBoundingClientRect().bottom - col.getBoundingClientRect().top + 8 + 'px';
    }
    if (scroll) {
      show('new');
      scrollTo({top: scrollY + N[at].getBoundingClientRect().top - innerHeight * .3, behavior: 'instant'});
    }
    const f = pop.querySelector(focus || (editor ? '[data-letter]' : '[aria-pressed=true], .choice, .main'));
    if (f) f.focus({preventScroll: true});
  }

  function drawChoices(k, skip) {
    const now = shown(k), bare = W[k].word;
    const options = (W[k].options || []).slice();
    if (now !== bare && !options.includes(now)) options.unshift(now);
    return [
      el('div', {class: 'choices'}, options.map(f => el('button', {class: 'choice', 'aria-pressed': String(f === now), onclick: () => choose(f)}, he(f)))),
      el('div', {class: 'acts'},
        el('button', {onclick: () => { startEditor(k); drawPop(); }}, 'Edit'),
        el('button', {onclick: () => choose('bare')}, 'No nikkud'), skip),
    ];
  }

  // ------------------------------------------------------------ pointing letter by letter
  const VOWELS = ['\u05b8', '\u05b7', '\u05b5', '\u05b6', '\u05b4', '\u05b9', '\u05bb', '\u05b0', '\u05b2', '\u05b1', '\u05b3'];
  const NAMES = {'\u05b8': 'qamats', '\u05b7': 'patah', '\u05b5': 'tsere', '\u05b6': 'segol', '\u05b4': 'hiriq', '\u05b9': 'holam',
    '\u05bb': 'qubuts', '\u05b0': 'sheva', '\u05b2': 'hataf patah', '\u05b1': 'hataf segol', '\u05b3': 'hataf qamats',
    '\u05bc': 'dagesh', '\u05c1': 'shin dot', '\u05c2': 'sin dot'};
  const ANY_VOWEL = new Set([...VOWELS, '\u05ba', '\u05c7']);
  const formOf = c => nfc(c.letter + [...c.marks].sort().join(''));
  const wordOf = cs => cs.map(formOf).join('');

  const isLetter = c => /[\u05d0-\u05ea]/.test(c.letter);

  function startEditor(k) {
    // Start from what is shown, or from the best suggestion.
    const now = shown(k), o = W[k].options || [], from = now !== W[k].word || !o.length ? now : o[0];
    const cs = [];
    for (const ch of from) {
      if (strip(ch) === '') cs[cs.length - 1].marks.add(ch); else cs.push({letter: ch, marks: new Set()});
    }
    editor = {cs, i: 0};
  }
  function drawEditor(k, skip) {
    const {cs, i} = editor, c = cs[i], bare = W[k].word;
    const press = m => {
      const had = c.marks.has(m);
      if (ANY_VOWEL.has(m)) ANY_VOWEL.forEach(v => c.marks.delete(v));
      if (m === '\u05c1' || m === '\u05c2') { c.marks.delete('\u05c1'); c.marks.delete('\u05c2'); }
      if (had) c.marks.delete(m); else c.marks.add(m);
      drawPop(false, `[data-mark="${m}"]`);
    };
    const sample = m => c.letter === 'ש' && m !== '\u05c1' && m !== '\u05c2'
      ? [m, ...[...c.marks].filter(x => x === '\u05c1' || x === '\u05c2')] : [m];
    const button = m => el('button', {'data-mark': m, title: NAMES[m], 'aria-label': NAMES[m], 'aria-pressed': String(c.marks.has(m)), onclick: () => press(m)},
      he(formOf({letter: c.letter, marks: sample(m)})));
    const result = wordOf(cs);
    return [
      el('div', {class: 'letters'}, cs.map((x, n) => isLetter(x)
        ? el('button', {'data-letter': n, 'aria-pressed': String(n === i), onclick: () => { editor.i = n; drawPop(false, `[data-letter="${n}"]`); }}, he(formOf(x)))
        : el('span', {class: 'tail'}, x.letter))),
      el('div', {class: 'marks'}, VOWELS.map(button), button('\u05bc'), c.letter === 'ש' && [button('\u05c1'), button('\u05c2')]),
      el('div', {class: 'acts'},
        el('button', {class: 'main', onclick: () => choose(result === bare ? 'bare' : result)}, result === bare ? 'No nikkud' : 'Use'),
        (W[k].options || []).length > 0 && el('button', {onclick: () => { editor = null; drawPop(); }}, 'Back'), skip),
    ];
  }

  // ------------------------------------------------------------ groups
  let group = (D.open[0] || D.settled[0] || {}).id, kind = D.open.length ? 'open' : 'settled';
  const placesIn = g => g.subs.flatMap(s => s.items).map(i => D.places[i]);
  const leftIn = g => placesIn(g).filter(p => !isDone(p)).length;

  function drawFilter() {
    const left = D.places.filter(p => !isDone(p)).length;
    $('filter').replaceChildren(
      el('option', {value: 'all'}, `Everything to review (${left})`),
      ...D.open.map(g => el('option', {value: g.id}, `${g.title} (${leftIn(g)})`)));
    $('filter').value = filter;
    $('next').disabled = !D.places.some(p => inFilter(p) && !isDone(p));
  }

  const text = (from, to) => W.slice(Math.max(0, from), to).map(value).join(' ');
  const context = (a, b) => [
    el('span', {class: 'before'}, el('span', null, text(a - 4, a))), null, el('span', {class: 'after'}, text(b + 1, b + 5))];

  function placeRow(p) {
    const ks = p.words, [before, , after] = context(ks[0], ks[ks.length - 1]);
    const src = [...new Set(ks.filter(k => W[k].differs || ks.length === 1).flatMap(k => W[k].src === undefined ? [] : [W[k].src])
      .concat(ks.flatMap(k => W[k].gap || [])))].sort((a, b) => a - b);
    return el('div', {class: 'use he', lang: 'he'}, before,
      el('span', {class: 'mid'}, el('button', {onclick: () => { filter = p.group; drawFilter(); open(p); }}, ks.flatMap((k, i) => [i ? ' ' : '', he(value(W[k]))]))),
      after, el('span', {class: 'theirs'}, src.map(i => S[i].textContent).join(' ') || '–'), el('span', {class: 'tick'}, isDone(p) ? '✓' : ''));
  }
  function wordRow(k) {
    const w = W[k], [before, , after] = context(k, k), now = value(w);
    const options = (w.options || []).includes(now) || !w.options ? w.options || [] : [now, ...w.options];
    return el('div', {class: 'use he', lang: 'he'}, before,
      el('span', {class: 'mid'}, el('button', {onclick: () => { tab('text'); openWord(k); drawPop(true); }}, he(now))), after,
      options.length > 1
        ? el('span', {class: 'pick'}, options.map(f => el('button', {'aria-pressed': String(f === now), onclick: () => {
          if (f !== now) save1({[k]: f === w.text ? null : f});
        }}, he(f))))
        : el('span', {class: 'theirs', style: 'color:var(--soft)'}, w.vc || (w.src === undefined ? '' : S[w.src].textContent)));
  }
  const keepButton = places => {
    const some = keepable(places);
    return some.length > 1 && some.length === places.filter(p => !isDone(p)).length && el('button', {class: 'keep', onclick: e => { e.preventDefault(); close(); save1(keepAll(some), `Kept ${some.length}`); }}, `Keep all ${some.length}`);
  };

  const unfolded = {};
  function drawGroups() {
    const item = (g, which) => {
      const n = which === 'open' ? leftIn(g) : g.subs.reduce((t, s) => t + s.items.length, 0);
      return el('button', {class: which, 'aria-current': g.id === group && which === kind && 'true', onclick: () => { group = g.id; kind = which; drawGroups(); scrollTo(0, 0); }},
        g.title, el('b', {class: !n && 'zero'}, which === 'open' && !n ? '✓' : n));
    };
    $('rail').replaceChildren(
      ...(D.open.length ? [el('h2', null, 'To review'), ...D.open.map(g => item(g, 'open'))] : []),
      el('h2', null, 'Automatic'), ...D.settled.map(g => item(g, 'settled')));
    const g = D[kind].find(x => x.id === group);
    if (!g) return;
    const row = i => kind === 'open' ? placeRow(D.places[i]) : wordRow(i);
    const labelled = g.subs.some(s => s.label);
    $('list').replaceChildren(
      el('div', {class: 'head'}, el('h2', null, g.title), kind === 'open' && keepButton(placesIn(g))),
      ...g.subs.map((s, n) => {
        if (!labelled) return el('div', null, s.items.map(row));
        const id = kind + group + n, isOpen = id in unfolded ? unfolded[id] : kind === 'open';
        // Rows are only built once they are looked at.
        const d = el('details', {class: 'sub', open: isOpen},
          el('summary', null, el('span', {class: 'he', dir: 'rtl'}, s.label || 'אחר'), el('span', {class: 'n'}, s.items.length)),
          isOpen && s.items.map(row));
        d.addEventListener('toggle', () => {
          unfolded[id] = d.open;
          if (d.open && d.childNodes.length === 1) d.append(...s.items.map(row));
        });
        return d;
      }));
  }

  // ------------------------------------------------------------ page
  function show(col) { $('text').dataset.show = col; }
  function tab(name) {
    document.querySelectorAll('.tab').forEach(t => { t.hidden = t.id !== name; });
    document.querySelectorAll('#tabs button').forEach(b => {
      if (b.dataset.tab === name) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
  }
  let textAt = 0;
  document.querySelectorAll('#tabs button').forEach(b => b.addEventListener('click', () => {
    if (b.dataset.tab === 'groups') { textAt = scrollY; tab('groups'); scrollTo(0, 0); } else { tab('text'); scrollTo(0, textAt); }
  }));
  document.querySelectorAll('#heads button').forEach(b => b.addEventListener('click', () => show(b.dataset.col)));
  $('next').addEventListener('click', () => { tab('text'); step(1); });
  $('prev').addEventListener('click', () => { tab('text'); step(-1); });
  $('filter').addEventListener('change', e => { filter = e.target.value; drawFilter(); close(); tab('text'); scrollTo(0, 0); step(1); });
  $('rows').addEventListener('click', e => { const t = e.target.closest('.new .t'); if (t) openWord(+t.dataset.k); });
  $('rows').addEventListener('keydown', e => {
    if (e.target.matches('.new .t') && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); openWord(+e.target.dataset.k); }
  });
  addEventListener('keydown', e => { if (e.key === 'Escape' && sel) close(); });
  addEventListener('resize', () => { if (sel) drawPop(); });
  if (D.problems.length) { $('problems').hidden = false; $('problems').append(...D.problems.map(p => el('li', null, 'corrections.tsv ' + p))); }

  drawText(); drawFilter(); drawGroups(); savedState();
  show('new'); tab('text');
})();
