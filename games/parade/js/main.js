import { makeWorld } from './world.js';
import { Round, LENGTH } from './round.js';
import { Stage, TEAM, CLASS } from './scene.js';
import { sound } from './sound.js';
import { card } from './card.js';
import { join } from './net.js';
import { T, lang, speak, store } from './text.js';

const $ = (id) => document.getElementById(id), MAPS = ['kypseli', 'exarchia', 'pangrati'], calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
let stage, world, round, link, place = MAPS.includes(store.get('place')) ? store.get('place') : 'kypseli', best = { n: 0, kinds: [] }, clock = 0, last = 0, busy = false, saved, said = {};

try { stage = new Stage($('view')); } catch { $('loading').textContent = T.broken; }
const worlds = {}, worldOf = async (id) => (worlds[id] ??= makeWorld((await import(`../maps/${id}.js`)).default));

function words() {
  document.documentElement.lang = lang;
  document.title = T.title;
  for (const el of document.querySelectorAll('[data-t]')) { const v = T[el.dataset.t]; if (typeof v === 'string') el.textContent = v; }
  $('lang').textContent = lang === 'el' ? 'English' : 'Ελληνικά';
  $('name').placeholder = T.name; $('name').setAttribute('aria-label', T.name);
  $('places').replaceChildren(...MAPS.map((id) => {
    const b = document.createElement('button');
    b.type = 'button'; b.id = 'place-' + id; b.textContent = T.places[id]; b.setAttribute('aria-pressed', id === place);
    b.onclick = () => { place = id; store.set('place', id); words(); show(); };
    return b;
  }));
  $('key').replaceChildren(...[4, 3, 2, 1, 0].map((c) => { const p = document.createElement('p'), i = document.createElement('i'), s = document.createElement('span'); i.style.background = CLASS[c]; s.textContent = `${T.cls[c]}: ${T.does[c]}`; p.append(i, s); return p; }));
}
// behind the menu the computer's lines walk by
async function show() {
  const id = place, w = await worldOf(id);
  if (id !== place || round && !round.demo) return;
  world = w; stage.load(w);
  round = new Round(w, null, { name: '', colour: 0 }, T.bots, () => {});
  round.demo = true;
  const { brain } = await import('./line.js');
  brain(round.me, 0.9);
}
async function play() {
  if (busy) return;
  busy = true;
  sound.start();
  const name = $('name').value.trim().slice(0, 14) || (lang === 'el' ? 'Εσύ' : 'You');
  store.set('name', $('name').value.trim().slice(0, 14));
  $('menu').hidden = true; $('done').hidden = true; $('loading').hidden = false;
  world = await worldOf(place);
  if (link && link.place !== place) { link.leave(); link = null; }
  if (!link) { link = await join('p-' + place, () => { link = null; if (round) round.link = null; }); if (link) link.place = place; }
  const used = (link?.peers() ?? []).map((p) => p.state.l?.c), colour = TEAM.findIndex((_, i) => !used.includes(i));
  stage.load(world);
  best = { n: 0, kinds: [] }; said = {}; $('feed').replaceChildren(); $('air').replaceChildren(); bubbles.length = 0;
  round = new Round(world, link, { name, colour: Math.max(0, colour) }, T.bots, tell);
  $('loading').hidden = true; $('hud').hidden = false; busy = false;
  note(T.hint.start, 'big', 4500);
  if (new URLSearchParams(location.search).has('test')) window.game = { round, stage, world };
}

const bubbles = [];
function note(text, kind = '', long = 2200) {
  const p = document.createElement('p');
  p.textContent = text; p.className = kind;
  $('feed').append(p);
  while ($('feed').children.length > 3) $('feed').firstChild.remove();
  setTimeout(() => p.remove(), long);
}
function bubble(text, x, z, kind = '', long = 2.6) {
  if (bubbles.length > 5) bubbles.shift().el.remove();
  const el = document.createElement('p');
  el.textContent = text; el.className = kind;
  $('air').append(el); bubbles.push({ el, x, z, left: long, up: 0 });
}
const any = (list) => list[Math.floor(Math.random() * list.length)];
function tell(what, d) {
  const me = round?.me;
  if (what === 'squeezed') {
    sound.squeezed(); $('count').animate?.([{ transform: 'scale(1.35)', color: '#ff2d2d' }, { transform: 'none' }], 350);
    const p = d.off[0];
    if (!said.quiet || said.quiet < clock) { bubble(T.kind[p.k] && Math.random() < 0.6 ? T.kind[p.k] : any(T.shout), p.x, p.z, 'angry', 3.2); said.quiet = clock + 1; }
    if (said.street !== d.edge.name) { said.street = d.edge.name; note(T.squeezed(d.edge.name || T.noname), 'bad'); }
    if (!said.cross && d.edge.cls.some((c) => c > 1 && c < 5)) { said.cross = 1; note(T.hint.cross, 'big', 4000); }
  } else if (what === 'joined') {
    sound.joined(d.n);
    if (Math.random() < 0.22) bubble(any(T.hello), me.x, me.z, '', 1.8);
  } else if (what === 'stole') { sound.stole(); note(T.stole(d.n), 'good'); }
  else if (what === 'cut') { sound.cut(); note(T.cut(d.n, d.by), 'bad'); said.back || (said.back = 1, note(T.hint.back, 'big', 3000)); }
  else if (what === 'robbed') { sound.stole(); note(T.robbed(d.n, d.who), 'good'); }
  else if (what === 'over') finish(d.board);
}

function finish(board) {
  sound.end(); setTimeout(() => sound.stop(), 900);
  $('hud').hidden = true;
  const at = board.findIndex((b) => b.mine) + 1, ruin = round.ruin();
  $('result').textContent = at === 1 ? T.won : T.place(at, board.length);
  $('final').replaceChildren(...board.map((b) => row(b)));
  const c = card(stage, { kinds: best.kinds, peak: best.n, colour: round.me.colour, ruin, place: T.places[place], site: world.map.site });
  const url = c.toDataURL('image/jpeg', 0.92);
  $('card').src = url;
  $('card').alt = `${T.peak(best.n)}. ${ruin ? `${T.then} ${ruin.name || T.noname}, ${T.spot[ruin.cls]} ${T.lost(ruin.n)}` : T.clean}`;
  saved = { url, text: ruin ? T.message(best.n, ruin.name || T.noname, T.spot[ruin.cls], ruin.n, T.places[place]) : T.messageClean(best.n, T.places[place]) };
  $('map').hidden = !ruin;
  if (ruin) $('map').href = `${world.map.site}/athens?street=${encodeURIComponent(ruin.edge.id)}&at=${ruin.edge.lat},${ruin.edge.lon}&part=${ruin.edge.part}`;
  $('tip').textContent = '';
  $('done').hidden = false; $('done').scrollTop = 0; $('again').focus({ preventScroll: true });
}
function row({ name, n, colour, bot, mine }) {
  const li = document.createElement('li'), i = document.createElement('i'), s = document.createElement('span'), b = document.createElement('b');
  i.style.background = TEAM[colour]; s.textContent = name || '…'; b.textContent = n;
  if (mine) li.className = 'mine';
  if (bot && $('hud').hidden) s.append(Object.assign(document.createElement('small'), { textContent: ' ' + T.bot }));
  li.append(i, s, b);
  return li;
}
$('save').onclick = async () => {
  const file = (lang === 'el' ? 'parelasi' : 'parade') + '.jpg', blob = await (await fetch(saved.url)).blob().catch(() => null) ?? new Blob();
  if (window.claude) {
    try { const d = await window.claude.use('downloads'); if (d) return void (await d.save({ filename: file, data: blob })); } catch { /* declined */ }
    $('tip').textContent = T.hold;
  } else Object.assign(document.createElement('a'), { href: saved.url, download: file }).click();
};
$('copy').onclick = async () => { try { await navigator.clipboard.writeText(saved.text); $('tip').textContent = T.copied; } catch { $('tip').textContent = saved.text; } };
$('again').onclick = play;
$('start').onsubmit = (e) => { e.preventDefault(); play(); };
$('other').onclick = $('quit').onclick = () => { sound.stop(); round?.end(); link?.leave(); link = null; round = null; $('hud').hidden = $('done').hidden = true; $('menu').hidden = false; $('air').replaceChildren(); bubbles.length = 0; show(); };
$('lang').onclick = () => { speak(lang === 'el' ? 'en' : 'el'); words(); show(); };
$('mute').onclick = () => { const off = $('mute').getAttribute('aria-pressed') !== 'true'; $('mute').setAttribute('aria-pressed', off); sound.mute(off); store.set('mute', off ? 1 : ''); };
if (store.get('mute')) $('mute').click();

// steering: the four arrows, or a finger or mouse that is dragged
const WAY = { ArrowUp: [0, -1], KeyW: [0, -1], ArrowDown: [0, 1], KeyS: [0, 1], ArrowLeft: [-1, 0], KeyA: [-1, 0], ArrowRight: [1, 0], KeyD: [1, 0] }, held = new Set();
const steer = (x, z) => round && !round.demo && !round.over && round.me.steer(x, z);
addEventListener('keydown', (e) => {
  if (!WAY[e.code] || $('hud').hidden) return;
  e.preventDefault();
  if (e.repeat) return;
  held.add(e.code);
  const v = [0, 0]; for (const k of held) { v[0] += WAY[k][0]; v[1] += WAY[k][1]; }
  if (v[0] || v[1]) steer(...v);
});
addEventListener('keyup', (e) => held.delete(e.code));
addEventListener('blur', () => held.clear());
let drag;
$('view').addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY, way: null }; $('view').setPointerCapture(e.pointerId); });
$('view').addEventListener('pointermove', (e) => {
  if (!drag) return;
  const x = e.clientX - drag.x, y = e.clientY - drag.y, l = Math.hypot(x, y);
  if (l < 24) return;
  const way = Math.atan2(y, x), turn = drag.way === null ? 9 : Math.abs(Math.atan2(Math.sin(way - drag.way), Math.cos(way - drag.way)));
  if (turn > 0.5) { drag.way = way; steer(x, y); }
  if (l > 60) { drag.x += (x / l) * (l - 60); drag.y += (y / l) * (l - 60); }
});
for (const n of ['pointerup', 'pointercancel']) $('view').addEventListener(n, () => (drag = null));

const mini = $('mini'), pen = mini.getContext('2d');
function plan() {
  const S = mini.width, k = S / 540, at = (v) => (v + 270) * k;
  pen.fillStyle = '#fff6e4'; pen.fillRect(0, 0, S, S); pen.lineWidth = 3.4;
  for (const e of world.edges) for (const side of [0, 1]) {
    const c = e.cls[side];
    if (c === 4 && side) continue;
    pen.strokeStyle = CLASS[c]; pen.beginPath();
    for (let i = 0; i < e.pts.length; i++) { const p = world.point(e, e.at[i], c === 4 ? 0 : side ? 3.4 : -3.4); pen[i ? 'lineTo' : 'moveTo'](at(p.x), at(p.z)); }
    pen.stroke();
  }
  for (const { line, mine } of round.lines().reverse()) { pen.fillStyle = TEAM[line.colour]; pen.strokeStyle = '#2a1a12'; pen.lineWidth = mine ? 4 : 2; pen.beginPath(); pen.arc(at(line.x), at(line.z), mine ? 9 : 5.5, 0, 7); pen.fill(); pen.stroke(); }
}
let shown = 0;
const tags = new Map();
function hud(dt) {
  const me = round.me;
  for (const b of [...bubbles]) {
    b.left -= dt; b.up += dt;
    const p = stage.screen(b.x, 2.6, b.z);
    b.el.style.transform = `translate(${Math.max(8, Math.min(innerWidth - b.el.offsetWidth - 8, p.x - b.el.offsetWidth / 2))}px,${p.y - b.el.offsetHeight - Math.min(14, b.up * 20)}px)`;
    if (b.left <= 0 || !p.seen) { b.el.remove(); bubbles.splice(bubbles.indexOf(b), 1); }
  }
  const here = new Set();
  for (const { id, line, mine } of round.lines()) {
    if (mine) continue;
    const p = stage.screen(line.x, 3.4, line.z);
    if (!p.seen) continue;
    here.add(id);
    let t = tags.get(id);
    if (!t) { t = document.createElement('div'); t.className = 'who'; $('tags').append(t); tags.set(id, t); }
    t.textContent = `${line.name} ${line.kinds.length}`; t.style.background = TEAM[line.colour];
    t.style.transform = `translate(${p.x}px,${p.y}px) translate(-50%,-100%)`;
  }
  for (const [id, t] of tags) if (!here.has(id)) { t.remove(); tags.delete(id); }
  if ((shown += dt) < 0.12) return;
  shown = 0;
  $('count').textContent = me.kinds.length;
  const s = Math.max(0, Math.ceil(LENGTH - round.time));
  $('clock').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; $('clock').classList.toggle('late', s <= 15);
  $('street').textContent = me.edge.name || T.noname;
  $('wide').textContent = T.cls[me.cls]; $('wide').style.background = CLASS[me.cls];
  $('plate').classList.toggle('shake', me.cls < 2 && !calm);
  const board = round.board(), most = innerWidth < 620 ? 3 : 6, mine = board.findIndex((b) => b.mine);
  $('board').replaceChildren(...board.filter((_, i) => i < most - (mine >= most ? 1 : 0) || i === mine).map(row));
  plan();
}

function frame(t) {
  requestAnimationFrame(frame);
  const dt = Math.min(0.25, (t - last) / 1000 || 0);
  last = t;
  if (!round || !world || document.hidden || busy) return;
  clock += dt;
  if (!round.over) for (let left = dt; left > 0 && !round.over; left -= 0.034) round.step(Math.min(left, 0.034));
  else if (!round.demo) {
    // friends see who is still here, and whether the next round has started
    const before = Math.floor(round.time);
    round.time += dt;
    if (Math.floor(round.time) !== before) { round.publish(false); $('soon').textContent = round.fresh().some((p) => p.state.on) ? T.started : ''; }
  } else return show();
  if (!round || !stage.scene) return;
  const me = round.me;
  if (!round.demo && !round.over) {
    if (me.kinds.length > best.n) best = { n: me.kinds.length, kinds: [...me.kinds] };
    sound.size(me.kinds.length); sound.tick();
  }
  if (!$('done').hidden) return;
  stage.draw(round, dt, clock);
  if (!$('hud').hidden) hud(dt);
}
if (stage) {
  $('name').value = store.get('name') ?? '';
  words();
  await Promise.race([document.fonts?.load('800 40px "Fira Sans Extra Condensed"', 'Αa').catch(() => {}), new Promise((ok) => setTimeout(ok, 2500))]);
  await show();
  $('loading').hidden = true; $('menu').hidden = false;
  requestAnimationFrame(frame);
}
