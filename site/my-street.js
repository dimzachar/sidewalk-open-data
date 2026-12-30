/* The visitor's own street on /compare: a box in the fold of a town. Whoever comes from the grade of a town types a street and lands on the map at its worst stretch,
   with the letter to the municipality open, or on its card when the widths known there are fine (Pick.letter).
   The fold with the towns that have no place has one box for all of them: there the letter mostly says that nobody knows the widths.
   The scripts and names are fetched when a town is opened, because most visitors only read the list. Nothing that is typed leaves the browser. */
import { put } from './number.js';
const files = {};
const get = name => (files[name] ||= arrived(`/${name}`.replace('//', '/'), () => fetch(`/${name}`.replace('//', '/')).then(r => { if (!r.ok) throw Error(name); return r.json(); })).catch(e => { delete files[name]; throw e; }));
const script = src => arrived(src, () => new Promise((done, fail) => { const e = document.createElement('script'); e.src = src; e.onload = done; e.onerror = () => { e.remove(); fail(Error(src)); }; document.head.append(e); }));
let ready;
const load = () => (ready ||= (async () => {
  const known = await get('my-street.json');
  for (const s of ['/latin.js', '/find.js', '/towns.js', '/pick.js']) await script(s); // one after the other, because each needs those before it
  return { ...known, names: Pick.names(get, known.towns) };
})().catch(e => { ready = null; throw e; }));

/** Fills the element at, inside the fold of a town, or of all those without a place when town is empty. */
export default async function mine(at, town) {
  const { towns, text, names } = await load(), lang = at.closest('main').lang; // each language of the page has folds of its own
  if (at.firstChild) return;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`), W = (key, v = {}) => put(text[key][lang], lang, v);
  let id = `mine-${town || 'out'}-${lang}`; while (document.getElementById(id)) id += '-2'; // a town stands in two lists, and a label belongs to one field
  at.append(Pick.box({
    id, label: esc(W('yours')), name: esc(W('yours')), W, lang: () => lang, towns, names, areas: false, near: () => town, shown: () => '',
    where: o => esc(towns[o.town].name[lang] + (o.part && towns[o.town].parts ? ', ' + towns[o.town].parts[o.part][lang] : '')),
    async choose(o) {
      const [t, own] = await Promise.all([get(`homes/${o.town}.json`), towns[o.town].names ? get(towns[o.town].names) : {}]);
      const all = Pick.rows(t, own).filter(r => r.street_name === o.street), here = all.filter(r => r.part === +o.part);
      location.assign(Pick.letter(t, o.town, here.length ? here : all, lang));
    },
  }).box);
}
