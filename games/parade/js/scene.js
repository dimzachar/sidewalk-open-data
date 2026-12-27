// Draws the neighbourhood and everybody in it.
import * as THREE from 'three';
import { figures, leader } from './people.js';
import { hash, KINDS } from './world.js';

export const TEAM = ['#ffd23c', '#ff5a4d', '#35c9e8', '#9be04a', '#ff8ad0', '#b98cff', '#ff9d3c', '#f4f4f4'];
// the colours of the map on the site, for the same classes
export const CLASS = ['#a3143a', '#d1157f', '#e8922c', '#2f5fd8', '#5fa862', '#a7a9a4'];
const HOUSE = ['#ece0c8', '#e6d3b4', '#efe9dc', '#e2c6ae', '#e4dac4', '#ead9ae', '#dcdfd6', '#e5c4ae'], EACH = 260, SIZE = 1.15;

const ringOf = (flat) => { const out = []; for (let i = 0; i < flat.length; i += 2) out.push(new THREE.Vector2(flat[i] / 10, flat[i + 1] / 10)); return out; };
function sheet(polys, y, lip = 0) {
  const pos = [], nor = [];
  for (const rings of polys) {
    const [outer, ...holes] = rings.map(ringOf);
    if (outer.length < 3) continue;
    const all = [outer, ...holes].flat();
    for (const t of THREE.ShapeUtils.triangulateShape(outer, holes)) {
      const [a, b, c] = t.map((i) => all[i]), up = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x) < 0;
      for (const p of up ? [a, b, c] : [a, c, b]) { pos.push(p.x, y, p.y); nor.push(0, 1, 0); }
    }
    if (lip) for (const r of [outer, ...holes]) r.forEach((p, i) => {
      const q = r[(i + 1) % r.length], l = Math.hypot(q.x - p.x, q.y - p.y) || 1, n = [(q.y - p.y) / l, 0, -(q.x - p.x) / l];
      pos.push(p.x, y, p.y, q.x, y, q.y, q.x, y - lip, q.y, p.x, y, p.y, q.x, y - lip, q.y, p.x, y - lip, p.y);
      for (let k = 0; k < 6; k++) nor.push(...n);
    });
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  return g;
}
function roofs(lots) {
  const pos = [], nor = [], col = [], c = new THREE.Color(), put = (p, n, k) => { pos.push(...p); nor.push(...n); col.push(k.r, k.g, k.b); };
  for (const [tall, paint, flat] of lots) {
    const r = ringOf(flat), h = tall / 10, wall = new THREE.Color(HOUSE[paint]), roof = c.clone().set(paint % 4 === 3 ? '#bd7a5c' : HOUSE[paint]).multiplyScalar(paint % 4 === 3 ? 1 : 0.94), dark = wall.clone().multiplyScalar(0.78);
    const tri = THREE.ShapeUtils.triangulateShape(r, []);
    for (const t of tri) {
      const [a, b, d] = t.map((i) => r[i]), up = (b.x - a.x) * (d.y - a.y) - (b.y - a.y) * (d.x - a.x) < 0;
      for (const p of up ? [a, b, d] : [a, d, b]) put([p.x, h - 0.25, p.y], [0, 1, 0], roof);
    }
    const turn = THREE.ShapeUtils.area(r) > 0 ? 1 : -1;
    r.forEach((p, i) => {
      const q = r[(i + 1) % r.length], l = Math.hypot(q.x - p.x, q.y - p.y);
      if (l < 0.05) return;
      const n = [((q.y - p.y) / l) * turn, 0, (-(q.x - p.x) / l) * turn], quad = (a, b, y1, y0, k) => {
        const v = [[a.x, y1, a.y], [b.x, y1, b.y], [b.x, y0, b.y], [a.x, y0, a.y]];
        for (const j of [0, 1, 2, 0, 2, 3]) put(v[j], n, k);
      };
      quad(p, q, h, 0, wall);
      // doors and windows, painted just in front of the wall
      const count = Math.floor(l / 2.6);
      for (let w = 0; w < count; w++) {
        const m = (w + 0.5) / count, half = 0.55 / l, at = (t) => ({ x: p.x + (q.x - p.x) * t + n[0] * 0.03, y: p.y + (q.y - p.y) * t + n[2] * 0.03 });
        quad(at(m - half), at(m + half), h - 0.35, w % 3 ? 0.45 : 0, c.clone().set(w % 3 ? '#5b8fa8' : ['#2f6e8f', '#8a4b2c', '#3f7a55'][paint % 3]));
      }
      // the low wall round the roof
      const inn = (v) => ({ x: v.x - n[0] * 0.22, y: v.y - n[2] * 0.22 }), a = inn(p), b = inn(q), v = [[p.x, h, p.y], [q.x, h, q.y], [b.x, h, b.y], [a.x, h, a.y]];
      for (const j of [0, 1, 2, 0, 2, 3]) put(v[j], [0, 1, 0], wall);
      quad(b, a, h, h - 0.25, dark);
    });
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  return g;
}
const paint = (colour, more) => new THREE.MeshLambertMaterial({ color: colour, side: THREE.DoubleSide, ...more });
const dummy = new THREE.Object3D(), tint = new THREE.Color();

export class Stage {
  constructor(canvas) {
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }));
    r.shadowMap.enabled = true;
    this.ratio = Math.min(1.75, devicePixelRatio || 1);
    r.setPixelRatio(this.ratio);
    this.camera = new THREE.PerspectiveCamera(36, 1, 1, 400);
    this.look = new THREE.Vector3(); this.far = 1; this.slow = 0;
    this.crowd = figures(); this.head = leader();
    this.material = new THREE.MeshLambertMaterial({ vertexColors: true });
    this.resize();
    addEventListener('resize', () => this.resize());
  }
  resize() {
    const w = innerWidth, h = innerHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    this.tall = h > w;
  }
  light(scene, reach = 48) {
    scene.add(new THREE.HemisphereLight('#fff8ea', '#a08c78', 1.75));
    const sun = new THREE.DirectionalLight('#fff0d2', 1.9);
    sun.castShadow = true; sun.shadow.mapSize.set(1536, 1536); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.05;
    Object.assign(sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 1, far: 140 });
    scene.add(sun, sun.target);
    return sun;
  }
  people(scene, each = EACH) {
    const make = (g, n) => { const m = new THREE.InstancedMesh(g, this.material, n); m.castShadow = true; m.frustumCulled = false; m.count = 0; scene.add(m); return m; };
    const crowd = this.crowd.map((g) => make(g, each)), heads = make(this.head, 12);
    const rings = new THREE.InstancedMesh(new THREE.RingGeometry(0.42, 0.62, 18).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.95 }), each * 4);
    rings.frustumCulled = false; rings.count = 0; scene.add(rings);
    return { crowd, heads, rings, clear() { for (const m of [...crowd, heads, rings]) m.count = 0; }, done() { for (const m of [...crowd, heads, rings]) { m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true; } } };
  }
  put(mesh, x, y, z, turn, lean = 0, size = 1, colour) {
    if (mesh.count >= mesh.instanceMatrix.count) return;
    dummy.position.set(x, y, z); dummy.rotation.set(0, turn, lean); dummy.scale.setScalar(size); dummy.updateMatrix();
    mesh.setMatrixAt(mesh.count, dummy.matrix);
    if (colour) mesh.setColorAt(mesh.count, tint.set(colour));
    mesh.count++;
  }
  load(world) {
    this.scene?.traverse((o) => { o.geometry && !this.crowd.includes(o.geometry) && o.geometry !== this.head && o.geometry.dispose(); o.material?.map?.dispose(); });
    const s = (this.scene = new THREE.Scene()), { map } = world;
    this.world = world;
    s.background = new THREE.Color('#e9d9b6');
    s.fog = new THREE.Fog('#e9d9b6', 110, 220);
    this.sun = this.light(s);
    const add = (g, m, cast) => { const o = new THREE.Mesh(g, m); o.receiveShadow = true; o.castShadow = !!cast; s.add(o); return o; };
    add(new THREE.PlaneGeometry(900, 900).rotateX(-Math.PI / 2).translate(0, -0.05, 0), paint('#e3cfa6'));
    add(sheet(map.road, 0), paint('#6a6d78'));
    add(sheet(map.corners, 0.1, 0.1), paint('#d9d2c2'));
    for (const c of [1, 2, 3, 4, 5]) add(sheet(map.walks[c] ?? [], 0.13, 0.13), paint(CLASS[c]));
    add(roofs(map.lots), new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), true);
    this.furnish(s, map);
    this.names(s, world);
    this.actors = this.people(s);
    const arrow = new THREE.Shape([[0, 0.9], [0.9, -0.3], [0.5, -0.6], [0, 0.1], [-0.5, -0.6], [-0.9, -0.3]].map(([x, y]) => new THREE.Vector2(x, y)));
    this.arrows = new THREE.InstancedMesh(new THREE.ShapeGeometry(arrow).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: '#ffffff', side: THREE.DoubleSide }), 4);
    this.arrows.frustumCulled = false; s.add(this.arrows);
  }
  // what stands on the roofs and along the wide sidewalks. All of it is invented
  furnish(s, map) {
    const many = (g, colour, list, cast = true) => {
      const m = new THREE.InstancedMesh(g, paint(colour), Math.max(1, list.length));
      m.count = 0; m.castShadow = cast; m.receiveShadow = true;
      for (const [x, y, z, turn = 0, size = 1] of list) this.put(m, x, y, z, turn, 0, size);
      m.computeBoundingSphere(); s.add(m);
    };
    const tanks = [], panels = [], sheets = [], pots = [];
    map.lots.forEach(([tall, , flat], i) => {
      const r = ringOf(flat), area = Math.abs(THREE.ShapeUtils.area(r));
      if (area < 60) return;
      const x = r.reduce((a, p) => a + p.x, 0) / r.length, z = r.reduce((a, p) => a + p.y, 0) / r.length, y = tall / 10 - 0.25, h = hash(i, 3);
      if (h < 0.42) { tanks.push([x, y + 1.1, z, h * 9]); panels.push([x, y + 0.6, z + 0.6, 0]); } else if (h < 0.66) sheets.push([x, y + 0.7, z, h * 40]);
      for (let k = 0; k < 3; k++) { const v = r[k % r.length]; pots.push([v.x + (x - v.x) * 0.2, y + 0.35, v.y + (z - v.y) * 0.2]); }
    });
    many(new THREE.CylinderGeometry(0.4, 0.4, 1.7, 10).rotateZ(Math.PI / 2), '#f4f6f5', tanks);
    many(new THREE.BoxGeometry(1.7, 0.08, 1.4).rotateX(0.65), '#27446b', panels);
    many(new THREE.BoxGeometry(2.6, 1.1, 0.05), '#ff8f7a', sheets);
    many(new THREE.IcosahedronGeometry(0.42, 0), '#6d9a55', pots);
    const trunks = [], tops = [], fruit = [], cars = [[], [], []], cabins = [];
    for (const e of this.world.edges) for (const side of [0, 1]) {
      const c = e.cls[side], sign = side ? 1 : -1;
      if (c === 3 || c === 4) for (let d = 14; d < e.len - 12; d += 13) {
        const p = this.world.point(e, d, sign * (c === 4 ? e.road / 2 - 0.5 : e.road / 2 + 0.35)), size = 0.85 + hash(e.i, d) * 0.4;
        trunks.push([p.x, 0.8, p.z]); tops.push([p.x, 2.1, p.z, d, size]);
        for (let k = 0; k < 4; k++) fruit.push([p.x + Math.cos(k * 1.7 + d) * 0.85 * size, 2.1 + Math.sin(k * 2.3) * 0.4 + 0.3, p.z + Math.sin(k * 1.7 + d) * 0.85 * size]);
      }
      else if (c < 4 && e.road >= 5 && c) for (let d = 13; d < e.len - 13; d += 5.6) {
        const h = hash(e.i, d, side);
        if (h > 0.42) continue;
        const p = this.world.point(e, d, sign * (e.road / 2 - 1.05)), turn = Math.atan2(p.dx, p.dz);
        cars[Math.floor(h * 7.1) % 3].push([p.x, 0.5, p.z, turn]); cabins.push([p.x, 1.05, p.z, turn]);
      }
    }
    many(new THREE.CylinderGeometry(0.12, 0.17, 1.6, 6), '#7a5232', trunks);
    many(new THREE.IcosahedronGeometry(1.05, 1), '#3f8f4a', tops);
    many(new THREE.IcosahedronGeometry(0.15, 0), '#ff9426', fruit, false);
    cars.forEach((l, i) => many(new THREE.BoxGeometry(1.65, 0.6, 3.8), ['#e9ecee', '#c9403a', '#3c6e8f'][i], l));
    many(new THREE.BoxGeometry(1.45, 0.55, 2), '#26303a', cabins);
  }
  names(s, world) {
    const made = new Map();
    for (const e of world.edges) {
      if (!e.name || e.len < 34) continue;
      let m = made.get(e.name);
      if (!m) {
        const c = document.createElement('canvas'), x = c.getContext('2d'), font = '800 52px "Fira Sans Extra Condensed","Arial Narrow",Arial,sans-serif';
        x.font = font; c.width = Math.min(1024, x.measureText(e.name).width + 20); c.height = 64;
        x.font = font; x.fillStyle = '#ffffff'; x.textBaseline = 'middle'; x.fillText(e.name, 10, 34, 1004);
        const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
        made.set(e.name, (m = { w: c.width / 64, mat: new THREE.MeshBasicMaterial({ map: t, transparent: true, opacity: 0.85, depthWrite: false }) }));
      }
      const p = world.point(e, e.len / 2, 0), high = Math.min(2.6, (e.len - 14) / m.w, e.road * 0.6), o = new THREE.Mesh(new THREE.PlaneGeometry(m.w * high, high).rotateX(-Math.PI / 2), m.mat);
      let a = Math.atan2(-p.dz, p.dx);
      if (a > Math.PI / 2) a -= Math.PI; else if (a <= -Math.PI / 2) a += Math.PI;
      o.position.set(p.x, 0.16, p.z); o.rotation.y = a; o.renderOrder = 1; s.add(o);
    }
  }
  draw(round, dt, clock) {
    const a = this.actors, me = round.me, beat = clock * 7.6;
    a.clear();
    const near = (p, r = 75) => Math.abs(p.x - me.x) < r && Math.abs(p.z - me.z) < r;
    round.lines().forEach(({ line, mine }, n) => {
      const colour = TEAM[line.colour] ?? TEAM[7];
      if (near(line)) {
        this.put(a.heads, line.x, 0.13 + Math.abs(Math.sin(beat)) * 0.2, line.z, Math.atan2(line.fx, line.fz), Math.sin(beat) * 0.1, 1.25, colour);
        this.put(a.rings, line.x, 0.2, line.z, 0, 0, mine ? 2 : 1.6, colour);
      }
      line.places().forEach((p, i) => {
        if (!near(p)) return;
        const hop = Math.abs(Math.sin(beat - i * 0.7)), wheels = line.kinds[i] === 2;
        this.put(a.crowd[line.kinds[i]], p.x, 0.13 + (wheels ? 0 : hop * 0.22), p.z, Math.atan2(p.fx, p.fz), wheels ? 0 : Math.sin(beat - i * 0.7) * 0.13, SIZE);
        this.put(a.rings, p.x, 0.19, p.z, 0, 0, 1, colour);
      });
    });
    for (const s of this.world.slots) {
      if (!near(s, 60) || round.taken.has(s.i)) continue;
      const k = this.world.waiting(s, round.time, round.number);
      if (k >= 0) this.put(a.crowd[k], s.x, 0.13, s.z, hash(s.i) * 1.6 - 0.8, Math.sin(clock * 3 + s.i) * 0.05, SIZE);
    }
    for (const d of round.stranded()) if (near(d)) {
      const t = clock * 13 + d.x, wheels = d.k === 2;
      this.put(a.crowd[d.k], d.x, 0.1 + (wheels ? 0 : Math.abs(Math.sin(t)) * 0.45), d.z, wheels ? Math.sin(clock * 5 + d.x) * 0.9 : Math.sin(t * 0.3) * 0.8, 0, SIZE);
      this.put(a.rings, d.x, 0.19, d.z, 0, 0, 1.5 + Math.sin(clock * 9) * 0.25, '#ff2d2d');
    }
    a.done();
    // the way the line takes at the next corner
    this.arrows.count = 0;
    if (!round.over && me.left < 60) {
      const o = me.next ?? me.pick(), f = o && this.world.edges[o.e], side = me.next?.side ?? (o && me.sideAfter(o));
      if (f) for (let i = 0; i < 3; i++) {
        const d = Math.min(f.len * 0.7, f.road / 2 + 6 + i * 2.2), p = this.world.point(f, o.dir > 0 ? d : f.len - d, this.world.off(f, side));
        this.put(this.arrows, p.x, 0.24, p.z, Math.atan2(p.dx * o.dir, p.dz * o.dir), 0, 1 + 0.2 * Math.sin(clock * 8 - i));
      }
    }
    this.arrows.instanceMatrix.needsUpdate = true;
    const k = Math.min(1, dt * 3.5), want = 1 + Math.min(0.35, me.kinds.length * 0.007);
    this.far += (want - this.far) * Math.min(1, dt);
    const ahead = 5, tx = me.x + me.fx * ahead, tz = me.z + me.fz * ahead;
    if (Math.hypot(this.look.x - tx, this.look.z - tz) > 60) this.look.set(tx, 0, tz);
    this.look.x += (tx - this.look.x) * k; this.look.z += (tz - this.look.z) * k;
    this.aim();
    this.renderer.render(this.scene, this.camera);
    this.pace(dt);
  }
  aim() {
    const f = this.far * (this.tall ? 1.5 : 1.06);
    this.camera.position.set(this.look.x, 37 * f, this.look.z + 20 * f);
    this.camera.lookAt(this.look.x, 0, this.look.z + (this.tall ? 2 : 1));
    this.sun.position.set(this.look.x - 26, 60, this.look.z + 20); this.sun.target.position.copy(this.look);
  }
  // a slow phone gets a coarser picture, then no shadows
  pace(dt) {
    this.slow = dt > 0.034 ? this.slow + dt : Math.max(0, this.slow - dt * 0.5);
    if (this.slow < 2.5 || this.still) return;
    this.slow = 0;
    if (this.ratio > 1) this.renderer.setPixelRatio((this.ratio = Math.max(1, this.ratio - 0.4)));
    else if (this.sun.castShadow) this.sun.castShadow = false;
    this.resize();
  }
  screen(x, y, z) {
    const v = new THREE.Vector3(x, y, z).project(this.camera);
    return { x: ((v.x + 1) / 2) * innerWidth, y: ((1 - v.y) / 2) * innerHeight, seen: Math.abs(v.x) < 1 && Math.abs(v.y) < 1 };
  }
  // the whole line on a picture, as a canvas
  portrait(kinds, colour, lost, w = 1080, h = 700) {
    const s = new THREE.Scene(), sun = this.light(s, 22), cam = new THREE.PerspectiveCamera(26, w / h, 1, 200);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(400, 400).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0.28 }));
    floor.receiveShadow = true; s.add(floor);
    const a = this.people(s, 100), n = kinds.length, wide = Math.max(4, Math.min(11, Math.ceil(Math.sqrt(n * 1.9)))), rows = Math.max(1, Math.ceil(n / wide));
    this.put(a.heads, 0, 0, 1.9, 0, 0.05, 1.35, TEAM[colour]);
    kinds.forEach((k, i) => {
      const row = Math.floor(i / wide), here = Math.min(wide, n - row * wide), x = ((i % wide) - (here - 1) / 2) * 1.3 + (row % 2 ? 0.3 : -0.1);
      this.put(a.crowd[k], x, k === 2 ? 0 : hash(i, 5) * 0.22, -row * 1.6 - (i % 2) * 0.3, hash(i) * 0.6 - 0.3, k === 2 ? 0 : hash(i, 2) * 0.24 - 0.12);
      this.put(a.rings, x, 0.03, -row * 1.6 - (i % 2) * 0.3, 0, 0, 1, '#c4261d');
    });
    a.done();
    const deep = rows * 1.6, dist = Math.max(13, (wide * 1.3 + 2) / 0.66, deep * 1.7);
    cam.position.set(0, dist * 0.5, dist * 0.92 - deep / 2); cam.lookAt(0, 0.7, -deep / 2 + 1.2);
    sun.position.set(-14, 30, 18);
    const r = this.renderer;
    r.setPixelRatio(1); r.setSize(w, h, false); r.setClearColor(0, 0); r.render(s, cam);
    const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').drawImage(r.domElement, 0, 0);
    r.setPixelRatio(this.ratio); this.resize();
    return c;
  }
}
export { KINDS };
