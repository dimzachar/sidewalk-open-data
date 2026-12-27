// Small helpers to build cartoon shapes: many coloured pieces in one mesh, so a street stays fast.
import * as THREE from '../vendor/three.module.min.js';

const BOX = new THREE.BoxGeometry(1, 1, 1).toNonIndexed();
const BALL = new THREE.SphereGeometry(0.5, 14, 10).toNonIndexed();
const TUBE = new THREE.CylinderGeometry(0.5, 0.5, 1, 14).toNonIndexed();
const CONE = new THREE.ConeGeometry(0.5, 1, 14).toNonIndexed();
const ROOF = new THREE.ConeGeometry(Math.SQRT1_2, 1, 4).toNonIndexed().rotateY(Math.PI / 4);
const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), c = new THREE.Color();

export const PAINT = new THREE.MeshLambertMaterial({ vertexColors: true });

export class Kit {
  constructor() { this.pos = []; this.nor = []; this.col = []; }

  add(geo, color, [x, y, z], [w, h, d], [rx, ry, rz] = [0, 0, 0]) {
    m4.compose(new THREE.Vector3(x, y, z), q.setFromEuler(e.set(rx, ry, rz)), new THREE.Vector3(w, h, d));
    const g = geo.clone().applyMatrix4(m4);
    c.set(color);
    this.pos.push(g.attributes.position.array);
    this.nor.push(g.attributes.normal.array);
    const col = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < col.length; i += 3) { col[i] = c.r; col[i + 1] = c.g; col[i + 2] = c.b; }
    this.col.push(col);
    return this;
  }
  box(color, at, size, turn) { return this.add(BOX, color, at, size, turn); }
  ball(color, at, size, turn) { return this.add(BALL, color, at, typeof size === 'number' ? [size, size, size] : size, turn); }
  tube(color, at, size, turn) { return this.add(TUBE, color, at, size, turn); }
  cone(color, at, size, turn) { return this.add(CONE, color, at, size, turn); }
  roof(color, at, size, turn) { return this.add(ROOF, color, at, size, turn); }

  geometry() {
    const g = new THREE.BufferGeometry();
    for (const [name, list] of [['position', this.pos], ['normal', this.nor], ['color', this.col]]) {
      const all = new Float32Array(list.reduce((n, a) => n + a.length, 0));
      let at = 0;
      for (const a of list) { all.set(a, at); at += a.length; }
      g.setAttribute(name, new THREE.BufferAttribute(all, 3));
    }
    return g;
  }
  mesh(shadow = true) {
    const m = new THREE.Mesh(this.geometry(), PAINT);
    m.castShadow = shadow; m.receiveShadow = true;
    return m;
  }
}

// The same street every time: a seeded random number generator
export function dice(seed) {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  next.pick = (list) => list[Math.floor(next() * list.length)];
  next.between = (lo, hi) => lo + (hi - lo) * next();
  return next;
}

export const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const ease = (rate, dt) => 1 - Math.exp(-rate * dt);
