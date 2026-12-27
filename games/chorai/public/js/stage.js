// The stage: the floor with its two trapdoors, and behind it a piece of street where the answer is shown to scale.
import * as THREE from '../vendor/three.module.min.js';
import { Kit, dice, ease, lerp } from './build.js';
import { item } from './items.js';

const K = 1.75;                       // one metre of the street on the stage
const WALL = -6.6, BACK = -8.6, CURB = 0.28, DEEP = 3.4, WIDEST = 4.4;
const BLUE = '#2f7fe0', ORANGE = '#ff8a2a', TILE = '#d8cdb8';

export function label(text, { color = '#fff', back = null, size = 64, high = 1 } = {}) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), font = `700 ${size}px Commissioner, system-ui, sans-serif`;
  x.font = font;
  c.width = Math.ceil(x.measureText(text).width) + size * 0.7; c.height = size * 1.5;
  x.font = font; x.textAlign = 'center'; x.textBaseline = 'middle';
  if (back) { x.fillStyle = back; x.beginPath(); x.roundRect(0, 0, c.width, c.height, size * 0.35); x.fill(); } else { x.lineWidth = size * 0.16; x.lineJoin = 'round'; x.strokeStyle = 'rgba(20,16,40,.75)'; x.strokeText(text, c.width / 2, c.height / 2); }
  x.fillStyle = color; x.fillText(text, c.width / 2, c.height / 2);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false }));
  s.scale.set((high * c.width) / c.height, high, 1); s.renderOrder = 5;
  return s;
}
export function gone(o) { o.removeFromParent(); o.traverse?.((m) => { m.material?.map?.dispose(); if (m.isSprite) m.material.dispose(); }); }

function stripes() {
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const x = c.getContext('2d'); x.fillStyle = '#b9ae99'; x.fillRect(0, 0, 64, 64); x.strokeStyle = '#efe6d2'; x.lineWidth = 14;
  for (const d of [-64, 0, 64]) { x.beginPath(); x.moveTo(d, 64); x.lineTo(d + 64, 0); x.stroke(); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t;
}

export class Stage {
  constructor(scene) {
    this.scene = scene;
    this.sky();
    this.doors();
    this.street();
    this.now = 0; this.steps = [];
  }
  sky() {
    const roll = dice(7), k = new Kit();
    // the rooftops of the town, far below
    for (let i = 0; i < 190; i++) {
      const x = roll.between(-75, 75), z = roll.between(-85, 22), w = roll.between(4, 8), h = roll.between(5, 15), y = -31 + h / 2;
      k.box(roll.pick(['#f4ead9', '#ecdcc2', '#f7efe4', '#e6cfae', '#dfe3e6']), [x, y, z], [w, h, w]);
      if (roll() < 0.5) k.tube('#f5f7f8', [x + 1, y + h / 2 + 0.6, z], [0.8, 1.5, 0.8], [0, 0, Math.PI / 2]).box('#2c4a7a', [x + 1, y + h / 2 + 0.4, z + 0.9], [1.7, 0.08, 1.2], [0.6, 0, 0]);
      else k.box(roll.pick(['#c8623a', '#d97a4a', '#4f9a6a']), [x, y + h / 2 + 0.1, z], [w * 0.7, 0.3, w * 0.5]);
    }
    this.scene.add(k.mesh(false));
    this.clouds = new THREE.Group();
    for (let i = 0; i < 9; i++) { const c = new Kit(), a = roll.between(-38, 38); for (let j = 0; j < 4; j++) c.ball('#ffffff', [a + j * 2.2, roll.between(-1, 1), 0], [roll.between(3, 5), roll.between(1.6, 2.6), 2.4]); const m = c.mesh(false); m.receiveShadow = false; m.position.set(0, roll.between(-12, 11), roll.between(-46, -26)); this.clouds.add(m); }
    this.scene.add(this.clouds);
  }
  doors() {
    // each half hangs on a hinge at its outer edge
    this.halves = [-1, 1].map((s) => {
      const hinge = new THREE.Group(), k = new Kit(), wide = 8.8;
      hinge.position.set(s * 9.7, 0, 0);
      k.box(s < 0 ? BLUE : ORANGE, [-s * wide / 2, -0.2, 0], [wide, 0.4, 10.6]);
      k.box(s < 0 ? '#5a9cf0' : '#ffa552', [-s * wide / 2, 0.005, 0], [wide - 0.5, 0.012, 10.1]);
      hinge.add(k.mesh());
      this.scene.add(hinge);
      return { hinge, s, open: 0, to: 0 };
    });
    const m = new THREE.Group(); m.add(new Kit().box('#fff3d6', [0, -0.2, 0], [1.72, 0.4, 10.6]).box('#1d1b3a', [0, 0.01, 0], [0.12, 0.02, 10.6]).mesh());
    this.scene.add(m); this.middle = { hinge: m, open: 0, to: 0 };
    const frame = new Kit();
    for (const s of [-1, 1]) frame.box('#fff3d6', [s * 10, -0.25, 0], [0.6, 0.7, 11.6]).box('#fff3d6', [0, -0.35, s * 5.6], [20.6, 0.6, 0.5]);
    for (const s of [-1, 1]) for (const z of [-5.6, 5.6]) frame.tube('#e23d34', [s * 10, 0.6, z], [0.35, 1.6, 0.35]).ball('#ffd23e', [s * 10, 1.55, z], 0.6);
    this.scene.add(frame.mesh());
    this.signs = new THREE.Group(); this.scene.add(this.signs);
  }
  sign(left, right) {
    [...this.signs.children].forEach(gone);
    [[left, -5.3], [right, 5.3]].forEach(([text, x]) => {
      const c = document.createElement('canvas'); c.width = 512; c.height = 256;
      const g = c.getContext('2d'); g.font = '800 190px Commissioner, system-ui, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = 'rgba(255,255,255,.92)'; g.fillText(text, 256, 138, 500);
      const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(6.4, 3.2), new THREE.MeshBasicMaterial({ map: t, transparent: true }));
      m.rotation.x = -Math.PI / 2; m.position.set(x, 0.03, 0.6); this.signs.add(m);
    });
  }
  street() {
    const g = this.set = new THREE.Group(); g.position.set(0, 0.6, BACK); this.scene.add(g);
    const k = new Kit().box('#6b5bb5', [0, -0.75, 0], [16, 0.9, DEEP + 0.8]).box('#4b4f5a', [0, -0.16, 0], [15.2, 0.32, DEEP]);
    for (let i = -3; i <= 3; i++) k.box('#e9e4d2', [i * 2.1 + 1.5, 0.005, 0.9], [1.1, 0.01, 0.12]);
    // the house that the sidewalk starts from
    k.box('#f6dfae', [WALL - 0.55, 2.6, 0], [1.1, 5.2, DEEP]).box('#c8623a', [WALL - 0.55, 5.3, 0], [1.35, 0.3, DEEP + 0.3]);
    for (const y of [1.2, 3.4]) k.box('#3d7f9a', [WALL - 0.55, y, DEEP / 2 + 0.02], [0.6, 1.2, 0.06]).box('#fff', [WALL - 0.55, y - 0.68, DEEP / 2 + 0.1], [0.8, 0.1, 0.2]);
    g.add(k.mesh());
    this.other = new Kit().box('#bfe0d2', [-WALL + 0.55, 2.6, 0], [1.1, 5.2, DEEP]).box('#c8623a', [-WALL + 0.55, 5.3, 0], [1.35, 0.3, DEEP + 0.3]).mesh();
    g.add(this.other);
    const cloth = new Kit();
    for (let i = 0; i < 11; i++) cloth.tube(i % 2 ? '#c22b3a' : '#a81f30', [0.32 + i * 0.62, 0, 0], [0.72, 5.4, 0.36]);
    this.curtain = [-1, 1].map((s) => { const m = new THREE.Mesh(cloth.geometry(), new THREE.MeshLambertMaterial({ vertexColors: true })); m.position.set(s * 7.75, 2.55, DEEP / 2 + 0.35); m.rotation.y = s > 0 ? Math.PI : 0; g.add(m); return m; });
    this.closed = 1; this.close = 1;
    g.add(new Kit().box('#ffd23e', [0, 5.4, DEEP / 2 + 0.35], [16.4, 0.36, 0.7]).mesh());
    // the crane that holds what has to fit
    this.rope = new Kit().tube('#3b3f49', [0, 5, 0], [0.07, 10, 0.07]).tube('#e8a03a', [0, 0.05, 0], [0.3, 0.3, 0.3]).mesh(false);
    this.hang = new THREE.Group(); this.hang.add(this.rope); g.add(this.hang);
    this.solid = new THREE.MeshLambertMaterial({ color: TILE }); this.maybe = new THREE.MeshLambertMaterial({ map: stripes() });
    this.marks = new THREE.Group(); g.add(this.marks);
  }

  // a new question: the curtain closes, and the thing hangs in front of it for everybody to see
  show(q) {
    this.steps = []; this.close = 1; this.q = q;
    if (this.thing) gone(this.thing);
    this.thing = null; this.hang.visible = q.type === 'fit';
    if (q.type === 'fit') { this.thing = item(q.item); this.thing.scale.setScalar(K); this.set.add(this.thing); this.hang.position.set(0, 0, 0); }
    this.x = 0; this.y = 1.3; this.z = DEEP / 2 + 2.1; this.fall = 0; this.vy = 0; this.mode = 'hang';
    for (const h of [...this.halves, this.middle]) h.to = 0;
  }
  // slab from a wall: sure up to `from`, striped up to `to`
  slab([from, to], side = -1) {
    const g = new THREE.Group(), start = side * -WALL, open = to >= 99, end = Math.min(open ? from + 0.9 : to, WIDEST), sure = Math.min(from, WIDEST);
    const put = (a, b, material) => {
      if (b - a < 0.02) return;
      const m = new THREE.Mesh(new THREE.BoxGeometry((b - a) * K, CURB, DEEP), material); m.receiveShadow = m.castShadow = true;
      m.position.set(-side * ((a + b) / 2) * K, CURB / 2, 0); g.add(m);
    };
    put(0, sure, this.solid); put(sure, end, this.maybe);
    g.position.x = start; g.scale.x = 0.001; this.marks.add(g);
    return { g, end: start - side * end * K, sure: start - side * sure * K };
  }
  // the answer. `tell` is called when the thing lands and when the floor opens
  // `says` are the widths in words, to stand above the sidewalks
  answer(t, saved, says, tell) {
    const q = this.q, at = (when, what) => this.steps.push({ when: this.now + when, what });
    [...this.marks.children].forEach(gone);
    this.close = 0;
    this.other.visible = q.type === 'pair';
    const a = this.slab(t.a), b = q.type === 'pair' ? this.slab(t.b, 1) : null;
    this.growing = b ? [a.g, b.g] : [a.g];
    if (b) for (const [text, x] of [['A', WALL + 1], ['B', -WALL - 1]]) { const s = label(text, { back: text === 'A' ? BLUE : ORANGE, high: 1.2 }); s.position.set(x, 3.6, 1); this.marks.add(s); }
    [[a, -1], [b, 1]].forEach(([one, side], i) => { if (one) at(1.5, () => { const s = label(says[i], { back: '#1d1b3a', high: 0.95 }); s.position.set(Math.max(-5.2, Math.min(5.2, WALL * -side + (side < 0 ? 1 : -1) * s.scale.x / 2)), q.type === 'fit' ? 4.5 : i ? 2.45 : 1.4, 1.6); this.marks.add(s); }); });
    if (q.type === 'fit') at(0.2, () => { this.mode = 'move'; });
    const fits = t.side < 0;
    this.land = { x: WALL + ((q.size ?? 0) / 2) * K, y: (t.a[1] > 0 ? CURB : 0), fits };
    if (q.type === 'fit') at(1.9, () => { this.mode = fits ? 'sit' : 'tip'; this.thing.position.y = this.land.y; tell('land', fits); });
    else at(1.6, () => tell('land', fits));
    at(3.0, () => { if (!saved) { for (const h of this.halves) if (h.s !== t.side) h.to = 1; this.middle.to = 1; } tell('floor'); });
  }

  update(dt) {
    this.now += dt;
    this.steps.sort((x, y) => x.when - y.when);
    this.clouds.position.x = Math.sin(this.now * 0.05) * 6;
    while (this.steps.length && this.steps[0].when <= this.now) this.steps.shift().what();
    for (const h of [...this.halves, this.middle]) {
      h.open += (h.to - h.open) * ease(h.to ? 11 : 6, dt);
      h.hinge.rotation.z = h === this.middle ? h.open * 1.5 : h.s * h.open * 1.45;
    }
    this.signs.children.forEach((m, i) => { m.visible = this.halves[i].open < 0.06; });
    this.closed += (this.close - this.closed) * ease(5, dt);
    for (const c of this.curtain) c.scale.x = lerp(0.07, 1.13, this.closed);
    for (const g of this.marks.children) if (g.isGroup) g.scale.x = this.close ? g.scale.x : Math.min(1, g.scale.x + dt * 1.1);
    if (!this.thing) return;
    const o = this.thing;
    if (this.mode === 'hang') { o.position.set(Math.sin(this.now * 1.3) * 0.35, this.y + Math.sin(this.now * 2) * 0.08, this.z); o.rotation.set(0, Math.sin(this.now * 0.8) * 0.55, Math.sin(this.now * 1.3) * 0.04); }
    if (this.mode === 'move') { const s = ease(4.5, dt), l = this.land; o.position.x += (l.x - o.position.x) * s; o.position.z += (0.1 - o.position.z) * s; o.position.y += ((o.position.z < 0.9 ? l.y : 1.6) - o.position.y) * ease(7, dt); o.rotation.y *= 1 - s; o.rotation.z *= 1 - s; }
    if (this.mode === 'sit') { o.position.x += (this.land.x - o.position.x) * ease(8, dt); o.scale.y = K * (1 + Math.sin(this.now * 9) * 0.03); }
    if (this.mode === 'tip') { // no room: it slides off the curb and falls over into the road
      this.fall = Math.min(1, this.fall + dt * 1.5);
      const f = this.fall * this.fall;
      o.position.x = this.land.x + f * 2.2; o.rotation.z = -f * 1.35; o.position.y = lerp(this.land.y, o.userData.size * 0.5, f) + Math.sin(this.fall * Math.PI) * 0.5;
    }
    const held = this.mode === 'hang' || this.mode === 'move';
    this.hang.visible = held;
    if (held) this.hang.position.set(o.position.x, o.position.y + 3.3, o.position.z);
  }
}
