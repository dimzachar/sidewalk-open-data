/* The choice on top of /schools, /health and /stops: a town, then one of its schools, health services or stops. It opens the page of that one, with its picture and letter (school.js).
   scripts/build_school.py writes /school.json, the towns and the texts of the choice, and /school/<town>.json. Nothing is sent or stored. tests/test_place_pick.py */
import { placeChoices, townChoices, words } from './place-names.js';
const boxes = document.querySelectorAll('.choose'), own = boxes[0].dataset.of, files = {};
const load = file => (files[file] ||= fetch(`/${own}${file}.json`).then(r => { if (!r.ok) throw Error(r.status); return r.json(); }).catch(e => { delete files[file]; throw e; }));
for (const box of boxes) {
  const l = box.closest('main').lang, [town, place] = box.querySelectorAll('select'), said = box.querySelector('[role=status]');
  const failed = e => { console.error(e); said.textContent = box.dataset.failed; };
  const start = () => load('').then(({ towns, text }) => { if (town.disabled) { town.innerHTML = townChoices(words(text)(l), l, towns); town.disabled = false; } said.textContent = ''; });
  town.onchange = async () => {
    const wanted = town.value; place.disabled = true; if (!wanted) return;
    try {
      const [{ text }, { places }] = await Promise.all([load(''), load(`/${wanted}`)]);
      if (wanted === town.value) { place.innerHTML = placeChoices(words(text)(l), l, places); place.disabled = false; said.textContent = ''; }
    } catch (e) { failed(e); town.value = ''; }
  };
  place.onchange = () => { if (place.value) location.href = `/${own}#${town.value}/${place.value}`; };
  start().catch(e => { failed(e); addEventListener('online', () => start().catch(failed), { once: true }); });
  // back from the page of one, a browser may still show the choice: the same one can be chosen again
  addEventListener('pageshow', e => { if (e.persisted) place.value = ''; });
}
