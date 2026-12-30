/* Which street a stretch without a name is, for the button "I can't pass here", the letter to the municipality and what people share: "between Agiou Georgiou and Ipeirou".
   scripts/nameless.py cuts these streets where a named one meets them. features.js asks for this file and the streets of the town with the card of such a stretch, and cant-pass.js uses them.
   The walking routes, "How far in 10 minutes", the pictures under the card and the map inside articles (embed.js) say it in the same words. They ask places() or beside(), which change no stretch.
   Every stretch of the street then has the same block, and the other files ask that for the words. The names in it are only those of the streets at its ends or near it:
   nothing here gives the street a name of its own. */
const AT = { between: 'nameless.between', off: 'nameless.off', near: 'nameless.near', null: 'nameless.at' }, files = {};
const own = n => n;

class Block {
  constructor(spot, { at, how }) { this.spot = spot; this.names = at; this.how = how; }
  /** The words in language l. spell writes a name for where it is shown. */
  #put(key, l, v) { return put(TEXT[key][l], l, v); }
  /** Where it is, without saying what: "between A and B" */
  where(l, spell = own) { const [a, b] = this.names.map(spell); return this.#put(AT[this.how], l, { a, b, at: this.spot.replace(',', ', ') }); }
  /** As the subject of a line: "Unnamed street between A and B" */
  title(l, spell) { return this.#put('nameless.title', l, { where: this.where(l, spell) }); }
  /** In the place of a name inside a sentence, such as "I can't pass on {street}" */
  street(l, spell) { return this.#put('nameless.street', l, { where: this.where(l, spell) }); }
  /** The point on the map, so that somebody who does not know the streets finds it too */
  point(l) { return this.#put('nameless.point', l, { at: this.spot.replace(',', ', ') }); }
}

/** Every street without a name of a town: {spot: {ids, at, how}}. */
const all = town => (files[town] ||= fetch(`cant-pass/unnamed/${town}.json`).then(r => { if (!r.ok) throw Error(`cant-pass/unnamed/${town}.json`); return r.json(); }).catch(e => { delete files[town]; throw e; }));

/** Gives p and the other stretches of its street among rows their block. False when it belongs to none. */
export async function locate(p, rows) {
  const found = Object.entries(await all(p.settlement)).find(([, b]) => b.ids.includes(p.id)); if (!found) return false;
  const block = new Block(...found), ids = new Set(found[1].ids);
  for (const o of [p, ...rows]) if (ids.has(o.id) && !o.street_name) o.block = block;
  return true;
}
/** The streets without a name of a town, by the id of each of their stretches. */
export async function places(town) { return new Map(Object.entries(await all(town)).flatMap(([spot, b]) => { const block = new Block(spot, b); return b.ids.map(id => [id, block]); })); }
/** Where a stretch without a name is, for a line below its name: "between A and B". '' for one with a name, or when nothing is known. */
export async function beside(p, l) { return p.street_name ? '' : (p.block || (await places(p.settlement).catch(() => null))?.get(p.id))?.where(l, n => (l === 'el' ? n : latin(n))) || ''; }
/** The street at a spot of a town: {ids, title(l, spell)}, or nothing. */
export async function at(town, spot) { const b = (await all(town))[spot]; return b && { ids: b.ids, title: (l, spell) => new Block(spot, b).title(l, spell) }; }
/** Says on the card where the street is, before the length of the stretch, as the Latin letters of a name stand there.
    It comes a moment after the card. A screen reader that is on the heading by then hears it as a message, and otherwise with the heading, which it describes. */
export function tell(card, p, l, spell) {
  const line = card.querySelector('.top+p'), words = p.block.where(l, spell), b = document.createElement('b'); b.id = 'nameless'; b.innerHTML = words[0].toLocaleUpperCase(l) + words.slice(1); if (!card.querySelector('h3').matches(':focus')) line.removeAttribute('role');
  line.prepend(b, ', ');
}
