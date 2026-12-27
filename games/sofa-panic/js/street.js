// The street: ground, houses, signs and walls, from the baked Athens data.
import * as THREE from '../vendor/three.module.min.js';
import * as C from '../vendor/cannon-es.js';
import { Kit, dice, ease } from './build.js';

const WALLS = ['#f2c879', '#efa98a', '#f7e3bd', '#d98c6a', '#bcd4d6', '#f4d9c6', '#e7b75f', '#dfe3d3', '#e58f7b', '#f6efe0'];
const SHUTTERS = ['#2f7d78', '#3b6ea5', '#7a4a33', '#456b43', '#a4433a'];
const STRIPES = [['#d8433b', '#fff6e8'], ['#2b7a9b', '#fff6e8'], ['#e39a2d', '#fff6e8'], ['#3f8a56', '#fff6e8']];
const SHOPS = ['ΚΑΦΕΝΕΙΟ Η ΥΠΟΜΟΝΗ', 'ΨΙΛΙΚΑ Ο ΤΑΚΗΣ', 'ΚΟΜΜΩΤΗΡΙΟ ΡΙΖΑ', 'ΥΑΛΙΚΑ ΤΟ ΕΥΘΡΑΥΣΤΟΝ', 'ΦΟΥΡΝΟΣ ΤΟ ΚΑΡΒΟΥΝΟ', 'ΓΥΡΟΣ ΤΟΥ ΚΟΣΜΟΥ',
  'ΑΝΘΗ ΚΑΙ ΠΑΘΗ', 'ΟΠΤΙΚΑ Ο ΜΥΩΨ', 'ΚΛΕΙΔΙΑ ΤΑ ΞΕΧΑΣΑ', 'ΕΠΙΠΛΑ ΔΕΝ ΧΩΡΑΕΙ', 'ΤΑΒΕΡΝΑ Η ΔΙΑΙΤΑ', 'ΠΑΛΙΑ ΚΑΙ ΣΚΟΝΗ'];
const SIGNS = [['#b3372f', '#fff3d6'], ['#205c73', '#fff3d6'], ['#f0c044', '#3b2413'], ['#2f5d3a', '#fff3d6']];

let shopSheet;
function shopMaterial() {
  if (shopSheet) return shopSheet;
  const cv = document.createElement('canvas');
  cv.width = 1024; cv.height = 1536;
  const g = cv.getContext('2d');
  SHOPS.forEach((name, i) => {
    const [back, front] = SIGNS[i % SIGNS.length];
    g.fillStyle = back; g.fillRect(0, i * 128, 1024, 128);
    g.strokeStyle = front; g.lineWidth = 6; g.strokeRect(12, i * 128 + 12, 1000, 104);
    g.fillStyle = front; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = `800 ${Math.min(76, 1500 / name.length)}px "Arial Narrow", Arial, sans-serif`;
    g.fillText(name, 512, i * 128 + 68);
  });
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return (shopSheet = new THREE.MeshLambertMaterial({ map: t }));
}

function plate(name) {
  const cv = document.createElement('canvas');
  cv.width = 512; cv.height = 128;
  const g = cv.getContext('2d');
  g.fillStyle = '#17489c'; g.fillRect(0, 0, 512, 128);
  g.strokeStyle = '#fff'; g.lineWidth = 6; g.strokeRect(9, 9, 494, 110);
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
  const words = 'ΟΔΟΣ ' + name.toLocaleUpperCase('el');
  g.font = `700 ${Math.min(60, 800 / words.length)}px Arial, sans-serif`;
  g.fillText(words, 256, 68);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.Mesh(new THREE.PlaneGeometry(1.9, 0.48), new THREE.MeshLambertMaterial({ map: t }));
}

function flat(polys, color, y, texture) {
  const shapes = polys.map(([outer, ...holes]) => {
    const s = new THREE.Shape(outer.map(([x, z]) => new THREE.Vector2(x, -z)));
    s.holes = holes.map((h) => new THREE.Path(h.map(([x, z]) => new THREE.Vector2(x, -z))));
    return s;
  });
  const m = new THREE.Mesh(new THREE.ShapeGeometry(shapes).rotateX(-Math.PI / 2),
    new THREE.MeshLambertMaterial({ color, map: texture || null }));
  m.position.y = y; m.receiveShadow = true;
  return m;
}

// A square of paving or worn asphalt, drawn once and repeated; the shape's own metres are its texture places
function ground(kind) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const g = cv.getContext('2d'), r = dice(kind.length * 77);
  g.fillStyle = '#fff'; g.fillRect(0, 0, 256, 256);
  if (kind === 'asphalt') {
    for (let i = 0; i < 1500; i++) { g.fillStyle = r() < 0.5 ? 'rgba(0,0,0,.10)' : 'rgba(255,255,255,.35)'; g.fillRect(r() * 256, r() * 256, 2, 2); }
    g.fillStyle = 'rgba(0,0,0,.10)'; g.fillRect(40, 60, 90, 60);
  } else {
    const n = kind === 'slabs' ? 4 : 5;
    for (let row = 0; row < n; row++) for (let i = -1; i < n; i++) {
      const s = 256 / n;
      g.fillStyle = `rgba(60,40,20,${(r() * 0.14).toFixed(3)})`;
      g.fillRect(i * s + (row % 2) * s / 2 + 2, row * s + 2, s - 4, s - 4);
      g.strokeStyle = 'rgba(70,50,35,.30)'; g.lineWidth = 3;
      g.strokeRect(i * s + (row % 2) * s / 2, row * s, s, s);
    }
  }
  const t = new THREE.CanvasTexture(cv);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  t.repeat.setScalar(kind === 'asphalt' ? 0.2 : kind === 'slabs' ? 0.55 : 0.4);
  return t;
}

function house(lot, r, signs) {
  const [ax, az, bx, bz, nx, nz, depth, closed] = lot;
  const w = Math.hypot(bx - ax, bz - az);
  const floors = depth < 3 ? 1 + Math.round(r()) : r.pick([1, 2, 2, 2, 3]);
  const ground = 3.1, floor = 2.7, h = ground + (floors - 1) * floor;
  const wall = r.pick(WALLS), trim = '#fff4df', shutter = r.pick(SHUTTERS);
  const k = new Kit();
  // local x runs along the front, z points at the street, the front is z = 0
  k.box(wall, [0, h / 2, -depth / 2], [w, h, depth]);
  k.box('#9c7a62', [0, 0.25, -0.02], [w, 0.5, 0.12]);
  k.box(trim, [0, h + 0.08, -depth / 2 + 0.12], [w + 0.12, 0.28, depth + 0.25]);
  if (floors > 1) k.box(trim, [0, ground - 0.05, 0.02], [w, 0.14, 0.1]);
  if (r() < 0.55 && depth > 3) k.roof('#c4603f', [0, h + 0.95, -depth / 2], [w, 1.6, depth]);
  else if (depth > 3) {
    k.box('#d9cbb5', [0, h + 0.24, -depth / 2], [w - 0.3, 0.1, depth - 0.3]);
    k.tube('#f3f3ee', [w * 0.2, h + 0.75, -depth * 0.6], [0.55, 1.5, 0.55], [0, 0, Math.PI / 2]).box('#26384f', [w * 0.2, h + 0.55, -depth * 0.6 + 0.6], [1.5, 0.08, 1.1], [0.6, 0, 0]);
    k.tube('#8a8a8a', [-w * 0.3, h + 1.1, -depth * 0.4], [0.05, 1.8, 0.05]).box('#8a8a8a', [-w * 0.3, h + 1.8, -depth * 0.4], [0.9, 0.04, 0.04]);
  }
  const bays = Math.max(1, Math.floor(w / 2.3)), step = w / bays;
  const shop = !closed && w > 5 && r() < 0.6;
  if (w > 1.6) {
    for (let f = 0; f < floors; f++) for (let i = 0; i < bays; i++) {
      const x = -w / 2 + step * (i + 0.5), y = f ? ground + (f - 1) * floor : 0;
      if (!f) {
        if (shop) { k.box('#39454d', [x, 1.25, 0.02], [step - 0.35, 2.1, 0.08]).box('#93c3cf', [x, 1.35, 0.05], [step - 0.6, 1.7, 0.06]); continue; }
        if (i === Math.floor(bays / 2)) { k.box(trim, [x, 1.2, 0.02], [1.35, 2.5, 0.1]).box(shutter, [x, 1.12, 0.06], [1.05, 2.24, 0.08]).ball('#e8c34a', [x + 0.35, 1.1, 0.12], 0.09); continue; }
      }
      const wy = y + 1.45, open = r() < 0.6;
      k.box(trim, [x, wy, 0.02], [1.12, 1.62, 0.08]).box(open ? '#31485a' : shutter, [x, wy, 0.05], [0.9, 1.4, 0.06]);
      if (open) k.box(shutter, [x - 0.72, wy, 0.07], [0.46, 1.44, 0.06]).box(shutter, [x + 0.72, wy, 0.07], [0.46, 1.44, 0.06]);
      if (f && r() < 0.45) { // a balcony with flower pots
        k.box('#efe6d4', [x, y + 0.42, 0.34], [1.7, 0.1, 0.68]);
        k.box('#3c3c42', [x, y + 1.12, 0.66], [1.7, 0.05, 0.05]);
        for (let b = -3; b <= 3; b++) k.box('#3c3c42', [x + b * 0.27, y + 0.8, 0.66], [0.03, 0.64, 0.03]);
        if (r() < 0.7) k.box('#b5563a', [x + 0.5, y + 0.6, 0.45], [0.4, 0.26, 0.24]).ball('#4f8a3d', [x + 0.5, y + 0.86, 0.45], [0.5, 0.42, 0.36]).ball('#e2436b', [x + 0.4, y + 0.98, 0.52], 0.15).ball('#e2436b', [x + 0.62, y + 0.92, 0.54], 0.13);
      }
    }
  }
  if (shop) {
    const [a, b] = r.pick(STRIPES), n = Math.round((w - 0.4) / 0.5), s = (w - 0.4) / n;
    for (let i = 0; i < n; i++) k.box(i % 2 ? a : b, [-w / 2 + 0.2 + s * (i + 0.5), 2.62, 0.42], [s, 0.05, 0.98], [0.38, 0, 0]);
  }
  const group = new THREE.Group();
  group.add(k.mesh());
  if (shop) {
    const i = signs.next++ % SHOPS.length, sw = Math.min(w - 0.6, 4.6);
    const g = new THREE.PlaneGeometry(sw, sw / 8 + 0.06), uv = g.attributes.uv;
    for (let v = 0; v < 4; v++) uv.setY(v, 1 - (i + 1 - uv.getY(v)) / SHOPS.length);
    const m = new THREE.Mesh(g, shopMaterial());
    m.position.set(0, 3.2, 0.12);
    group.add(m);
  }
  group.position.set((ax + bx) / 2, 0, (az + bz) / 2);
  group.rotation.y = Math.atan2(-nx, -nz);
  return { group, h: h + 1.2, w, depth, nx, nz, x: group.position.x, z: group.position.z, tall: 1, closed };
}

export class Street {
  constructor(level, scene, world, material, seed) {
    this.level = level;
    const r = dice(seed), root = (this.root = new THREE.Group());
    scene.add(root);
    root.add(flat(level.blocks, '#c98a63', 0.35));
    root.add(flat(level.free, '#f3e6cf', 0, ground('slabs')));
    root.add(flat(level.paved, '#f4d2a4', 0.006, ground('stones')));
    root.add(flat(level.road, '#a5a3a6', 0.012, ground('asphalt')));
    const kerb = new Kit();
    for (const poly of level.road) for (const ring of poly) ring.forEach(([ax, az], i) => {
      const [bx, bz] = ring[(i + 1) % ring.length], size = Math.hypot(bx - ax, bz - az);
      if (size > 0.4) kerb.box('#fff8ea', [(ax + bx) / 2, 0.02, (az + bz) / 2], [size, 0.05, 0.13], [0, -Math.atan2(bz - az, bx - ax), 0]);
    });
    if (kerb.pos.length) root.add(kerb.mesh(false));

    this.walls = level.walls;
    for (const [ax, az, bx, bz, nx, nz] of level.walls) {
      const size = Math.hypot(bx - ax, bz - az);
      const b = new C.Body({ mass: 0, material, collisionFilterGroup: 1 });
      b.addShape(new C.Box(new C.Vec3(size / 2, 5, 0.5)));
      b.position.set((ax + bx) / 2 + nx * 0.5, 4, (az + bz) / 2 + nz * 0.5);
      b.quaternion.setFromEuler(0, -Math.atan2(bz - az, bx - ax), 0);
      b.kind = 'wall';
      world.addBody(b);
    }
    const signs = { next: seed };
    this.houses = level.lots.map((lot) => house(lot, r, signs));
    for (const h of this.houses) root.add(h.group);
    const fence = new Kit();
    for (const h of this.houses) if (h.closed && h.w > 1) { // road works close every side street
      const n = Math.max(1, Math.round(h.w / 1.6)), tx = h.nz, tz = -h.nx, turn = Math.atan2(-h.nx, -h.nz);
      for (let i = 0; i < n; i++) {
        const o = (i + 0.5 - n / 2) * (h.w / n), x = h.x + tx * o - h.nx * 0.5, z = h.z + tz * o - h.nz * 0.5;
        for (let s = 0; s < 6; s++) {
          const a = (s - 2.5) * 0.23;
          fence.box(s % 2 ? '#fff' : '#e0412f', [x + tx * a, 0.95, z + tz * a], [0.23, 0.26, 0.06], [0, turn, 0]);
        }
        fence.box('#f0b429', [x, 0.45, z], [0.1, 0.9, 0.1], [0, turn, 0]).ball('#ffb52e', [x, 1.2, z], 0.2);
      }
    }
    if (fence.pos.length) root.add(fence.mesh());

    // the way, measured in metres from the start
    this.way = level.route.map(([x, z]) => ({ x, z, s: 0 }));
    this.way.forEach((p, i) => { if (i) p.s = this.way[i - 1].s + Math.hypot(p.x - this.way[i - 1].x, p.z - this.way[i - 1].z); });
    this.length = this.way.at(-1).s;
    let named = '';
    for (let s = 3; s < this.length; s += 6) {
      const st = this.streetAt(s);
      if (!st.name || st.name === named) continue;
      const p = this.at(s), right = this.gap(p, 1), left = this.gap(p, -1), side = right.d < left.d ? 1 : -1, g = side > 0 ? right : left;
      if (g.d > 5) continue;
      named = st.name;
      const m = plate(st.name);
      m.position.set(p.x - p.tz * side * (g.d - 0.14), 2.45, p.z + p.tx * side * (g.d - 0.14));
      m.rotation.y = Math.atan2(-g.wall[4], -g.wall[5]);
      root.add(m);
    }
  }

  // The point s metres along the way, with the direction of walking (tx, tz)
  at(s) {
    s = Math.max(0, Math.min(this.length, s));
    let i = 1;
    while (i < this.way.length - 1 && this.way[i].s < s) i++;
    const a = this.way[i - 1], b = this.way[i], t = (s - a.s) / (b.s - a.s || 1);
    const l = b.s - a.s || 1;
    return { s, x: a.x + (b.x - a.x) * t, z: a.z + (b.z - a.z) * t, tx: (b.x - a.x) / l, tz: (b.z - a.z) / l };
  }

  // How far along the way somebody is, near where they were
  along(x, z, was) {
    let best = was, far = 1e9;
    for (let s = Math.max(0, was - 12); s <= Math.min(this.length, was + 12); s += 0.5) {
      const p = this.at(s), d = (p.x - x) ** 2 + (p.z - z) ** 2;
      if (d < far) { far = d; best = s; }
    }
    return best;
  }

  streetAt(s) { return this.level.streets.find((p) => p.to >= s) || this.level.streets.at(-1); }

  // Distance from a point of the way to the wall on its right (1) or left (-1)
  gap(p, side) {
    const dx = -p.tz * side, dz = p.tx * side;
    let d = 40, wall = null;
    for (const w of this.walls) {
      const ex = w[2] - w[0], ez = w[3] - w[1], det = dx * ez - dz * ex;
      if (Math.abs(det) < 1e-6) continue;
      const qx = w[0] - p.x, qz = w[1] - p.z, t = (qx * ez - qz * ex) / det, u = (qx * dz - qz * dx) / det;
      if (t > 0 && t < d && u >= 0 && u <= 1) { d = t; wall = w; }
    }
    return { d, wall };
  }

  // How far a point is from the nearest wall
  clear(x, z) {
    let d = 9;
    for (const w of this.walls) {
      const ex = w[2] - w[0], ez = w[3] - w[1], t = Math.max(0, Math.min(1, ((x - w[0]) * ex + (z - w[1]) * ez) / (ex * ex + ez * ez)));
      d = Math.min(d, Math.hypot(x - w[0] - ex * t, z - w[1] - ez * t));
    }
    return d;
  }

  // Houses that stand between the camera and the sofa duck out of the way
  duck(camera, targets, dt) {
    for (const h of this.houses) {
      let hide = false;
      for (const t of targets) {
        for (let i = 0; i <= 14 && !hide; i++) {
          const f = i / 14 * 0.97, x = camera.x + (t.x - camera.x) * f - h.x, z = camera.z + (t.z - camera.z) * f - h.z;
          const y = camera.y + (1 - camera.y) * f;
          const deep = x * h.nx + z * h.nz, side = Math.abs(x * h.nz - z * h.nx);
          if (y < h.h + 0.4 && deep > -1.1 && deep < h.depth + 0.6 && side < h.w / 2 + 0.7) hide = true;
        }
        if (hide) break;
      }
      h.tall += ((hide ? 0.09 : 1) - h.tall) * ease(hide ? 12 : 5, dt);
      h.group.scale.y = h.tall;
    }
  }
}
