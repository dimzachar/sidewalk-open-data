/* A long list of schools, health services or stops, as the 249 schools of Athens, is a box to type a name in: at /schools, /health and /stops (place-pick.js) and under one of them (school.js).
   The box is that of /homes (pick.js), and the names are compared as in the search on the map (find.js), so "5ο ΔΣ" and "ΓΕΛ" are found. An empty box shows them all, as the drop-down did.
   A short list stays the drop-down it is, and so does a long one until the scripts are here, or when they do not come. Nothing that is typed leaves the browser. tests/test_place_field.py */
import { inOrder } from './place-names.js';
const MANY = 12; // names: so many are quickly looked through
const KIND = { school: 'school', hospital: 'health', stop: 'stop' }; // as in find.js: "school" may be typed where a name does not have it
const CITY = /Δήμος|Municipality( of)?/; // or "5 δημ" would find the secondary schools in the Δήμος Γαλατσίου
const script = src => arrived(src, () => new Promise((done, fail) => { const e = document.createElement('script'); e.src = src; e.onload = done; e.onerror = () => { e.remove(); fail(Error(src)); }; document.head.append(e); }));
let loading;
const load = () => (loading ||= (async () => { for (const s of ['/towns.js', '/find.js', '/pick.js']) await script(s); return Find.names({ get: null, plain: Towns.plain, sound: Towns.sound, words: Towns.words }); })().catch(e => { loading = null; throw e; })); // one after the other, because each needs those before it
const boxes = new WeakMap(), turns = new WeakMap();

/** The field that stands for this drop-down now: itself, or the box in its place. */
export const fieldOf = select => boxes.get(select)?.querySelector('input') || select;
/** Shows the drop-down again. */
export function dropDown(select) {
  turns.delete(select); boxes.get(select)?.remove(); boxes.delete(select);
  select.hidden = select.labels[0].hidden = false;
}
/** Puts the box in the place of the drop-down when the list is long. own: school, hospital or stop. titles: the names of the town. go(at) opens a place. */
export async function typed(select, { W, l, own, places, titles, go }) {
  dropDown(select);
  if (places.length <= MANY) return;
  const turn = {}; turns.set(select, turn);
  let names; try { names = await load(); } catch (e) { console.error(e); return; }
  if (turns.get(select) !== turn || !select.isConnected) return; // another town was chosen meanwhile
  const label = select.labels[0], all = inOrder(W, l, places).map(o => ({ ...o, kind: KIND[own], next: Object.values(o.place.next || {}).map(t => t.replace(CITY, '')), names: names.spelled(o.place.by ? [o.name] : [...(o.place.name || '').split(', ').filter(Boolean), ...o.name.split(', ')]), line: names.spelled([o.name]) })); // schools on the same grounds are one place with several names
  const { box } = Pick.box({ id: `${select.id}-name`, label: label.innerHTML, name: label.innerHTML, W, lang: () => l, all: typed => (typed ? names.among(typed, all, () => titles) : all), hint: W('type'), shown: () => '', choose: o => go(o.at) });
  const there = document.activeElement === select;
  boxes.set(select, box); select.after(box); select.hidden = label.hidden = true;
  if (there) box.querySelector('input').focus();
}
