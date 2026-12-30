/* The names nearest to a text that found nothing, for "Did you mean" under the search box. towns.js, and pick.js on /homes, /duel and /compare, fetch this file only then.
   Better no guess than a street that only looks alike: the first letter must be right, a short word may only have another ending, and every typed word must be near a word of the name or of its town. */
const Guess = (() => {
  const SHOWN = 5;
  const ONE = 6, TWO = 12;         // letters: a word may have one slip from ONE on, and two from TWO on
  const ENDING = 0.5, APART = 0.5; // another ending, as Ερμός for Ερμού, is half a slip. A name that is more than APART worse than the nearest one is left out
  const stem = sound => sound.replace(/(us|un|os|on|as|is|es|u|o|a|i|e)$/, '');
  /** How many letters must be added, left out, changed or swapped with the next one to make b of a, or Infinity when there are more than most. */
  function slips(a, b, most) {
    if (Math.abs(a.length - b.length) > most) return Infinity;
    let before, last = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      for (let j = 1; j <= b.length; j++) {
        row[j] = Math.min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (a[i - 1] !== b[j - 1]));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) row[j] = Math.min(row[j], before[j - 2] + 1);
      }
      if (Math.min(...row) > most) return Infinity;
      before = last; last = row;
    }
    return last[b.length] <= most ? last[b.length] : Infinity;
  }
  const slip = (a, b) => {
    const long = Math.max(a.length, b.length);
    return a[0] !== b[0] || long < ONE || (a.startsWith(b) && /[aeiouαεηιουω]$/.test(a)) ? Infinity : slips(a, b, long < TWO ? 1 : 2); // φαρμακείο is another word than Φαρμάκη
  };
  /** What it costs to read a typed word as a word of a name, each as [as it is written, as it sounds]: 0 for the same, Infinity when it is another word. */
  function cost([typed, heard], [word, sound]) {
    if (heard === sound) return 0;
    if ((heard[0] !== sound[0] && typed[0] !== word[0]) || /\d/.test(typed + word)) return Infinity;
    const own = stem(heard);
    return own.length > 2 && own === stem(sound) ? ENDING : Math.min(slip(heard, sound), slip(typed, word)); // two letters that change places can change the sound of both
  }
  /** The nearest towns, streets, neighbourhoods and municipalities that are not on the map, or none, each as the search gives it (towns.js). stock: from Find.names(), and with whole: false no town is offered by itself. all: the ids of the towns, and titles(id) the names of one. */
  function near(stock, here, all, titles) {
    const towns = Object.fromEntries(all.map(t => [t, titles(t).map(stock.split)])), gone = stock.gone.map(o => ({ o, names: o.names.map(stock.split) }));
    for (const typed of stock.typed) { const found = typed.length ? look(typed, here, stock, towns, gone) : []; if (found.length) return found; }
    return [];
  }
  function look(typed, here, { streets, areas, whole: alone }, towns, gone) {
    const costs = typed.map(() => new Map()), of = (i, w) => costs[i].get(w[0]) ?? (costs[i].set(w[0], cost(typed[i], w)), costs[i].get(w[0]));
    /** The slips of all typed words together, or null. The last word of the name must be meant, because many streets share a first name. The words of its town may stand beside it. */
    function fit(name, town = []) {
      let sum = 0; const used = new Set();
      for (let i = 0; i < typed.length; i++) {
        let best = Math.min(Infinity, ...town.map(w => of(i, w))), at = -1;
        name.forEach((w, n) => { const c = of(i, w); if (c <= best && c < Infinity && !used.has(n)) best = c, at = n; });
        if (best === Infinity) return null;
        if (at >= 0) used.add(at);
        sum += best;
      }
      const full = used.size === name.length;
      return used.has(name.length - 1) && sum <= (full ? 2 : 1) ? { cost: sum, full } : null;
    }
    const best = new Map(), whole = names => names.map(n => fit(n)).find(f => f?.full);
    const add = (o, f, size) => { // a street in several districts of a town is offered once, where it is longest
      const key = [o.street, o.area, o.missing?.id, o.town].join('|'), had = best.get(key);
      if (!had || o.long > had.long) best.set(key, { ...o, cost: f.cost, size: size * (f.full ? 2 : 1) });
    };
    if (alone !== false) for (const town in towns) { const f = whole(towns[town]); if (f) add({ town }, f, Infinity); }
    for (const { o, names } of gone) { const f = whole(names); if (f) add({ missing: o }, f, Infinity); }
    for (const s of streets) {
      const name = s.words ||= s.plain.map((w, i) => [w, s.sound[i]]);
      if (name.some(w => typed.some((_, i) => of(i, w) < Infinity))) for (const { town, part, long, size } of s.at) { const f = fit(name, towns[town].flat()); if (f) add({ street: s.name, also: s.also, town, part, long }, f, size); }
    }
    for (const o of areas) { const f = o.names.map(n => fit(n, towns[o.town].flat())).find(f => f?.full); if (f) add(o, f, o.size); }
    const found = [...best.values()], least = Math.min(...found.map(o => o.cost));
    return found.filter(o => o.cost <= least + APART).sort((a, b) => a.cost - b.cost || (b.town === here) - (a.town === here) || b.size - a.size).slice(0, SHOWN);
  }
  /** The words above them: a guess is never taken for what was typed. */
  const lead = T => T('guess.lead');
  return { near, lead };
})();
