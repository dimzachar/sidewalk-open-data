/* Finding a street: by its name in any town, or by a school or health service beside it. near.js finds the one nearest to the visitor.
   The map fetches this file when somebody goes to the search box, because many visitors never search.
   scripts/build_search.py, scripts/build_places.py and scripts/build_neighbourhoods.py make the files this reads. Nothing that is typed leaves the browser. */
const Find = (() => {
  const SHOWN = 30;
  const EXTRA = new Set(['οδοσ', 'odos', 'street', 'road', 'rd', 'λεωφοροσ', 'λεωφ', 'leoforos', 'leof', 'avenue', 'ave', 'av', 'boulevard', 'blvd']); // often typed, or left out, or shortened
  // "St" or "Str" behind a name says that it is a street. Not in "St George" or "1 st", nor in "Str. Karaiskaki", a general, nor where a street has it in its name, as Βολάνη Στ.
  const ST = /(\p{L}[\s,.]+)str?\.?(?=[\s,]|$)/giu, unstreet = s => s.replace(ST, '$1');

  // "28 October street" and "Kotzia Square" are Greek on the map. A month counts only beside a number, because "may" also starts Greek names
  const SQUARE = 'square', MONTHS = { january: 'ιανουαριου', february: 'φεβρουαριου', march: 'μαρτιου', april: 'απριλιου', may: 'μαιου', june: 'ιουνιου', july: 'ιουλιου', august: 'αυγουστου', september: 'σεπτεμβριου', october: 'οκτωβριου', november: 'νοεμβριου', december: 'δεκεμβριου' };
  const inGreek = all => { const dated = all.some(w => /^\d/.test(w)); return all.map(w => (w === SQUARE ? 'πλατεια' : (dated && Object.hasOwn(MONTHS, w) && MONTHS[w]) || w.replace(/^(\d+)(st|nd|rd|th)$/, '$1'))); };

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
  /** The end of a neighbourhood's address, and the neighbourhood of the town that such an address means, or null. file is neighbourhoods.json, or landmarks.json for a well-known place. */
  const areaEnd = o => `/${o.kind ? 'place' : 'area'}/${o.at[1]},${o.at[0]}`;
  /** The same for a well-known place of landmarks.json, which has a kind (landmarks.js). */
  const markOf = ({ places, kinds }, [area, en, kind, i, lon, lat, also, near, next, far]) => ({ area, en, kind: kinds[kind], rank: kind, also: also || [], near: near || [], next: next ? [next.el, next.en] : [], beside: next, far, town: places[i][0], part: places[i][1], at: [lon, lat] });
  function areaAt(file, town, [lat, lon]) {
    const near = file.named.map(a => (file.kinds ? markOf : areaOf)(file, a)).filter(o => o.town === town).map(o => ({ o, d: away([lon, lat], [o.at]) })).sort((a, b) => a.d - b.d)[0];
    return near && near.d <= MOVED ? near.o : null;
  }

  const SLICE = 40; // ms of work before a pause
  const pause = () => self.scheduler?.yield?.() || new Promise(go => setTimeout(go)); // yield() goes on right after a key or a press. Safari has none, and each timer costs it some 4 ms
  /** Goes through a long list with pauses, so that a slow phone still takes what is typed meanwhile. */
  async function each(list, f) {
    let since = performance.now(), i = 0;
    for (const o of list) {
      if (performance.now() - since > SLICE) await pause(), since = performance.now();
      f(o, i++);
    }
  }

  /** Street names of all towns. plain, sound and words are those of the town search, so both spell alike. */
  function names({ get, plain, sound, words }) {
    let index, having, loading, places, absent = {}, reasons = {}, others, exact, official, sizes = {}, gone = {}, spots = [], areas = [];
    const BESIDE = ['missing-towns.json', 'named-places.json', 'neighbourhoods.json'], came = new Set(); // files that the search does without when they do not come, and those that are here
    const heard = new Map(), hear = w => heard.get(w) ?? (heard.set(w, sound(w)), heard.get(w)), kinds = new Set([...KIND, ...KIND.map(sound)]);
    const told = new Map(), titled = t => told.get(t) ?? (told.set(t, words(plain(t))), told.get(t)); // the words of a town's name, which every letter typed is compared with
    const read = s => { const all = words(plain(s)), own = all.filter(w => !EXTRA.has(w)); return inGreek(own.length ? own : all); };
    /** Which of the words that read() gives are cut short by a full stop, as in "Ελ. Βενιζέλου". A visitor may leave the full stop out, so with loose a short word counts too when another follows. */
    const cuts = (s, loose) => {
      const all = [...plain(s).matchAll(CUT)].map(([, w, dot]) => ({ w, dot })), own = all.filter(o => !EXTRA.has(o.w)), used = own.length ? own : all;
      return used.map(({ w, dot }, i) => !/\d/.test(w) && w.length <= LONGEST_CUT && (!!dot || (!!loose && i < used.length - 1 && w.length <= SHORT_FIRST)));
    };
    /** The words of a school or health service, with SAME. "Γ.Ε.Λ." is one word there. */
    const kindly = s => plain(s).split(/\s+/).flatMap(t => SAME.get(t.replace(/[^\p{L}]/gu, ''))?.split(' ') || words(t).flatMap(w => SAME.get(w)?.split(' ') || w));
    /** The same for a name. A lyceum is a general one unless it says that it is a vocational one, and so is a hospital. */
    const called = n => { const own = kindly(n); return !own.includes('γενικο') && !own.includes('επαγγελματικο') && (own.includes('λυκειο') || own.includes('νοσοκομειο')) ? [...own, 'γενικο'] : own; };
    /** Those words of each name, as they are written and as they sound, and the number that a word starts with. */
    const spelled = names => names.map(n => called(n).map(w => [w, hear(w), w.match(DIGITS)?.[0]]));
    /** Asked again after a connection that broke, it fetches only what did not come the first time. */
    const load = () => loading ||= Promise.all([index ? null : get('street-names.json'), ...BESIDE.map(f => (came.has(f) ? null : get(f).catch(() => null)))]).then(async ([streets, towns, by, around]) => {
      if (streets) places = streets.places, sizes = streets.km;
      const km = sizes;
      if (towns) absent = towns.names, reasons = towns, others = exact = official = undefined, gone = {};
      if (around) areas = around.named.map(a => areaOf(around, a)).map(o => ({ ...o, size: km[o.town], names: [o.area, o.en].filter(Boolean).map(n => words(plain(n)).filter(w => w !== 'συνοικια').map(w => [w, hear(w)])) }));
      const found = [];
      if (by) await each(by.named, ([name, kind, i, lon, lat, id, far, letter], n) => found.push({ letter, next: by.towns?.[by.next[n]], place: name, kind: by.kinds[kind], town: by.places[i][0], part: by.places[i][1], at: [lon, lat], id, far, size: km[by.places[i][0]],
        names: spelled(name.split(', ')) })); // several names on the same grounds are one place
      // the hospitals that no mapped street is near are found too, and the list says where they lie. beside: other towns that may be typed with their name
      if (by) for (const [name, i, lon, lat, id, far, others, beside] of by.outside || []) found.push({ outside: true, place: name, kind: 'health', town: by.places[i][0], part: by.places[i][1], at: [lon, lat], id, far, size: km[by.places[i][0]],
        beside: beside.map(n => by.places[n][0]), names: spelled([name, ...others]) });
      if (by) spots = found;
      [towns, by, around].forEach((file, i) => file && came.add(BESIDE[i]));
      if (streets) await list(streets);
      if (came.size < BESIDE.length) loading = null;
    }).catch(e => { loading = null; throw e; });
    /** Makes the list of streets. */
    async function list({ places: all, names, km, also }) {
      const made = [], lists = { plain: new Map(), sound: new Map() };
      // a street with a second name is in the list once more, under that name and only in the town that uses it
      const second = also.map(([town, name, other]) => [name, names[name].flatMap((v, i, at) => (all[at[i - i % 2]][0] === town ? [v] : [])), other]);
      await each([...Object.entries(names), ...second], ([name, at, other]) => {
        const w = read(other || name);
        // at holds pairs: a place, and the length of the street there. A street in several districts of a town counts with all of its length
        const on = at.flatMap((i, n) => (n % 2 ? [] : [{ town: places[i][0], part: places[i][1], long: at[n + 1] }]));
        for (const o of on) o.size = on.reduce((sum, b) => sum + (b.town === o.town ? b.long : 0), 0) * Math.sqrt(km[o.town]);
        made.push({ name, also: other, at: on, plain: w, sound: w.map(hear), cut: cuts(other || name) });
      });
      for (const way in lists) await each(made, (s, i) => { for (const w of new Set(s[way])) lists[way].get(w)?.push(i) ?? lists[way].set(w, [i]); });
      // By their first letter, so that a typed word is compared only with those that begin like it. In "sound" that is the first letter as it is heard, so Ιπείρου still finds Ηπείρου
      for (const way in lists) { const first = new Map(); for (const entry of lists[way]) first.get(entry[0][0])?.push(entry) ?? first.set(entry[0][0], [entry]); lists[way] = first; }
      having = lists; index = made; // both at once, because a search may be asked for during a pause
    }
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
      const of = (town, way, more) => (towns[town + way + (more || '')] ||= titles(town).flatMap(t => titled(t).flatMap(w => (more ? belongs(w) : w))).map(w => (way === 'plain' ? w : hear(w))));
      /** Whether a typed word is the name of a town, so that the Πάτρα of "Παπαναστασίου Πάτρα" is not the Π. of another street. */
      const place = (w, way) => (towny[way + w] ??= [...places.flatMap(p => of(p[0], way)), ...(gone[way] ||= Object.values(absent).flat().flatMap(titled).map(o => (way === 'plain' ? o : hear(o))))].some(o => o === w));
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
      /** What stands behind the name of a street and is neither its own nor its town's: a region of the town, or a neighbourhood in it, as in "Φωκίωνος Νέγρη Κυψέλη".
          Gives, for the words in others, in: the parts of the town where that neighbourhood is, or null when the town has nothing of that name. The last word typed may not be whole yet.
          A region with the name of a town, as Θεσσαλονίκη, is that town here: "Εγνατίας Θεσσαλονίκη" means none in Καλαμαριά. Not when the town is typed too, as in "Πασσαλίδη Καλαμαριά Θεσσαλονίκη": named says so. */
      let towned; const beyond = {}, behind = (town, way, others, end) => {
        towned ||= new Set(places.flatMap(p => titles(p[0])).map(t => hear(plain(t))));
        const known = beyond[way + others.join(' ')] ||= new Map();
        if (known.has(town)) return known.get(town);
        const its = of(town, way, 1), named = others.some(w => its.includes(w)), own = [...its, ...titles(town, 1).filter(t => named || !towned.has(hear(plain(t)))).flatMap(t => titled(t).flatMap(belongs)).map(w => (way === 'plain' ? w : hear(w)))], left = others.filter(w => !own.includes(w)), at = way === 'plain' ? 0 : 1;
        const is = (w, n) => w === n[at] || (w === end && w.length > 2 && n[at].startsWith(w));
        const there = left.length ? areas.filter(o => o.town === town && o.names.some(name => left.every(w => name.some(n => is(w, n))) && name.every(n => others.some(w => is(w, n))))) : [];
        const parts = left.length && !there.length ? null : { named: named && !left.length, in: there.flatMap(o => [o.part, ...(o.near || [])]) };
        return known.set(town, parts), parts;
      };
      /** Whether each of the words in others starts a word of the town's names: 2, or 1 when only as in "of the town", or 0. Kept in at, because hundreds of streets ask the same of one town. */
      const ends = (at, town, way, others) => at.get(town) ?? (at.set(town, [0, 1].map(more => others.every(w => of(town, way, more).some(o => o.startsWith(w)))).reduce((most, yes, i) => Math.max(most, yes && 2 - i), 0)), at.get(town));
      const some = new Set(), kept = [], asked = {};
      for (const [way, q] of ways) for (const t of new Set(q)) for (const [w, all] of having[way].get(t[0]) || []) if (w.startsWith(t)) for (const i of all) some.add(i);
      for (const i of Uint32Array.from(some).sort()) {
        const s = index[i], fits = [];
        for (const [way, typedWords, skipped = 0] of ways) {
          const q = uncut(s, way, typedWords, skipped), own = q.filter(w => s[way].some(o => o.startsWith(w)));
          if (!own.length) continue;
          const whole = own.every(w => s[way].includes(w)), others = q.filter(w => !own.includes(w)), begun = o => own.some(w => o.startsWith(w));
          fits.push({ way, literal: q === typedWords, others, at: (asked[way + others.join(' ')] ||= new Map()), whole, full: s[way].every(o => q.includes(o)), end: typedWords.at(-1), named: whole && own.some(w => w.length > 2 && !kinds.has(w)), last: own.includes(s[way].at(-1)), edge: begun(s[way][0]) || begun(s[way].at(-1)) });
        }
        if (!fits.length) continue;
        weigh(s, fits);
        if (!out.length && fits.some(o => o.named)) kept.push([s, fits]);
      }
      if (!out.length) for (const [s, fits] of kept) weigh(s, fits, true); // only then, so that it changes nothing that is found without it
      function weigh(s, fits, loose) {
        for (const { town, part, long, size } of s.at) {
          let best = 0, exact = false;
          for (const { way, literal, others, at, whole, full, last, edge, named, end } of fits) {
            const parts = loose && named && behind(town, way, others, end);
            if (loose && !parts) continue;
            const said = loose ? 0 : ends(at, town, way, others);
            if (!loose && !said) continue;
            exact ||= full && literal;
            // People often leave out a first name. So whole words are enough in the town that is open, and elsewhere when the last word of the name is one of them
            best = Math.max(best, (full ? (town === here ? (literal ? 5 : 4.5) : 3) : whole && town === here ? 4 : whole && last ? 3 : edge ? 2 : 1) - (said > 1 || parts?.named ? 0 : parts?.in.includes(part) ? 0.02 : 0.1)); // the town that was typed before a neighbourhood of that name in another. "Πάροδος Ηρακλείου" is first of all a street with that name
          }
          if (best) out.push({ street: s.name, also: s.also, town, part, long, sure: best > 2, full: exact || best > 3, ...(loose && { loose }), size: exact && !s.also ? size * 2 : size, rank: best + (town === here ? 0.5 : 0) }); // the whole name weighs twice as much as a part of it
        }
      }
      const had = new Set(), key = s => [s.street, s.town, s.part].join();
      return out.sort((a, b) => b.rank - a.rank || b.size - a.size || BY_NAME.compare(a.street, b.street) || titles(a.town)[0].localeCompare(titles(b.town)[0]) || b.long - a.long)
        .filter(s => !had.has(key(s)) && had.add(key(s))); // both names may fit
    }
    /** What was typed without its house number, which no street of the map has. A number that comes first is part of a name, as in "28 Οκτωβρίου". */
    function whole(typed) {
      const all = words(/[/.]/.test(typed) ? plain(typed) : typed), number = read(typed).slice(1).filter(w => HOUSE.test(w)), is = w => number.includes(plain(w));
      if (!number.length) return [];
      const last = is(all.at(-1)) ? [{ text: all.slice(0, -1).join(' '), left: all.at(-1) }] : [];
      return [...last, { text: all.filter(w => !is(w)).join(' '), left: all.filter(is).join(' ') }];
    }
    /** number is the house number that was left out, if any. Some streets do have a number in their name, so those that fit it stay in the list. */
    function search(typed, here, titles) {
      let all = look(typed, here, titles), number;
      const short = unstreet(typed); if (short !== typed && !all.some(s => s.full && words(plain(s.also || s.street)).map(hear).some(w => w === 'st' || w === 'str'))) typed = short, all = look(typed, here, titles);
      if (!all.some(s => s.sure)) for (const { text, left } of whole(typed)) {
        const more = look(text, here, titles), key = s => [s.street, s.town, s.part].join(), had = new Set(all.map(key)), fresh = more.filter(s => !had.has(key(s)));
        if (!fresh.length) continue;
        all = [...fresh.filter(s => s.sure), ...all, ...fresh.filter(s => !s.sure)]; number = left;
        break;
      }
      return { number, streets: all.slice(0, SHOWN), more: Math.max(0, all.length - SHOWN) };
    }
    /** Of the places in list, those with every typed word in one of their names (as called() writes them), or in the name of their town. A number must be the same: 7 is not 74.
        ways are the typed words, and kind says that one such as "school" is among them. numbers: a number alone is enough, as in the list of one town's schools (among), and whole then has those that fit without the name of their town. */
    function fitting(typed, list, titles, numbers) {
      const q = kindly(typed).filter(w => !['of', 'the'].includes(w)), towns = {}, out = [], whole = new Set();
      const ways = q.map(w => ({ w, digits: w.match(DIGITS)?.[0], sounds: [...new Set([w, w.replace(/x/g, 'h'), ...(Object.hasOwn(EITHER, w) ? EITHER[w] : [])].map(hear))], ends: new Set(q.length < 2 || w.length < WHOLE ? [] : belongs(w).map(hear)) })), kind = q.some(w => KIND_WORDS.some(k => hear(k) === hear(w)));
      if (!numbers && !ways.some(o => !o.digits)) return { out, whole, ways, kind };
      const has = ({ w, digits, sounds, ends }, [p, s, number]) => (digits ? number === digits : p.startsWith(w) || ends.has(s) || sounds.some(x => s.startsWith(x)));
      const loose = Object.fromEntries(Object.entries(LOOSE).map(([kind, all]) => [kind, new Set(ways.filter(({ w }) => w.length > 1 && all.some(k => hear(k).startsWith(hear(w)))))])); // also the "σχ." of "5ο δημ. σχ."
      const names = a => (towns[a] ||= titles(a).flatMap(t => titled(t).flatMap(belongs)).map(w => [w, hear(w), w.match(DIGITS)?.[0]]));
      // The words of the towns that may be typed with the name of a place. Few places have a word that was typed, so only those are asked for it: this runs with every letter, for every school
      const town = o => [o.town, ...(o.beside || [])].flatMap(names).concat((o.next || []).flatMap(titled).map(w => [w, hear(w)]));
      for (const o of list) {
        const fits = o.names.some(name => {
          const own = ways.filter(t => name.some(n => has(t, n)));
          if (numbers && own.length === ways.length) whole.add(o);
          return own.some(t => numbers || !t.digits) && ways.every(t => own.includes(t) || (!t.digits && (loose[o.kind]?.has(t) || town(o).some(n => has(t, n)))));
        });
        if (fits) out.push(o);
      }
      return { out, whole, ways, kind };
    }
    /** The schools and health services that fit, the likeliest first. kind says that a place is meant and not a street, and own how many of all that fit are in the town here. */
    function near(typed, here, titles) {
      const { out, ways, kind } = fitting(typed, spots, titles);
      const named = new Map(out.map(o => [o, ways.every(t => o.names.flat().some(([p, s]) => p === t.w || t.sounds.includes(s)))]));
      out.sort((a, b) => (b.town === here) - (a.town === here) || named.get(b) - named.get(a) || !!a.outside - !!b.outside || b.size - a.size || BY_NUMBER.compare(a.place, b.place));
      return { places: out.slice(0, PLACES), more: Math.max(0, out.length - PLACES), own: out.filter(o => o.town === here).length, kind };
    }
    /** The same for a list that a page has already: the schools of one town, each {names, line, kind, next}. It needs no load(). line: all the names of one place in one, which count only when all of it is typed. First the one with just the typed name, because Enter takes it, then those with every word in their own name:
        in Λυκόβρυση-Πεύκη "1ο Γυμνάσιο Πεύκης" also fits that of Λυκόβρυση, by the name of the town. Otherwise the order of the list stays. */
    const among = (typed, list, titles) => {
      const { out, whole, ways } = fitting(typed, list, titles, true), same = ([p, s, number], t) => (t.digits ? number === t.digits : p === t.w || t.sounds.includes(s));
      const just = o => [...o.names, ...o.line].some(name => ways.every(t => name.some(n => same(n, t))) && name.every(n => n[0] === 'γενικο' || ways.some(t => same(n, t)))); out.push(...list.filter(o => !out.includes(o) && just(o)));
      const rank = new Map(out.map(o => [o, just(o) ? 0 : whole.has(o) ? 1 : 2]));
      return out.sort((a, b) => rank.get(a) - rank.get(b));
    };
    /** The neighbourhoods, squares and villages with every typed word in their name, or in the name of their town. whole ones have no word more than was typed. "Acropolis" is also Ακρόπολη. */
    function around(typed, here, titles) {
      const q = words(plain(unstreet(typed))).filter(w => !EXTRA.has(w)).map(w => [w, hear(w), hear(w.replace(/x/g, 'h')), ...(w === SQUARE ? [hear('πλατεια')] : w.endsWith('polis') ? [hear(w.slice(0, -1))] : [])]), towns = {}, out = [];
      const fits = ([w, ...sounds], [p, s]) => p.startsWith(w) || sounds.some(x => s.startsWith(x)), is = ([w, ...sounds], [p, s]) => p === w || sounds.includes(s);
      if (!q.length) return out;
      for (const o of areas) {
        const town = towns[o.town] ||= titles(o.town).flatMap(t => titled(t).flatMap(belongs)).map(w => [w, hear(w)]);
        const own = o.names.filter(name => q.some(w => name.some(n => fits(w, n))) && q.every(w => name.some(n => fits(w, n)) || town.some(n => fits(w, n))));
        if (own.length) out.push({ ...o, whole: own.some(name => name.every(n => q.some(w => is(w, n)))) });
      }
      if (!out.length && q.length > 1 && q.some(([w]) => w === SQUARE)) return around(typed.replace(/square/gi, ''), here, titles); // "Omonia Square": the map has the name alone
      return out.sort((a, b) => b.whole - a.whole || (b.town === here) - (a.town === here) || b.big - a.big || b.size - a.size);
    }
    /** The other towns and islands of Greece that are not on the map, and the municipalities that count only by their whole name, as off() gives one, with the words of their names as they sound.
        town: the one of the same municipality that is on the map. page: what /coverage is opened with. */
    const elsewhere = () => (others ||= (reasons.more?.places || []).map(([en, el, id, same]) => {
      const [name, why, town] = reasons.more.of[id];
      return { own: [...new Set([en, el, ...(same ? [name[1]] : [])])].map(n => words(n).map(hear)), o: { id, town, page: id, names: [en, el], why: same ? why : name.map((n, i) => `${n}. ${why[i]}`) } };
    }));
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
    const DIMOS = new Set(['δημοσ', 'municipality', 'of'].map(hear)), AT_MOST = 3, same = w => [...new Set(w)].sort().join(' ');
    /** What "Δήμος Πατρέων" stands for, the whole name of a municipality: its towns that are on the map, or the id of one that was checked and is not. */
    const whose = typed => (official ||= new Map(Object.entries(reasons.more?.called || {}).map(([name, of]) => [same(words(name).map(hear)), of]))).get(same(words(typed).map(hear)));
    /** All that the typed name can mean and that is not on the map, at most AT_MOST. Beside missing(), whose rules are looser, these are the places of elsewhere(): their name must be typed whole and by itself,
        or, when nothing was found, whole beside other words. taken: a town on the map fits the words too, so missing() is left out. */
    function lost(typed, nothing, taken) {
      const by = whose(typed), one = absent[by] ? off(by) : taken ? null : missing(typed, nothing), found = one ? [one] : [];
      const ways = [typed, typed.replace(/x/gi, 'h')].map(t => words(t).filter(w => !HOUSE.test(plain(w))).map(hear)).flatMap(q => [q, q.filter(w => !DIMOS.has(w))]).filter(q => q.length); // "δήμος Αίγινας" is a name too, and Αίγινας by itself a street
      const has = (q, own) => own.every(w => q.includes(w)), fits = test => elsewhere().filter(x => x.own.some(own => own.length && ways.some(q => test(q, own))));
      if (!exact) { exact = new Map(); for (const x of elsewhere()) for (const own of x.own) { const k = same(own); if (exact.has(k)) exact.get(k).add(x); else exact.set(k, new Set([x])); } } // so that a letter typed does not go through all of them
      let all = [...new Set(ways.flatMap(q => [...(exact.get(same(q)) || [])]))];
      if (!all.length && nothing && !one) { all = fits(has); const long = x => Math.max(...x.own.filter(own => ways.some(q => has(q, own))).map(own => own.length)), most = Math.max(...all.map(long)); all = all.filter(x => long(x) === most); }
      for (const { o } of all) if (!found.some(f => f.id === o.id)) found.push(o);
      const as = typed.trim().toLowerCase(), rank = o => (o.names.some(n => n.toLowerCase() === as) ? 0 : o.names.some(n => plain(n) === plain(as)) ? 1 : 2); // Πύλη and Πυλί sound the same: first the one that is spelt as it was typed
      return found.sort((a, b) => rank(a) - rank(b)).slice(0, AT_MOST);
    }
    /** What guess.js looks through when nothing was found: the typed words without a house number, and the same with x for χ, and every name there is. split() gives the words of a name, each as [as it is written, as it sounds]. */
    const split = own => own.map(w => [w, hear(w)]), stock = typed => ({ typed: [...new Set([typed, typed.replace(/x/gi, 'h')])].map(t => split(read(t).filter((w, i) => !i || !HOUSE.test(w)))), split: name => split(words(plain(name))), streets: index, areas, gone: [...Object.keys(absent).map(off), ...elsewhere().map(x => x.o)] });
    return { load, search, near, among, spelled, around, lost, whose, stock, hear, spots: town => spots.filter(o => o.town === town), size: town => sizes[town], ready: () => !!index, /** Whether names are missing because a file did not come. */ lacking: () => !!index && came.size < BESIDE.length };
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
  return { names, far, away, areaEnd, areaAt, belongs, markOf };
})();
