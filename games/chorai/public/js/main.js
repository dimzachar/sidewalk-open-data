// The screen and the player. The rules are in engine.js.
import * as THREE from '../vendor/three.module.min.js';
import { Game, FLOOR, SPEED, TICK } from './engine.js';
import { Kit, ease } from './build.js';
import { LOOKS, Person, Pigeon } from './people.js';
import { Stage, gone, label } from './stage.js';
import { mute, sound, wake, rest, hurry } from './sound.js';
import { T, lang, metres, speak, streetName } from './text.js';

const MAP = 'https://sidewalk-map.q2wz0v.workers.dev';
const $ = (id) => document.getElementById(id);
const touch = matchMedia('(pointer: coarse)').matches;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const kept = { get: (k) => { try { return localStorage.getItem(`chorai.${k}`); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(`chorai.${k}`, v); } catch { /* a private window */ } } };

let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true }); } catch { /* shown below */ }
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(42, 1, 0.5, 220);
scene.background = new THREE.Color('#7fc8f0'); scene.fog = new THREE.Fog('#a9dbf5', 45, 130);
scene.add(new THREE.HemisphereLight('#ffffff', '#c9b08a', 1.9));
const sun = new THREE.DirectionalLight('#fff1d6', 2.3);
sun.position.set(-8, 20, 11); sun.castShadow = true; sun.shadow.mapSize.setScalar(touch ? 1024 : 2048);
Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -12, near: 2, far: 45 }); scene.add(sun);
if (renderer) { renderer.setPixelRatio(Math.min(devicePixelRatio, touch ? 1.6 : 2)); renderer.shadowMap.enabled = true; }
const stage = new Stage(scene);

let bank, game, me, view = 'home', q = null, round = 0, deadline = 0, asking = false, truthNow = null, fellAt = null, past = [], wantShot = 0, picture = null, last = null;
const people = new Map();       // everybody on the stage: their figure, and where they are going
const splats = [], keys = new Set(), stick = { on: false, x: 0, z: 0 };
let clock = 0;                  // the time of the game in milliseconds. It stands still while the page is not in sight
let vx = 0, vz = 0, slowed = 0, rested = 0, sentAt = 0;

// ---- people

function add(p) {
  if (people.has(p.id)) remove(p.id);
  const body = new Person({ ...LOOKS[p.look] }), o = { ...p, body, to: { x: p.x, z: p.z, r: p.r }, y: 0, vy: 0, mode: p.alive ? 'stand' : 'bird', lunge: 0 };
  body.group.position.set(p.x, 0, p.z);
  o.tag = label(p.name, { color: p.id === 'me' ? '#ffe14a' : '#ffffff', high: 0.62 });
  scene.add(body.group, o.tag); people.set(p.id, o);
  if (p.id === 'me') me = o;
  return o;
}
function remove(id) { const o = people.get(id); if (!o) return; gone(o.tag); o.body.group.removeFromParent(); o.bird?.group.removeFromParent(); people.delete(id); }
function bird(o) {
  o.mode = 'bird'; o.body.group.visible = false; o.bird = new Pigeon(); scene.add(o.bird.group);
  o.x = clampTo(o.x, FLOOR.x); o.to.x = o.x; o.y = 3.4;
}

// ---- what the rules say

function hear(m) {
  if (m.k === 'room') { [...people.keys()].forEach(remove); m.people.forEach(add); }
  if (m.k === 'in') add(m.p);
  if (m.k === 'out') remove(m.id);
  if (m.k === 'p') for (const [id, x, z, r] of m.l) if (id !== 'me' && people.has(id)) people.get(id).to = { x, z, r };
  if (m.k === 'ask') {
    ({ q, round } = m); truthNow = null; asking = true; deadline = clock + m.left;
    stage.show(q); signs(); card(); shout(''); hurry(Math.min(1, round / 12)); sound('bell');
    $('standing').textContent = T('left', { n: m.alive });
    if (me.mode === 'bird' && fellAt === round - 1) shout(T('pigeon'));
  }
  if (m.k === 'reveal') {
    asking = false; truthNow = m.truth;
    past.push({ q, truth: m.truth });
    for (const [id, x, z] of m.l) if (people.has(id)) Object.assign(people.get(id).to, { x, z });
    stage.answer(m.truth, m.saved, [m.truth.a, m.truth.b].map((w) => w && wide(w)), (what, fits) => {
      if (view !== 'game') return;
      if (what === 'land') { sound(q.type === 'fit' ? (fits ? 'coin' : 'wood') : 'coin'); card(); }
      if (what === 'floor') {
        if (m.saved) { shout(T('saved')); sound('cheer'); return; }
        for (const id of m.fell) { const o = people.get(id); if (o) { o.mode = 'fall'; o.vy = 3.4; o.spin = (Math.random() - 0.5) * 5; } }
        if (m.fell.length) { sound('whoosh'); sound('yell'); wantShot = 0.42; }
        if (m.fell.includes('me')) { fellAt = round; const b = q.type === 'pair' && me.x > 0; last = { street: b ? q.b : q.a, width: b ? m.truth.b : m.truth.a, round }; shout(T('fell')); }
        else if (me.mode === 'stand') { shout(T('right')); sound('coin'); }
        else shout(m.fell.length ? T('fallen', { n: m.fell.length }) : T('none_fell'));
        $('standing').textContent = T('left', { n: [...people.values()].filter((o) => o.mode === 'stand').length });
      }
    });
  }
  if (m.k === 'push') {
    const by = people.get(m.id); if (by) { by.lunge = 1; if (m.id !== 'me' || m.hit.length) sound('grunt'); }
    for (const [id, x, z] of m.hit) { const o = people.get(id); if (o) o.body.shake = 1; if (id === 'me') { vx = x * 13; vz = z * 13; sound('thud'); } }
  }
  if (m.k === 'drop') {
    const s = new Kit().ball('#f7f7ee', [0, 0, 0], [0.75, 0.05, 0.6]).ball('#e9e9da', [0.3, 0, 0.2], [0.35, 0.05, 0.3]).mesh(false);
    s.position.set(m.x, 3, m.z); s.userData.born = stage.now; scene.add(s); splats.push(s); sound('splat');
    for (const id of m.hit) { const o = people.get(id); if (o) o.body.shake = 1; if (id === 'me') slowed = clock + 1500; }
  }
  if (m.k === 'over') over(m);
}

// ---- the texts of a game

const town = (s) => bank.towns[s.t][lang];
const link = (s) => `${MAP}/${s.t}?street=${encodeURIComponent(s.id)}&at=${s.at.join(',')}`;
const wide = ([a, b]) => (b === 0 ? T('is_none') : b >= 99 ? T('is_over', { a: metres(a) }) : a === b ? T('is_one', { a: metres(a) }) : a === 0 ? T('is_under', { b: metres(b) }) : T('is_class', { a: metres(a), b: metres(b) }));
const el = (tag, text, more = {}) => Object.assign(document.createElement(tag), { textContent: text ?? '' }, more);
const mapLink = (s, text) => el('a', text, { href: link(s), target: '_blank', rel: 'noopener' });
const signs = () => (q?.type === 'pair' ? stage.sign('A', 'B') : stage.sign(T('yes'), T('no')));
function shout(text) { $('shout').textContent = text; }

function card() {
  if (!q) return;
  $('round').textContent = T('round', { n: round });
  const h = $('streets'), known = truthNow && !asking;
  h.replaceChildren();
  if (q.type === 'pair') {
    $('what').textContent = `${T('pair')} (${town(q.a)})`;
    h.append(`A: ${q.a.n}`, el('br'), `B: ${q.b.n}`);
    $('size').replaceChildren(...(known ? [`A: ${wide(truthNow.a)}, B: ${wide(truthNow.b)}`] : []));
    return;
  }
  $('what').textContent = q.type === 'any' ? T('any') : T(`item.${q.item}`);
  h.append(q.a.n, el('small', town(q.a)));
  const size = $('size');
  if (known) size.replaceChildren(`${wide(truthNow.a)} `, mapLink(q.a, T('see')));
  else size.replaceChildren(q.type === 'fit' ? `${T('fit')} (${T('wide', { w: metres(q.size) })})` : '');
}

function over(m) {
  const won = m.winners.includes('me'), names = m.winners.map((id) => people.get(id)?.name).filter(Boolean);
  const lost = last;
  asking = false; view = 'end'; q = null; rest(true); hurry(0);
  $('top').hidden = $('act').hidden = true;
  const texts = () => {
    $('verdict').textContent = won ? (names.length > 1 ? T('won_with', { n: names.length - 1 }) : T('won')) : T('lost', { street: streetName(lost.street.n) }).replace(/^./, (c) => c.toUpperCase());
    $('sub').textContent = won ? T('round', { n: m.round }) : `${T('lost_at', { town: town(lost.street), n: lost.round })}. ${wide(lost.width)}`;
    $('who').textContent = won ? '' : names.length ? T(names.length > 1 ? 'winners' : 'winner', { name: names.join(', ') }) : T('all_fell');
    $('send').textContent = T('share_it');
    $('list').replaceChildren(...past.flatMap(({ q: p, truth }) => (p.b ? [[p.a, truth.a], [p.b, truth.b]] : [[p.a, truth.a]])).map(([s, w]) => { const li = el('li'); li.append(mapLink(s, `${s.n}, ${town(s)}`), ` ${wide(w)}`); return li; }));
    end.brag = won ? T('brag_won', { n: m.round }) : T('brag_lost', { street: streetName(lost.street.n), town: town(lost.street), n: lost.round }).replace(/^./, (c) => c.toUpperCase());
    draw(won, lost);
  };
  end.texts = texts; texts();
  $('end').hidden = false; $('again').focus(); $('end').scrollTop = 0;
  sound(won ? 'cheer' : 'horn');
}
const end = { brag: '', texts: null };

// The picture to send: the moment of the fall, with the street that did it
function draw(won, lost) {
  const img = $('shot');
  if (!picture) { img.hidden = true; return; }
  const c = document.createElement('canvas'); c.width = 1080; c.height = 1350;
  const g = c.getContext('2d'), font = (w, s) => `${w} ${s}px Commissioner, system-ui, sans-serif`;
  g.fillStyle = '#fffaf0'; g.fillRect(0, 0, 1080, 1350);
  const k = Math.max(1080 / picture.width, 860 / picture.height), w = 1080 / k, h = 860 / k;
  g.drawImage(picture, (picture.width - w) / 2, clamp01((picture.height - h) * 0.62, picture.height - h), w, h, 0, 0, 1080, 860);
  g.fillStyle = '#d62f45'; g.fillRect(0, 860, 1080, 14);
  const write = (text, y, size, weight, color) => { g.fillStyle = color; g.textAlign = 'center'; do g.font = font(weight, size); while (g.measureText(text).width > 980 && (size -= 4) > 24); g.fillText(text, 540, y); };
  const street = won ? null : streetName(lost.street.n);
  write(won ? T('won') : T('lost', { street }).replace(/^./, (x) => x.toUpperCase()), 985, 78, 800, '#1d1b3a');
  write(won ? T('round', { n: round }) : T('lost_at', { town: town(lost.street), n: lost.round }), 1055, 44, 500, '#1d1b3a');
  if (!won) write(wide(lost.width), 1120, 44, 500, '#1d1b3a');
  write(T('title'), 1255, 112, 800, '#d62f45');
  write(MAP.replace('https://', ''), 1315, 30, 500, '#5a5670');
  img.src = c.toDataURL('image/jpeg', 0.88); img.alt = end.brag; img.hidden = false;
}
const clamp01 = (v, most) => Math.max(0, Math.min(most, v));

// ---- the start, and the buttons

function begin() {
  wake(); rest(false);
  const name = $('name').value.trim() || T('me');
  kept.set('name', $('name').value.trim());
  past = []; last = null; fellAt = null; picture = null; view = 'game';
  $('home').hidden = $('end').hidden = true; $('top').hidden = $('act').hidden = false;
  document.activeElement?.blur();
  splats.splice(0).forEach((s) => s.removeFromParent());
  game = new Game({ streets: bank.streets, send: (_, m) => hear(m) });
  game.enter('me', { name, look }, clock);
  const where = $('where').value;
  game.start({ bots: true, towns: where ? [where] : null }, clock);
  rested = -9999; slowed = 0;
  me.x = me.to.x = 0; me.z = me.to.z = 1; vx = vz = 0;
}
function act() {
  if (view !== 'game' || !me) return;
  const now = clock, bird_ = me.mode === 'bird', wait = bird_ ? 2500 : 1400;
  if (now - rested < wait || (me.mode !== 'stand' && !bird_)) return;
  rested = now;
  tellPlace(now, true);
  game.hear('me', { k: bird_ ? 'drop' : 'push' }, now);
}
function tellPlace(now, at_once) {
  if (!at_once && now - sentAt < 80) return;
  sentAt = now;
  game.hear('me', { k: 'm', x: me.x, z: me.z, r: me.r }, now);
}

let look = Number(kept.get('look') ?? Math.floor(Math.random() * LOOKS.length)) % LOOKS.length || 0, model;
function dress() { model?.group.removeFromParent(); model = new Person({ ...LOOKS[look] }); model.group.scale.setScalar(2.1); scene.add(model.group); kept.set('look', look); }

function words() {
  document.title = T('title');
  document.querySelectorAll('[data-t]').forEach((e) => { e.textContent = T(e.dataset.t); });
  $('name').placeholder = T('name'); $('name').setAttribute('aria-label', T('name'));
  $('how').textContent = T(touch ? 'how_touch' : 'how_keys');
  $('lang').textContent = lang === 'el' ? 'English' : 'Ελληνικά'; $('sound').textContent = T('sound');
  $('play').textContent = bank ? T('play') : T('wait');
  if (bank) {
    const was = $('where').value;
    $('where').replaceChildren(el('option', T('everywhere'), { value: '' }), ...Object.entries(bank.towns).filter(([t]) => bank.streets.filter((s) => s.t === t).length > 30).map(([t, v]) => el('option', v[lang], { value: t })).sort((a, b) => a.textContent.localeCompare(b.textContent, lang)));
    $('where').value = was;
    $('credits').replaceChildren(...Object.values(bank.towns).map((t) => el('li', `${t[lang]}. ${t.credit[lang]}`)));
  }
  signs(); card();
  if (view === 'end') end.texts();
}

speak(kept.get('lang') ?? (/^el/.test(navigator.language) ? 'el' : 'en'));
$('name').value = kept.get('name') ?? '';
$('start').onsubmit = (e) => { e.preventDefault(); begin(); };
$('again').onclick = begin;
$('look').onclick = () => { look = (look + 1) % LOOKS.length; dress(); };
$('lang').onclick = () => { speak(lang === 'el' ? 'en' : 'el'); kept.set('lang', lang); words(); };
$('sound').onclick = () => { const on = $('sound').getAttribute('aria-pressed') !== 'true'; $('sound').setAttribute('aria-pressed', on); mute(!on); };
$('act').onpointerdown = (e) => { e.preventDefault(); act(); };
$('send').onclick = async () => {
  const text = `${end.brag} ${MAP}`;
  try {
    const file = $('shot').hidden ? null : new File([await (await fetch($('shot').src)).blob()], 'chorai.jpg', { type: 'image/jpeg' });
    if (file && navigator.canShare?.({ files: [file] })) { await navigator.share({ text, files: [file] }); return; }
  } catch (e) { if (e.name === 'AbortError') return; }
  try { await navigator.clipboard.writeText(text); $('send').textContent = T('copied'); } catch { /* nothing to do: the picture can still be saved */ }
};

const KEY = { ArrowLeft: 'l', KeyA: 'l', ArrowRight: 'r', KeyD: 'r', ArrowUp: 'u', KeyW: 'u', ArrowDown: 'd', KeyS: 'd' };
addEventListener('keydown', (e) => {
  if (view !== 'game') return;
  if (KEY[e.code]) { keys.add(KEY[e.code]); e.preventDefault(); }
  if (e.code === 'Space') { e.preventDefault(); if (!e.repeat) act(); }
});
addEventListener('keyup', (e) => keys.delete(KEY[e.code]));
addEventListener('blur', () => { keys.clear(); stick.on = false; });
const canvas = $('view');
canvas.onpointerdown = (e) => { if (view !== 'game' || stick.on) return; Object.assign(stick, { on: true, id: e.pointerId, ox: e.clientX, oy: e.clientY, x: 0, z: 0 }); canvas.setPointerCapture(e.pointerId); };
canvas.onpointermove = (e) => { if (!stick.on || e.pointerId !== stick.id) return; const dx = e.clientX - stick.ox, dy = e.clientY - stick.oy, far = Math.hypot(dx, dy) || 1, s = Math.min(1, far / 45); stick.x = dx / far * s; stick.z = dy / far * s; };
canvas.onpointerup = canvas.onpointercancel = (e) => { if (e.pointerId === stick.id) stick.on = false; };

// ---- every frame

function steer(dt, now) {
  let x = 0, z = 0;
  if (stick.on) ({ x, z } = stick);
  else { x = (keys.has('r') ? 1 : 0) - (keys.has('l') ? 1 : 0); z = (keys.has('d') ? 1 : 0) - (keys.has('u') ? 1 : 0); const f = Math.hypot(x, z); if (f > 1) { x /= f; z /= f; } }
  const free = me.mode === 'bird' || (me.mode === 'stand' && asking && now < deadline);
  if (!free) x = z = 0;
  const speed = SPEED * (me.mode === 'bird' ? 1.25 : now < slowed ? 0.35 : 1), s = ease(Math.hypot(vx, vz) > SPEED * 1.4 ? 4 : 11, dt);
  vx += (x * speed - vx) * s; vz += (z * speed - vz) * s;
  if (!free && me.mode === 'stand' && !asking) vx = vz = 0;
  me.x = clampTo(me.x + vx * dt, FLOOR.x); me.z = clampTo(me.z + vz * dt, FLOOR.z);
  if (me.mode === 'stand' && asking) for (const o of people.values()) { // nobody stands inside somebody else
    if (o === me || o.mode !== 'stand') continue;
    const dx = me.x - o.x, dz = me.z - o.z, far = Math.hypot(dx, dz);
    if (far < 0.75 && far > 0.01) { me.x = clampTo(me.x + dx / far * (0.75 - far) * 0.5, FLOOR.x); me.z = clampTo(me.z + dz / far * (0.75 - far) * 0.5, FLOOR.z); }
  }
  if (x || z) me.r = turn(me.r, Math.atan2(x, z), ease(16, dt));
  me.moving = Math.hypot(vx, vz);
  if (me.mode === 'bird' || asking) tellPlace(now, false);
}
const clampTo = (v, most) => Math.max(-most, Math.min(most, v));
const turn = (a, b, s) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * s;

function place(o, dt) {
  if (o !== me && o.mode !== 'fall') {
    const s = ease(12, dt), x = o.x, z = o.z;
    o.x += (o.to.x - o.x) * s; o.z += (o.to.z - o.z) * s; o.r = turn(o.r, o.to.r, s);
    o.moving = Math.hypot(o.x - x, o.z - z) / Math.max(dt, 0.001);
  }
  const g = o.body.group;
  if (o.mode === 'fall') {
    o.vy -= 24 * dt; o.y += o.vy * dt; g.rotation.z += o.spin * dt; o.body.armsUp(stage.now); o.body.walk(dt, 5);
    if (o.y < -26) { g.rotation.z = 0; bird(o); }
  }
  if (o.mode === 'bird') {
    o.y += (3.4 + Math.sin(stage.now * 2 + o.look) * 0.25 - o.y) * ease(3, dt);
    o.bird.group.position.set(o.x, o.y, o.z); o.bird.group.rotation.y = o.r; o.bird.fly(stage.now, o.moving);
  } else {
    o.lunge = Math.max(0, o.lunge - dt * 3.5);
    g.position.set(o.x + Math.sin(o.r) * o.lunge * 0.35, o.y, o.z + Math.cos(o.r) * o.lunge * 0.35); g.rotation.y = o.r;
    if (o.mode === 'stand') { o.body.walk(dt, o.moving > 0.3 ? o.moving : 0); if (o.lunge > 0) [0, 1].forEach((i) => o.body.reach(i, (i ? 1 : -1) * 0.2, 1.15, 0.75)); else o.body.swingArms(); }
  }
  o.tag.visible = o.mode === 'stand' || (o === me && o.mode === 'bird');
  o.tag.position.set(o.x, o.y + (o.mode === 'bird' ? 0.95 : 2.4), o.z);
}

const aim = new THREE.Vector3(0, 1, -3);
function look_(dt) {
  const w = innerWidth, h = innerHeight, tall = w / h;
  if (camera.aspect !== tall || canvas.dataset.size !== `${w}x${h}`) { canvas.dataset.size = `${w}x${h}`; camera.aspect = tall; camera.updateProjectionMatrix(); renderer.setSize(w, h, false); }
  const half = Math.tan((camera.fov * Math.PI) / 360), home = view === 'home', s = calm ? 1 : ease(3.5, dt);
  // far enough back for the whole floor, on a wide screen and on a tall one
  const back = Math.max(22.5, 10.8 / (half * tall) + 1);
  const to = home ? (tall > 1 ? [-2.6, 5, 17] : [0, 4.6, 23]) : [0, back * 0.52 + 1.5, back * 0.84], at = home ? (tall > 1 ? [-2.6, 2.6, 0] : [0, -1.6, 0]) : [0, tall > 1 ? 1.4 : 2.2, -2.6];
  if (!look_.set) { camera.position.set(...to); aim.set(...at); look_.set = true; }
  camera.position.x += (to[0] - camera.position.x) * s; camera.position.y += (to[1] - camera.position.y) * s; camera.position.z += (to[2] - camera.position.z) * s;
  aim.x += (at[0] - aim.x) * s; aim.y += (at[1] - aim.y) * s; aim.z += (at[2] - aim.z) * s;
  camera.lookAt(aim);
}

let before = 0, owed = 0, ticked = -1;
export function frame(time) {
  const dt = Math.min(0.1, (time - before) / 1000 || 0.016), now = clock += dt * 1000; before = time;
  if (view === 'game') {
    if (me.mode !== 'fall') steer(dt, now);
    owed = Math.min(owed + dt * 1000, 1000);
    while (owed >= TICK && view === 'game') { owed -= TICK; game.tick(now); }
    const left = Math.max(0, deadline - now);
    $('time').hidden = !asking;
    if (asking) { $('time').firstElementChild.style.transform = `scaleX(${clamp01(left / 11000, 1)})`; const sec = Math.ceil(left / 1000); if (sec !== ticked && sec > 0 && sec <= 3) sound('tick'); ticked = sec; }
    $('act').textContent = me.mode === 'bird' ? T('drop') : T('push'); $('act').disabled = now - rested < (me.mode === 'bird' ? 2500 : 1400) || me.mode === 'fall';
  }
  stage.update(dt);
  for (const o of people.values()) place(o, dt);
  if (model) { model.group.visible = view === 'home'; model.group.position.set(innerWidth > innerHeight ? 1.6 : 0, 0, innerWidth > innerHeight ? 3 : 5); model.group.rotation.y = Math.sin(clock / 1400) * 0.5; model.walk(dt, 0.8); model.swingArms(); }
  for (let i = splats.length - 1; i >= 0; i--) { const s = splats[i]; s.position.y = Math.max(0.05, s.position.y - dt * 14); if (stage.now - s.userData.born > 5) { s.removeFromParent(); splats.splice(i, 1); } }
  look_(dt);
  renderer.render(scene, camera);
  if (wantShot > 0 && (wantShot -= dt) <= 0 && (!picture || fellAt === round)) { picture = document.createElement('canvas'); picture.width = canvas.width; picture.height = canvas.height; picture.getContext('2d').drawImage(canvas, 0, 0); }
}

words();
if (!renderer) { $('play').textContent = T('no3d'); } else {
  dress();
  renderer.setAnimationLoop(frame);
  document.fonts?.ready.then(signs);
  fetch('streets.json').then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then((d) => { bank = d; $('play').disabled = false; words(); }).catch(() => { $('play').textContent = T('failed'); });
}
export const inside = () => ({ game, me, view, renderer });      // for the tests
