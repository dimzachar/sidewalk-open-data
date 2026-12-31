/* "I can't pass here": a button in "What you can do" on the card of a street, and how often it was pressed for the whole street. The page fetches this file with the first street.
   - The number is of presses, and is called that everywhere: in a few words on the card, and in full on paper and in the letter. The page lets a browser press once for a street, and worker/cant-pass.ts counts a connection once a day.
     Nobody checks who presses, and nobody is asked why, or to measure anything.
   - Under LEAST presses no number is given out, and the button says so. A number is never made up, estimated or carried over from another street.
   - The number also stands in what a visitor sends or prints: the message of "Share this street", the letter to the municipality, and the report of the town. Nothing is sent from here.
   - A press is not the end: the letter to the municipality and a link for the neighbours are offered under it. That link ends in &ask, and whoever opens it finds the button
     at the top of the card, with a line that says why they got it. The one that is offered under the letter ends in &write, and opens the letter.
     The poster and the picture with proper sidewalks have links that end in &here: the button is on top there too, without a word about who sent the link. Nothing of this is stored or sent from here.
   - The numbers of a town come in one request, when its first street is opened, because requests to the Worker are limited. When they do not come, the page says nothing about them.
   - A street without a name is pressed by its place, and everything here says where it is: between which streets, or near which (nameless.js). Its spot stands in the place of the name.
   scripts/build_cant_pass.py says which stretches are one street. */
self.CantPass = (() => {
  const LEAST = 10, ROWS = 5;
  const card = document.getElementById('card'), numbers = {}, same = {};
  let street, T, part, sent, rows, again, spell;
  const once = (kept, town, url) => (kept[town] ||= fetch(url).then(r => { if (!r.ok) throw Error(url); return r.json(); }).catch(e => { delete kept[town]; throw e; }));
  const counts = town => once(numbers, town, `api/cant-pass?town=${town}`), shared = town => once(same, town, `cant-pass/${town}.json`);
  /** Which of the streets with this name p belongs to. '' when there is only one. */
  const spot = async p => p.block ? p.block.spot : Object.entries((await shared(p.settlement))[p.street_name] || {}).find(([, ids]) => ids.includes(p.id))?.[0] || '';
  /** What the presses are stored under beside the spot, and what a sentence calls the street. */
  const named = p => p.street_name || '', called = p => p.street_name || p.block.street(lang());
  const streets = () => import('./nameless.js');
  const say = (key, l, v = {}) => put(TEXT[key][l], l, v);
  const day = (iso, l) => (l === 'el' ? iso.split('-').reverse().join('/') : new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }));
  const lang = () => document.documentElement.lang;

  /** How often it was pressed for the street of p, as a sentence in language l, or '' while there are too few. */
  async function line(p, l = lang()) {
    if (!p.street_name && !p.block) return '';
    try {
      const at = await spot(p), row = (await counts(p.settlement)).find(r => r[0] === named(p) && r[1] === at);
      return row ? say('cant-pass.line', l, { n: row[2], day: day(row[3], l) }) : '';
    } catch { return ''; }
  }
  /** The same for a letter, with what the number means. */
  const said = async (p, l) => { const text = await line(p, l); return text && `${text} ${say('cant-pass.means', l)}`; };

  // the streets that were pressed in this browser
  const pressed = () => { try { return JSON.parse(localStorage.getItem('cannot_pass')) || []; } catch { return []; } };
  const keep = key => { try { localStorage.setItem('cannot_pass', JSON.stringify([...pressed(), key])); } catch { /* the server still counts a connection once a day */ } };

  /** The same key as it was before the name of the street was corrected, or nothing. */
  const before = async (p, at) => Object.entries((await shared(p.settlement))['|'] || {}).filter(([, name]) => name === named(p)).map(([old]) => [p.settlement, old, at].join('|'));
  const id = (p, at) => [p.settlement, named(p), at].join('|'), sending = {};

  async function show() {
    const p = street(), group = document.getElementById('street-act');
    if (!p || !group || document.getElementById('cant')) return;
    if (!p.street_name) {
      try {
        const file = await streets(), first = !p.block; if (first && !(await file.locate(p, rows()))) return;
        if (!group.isConnected || document.getElementById('cant')) return; // another card is open by now, or this one has its button
        if (first) again(p); // the letter is for this street too, now that it can say where it is
        file.tell(card, p, lang(), spell);
      } catch { return; }
    }
    const box = document.createElement('div'); box.id = 'cant';
    box.innerHTML = `<button id="cant-press">${T('cant-pass.button')}</button><p id="cant-msg" class="s" style="margin-top:6px" role="status">${T('cant-pass.lead', { n: LEAST })}</p>`;
    const [b, note] = box.children, asked = sent?.()?.[0] === p && sent()[1];
    if (asked === 'ask' || asked === 'here') { card.querySelector('.top+p').after(box); if (asked === 'ask') b.insertAdjacentHTML('beforebegin', `<p>${T('cant-pass.asked')}</p>`); box.className = 'asked'; } else group.lastElementChild.prepend(box);
    if (asked === 'write') { sent()[1] = null; write(); }
    const tell = key => (note.textContent = T(key, { n: LEAST }));
    b.onclick = () => press(p, b, tell);
    const key = await spot(p).then(at => id(p, at), () => null);
    if (!box.isConnected) return;
    // the card is drawn again, for example in another view, while a press for this street is on its way
    if (sending[key] && !b.disabled) settle(p, b, tell, sending[key]);
    const number = await line(p);
    if (!box.isConnected) return;
    if (number) tally(number);
    const old = key ? await before(p, key.slice(key.lastIndexOf('|') + 1)).catch(() => []) : [];
    if (!box.isConnected) return;
    // the numbers can come after a press: then press() has already said what became of it
    if (pressed().some(k => k === key || old.includes(k)) && !b.disabled) { b.disabled = true; tell('cant-pass.yours'); next(p, note); }
  }
  /** What can follow a press. The letter is only there for a street with a missing or narrow sidewalk (features/ask-town.js). In "What you can do" it already stands right below. */
  const letter = () => document.getElementById('feature-street-ask-town');
  function next(p, note) {
    if (document.getElementById('cant-next')) return;
    const box = document.createElement('div'); box.id = 'cant-next';
    box.innerHTML = `<div class="b">${note.closest('.asked') && letter()?.hidden === false ? `<button id="cant-write">${T('cant-pass.write')}</button>` : ''}<button id="cant-ask">${T('cant-pass.ask')}</button></div><p class="s" role="status"></p>`;
    note.after(box);
    const go = box.querySelector('#cant-write'); if (go) go.onclick = write;
    box.querySelector('#cant-ask').onclick = () => invite(p, box.lastElementChild, 'ask', 'cant-pass.message');
  }
  function write() {
    const e = letter(); if (!e || e.hidden) return;
    document.getElementById('street-act').open = e.open = true; e.scrollIntoView({ block: 'start' }); Folds.bring(e);
    e.querySelector('summary').focus({ preventScroll: true });
  }
  /** Hands a message with the link for neighbours to the visitor's own apps, or copies it. line says what became of it. then: what the link asks for, "ask" or "write". key: the text of the message. */
  async function invite(p, line, then, key) {
    const url = `${Share.link(p, part())}&${then}`, text = say(key, lang(), { street: called(p), town: Share.place(p, lang(), k => say(k, lang())) }); line.textContent = '';
    if (navigator.share) { try { return await navigator.share({ text: `${text}\n${url}` }); } catch (e) { if (e.name === 'AbortError') return; } }
    try { await navigator.clipboard.writeText(`${text}\n${url}`); line.textContent = T('cant-pass.copied'); } catch {
      line.innerHTML = `<label>${T('sharing.copy_by_hand')} <input readonly></label>`; const field = line.querySelector('input'); field.value = url; field.select();
    }
  }
  function tally(text) {
    const e = document.getElementById('cant-n') || document.createElement('p'); e.id = 'cant-n';
    e.innerHTML = `<b></b> <span class="s">${T('cant-pass.short')}</span>`; e.firstChild.textContent = text;
    document.getElementById('street-act').before(e);
  }
  const press = (p, b, tell) => settle(p, b, tell, spot(p).then(at => (sending[id(p, at)] ||= send(p, at).finally(() => delete sending[id(p, at)])), () => ({ says: 'cant-pass.failed' })));
  /** Sends one press. Gives what the visitor is told, and with ok that it was counted. */
  async function send(p, at) {
    try {
      const r = await fetch('api/cant-pass', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ town: p.settlement, street: named(p), spot: at }) });
      const a = await r.json();
      if (!r.ok) return { says: a.code === 'again' ? 'cant-pass.again' : a.code === 'full' ? 'cant-pass.full' : a.code === 'minute' ? 'refused.minute' : 'cant-pass.failed' };
      keep(id(p, at));
      const row = a.n && counts(p.settlement).catch(() => []).then(rows => { const old = rows.find(o => o[0] === named(p) && o[1] === at); if (old) old[2] = a.n; else rows.push([named(p), at, a.n, a.since]); });
      return { ok: true, says: a.n ? 'cant-pass.thanks' : 'cant-pass.thanks_few', n: a.n, since: a.since, row };
    } catch { return { says: 'cant-pass.failed' }; }
  }
  /** Shows on a card what becomes of a press: on the one where it was made, and on one that is drawn while it is on its way. */
  async function settle(p, b, tell, going) {
    b.disabled = true;
    const a = await going;
    if (!b.isConnected) return;
    tell(a.says);
    if (!a.ok) { b.disabled = false; return; }
    next(p, b.nextElementSibling);
    if (!a.n) return;
    await a.row;
    if (b.isConnected) tally(say('cant-pass.line', lang(), { n: a.n, day: day(a.since, lang()) }));
  }

  /** The most pressed streets among these stretches, as a section of the report of a town, or '' when there are none. */
  async function paper(town, rows, { T, lang, spell, table }) {
    let all, names;
    try { [all, names] = await Promise.all([counts(town), shared(town)]); } catch { return ''; }
    // the streets without a name are only asked for when one of them has presses. When they do not come, the report has the others
    const nameless = new Map(), own = new Set(rows.map(p => p.id));
    if (all.some(([name]) => !name)) try { const file = await streets(); for (const [name, at] of all) if (!name) { const b = await file.at(town, at); if (b?.ids.some(id => own.has(id))) nameless.set(at, b); } } catch { /* as said above */ }
    const ids = new Map(); for (const p of rows) if (p.street_name) (ids.get(p.street_name) || ids.set(p.street_name, new Set()).get(p.street_name)).add(p.id);
    const here = all.filter(([name, at]) => (name ? ids.has(name) : nameless.has(at)) && (!name || (!at || names[name]?.[at]?.some(id => ids.get(name).has(id))))).sort((a, b) => b[2] - a[2]).slice(0, ROWS);
    return here.length ? `<section id="paper-cant-pass"><h2>${T('cant-pass.paper')}</h2>${table([['', 'i'], [T('cant-pass.street')], [T('cant-pass.since')], [T('cant-pass.presses'), 'n']], here.map(([name, at, n, since], i) => [i + 1, `<b>${name ? spell(name) : nameless.get(at).title(lang, spell)}</b>`, day(since, lang), n]))}<p class="s">${T('cant-pass.means')} ${T('cant-pass.few', { n: LEAST })}</p></section>` : '';
  }

  return {
    line, said, paper, invite,
    /** open() gives the stretch that is open, district() the open part of its town, and link() the stretch that a link led to and what the link asks for, see share.js.
        page: rows() gives the stretches of the open part, again(p) fills the fold-outs of the card once more, and spell(name) writes a name as HTML. */
    start(open, words, district, link, page) { if (street) return; street = open; T = words; part = district; sent = link; ({ rows, again, spell } = page); new MutationObserver(show).observe(card, { childList: true }); show(); },
  };
})();
