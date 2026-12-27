// Sofa Panic: the loop, the two carriers, the camera, the score and the screens.
import * as THREE from '../vendor/three.module.min.js';
import * as C from '../vendor/cannon-es.js';
import LEVELS from '../levels/athens.js';
import { clamp, dice, ease, lerp } from './build.js';
import { Street } from './street.js';
import { Person, CAST, HATS } from './people.js';
import { Sofa, HOLD, HIGH } from './sofa.js';
import { Props, Bits } from './props.js';
import { sound, wake, mute, hurry, rest } from './sound.js';
import { T, any, speak, language } from './text.js';

const PLANS = [
  { sofa: { long: 2.0, color: '#e9b03c', dots: ['#d8433b', '#fff6e8'] }, par: 120, moped: 24, gap: 2.5,
    street: ['pots', 'pigeons', 'scooters', 'cat', 'melons', 'cafe', 'tourist', 'bollards', 'crates', 'double', 'cat', 'glass', 'scooters', 'waiter', 'yiayia', 'works', 'pigeons', 'cakes', 'laundry', 'cafe', 'tree', 'car', 'cat', 'bin', 'melons', 'tourist', 'bollards', 'scooters', 'glass', 'double', 'crates', 'cat', 'works', 'pots'] },
  { sofa: { long: 2.2, color: '#2f9c95', dots: ['#ffd45e', '#f7a8b8'], corner: true }, par: 115, moped: 17, gap: 2.7,
    street: ['crates', 'cat', 'cafe', 'yiayia', 'melons', 'laundry', 'scooters', 'cat', 'glass', 'bin', 'waiter', 'bollards', 'pigeons', 'double', 'cakes', 'tourist', 'works', 'cat', 'melons', 'crates', 'glass', 'cafe', 'pots'] },
  { sofa: { long: 3.0, color: '#b03a5b', dots: ['#ffd45e', '#ffffff'] }, par: 150, moped: 21, gap: 3.6,
    street: ['cakes', 'pigeons', 'pots', 'cat', 'crates', 'tourist', 'melons', 'laundry', 'pots', 'yiayia', 'bollards', 'cat', 'crates', 'waiter', 'cafe', 'pigeons', 'glass', 'pots', 'scooters', 'cat', 'works', 'double'] },
];
const $ = (id) => document.getElementById(id);
const store = { get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* no storage */ } } };
const MAP = 'https://sidewalk-map.q2wz0v.workers.dev/athens';
const onMap = (st) => `${MAP}?street=${st.id}&at=${st.at}&part=${st.part}`; // the same stretch on the sidewalk map
function widths(st) { // what the survey says of this stretch, in words
  if (st.walk) return T('walkway', { w: st.road });
  const [a, b] = st.sides.map((c) => T(c || 'unread'));
  return `${T('wide', { w: st.road })}, ${a === b ? T('sides', { a }) : T('sides2', { a, b })}`;
}
function link(st) {
  const a = document.createElement('a');
  a.href = onMap(st); a.target = '_blank'; a.rel = 'noopener'; a.textContent = st.name;
  return a;
}
// The small map: the level's streets as they lie in Athens, north at the top
function chart(g) {
  const cv = $('chart'), c = cv.getContext('2d'), all = g.level.free[0][0], xs = all.map((p) => p[0]), zs = all.map((p) => p[1]);
  const x0 = Math.min(...xs), z0 = Math.min(...zs), k = Math.min(cv.width / (Math.max(...xs) - x0), cv.height / (Math.max(...zs) - z0)) * 0.94;
  const ox = (cv.width - (Math.max(...xs) - x0) * k) / 2 - x0 * k, oz = (cv.height - (Math.max(...zs) - z0) * k) / 2 - z0 * k;
  const base = document.createElement('canvas'); base.width = cv.width; base.height = cv.height;
  const b = base.getContext('2d');
  b.fillStyle = '#ffffff'; b.beginPath();
  for (const ring of g.level.free[0]) ring.forEach(([x, z], i) => b[i ? 'lineTo' : 'moveTo'](x * k + ox, z * k + oz));
  b.fill('evenodd');
  b.strokeStyle = '#ffcf33'; b.lineWidth = 5; b.lineJoin = 'round'; b.beginPath();
  g.street.way.forEach((p, i) => b[i ? 'lineTo' : 'moveTo'](p.x * k + ox, p.z * k + oz)); b.stroke();
  const dot = (x, z, r, color) => { c.fillStyle = '#fff'; c.beginPath(); c.arc(x * k + ox, z * k + oz, r + 3, 0, 7); c.fill(); c.fillStyle = color; c.beginPath(); c.arc(x * k + ox, z * k + oz, r, 0, 7); c.fill(); };
  return () => { c.clearRect(0, 0, cv.width, cv.height); c.drawImage(base, 0, 0); dot(g.goal.x, g.goal.z, 5, '#17489c'); dot(g.sofa.body.position.x, g.sofa.body.position.z, 8, '#e23d34'); };
}
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, powerPreference: 'high-performance' });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NoToneMapping;
let sharp = Math.min(window.devicePixelRatio || 1, 1.75);
const camera = new THREE.PerspectiveCamera(42, 1, 0.5, 160);
function size() { renderer.setPixelRatio(sharp); renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.fov = camera.aspect < 1 ? 58 : 42; camera.updateProjectionMatrix(); }
addEventListener('resize', size); size();

// ---- controls ----
const held = new Set();
const KEYS = {
  one: { up: ['KeyW'], down: ['KeyS'], left: ['KeyA'], right: ['KeyD'], lift: ['Space', 'KeyQ', 'ShiftLeft'] },
  two: { up: ['ArrowUp'], down: ['ArrowDown'], left: ['ArrowLeft'], right: ['ArrowRight'], lift: ['Enter', 'ShiftRight', 'Numpad0', 'NumpadEnter'] },
};
const stick = { id: null, x: 0, y: 0, dx: 0, dy: 0, lift: false };
function read(k) {
  const on = (name) => KEYS[k][name].some((c) => held.has(c));
  return { x: on('right') - on('left'), y: on('up') - on('down'), lift: on('lift') };
}
addEventListener('keydown', (e) => {
  const busy = game?.state === 'play' || game?.state === 'ready';
  if (busy && (/^Arrow|Space|Enter/.test(e.code))) e.preventDefault();
  if (e.repeat) return;
  held.add(e.code);
  if (e.code === 'KeyM') { silent = !silent; mute(silent); $('mute').setAttribute('aria-pressed', silent); }
  if (e.code === 'KeyR' && game.state === 'play') game.unstick();
  if ((e.code === 'Escape' || e.code === 'KeyP') && (game.state === 'play' || game.state === 'paused')) pause(game.state === 'play');
});
addEventListener('keyup', (e) => held.delete(e.code));
addEventListener('blur', () => { held.clear(); if (game?.state === 'play') pause(true); });
const view = $('view');
view.addEventListener('pointerdown', (e) => {
  if (e.pointerType === 'mouse') return;
  if (stick.id === null) Object.assign(stick, { id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, dy: 0 }); else stick.lift = true;
});
view.addEventListener('pointermove', (e) => { if (e.pointerId === stick.id) { stick.dx = clamp((e.clientX - stick.x) / 50, -1, 1); stick.dy = clamp((stick.y - e.clientY) / 50, -1, 1); } });
for (const n of ['pointerup', 'pointercancel']) view.addEventListener(n, (e) => { if (e.pointerId === stick.id) Object.assign(stick, { id: null, dx: 0, dy: 0 }); else stick.lift = false; });

// ---- a carrier ----
class Carrier {
  constructor(game, who, hat) {
    this.person = new Person({ ...CAST[who], hat });
    game.stage.add(this.person.group);
    const b = (this.body = new C.Body({ mass: 60, material: game.mats.slip, collisionFilterGroup: 8, collisionFilterMask: 1 | 2 | 8, fixedRotation: true, linearDamping: 0.02 }));
    b.addShape(new C.Sphere(0.33));
    b.allowSleep = false; b.kind = 'guy';
    game.world.addBody(b);
    this.hold = HOLD; this.lifting = 0; this.breath = 1; this.spent = false; this.want = { x: 0, z: 0, lift: false };
  }
  force(dt) {
    const b = this.body, w = this.want, moving = Math.hypot(w.x, w.z), fast = this.up ? 2.7 : 4.1;
    const fx = (w.x * fast - b.velocity.x) * 420, fz = (w.z * fast - b.velocity.z) * 420, f = Math.hypot(fx, fz), most = 170 + 470 * Math.min(1, moving);
    const k = f > most ? most / f : 1;
    b.force.x += fx * k; b.force.z += fz * k;
    if (this.spent && this.breath > (w.lift ? 0.6 : 0.25)) this.spent = false;
    this.up = w.lift && !this.spent;
    this.breath = clamp(this.breath + (this.up ? -dt / 4 : dt / 3), 0, 1);
    if (this.breath === 0) this.spent = true;
    const to = this.up ? HIGH : HOLD, was = this.hold;
    this.hold += clamp(to - this.hold, -4.5 * dt, 5.5 * dt);
    this.lifting = (this.hold - was) / dt;
  }
  update(dt, sofa, i, t) {
    const b = this.body.position, g = this.person.group, s = sofa.body.position, v = this.body.velocity;
    g.position.set(b.x, Math.max(0, b.y - 0.33), b.z);
    const look = Math.atan2(s.x - b.x, s.z - b.z);
    g.rotation.y = look;
    const speed = Math.hypot(v.x, v.z), ahead = (v.x * Math.sin(look) + v.z * Math.cos(look));
    this.person.walk(dt, speed, ahead);
    // looks where it is going, over the shoulder when walking backwards
    const turn = speed > 0.6 ? clamp(Math.atan2(Math.sin(Math.atan2(v.x, v.z) - look), Math.cos(Math.atan2(v.x, v.z) - look)), -1.25, 1.25) : 0;
    this.person.head.rotation.y += (turn - this.person.head.rotation.y) * ease(8, dt);
    const strain = this.up ? (1 - this.breath) * 0.05 : 0;
    g.updateMatrixWorld();
    const end = (i ? -1 : 1) * (sofa.L / 2 + 0.02);
    this.person.arms.forEach((m, n) => {
      const p = sofa.body.pointToWorldFrame(new C.Vec3(end, -0.16, (n ? 0.27 : -0.27) * (i ? -1 : 1)));
      const q = g.worldToLocal(new THREE.Vector3(p.x, p.y, p.z));
      this.person.reach(q.x < 0 ? 0 : 1, q.x + Math.sin(t * 50) * strain, q.y, q.z);
    });
  }
}

// ---- one delivery ----
class Game {
  constructor(n, mode) {
    this.n = n; this.mode = mode; this.level = LEVELS[n]; this.plan = PLANS[n];
    this.stage = new THREE.Scene();
    this.stage.background = new THREE.Color('#a9e2f3');
    this.stage.fog = new THREE.Fog('#a9e2f3', 32, 80);
    this.stage.add(new THREE.HemisphereLight('#eaf6ff', '#e0b48f', 2.6));
    this.sun = new THREE.DirectionalLight('#ffe6b8', 2.3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    Object.assign(this.sun.shadow.camera, { left: -17, right: 17, top: 17, bottom: -17, near: 1, far: 70 });
    this.sun.shadow.bias = -0.0006; this.sun.shadow.normalBias = 0.03;
    this.stage.add(this.sun, this.sun.target);

    const w = (this.world = new C.World({ gravity: new C.Vec3(0, -20, 0), allowSleep: true }));
    w.broadphase = new C.SAPBroadphase(w);
    w.solver.iterations = 9;
    const m = (this.mats = { floor: new C.Material('floor'), prop: new C.Material('prop'), slip: new C.Material('slip') });
    const pair = (a, b, friction, restitution) => w.addContactMaterial(new C.ContactMaterial(a, b, { friction, restitution }));
    pair(m.floor, m.prop, 0.45, 0.2); pair(m.prop, m.prop, 0.35, 0.15);
    pair(m.slip, m.floor, 0, 0); pair(m.slip, m.prop, 0.05, 0.1); pair(m.slip, m.slip, 0, 0.1);
    const floor = new C.Body({ mass: 0, material: m.floor, collisionFilterGroup: 1 });
    floor.addShape(new C.Plane()); floor.quaternion.setFromEuler(-Math.PI / 2, 0, 0); floor.kind = 'floor';
    w.addBody(floor);

    this.street = new Street(this.level, this.stage, w, m.floor, 11 + n * 7);
    this.bits = new Bits(this.stage);
    this.sofa = new Sofa(this.plan.sofa, this.stage, w, m.slip);
    this.guys = [new Carrier(this, 'one', hats[0]), new Carrier(this, 'two', hats[1])];
    this.later_ = []; this.queue = []; this.bill = new Map(); this.owed = 0;
    this.t = 0; this.clock = 0; this.coffee = 1; this.s = 0; this.rock = 0; this.spare = 0; this.stuck = 0; this.trail = []; this.call = 9; this.calling = 0; this.sway = 0;
    this.place(2.8);
    this.props = new Props(this, this.street, this.plan, dice(5 + n));
    this.soula();
    this.sofa.body.addEventListener('collide', (e) => this.queue.push([e.body, Math.abs(e.contact.getImpactVelocityAlongNormal()), 'sofa']));
    this.guys.forEach((g) => g.body.addEventListener('collide', (e) => { if (e.body.kind !== 'floor' && e.body.kind !== 'guy') this.queue.push([e.body, Math.abs(e.contact.getImpactVelocityAlongNormal()), g]); }));
    const p = this.street.at(0);
    this.heading = Math.atan2(p.tx, p.tz);
    this.eye = new THREE.Vector3(); this.aim = new THREE.Vector3(this.sofa.body.position.x, 0.8, this.sofa.body.position.z);
    this.state = 'menu';
    for (let i = 0; i < 30; i++) this.physics(1 / 120);
    this.queue = [];
    this.frame(0.016);
    this.look(0); // houses in the way are down from the first picture
  }

  place(s) { // both carriers and the sofa, in line, s metres along the way
    const p = this.street.at(s), half = this.plan.sofa.long / 2 + 0.42, b = this.sofa.body, o = this.props ? this.props.free(s) : 0;
    const x = p.x - p.tz * o, z = p.z + p.tx * o;
    b.position.set(x, HOLD + 0.05, z); b.velocity.setZero(); b.angularVelocity.setZero();
    b.quaternion.setFromEuler(0, Math.atan2(-p.tz, p.tx), 0);
    this.sofa.was.setZero();
    this.guys.forEach((g, i) => { const k = i ? -half : half; g.body.position.set(x + p.tx * k, 0.34, z + p.tz * k); g.body.velocity.setZero(); g.hold = HOLD; });
    this.trail = [];
    for (let k = -half - 1; k <= half; k += 0.12) this.trail.push([x + p.tx * k, z + p.tz * k]);
  }
  unstick() { // looks for the next free place without a car on it
    for (let s = clamp(this.s + 1, 3, this.street.length - 4); s > 2; s -= 1) {
      const p = this.street.at(s);
      if (this.props.things.every((t) => t.body.mass || t.kind === 'tree' || t.kind === 'bollard' || Math.hypot(t.body.position.x - p.x, t.body.position.z - p.z) > 2.6 || Math.abs(this.props.free(s)) > 0.5)) { this.place(s); this.s = s; break; }
    }
    this.pop('…', this.sofa.body.position, 'good');
  }

  soula() { // waits at the door with a mat and an arrow
    const p = this.street.at(this.street.length);
    this.goal = { x: p.x, z: p.z };
    this.lady = new Person({ ...CAST.soula });
    const side = this.street.gap(p, 1).d < this.street.gap(p, -1).d ? 1 : -1, d = Math.min(3, this.street.gap(p, side).d) - 0.6;
    this.lady.group.position.set(p.x - p.tz * side * d + p.tx, 0, p.z + p.tx * side * d + p.tz);
    this.lady.group.rotation.y = Math.atan2(-p.tx, -p.tz);
    const mat = new THREE.Mesh(new THREE.RingGeometry(1.7, 2.1, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#17489c', transparent: true, opacity: 0.85 }));
    mat.position.set(p.x, 0.05, p.z);
    this.arrow = new THREE.Mesh(new THREE.ConeGeometry(0.55, 1.1, 4).rotateX(Math.PI), new THREE.MeshLambertMaterial({ color: '#ffcf33', emissive: '#7a5200' }));
    this.arrow.position.set(p.x, 3.4, p.z);
    this.stage.add(this.lady.group, mat, this.arrow);
  }

  // ---- what others call ----
  later(f, wait = 0) { this.later_.push({ f, at: this.t + wait }); }
  shake(v) { this.rock = Math.min(1, this.rock + v); }
  charge(name, price, at) {
    if (this.state !== 'play') return;
    const e = this.bill.get(name) || { n: 0, price };
    e.n++; this.bill.set(name, e); this.owed += price;
    this.pop(`€${price}`, at, 'money');
    $('owed').textContent = '€' + this.owed;
    $('owed').parentElement.animate?.([{ transform: 'scale(1.18) rotate(-2deg)' }, { transform: 'none' }], 260);
  }
  pop(text, at, kind = '') {
    if (this.state === 'menu') return;
    if (kind === 'money' && pops.filter((p) => p.kind === 'money').length > 5) return;
    const el = document.createElement('b');
    el.className = 'pop ' + kind; el.textContent = text; $('air').append(el);
    pops.push({ el, kind, at: new THREE.Vector3(at.x + (Math.random() - 0.5) * 0.6, (at.y || 0) + 1, at.z), t: 0, tilt: (Math.random() - 0.5) * 24 });
  }
  say(on, text, time = 2.2) {
    if (this.state === 'menu' || !text) return;
    const old = talk.findIndex((b) => b.on === on);
    if (old >= 0) talk.splice(old, 1)[0].el.remove();
    const el = document.createElement('p');
    el.className = 'say'; el.textContent = text; $('air').append(el);
    talk.push({ el, on, t: time });
  }
  warn(text) { const w = $('warn'); w.textContent = text; w.hidden = false; this.later(() => { w.hidden = true; }, 1.8); }

  hits() {
    const seen = new Set();
    for (const [body, v, by] of this.queue) {
      if (seen.has(body)) continue;
      const mine = by === 'sofa';
      this.props.struck(body, v, mine ? 'sofa' : 'guy');
      if (!mine) { if (v > 2.6 && !(by.sore > this.t)) { by.sore = this.t + 0.8; by.person.shake = 1; sound('grunt', 1); } continue; }
      if (v < 1.15 || body.struckAt > this.t - 0.35 || body.kind === 'floor') continue;
      seen.add(body); body.struckAt = this.t;
      const heavy = body.mass === 0 ? 1 : clamp(body.mass / 45, 0.1, 0.8), power = clamp((v - 1) / 3.5, 0.08, 1) * heavy;
      sound(body.kind === 'wall' ? 'thud' : body.kind === 'car' ? 'metal' : 'wood', 0.4 + power);
      this.shake(power * 0.7);
      if (this.state !== 'play') continue;
      this.coffee = Math.max(0, this.coffee - power * 0.17);
      if (power > 0.12) this.bits.throw(this.sofa.group.localToWorld(new THREE.Vector3(0.4, 1.1, 0.4)), '#7a4a26', Math.ceil(power * 9), { up: 3, size: 0.08, spread: 1.6, life: 1 });
      if (power > 0.25) {
        this.pop(any('hit'), this.sofa.body.position);
        this.sofa.grandpa.jump(2 + power * 4);
        if (this.t > (this.moan || 0)) { this.moan = this.t + 3.5; this.say(this.sofa.grandpa.head, any('grandpa_hit')); sound('yell'); }
      }
      for (const part of this.sofa.hurt(power * 15)) this.lose(part);
    }
    this.queue.length = 0;
  }
  lose(part) { // a piece of sofa flies off and stays on the street
    const p = part.getWorldPosition(new THREE.Vector3()), q = part.getWorldQuaternion(new THREE.Quaternion());
    this.stage.attach(part);
    const b = new C.Body({ mass: 3, material: this.mats.prop, collisionFilterGroup: 16, collisionFilterMask: 1, angularDamping: 0.3 });
    b.addShape(new C.Box(new C.Vec3(0.3, 0.13, 0.3))); b.position.copy(p); b.quaternion.copy(q);
    b.velocity.set((Math.random() - 0.5) * 6, 7, (Math.random() - 0.5) * 6); b.angularVelocity.set(6, 5, 3);
    this.world.addBody(b); (this.loose ||= []).push([part, b]);
    this.bits.throw(p, '#fff6e8', 14, { up: 4, size: 0.12, spread: 2 });
    this.say(this.guys[Math.random() < 0.5 ? 0 : 1].person.head, any('lost'));
  }

  // ---- who wants to go where ----
  steer(dt) {
    const h = this.heading, fx = Math.sin(h), fz = Math.cos(h);
    const turn = (g, i) => { const l = Math.hypot(i.x, i.y) || 1, k = l > 1 ? 1 / l : 1; g.want = { x: (fx * i.y - fz * i.x) * k, z: (fz * i.y + fx * i.x) * k, lift: i.lift }; };
    const [a, b] = this.guys;
    if (this.state !== 'play') { a.want = { x: 0, z: 0 }; b.want = { x: 0, z: 0 }; return; }
    const one = read('one'), two = read('two');
    if (this.mode === 'duo') { turn(a, one); turn(b, two); } else {
      turn(a, { x: one.x || two.x || stick.dx, y: one.y || two.y || stick.dy, lift: one.lift || two.lift || stick.lift });
      if (this.robot) this.robot(a, b, dt); // a test plays the leader
      this.makis(dt, a, b);
    }
  }
  // Makis walks in the leader's footsteps. Mostly.
  makis(dt, a, b) {
    const p = a.body.position, q = b.body.position, end = this.trail.at(-1);
    if (!end || Math.hypot(p.x - end[0], p.z - end[1]) > 0.12) { this.trail.push([p.x, p.z]); if (this.trail.length > 400) this.trail.shift(); }
    const apart = this.plan.sofa.long + 0.74;
    let to = this.trail[0];
    for (let i = this.trail.length - 1; i >= 0; i--) if (Math.hypot(this.trail[i][0] - p.x, this.trail[i][1] - p.z) >= apart) { to = this.trail[i]; break; }
    // swings his end out until the sofa clears the corner or the car
    const base = Math.atan2(to[0] - p.x, to[1] - p.z), solid = this.props.solid(a.up);
    let best = -9, turn = this.swing || 0;
    for (const o of [0, 0.12, -0.12, 0.24, -0.24, 0.38, -0.38, 0.54, -0.54, 0.72, -0.72, 0.95, -0.95]) {
      const x = Math.sin(base + o), z = Math.cos(base + o);
      let c = 9;
      for (const f of [0.28, 0.5, 0.72, 1]) {
        const px = p.x + x * apart * f, pz = p.z + z * apart * f;
        c = Math.min(c, this.street.clear(px, pz), ...solid.map((k) => Math.hypot(px - k[0], pz - k[1]) - k[2]));
      }
      const mark = Math.min(c, 0.62) - Math.abs(o) * 0.08 - Math.abs(o - (this.swing || 0)) * 0.05;
      if (mark > best) { best = mark; turn = o; }
    }
    this.swing = turn;
    to = [p.x + Math.sin(base + turn) * apart, p.z + Math.cos(base + turn) * apart];
    this.call -= dt;
    if (this.call < 0 && this.calling <= 0) { this.calling = 2.4; this.call = 22 + Math.random() * 12; T('makis_call').forEach((l, i) => this.later(() => this.say(b.person.head, l, 1.9), i * 1.5)); }
    this.calling -= dt;
    this.sway += dt;
    const w = Math.sin(this.sway * 0.9) * 0.22, dx = to[0] - q.x + this.sofa.group.matrix.elements[8] * w, dz = to[1] - q.z + this.sofa.group.matrix.elements[10] * w, d = Math.hypot(dx, dz);
    const go = this.calling > 0 ? 0 : clamp(d * 2.2, 0, 1);
    if (a.want.lift !== this.asked) { this.asked = a.want.lift; this.answer = this.t + 0.3; }
    if (this.t > this.answer) this.makisUp = this.asked;
    b.want = { x: d ? dx / d * go : 0, z: d ? dz / d * go : 0, lift: this.makisUp };
    if (this.stuck > 0.5 && this.calling <= 0) { b.want.x = a.want.x; b.want.z = a.want.z; } // jammed: he pushes too
  }

  physics(dt) {
    this.guys.forEach((g) => g.force(dt));
    this.sofa.forces(this.guys);
    this.world.step(dt);
    const b = this.sofa.body; // the hands never let it turn over
    if (b.angularVelocity.length() > 9) b.angularVelocity.scale(9 / b.angularVelocity.length(), b.angularVelocity);
    for (const g of this.guys) if (g.body.velocity.y > 1.5) g.body.velocity.y = 1.5;
  }

  step(dt) {
    this.t += dt;
    if (this.state === 'play') {
      this.clock += dt;
      const p = this.sofa.body.position;
      this.s = this.street.along(p.x, p.z, this.s);
      const push = Math.hypot(this.sofa.push.x, this.sofa.push.z);
      if (push > 7) this.coffee = Math.max(0, this.coffee - (push - 7) * 0.006 * dt);
      if (this.coffee === 0 && !this.dry) { this.dry = true; this.say(this.sofa.grandpa.head, T('grandpa_dry'), 3); }
      if (this.coffee > 0) this.dry = false;
      if ((this.chat = (this.chat ?? 7) - dt) < 0) {
        this.chat = 8 + Math.random() * 6;
        if (this.mode === 'solo' && Math.random() < 0.4 && this.calling <= 0) this.say(this.guys[1].person.head, any('makis_says')); else this.say(this.sofa.grandpa.head, any('grandpa_idle'));
      }
      if (p.y > 1.7 && !this.high) { this.high = true; if (Math.random() < 0.6) this.say(this.sofa.grandpa.head, T('grandpa_lift')); sound('grunt', 1); } else if (p.y < 1) this.high = false;
      // jammed: both push and nothing moves
      const v = this.sofa.body.velocity;
      this.stuck = this.guys.slice(0, this.mode === 'solo' ? 1 : 2).every((g) => Math.hypot(g.want.x, g.want.z) > 0.5) && Math.hypot(v.x, v.z) < 0.35 ? this.stuck + dt : 0;
      if (this.stuck > 0.9) { this.stuck = -1.6; this.say(this.guys[Math.random() < 0.5 ? 0 : 1].person.head, any('pivot')); sound('grunt', 1); }
      if (this.guys.some((g) => g.body.position.distanceTo(this.sofa.body.position) > this.plan.sofa.long / 2 + 3.2) || p.y < -1) this.unstick();
      if (this.clock > this.plan.par && !this.late) { this.late = true; this.warn(T('late')); }
      hurry(clamp((this.clock - this.plan.par * 0.45) / (this.plan.par * 0.6), 0, 1));
      const g = this.goal;
      if (this.guys.some((k) => Math.hypot(k.body.position.x - g.x, k.body.position.z - g.z) < 2.1)) this.deliver();
    }
    this.steer(dt);
    this.spare = Math.min(this.spare + dt, 0.05);
    while (this.spare >= 1 / 120) { this.physics(1 / 120); this.spare -= 1 / 120; }
    this.hits();
    for (const l of this.later_.filter((l) => l.at <= this.t)) l.f();
    this.later_ = this.later_.filter((l) => l.at > this.t);
    this.frame(dt);
  }

  frame(dt) {
    const s = this.sofa;
    s.update(dt || 0.016, this.coffee, this.t);
    s.group.updateMatrixWorld();
    this.guys.forEach((g, i) => g.update(dt, s, i, this.t));
    if (this.props) this.props.update(dt, this.t);
    for (const [m, b] of this.loose || []) { m.position.copy(b.position); m.quaternion.copy(b.quaternion); }
    this.bits.update(dt);
    this.lady.walk(dt, 0); if (this.state !== 'end') this.lady.armsUp(this.t);
    this.arrow.position.y = 3.4 + Math.sin(this.t * 4) * 0.25; this.arrow.rotation.y = this.t * 2;
    this.look(dt);
  }

  look(dt) {
    const p = this.sofa.body.position, a = this.street.at(this.s + 1), b = this.street.at(this.s + 7);
    const menu = this.state === 'menu';
    const want = Math.atan2(b.x - a.x, b.z - a.z), off = Math.atan2(Math.sin(want - this.heading), Math.cos(want - this.heading));
    this.heading += off * ease(1.5, dt);
    const fx = Math.sin(this.heading), fz = Math.cos(this.heading), tall = camera.aspect < 1 ? 1.25 : 1;
    const back = menu ? 5.6 : (6.4 + this.plan.sofa.long * 0.75) * tall, up = menu ? 2.6 : (7.6 + this.plan.sofa.long * 0.75) * tall, lead = menu ? 0 : 2;
    this.aim.lerp(new THREE.Vector3(p.x + fx * lead, menu ? 1 : 0.8, p.z + fz * lead), dt ? ease(6, dt) : 1);
    const spin = menu ? Math.sin(this.t * 0.3) * 0.2 + 2.45 : 0, ex = Math.sin(this.heading + spin), ez = Math.cos(this.heading + spin);
    this.eye.set(this.aim.x - ex * back, up, this.aim.z - ez * back);
    // on the first screen the sofa stands beside the words
    if (menu !== this.offset) { this.offset = menu; const W = 1000, H = W / camera.aspect; if (menu) camera.setViewOffset(W, H, camera.aspect > 1 ? -W * 0.23 : 0, camera.aspect > 1 ? 0 : H * 0.3, W, H); else camera.clearViewOffset(); }
    this.rock = Math.max(0, this.rock - dt * 2.2);
    const r = calm ? 0 : this.rock * this.rock * 0.5;
    camera.position.set(this.eye.x + Math.sin(this.t * 71) * r, this.eye.y + Math.sin(this.t * 57) * r, this.eye.z + Math.cos(this.t * 63) * r);
    camera.lookAt(this.aim);
    this.sun.target.position.set(this.aim.x, 0, this.aim.z);
    this.sun.position.set(this.aim.x - 13, 30, this.aim.z + 9);
    this.street.duck(this.eye, [p, ...this.guys.map((g) => g.body.position), ...(this.state === 'end' ? [this.lady.group.position] : [])], dt || 1);
  }

  deliver() {
    this.state = 'end';
    sound('cheer'); hurry(0);
    this.bits.throw({ x: this.goal.x, y: 2.5, z: this.goal.z }, ['#e23d34', '#ffcf33', '#2f8fd1', '#54b18a', '#fff'], 90, { up: 7, size: 0.16, spread: 4, flat: true, life: 4 });
    const said = T('end_' + this.level.id);
    this.later(() => { this.say(this.lady.head, said[0], 3); this.lady.arms.forEach((m, i) => this.lady.reach(i, m.s * 0.35, 0.95, 0.3)); }, 0.9);
    this.later(() => { this.say(this.lady.head, said[1], 3.2); this.guys.forEach((g) => { g.person.shake = 1; }); sound('yell'); }, 3.9);
    this.later(() => receipt(this), 6.6);
  }
}

// ---- screens ----
let game, silent = false, hats = store.get('sofa-hats') || ['none', 'cone'];
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const pops = [], talk = [], at = new THREE.Vector3();

function show(id) { for (const s of ['menu', 'pause', 'bill']) $(s).hidden = s !== id; $('hud').hidden = id === 'menu' || id === 'bill'; $('top').hidden = id === 'bill'; }
function words() {
  document.querySelectorAll('[data-t]').forEach((e) => { e.textContent = T(e.dataset.t); });
  $('lang').textContent = language() === 'en' ? 'Ελληνικά' : 'English';
  document.querySelectorAll('[data-hat]').forEach((e) => { e.setAttribute('aria-label', `${T('hats')}: ${T(e.dataset.t)}`); });
}
function build(n, mode) {
  if (game) game.stage.traverse((o) => { if (o.isMesh && o.parent) o.geometry?.dispose?.(); });
  for (const p of [...pops, ...talk]) p.el.remove();
  pops.length = talk.length = 0; $('warn').hidden = true;
  game = new Game(n, mode);
}
function start(n, mode) {
  wake(); rest(false); hurry(0);
  build(n, mode);
  game.state = 'ready';
  show(null); $('owed').textContent = '€0';
  $('keys2').hidden = mode === 'solo';
  $('brief').hidden = false; $('hints').hidden = false;
  $('briefN').textContent = T('level', { n: n + 1 }); $('briefT').textContent = T(game.level.id); $('briefS').textContent = T('brief_' + game.level.id);
  game.chart = chart(game); game.chart();
  const p = game.street.at(0); game.heading = Math.atan2(p.tx, p.tz); game.t = 0;
  document.activeElement?.blur?.(); window.focus();
  const here = game;
  game.later(() => { if (here !== game) return; $('brief').hidden = true; game.state = 'play'; game.queue.length = 0; game.pop(T('go'), game.sofa.body.position, 'good'); sound('horn'); }, 2.6);
  game.later(() => { $('hints').hidden = true; }, 16);
}
function pause(on) { game.state = on ? 'paused' : 'play'; $('pause').hidden = !on; rest(on); if (on) $('resume').focus(); }
function menu() { show('menu'); rest(true); build(0, 'solo'); }

function receipt(g) {
  if (g !== game) return;
  const cats = g.sofa.cats.length, broken = g.owed;
  const points = (g.clock < g.plan.par ? 1 : 0) + (g.coffee > 0.3 ? 1 : 0) + (broken < 900 ? 1 : 0) + (g.sofa.health > 60 ? 0.5 : 0);
  const rank = broken > 2500 ? 0 : clamp(Math.floor(points), 0, 3);
  const rows = [...g.bill].map(([k, e]) => [`${e.n} × ${T(k)}`, '€' + e.n * e.price]);
  const wage = 40 + cats * 5, line = ([a, b]) => { const li = document.createElement('li'), x = document.createElement('span'), y = document.createElement('span'); x.textContent = a; y.textContent = b; li.append(x, y); return li; };
  $('rows').replaceChildren(...(rows.length ? rows : [[T('nothing'), '']]).map(line));
  $('facts').replaceChildren(...[[T('took'), clock(g.clock)], [T('left'), Math.round(g.coffee * 100) + '%'], [T('state'), Math.round(g.sofa.health) + '%'], [T('cats'), String(cats)], [T('wage'), '−€' + wage]].map(line));
  $('sum').textContent = '€' + Math.max(0, broken - wage);
  $('rank').textContent = T('rank')[rank];
  $('stars').textContent = '★★★'.slice(0, rank) + '☆☆☆'.slice(rank);
  const key = 'sofa-best-' + g.level.id, old = store.get(key), better = !old || broken + g.clock * 3 < old.e + old.t * 3;
  if (better) store.set(key, { t: g.clock, e: broken });
  $('best').textContent = better ? T('record') : T('best', { t: clock(old.t), e: old.e });
  $('next').textContent = T(g.n < 2 ? 'next' : 'first');
  const names = new Set();
  $('walked').replaceChildren(...g.level.streets.filter((st) => st.name && !names.has(st.name) && names.add(st.name)).map(link));
  $('billT').textContent = T(g.level.id);
  show('bill'); sound('coin'); rest(true); $('next').focus();
}

document.querySelectorAll('[data-play]').forEach((b) => b.addEventListener('click', () => start(pick, b.dataset.play)));
let pick = 0;
document.querySelectorAll('[data-level]').forEach((b) => b.addEventListener('click', () => {
  pick = +b.dataset.level;
  document.querySelectorAll('[data-level]').forEach((x) => x.setAttribute('aria-pressed', x === b));
}));
document.querySelectorAll('[data-hat]').forEach((b) => b.addEventListener('click', () => {
  const i = +b.dataset.hat;
  hats[i] = HATS[(HATS.indexOf(hats[i]) + 1) % HATS.length];
  store.set('sofa-hats', hats); game.guys[i].person.wear(hats[i]);
}));
$('lang').addEventListener('click', () => { speak(language() === 'en' ? 'el' : 'en'); words(); });
$('mute').addEventListener('click', () => { silent = !silent; mute(silent); $('mute').setAttribute('aria-pressed', silent); $('mute').blur(); });
$('resume').addEventListener('click', () => { pause(false); document.activeElement.blur(); });
$('quit').addEventListener('click', menu); $('home').addEventListener('click', menu);
$('next').addEventListener('click', () => { pick = (game.n + 1) % 3; start(pick, game.mode); });
$('retry').addEventListener('click', () => start(game.n, game.mode));
$('redo').addEventListener('click', () => start(game.n, game.mode));

function hud(dt) {
  if (game.state === 'play') {
    $('clock').textContent = clock(game.clock); $('clock').classList.toggle('late', !!game.late);
    $('coffee').style.setProperty('--v', game.coffee); $('sofaBar').style.setProperty('--v', game.sofa.health / 100);
    if (!(hud.n = (hud.n || 0) + 1 & 7)) game.chart();
  }
  if (game.state === 'play' || game.state === 'ready') {
    const st = game.street.streetAt(game.s);
    if (st !== game.on) {
      const fresh = game.on && st.name !== game.on.name;
      game.on = st; $('street').textContent = st.name || T(game.level.id); $('wide').textContent = widths(st);
      $('mapHere').href = onMap(st); $('mapHere').textContent = T('here', { s: st.name || T(game.level.id) });
      game.chat = Math.max(game.chat ?? 0, 5);
      const line = st.sides.some((c) => c === '<1.0' || c === 'none') ? 'narrow' : st.walk && st.road <= 4 ? 'lane' : '';
      if (line && (fresh || !game.told)) { game.told = true; game.later(() => game.say(game.sofa.grandpa.head, any(line), 3.4), 3.4); }
    }
  }
  const place = (el, x, y, extra) => { el.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-100%) ${extra || ''}`; };
  const W = innerWidth, H = innerHeight;
  for (let i = pops.length - 1; i >= 0; i--) {
    const p = pops[i]; p.t += dt;
    if (p.t > 1.1) { p.el.remove(); pops.splice(i, 1); continue; }
    at.copy(p.at); at.y += p.t * 1.3; at.project(camera);
    place(p.el, (at.x + 1) / 2 * W, (1 - at.y) / 2 * H, `rotate(${p.tilt}deg) scale(${Math.min(1, p.t * 9) * (1 + Math.max(0, 0.25 - p.t) * 1.6)})`);
    p.el.style.opacity = p.t > 0.8 ? (1.1 - p.t) / 0.3 : 1;
  }
  const boxes = [];
  for (let i = talk.length - 1; i >= 0; i--) {
    const b = talk[i]; b.t -= dt;
    if (b.t < 0) { b.el.remove(); talk.splice(i, 1); continue; }
    b.on.getWorldPosition(at); at.y += 0.75; at.project(camera);
    b.w ||= b.el.offsetWidth; b.h ||= b.el.offsetHeight;
    const x = clamp((at.x + 1) / 2 * W, 90, W - 90);
    let y = clamp((1 - at.y) / 2 * H, 90, H - 10);
    for (const o of boxes) if (Math.abs(o.x - x) < (o.w + b.w) / 2 && Math.abs(o.y - y) < (o.h + b.h) / 2 + 8) y = Math.max(b.h + 4, o.y - o.h - 10); // never one on top of another
    boxes.push({ x, y, w: b.w, h: b.h });
    place(b.el, x, y);
    b.el.hidden = at.z > 1;
  }
  game.guys.forEach((g, i) => {
    const el = $('breath' + i), on = game.state === 'play' && g.breath < 0.99;
    el.hidden = !on;
    if (on) { at.set(g.body.position.x, 2.3, g.body.position.z).project(camera); place(el, (at.x + 1) / 2 * W, (1 - at.y) / 2 * H); el.style.setProperty('--v', g.breath); el.classList.toggle('spent', g.spent); }
  });
}

let last = 0, slow = 0, frames = 0;
function tick(now) {
  requestAnimationFrame(tick);
  if (window.sofaPanic.hand) return; // a test turns the frames itself
  const real = (now - last) / 1000; last = now;
  const dt = clamp(real, 0.001, 0.045);
  if (game.state !== 'paused') { game.step(dt); hud(dt); }
  renderer.render(game.stage, camera);
  // a slow computer gets a softer picture, and then no moving shadows
  if (document.visibilityState === 'visible' && real < 0.3 && ++frames > 60) { slow = lerp(slow, real, 0.03); if (slow > 0.026) { frames = 0; slow = 0; if (sharp > 1) { sharp = 1; size(); } else if (sharp > 0.7) { sharp = 0.7; size(); game.sun.shadow.mapSize.set(1024, 1024); game.sun.shadow.map?.dispose(); game.sun.shadow.map = null; } } }
}
window.sofaPanic = { get game() { return game; }, start, hud, held, draw: () => renderer.render(game.stage, camera), hand: false };
speak(language()); words(); menu();
$('loading').remove();
requestAnimationFrame(tick);
