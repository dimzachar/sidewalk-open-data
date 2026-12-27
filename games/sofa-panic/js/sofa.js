// The sofa: one body carried by springs at its two ends, which loses its parts when it is hit.
import * as THREE from '../vendor/three.module.min.js';
import * as C from '../vendor/cannon-es.js';
import { Kit, clamp, ease } from './build.js';
import { Grandpa } from './people.js';

export const HOLD = 0.72, HIGH = 1.98; // height of the sofa's middle when carried and when lifted
const REACH = 0.42; // from the end of the sofa to the carrier

let flowers = {};
function cloth(color, dots) {
  if (flowers[color]) return flowers[color];
  const cv = document.createElement('canvas');
  cv.width = cv.height = 128;
  const g = cv.getContext('2d');
  g.fillStyle = color; g.fillRect(0, 0, 128, 128);
  for (const [x, y, c] of [[30, 30, dots[0]], [94, 62, dots[1]], [38, 100, dots[1]], [100, 116, dots[0]], [100, -12, dots[0]]]) {
    g.fillStyle = c;
    for (let i = 0; i < 5; i++) { g.beginPath(); g.arc(x + Math.cos(i * 1.257) * 9, y + Math.sin(i * 1.257) * 9, 7, 0, 7); g.fill(); }
    g.fillStyle = '#ffe9a8'; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill();
  }
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return (flowers[color] = new THREE.MeshLambertMaterial({ map: t }));
}

function soft(w, h, d, mat) { // a cushion: a box with round edges
  const r = Math.min(w, h, d) * 0.32, s = new THREE.Shape(), x = w / 2 - r, y = h / 2 - r;
  s.absarc(x, y, r, 0, Math.PI / 2); s.absarc(-x, y, r, Math.PI / 2, Math.PI); s.absarc(-x, -y, r, Math.PI, Math.PI * 1.5); s.absarc(x, -y, r, Math.PI * 1.5, Math.PI * 2);
  const g = new THREE.ExtrudeGeometry(s, { depth: d - r, bevelSize: 0.03, bevelThickness: r / 2, bevelSegments: 2, curveSegments: 5 });
  g.translate(0, 0, -(d - r) / 2);
  g.attributes.uv.array.forEach((v, i, a) => { a[i] = v * 1.6; });
  const m = new THREE.Mesh(g, mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}

export class Sofa {
  constructor(spec, scene, world, material) {
    const L = (this.L = spec.long), half = L / 2;
    this.spec = spec;
    this.group = new THREE.Group();
    scene.add(this.group);
    const mat = cloth(spec.color, spec.dots), wood = '#6b3f22';
    this.parts = [];
    const part = (mesh, x, y, z) => { mesh.position.set(x, y, z); this.group.add(mesh); this.parts.push(mesh); return mesh; };
    // the plank: all that is left at the end
    const base = new Kit().box(wood, [0, -0.2, 0], [L, 0.14, 0.86]);
    for (const x of [-half + 0.15, half - 0.15]) for (const z of [-0.33, 0.33]) base.tube('#3d2412', [x, -0.36, z], [0.09, 0.2, 0.09]);
    if (spec.corner) base.box(wood, [half - 0.45, -0.2, 0.75], [0.9, 0.14, 0.75]).tube('#3d2412', [half - 0.15, -0.36, 1.05], [0.09, 0.2, 0.09]);
    this.group.add(base.mesh());
    const n = Math.max(2, Math.round((L - 0.5) / 0.72)), cw = (L - 0.5) / n;
    this.cushions = [];
    for (let i = 0; i < n; i++) this.cushions.push(part(soft(cw - 0.03, 0.26, 0.68, mat), -half + 0.25 + cw * (i + 0.5), 0.0, 0.1));
    if (spec.corner) this.cushions.push(part(soft(0.84, 0.26, 0.74, mat), half - 0.45, 0.0, 0.78));
    this.ends = [part(soft(0.26, 0.56, 0.86, mat), -half + 0.13, 0.08, 0), part(soft(0.26, 0.56, 0.86, mat), half - 0.13, 0.08, 0)];
    this.back = part(soft(L - 0.1, 0.72, 0.24, mat), 0, 0.2, -0.32);
    // what falls off first, second and so on; grandpa's own cushion stays
    const seat = Math.floor(n / 2);
    this.order = [...this.cushions.filter((_, i) => i !== seat), this.ends[0], this.ends[1], this.back];
    this.grandpa = new Grandpa();
    this.grandpa.group.position.set(this.cushions[seat].position.x, 0.12, 0.06);
    this.group.add(this.grandpa.group);
    this.cats = [];
    this.health = 100;

    const b = (this.body = new C.Body({ mass: 25, material, collisionFilterGroup: 4, collisionFilterMask: 1 | 2, linearDamping: 0.05, angularDamping: 0.35 }));
    b.addShape(new C.Box(new C.Vec3(half, 0.4, 0.42)));
    if (spec.corner) b.addShape(new C.Box(new C.Vec3(0.44, 0.22, 0.36)), new C.Vec3(half - 0.45, -0.1, 0.78));
    b.allowSleep = false;
    b.kind = 'sofa';
    world.addBody(b);
    this.grips = [new C.Vec3(half + REACH, 0, 0), new C.Vec3(-half - REACH, 0, 0)];
    this.was = new C.Vec3();
    this.push = { x: 0, z: 0 };
  }

  grip(i, out = new C.Vec3()) { return this.body.pointToWorldFrame(this.grips[i], out); }

  // Springs between each carrier's hands and their end of the sofa
  forces(guys) {
    const b = this.body, p = new C.Vec3(), v = new C.Vec3(), f = new C.Vec3(), arm = new C.Vec3();
    guys.forEach((g, i) => {
      this.grip(i, p);
      b.getVelocityAtWorldPoint(p, v);
      const dx = g.body.position.x - p.x, dz = g.body.position.z - p.z, dy = g.hold - p.y;
      f.set(5200 * dx + 190 * (g.body.velocity.x - v.x), 1500 * dy + 110 * (g.lifting - v.y) + 12.5 * 20, 5200 * dz + 190 * (g.body.velocity.z - v.z));
      const flat = Math.hypot(f.x, f.z);
      if (flat > 2600) { f.x *= 2600 / flat; f.z *= 2600 / flat; }
      f.y = clamp(f.y, -500, 1100);
      p.vsub(b.position, arm);
      b.applyForce(f, arm);
      g.body.force.x -= f.x; g.body.force.z -= f.z;
    });
    // hands keep it level, but not perfectly: that is the wobble
    const up = b.vectorToWorldFrame(new C.Vec3(0, 1, 0)), long = b.vectorToWorldFrame(new C.Vec3(1, 0, 0));
    const roll = up.cross(new C.Vec3(0, 1, 0)).dot(long), spin = b.angularVelocity.dot(long);
    const t = 230 * roll - 9 * spin;
    b.torque.x += long.x * t; b.torque.y += long.y * t; b.torque.z += long.z * t;
  }

  hurt(amount) {
    const before = this.gone(this.health);
    this.health = clamp(this.health - amount, 0, 100);
    const lost = [];
    for (let i = before; i < this.gone(this.health); i++) if (this.order[i]) lost.push(this.order[i]);
    return lost; // the parts that fly off now
  }
  gone(health) { return Math.floor((100 - health) / 100 * (this.order.length + 0.99)); }

  update(dt, coffee, t) {
    const b = this.body;
    this.group.position.copy(b.position);
    this.group.quaternion.copy(b.quaternion);
    const ax = (b.velocity.x - this.was.x) / dt, az = (b.velocity.z - this.was.z) / dt;
    this.was.copy(b.velocity);
    const own = b.quaternion.inverse().vmult(new C.Vec3(ax, 0, az));
    this.push.x += (clamp(own.x, -30, 30) - this.push.x) * ease(12, dt);
    this.push.z += (clamp(own.z, -30, 30) - this.push.z) * ease(12, dt);
    this.grandpa.update(dt, this.push.x, this.push.z, coffee, t);
  }
}
