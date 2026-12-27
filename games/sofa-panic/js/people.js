// Everybody with legs: the two carriers, grandpa on the sofa, passers-by and Mrs Soula.
import * as THREE from '../vendor/three.module.min.js';
import { Kit, PAINT, clamp, ease } from './build.js';

export const HATS = ['none', 'cone', 'chef', 'fez', 'pot', 'melon'];

function hat(kind) {
  const k = new Kit();
  if (kind === 'cone') k.box('#e8662c', [0, 0.02, 0], [0.62, 0.05, 0.62]).cone('#f0702f', [0, 0.32, 0], [0.42, 0.62, 0.42]).tube('#fff', [0, 0.27, 0], [0.31, 0.12, 0.31]);
  if (kind === 'chef') k.tube('#fff', [0, 0.12, 0], [0.42, 0.24, 0.42]).ball('#fff', [0, 0.34, 0], [0.62, 0.36, 0.62]).ball('#f3f3f3', [0.14, 0.42, 0.08], 0.3).ball('#f3f3f3', [-0.15, 0.4, -0.05], 0.3);
  if (kind === 'fez') k.tube('#c62f2f', [0, 0.12, 0], [0.44, 0.26, 0.44]).tube('#1d1d22', [-0.27, 0.0, 0], [0.09, 0.5, 0.09], [0, 0, -0.15]).tube('#1d1d22', [-0.12, 0.26, 0], [0.05, 0.3, 0.05], [0, 0, 1.4]);
  if (kind === 'pot') k.tube('#8d99a3', [0, 0.13, 0], [0.56, 0.34, 0.56]).tube('#6f7b85', [0, -0.03, 0], [0.62, 0.05, 0.62]).box('#3a3f45', [0, 0.02, 0.46], [0.1, 0.06, 0.5]);
  if (kind === 'melon') { k.ball('#2f7d3a', [0, 0.02, 0], [0.62, 0.5, 0.62]); for (let i = 0; i < 6; i++) k.ball('#8fcf6a', [Math.cos(i * 1.05) * 0.2, 0.06, Math.sin(i * 1.05) * 0.2], [0.1, 0.36, 0.1]); }
  return k.pos.length ? k.mesh() : new THREE.Group();
}

const LIMB = new THREE.CylinderGeometry(0.075, 0.075, 1, 8).translate(0, -0.5, 0);
const HAND = new THREE.SphereGeometry(0.12, 10, 8);
const DOWN = new THREE.Vector3(0, -1, 0), a = new THREE.Vector3(), b = new THREE.Vector3();

function face(k, { skin, brow = '#2a1c14', tash, mouth = true, beard }) {
  k.ball(skin, [0, 0, 0], [0.62, 0.62, 0.6]);
  for (const s of [-1, 1]) {
    k.ball('#fff', [s * 0.13, 0.06, 0.24], [0.2, 0.23, 0.14]).ball('#1c1512', [s * 0.12, 0.05, 0.31], [0.09, 0.11, 0.05]);
    k.box(brow, [s * 0.14, 0.22, 0.27], [0.18, 0.05, 0.06], [0, 0, s * -0.25]);
    k.ball(skin, [s * 0.31, 0, 0], [0.12, 0.18, 0.12]);
  }
  k.ball(skin, [0, -0.04, 0.34], [0.15, 0.17, 0.2]);
  if (tash) k.ball(tash, [-0.09, -0.13, 0.31], [0.24, 0.1, 0.1], [0, 0, 0.3]).ball(tash, [0.09, -0.13, 0.31], [0.24, 0.1, 0.1], [0, 0, -0.3]);
  else if (mouth) k.box('#7a2a22', [0, -0.15, 0.28], [0.16, 0.04, 0.04]);
  if (beard) k.ball(beard, [0, -0.22, 0.14], [0.46, 0.3, 0.36]);
}

export class Person {
  constructor(o) {
    this.o = o;
    this.group = new THREE.Group();
    const body = new Kit();
    const fat = o.fat || 1;
    if (o.dress) body.cone(o.shirt, [0, 0.78, 0], [0.86, 1.25, 0.8]).ball(o.shirt, [0, 1.1, 0], [0.56, 0.5, 0.46]);
    else {
      body.ball(o.pants, [0, 0.72, 0], [0.5 * fat, 0.34, 0.44 * fat]);
      body.ball(o.shirt, [0, 1.0, 0.02 * fat], [0.6 * fat, 0.72, 0.52 * fat]);
      if (o.stripes) for (const y of [0.86, 1.0, 1.14]) body.tube(o.stripes, [0, y, 0.02 * fat], [0.605 * fat * (y === 1 ? 1 : 0.94), 0.055, 0.53 * fat * (y === 1 ? 1 : 0.94)]);
      if (o.camera) body.box('#24272c', [0, 1.02, 0.3], [0.26, 0.18, 0.12]).tube('#5b636e', [0, 1.02, 0.38], [0.13, 0.12, 0.13], [Math.PI / 2, 0, 0]);
      if (o.apron) body.box('#fff', [0, 0.86, 0.25 * fat], [0.42, 0.56, 0.05]);
    }
    this.body = body.mesh();
    this.group.add(this.body);
    const head = new Kit();
    face(head, o);
    if (o.hair) head.ball(o.hair, [0, 0.13, -0.08], [0.66, 0.5, 0.58]);
    if (o.bun) head.ball(o.hair, [0, 0.36, -0.14], 0.28);
    if (o.scarf) head.ball(o.scarf, [0, 0.08, -0.06], [0.7, 0.62, 0.6]);
    if (o.cap) head.tube(o.cap, [0, 0.25, 0.0], [0.66, 0.12, 0.64]).box(o.cap, [0, 0.21, 0.3], [0.4, 0.05, 0.22]);
    if (o.sunhat) head.tube('#f3dfa8', [0, 0.2, 0], [1.0, 0.05, 1.0]).tube('#f3dfa8', [0, 0.3, 0], [0.58, 0.22, 0.58]);
    this.head = head.mesh();
    this.head.position.y = o.dress ? 1.6 : 1.62;
    this.group.add(this.head);
    this.hat = new THREE.Group();
    this.hat.position.y = 0.27;
    this.head.add(this.hat);
    const skin = new THREE.MeshLambertMaterial({ color: o.skin }), sleeve = new THREE.MeshLambertMaterial({ color: o.shirt });
    const cloth = new THREE.MeshLambertMaterial({ color: o.pants || '#333' });
    this.arms = [-1, 1].map((s) => {
      const arm = new THREE.Mesh(LIMB, sleeve), hand = new THREE.Mesh(HAND, skin);
      arm.castShadow = true;
      arm.position.set(s * 0.29 * fat, 1.24, 0.02);
      this.group.add(arm, hand);
      return { arm, hand, s };
    });
    this.legs = [-1, 1].map((s) => {
      const leg = new THREE.Group(), l = new THREE.Mesh(LIMB, cloth);
      l.scale.set(1.35, 0.52, 1.35); l.castShadow = true;
      const shoe = new Kit().ball(o.shoes || '#3a2a22', [0, -0.54, 0.07], [0.22, 0.17, 0.36]).mesh();
      leg.add(l, shoe);
      leg.position.set(s * 0.14, 0.62, 0);
      this.group.add(leg);
      return leg;
    });
    this.step = Math.random() * 6;
    this.speed = 0;
    this.shake = 0;
    this.wear(o.hat || 'none');
  }

  wear(kind) { this.hatKind = kind; this.hat.clear(); this.hat.add(hat(kind)); }

  reach(i, x, y, z) { // the hand goes to a place given in the person's own metres
    const { arm, hand } = this.arms[i];
    a.set(x, y, z).sub(arm.position);
    const size = Math.max(0.2, a.length());
    arm.quaternion.setFromUnitVectors(DOWN, b.copy(a).normalize());
    arm.scale.y = size;
    hand.position.set(x, y, z);
  }

  walk(dt, speed, back = 0) {
    this.speed += (speed - this.speed) * ease(10, dt);
    this.step += dt * (4 + this.speed * 3.4) * (back < 0 ? -1 : 1);
    const swing = clamp(this.speed / 3, 0, 1);
    this.legs.forEach((l, i) => { l.rotation.x = Math.sin(this.step + i * Math.PI) * 0.95 * swing; });
    this.shake = Math.max(0, this.shake - dt * 2);
    const bob = Math.abs(Math.sin(this.step)) * 0.1 * swing;
    this.body.position.y = bob;
    this.body.scale.y = 1 + Math.sin(this.step * 2) * 0.03 * swing;
    this.head.position.y = 1.62 + bob * 1.2;
    this.head.rotation.z = Math.sin(this.step) * 0.08 * swing + Math.sin(this.shake * 40) * this.shake * 0.3;
  }

  swingArms() { this.arms.forEach((m, i) => this.reach(i, m.s * 0.42, 0.72, Math.sin(this.step + (i ? 0 : Math.PI)) * 0.3 * clamp(this.speed / 2, 0, 1) + 0.05)); }
  armsUp(t) { this.arms.forEach((m, i) => this.reach(i, m.s * (0.5 + Math.sin(t * 14 + i) * 0.1), 1.95, 0.1)); }
}

export const CAST = {
  one: { skin: '#e8a878', shirt: '#e23d34', stripes: '#ffffff', pants: '#2c4a86', tash: '#2a1c14', hair: '#2a1c14', fat: 1.12 },
  two: { skin: '#d99a6c', shirt: '#2f8fd1', pants: '#4a3a30', hair: '#7a4a22', brow: '#7a4a22', beard: '#7a4a22' },
  soula: { skin: '#f0b890', shirt: '#c0398f', dress: true, hair: '#d9731f', brow: '#8a4512', bun: true, pants: '#c0398f' },
  yiayia: { skin: '#e8b592', shirt: '#26242c', dress: true, scarf: '#26242c', pants: '#26242c', brow: '#ddd' },
  tourist: { skin: '#f59a86', shirt: '#6cc36c', stripes: '#ffe27a', pants: '#d8c59a', camera: true, sunhat: true, brow: '#c98a3a', shoes: '#f4f4f4' },
  waiter: { skin: '#dfa276', shirt: '#f5f5f5', pants: '#22242a', apron: true, tash: '#22181a', hair: '#22181a' },
  glazier: { skin: '#e0a478', shirt: '#f2a53a', pants: '#3f5a78', cap: '#f2a53a' },
};

// Grandpa sits on the sofa for the whole way and holds his iced coffee
export class Grandpa {
  constructor() {
    this.group = new THREE.Group();
    this.lean = new THREE.Group();
    const k = new Kit();
    k.ball('#6b4f3a', [0, 0.16, 0.04], [0.52, 0.32, 0.5]).ball('#f3ead8', [0, 0.48, 0], [0.56, 0.68, 0.46]);
    k.box('#6d3b2a', [-0.17, 0.5, 0.17], [0.16, 0.5, 0.16]).box('#6d3b2a', [0.17, 0.5, 0.17], [0.16, 0.5, 0.16]);
    for (const s of [-1, 1]) k.tube('#6b4f3a', [s * 0.15, 0.14, 0.32], [0.18, 0.5, 0.18], [Math.PI / 2, 0, 0]).tube('#6b4f3a', [s * 0.15, -0.08, 0.56], [0.15, 0.42, 0.15]).ball('#2a1c14', [s * 0.15, -0.3, 0.62], [0.18, 0.14, 0.32]);
    k.tube('#f3ead8', [-0.32, 0.42, 0.14], [0.14, 0.44, 0.14], [0.7, 0, -0.3]).ball('#e6b08c', [-0.36, 0.26, 0.34], 0.16);
    k.tube('#8a5a2e', [-0.38, 0.12, 0.42], [0.05, 0.85, 0.05]);
    this.lean.add(k.mesh());
    const h = new Kit();
    face(h, { skin: '#e6b08c', brow: '#f5f5f5', tash: '#fafafa' });
    h.tube('#5b5348', [0, 0.24, 0], [0.68, 0.13, 0.66]).box('#5b5348', [0, 0.2, 0.3], [0.44, 0.05, 0.26]);
    this.head = h.mesh();
    this.head.position.y = 1.08;
    this.lean.add(this.head);
    const arm = new Kit().tube('#f3ead8', [0.36, 0.56, 0.2], [0.14, 0.42, 0.14], [1.2, 0, 0.35]).ball('#e6b08c', [0.42, 0.62, 0.42], 0.16);
    this.lean.add(arm.mesh());
    // the glass: see-through, with the coffee inside that goes down
    this.glass = new THREE.Group();
    this.glass.position.set(0.42, 0.68, 0.46);
    const tube = new THREE.CylinderGeometry(0.13, 0.1, 0.42, 12);
    const outer = new THREE.Mesh(tube, new THREE.MeshLambertMaterial({ color: '#e8fbff', transparent: true, opacity: 0.35 }));
    outer.position.y = 0.2;
    this.coffee = new THREE.Group();
    this.coffee.add(new Kit().tube('#7a4a26', [0, 0.15, 0], [0.2, 0.3, 0.2]).tube('#f0dcb8', [0, 0.33, 0], [0.225, 0.08, 0.225]).mesh(false));
    this.glass.add(outer, this.coffee, new Kit().tube('#e23d34', [0.03, 0.36, 0], [0.03, 0.5, 0.03], [0, 0, -0.2]).mesh(false));
    this.lean.add(this.glass);
    this.group.add(this.lean);
    this.hop = 0; this.rise = 0; this.tx = 0; this.tz = 0; this.vx = 0; this.vz = 0; this.angry = 0;
  }

  // ax and az are how hard the sofa is pushed, in its own directions
  update(dt, ax, az, level, t) {
    this.vx += (-ax * 0.9 - this.tx * 60 - this.vx * 6) * dt;
    this.vz += (-az * 0.9 - this.tz * 60 - this.vz * 6) * dt;
    this.tx = clamp(this.tx + this.vx * dt, -0.6, 0.6);
    this.tz = clamp(this.tz + this.vz * dt, -0.5, 0.5);
    this.lean.rotation.z = -this.tx; this.lean.rotation.x = this.tz;
    this.hop += (this.rise -= 14 * dt) * dt;
    if (this.hop < 0) { this.hop = 0; this.rise = 0; }
    this.lean.position.y = this.hop;
    this.angry = Math.max(0, this.angry - dt);
    this.head.rotation.y = Math.sin(t * 1.3) * 0.4;
    this.head.rotation.z = this.angry ? Math.sin(t * 30) * 0.12 : 0;
    this.glass.rotation.z = this.tx * 1.4;
    this.coffee.scale.y = Math.max(0.02, level);
  }
  jump(power) { this.rise = Math.max(this.rise, power); this.angry = 1.2; }
}

export function catMesh(color) {
  const k = new Kit();
  k.ball(color, [0, 0.24, 0], [0.24, 0.26, 0.5]).ball(color, [0, 0.4, 0.27], [0.27, 0.25, 0.25]);
  for (const s of [-1, 1]) {
    k.cone(color, [s * 0.08, 0.54, 0.26], [0.1, 0.14, 0.07]).ball('#d9ef5a', [s * 0.06, 0.43, 0.375], [0.07, 0.08, 0.04]).ball('#111', [s * 0.06, 0.43, 0.393], [0.025, 0.07, 0.02]);
    for (const z of [-0.15, 0.15]) k.tube(color, [s * 0.08, 0.08, z], [0.07, 0.18, 0.07]);
  }
  k.ball('#f2a0a0', [0, 0.38, 0.4], 0.04).tube(color, [0, 0.42, -0.3], [0.06, 0.46, 0.06], [-0.5, 0, 0]);
  const m = k.mesh();
  m.scale.setScalar(1.15);
  return m;
}
export { PAINT };
