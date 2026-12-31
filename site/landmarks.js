/* Well-known places in the search box: museums, stations, harbours, town halls and so on, by name or by what they are, as in "λιμάνι Ραφήνας" or "metro Keramikos".
   towns.js fetches this file and landmarks.json once the names of the streets are there, so neither the first visit nor the first answer waits for them.
   scripts/build_landmarks.py makes the list. Choosing one moves the map there, as for a neighbourhood. */
const Landmarks = (() => {
  // what a kind of place is called. The Greek words are found in Latin letters too
  const CALLED = {
    metro: 'μετρο ηλεκτρικοσ σταθμοσ metro subway station', train: 'σταθμοσ τρενο οσε σιδηροδρομικοσ train railway station', harbour: 'λιμανι λιμενασ μαρινα harbour harbor port marina', bus: 'κτελ λεωφορεια σταθμοσ υπεραστικα bus coach station',
    old_train: 'σταθμοσ τρενο οσε σιδηροδρομικοσ train railway station',
    town_hall: 'δημαρχειο δημοσ town city hall', university: 'πανεπιστημιο σχολη university', museum: 'μουσειο πινακοθηκη museum gallery', stadium: 'σταδιο γηπεδο stadium', sight: '', theatre: 'θεατρο theatre theater', beach: 'παραλια πλαζ ακτη beach', park: 'παρκο αλσοσ κηποσ park garden', square: 'πλατεια πλ square',
  };
  const LITTLE = new Set('ο η το οι τα του τησ των στο στη στην the of at in'.split(' ')); // "Πεδίον του Άρεως" and "Πεδίον Άρεως" are one name
  const LEAST = 3, ENDING = 6; // letters: a shorter word is only the start of a kind, and from ENDING on a word may have another ending beside other words, as in Ακρόπολη for Ακρόπολης
  const MEANT = 10, WHOLE = 3, PART = 3, BESIDE = 3; // so many are listed, and at most BESIDE streets go before them

  /** streets is Find.names(), once it is loaded, and file landmarks.json. */
  function names(file, streets, { plain, words }) {
    const { hear } = streets, pairs = s => words(plain(s)).filter(w => !LITTLE.has(w)).map(w => [w, hear(w)]);
    const all = file.named.map(r => { const o = Find.markOf(file, r); return { ...o, names: [o.area, o.en, ...o.also].filter(Boolean).map(pairs), size: streets.size(o.town) }; });
    const kinds = Object.fromEntries(Object.entries(CALLED).map(([k, s]) => [k, pairs(s)])), towns = {};
    const having = new Map(); // each different word, with the places that have it: far fewer than there are places
    all.forEach((o, i) => { for (const w of o.names.flat()) { const h = having.get(w[0]); if (h) h.at.add(i); else having.set(w[0], { word: w, at: new Set([i]) }); } });
    // by their first letter, as written and as heard, so a letter typed looks at a tenth of them
    const first = {}; for (const h of having.values()) for (const c of new Set(h.word.map(w => w[0]))) (first[c] ||= []).push(h);

    /** The places with every typed word in their name, in what they are or in the name of their town, in the order to list them. here is the town that is open.
        meant: a word such as "museum" was typed, so a place is looked for and not a street. whole: a name was typed to its end. part: only some of it. */
    function find(typed, here, titles) {
      const q = words(plain(typed)).filter(w => !LITTLE.has(w)).map((w, _, typedWords) => {
        const sounds = [...new Set([hear(w), hear(w.replace(/x/g, 'h'))])].filter(x => x.length >= Math.min(w.length, LEAST)), // "qqq" sounds like the start of "quay"
          single = typedWords.length < 2,
          ends = new Set(w.length < ENDING || single ? [] : Find.belongs(w).map(hear)),
          other = single && w.length >= ENDING && w.endsWith('ο') && w + 'υ'; // περίπτερο by itself is not Πλατεία Τουριστικού Περιπτέρου
        const fits = ([p, s]) => p.startsWith(w) || ends.has(s) || sounds.some(x => s.startsWith(x)), is = ([p, s]) => p === w || ends.has(s) || sounds.includes(s);
        const own = new Set(), full = new Set();
        for (const c of new Set([w, ...sounds].map(s => s[0]))) for (const { word, at } of first[c] || []) if (word[0] !== other && fits(word)) for (const i of at) { own.add(i); if (is(word)) full.add(i); }
        const long = w.length >= LEAST, some = (o, test) => Object.keys(o).filter(k => o[k].some(test));
        return { own, full, is, fits, kinds: new Set(long ? some(kinds, fits) : []), called: new Set(long ? some(kinds, is) : []), long };
      });
      const out = { meant: [], whole: [], part: [] };
      if (!q.length) return out;
      const town = a => (towns[a] ||= titles(a).flatMap(t => words(plain(t)).flatMap(Find.belongs)).map(w => [w, hear(w)]));
      const kind = new Set(q.flatMap(t => [...t.kinds])), some = new Set(q.flatMap(t => [...t.own])), in_ = {};
      if (kind.size) all.forEach((o, i) => { if (kind.has(o.kind)) some.add(i); });
      for (const i of some) {
        const o = all[i], home = (in_[o.town] ||= q.map(t => t.long && town(o.town).some(t.fits))), beside = o.next.length ? o.next.flatMap(pairs) : null, near = beside ? home.map((x, n) => x || (q[n].long && beside.some(q[n].fits))) : home;
        if (!q.every((t, n) => t.own.has(i) || t.kinds.has(o.kind) || near[n])) continue;
        // "Λιμάνι" alone means the one of the open town, or those with the word in their name. A harbour called "Ραφήνα" is no answer to the name of the town alone
        const what = kind.has(o.kind), name = q.some((t, n) => t.own.has(i) && !near[n]);
        if (!name && !(what && (o.town === here || near.some(Boolean)))) continue;
        const meant = q.some(t => t.called.has(o.kind)), whole = o.names.some(n => n.length && n.every(w => q.some(t => t.is(w))));
        out[meant ? 'meant' : whole ? 'whole' : 'part'].push({ o, whole, i, near: near.filter(Boolean).length, full: q.filter(t => t.full.has(i)).length });
      }
      // of the town halls of Athens and its neighbours, the one that is named after Athens goes first
      const after = x => (x.after ??= x.o.names.some(n => n.some(w => town(x.o.town).some(t => t[1] === w[1]))));
      const sort = (a, b) => b.whole - a.whole || (b.o.town === here) - (a.o.town === here) || b.near - a.near || b.full - a.full || !!a.o.far - !!b.o.far || (a.near && after(b) - after(a)) || a.o.rank - b.o.rank || b.o.size - a.o.size || a.i - b.i;
      for (const [k, most] of [['meant', MEANT], ['whole', WHOLE], ['part', PART]]) out[k] = out[k].sort(sort).slice(0, most).map(x => x.o);
      return out;
    }
    return { find, all: town => all.filter(o => o.town === town) };
  }
  /** Puts them into the list that was found without them. Streets that have the whole name stay first, and others that fit stay beside it. first says which those are. */
  function put(found, { meant, whole, part }, first) {
    const index = (test, none) => { const i = found.findIndex(test); return i < 0 ? none : i; }, street = index(o => o.street, found.length), other = index(o => o.street && !first(o), found.length);
    const at = street < found.length ? Math.min(other, street + BESIDE) : index(o => o.place && (meant.length || o.kind !== 'health'), found.length); // without a street, before the schools, but the hospital Ευαγγελισμός before the metro station
    found.splice(Math.min(found.length, street + BESIDE), 0, ...part);
    found.splice(at, 0, ...whole, ...meant);
    return found;
  }
  return { names, put };
})();
