// Everything on the street that can be hit, and what happens when it is.
import * as THREE from '../vendor/three.module.min.js';
import * as C from '../vendor/cannon-es.js';
import { Kit, PAINT, clamp } from './build.js';
import { Person, CAST, catMesh } from './people.js';
import { sound } from './sound.js';
import { any, T } from './text.js';

const V = (x, y, z) => new C.Vec3(x, y, z);
const cache = {};
const shape = (name, make) => (cache[name] ||= make(new Kit()).geometry());

const SCOOTERS = ['#e23d34', '#2f8fd1', '#f2c230', '#54b18a', '#f4f1e6', '#e78a2e'];
const CARS = ['#e8e4da', '#d8433b', '#4d86b8', '#f0c044', '#5f8f6b'];

function scooter(color, box) {
  return shape('scooter' + color + !!box, (k) => {
    for (const z of [-0.6, 0.6]) k.tube('#22242a', [0, -0.3, z], [0.42, 0.13, 0.42], [0, 0, Math.PI / 2]).tube('#c9ced2', [0, -0.3, z], [0.2, 0.15, 0.2], [0, 0, Math.PI / 2]);
    k.box(color, [0, -0.2, 0.05], [0.3, 0.09, 0.75]).box(color, [0, 0.02, -0.45], [0.34, 0.4, 0.6]).ball(color, [0, 0.04, -0.62], [0.36, 0.42, 0.5]);
    k.box('#2b2320', [0, 0.27, -0.42], [0.3, 0.12, 0.72]).box(color, [0, 0.08, 0.48], [0.36, 0.7, 0.1], [-0.22, 0, 0]).ball(color, [0, -0.08, 0.6], [0.2, 0.26, 0.42]);
    k.tube('#3b3f46', [0, 0.46, 0.4], [0.05, 0.66, 0.05], [0, 0, Math.PI / 2]).ball('#fff3b8', [0, 0.36, 0.52], 0.17).tube('#3b3f46', [0.28, 0.58, 0.38], [0.03, 0.26, 0.03]).ball('#c9ced2', [0.28, 0.7, 0.38], 0.12);
    if (box) k.box('#e23d34', [0, 0.62, -0.72], [0.52, 0.5, 0.5]).box('#fff', [0, 0.62, -0.98], [0.34, 0.2, 0.02]);
    return k;
  });
}
function car(color) {
  return shape('car' + color, (k) => {
    k.box(color, [0, -0.12, 0], [1.6, 0.52, 3.5]).ball(color, [0, -0.05, 1.7], [1.56, 0.56, 0.5]).ball(color, [0, -0.05, -1.7], [1.56, 0.56, 0.5]);
    k.box(color, [0, 0.38, -0.15], [1.36, 0.56, 1.8]).box('#2f4552', [0, 0.38, -0.15], [1.4, 0.36, 1.5]).box('#2f4552', [0, 0.38, -0.15], [1.16, 0.38, 1.84]);
    for (const x of [-0.72, 0.72]) for (const z of [-1.1, 1.1]) k.tube('#22242a', [x, -0.36, z], [0.6, 0.24, 0.6], [0, 0, Math.PI / 2]).tube('#c9ced2', [x * 1.04, -0.36, z], [0.3, 0.24, 0.3], [0, 0, Math.PI / 2]);
    for (const x of [-0.55, 0.55]) k.ball('#fff3b8', [x, 0, 1.88], [0.3, 0.24, 0.14]).box('#d8433b', [x, 0, -1.94], [0.26, 0.16, 0.06]);
    for (const x of [-0.92, 0.92]) k.box(color, [x, 0.22, 0.6], [0.2, 0.16, 0.1]);
    return k.box('#f7f7f2', [0, -0.18, 1.96], [0.5, 0.14, 0.03]);
  });
}
const table = () => shape('table', (k) => k.tube('#f5f0e4', [0, 0.35, 0], [0.8, 0.06, 0.8]).tube('#3a4a52', [0, 0, 0], [0.08, 0.7, 0.08]).tube('#3a4a52', [0, -0.34, 0], [0.5, 0.05, 0.5])
  .tube('#fff', [0.16, 0.42, 0.1], [0.12, 0.1, 0.12]).tube('#7a4a26', [-0.18, 0.47, -0.05], [0.11, 0.2, 0.11]).tube('#fff', [0.05, 0.39, -0.2], [0.26, 0.03, 0.26]));
const chair = () => shape('chair', (k) => {
  for (const x of [-0.17, 0.17]) for (const z of [-0.17, 0.17]) k.box('#2b7a9b', [x, z < 0 ? 0 : -0.22, z], [0.05, z < 0 ? 0.86 : 0.42, 0.05]);
  return k.box('#e8c37a', [0, 0, 0], [0.4, 0.05, 0.4]).box('#2b7a9b', [0, 0.24, -0.17], [0.36, 0.06, 0.04]).box('#2b7a9b', [0, 0.38, -0.17], [0.36, 0.06, 0.04]);
});
const melon = () => shape('melon', (k) => {
  k.ball('#2f7d3a', [0, 0, 0], 0.38);
  for (let i = 0; i < 7; i++) k.ball('#8fcf6a', [Math.cos(i * 0.9) * 0.1, 0, Math.sin(i * 0.9) * 0.1], [0.12, 0.34, 0.19], [0, -i * 0.9, 0]);
  return k.tube('#6b5a2e', [0, 0.2, 0], [0.03, 0.07, 0.03]);
});
const crate = () => shape('crate', (k) => {
  for (const s of [-1, 1]) for (const y of [-0.08, 0.06]) k.box('#d9a866', [0, y, s * 0.2], [0.62, 0.1, 0.03]).box('#c8935a', [s * 0.3, y, 0], [0.03, 0.1, 0.4]);
  for (let i = 0; i < 12; i++) k.ball('#f5932a', [-0.21 + (i % 4) * 0.14, 0.05, -0.12 + Math.floor(i / 4) * 0.12], 0.15);
  return k.box('#c8935a', [0, -0.13, 0], [0.6, 0.03, 0.4]);
});
const pot = (n) => shape('pot' + n, (k) => {
  k.tube('#c4623c', [0, -0.2, 0], [0.34, 0.34, 0.34]).tube('#d4744c', [0, -0.03, 0], [0.42, 0.08, 0.42]);
  if (n === 0) return k.ball('#4f8a3d', [0, 0.2, 0], [0.56, 0.48, 0.56]).ball('#62a04b', [0.1, 0.32, 0.06], 0.3);
  k.ball('#4f8a3d', [0, 0.16, 0], [0.42, 0.44, 0.42]);
  for (let i = 0; i < 6; i++) k.ball(n === 1 ? '#e2436b' : '#fff1f1', [Math.cos(i * 1.05) * 0.18, 0.22 + (i % 2) * 0.12, Math.sin(i * 1.05) * 0.18], 0.15);
  return k;
});
const bin = () => shape('bin', (k) => {
  k.box('#2f8f5b', [0, 0, 0], [1.15, 0.86, 0.72]).box('#277a4d', [0, 0.48, -0.02], [1.24, 0.12, 0.84], [0.06, 0, 0]);
  for (const x of [-0.45, 0.45]) k.tube('#22242a', [x, -0.5, 0.22], [0.16, 0.08, 0.16], [0, 0, 1.57]).tube('#22242a', [x, -0.5, -0.22], [0.16, 0.08, 0.16], [0, 0, 1.57]);
  return k.box('#f7f7f2', [0, 0.05, 0.37], [0.5, 0.26, 0.02]).ball('#22242a', [0.3, 0.6, 0], [0.5, 0.36, 0.44]);
});
const STAND = () => shape('stand', (k) => {
  k.box('#c8935a', [0, 0, 0], [1.5, 0.7, 0.8]).box('#3f8a56', [0, 0.1, 0.41], [1.52, 0.2, 0.02]);
  return k;
});
const cake = () => shape('cake', (k) => {
  k.tube('#f5f0e4', [0, -0.42, 0], [0.9, 0.05, 0.9]);
  [[0.8, -0.25], [0.6, 0.02], [0.4, 0.28]].forEach(([w, y]) => { k.tube('#fff', [0, y, 0], [w, 0.27, w]); for (let i = 0; i < 9; i++) k.ball('#f78fb0', [Math.cos(i * 0.7) * w / 2, y + 0.12, Math.sin(i * 0.7) * w / 2], 0.09); });
  return k.box('#22242a', [-0.06, 0.53, 0], [0.08, 0.2, 0.08]).cone('#fff', [0.07, 0.52, 0], [0.14, 0.2, 0.14]).ball('#e8b592', [-0.06, 0.67, 0], 0.09).ball('#e8b592', [0.07, 0.65, 0], 0.09);
});

export class Props {
  constructor(game, street, plan, r) {
    Object.assign(this, { game, street, r, things: [], people: [], cats: [], birds: [], panes: [], lines: [], blocked: [], gates: [], mid: [], refills: [], moped: null, mopedIn: plan.moped || 0, mopedWait: plan.moped || 0 });
    let side = 1, s = 7, was = 0;
    for (let i = 0; s < street.length - 7; i++) {
      let kind = plan.street[i % plan.street.length];
      const long = this.long[kind] || 0;
      if (long) side = -side;
      s += (was + long) / 2 + (long ? plan.gap : 0.7);
      while (long && this.bend(s)) s += 1; // corners are hard enough
      was = long;
      if (s > street.length - 6) break;
      if (this.needs[kind] && this.width(s) - this.needs[kind] < (plan.sofa.corner ? 2.4 : 1.9)) kind = 'pots';
      if (kind === 'bollards' && this.width(s) > 7.4) kind = 'pots'; // at a square one could just walk round
      this[kind](s, side);
    }
  }
  // metres of street that each takes; what is not here stands or walks between the others
  long = { pots: 2.4, scooters: 3.6, melons: 1.8, cafe: 4.2, glass: 1.4, crates: 1.8, waiter: 1, car: 3.8, tree: 0.8, bin: 1.4, cakes: 1.2, double: 3.8, works: 2.2, bollards: 0.6 };
  needs = { car: 1.75, double: 2.2, works: 1.6, scooters: 1.75, cafe: 1.5, melons: 1.0, bin: 0.9, cakes: 1.0 };
  bend(s) { const a = this.street.at(s - 3), b = this.street.at(s + 3); return a.tx * b.tx + a.tz * b.tz < 0.86; }
  width(s) { return Math.min(...[-1, 0, 1].map((o) => { const p = this.street.at(s + o * 1.5); return Math.min(4, this.street.gap(p, 1).d) + Math.min(4, this.street.gap(p, -1).d); })); }

  // A place beside the wall: inset metres from it, along metres further up the street
  spot(s, side, inset, along = 0) {
    const p = this.street.at(s + along), d = Math.min(this.street.gap(p, side).d, 4) - inset;
    return { x: p.x - p.tz * side * d, z: p.z + p.tx * side * d, turn: Math.atan2(p.tz * side, -p.tx * side), p };
  }
  // The middle of what is left free at s, as metres to the right of the way
  free(s) {
    const p = this.street.at(s);
    const gate = this.mid.find((m) => Math.abs(m[0] - s) < 1.5);
    if (gate) return gate[1];
    if (this.bend(s)) return 0;
    const w = { 1: Math.min(4, this.street.gap(p, 1).d), [-1]: Math.min(4, this.street.gap(p, -1).d) };
    for (const b of this.blocked) if (s > b.from - 1.6 && s < b.to + 1.6) w[b.side] -= b.w;
    return (w[1] - w[-1]) / 2;
  }
  // Circles that stand for cars and bollards, for a partner who looks where the sofa goes
  solid(high) {
    const out = [];
    for (const t of this.things) {
      if (t.body.mass) continue;
      const p = t.body.position;
      if (t.kind === 'car' && !high) { const f = t.body.vectorToWorldFrame(V(0, 0, 1)); for (const o of [-1.2, 0, 1.2]) out.push([p.x + f.x * o, p.z + f.z * o, 0.85]); } else if (t.kind === 'tree') out.push([p.x, p.z, 0.15]);
    }
    return out;
  }
  block(s, side, w, long) { this.blocked.push({ from: s - long / 2, to: s + long / 2, side, w }); }

  add(geo, half, mass, x, y, z, turn, o = {}) {
    const body = new C.Body({ mass, material: this.game.mats.prop, collisionFilterGroup: 2, collisionFilterMask: 1 | 2 | 4 | 8, linearDamping: 0.12, angularDamping: 0.25, allowSleep: true, sleepSpeedLimit: 0.35, sleepTimeLimit: 0.4 });
    body.addShape(o.ball ? new C.Sphere(o.ball) : new C.Box(V(...half)));
    body.position.set(x, y, z);
    body.quaternion.setFromEuler(0, turn, 0);
    const mesh = new THREE.Mesh(geo, PAINT);
    mesh.castShadow = mesh.receiveShadow = true;
    this.game.stage.add(mesh);
    this.game.world.addBody(body);
    if (mass) body.sleep();
    const t = { mesh, body, from: V(x, y, z), done: false, ...o };
    body.thing = t; body.kind = o.kind || 'thing';
    mesh.position.copy(body.position); mesh.quaternion.copy(body.quaternion);
    this.things.push(t);
    return t;
  }

  scooters(s, side) {
    const n = 5;
    for (let i = 0; i < n; i++) {
      const at = this.spot(s, side, 0.98, (i - (n - 1) / 2) * 0.74);
      this.add(scooter(this.r.pick(SCOOTERS)), [0.2, 0.5, 0.84], 24, at.x, 0.5, at.z, at.turn, { name: 'scooter', price: 320, snd: 'metal' });
    }
    this.block(s, side, 1.85, n * 0.74);
  }
  car(s, side, inset = 0.92) {
    const at = this.spot(s, side, inset), t = this.add(car(this.r.pick(CARS)), [0.8, 0.68, 1.9], 0, at.x, 0.68, at.z, at.turn + Math.PI / 2, { name: 'car', price: 240, snd: 'metal', kind: 'car' });
    t.rest = t.mesh.quaternion.clone();
    this.block(s, side, inset + 0.88, 3.8);
  }
  // Double-parked, of course: one narrow way past it, or over it
  double(s, side) {
    const inset = Math.max(0.92, this.width(s) - 1.8 - 0.86);
    this.car(s, side, inset);
    if (inset > 1.9) this.pots(s, side);
  }
  works(s, side) {
    const inset = Math.max(0.6, this.width(s) - 1.8 - 0.5);
    for (const o of [-0.55, 0.55]) {
      const at = this.spot(s, side, inset, o);
      this.add(shape('plank', (k) => { for (let i = 0; i < 6; i++) k.box(i % 2 ? '#fff' : '#e0412f', [(i - 2.5) * 0.17, 0.3, 0], [0.17, 0.24, 0.06]); return k.box('#f0b429', [-0.4, 0, 0], [0.07, 0.9, 0.3]).box('#f0b429', [0.4, 0, 0], [0.07, 0.9, 0.3]).ball('#ffb52e', [0, 0.5, 0], 0.18); }), [0.5, 0.45, 0.16], 8, at.x, 0.46, at.z, at.turn + Math.PI / 2, { name: 'plank', price: 60, snd: 'wood' });
    }
    for (const [o, q] of [[-1.1, 0.3], [-1.1, -0.35], [1.1, 0.3], [1.1, -0.35], [0, 0.42]]) {
      const at = this.spot(s, side, inset + q, o);
      this.add(shape('cone', (k) => k.box('#e8662c', [0, -0.28, 0], [0.36, 0.05, 0.36]).cone('#f0702f', [0, 0, 0], [0.28, 0.6, 0.28]).tube('#fff', [0, -0.02, 0], [0.17, 0.12, 0.17])), [0.14, 0.3, 0.14], 2, at.x, 0.31, at.z, at.turn, { name: 'roadcone', price: 9, snd: 'wood' });
    }
    this.block(s, side, inset + 0.45, 2.4);
  }
  // Bollards right across: people fit between them, a sofa only passes above
  bollards(s) {
    const p = this.street.at(s), a = this.street.gap(p, -1).d, b = this.street.gap(p, 1).d, n = Math.floor((a + b) / 1.06), step = (a + b) / n;
    for (let i = 0; i < n; i++) {
      const o = -a + step * (i + 0.5);
      this.add(shape('bollard', (k) => k.tube('#30343c', [0, -0.05, 0], [0.17, 0.9, 0.17]).ball('#ffcf33', [0, 0.42, 0], 0.24).tube('#ffcf33', [0, 0.18, 0], [0.19, 0.1, 0.19])), [0.08, 0.5, 0.08], 0, p.x - p.tz * o, 0.5, p.z + p.tx * o, Math.atan2(p.tx, p.tz), { kind: 'bollard' });
    }
    this.gates.push(s);
    this.mid.push([s, -a + step * Math.max(1, Math.round((a + b) / 2 / step))]);
  }
  cafe(s, side) {
    for (const o of [-1.5, 0.6]) {
      const at = this.spot(s, side, 0.75, o);
      this.add(table(), [0.32, 0.37, 0.32], 7, at.x, 0.38, at.z, at.turn, { name: 'table', price: 45, snd: 'plate' });
      for (const c of [-0.68, 0.68]) { const q = this.spot(s, side, 0.75, o + c); this.add(chair(), [0.19, 0.43, 0.19], 3.5, q.x, 0.44, q.z, at.turn + (c < 0 ? 1 : -1) * side * Math.PI / 2, { name: 'chair', price: 20, snd: 'wood' }); }
    }
    this.block(s, side, 1.25, 4.4);
  }
  melons(s, side) {
    const at = this.spot(s, side, 0.5);
    this.add(STAND(), [0.75, 0.35, 0.4], 30, at.x, 0.36, at.z, at.turn, { name: 'stand', price: 90, snd: 'wood' });
    const cos = Math.cos(at.turn), sin = Math.sin(at.turn), R = 0.19;
    const put = (lx, y, lz) => this.add(melon(), null, 2.5, at.x + lx * cos + lz * sin, y, at.z - lx * sin + lz * cos, this.r() * 6, { ball: R, name: 'melon', price: 6, snd: 'splat', melon: true });
    for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) put((i - 1.5) * 0.384, 0.905, (j - 0.5) * 0.384);
    for (let i = 0; i < 3; i++) put((i - 1) * 0.384, 1.18, 0);
    this.block(s, side, 1.0, 1.8);
  }
  crates(s, side) {
    const at = this.spot(s, side, 0.4);
    for (let i = 0; i < 5; i++) this.add(crate(), [0.31, 0.145, 0.21], 3.5, at.x, 0.15 + i * 0.295, at.z, at.turn + (this.r() - 0.5) * 0.12, { name: 'crate', price: 12, snd: 'wood', oranges: true });
    const b = this.spot(s, side, 0.4, 0.8);
    for (let i = 0; i < 3; i++) this.add(crate(), [0.31, 0.145, 0.21], 3.5, b.x, 0.15 + i * 0.295, b.z, b.turn + (this.r() - 0.5) * 0.12, { name: 'crate', price: 12, snd: 'wood', oranges: true });
    this.block(s, side, 0.75, 1.8);
  }
  cakes(s, side) {
    const at = this.spot(s, side, 0.6);
    this.add(table(), [0.32, 0.37, 0.32], 12, at.x, 0.38, at.z, at.turn, { name: 'table', price: 45, snd: 'plate' });
    this.add(cake(), [0.4, 0.43, 0.4], 3, at.x, 1.2, at.z, at.turn, { name: 'cake', price: 650, snd: 'splat', cream: true });
    this.block(s, side, 1.05, 1.2);
  }
  pots(s, side) {
    for (let i = 0; i < 4; i++) { const at = this.spot(s, side, 0.3, (i - 1.5) * 0.62); this.add(pot(this.r.pick([0, 1, 2])), [0.17, 0.36, 0.17], 5, at.x, 0.37, at.z, at.turn, { name: 'pot', price: 15, snd: 'plate' }); }
    this.block(s, side, 0.55, 2.5);
  }
  bin(s, side) {
    const at = this.spot(s, side, 0.5);
    this.add(bin(), [0.58, 0.55, 0.38], 26, at.x, 0.56, at.z, at.turn, { name: 'bin', price: 180, snd: 'metal' });
    this.block(s, side, 0.95, 1.4);
  }
  tree(s, side) {
    const at = this.spot(s, side, 0.75), k = new Kit().tube('#7a5a3c', [0, -0.1, 0], [0.2, 2.6, 0.2]);
    k.ball('#3f7d3a', [0, 1.6, 0], [1.5, 1.2, 1.5]).ball('#4f9145', [0.35, 1.9, 0.2], 0.95).ball('#4a8a40', [-0.35, 1.8, -0.2], 1);
    const t = this.add(k.geometry(), [0.12, 1.2, 0.12], 0, at.x, 1.2, at.z, 0, { kind: 'tree', snd: 'wood' });
    t.fruit = 9;
    this.block(s, side, 0.95, 0.6);
  }
  cat(s, side) {
    const at = this.spot(s, side, 1.0), mesh = catMesh(this.r.pick(['#f0a04a', '#5b5f68', '#f3efe6', '#2e2b30']));
    mesh.position.set(at.x, 0, at.z); mesh.rotation.y = at.turn;
    this.game.stage.add(mesh);
    this.cats.push({ mesh, state: 'sit', rider: this.cats.length % 2 === 0, vx: 0, vz: 0, y: 0, vy: 0, t: 0 });
  }
  pigeons(s) {
    const p = this.street.at(s), o = this.free(s);
    for (let i = 0; i < 9; i++) {
      const mesh = new THREE.Mesh(shape('pigeon' + (i % 2), (k) => k.ball(i % 2 ? '#8d95a6' : '#b9bfca', [0, 0.14, 0], [0.16, 0.17, 0.3]).ball('#5c7f7a', [0, 0.26, 0.13], 0.12).cone('#e8a23d', [0, 0.25, 0.22], [0.04, 0.09, 0.04], [1.57, 0, 0]).box('#6a7284', [0.09, 0.16, -0.02], [0.03, 0.1, 0.24]).box('#6a7284', [-0.09, 0.16, -0.02], [0.03, 0.1, 0.24])), new THREE.MeshLambertMaterial({ vertexColors: true }));
      mesh.position.set(p.x - p.tz * o + (this.r() - 0.5) * 2.2, 0, p.z + p.tx * o + (this.r() - 0.5) * 2.2);
      mesh.rotation.y = this.r() * 6; mesh.castShadow = true;
      this.game.stage.add(mesh);
      this.birds.push({ mesh, up: 0, dir: this.r() * 6.28, t: this.r() * 5 });
    }
  }
  person(s, side, cast, back) {
    const o = this.free(s), p = this.street.at(s), who = new Person({ ...CAST[cast] });
    const body = new C.Body({ mass: 38, material: this.game.mats.slip, collisionFilterGroup: 2, collisionFilterMask: 1 | 2 | 4 | 8, linearDamping: 0.2, angularDamping: 0.3, fixedRotation: true });
    body.addShape(new C.Box(V(0.24, 0.82, 0.2)));
    body.position.set(p.x - p.tz * o, 0.83, p.z + p.tx * o);
    body.kind = 'person'; body.allowSleep = false;
    this.game.world.addBody(body); this.game.stage.add(who.group);
    const it = { who, body, s, dir: back ? -1 : 1, cast, state: 'walk', t: 0 };
    body.person = it;
    this.people.push(it);
  }
  tourist(s, side) { this.person(s, side, 'tourist', true); }
  yiayia(s, side) { this.person(s, side, 'yiayia', false); }
  waiter(s, side) {
    const at = this.spot(s, side, 0.55), who = new Person({ ...CAST.waiter });
    who.group.position.set(at.x, 0, at.z); who.group.rotation.y = at.turn;
    const tray = new Kit().tube('#c9ced2', [0, 0, 0], [0.56, 0.03, 0.56]).tube('#7a4a26', [0, 0.17, 0], [0.18, 0.28, 0.18]).tube('#f0dcb8', [0, 0.33, 0], [0.19, 0.06, 0.19]).tube('#e23d34', [0.03, 0.4, 0], [0.03, 0.3, 0.03]).mesh();
    tray.position.set(0.42, 1.62, 0.3); who.group.add(tray);
    who.reach(1, 0.42, 1.56, 0.3); who.reach(0, -0.36, 0.76, 0.08);
    this.game.stage.add(who.group);
    this.refills.push({ who, tray, x: at.x, z: at.z, used: false });
  }
  // Two men who carry a window pane across the street, back and forth, for ever
  glass(s) {
    const p = this.street.at(s), a = Math.min(4, this.street.gap(p, -1).d), b = Math.min(4, this.street.gap(p, 1).d);
    const body = new C.Body({ mass: 0, type: C.Body.KINEMATIC, collisionFilterGroup: 2, collisionFilterMask: 4 | 8 });
    body.addShape(new C.Box(V(0.65, 0.75, 0.05)));
    body.kind = 'pane';
    body.quaternion.setFromEuler(0, Math.atan2(p.tx, p.tz), 0);
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(1.3, 1.5, 0.05), new THREE.MeshLambertMaterial({ color: '#a9e4f5', transparent: true, opacity: 0.55, emissive: '#3a7f96', emissiveIntensity: 0.4 }));
    const shine = new THREE.Mesh(new THREE.PlaneGeometry(0.14, 1.5), new THREE.MeshBasicMaterial({ color: '#fff', transparent: true, opacity: 0.7, side: THREE.DoubleSide }));
    shine.rotation.z = -0.5; shine.position.z = 0.03; shine.scale.y = 0.8; mesh.add(shine);
    const men = [0, 1].map(() => { const m = new Person({ ...CAST.glazier }); this.game.stage.add(m.group); return m; });
    this.game.world.addBody(body); this.game.stage.add(mesh);
    const it = { body, mesh, men, p, lo: -a + 1.25, hi: b - 1.25, o: -a + 1.25, dir: 1, broken: false, wait: 0 };
    body.pane = it;
    this.panes.push(it);
  }
  laundry(s) {
    const p = this.street.at(s), a = this.street.gap(p, -1).d, b = this.street.gap(p, 1).d;
    if (a > 5 || b > 5) return;
    const k = new Kit(), w = a + b, mid = (b - a) / 2, items = [];
    const turn = Math.atan2(p.tx, p.tz), at = (o) => [p.x - p.tz * o, p.z + p.tx * o];
    const [mx, mz] = at(mid);
    k.box('#fff', [mx, 2.75, mz], [w, 0.03, 0.03], [0, turn, 0]);
    this.game.stage.add(k.mesh());
    for (let i = 0; i < 5; i++) {
      const [x, z] = at(mid + (i - 2) * w / 5.6), c = this.r.pick(['#ffffff', '#f7a8b8', '#9fd3ef', '#ffe27a', '#e23d34']);
      const m = new Kit();
      if (i % 2) m.box(c, [0, -0.17, 0], [0.56, 0.2, 0.04]).box(c, [-0.17, -0.3, 0], [0.2, 0.14, 0.04]).box(c, [0.17, -0.3, 0], [0.2, 0.14, 0.04]).ball('#e2436b', [0, -0.17, 0.02], [0.1, 0.1, 0.03]);
      else m.box(c, [0, -0.28, 0], [0.46, 0.52, 0.04]).box(c, [-0.3, -0.13, 0], [0.2, 0.2, 0.04], [0, 0, 0.5]).box(c, [0.3, -0.13, 0], [0.2, 0.2, 0.04], [0, 0, -0.5]);
      const mesh = m.mesh();
      mesh.position.set(x, 2.74, z); mesh.rotation.y = turn;
      this.game.stage.add(mesh);
      items.push({ mesh, x, z, taken: false, t: i });
    }
    this.lines.push(...items);
  }

  // Called when the sofa or a carrier runs into something
  struck(body, v, by) {
    const g = this.game, at = body.position;
    if (body.kind === 'bollard' && by === 'sofa' && !(this.told > g.t)) { this.told = g.t + 4; g.warn(T('up')); }
    if (body.kind === 'car' && v > 1) {
      const t = body.thing; t.wobble = 1;
      if (!t.done && by === 'sofa' && v > 1.5) { t.done = true; sound('alarm'); g.charge(t.name, t.price, at); }
    } else if (body.kind === 'tree' && v > 0.8 && body.thing.fruit > 0) {
      for (let i = 0; i < 3 && body.thing.fruit > 0; i++, body.thing.fruit--) g.bits.throw(V(at.x + (Math.random() - 0.5), 3, at.z + (Math.random() - 0.5)), '#f5932a', 1, { up: 1, size: 0.15, spread: 1, life: 6 });
    } else if (body.kind === 'person' && body.person.state === 'walk' && v > (by === 'sofa' ? 1.1 : 2.4)) {
      const p = body.person;
      p.state = 'down'; p.t = 0;
      body.fixedRotation = false; body.updateMassProperties();
      body.velocity.y = 4 + v; body.angularVelocity.set((Math.random() - 0.5) * 9, 4, (Math.random() - 0.5) * 9);
      sound('yell'); g.say(p.who.head, any(p.cast === 'yiayia' ? 'yiayia' : 'ped')); g.charge('person', 5, at);
    } else if (body.kind === 'pane' && !body.pane.broken && v > 0.2) {
      const p = body.pane;
      p.broken = true; p.mesh.visible = false; g.world.removeBody(body);
      g.bits.throw(at, '#c5effa', 42, { up: 4, size: 0.12, spread: 4, flat: true });
      sound('glass'); g.shake(0.5); g.charge('pane', 400, at);
      T('pane_hit').forEach((line, i) => g.say(p.men[i].head, line, 2.6 + i));
    } else if (body.kind === 'moped' && this.moped && !this.moped.crashed) {
      const m = this.moped;
      m.crashed = true; m.t = 0;
      const vel = body.velocity.clone();
      body.type = C.Body.DYNAMIC; body.mass = 45; body.updateMassProperties();
      body.velocity.set(vel.x * 0.25, 5.5, vel.z * 0.25); body.angularVelocity.set(3, 7, 4);
      g.bits.throw(at, '#f2d7a0', 7, { up: 6, size: 0.36, spread: 3, flat: true, life: 4 }); g.bits.throw(at, '#d8433b', 16, { up: 5, size: 0.09, spread: 3 });
      sound('metal'); sound('yell'); g.say(m.mesh, T('moped_hit')); g.charge('pizza', 14, at);
    }
  }

  ride(dt) { // the pizza moped, which comes at you
    const g = this.game;
    if (!this.moped) {
      if (!this.mopedIn || (this.mopedWait -= dt) > 0 || g.s > this.street.length - 38) return;
      const mesh = new THREE.Group();
      mesh.add(new THREE.Mesh(scooter('#f2c230', true), PAINT));
      const man = new Person({ skin: '#dfa276', shirt: '#e23d34', pants: '#333', hair: '#e23d34', brow: '#222' });
      man.group.position.set(0, -0.32, -0.3); man.group.scale.setScalar(0.92); man.legs.forEach((l) => { l.rotation.x = -1.2; });
      man.reach(0, -0.28, 0.95, 0.72); man.reach(1, 0.28, 0.95, 0.72);
      mesh.add(man.group);
      const body = new C.Body({ mass: 0, type: C.Body.KINEMATIC, material: g.mats.prop, collisionFilterGroup: 2, collisionFilterMask: 1 | 4 | 8, angularDamping: 0.3 });
      body.addShape(new C.Box(V(0.24, 0.62, 0.84))); body.kind = 'moped';
      this.moped = { mesh, body, s: Math.min(this.street.length, g.s + 34), o: 0, t: 0, crashed: false, beep: 0 };
      this.moped.o = this.free(this.moped.s);
      const p = this.street.at(this.moped.s); body.position.set(p.x, 0.62, p.z);
      g.world.addBody(body); g.stage.add(mesh);
      g.warn(T('warn'));
    }
    const m = this.moped, b = m.body;
    m.t += dt;
    if (!m.crashed) {
      const speed = 6.2;
      m.s -= speed * dt;
      // keeps to one side of what is free, so there is room if you move over
      m.o += (this.free(m.s) + 0.75 - m.o) * Math.min(1, dt * 4);
      const p = this.street.at(m.s), x = p.x - p.tz * m.o, z = p.z + p.tx * m.o;
      b.velocity.set((x - b.position.x) / dt, 0, (z - b.position.z) / dt);
      const v = Math.hypot(b.velocity.x, b.velocity.z);
      if (v > 9) { b.velocity.scale(9 / v, b.velocity); }
      if (v > 0.5) b.quaternion.setFromEuler(0, Math.atan2(b.velocity.x, b.velocity.z), 0);
      if ((m.beep -= dt) < 0) { m.beep = 1.5; sound('horn'); g.say(m.mesh, T('moped'), 0.9); }
    }
    m.mesh.position.copy(b.position); m.mesh.quaternion.copy(b.quaternion);
    if ((m.crashed && m.t > 5) || (!m.crashed && (m.s < 1 || m.s < g.s - 16))) {
      g.world.removeBody(b); g.stage.remove(m.mesh); this.moped = null; this.mopedWait = this.mopedIn;
    }
  }

  update(dt, t) {
    const g = this.game, guys = g.guys, near = (x, z) => Math.min(...guys.map((k) => Math.hypot(k.body.position.x - x, k.body.position.z - z)));
    for (const o of this.things) {
      if (o.wobble) { o.wobble = Math.max(0, o.wobble - dt * 1.2); o.mesh.quaternion.copy(o.rest); o.mesh.rotateZ(Math.sin(o.wobble * 30) * 0.06 * o.wobble); }
      if (!o.body.mass || o.body.sleepState === C.Body.SLEEPING || o.gone) continue;
      const b = o.body;
      o.mesh.position.copy(b.position); o.mesh.quaternion.copy(b.quaternion);
      const speed = b.velocity.length();
      if (o.melon && (o.top = Math.max(speed, (o.top || 0) * 0.96)) > 3.4 && speed < o.top * 0.55) { // it has just hit something, hard
        o.gone = true; o.mesh.visible = false; g.later(() => g.world.removeBody(b));
        g.bits.throw(b.position, '#e8323f', 9, { up: 3, size: 0.13, spread: 2.4 }); g.bits.throw(b.position, '#2f7d3a', 5, { up: 3, size: 0.14, spread: 2.4 });
        sound('splat');
      }
      if (o.done) continue;
      const up = 1 - 2 * (b.quaternion.x ** 2 + b.quaternion.z ** 2);
      if (o.gone || (!o.ball && up < 0.75) || b.position.distanceTo(o.from) > 0.75) {
        o.done = true;
        g.charge(o.name, o.price, b.position);
        sound(o.snd, 0.8);
        if (o.oranges) g.bits.throw(b.position, '#f5932a', 6, { up: 3, size: 0.13, spread: 2, life: 5 });
        if (o.cream) { g.bits.throw(b.position, '#ffffff', 30, { up: 4, size: 0.16, spread: 3 }); g.shake(0.4); }
      }
    }
    for (const p of this.people) {
      const b = p.body;
      p.t += dt;
      if (p.state === 'walk') {
        p.s = this.street.along(b.position.x, b.position.z, p.s);
        if (p.s < 2) p.dir = 1; if (p.s > this.street.length - 4) p.dir = -1;
        const q = this.street.at(p.s + p.dir * 2), o = this.free(p.s + p.dir * 2);
        const dx = q.x - q.tz * o - b.position.x, dz = q.z + q.tx * o - b.position.z, d = Math.hypot(dx, dz) || 1;
        const away = Math.abs(p.s - g.s) < 30 ? 0.85 : 0;
        b.velocity.x += (dx / d * away - b.velocity.x) * dt * 6; b.velocity.z += (dz / d * away - b.velocity.z) * dt * 6;
        b.quaternion.setFromEuler(0, Math.atan2(dx, dz), 0); b.angularVelocity.set(0, 0, 0);
        p.who.walk(dt, away); p.who.swingArms();
        // nose to nose with a sofa for a moment: over they go
        p.jam = near(b.position.x, b.position.z) < 0.95 || Math.hypot(b.position.x - g.sofa.body.position.x, b.position.z - g.sofa.body.position.z) < 1.1 ? (p.jam || 0) + dt : 0;
        if (p.jam > 0.7) { p.jam = 0; this.struck(b, 3, 'sofa'); }
      } else {
        p.who.armsUp(t);
        if (p.t > 3) { // up again, a little offended
          p.state = 'walk'; p.dir *= -1; b.fixedRotation = true; b.updateMassProperties(); b.position.y = 0.9; b.velocity.set(0, 0, 0); b.quaternion.setFromEuler(0, 0, 0);
        }
      }
      p.who.group.position.set(b.position.x, b.position.y, b.position.z); p.who.group.quaternion.copy(b.quaternion);
      p.who.group.translateY(-0.82);
    }
    for (const p of this.panes) {
      const man = (m, o, i) => { m.group.position.set(p.p.x - p.p.tz * o, 0, p.p.z + p.p.tx * o); m.group.rotation.y = Math.atan2(-p.p.tz * (i ? -1 : 1), p.p.tx * (i ? -1 : 1)); };
      if (p.broken) { p.men.forEach((m) => { m.walk(dt, 0); m.armsUp(t); }); continue; }
      if (p.wait > 0) p.wait -= dt; else p.o += p.dir * 0.85 * dt;
      if (p.o > p.hi) { p.o = p.hi; p.dir = -1; p.wait = 1.1; } if (p.o < p.lo) { p.o = p.lo; p.dir = 1; p.wait = 1.1; }
      p.body.position.set(p.p.x - p.p.tz * p.o, 1.0, p.p.z + p.p.tx * p.o);
      p.mesh.position.copy(p.body.position); p.mesh.quaternion.copy(p.body.quaternion);
      p.men.forEach((m, i) => { man(m, p.o + (i ? 0.95 : -0.95), i); m.walk(dt, p.wait > 0 ? 0 : 0.9); m.reach(0, -0.24, 1.2, 0.32); m.reach(1, 0.24, 0.8, 0.32); });
    }
    for (const c of this.cats) {
      c.t += dt;
      const m = c.mesh, d = near(m.position.x, m.position.z), sofa = g.sofa;
      if (c.state === 'sit') {
        m.scale.y = 1.15 + Math.sin(t * 3 + c.t) * 0.03;
        if (d < 2.6 && c.t > 1) {
          sound('meow');
          if (c.rider && sofa.cats.length < 3) { // hops on and comes along
            c.state = 'hop'; c.t = 0; c.from = m.position.clone(); sofa.cats.push(c); c.seat = sofa.cats.length - 1; g.pop(T('cat'), m.position, 'good');
          } else { c.state = 'run'; const a = Math.atan2(m.position.x - sofa.body.position.x, m.position.z - sofa.body.position.z) + (Math.random() - 0.5); c.vx = Math.sin(a) * 6; c.vz = Math.cos(a) * 6; c.vy = 4; c.t = 0; }
        }
      } else if (c.state === 'hop') {
        const f = clamp(c.t / 0.5, 0, 1), to = new THREE.Vector3([-0.42, 0.42, 0][c.seat] * sofa.L * 0.85, 0.5, c.seat === 2 ? -0.3 : 0);
        if (f < 1) { sofa.group.localToWorld(to); m.position.lerpVectors(c.from, to, f); m.position.y += Math.sin(f * Math.PI) * 0.9; } else { sofa.group.add(m); m.position.copy(to); m.rotation.set(0, c.seat, 0); c.state = 'ride'; }
      } else if (c.state === 'run') {
        c.vy -= 14 * dt;
        m.position.x += c.vx * dt; m.position.z += c.vz * dt; m.position.y = Math.max(0, m.position.y + c.vy * dt);
        if (m.position.y === 0) c.vy = 2.4;
        m.rotation.y = Math.atan2(c.vx, c.vz);
        if (c.t > 2.5) { m.visible = false; c.state = 'gone'; }
      }
    }
    for (const b of this.birds) {
      const m = b.mesh; b.t += dt;
      if (!b.up) { m.rotation.x = Math.max(0, Math.sin(b.t * 5)) * 0.6; if (near(m.position.x, m.position.z) < 2.8) { b.up = 1; b.t = 0; sound('flap'); } } else if (m.visible) {
        m.position.x += Math.sin(b.dir) * 3.5 * dt; m.position.z += Math.cos(b.dir) * 3.5 * dt; m.position.y += (2.5 + b.t * 3) * dt; m.rotation.set(-0.4, b.dir, Math.sin(b.t * 40) * 0.7);
        if (b.t > 3) m.visible = false;
      }
    }
    for (const l of this.lines) {
      if (l.taken) continue;
      l.mesh.rotation.x = Math.sin(t * 2 + l.t) * 0.12;
      const s = g.sofa;
      if (s.body.position.y > 1.5) {
        const p = s.group.worldToLocal(new THREE.Vector3(l.x, s.body.position.y, l.z));
        if (Math.abs(p.x) < s.L / 2 && Math.abs(p.z) < 0.6) {
          l.taken = true; s.group.add(l.mesh);
          l.mesh.position.set(p.x, 0.62, -0.18); l.mesh.rotation.set(-0.5, 0, 0.2 * (l.t - 2));
          g.charge('laundry', 8, s.body.position); sound('flap');
        }
      }
    }
    for (const w of this.refills) {
      w.who.head.rotation.z = Math.sin(t * 3) * 0.08;
      if (!w.used && near(w.x, w.z) < 2.1 && g.coffee < 0.97) { w.used = true; w.tray.visible = false; g.coffee = 1; g.charge('frappe', 4, V(w.x, 1, w.z)); g.say(w.who.head, T('waiter')); g.later(() => g.say(g.sofa.grandpa.head, T('grandpa_full')), 1.4); sound('sip'); }
    }
    this.ride(dt);
  }
}

// Shards, splashes, oranges and confetti
export class Bits {
  constructor(scene, n = 260) {
    this.list = Array.from({ length: n }, () => ({ life: 0, p: new THREE.Vector3(), v: new THREE.Vector3(), r: new THREE.Euler(), s: 1, flat: 1 }));
    this.mesh = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.5, 1), new THREE.MeshLambertMaterial(), n);
    this.mesh.frustumCulled = false; this.mesh.castShadow = true;
    this.next = 0; this.o = new THREE.Object3D(); this.c = new THREE.Color();
    scene.add(this.mesh);
    for (let i = 0; i < n; i++) this.mesh.setColorAt(i, this.c.set('#fff'));
  }
  throw(at, color, n, { up = 3, size = 0.12, spread = 3, life = 2.2, flat = false } = {}) {
    for (let i = 0; i < n; i++) {
      const k = this.next++ % this.list.length, b = this.list[k];
      b.life = life * (0.7 + Math.random() * 0.5); b.s = size * (0.7 + Math.random() * 0.6); b.flat = flat ? 0.15 : 1;
      b.p.set(at.x + (Math.random() - 0.5) * 0.5, at.y + Math.random() * 0.4, at.z + (Math.random() - 0.5) * 0.5);
      b.v.set((Math.random() - 0.5) * spread * 2, up * (0.5 + Math.random() * 0.8), (Math.random() - 0.5) * spread * 2);
      this.mesh.setColorAt(k, this.c.set(Array.isArray(color) ? color[i % color.length] : color));
    }
    this.mesh.instanceColor.needsUpdate = true;
  }
  update(dt) {
    this.list.forEach((b, i) => {
      if (b.life > 0) {
        b.life -= dt; b.v.y -= 14 * dt; b.p.addScaledVector(b.v, dt);
        if (b.p.y < b.s / 2) { b.p.y = b.s / 2; b.v.y *= -0.35; b.v.x *= 0.7; b.v.z *= 0.7; } else { b.r.x += b.v.z * dt * 3; b.r.z -= b.v.x * dt * 3; }
      }
      const s = b.life > 0 ? b.s * Math.min(1, b.life * 3) : 0;
      this.o.position.copy(b.p); this.o.rotation.copy(b.r); this.o.scale.set(s, s * b.flat, s); this.o.updateMatrix();
      this.mesh.setMatrixAt(i, this.o.matrix);
    });
    this.mesh.instanceMatrix.needsUpdate = true;
  }
}
