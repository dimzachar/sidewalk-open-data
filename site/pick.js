/* What the pages /homes, /duel and /compare (my-street.js) share: the box in which a visitor types a street, as on the map (towns.js), and how the files in homes/ are read.
   scripts/build_homes.py says how those files are laid out. Nothing that is typed leaves the browser. */
const Pick = (() => {
  const SHOWN = 12;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`);
  const line = (d, from = 0) => { const xy = []; for (let i = from, x = 0, y = 0; i < d.length; i += 2) (x += d[i]), (y += d[i + 1]), xy.push([x / 1e6, y / 1e6]); return xy; };
  /** What a width says about a limit: none, narrow, wide, open when its class lies across the limit, or null where nothing is known. */
  function judge(w, limit) {
    if (!w) return null;
    const [figure, least, most] = w;
    if (figure === 'none') return 'none';
    if (figure !== 'class') return least < limit ? 'narrow' : 'wide'; // a sidewalk in metres counts by its narrowest point
    return most !== null && most <= limit ? 'narrow' : least !== null && least >= limit ? 'wide' : 'open';
  }
  const LETTER = 1.5; // metres: up to here the map has a letter to the municipality about a street ("needs": "narrow" in features.js)
  /** The rows of a town's file in homes/, as whole-street.js reads them. names: those of the town that come in a file of their own. */
  const rows = (t, names) => t.rows.map(([id, name, part, long, left, right, foot, at, rebuilt]) => ({ id, rebuilt, street_name: names[id] ?? t.names[name], part, length_m: long, sides: [left, right], foot, xy: line(at) }));
  const middle = xy => { const [a, b] = xy.length > 2 ? [xy[(xy.length - 1) >> 1], xy[((xy.length - 1) >> 1) + 1]] : xy; return [0, 1].map(i => +((a[i] + b[i]) / 2).toFixed(5)); };
  /** Where the map opens the worst stretch among these rows, with its letter to the municipality when a sidewalk is missing or narrow there, or when no width of these rows is known. t: the town's file. */
  function letter(t, town, rows, lang) {
    const says = t.widths.map(w => judge(w, LETTER)), bad = r => (r.foot || r.rebuilt ? 0 : r.sides.filter(w => ['none', 'narrow'].includes(says[w])).length * r.length_m);
    const beside = rows.filter(r => !r.foot), r = (beside.length ? beside : rows).reduce((x, y) => (bad(y) > bad(x) ? y : x)), unknown = beside.length > 0 && beside.every(r => !r.rebuilt && r.sides.every(w => !w)); // the parts on foot have no sidewalk to write about
    return `${lang === 'el' ? '/el' : '/'}#${town}${r.part ? `-${r.part}` : ''}/${encodeURIComponent(r.id)}/${middle(r.xy).reverse().join()}${bad(r) || unknown ? '/write' : ''}`;
  }
  const { plain, sound, words } = Towns;
  /** Loads a script that this page does not name. It may bring its texts into TEXT, which only the map has already. */
  const bring = file => { self.TEXT ??= {}; return arrived(file, () => new Promise((done, no) => document.head.append(Object.assign(document.createElement('script'), { src: file, onload: done, onerror: no })))); };
  /** The names that the box looks through. get: fetches a file, once. marks: whether stations, squares and other well-known places (landmarks.js) are found too. Without their file the rest is. */
  function names(get, towns, marks) {
    const all = Find.names({ get, plain, sound, words }), { load, ready } = all; let sights = marks ? undefined : null, coming;
    const more = () => (coming ||= Promise.all([get('landmarks.json'), bring('/landmarks.js')]).catch(() => null)); // once, although every letter typed meanwhile asks for it
    return Object.assign(all, {
      titles: (a, wide) => (wide ? towns[a].in : Object.values(towns[a].name)), sights: () => sights, ready: () => ready() && sights !== undefined,
      async load() { const [x] = await Promise.all([sights === undefined && more(), load()]); if (sights === undefined) sights = x && Landmarks.names(x[0], all, { plain, words }); },
    });
  }

  const PAUSE = 400, FILE = '/guess.js'; // ms without a letter before the nearest names are looked for, as on the map
  let guessing;
  /** The file that finds the nearest names for "Did you mean". It is fetched when nothing was found, and brings its text into TEXT, which only the map has already. */
  const guesser = () => (guessing ||= bring(FILE).catch(e => { guessing = null; throw e; }));

  /** A search box: {box, msg, label}. box is the element, msg the line under it, and label() writes what is chosen into the field.
      id and label (HTML) of the field, and name for its list. W gives the page's texts. areas: whether neighbourhoods are offered too, or 'only' for no streets. near() is a town whose streets come first.
      all: for a box over a list that the page has already, instead of the names: all(typed) gives those that fit, each with its name, and all of them for nothing typed. hint is what an empty field says.
      where(o) says in HTML which town a street is in, shown() what is chosen, and choose(o) takes the street or neighbourhood that was picked. */
  function box({ id, label: title, name, W, lang, towns, names, areas, near, all, hint = '', where, shown, choose: take }) {
    const box = document.createElement('div'), titles = names?.titles;
    box.innerHTML = `<label for="${id}">${title}</label><div class="box"><input id="${id}" type="text" role="combobox" autocomplete="off" spellcheck="false" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list"${hint && ` placeholder="${esc(hint)}"`}><ul id="${id}-list" role="listbox" aria-label="${name}" hidden></ul></div><p class="msg s" role="status"></p>`;
    const input = box.querySelector('input'), list = box.querySelector('ul'), msg = box.querySelector('.msg');
    let found = [], active = -1, later, asked = 0;
    let coming = false, waiting = false; // whether the names are on their way, and whether Enter was pressed meanwhile
    const shut = () => { clearTimeout(later); list.hidden = true; active = -1; input.ariaExpanded = 'false'; input.removeAttribute('aria-activedescendant'); };
    const mark = i => {
      active = i; [...list.children].forEach((e, n) => (e.ariaSelected = String(n === i)));
      if (i < 0) return input.removeAttribute('aria-activedescendant');
      input.setAttribute('aria-activedescendant', list.children[i].id); list.children[i].scrollIntoView({ block: 'nearest' });
    };
    const label = () => { input.value = shown(); };
    // a message place reads out the same words again when they are written again, and it is written with every letter typed
    const tell = text => { if (msg.textContent !== text) msg.textContent = text; };
    async function choose(o) {
      if (o.missing) return location.assign(o.missing.town ? `/#${o.missing.town}` : `${lang() === 'el' ? '/el' : ''}/coverage#${encodeURIComponent(o.missing.page || o.missing.id)}`);
      shut(); if (matchMedia('(pointer:coarse)').matches) input.blur(); // puts the phone's keyboard away. A keyboard goes on from the field
      msg.textContent = W('loading');
      try { await take(o); if (msg.textContent === W('loading')) msg.textContent = ''; } catch (e) { msg.textContent = W('not_loaded'); console.error(e); }
    }
    async function offer() {
      const typed = input.value.trim(), turn = ++asked; coming = waiting = false; shut();
      if (all) {
        found = all(typed); fill();
        tell(found.length ? '' : W('none')); mark(typed && found.length ? 0 : -1); // with nothing typed none is marked, so that Enter chooses nothing by itself
        return;
      }
      if (typed.length < 2) return void tell('');
      if (!names.ready()) { tell(W('loading'));
        coming = true;
        try { await names.load(); } catch (e) { if (turn === asked) coming = waiting = false; console.error(e); msg.textContent = W('not_loaded'); return; }
        if (turn !== asked || input.value.trim() !== typed) return;
        coming = false; }
      const here = near(), only = areas === 'only', hits = only ? [] : names.search(typed, here, titles).streets, about = areas && typed.length > 2 ? names.around(typed, here, titles) : [], whole = about.filter(o => o.whole);
      const full = hits.filter(s => s.full), first = [...whole.slice(0, 5), ...full.slice(0, 5)], rest = [...hits.filter(s => !first.includes(s)), ...about.filter(o => !o.whole).slice(0, only ? SHOWN : 3)];
      const known = [...first, ...rest], marks = typed.length > 2 && names.sights?.()?.find(typed, here, titles); if (marks) Landmarks.put(known, marks, s => s.full);
      const lost = typed.length > 2 ? names.lost(typed, !known.length).slice(0, 1) : []; // a town that is not on the map comes first, because streets are named after it
      found = [...lost.map(o => ({ missing: o })), ...known].slice(0, SHOWN);
      fill();
      const town = Object.keys(towns).some(a => [typed, Towns.beforeRegion(typed, towns[a].in)].some(t => t && Towns.matches(t, titles(a)))); // also Χαλκίδα Εύβοιας
      tell(found.length ? '' : W(town ? 'only_town' : names.lacking() ? 'not_loaded' : 'none'));
      if (names.lacking()) names.load().then(() => { if (turn === asked && !names.lacking() && active < 1 && document.activeElement === input) offer(); }, () => {}); // asks again for the names that did not come
      mark(found.length ? 0 : -1);
      if (waiting) { waiting = false; if (found.length) return choose(found[0]); } // no guess is taken, as with Enter later on
      if (typed.length > 2 && !found.length && !town) later = setTimeout(nearest, PAUSE, typed);
    }
    /** Offers the nearest names, of what this box takes. None is marked, so Enter takes no guess for the answer. */
    async function nearest(typed) {
      try { await guesser(); } catch { return; } // then the line says that nothing was found, as before
      if (input.value.trim() !== typed || document.activeElement !== input || !list.hidden) return;
      const stock = names.stock(typed), guessed = Guess.near({ ...stock, streets: areas === 'only' ? [] : stock.streets, areas: areas ? stock.areas : [], whole: false }, near(), Object.keys(towns), titles);
      if (!guessed.length) return;
      found = guessed; fill(msg.textContent = Guess.lead(k => TEXT[k][lang()])); mark(-1);
    }
    /** Writes what was found into the list. lead stands above guesses. */
    function fill(lead) {
      list.innerHTML = found.map((o, i) => all ? `<li role="option" id="${id}-${i}" aria-selected="false">${esc(o.name)}</li>` : o.missing ? `<li role="option" id="${id}-${i}" aria-selected="false" data-missing="${o.missing.id}">${W('missing', { town: esc(o.missing.names[+(lang() === 'el')]) })}<span class="s"><u>${W('missing_why')}</u></span></li>` : `<li role="option" id="${id}-${i}" aria-selected="false" data-town="${o.town}" data-part="${o.part || ''}" data-name="${esc(o.area || o.street)}">${lang() === 'el' ? esc(o.area || o.street) : esc(o.en || latin(o.area || o.street))}${o.also && !o.kind ? ` (${esc(lang() === 'el' ? o.also : latin(o.also))})` : ''}<span class="s">${o.kind ? TEXT['landmark.'+o.kind][lang()] + ', ' : o.area ? W('hood') + ', ' : ''}${o.kind && o.next.length ? esc(o.next[+(lang() !== 'el')]) : where({ ...o, part: +o.part || 0 })}</span></li>`).join('');
      if (lead) list.dataset.lead = lead; else delete list.dataset.lead;
      list.hidden = !found.length; input.ariaExpanded = String(!!found.length);
    }
    input.oninput = offer; Towns.marked(input); input.onblur = () => { waiting = false; const said = msg.textContent; shut(); if (shown()) label(), Towns.released(() => { if (msg.textContent === said) msg.textContent = ''; }); };
    if (all) input.onclick = () => { if (list.hidden) offer(); };
    input.onkeydown = e => {
      if (all && list.hidden && e.key === 'ArrowDown') {
        e.preventDefault(); offer();
        if (active < 0 && found.length) mark(0);
        return;
      }
      if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && !list.hidden) e.preventDefault(), mark(active < 0 && e.key === 'ArrowUp' ? found.length - 1 : (active + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length);
      else if (e.key === 'Enter' && active >= 0) e.preventDefault(), choose(found[active]);
      else if (e.key === 'Enter' && coming && input.value.trim().length > 1) e.preventDefault(), (waiting = true);
      else if (e.key === 'Escape' && !list.hidden) e.preventDefault(), shut();
    };
    list.onmousedown = e => e.preventDefault(); // the field keeps the focus, so the list is still there for the click
    list.onclick = e => { const o = e.target.closest('li'); if (o) choose(found[[...list.children].indexOf(o)]); };
    label();
    return { box, msg, label };
  }
  return { line, judge, LETTER, rows, middle, letter, names, box };
})();
