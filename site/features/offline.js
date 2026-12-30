// {"on": ["town"], "needs": "offline"}
/* "Use this town without a connection": keeps the files of the town on the device, says from when they are, and removes them again.
   site/sw.js keeps and opens them. Nothing is stored and no service worker is there before the visitor presses "Keep".
   The page has a manifest, which makes it an app for the home screen, only while this is open or was opened. */
const ICON = 'icons/app-180.png';
let install = null, drawn = () => {};       // the browser's own offer to put the site on the home screen
const busy = {};                             // {town: "12 of 90"} while a town is fetched, also when the visitor changes the language meanwhile
addEventListener('beforeinstallprompt', e => { e.preventDefault(); install = e; drawn(); });
addEventListener('appinstalled', () => { install = null; drawn(); });

const asApp = () => navigator.standalone === true || matchMedia('(display-mode: standalone)').matches;
const onApple = () => navigator.standalone === false;      // only the browsers of an iPhone or iPad have it. There an app on the home screen does not see what the browser keeps

function describe(lang) {
  for (const [rel, href] of [['manifest', `app-${lang}.webmanifest`], ['apple-touch-icon', ICON]]) {
    const e = document.head.querySelector(`link[rel="${rel}"]`) || document.head.appendChild(Object.assign(document.createElement('link'), { rel }));
    if (e.getAttribute('href') !== href) e.href = href;
  }
}
/** Asks site/sw.js, and hears how far it is. */
function ask(worker, what, tell = () => {}) {
  return new Promise((ok, no) => {
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = ({ data }) => data.answer ? ok(data.answer) : data.failed ? no(Object.assign(Error(data.why), { full: data.failed === 'full' })) : tell(data);
    worker.postMessage(what, [port2]);
  });
}
/** The script of this registration, once it runs. Not from serviceWorker.ready: after "Remove" the engine of iPhones still answers there with the one that is gone. */
const started = r => r.active || new Promise((ok, no) => {
  const w = r.installing || r.waiting;
  w.addEventListener('statechange', () => { if (r.active) ok(r.active); else if (w.state === 'redundant') no(Error('sw.js did not start')); });
});
const worker = async () => (await navigator.serviceWorker.getRegistration())?.active;

export default {
  async town(box, app) {
    const { town, T, num, esc, get, fault } = app, lang = document.documentElement.lang === 'el' ? 'el' : 'en', text = (k, v) => T('offline.'+k, v), name = T('area.' + town);
    describe(lang);
    const w = await worker(), state = w ? await ask(w, { ask: 'state' }) : { towns: [] }, kept = state.towns.includes(town), others = state.towns.filter(t => t !== town);
    const index = kept ? null : await get('kept/index.json').catch(() => null), size = index?.towns[town]?.kb;
    if (!kept && !size) { box.innerHTML = `<p>${text('need_connection')}</p>`; return; }
    if (others.length) await app.everyTown().catch(() => {}); // for their names
    const day = d => new Date(d).toLocaleString(lang === 'el' ? 'el-GR' : 'en-GB', { dateStyle: 'long', timeStyle: 'short', hourCycle: 'h23' });
    const works = text(document.getElementById('walk').hidden ? 'works' : 'works_routes', { town: name });
    box.innerHTML = (kept
      ? `<p><b>${text('kept', { town: name })}</b> ${text('checked', { date: day(state.checked) })}</p><p>${text('renewed')}</p><button id="offline-drop">${text('drop', { town: name })}</button>`
      : `<p>${works}</p>${onApple() ? `<p>${text('apple_first')}</p>` : ''}<button id="offline-keep">${text('keep', { town: name })}</button><p class="s" style="margin:6px 0 0">${text('size', { n: num(size / 1000, 1) })}</p>`)
      + `<p id="offline-said" class="s" role="status" tabindex="-1" style="margin:10px 0"></p>`
      + (others.length ? `<p>${text('others', { towns: others.map(t => esc(T('area.' + t))).join(', ') })}</p>` : '')
      + `<div id="offline-app"></div><details class="rest"><summary>${text('limits')}</summary><p>${text('not_there')}</p><p>${text('where')} <a href="privacy#browser">${T('legal.privacy')}</a></p></details>`;
    const $ = id => box.querySelector('#offline-' + id), said = $('said'), again = async () => { if (!box.isConnected) return; await this.town(box, app); box.querySelector('#offline-said')?.focus({ preventScroll: true }); };

    drawn = () => {
      const at = $('app'); if (!at || asApp() || (onApple() && !kept)) return;
      at.innerHTML = install ? `<button id="offline-install">${text('install')}</button>` : `<p>${text(onApple() ? 'apple_app' : 'app')}</p>`;
      if (install) $('install').onclick = async () => { const offer = install; install = null; offer.prompt(); await offer.userChoice.catch(() => {}); drawn(); };
    };
    drawn();

    if (kept) {
      $('drop').onclick = async e => {
        e.currentTarget.disabled = true;
        try { await ask(await worker(), { ask: 'drop', town }); await again(); if (box.isConnected) box.querySelector('#offline-said').textContent = text('dropped', { town: name }); }
        catch (x) { fault(x, 'removing a kept town'); said.textContent = text('not_dropped'); }
      };
      return;
    }
    const wait = () => { $('keep').disabled = true; said.textContent = busy[town].text(); };
    if (busy[town]) { busy[town].show = wait; busy[town].again = again; wait(); }
    $('keep').onclick = async () => {
      const own = (busy[town] = { done: 0, all: 0, show: wait, again, text: () => T('offline.fetching', { n: own.all ? Math.floor(100 * own.done / own.all) : 0 }) }); wait();
      let failed;
      try {
        const there = await started(await navigator.serviceWorker.register('sw.js', { updateViaCache: 'none' }));
        navigator.storage?.persist?.().catch(() => {});       // asks the browser not to clear it when space is short. It may say no
        await ask(there, { ask: 'keep', town }, ({ done, all }) => { const was = own.text(); own.done = done; own.all = all; if (own.text() !== was) own.show(); });
      } catch (x) { failed = x; }
      delete busy[town];
      if (failed && !failed.full && navigator.onLine) fault(failed, 'keeping a town');
      if (failed && !(await worker().then(w => w && ask(w, { ask: 'state' })).catch(() => null))?.towns.length) await navigator.serviceWorker.getRegistration().then(r => r?.unregister()).catch(() => {});      // nothing is kept, so nothing stays
      await own.again(); if (failed) { const e = document.getElementById('offline-said'); if (e) e.textContent = T(failed.full ? 'offline.full' : 'offline.failed'); }
    };
  },
};
