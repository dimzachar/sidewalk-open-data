/* The choice on top of /schools, /health and /stops: a town, then one of its schools, health services or stops. It opens the page of that one, with its picture and letter (school.js).
   scripts/build_school.py writes the towns and the texts, and /school/<town>.json. Nothing is sent or stored. tests/test_place_pick.py and tests/test_choice.py */
import { chosen } from './choice.js';
import { dropDown, fieldOf, typed } from './place-field.js';
import { placeChoices, townChoices, words } from './place-names.js';
const boxes = document.querySelectorAll('.choose'), { of: own, from } = boxes[0].dataset, files = {}, other = document.getElementById('lang'), AT = '#town=';
const asked = location.hash.startsWith(AT) && location.hash.slice(AT.length); if (asked) history.replaceState(null, '', location.pathname); // the town that was chosen on the page in the other language
const load = at => (files[at] ||= arrived(at, () => fetch(at).then(r => { if (!r.ok) throw Error(r.status); return r.json(); })).catch(e => { delete files[at]; throw e; }));
for (const box of boxes) {
  const l = box.closest('main').lang, [town, place] = box.querySelectorAll('select'), said = box.querySelector('[role=status]');
  const start = async () => {
    const { towns, text } = await load(from), W = words(text)(l), failed = e => { console.error(e); said.textContent = W('not_loaded'); }, enter = () => { said.textContent = W('enter'); };
    town.innerHTML = townChoices(W, l, towns); town.disabled = false;
    const go = at => { location.href = `/${own}#${town.value}/${at}`; };
    const open = async quiet => {
      const wanted = town.value; dropDown(place); place.disabled = true; said.textContent = ''; if (!wanted) return;
      try {
        const { places } = await load(`/${own}/${wanted}.json`);
        if (wanted !== town.value) return;
        place.innerHTML = placeChoices(W, l, places); await typed(place, { W, l, own, places, titles: Object.values(towns[wanted]), go });
        if (wanted === town.value) { place.disabled = false; if (!quiet) fieldOf(place).focus(); }
      } catch (e) { failed(e); town.value = ''; }
    };
    chosen(town, () => open(), enter);
    const take = n => { if (n && n !== town.value && towns[n]) { town.value = n; open(true); } };
    if (asked) take(asked);
    // the language button shows the other half of the page, or leads to the page in the other language
    other.addEventListener('click', () => {
      const from = [...boxes].map(b => b.querySelector('select')).find(s => s !== town && s.value);
      if (other.href) other.href = other.href.split('#')[0] + (town.value ? AT + town.value : ''); else if (document.documentElement.lang === l) take(from?.value);
    });
    chosen(place, () => { if (place.value) go(place.value); }, enter);
  };
  // without the texts there is nothing to choose from: it is asked for again when the connection is back
  start().catch(e => { console.error(e); addEventListener('online', () => start().catch(console.error), { once: true }); });
}
// a browser that goes back may still show the choice: the same one can be chosen again
addEventListener('pageshow', e => { if (e.persisted) for (const s of document.querySelectorAll('.choose :is(select, input)[id^=place]')) s.value = ''; });
