/* Finding a street: by its name in any town, by a school or health service beside it, or the one nearest to the visitor.
   scripts/build_search.py, scripts/build_places.py and scripts/build_neighbourhoods.py make the files this reads. Nothing that is typed and no location leaves the browser. */
const Find = (() => {
  const REACH = 150;            // metres: a street further away is not the one a visitor stands on
  const TOO_ROUGH = 1000, ROUGH = 40;  // metres: how vague a location may be before it is refused, and before the card warns
  const SHOWN = 30;
  const EXTRA = new Set(['οδοσ', 'odos', 'street', 'λεωφοροσ', 'λεωφ', 'leoforos', 'leof', 'avenue']); // often typed, or left out, or shortened

  const COMING = { o: ['u', 'i'], e: ['i'], a: ['e'] }; // "ermo" is on its way to "ermou", which sounds different

  // Words that say what kind of place is meant. The names are Greek, so the English ones are looked for in Greek
  const ENGLISH = { hospital: 'νοσοκομειο', school: 'σχολειο', primary: 'δημοτικο', elementary: 'δημοτικο', kindergarten: 'νηπιαγωγειο', nursery: 'παιδικοσ', gymnasium: 'γυμνασιο', lyceum: 'λυκειο', health: 'υγειασ', center: 'κεντρο', centre: 'κεντρο' };
  const EITHER = { high: ['γυμνασιο', 'λυκειο'], secondary: ['γυμνασιο', 'λυκειο'] }; // "7th high school"
  // The same words written in another way, in what is typed and in the names: short, in the plural of "1ο & 17ο Δημοτικά Σχολεία", and numbers as words
  const GENERAL = 'γενικο λυκειο', TRADE = 'επαγγελματικο λυκειο';
  const SAME = new Map(Object.entries({ ...ENGLISH, γελ: GENERAL, gel: GENERAL, επαλ: TRADE, epal: TRADE, δσ: 'δημοτικο σχολειο', γν: 'γενικο νοσοκομειο', κυ: 'κεντρο υγειασ', red: 'ερυθροσ', cross: 'σταυροσ',
    δημοτικα: 'δημοτικο', σχολεια: 'σχολειο', νηπιαγωγεια: 'νηπιαγωγειο', γυμνασια: 'γυμνασιο', λυκεια: 'λυκειο', πρωτο: '1ο', δευτερο: '2ο', τριτο: '3ο', τεταρτο: '4ο', πεμπτο: '5ο', εκτο: '6ο', εβδομο: '7ο', ογδοο: '8ο', ενατο: '9ο', δεκατο: '10ο' }));
  const KIND_WORDS = [...Object.values(ENGLISH), 'κλινικη', 'clinic', 'σταθμοσ'];
  const LOOSE = { school: ['σχολειο'], health: ['νοσοκομειο', 'κλινικη', 'clinic'] }; // may be typed where the name does not have them
  const PLACES = 10, WHOLE = 6; // letters: from WHOLE on, one of several words may have another ending, as in Ερυθρός Σταυρός for the hospital of the Ερυθρού Σταυρού

  const HOUSE = /^\d{1,5}[a-zα-ω]?$/; // a house number such as 5 or 12α, or a postcode

  const CUT = /([\p{L}\p{N}]+)(\.?)/gu, LONGEST_CUT = 6, SHORT_FIRST = 4; // "Κων." is a cut word, and so is the "Κων" of "Κων Παλαιολόγου"

  // made once, because a comparison that names its language makes one each time
  const BY_NAME = new Intl.Collator('el', { sensitivity: 'base' }), BY_NUMBER = new Intl.Collator('el', { numeric: true });
  const DIGITS = /^\d+/;

  /** The words of a town's names, and what they become in "of the town", as in "2ο Δημοτικό Καρδίτσας", "Σόλωνος Αθηνών" or "Κοραή Βόλου". */
  const OF = /(ασ|ησ|οσ|εσ|ωσ|οι|α|η|ο)$/, belongs = w => { const stem = w.replace(OF, ''); return stem === w || stem.length < 3 ? [w] : [w, ...['ασ', 'ησ', 'ου', 'ων', 'ωσ'].map(end => stem + end)]; };

  const KIND = ['παροδοσ', 'πλατεια']; // a side street or a square: says nothing about whose name it has

  const areaOf = ({ places }, [area, en, big, i, lon, lat, near = [], next]) => ({ area, en, big, near, next, town: places[i][0], part: places[i][1], at: [lon, lat] });
  const MOVED = 300; // metres: OpenStreetMap may move the point of a neighbourhood a little after somebody has copied its address
  /** The end of a neighbourhood's address, and the neighbourhood of the town that such an address means, or null. file is neighbourhoods.json. */
  const areaEnd = o => `/area/${o.at[1]},${o.at[0]}`;
  function areaAt(file, town, [lat, lon]) {
    const near = file.named.map(a => areaOf(file, a)).filter(o => o.town === town).map(o => ({ o, d: away([lon, lat], [o.at]) })).sort((a, b) => a.d - b.d)[0];
    return near && near.d <= MOVED ? near.o : null;
  }

  /** Street names of all towns. plain, sound and words are those of the town search, so both spell alike. */
  function names({ get, plain, sound, words }) {
    let index, having, loading, places, absent = {}, reasons = {}, gone = {}, spots = [], areas = [];
    const heard = new Map(), hear = w => heard.get(w) ?? (heard.set(w, sound(w)), heard.get(w)), kinds = new Set([...KIND, ...KIND.map(sound)]);
    const read = s => { const all = words(plain(s)), own = all.filter(w => !EXTRA.has(w)); return own.length ? own : all; };
    /** Which of the words that read() gives are cut short by a full stop, as in "Ελ. Βενιζέλου". A visitor may leave the full stop out, so with loose a short word counts too when another follows. */
    const cuts = (s, loose) => {
      const all = [...plain(s).matchAll(CUT)].map(([, w, dot]) => ({ w, dot })), own = all.filter(o => !EXTRA.has(o.w)), used = own.length ? own : all;
      return used.map(({ w, dot }, i) => !/\d/.test(w) && w.length <= LONGEST_CUT && (!!dot || (!!loose && i < used.length - 1 && w.length <= SHORT_FIRST)));
    };
    /** The words of a school or health service, with SAME. "Γ.Ε.Λ." is one word there. */
    const kindly = s => plain(s).split(/\s+/).flatMap(t => SAME.get(t.replace(/[^\p{L}]/gu, ''))?.split(' ') || words(t).flatMap(w => SAME.get(w)?.split(' ') || w));
    /** The same for a name. A lyceum is a general one unless it says that it is a vocational one, and so is a hospital. */
    const called = n => { const own = kindly(n); return !own.includes('γενικο') && !own.includes('επαγγελματικο') && (own.includes('λυκειο') || own.includes('νοσοκομειο')) ? [...own, 'γενικο'] : own; };
    const load = () => loading ||= Promise.all([get('street-names.json'), get('missing-towns.json').catch(() => null), get('named-places.json').catch(() => null), get('neighbourhoods.json').catch(() => null)]).then(([{ places: all, names, km, also }, towns, by, around]) => {
      places = all; if (towns) absent = towns.names, reasons = towns;
      if (around) areas = around.named.map(a => areaOf(around, a)).map(o => ({ ...o, size: km[o.town], names: [o.area, o.en].filter(Boolean).map(n => words(plain(n)).filter(w => w !== 'συνοικια').map(w => [w, hear(w)])) }));
      if (by) spots = by.named.map(([name, kind, i, lon, lat, id, far, letter], n) => ({ letter, next: by.towns?.[by.next[n]], place: name, kind: by.kinds[kind], town: by.places[i][0], part: by.places[i][1], at: [lon, lat], id, far, size: km[by.places[i][0]],
        names: name.split(', ').map(n => called(n).map(w => [w, hear(w), w.match(DIGITS)?.[0]])) })); // several names on the same grounds are one place
      // the hospitals that no mapped street is near are found too, and the list says where they lie. beside: other towns that may be typed with their name
      if (by) for (const [name, i, lon, lat, id, far, others, beside] of by.outside || []) spots.push({ outside: true, place: name, kind: 'health', town: by.places[i][0], part: by.places[i][1], at: [lon, lat], id, far, size: km[by.places[i][0]],
        beside: beside.map(n => by.places[n][0]), names: [name, ...others].map(n => called(n).map(w => [w, hear(w), w.match(DIGITS)?.[0]])) });
      // a street with a second name is in the list once more, under that name and only in the town that uses it
      const second = also.map(([town, name, other]) => [name, names[name].flatMap((v, i, at) => (all[at[i - i % 2]][0] === town ? [v] : [])), other]);
      index = [...Object.entries(names), ...second].map(([name, at, other]) => {
        const w = read(other || name);
        // at holds pairs: a place, and the length of the street there. A street in several districts of a town counts with all of its length
        const on = at.flatMap((i, n) => (n % 2 ? [] : [{ town: places[i][0], part: places[i][1], long: at[n + 1] }]));
        for (const o of on) o.size = on.reduce((sum, b) => sum + (b.town === o.town ? b.long : 0), 0) * Math.sqrt(km[o.town]);
        return { name, also: other, at: on, plain: w, sound: w.map(hear), cut: cuts(other || name) };
      });
      having = { plain: new Map(), sound: new Map() };
      for (const way in having) index.forEach((s, i) => { for (const w of new Set(s[way])) having[way].get(w)?.push(i) ?? having[way].set(w, [i]); });
    }).catch(e => { loading = null; throw e; });
    /** Every typed word starts a word of the street or of its town, and at least one is of the street. The same name in two towns is two results.
        Names that fit equally well go by size, the length of the street and less so of all streets of its town, so that Τσιμισκή is first the one in Thessaloniki. */
    function look(typed, here, titles) {
      const heardAs = read(typed).map(hear), last = heardAs.at(-1) || '', out = [], towns = {};
      const ways = [['plain', read(typed)], ['sound', heardAs], ...(/x/i.test(typed) ? [['sound', read(typed.replace(/x/gi, 'h')).map(hear)]] : []),
        ...(last.length > 2 && COMING[last.at(-1)] || []).map(c => ['sound', [...heardAs.slice(0, -1), last.slice(0, -1) + c]])];
      if (!ways[0][1].length) return out;
      const short = cuts(typed, true), towny = {};
      // "Λ. Αλεξάνδρας" is an avenue, and "Λ. Κατσώνη" is Λάμπρος: the names are looked for with the letter and without it
      if (ways[0][1].length > 1 && /^(λ|l)$/.test(ways[0][1][0])) ways.push(...ways.slice(0, 2).map(([way, q]) => [way, q.slice(1), 1]));
      const of = (town, way, more) => (towns[town + way + (more || '')] ||= titles(town).flatMap(t => words(plain(t)).flatMap(w => (more ? belongs(w) : w))).map(w => (way === 'plain' ? w : hear(w))));
      /** Whether a typed word is the name of a town, so that the Πάτρα of "Παπαναστασίου Πάτρα" is not the Π. of another street. */
      const place = (w, way) => (towny[way + w] ??= [...places.flatMap(p => of(p[0], way)), ...(gone[way] ||= Object.values(absent).flat().flatMap(t => words(plain(t))).map(o => (way === 'plain' ? o : hear(o))))].some(o => o === w));
      /** The typed words, with each cut word and the word it stands for made the same: "Ελ." fits Ελευθερίου, and "Ελευθερίου" fits a street that is written "Ελ. Βενιζέλου".
          One whole word, other than "square" or "side street", must fit a whole word of the street, or every "Γεωργίου" would find all the streets with a Γ. */
      function uncut(s, way, q, skipped) {
        const cut = i => short[i + skipped], own = s[way];
        if (q.length < 2 || !(s.cut.includes(true) || short.includes(true)) || !q.some((w, i) => w.length > 2 && !kinds.has(w) && own.some((o, n) => !s.cut[n] && (o === w || (!cut(i) && o.startsWith(w)))))) return q;
        const free = new Set(own.keys()), take = fits => { for (const n of free) if (fits(own[n], n)) return free.delete(n), own[n]; };
        const same = q.map(w => take(o => o === w));
        const fit = q.map((w, i) => same[i] || (cut(i) ? take(o => o.startsWith(w)) : own.some(o => o.startsWith(w)) ? w : take((o, n) => s.cut[n] && w.startsWith(o) && !place(w, way))) || w);
        return fit.some((o, i) => o !== q[i]) ? fit : q;
      }
      // Only a street with a word that starts as a typed one can fit. There are far fewer different words than streets, so those are looked through first
      const some = new Set();
      for (const [way, q] of ways) for (const [w, all] of having[way]) if (q.some(t => w.startsWith(t))) for (const i of all) some.add(i);
      for (const i of Uint32Array.from(some).sort()) {
        const s = index[i], fits = [];
        for (const [way, typedWords, skipped = 0] of ways) {
          const q = uncut(s, way, typedWords, skipped), own = q.filter(w => s[way].some(o => o.startsWith(w)));
          if (!own.length) continue;
          const whole = own.every(w => s[way].includes(w)), begun = o => own.some(w => o.startsWith(w));
          fits.push({ way, literal: q === typedWords, others: q.filter(w => !own.includes(w)), whole, full: s[way].every(o => q.includes(o)), last: own.includes(s[way].at(-1)), edge: begun(s[way][0]) || begun(s[way].at(-1)) });
        }
        if (fits.length) for (const { town, part, long, size } of s.at) {
          let best = 0, exact = false;
          for (const { way, literal, others, whole, full, last, edge } of fits) {
            const ends = more => others.every(w => of(town, way, more).some(o => o.startsWith(w))), said = ends();
            if (!said && !ends(1)) continue;
            exact ||= full && literal;
            // People often leave out a first name. So whole words are enough in the town that is open, and elsewhere when the last word of the name is one of them
            best = Math.max(best, (full ? (town === here ? (literal ? 5 : 4.5) : 3) : whole && town === here ? 4 : whole && last ? 3 : edge ? 2 : 1) - (said ? 0 : 0.1)); // "Πάροδος Ηρακλείου" is first of all a street with that name
          }
          if (best) out.push({ street: s.name, also: s.also, town, part, long, sure: best > 2, full: exact || best > 3, size: exact && !s.also ? size * 2 : size, rank: best + (town === here ? 0.5 : 0) }); // the whole name weighs twice as much as a part of it
        }
      }
      const had = new Set(), key = s => [s.street, s.town, s.part].join();
      return out.sort((a, b) => b.rank - a.rank || b.size - a.size || BY_NAME.compare(a.street, b.street) || titles(a.town)[0].localeCompare(titles(b.town)[0]) || b.long - a.long)
        .filter(s => !had.has(key(s)) && had.add(key(s))); // both names may fit
    }
    /** What was typed without its house number, which no street of the map has. A number that comes first is part of a name, as in "28 Οκτωβρίου". */
    function whole(typed) {
      const all = words(typed), number = read(typed).slice(1).filter(w => HOUSE.test(w)), is = w => number.includes(plain(w));
      if (!number.length) return [];
      const last = is(all.at(-1)) ? [{ text: all.slice(0, -1).join(' '), left: all.at(-1) }] : [];
      return [...last, { text: all.filter(w => !is(w)).join(' '), left: all.filter(is).join(' ') }];
    }
    /** number is the house number that was left out, if any. Some streets do have a number in their name, so those that fit it stay in the list. */
    function search(typed, here, titles) {
      let all = look(typed, here, titles), number;
      if (!all.some(s => s.sure)) for (const { text, left } of whole(typed)) {
        const more = look(text, here, titles), key = s => [s.street, s.town, s.part].join(), had = new Set(all.map(key)), fresh = more.filter(s => !had.has(key(s)));
        if (!fresh.length) continue;
        all = [...fresh.filter(s => s.sure), ...all, ...fresh.filter(s => !s.sure)]; number = left;
        break;
      }
      return { number, streets: all.slice(0, SHOWN), more: Math.max(0, all.length - SHOWN) };
    }
    /** The schools and health services with every typed word in one of their names, or in the name of their town. A number must be the same: 7 is not 74.
        kind says that a word such as "school" was typed, so that a place is meant and not a street. */
    function near(typed, here, titles) {
      const q = kindly(typed).filter(w => !['of', 'the'].includes(w)), towns = {}, out = [];
      const ways = q.map(w => ({ w, digits: w.match(DIGITS)?.[0], sounds: [...new Set([w, w.replace(/x/g, 'h'), ...(Object.hasOwn(EITHER, w) ? EITHER[w] : [])].map(hear))], ends: new Set(q.length < 2 || w.length < WHOLE ? [] : belongs(w).map(hear)) })), kind = q.some(w => KIND_WORDS.some(k => hear(k) === hear(w)));
      if (!ways.some(o => !o.digits)) return { places: [], more: 0, kind };
      const has = ({ w, digits, sounds, ends }, [p, s, number]) => (digits ? number === digits : p.startsWith(w) || ends.has(s) || sounds.some(x => s.startsWith(x)));
      const loose = Object.fromEntries(Object.entries(LOOSE).map(([kind, all]) => [kind, new Set(ways.filter(({ w }) => w.length > 1 && all.some(k => hear(k).startsWith(hear(w)))))])); // also the "σχ." of "5ο δημ. σχ."
      const names = a => (towns[a] ||= titles(a).flatMap(t => words(plain(t)).flatMap(belongs)).map(w => [w, hear(w), w.match(DIGITS)?.[0]]));
      // The words of the towns that may be typed with the name of a place. Few places have a word that was typed, so only those are asked for it: this runs with every letter, for every school
      const town = o => [o.town, ...(o.beside || [])].flatMap(names).concat((o.next || []).flatMap(t => words(plain(t))).map(w => [w, hear(w)]));
      for (const o of spots) {
        const fits = o.names.some(name => {
          const own = ways.filter(t => name.some(n => has(t, n)));
          return own.some(t => !t.digits) && ways.every(t => own.includes(t) || (!t.digits && (loose[o.kind].has(t) || town(o).some(n => has(t, n)))));
        });
        if (fits) out.push(o);
      }
      const named = new Map(out.map(o => [o, ways.every(t => o.names.flat().some(([p, s]) => p === t.w || t.sounds.includes(s)))]));
      out.sort((a, b) => (b.town === here) - (a.town === here) || named.get(b) - named.get(a) || !!a.outside - !!b.outside || b.size - a.size || BY_NUMBER.compare(a.place, b.place));
      return { places: out.slice(0, PLACES), more: Math.max(0, out.length - PLACES), kind };
    }
    /** The neighbourhoods, squares and villages with every typed word in their name, or in the name of their town. whole ones have no word more than was typed. */
    function around(typed, here, titles) {
      const q = words(plain(typed)).filter(w => !EXTRA.has(w)).map(w => [w, hear(w), hear(w.replace(/x/g, 'h'))]), towns = {}, out = [];
      const fits = ([w, ...sounds], [p, s]) => p.startsWith(w) || sounds.some(x => s.startsWith(x)), is = ([w, ...sounds], [p, s]) => p === w || sounds.includes(s);
      if (!q.length) return out;
      for (const o of areas) {
        const town = towns[o.town] ||= titles(o.town).flatMap(t => words(plain(t)).flatMap(belongs)).map(w => [w, hear(w)]);
        const own = o.names.filter(name => q.some(w => name.some(n => fits(w, n))) && q.every(w => name.some(n => fits(w, n)) || town.some(n => fits(w, n))));
        if (own.length) out.push({ ...o, whole: own.some(name => name.every(n => q.some(w => is(w, n)))) });
      }
      return out.sort((a, b) => b.whole - a.whole || (b.town === here) - (a.town === here) || b.big - a.big || b.size - a.size);
    }
    const off = id => ({ id, names: absent[id], why: reasons.why[reasons.reason[id]] }); // a municipality that is not on the map. names and why are in English and Greek
    /** The one checked municipality that is not on the map and has every typed word in its name, as {id, names, why}, or null when none or several have.
        Only whole words count: "Kifisia" is a town, and "Kifisias" a street that several towns have.
        When nothing was found, the town may also stand beside other words, as in "Ermou Glyfada". The longest name counts then. */
    function missing(typed, nothing) {
      const ways = [typed, typed.replace(/x/gi, 'h')].map(t => words(t).filter(w => !HOUSE.test(plain(w))).map(hear)).filter(q => q.length);
      const names = Object.keys(absent).flatMap(id => absent[id].map(n => ({ id, own: words(n).map(hear) })));
      const only = fits => (new Set(fits.map(f => f.id)).size === 1 ? off(fits[0].id) : null);
      const alone = names.filter(n => ways.some(q => q.every(w => n.own.includes(w))));
      if (alone.length || !nothing) return only(alone);
      const beside = names.filter(n => ways.some(q => n.own.every(w => q.includes(w)))), most = Math.max(...beside.map(n => n.own.length));
      return only(beside.filter(n => n.own.length === most));
    }
    /** What guess.js looks through when nothing was found: the typed words without a house number, and the same with x for χ, and every name there is. split() gives the words of a name, each as [as it is written, as it sounds]. */
    const split = own => own.map(w => [w, hear(w)]), stock = typed => ({ typed: [...new Set([typed, typed.replace(/x/gi, 'h')])].map(t => split(read(t).filter((w, i) => !i || !HOUSE.test(w)))), split: name => split(words(plain(name))), streets: index, areas, gone: Object.keys(absent).map(off) });
    return { load, search, near, around, missing, stock, ready: () => !!index };
  }

  /** A distance in words, such as "770 m" or "2.6 km". */
  const far = (m, T) => (m < 995 ? T('spot.m', { n: Math.max(10, Math.round(m / 10) * 10) }) : T('spot.km', { n: (m / 1000).toLocaleString(document.documentElement.lang, { maximumFractionDigits: 1 }) }));

  const EARTH = 111320; // metres in a degree of latitude
  /** Metres from a point to a line, both as [lon, lat]. */
  function away([lon, lat], line) {
    const k = Math.cos(lat * Math.PI / 180), at = line.map(c => [(c[0] - lon) * k * EARTH, (c[1] - lat) * EARTH]);
    let least = Math.hypot(...at[0]);
    for (let i = 1; i < at.length; i++) {
      const [x, y] = at[i - 1], dx = at[i][0] - x, dy = at[i][1] - y, long = dx * dx + dy * dy;
      const t = long ? Math.max(0, Math.min(1, -(x * dx + y * dy) / long)) : 0;
      least = Math.min(least, Math.hypot(x + t * dx, y + t * dy));
    }
    return least;
  }
  /** Metres from a point to the nearest edge of a web map square, 0 inside it. */
  function toSquare([lon, lat], key, zoom) {
    const [x, y] = key.split('/').map(Number), n = 2 ** zoom, west = x / n * 360 - 180, east = (x + 1) / n * 360 - 180;
    const [north, south] = [y, y + 1].map(y => Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI);
    return away([lon, lat], [[Math.max(west, Math.min(east, lon)), Math.max(south, Math.min(north, lat))]]);
  }
  /** The stretch nearest to a point, or the nearest town when none is within reach. It loads only the towns that could hold it. */
  async function nearest(at, { zoom, places, squares }, rows) {
    const from = places.map(() => Infinity);
    for (const key in squares) { const d = toSquare(at, key, zoom); for (const i of squares[key]) from[i] = Math.min(from[i], d); }
    const order = places.map((p, i) => ({ town: p[0], part: p[1], d: from[i] })).sort((a, b) => a.d - b.d);
    let best;
    for (const { town, part, d } of order) {
      if (d > (best ? best.d : REACH)) break;
      for (const p of await rows(town, part)) {
        const m = p.settlement === town ? away(at, p.xy) : Infinity;
        if (m <= REACH && (!best || m < best.d)) best = { p, d: m, town, part };
      }
    }
    return best || { town: order[0].town, d: order[0].d, none: true };
  }

  /** The "Streets near me" button. where() changes when the visitor moves on, and then a late answer is dropped. */
  function locator({ button, status, T, get, rows, where, open, fault, everyTown }) {
    if (!navigator.geolocation) return button.parentNode.remove();
    let squares, said;
    const say = (key, v) => { said = key && [key, v]; status.textContent = key ? T(key, v) : ''; };
    const town = (key, v) => say(key, { ...v, get town() { return T('area.' + v.a); } });
    async function found({ coords: c }, was) {
      if (c.accuracy > TOO_ROUGH) return say('near.too_rough', { km: Math.round(c.accuracy / 1000) });
      const at = [c.longitude, c.latitude], n = await nearest(at, squares ||= await get('street-squares.json'), rows);
      if (n.none) await everyTown(); // for its name
      if (where() !== was) return say();
      if (n.none) return town('near.none', { a: n.town, reach: REACH, km: Math.max(1, Math.round(n.d / 1000)) });
      say();
      await open(n, at, c.accuracy > ROUGH ? Math.round(c.accuracy) : null);
    }
    button.onclick = () => {
      const was = where(); say('near.looking'); button.disabled = true;
      const done = () => { button.disabled = false; };
      navigator.geolocation.getCurrentPosition(
        at => found(at, was).catch(e => { fault(e, 'finding the nearest street'); say('near.not_loaded'); }).finally(done),
        e => { say(e.code === 1 ? 'near.refused' : 'near.unknown'); done(); },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
    };
    return () => { if (said) say(...said); };
  }
  return { names, far, away, nearest, locator, areaEnd, areaAt };
})();
