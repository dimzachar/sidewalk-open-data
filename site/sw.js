/* Opens the towns that a visitor keeps on the device when there is no connection. It is a service worker: a script that the browser keeps and asks about every file of the site.

   It is there only for visitors who pressed "Keep" in site/features/offline.js, and goes away with the last town they remove.
   The great risk of such a script is an old version of the site that never leaves, so:
   - With a connection every page comes from the site, never from the copy. The copy answers only when the site does not, or not within WAIT.
   - Every visit with a connection compares the copy with kept/index.json, and brings what changed. "Changed" is any difference, so going back to an older version of the site
     reaches the copies as well. A town that is no longer on the site leaves the device.
   - When the connection breaks under a page of the site, a file of the copy fills in only if the copy was compared with the site in the last day. Otherwise the page says that
     something did not load, and opening it again shows the copy with its date.
   - A new copy is complete, with every file checked against its fingerprint, before the old one goes. A page never gets files of two versions.
   - The browser itself asks for this file at each visit, past its own store. scripts/build_kept.py puts site/sw-off.js in its place when data/offline.json says off:
     that removes the copies and itself. So an address /sw.js must always exist.
   scripts/build_kept.py writes the lists of files and explains them. */
const NONE = __NONE__;      // the page for what is not kept, as HTML
const WAIT = 6000;          // ms without an answer before the copy opens
const RECENT = 24 * 3600e3;  // ms since the last comparison in which the copy may stand in for a single file of the current site
const AT_ONCE = 6;          // files fetched side by side
const NAME = 'kept-', RECORD = 'kept/record', CHECKED = 'kept/checked', OPENED = 'kept/opened/';

const full = path => new URL(path, registration.scope).href;
const json = x => new Response(JSON.stringify(x), { headers: { 'Content-Type': 'application/json' } });
const ours = async () => (await caches.keys()).filter(n => n.startsWith(NAME)).sort().reverse();

/** The copy on this device, or null. Its record is written last, so a copy that was never finished has none. */
async function copy() {
  for (const name of await ours()) {
    const cache = await caches.open(name), record = await cache.match(full(RECORD));
    if (record) return { name, cache, record: await record.json(), checked: await (await cache.match(full(CHECKED)))?.json() };
  }
  return null;
}
async function clear() { for (const n of await ours()) await caches.delete(n); await registration.unregister(); }

async function fresh(path) {
  const r = await fetch(full(path), { cache: 'no-cache', signal: AbortSignal.timeout(60000) });
  if (!r.ok) throw Error(`${path}: ${r.status}`);
  return r;
}
async function fingerprint(bytes) {
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(b => b.toString(16).padStart(2, '0')).join('').slice(0, 20);
}
async function checked(path, wanted) {
  const r = await fresh(path), bytes = await r.arrayBuffer();
  if (await fingerprint(bytes) !== wanted) throw Error(`${path} is not the file of this version`);
  return new Response(bytes, { headers: { 'Content-Type': r.headers.get('Content-Type') || 'application/octet-stream' } });      // a new answer, because a page may not come from one that was led on
}

/** Makes the copy hold these towns, as the site has them now. Gives null when none is left. tell(done, all) hears how far it is. */
async function bring(towns, tell = () => {}) {
  const old = await copy(), index = await (await fresh('kept/index.json')).json(), versions = {};
  if (!index.towns) throw Error('kept/index.json has no towns');
  for (const t of towns) if (Object.hasOwn(index.towns, t)) versions[t] = index.towns[t].v;
  if (!Object.keys(versions).length) { await clear(); return null; }
  const now = json(new Date().toISOString());
  if (old && JSON.stringify(old.record.versions) === JSON.stringify(versions)) { await old.cache.put(full(CHECKED), now); return old.record; }

  const files = {};
  for (const [t, v] of Object.entries(versions)) {
    files[`kept/${t}.json`] = v;      // the list itself is kept too, because dropping a town needs the lists of the others
    for (const [path, f] of Object.entries(await (await checked(`kept/${t}.json`, v)).json())) if ((files[path] ??= f) !== f) throw Error(`${path} is in two versions`);
  }
  const name = NAME + Math.max(Date.now(), old ? Number(old.name.slice(NAME.length)) + 1 : 0), cache = await caches.open(name);
  try {
    const left = Object.entries(files), all = left.length; let done = 0;
    // all of them end before a failed copy is deleted, so that none writes to it later
    const ends = await Promise.allSettled(Array.from({ length: AT_ONCE }, async () => {
      for (let next; (next = left.pop());) {
        const [path, f] = next, same = old?.record.files[path] === f && await old.cache.match(full(path));
        try { await cache.put(full(path), same || await checked(path, f)); } catch (e) { left.length = 0; throw e; }
        tell(++done, all);
      }
    }));
    const bad = ends.find(x => x.reason); if (bad) throw bad.reason;
    await cache.put(full(CHECKED), now);
    await cache.put(full(RECORD), json({ versions, files }));
  } catch (e) { await caches.delete(name); throw e; }
  for (const n of await ours()) if (n !== name) await caches.delete(n);
  return { versions, files };
}

// one thing at a time, so that two pages never make a copy side by side
let turn = Promise.resolve();
const inTurn = work => (turn = turn.then(work, work));
const compare = () => inTurn(async () => { const c = await copy(); return c && bring(Object.keys(c.record.versions)); });

/* ---- what the browser asks for */

const fromCopy = new Map();      // whether a page that is open came from the copy. The browser may stop this script at any time, so the copy notes it too
async function opened(id) {
  if (!id) return false;
  if (!fromCopy.has(id)) fromCopy.set(id, !!await (await copy())?.cache.match(full(OPENED + id)));
  return fromCopy.get(id);
}
const kept = async url => (await copy())?.cache.match(url, { ignoreSearch: true });
/** For a page that came from the site when the connection breaks. That page does not say that it shows a copy, so an old one must not fill in for it. */
const recent = async url => Date.now() - Date.parse((await copy())?.checked) < RECENT ? kept(url) : null;

/** A page out of the copy. It knows that it is one, so that it says so (site/kept.js) and does not lead on to a new address of the site (scripts/forward.py). */
async function pageOfCopy(event) {
  const c = await copy(), url = new URL(event.request.url), found = await c?.cache.match(url.origin + url.pathname);
  if (!found) return null;
  const open = new Set((await clients.matchAll({ type: 'window', includeUncontrolled: true })).map(x => x.id)), id = event.resultingClientId;
  for (const r of await c.cache.keys()) if (r.url.startsWith(full(OPENED)) && !open.has(r.url.slice(full(OPENED).length))) await c.cache.delete(r);
  if (id) { fromCopy.set(id, true); await c.cache.put(full(OPENED + id), json(1)); }
  const about = JSON.stringify({ towns: Object.keys(c.record.versions), checked: c.checked }), map = [full(''), full('el')].includes(url.origin + url.pathname);
  let page = await found.text();
  // a visitor who last opened a town that is not kept starts in one that is
  page = page.replace('<head>', () => `<head><script>self.KEPT=${about};${map ? "if(!location.hash){let t='';try{t=localStorage.getItem('town')||''}catch{}if(!KEPT.towns.includes(t.replace(/-\\d+$/,'')))history.replaceState(null,'','#'+KEPT.towns[0])}" : ''}</script>`);
  if (map) page = page.replace('</body>', () => '<script src="kept.js"></script></body>');
  return new Response(page, { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': "frame-ancestors 'self'" } });
}

async function page(event) {
  const site = fetch(event.request).catch(() => null);
  const first = await Promise.race([site, new Promise(ok => setTimeout(ok, WAIT, 'late'))]);
  const well = r => r && r !== 'late' && r.status < 500;
  if (well(first)) { event.waitUntil(compare().catch(() => {})); return first; }
  const own = await pageOfCopy(event).catch(() => null);
  if (own) return own;
  return (await site) || new Response(NONE, { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': "frame-ancestors 'self'" } });
}

async function file({ request, clientId }) {
  const own = await opened(clientId).catch(() => false);
  if (own) { const hit = await kept(request.url).catch(() => null); if (hit) return hit; }
  try { return await fetch(request); }
  catch (e) { const hit = !own && await recent(request.url).catch(() => null); if (hit) return hit; throw e; }
}

addEventListener('install', () => skipWaiting());
addEventListener('activate', e => e.waitUntil(clients.claim()));
addEventListener('fetch', e => {
  const { request } = e, url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin || /^\/(api\/|mcp$)/.test(url.pathname) || request.destination === 'iframe') return;
  e.respondWith(request.mode === 'navigate' ? page(e) : file(e));
});

/* ---- what the page asks for: keep or drop a town, look for a newer version, or say what is kept */
addEventListener('message', e => {
  const port = e.ports[0], { ask, town } = e.data || {}; if (!port) return;
  const state = async () => { const c = await copy(); return { towns: c ? Object.keys(c.record.versions) : [], checked: c?.checked }; };
  const work = {
    state,
    keep: () => inTurn(async () => { const { towns } = await state(); await bring([...new Set([...towns, town])], (done, all) => port.postMessage({ done, all })); return state(); }),
    // without a connection too, so nothing is fetched here: the files of the town go, and the rest of the copy stays
    drop: () => inTurn(async () => {
      const c = await copy(); if (!c) return state();
      const { versions } = c.record; delete versions[town];
      if (!Object.keys(versions).length) { await clear(); return { towns: [] }; }
      const files = {};
      for (const t in versions) Object.assign(files, { [`kept/${t}.json`]: versions[t] }, await (await c.cache.match(full(`kept/${t}.json`))).json());
      await c.cache.put(full(RECORD), json({ versions, files }));
      for (const path in c.record.files) if (!files[path]) await c.cache.delete(full(path));
      return state();
    }),
    compare: async () => { await compare(); return state(); },
  }[ask];
  if (work) e.waitUntil(work().then(answer => port.postMessage({ answer }), x => port.postMessage({ failed: x.name === 'QuotaExceededError' ? 'full' : 'other', why: String(x.message).slice(0, 200) })));
});
