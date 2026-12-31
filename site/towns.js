/* Choosing a town: a search box, which also finds streets, schools and health services (find.js), and a map of Greece with a mark for every town.
   Both are made from data/towns/<town>.json, so a new town needs nothing here. The names and places of all towns are in all-towns.json, which comes with the map of Greece,
   and otherwise after the town that a visitor opened. */
const Towns = (() => {
  const AREAS = 5; // neighbourhoods with the same name in many towns do not push the streets away
  const GREEK = 'αβγδεζηικλμνξοπρστυφω', LATIN = 'avgdeziiklmnxoprstyfo';
  // "Θεσ/νίκη" and "Κων/νου" are written so in names of streets too, and "Kon/nou" is how the page writes that in English. The same in scripts/ask_places.py and worker/places.ts. No (?<!, which older iPhones cannot read
  const SHORT = [[/(^|[^α-ω])θεσσ?[/.\s]+νικη/g, '$1θεσσαλονικη'], [/(^|[^a-z])thess?[/.\s]+niki/g, '$1thessaloniki'], [/(^|[^α-ω])αλεξ[/.\s]+πολη/g, '$1αλεξανδρουπολη'], [/(^|[^α-ω])κων[/.\s]+νου(?![α-ω])/g, '$1κωνσταντινου'], [/(^|[^α-ω])κων[/.\s]+πολ(?=[εη])/g, '$1κωνσταντινουπολ'],
    [/(^|[^a-z])kon[/.\s]+nou(?![a-z])/g, '$1konstantinou'], [/(^|[^a-z])kon[/.\s]+pol(?=[ei])/g, '$1konstantinoupol'], [/(^|[^α-ω])κων\/(ν?ο?|πο?λ?)$/, '$1κωνσταντιν'], [/(^|[^a-z])kon\/(n?o?|po?l?)$/, '$1konstantin']]; // the last two while it is being typed
  const ANY = /(θεσσ?|thess?|αλεξ|κων|kon)[/.\s]/; // no text without one of these has any of SHORT, and hardly any has: looking for all nine in every name made each letter typed slower
  const plain = s => { const so = s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ς/g, 'σ'); return ANY.test(so) ? SHORT.reduce((own, [from, to]) => own.replace(from, to), so) : so; };
  /** How a name sounds, so that Χανιά, Chania and Hania are one name, and so are Αιγάλεω, Aigaleo and Egaleo. */
  const sound = s => plain(s).replace(/θ/g, 'th').replace(/χ/g, 'h').replace(/ψ/g, 'ps').replace(/[α-ω]/g, c => LATIN[GREEK.indexOf(c)]).replace(/ch/g, 'h').replace(/c/g, 'k').replace(/ph/g, 'f').replace(/ks/g, 'x').replace(/o[uy]/g, 'u')
    .replace(/([ae])[uy]/g, '$1v').replace(/ai/g, 'e').replace(/[eo]i/g, 'i').replace(/y/g, 'i').replace(/nt/g, 'd').replace(/mp/g, 'b').replace(/n(?=[gxh])/g, 'g').replace(/gk/g, 'g').replace(/w/g, 'o').replace(/v/g, 'f').replace(/([a-z])\1+/g, '$1');
  const words = s => s.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
  // "Chania old town", "Kos harbour": said of a town, and no part of its name
  const GENERAL = new Set('old new town city centre center downtown harbour harbor port island beach of the παλια πολη κεντρο λιμανι νησι'.split(' '));
  const known = new Map(), split = n => known.get(n) ?? (known.set(n, [words(plain(n)), words(sound(n))]), known.get(n)); // the names of the towns, which every letter typed is compared with
  let asked, asking;
  /** Whether each typed word starts a word of one of the names. x is also a common way to type χ. */
  function matches(typed, names) {
    if (typed !== asked) asked = typed, asking = [...split(typed), words(sound(typed.replace(/x/gi, 'h')))], known.delete(typed);
    const starts = (q, n) => q.every(w => n.some(o => o.startsWith(w) || (w.length > 4 && o === w.replace(/n$/, '')))); // Iraklion is also Iraklio
    return names.some(n => { const [letters, sounds] = split(n); return starts(asking[0], letters) || starts(asking[1], sounds) || starts(asking[2], sounds); });
  }
  let whose, heard; // the text that beforeRegion() was last asked about, and its words with their sounds: it is asked for one town after the other
  const within = new Map(); // {the names of a town's regions: their words as they sound, also in "of Crete"}
  /** What is typed without the regions of a town that stand behind its name, or '' when there is none or nothing else. inside: their names, "in" in all-towns.json. It needs find.js. */
  function beforeRegion(typed, inside) {
    const of = within.get(inside) || new Set(inside.flatMap(n => Find.belongs(plain(n))).map(sound));
    within.set(inside, of);
    if (typed !== whose) whose = typed, heard = words(typed).map(w => [w, sound(w)]);
    const own = heard.filter(([, s], i) => !i || !of.has(s));
    return own.length < heard.length ? own.map(([w]) => w).join(' ') : '';
  }
  /** Marks closer than this many pixels become one, at the place of the first, so that every mark can be pressed. */
  function groups(points, reach) {
    const out = [];
    for (const p of points) {
      const g = out.find(g => Math.hypot(g[0].x - p.x, g[0].y - p.y) < reach);
      if (g) g.push(p); else out.push([p]);
    }
    return out;
  }

  let pressing = false;
  addEventListener('mousedown', () => (pressing = true), true);
  addEventListener('mouseup', () => (pressing = false), true);
  /** Marks all the text of a field again when the press on it is over. WebKit, the engine of iPhones, puts the caret back into the text at the end of the press, and what is typed was then added to the old name. */
  function markAgain(field) {
    const { value } = field;
    setTimeout(() => { if (document.activeElement === field && field.value === value && field.selectionStart === field.selectionEnd) field.select(); });
  }
  /** A field whose text is marked when somebody goes to it, so that what is typed replaces it. A second press puts the caret where one wants it. */
  function marked(field) {
    let first = false;
    field.addEventListener('pointerdown', () => { first = document.activeElement !== field; });
    field.addEventListener('focus', () => field.select());
    field.addEventListener('click', () => { if (first) markAgain(field); first = false; });
  }
  /** Takes away the line under a search box that is left, with clear(). When a press leaves the box, the line stays until that press has ended:
      otherwise what is below moves up under the finger or the mouse, and a button there never gets its press. A tap sends the same two events. */
  const released = clear => (pressing ? addEventListener('mouseup', () => setTimeout(clear), { once: true }) : clear());

  function panel({ script, everyTown, current, T, both, esc, get, fault, open, openStreet, openPlace, openArea }) {
    const $ = i => document.getElementById(i), box = $('town'), list = $('town-list');
    const name = a => T('area.'+a), planned = a => towns[a].widths !== 'today', kind = a => (planned(a) ? 'planned' : 'today'), only = a => T(towns[a].widths === 'property' ? 'town.property' : 'town.planned');
    let towns, sorted = {}; // {town: {at: [latitude, longitude], widths: "today", "planned" or "property", also: other names}}, when it has come
    // an English voice skips Greek letters, unless it is told that they are Greek
    const greek = s => (document.documentElement.lang !== 'el' && latin(s) !== s ? `<span lang="el">${esc(s)}</span>` : esc(s));
    // a message place reads out the same words again when they are written again, and this one is written with every letter typed
    const tell = text => { const e = $('town-none'); if (e.textContent !== text) e.textContent = text; };
    const all = () => (sorted[document.documentElement.lang] ||= Object.keys(towns).sort((a, b) => name(a).localeCompare(name(b), document.documentElement.lang)));
    /** The towns of the municipality with just that name, as Δήμος Πατρέων, or undefined. */
    const official = typed => { const of = known() && streets.whose(typed); return Array.isArray(of) ? of : undefined; };
    /** The towns that the typed words fit. When none does, those whose whole name, or another name such as "Salonica" or "Crete", is left without the words of GENERAL. */
    const cities = typed => {
      const fit = all().filter(a => matches(typed, both('area.'+a))), rest = fit.length ? '' : sound(words(plain(typed)).filter(w => !GENERAL.has(w)).join(' '));
      if (!rest) return fit;
      const called = official(typed) || all().filter(a => titles(a).some(n => sound(n) === rest));
      return called.length ? called : all().filter(a => { const name = bare(a, typed); return name && matches(name, both('area.'+a)); });
    };
    const load = async () => { towns ||= await everyTown(); }, ready = () => !!towns && known();
    const pick = async a => { misses?.chose(); shut(); if (current()) close(); if (matchMedia('(pointer:coarse)').matches) box.blur(); // puts the phone's keyboard away
      box.value = name(a); const there = await open(a); label(); if (there) arrive(a); };
    /** A keyboard and a screen reader go on from the headline of the town, unless the visitor is doing something else by now. */
    const arrive = a => { const e = document.activeElement; if (e === document.body || !e.checkVisibility() || (e === box && list.hidden && box.value === name(a))) $('ttl').focus({ preventScroll: true }); };
    // The names of the streets, from find.js. It is asked for when somebody goes to the box, so it is mostly there before the first letters
    let streets; const search = () => script('find.js').then(() => (streets ||= Find.names({ get, plain, sound, words }))), known = () => !!streets?.ready();
    /** All names of a town, or with wide those of its regions, which are written behind it, as in Ηράκλειο Κρήτης. */
    const titles = (a, wide) => (wide ? towns[a].in : [...both('area.'+a), ...(towns[a].also || [])]);
    const bare = (a, typed) => (known() ? beforeRegion(typed, towns[a].in) : '');
    const choose = o => (o.missing ? toMissing(o.missing) : o.street || o.place || o.area ? toStreet(o) : pick(o.town));
    // The museums, stations and so on, from landmarks.js. They come after the first answer, which does not wait for them: undefined until then, and null when they did not come
    let sights, coming; const NONE = { meant: [], whole: [], part: [] }, look = typed => (sights && typed.trim().length > 2 ? sights.find(typed, current(), titles) : NONE);
    const landmarks = () => (coming ||= Promise.all([script('landmarks.js'), get('landmarks.json')]).then(([, file]) => { sights = Landmarks.names(file, streets, { plain, words }); }).catch(() => { sights = null; coming = null; }));
    /** All that the box looks through, for the fields of the walking routes: {streets, sights, titles}. sights is null when the landmarks did not come. */
    const finder = async () => { await Promise.all([search().then(s => s.load()), load()]); if (!sights) await landmarks(); return { streets, sights, titles, lacking: lacking() }; };
    /** Whether something may be missing from the list because a file did not come. */
    const lacking = () => sights === null || !!streets?.lacking();
    /** The places that the typed name can mean and that are not on the map. nothing: no street or place was found either. A town on the map that sounds like it goes first, and others of its name are left out,
        unless they are spelt another way, as Πυλί on Kos beside Πύλη. Those are in later, or in lost when one of them, and not the town, is spelt as it was typed: ahead says that they go before the town. */
    const notHere = (typed, nothing, fit = cities(typed)) => {
      const name = typed.trim(), spelt = (names, as) => names.some(n => plain(n) === plain(as)), alike = fit.filter(a => titles(a).some(n => sound(n) === sound(name)));
      if (name.length < 3) return { lost: [], later: [] };
      if (!alike.length) return { lost: streets.lost(name, nothing, fit.length), later: [] };
      const other = streets.lost(name, false, true).filter(o => !alike.some(a => spelt(titles(a), o.names[1])));
      return alike.some(a => spelt(titles(a), name)) || !other.some(o => spelt(o.names, name)) ? { lost: [], later: other } : { lost: other, later: [], ahead: true };
    };
    let gone; // a municipality that was only guessed, and then chosen
    // the town was looked for in vain, so it counts. Where another town of its municipality is on the map, that one opens, and otherwise the page that says why not
    const toMissing = o => { gone = o.id; misses?.leave(); gone = null; if (o.town) return pick(o.town); location.href = 'coverage#' + encodeURIComponent(o.page || o.id); };
    const toStreet = async o => { misses?.chose(); shut(); if (current()) close(); box.blur(); await (o.area ? openArea : o.place ? openPlace : openStreet)(o); label(); };
    // On the start page no town is open: current() is null, the box is empty and the map of Greece stays until a town has loaded
    const shown = () => (current() ? name(current()) : '');
    // the town comes first in the title, because a tab or a bookmark shows only its start
    const label = () => { box.dataset.town = current() || ''; document.title = current() ? `${shown()} | ${T('title')}` : T('search.title'); if (document.activeElement !== box || list.hidden) box.value = shown(); };

    // what is looked for in vain is counted by misses.js, which comes with the first letter typed
    let misses;
    const watch = () => (misses ? misses.type(box.value) : script('misses.js').then(() => { misses ||= Misses.search({ current: () => current() || 'greece', result: typed => {
      if (!ready() || sights === undefined || lacking()) return null;
      const found = streets.search(typed, current(), titles).streets.length + streets.near(typed, current(), titles).places.length + streets.around(typed, current(), titles).length + Object.values(look(typed)).flat().length;
      const { lost } = notHere(typed, !found);
      return { towns: lost.length ? 0 : cities(typed).length, streets: found, guessed: guess?.typed === typed && guess.found.length, missing: gone || lost[0]?.id };
    } }); misses.type(box.value); }).catch(() => {}));

    // the search box, as a combobox: the arrow keys move in the list and the text field keeps the focus
    let found = [], active = -1, missing = false, waiting = false, wanted = null;
    let guess, later; // the last {typed, found} of guess.js, which is only asked when nothing was found and the visitor stops typing for PAUSE ms
    const PAUSE = 400;
    /** lost: the towns that are not on the map and are all the list has. The streets named after them, as Σκιάθου for Σκιάθος, then come below, and no other guess. */
    function nearest(typed, lost) {
      later = setTimeout(async () => {
        try { await script('guess.js'); } catch { return; } // then the line says that nothing was found, as before
        if (box.value !== typed || document.activeElement !== box || (lost.length ? found !== lost : !list.hidden)) return;
        if (lost.length) {
          const named = Guess.near(streets.stock(typed), current(), all(), titles).filter(o => o.street && o.cost < 1);
          if (named.length) { found = [...lost, ...named]; fill(''); mark(0); }
          return;
        }
        guess = { typed, found: Guess.near(streets.stock(typed), current(), all(), titles) };
        if (guess.found.length) { found = guess.found; fill(Guess.lead(T)); mark(-1); } // none is marked, so Enter takes no guess for the answer
      }, PAUSE);
    }
    function shut(line) { clearTimeout(later); wanted = null; list.hidden = true; active = -1; box.setAttribute('aria-expanded', 'false'); box.removeAttribute('aria-activedescendant'); if (line !== 'keep') tell(''); }
    function mark(i) {
      active = i;
      [...list.children].forEach((e, n) => e.setAttribute('aria-selected', n === i));
      if (i < 0) return box.removeAttribute('aria-activedescendant');
      box.setAttribute('aria-activedescendant', list.children[i].id); list.children[i].scrollIntoView({ block: 'nearest' });
    }
    /** The list is asked for before the names of the towns are there: it comes when they do, unless the visitor has left the search. */
    function wait(typed) {
      const first = wanted === null; wanted = typed; tell(T('street.loading'));
      if (first) load().then(() => { const w = wanted; wanted = null; if (w !== null) offer(w); }, e => { if (wanted === null) return; wanted = null; fault(e, 'loading the names of the towns', true); tell(T('not_loaded')); });
    }
    function offer(typed) {
      clearTimeout(later); guess = null;
      if (!towns) return wait(typed);
      const asked = typed.trim(), there = known(), is = list => list.some(n => sound(n) === sound(asked));
      const { streets: hits, more, number } = asked.length > 1 && there ? streets.search(typed, current(), titles) : { streets: [], more: 0 };
      const by = asked.length > 2 && there ? streets.near(typed, current(), titles) : { places: [], more: 0 };
      const about = asked.length > 2 && there ? streets.around(typed, current(), titles) : [], here = about.filter(o => o.whole).slice(0, AREAS), part = about.filter(o => !o.whole).slice(0, 3);
      const numbered = number && hits[0]; // the first street says that the house number was left out
      const fit = cities(typed).map(town => ({ town })), sure = c => !asked || is(titles(c.town)) || !!official(typed) || titles(c.town).some(n => sound(n) === sound(bare(c.town, asked)));
      // a whole name goes before the start of one, and a town before a street that has only its last word typed
      const first = s => s.full || (s.sure && !fit.length);
      const seen = there ? look(typed) : NONE, any = Object.values(seen).some(x => x.length);
      const away = there ? notHere(typed, !hits.some(s => !s.loose) && !by.places.length && !about.length && !any, fit.map(c => c.town)) : { lost: [], later: [] }, [lost, other] = [away.lost, away.later].map(all => all.map(o => ({ missing: o }))); // before the streets, because many are named after a town, and after a neighbourhood with just that name
      const same = [...fit.filter(sure), ...other];
      found = [...(away.ahead ? [] : same), ...(here.length && lost[0]?.missing.page ? [...here, ...lost] : [...lost, ...here]), ...(away.ahead ? same : []), ...hits.filter(first), ...fit.filter(c => !sure(c)), ...hits.filter(s => !first(s))];
      // Schools and health services go before the streets when a word such as "school" was typed. Otherwise a street is meant, and a few come after the first streets
      const some = by.kind || !hits.length ? by.places : by.places.slice(0, 3), before = found.findIndex(o => o.street);
      found.splice(by.kind ? (before < 0 ? found.length : before) : Math.min(found.length, 5), 0, ...some);
      const from = found.findIndex(o => o.street); // the part of a neighbourhood's name comes after the first streets
      found.splice(from < 0 ? found.length : Math.min(found.length, from + 3), 0, ...part);
      if (any) Landmarks.put(found, seen, first);
      const unseen = [more && T('street.more', { n: more }), by.places.length && by.more + by.places.length - some.length && T('spot.more', { n: by.more + by.places.length - some.length })].filter(Boolean).join(' ');
      fill('', numbered, number);
      const late = asked.length > 2 && sights === undefined; // a landmark may still be found
      tell(asked.length > 1 && !there ? T(missing ? 'street.not_loaded' : 'street.loading') : unseen ? unseen : found.length ? '' : T(late ? 'street.loading' : there && lacking() ? 'street.some_missing' : 'town.none'));
      mark(asked && found.length ? 0 : -1);
      if (asked.length > 2 && there && found.every(o => o.missing) && !late) nearest(typed, found);
    }
    /** Writes what was found into the list. lead stands above guesses, where the list covers the line below the box, which a screen reader reads out. */
    function fill(lead, numbered, number) {
      list.innerHTML = found.map((o, i) => o.missing ? `<li role="option" id="s-${i}" data-missing="${o.missing.id}" aria-selected="false"><i></i><span>${T('street.town_missing', { town: esc(o.missing.names[+(document.documentElement.lang === 'el')]) })}<br><span class="s">${esc(o.missing.why[+(document.documentElement.lang === 'el')])} <u>${o.missing.town ? T('street.town_open', { town: esc(name(o.missing.town)) }) : T('street.town_why')}</u></span></span></li>` : o.area ? `<li role="option" id="s-${i}" ${o.kind ? `data-kind="${o.kind}" data-landmark` : 'data-area'}="${esc(o.area)}" data-in="${o.town}" data-part="${o.part || ''}" aria-selected="false"><i class="spot-at"></i><span>${greek(o.area)}<br><span class="s">${document.documentElement.lang !== 'el' ? esc(o.en || latin(o.area)) + ', ' : ''}${T(o.kind ? 'landmark.'+o.kind : 'hood.area')}, ${esc(o.beside ? o.beside[document.documentElement.lang] : name(o.town))}${o.part && !o.beside ? ', ' + T('town.district', { n: o.part }) : ''}${o.far ? '. ' + T('landmark.far', { far: Find.far(o.far, T) }) : ''}</span></span></li>` : o.place ? `<li role="option" id="s-${i}" data-place="${esc(o.place)}" data-in="${o.town}" aria-selected="false"><i class="spot-at"></i><span>${greek(o.place)}<br><span class="s">${document.documentElement.lang !== 'el' && latin(o.place) !== o.place ? esc(latin(o.place)) + '<br>' : ''}${o.outside ? T('spot.outside', { far: Find.far(o.far, T), town: esc(name(o.town)) }) : `${T('spot.'+o.kind)}, ${esc(o.next ? o.next[+(document.documentElement.lang === 'el')] : name(o.town))}`}${o.part && !o.outside && !o.next ? ', ' + T('town.district', { n: o.part }) : ''}</span></span></li>` : o.street ? `<li role="option" id="s-${i}" data-street="${esc(o.street)}" data-in="${o.town}" data-part="${o.part || ''}" aria-selected="false"><i class="way"></i><span>${greek(o.street)}${o.also ? ` (${greek(o.also)})` : ''}<br><span class="s">${document.documentElement.lang !== 'el' && latin(o.street) !== o.street ? esc(latin(o.street) + (o.also ? ` (${latin(o.also)})` : '')) + ', ' : ''}${esc(name(o.town))}${o.part ? ', ' + T('town.district', { n: o.part }) : ''}${o === numbered ? `<br>${T('street.number', { number: esc(number) })}` : ''}</span></span></li>` : (a => `<li role="option" id="a-${a}" data-town="${a}" aria-selected="false"><i class="mark ${kind(a)}"></i><span>${esc(name(a))}${planned(a) ? `<br><span class="s">${only(a)}</span>` : ''}</span></li>`)(o.town)).join('');
      if (lead) list.dataset.lead = lead; else delete list.dataset.lead;
      list.hidden = !found.length; box.setAttribute('aria-expanded', !!found.length);
      if (lead) tell(lead);
    }
    const idle = () => document.activeElement === box && active <= 0 && !(list.hidden && !$('town-none').textContent); // the visitor has not moved in the list and not left it
    let filling;
    /** Asks again for the names that did not come, as after a connection that broke. */
    const refill = () => (filling ||= streets.load().catch(() => {}).then(() => { filling = null; if (!streets.lacking() && idle()) offer(box.value); }));
    /** Fetches the landmarks. Once they are there the list is written again, unless the visitor has moved in it or left it. go: Enter was pressed before. */
    function more(go) {
      if (sights !== undefined) return;
      landmarks().then(() => {
        if (!idle()) return;
        offer(box.value); if (go && found.length) choose(found[0]);
      });
    }
    let names; // the street names, while they are on their way
    /** The street names come with the first letters typed, not with the page. Letters typed while they fail to come have asked for nothing themselves, so they ask once more. */
    function type() {
      if (sights === null) sights = undefined;
      offer(box.value);
      if (ready()) { if (streets.lacking()) refill(); return more(); }
      if (box.value.trim().length < 2) return;
      const again = () => {
        const go = waiting, at = active > 0 && found[active].town; waiting = false;
        if (document.activeElement !== box || (list.hidden && !$('town-none').textContent)) return; // the visitor has left the search
        offer(box.value);
        if (at) mark(found.findIndex(o => !o.street && o.town === at));
        if (go && found.length) return choose(found[Math.max(active, 0)]);
        more(go);
      };
      missing = false;
      const typed = box.value;
      names ||= Promise.all([search().then(s => s.load()), load()]).then(() => { names = null; again(); }, e => {
        names = null;
        if (document.activeElement === box && box.value !== typed) return type();
        missing = true; fault(e, 'loading the street names', true); again();
      });
    }
    box.onfocus = () => { box.select(); search().catch(() => {}); }; // when it does not come, the first letters ask again and say so
    box.onclick = () => { if (list.hidden && box.value === shown()) { box.select(); markAgain(box); offer(''); } }; // not in a name that was typed and not found: there a press puts the caret beside the letter to correct
    box.oninput = () => { waiting = false; watch(); type(); };
    box.onblur = () => { misses?.leave(); shut('keep'); label(); released(() => { if (document.activeElement !== box) tell(''); }); };
    box.onkeydown = e => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (list.hidden) return offer('');
        const n = found.length, by = e.key === 'ArrowDown' ? 1 : -1;
        mark(active < 0 ? (by > 0 ? 0 : n - 1) : (active + by + n) % n);
      } else if (e.key === 'Enter' && box.value.trim().length > 1 && !ready() && !missing && active < 1) { e.preventDefault(); waiting = true; } // the street that was typed may be on its way
      else if (e.key === 'Enter' && active >= 0) { e.preventDefault(); choose(found[active]); }
      else if (e.key === 'Escape' && !list.hidden) { e.preventDefault(); shut(); box.value = shown(); }
    };
    list.onmousedown = e => e.preventDefault(); // the field keeps the focus, so the list is still there for the click
    list.onclick = e => { const o = e.target.closest('li'); if (o) choose(found[[...list.children].indexOf(o)]); };

    // the map of Greece lies over the street map while it is open
    const HOME = [[34.8, 19.6], [41.8, 28.3]], REACH = matchMedia('(pointer:coarse)').matches ? 40 : 28; // a finger needs more room than a mouse
    let map, marks, zoom, shaped;
    function draw() {
      const had = $('greece-map').contains(document.activeElement);
      marks.clearLayers();
      const points = all().map(a => ({ a, ...map.latLngToContainerPoint(towns[a].at) })), taken = [[0, 0, 56, 100]]; // no name goes under the zoom buttons
      const sets = groups(points, REACH).map(g => ({ g, x: g[0].x, y: g[0].y }));
      const hits = r => taken.some(o => r[0] < o[2] && o[0] < r[2] && r[1] < o[3] && o[1] < r[3]);
      for (const s of sets) taken.push([s.x - 14, s.y - 14, s.x + 14, s.y + 14]);
      for (const { g, x, y } of sets) {
        const b = document.createElement('button'), one = g.length === 1, here = g.some(p => p.a === current());
        b.className = 'spot'; if (here) b.setAttribute('aria-current', 'true');
        if (one) {
          b.dataset.town = g[0].a;
          b.innerHTML = `<i class="mark ${kind(g[0].a)}"></i><span>${esc(name(g[0].a))}</span>`;
          b.setAttribute('aria-label', name(g[0].a) + (planned(g[0].a) ? ', ' + only(g[0].a) : ''));
          b.onclick = () => pick(g[0].a);
        } else {
          b.innerHTML = `<i class="mark many">${g.length}</i>`;
          b.setAttribute('aria-label', T('town.many', { n: g.length, names: g.map(p => name(p.a)).join(', ') }));
          b.title = g.map(p => name(p.a)).join(', ');
          b.onclick = () => map.fitBounds(g.map(p => towns[p.a].at), { padding: [70, 40], animate: false });
        }
        L.marker(map.containerPointToLatLng([x, y]), { keyboard: false, icon: L.divIcon({ html: b, className: '', iconSize: [REACH, REACH] }) }).addTo(marks);
        // a name is written where it covers no other mark or name, and otherwise shows when the mark is pointed at
        const text = b.querySelector('span');
        if (text) {
          const w = text.offsetWidth, size = map.getSize();
          const sides = { right: [x + 15, y - 11, x + 17 + w, y + 11], left: [x - 17 - w, y - 11, x - 15, y + 11], below: [x - w / 2, y + 15, x + w / 2, y + 36], above: [x - w / 2, y - 36, x + w / 2, y - 15] };
          const free = Object.keys(sides).find(k => { const r = sides[k]; return r[0] > 0 && r[2] < size.x && !hits(r); });
          if (free) taken.push(sides[free]);
          b.classList.add(free || 'hush');
        }
      }
      if (had && !$('greece-map').contains(document.activeElement)) ($('greece-map').querySelector('.spot[aria-current]') || $('greece-map').querySelector('.spot'))?.focus();
    }
    const zoomer = () => { zoom?.remove(); zoom = L.control.zoom({ zoomInTitle: T('zoom.in'), zoomOutTitle: T('zoom.out') }).addTo(map); };
    async function make() {
      const [shapes] = await Promise.all([shaped ||= get('greece.json').catch(e => { shaped = null; throw e; }), load()]);
      if (map) return;
      map = L.map('greece-map', { zoomControl: false, zoomSnap: 0, zoomDelta: 1, zoomAnimation: false, maxZoom: 12, maxBounds: [[32, 16], [44, 32]], keyboard: false });
      map.attributionControl.setPrefix('').addAttribution('Natural Earth');
      marks = L.layerGroup().addTo(map); zoomer();
      for (const o of shapes) L.geoJSON(o.g, { interactive: false, style: { className: 'land-' + o.k } }).addTo(map);
      map.on('zoomend resize', draw);
    }
    function close(back) {
      if ($('greece').hidden) return;
      $('greece').hidden = true; $('map').inert = false; $('town-map').setAttribute('aria-expanded', 'false');
      if (back) $('town-map').focus();
    }
    const whole = () => { map.setMinZoom(0); map.fitBounds(HOME, { animate: false }); map.setMinZoom(map.getZoom()); draw(); };
    async function show(start) {
      $('greece').hidden = false; $('map').inert = true; $('town-map').setAttribute('aria-expanded', 'true');
      try { if (!map) await make(); } catch (e) { fault(e, 'loading the map of Greece'); return close(!start); }
      if ($('greece').hidden) return;
      map.invalidateSize(false); whole();
      if (!start) ($('greece-map').querySelector('.spot[aria-current]') || $('greece-map').querySelector('.spot')).focus();
    }
    $('town-map').onclick = () => ($('greece').hidden ? show() : close(true));
    $('greece-close').onclick = () => close(true);
    $('greece-all').onclick = whole;
    $('greece').addEventListener('keydown', e => { if (e.key === 'Escape' && current()) close(true); });
    label();
    return { label, close, finder, start: () => show(true), relabel() { label(); if (map) { zoomer(); if (!$('greece').hidden) draw(); } } };
  }
  return { matches, beforeRegion, groups, panel, plain, sound, words, released, marked };
})();
