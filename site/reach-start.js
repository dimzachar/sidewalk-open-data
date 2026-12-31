/* The field in which a visitor names the place where "How far in 10 minutes" starts (reach.js): a street, or what the search box finds. route-places.js looks for it, as for the walking routes.
   One place is taken by itself only when no other fits as well, and a name with a slip is only offered. Nothing that is typed leaves the browser. */
import { look } from './route-places.js';

const lang = () => document.documentElement.lang, { plain } = Towns;
export const called = o => (lang() === 'el' ? o.name : o.en || latin(o.name)).trim();

/** Fills the box. net() gives the network of the town, and take(point, place) gets the place that was found, with the point on or beside a street where one starts. */
export function field(box, { town, T, esc, script, finder, written, fault }, net, take) {
  box.innerHTML = `<form><label class="f" for="reach-from">${T('who-fits.reach.type')}</label><div class="wk-end"><input id="reach-from" autocomplete="off" enterkeyhint="search"><button>${T('who-fits.reach.find')}</button></div></form>
    <div class="wk-ask"><p class="s" role="status" id="reach-line"></p><div class="b" role="group" aria-labelledby="reach-line" hidden></div><p class="s"></p></div>`;
  const input = box.querySelector('input'), [line, list, rest] = box.querySelector('.wk-ask').children, name = o => (o.at ? called(o) : written(o.name));
  let turn = 0;
  const say = (text, places = [], more = 0) => {
    line.textContent = text; list.hidden = !places.length; rest.textContent = more ? T('who-fits.reach.more', { n: more }) : '';
    list.innerHTML = places.map(o => `<button type="button">${esc(name(o))}<br><span class="s">${esc([T(o.kind || 'who-fits.reach.street'), o.next?.length ? o.next[+(lang() === 'el')] : o.part && T('town.district', { n: o.part })].filter(Boolean).join(', '))}</span></button>`).join('');
  };
  const other = o => (o.next?.length ? o.next[+(lang() === 'el')] : T('area.'+o.town));
  input.oninput = () => { turn++; say(''); };
  box.querySelector('form').onsubmit = async e => {
    e.preventDefault();
    const typed = input.value.trim(), mine = ++turn, left = () => mine !== turn || !box.isConnected;
    if (typed.length < 3) return;
    say(T('loading'));
    try {
      const [n, f] = await Promise.all([net(), finder()]);
      if (left()) return;
      const streets = (n.middles ||= Walk.middles(n.edges.map(e => e.p).filter(p => !p.footpath && !p.link), n.scale, plain)), is = plain(typed), here = (a, b) => Walk.apart(a, b, n.scale);
      const found = await look({ typed, town, finder: f, script, here, named: s => streets.get(plain(s)), same: s => [plain(s), plain(latin(s))].includes(is) });
      if (left()) return;
      const go = o => {
        const c = Walk.door(n, o);
        if (c) return take(c, o);
        say(T('who-fits.reach.outside', { name: name(o), far: Find.far(o.outside || Walk.snap(n, o.at, false, undefined, Infinity).d, T) }));
      };
      const offer = (text, places, more) => { say(text, places, more); [...list.children].forEach((b, i) => (b.onclick = () => go(places[i]))); };
      if (found.centre) return say(T(f.lacking ? 'street.some_missing' : 'street.no_centre'));
      if (found.sure) return go(found.sure);
      if (found.choices) return offer(T('who-fits.reach.which'), found.choices, found.more);
      if (found.guesses.length) return offer(Guess.lead(T), found.guesses);
      say(found.elsewhere ? T('who-fits.reach.elsewhere', { name: name(found.elsewhere), town: other(found.elsewhere) }) : T(f.lacking ? 'street.some_missing' : 'who-fits.reach.none'));
    } catch (e) {
      if (!left()) fault(e, 'looking for where 10 minutes start'), say(T('not_loaded'));
    }
  };
}
