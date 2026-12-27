// What has to fit, drawn at its real width. One metre here is one metre on the street of the stage.
import * as THREE from '../vendor/three.module.min.js';
import { Kit } from './build.js';
import { LOOKS, Person } from './people.js';
import { ITEMS } from './questions.js';

const turned = Math.PI / 2;
const wheel = (k, x, y, z, size, wide = 0.05) => k.tube('#22242a', [x, y, z], [size, wide, size], [0, 0, turned]).tube('#c9d1da', [x, y, z], [size * 0.75, wide * 1.2, size * 0.75], [0, 0, turned]);

function chair() {      // 0.9 m between its hands on the wheels, seen from the front
  const g = new THREE.Group(), k = new Kit();
  wheel(k, -0.33, 0.33, -0.1, 0.66); wheel(k, 0.33, 0.33, -0.1, 0.66); wheel(k, -0.2, 0.09, 0.42, 0.18); wheel(k, 0.2, 0.09, 0.42, 0.18);
  k.box('#2f6fd1', [0, 0.48, 0.05], [0.5, 0.07, 0.5]).box('#2f6fd1', [0, 0.78, -0.22], [0.5, 0.55, 0.06]).box('#8d99a3', [0, 0.12, 0.55], [0.4, 0.04, 0.16]);
  k.ball('#e23d34', [0, 0.82, -0.02], [0.46, 0.62, 0.36]).box('#2c4a86', [-0.12, 0.56, 0.2], [0.17, 0.16, 0.5]).box('#2c4a86', [0.12, 0.56, 0.2], [0.17, 0.16, 0.5]).box('#2c4a86', [-0.12, 0.34, 0.46], [0.15, 0.42, 0.15]).box('#2c4a86', [0.12, 0.34, 0.46], [0.15, 0.42, 0.15]);
  k.ball('#e8a878', [0, 1.3, 0], 0.32).ball('#2a1c14', [0, 1.37, -0.04], [0.34, 0.26, 0.32]).ball('#111111', [-0.06, 1.31, 0.15], 0.04).ball('#111111', [0.06, 1.31, 0.15], 0.04);
  for (const s of [-1, 1]) k.tube('#e23d34', [s * 0.3, 0.86, 0.02], [0.11, 0.4, 0.11], [0, 0, s * 0.5]).ball('#e8a878', [s * 0.4, 0.66, 0.02], 0.1);
  g.add(k.mesh());
  return g;
}
function bed(w, spread) {
  const k = new Kit().box('#8a5a34', [0, 0.18, 0], [w, 0.2, 2]).box('#8a5a34', [0, 0.6, -1], [w, 0.8, 0.08]).box('#ffffff', [0, 0.38, 0], [w * 0.97, 0.22, 1.92]).box(spread, [0, 0.46, 0.35], [w * 0.99, 0.14, 1.28]);
  const n = w > 1.2 ? 2 : 1;
  for (let i = 0; i < n; i++) {
    const x = n === 2 ? (i - 0.5) * w * 0.48 : 0;
    k.ball('#f4f0ff', [x, 0.56, -0.7], [0.62, 0.2, 0.4]).ball('#e8a878', [x, 0.7, -0.62], 0.28).ball(i ? '#d9731f' : '#2a1c14', [x, 0.74, -0.72], [0.32, 0.24, 0.24]).ball(spread, [x, 0.56, 0.2], [0.5, 0.3, 1.3]);
  }
  return k.mesh();
}
function figure(look, size = 0.86) { const p = new Person({ ...LOOKS[look], hat: 'none' }); p.walk(0, 0); p.swingArms(); p.group.scale.setScalar(size); return p.group; }

const MAKE = {
  person: () => figure(0, 0.86),
  wheelchair: chair,
  passing: () => { const g = new THREE.Group(), a = chair(), b = figure(4, 0.84); a.position.x = -0.3; b.position.x = 0.45; g.add(a, b); return g; },
  bath: () => new Kit().box('#ffffff', [0, 0.32, 0], [0.7, 0.44, 1.6]).box('#8fd8f0', [0, 0.53, 0], [0.56, 0.04, 1.44]).ball('#ffffff', [-0.1, 0.58, 0.3], 0.26).ball('#ffffff', [0.12, 0.6, 0.45], 0.22).ball('#ffd23e', [0.12, 0.62, -0.1], 0.16).ball('#e8a878', [0, 0.78, -0.5], 0.3).ball('#f2a53a', [0, 0.88, -0.52], [0.32, 0.2, 0.32]).tube('#c9d1da', [0, 0.7, 0.78], [0.06, 0.36, 0.06]).mesh(),
  fridge: () => new Kit().box('#e9eef2', [0, 0.95, 0], [0.6, 1.9, 0.6]).box('#b9c4cd', [0, 1.3, 0.305], [0.58, 0.02, 0.01]).box('#7c8893', [-0.22, 1.5, 0.33], [0.04, 0.3, 0.04]).box('#7c8893', [-0.22, 0.95, 0.33], [0.04, 0.5, 0.04]).box('#e23d34', [0.1, 1.55, 0.31], [0.12, 0.09, 0.02]).box('#ffd23e', [0.16, 1.0, 0.31], [0.1, 0.13, 0.02]).mesh(),
  single: () => bed(0.9, '#ff7a45'),
  double: () => bed(1.6, '#7a4fd0'),
  pingpong: () => new Kit().box('#1667a8', [0, 0.76, 0], [1.525, 0.05, 2.74]).box('#ffffff', [0, 0.79, 0], [0.03, 0.01, 2.74]).box('#ffffff', [0, 0.86, 0], [1.525, 0.15, 0.03]).box('#33383e', [-0.6, 0.37, 1], [0.06, 0.74, 0.06]).box('#33383e', [0.6, 0.37, 1], [0.06, 0.74, 0.06]).box('#33383e', [-0.6, 0.37, -1], [0.06, 0.74, 0.06]).box('#33383e', [0.6, 0.37, -1], [0.06, 0.74, 0.06]).ball('#ff8a3a', [0.3, 1.02, 0.5], 0.09).mesh(),
  taxi: () => {
    const k = new Kit().box('#ffc81e', [0, 0.62, 0], [1.8, 0.6, 4.2]).box('#ffc81e', [0, 1.15, -0.2], [1.5, 0.56, 2.1]).box('#bfe6f5', [0, 1.14, 0.86], [1.36, 0.42, 0.04]).box('#ffffff', [0, 1.52, -0.1], [0.6, 0.2, 0.2]).box('#1d1d22', [0, 1.52, 0.01], [0.42, 0.09, 0.02]);
    k.box('#33383e', [0, 0.46, 2.11], [1.7, 0.2, 0.06]).box('#33383e', [0, 0.68, 2.11], [0.8, 0.14, 0.04]);
    for (const s of [-1, 1]) { k.ball('#fffbe0', [s * 0.66, 0.68, 2.1], [0.32, 0.2, 0.1]); for (const z of [-1.3, 1.35]) k.tube('#22242a', [s * 0.78, 0.33, z], [0.66, 0.22, 0.66], [0, 0, turned]); }
    return k.mesh();
  },
  player: () => { const g = new THREE.Group(), p = figure(7, 1); p.rotation.z = turned; p.scale.set(1, 2.1 / 1.95, 1); p.position.set(1.05, 0.3, 0); g.add(p, new Kit().ball('#ef7f2d', [0.2, 0.2, 0.75], 0.26).mesh()); return g; },
  piano: () => { const k = new Kit().box('#2b1b14', [0, 0.65, -0.1], [1.5, 1.3, 0.5]).box('#2b1b14', [0, 0.68, 0.3], [1.5, 0.12, 0.35]).box('#ffffff', [0, 0.76, 0.32], [1.34, 0.04, 0.24]).box('#f5ecd0', [0, 1.05, 0.17], [0.4, 0.28, 0.02]); for (let i = 0; i < 16; i++) if (i % 7 !== 2 && i % 7 !== 6) k.box('#111111', [-0.62 + i * 0.083, 0.79, 0.27], [0.04, 0.04, 0.13]); return k.box('#7a2a22', [0, 0.4, 0.75], [0.6, 0.1, 0.32]).box('#2b1b14', [-0.24, 0.18, 0.75], [0.06, 0.36, 0.2]).box('#2b1b14', [0.24, 0.18, 0.75], [0.06, 0.36, 0.2]).mesh(); },
  donkey: () => {
    const k = new Kit().ball('#8b7d72', [0, 0.85, 0], [0.5, 0.55, 1.2]).ball('#8b7d72', [0, 1.2, 0.62], [0.26, 0.6, 0.34], [0.4, 0, 0]).ball('#8b7d72', [0, 1.45, 0.86], [0.3, 0.3, 0.5]).ball('#e9e0d6', [0, 1.4, 1.06], [0.24, 0.22, 0.2]);
    for (const s of [-1, 1]) {
      k.ball('#8b7d72', [s * 0.13, 1.75, 0.72], [0.1, 0.42, 0.08], [0, 0, s * -0.25]).ball('#111111', [s * 0.12, 1.5, 1.0], 0.07);
      for (const z of [-0.36, 0.36]) k.tube('#75685e', [s * 0.15, 0.32, z], [0.13, 0.64, 0.13]);
      k.box('#c98a3a', [s * 0.42, 0.95, 0], [0.36, 0.5, 0.7]).ball('#ff8a3a', [s * 0.42, 1.22, 0.15], 0.24).ball('#ff8a3a', [s * 0.38, 1.24, -0.15], 0.24).ball('#5fae4a', [s * 0.46, 1.27, 0], 0.24);
    }
    return k.mesh();
  },
};
export function item(name) { const g = new THREE.Group(); g.add(MAKE[name]()); g.userData.size = ITEMS[name]; return g; }
