/* What a school, health service or bus stop is called, and the choices of a list of them. For /school, /hospital and /stop (school.js) and the choice on top of /schools, /health and /stops (place-pick.js).
   latin.js has to be there, for the names on the English page. */
import { put } from './number.js';
export const esc = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
export const words = text => l => (key, v = {}) => put(text[key][l].replace(/<[^>]+>/g, ''), l, v);
/** A name in the letters of language l. A street without a name comes as {en, el}, which say where it is (scripts/nameless.py). */
export const written = (l, s) => (typeof s === 'object' ? s[l] : l === 'el' ? s : latin(s));
export const beside = (W, l, s, name) => (s.by ? W('near_street', { school: name, street: written(l, s.by) }) : name);
export const called = (W, l, s) => (s.name ? written(l, s.name) : beside(W, l, s, W('unnamed')));
/** The name that no other one of the town has. */
export const named = (W, l, s) => (s.name ? beside(W, l, s, called(W, l, s)) : called(W, l, s));
const byName = new Intl.Collator('el', { numeric: true }).compare, option = (value, label, on) => `<option value="${value}"${on ? ' selected' : ''}>${esc(label)}</option>`;
export const townChoices = (W, l, towns, town) => (town ? '' : option('', W('choose'), true)) + Object.entries(towns).sort((a, b) => byName(a[1][l], b[1][l])).map(([n, name]) => option(n, name[l], n === town)).join('');
/** The places as they stand in a list: {name, at, place}, in the order of their names and numbers. */
export const inOrder = (W, l, places) => places.map(place => ({ name: named(W, l, place), at: place.at.join(), place })).sort((a, b) => byName(a.name, b.name));
export const placeChoices = (W, l, places) => option('', W('choose'), true) + inOrder(W, l, places).map(({ name, at }) => option(at, name)).join('');
