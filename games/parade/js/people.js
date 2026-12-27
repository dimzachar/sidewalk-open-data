// The figures, put together from simple shapes with painted corners. One shape for each kind of person.
import * as THREE from 'three';
const SKIN = ['#f0c39a', '#d99b6c', '#8d5a3a'];

function join(parts) {
  const pos = [], nor = [], col = [], c = new THREE.Color();
  for (const [geo, colour, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0] of parts) {
    const g = geo.index ? geo.toNonIndexed() : geo.clone();
    g.applyMatrix4(new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(rx, ry, rz)).setPosition(x, y, z));
    pos.push(...g.attributes.position.array); nor.push(...g.attributes.normal.array);
    c.set(colour);
    for (let i = 0; i < g.attributes.position.count; i++) col.push(c.r, c.g, c.b);
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  out.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  out.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  return out;
}
const box = (x, y, z) => new THREE.BoxGeometry(x, y, z);
const ball = (r, w = 8, h = 6) => new THREE.SphereGeometry(r, w, h);
const tube = (a, b, h, n = 8) => new THREE.CylinderGeometry(a, b, h, n);
const ring = (r, t) => new THREE.TorusGeometry(r, t, 5, 14);

// everybody looks towards +z, and stands on y = 0
function body(shirt, legs, skin, { h = 1, arms = 0.1 } = {}) {
  const k = h;
  return [
    [box(0.15, 0.5 * k, 0.17), legs, -0.11, 0.25 * k, 0], [box(0.15, 0.5 * k, 0.17), legs, 0.11, 0.25 * k, 0],
    [tube(0.19, 0.25, 0.62 * k), shirt, 0, 0.8 * k, 0],
    [box(0.11, 0.5 * k, 0.12), shirt, -0.29, 0.83 * k, arms, -arms * 3], [box(0.11, 0.5 * k, 0.12), shirt, 0.29, 0.83 * k, arms, -arms * 3],
    [ball(0.23), skin, 0, 1.3 * k, 0], [ball(0.045, 5, 4), skin, 0, 1.28 * k, 0.23],
    [ball(0.032, 5, 4), '#201510', -0.09, 1.34 * k, 0.2], [ball(0.032, 5, 4), '#201510', 0.09, 1.34 * k, 0.2],
  ];
}
const wheel = (r, x, y, z, c = '#23262b') => [ring(r, 0.035), c, x, y, z, 0, Math.PI / 2];

export function figures() {
  return [
    // 0 grandma with the shopping trolley
    join([[tube(0.2, 0.36, 0.95), '#3a3f66', 0, 0.55, 0], [tube(0.17, 0.22, 0.35), '#5a4f8f', 0, 1.05, 0], [box(0.1, 0.42, 0.11), '#5a4f8f', 0.27, 0.98, 0.1, -0.5], [box(0.1, 0.42, 0.11), '#5a4f8f', -0.27, 0.98, -0.06, 0.4],
      [ball(0.22), SKIN[0], 0, 1.36, 0.03], [ball(0.235), '#e9e6ea', 0, 1.42, -0.04], [ball(0.11), '#e9e6ea', 0, 1.62, -0.1], [ball(0.03, 5, 4), '#201510', -0.08, 1.38, 0.23], [ball(0.03, 5, 4), '#201510', 0.08, 1.38, 0.23],
      [box(0.42, 0.62, 0.3), '#d63f3a', -0.38, 0.5, -0.42, 0.25], [box(0.44, 0.12, 0.32), '#8f1f22', -0.38, 0.82, -0.5, 0.25], [box(0.09, 0.4, 0.09), '#5fae4c', -0.3, 1.02, -0.5, 0.2, 0, 0.3], wheel(0.1, -0.56, 0.12, -0.42), wheel(0.1, -0.2, 0.12, -0.42)]),
    // 1 parent with a pram
    join([...body('#f2a03d', '#3b5c8a', SKIN[1], { arms: 0.22 }), [ball(0.245), '#3a2418', 0, 1.37, -0.05], [box(0.5, 0.3, 0.62), '#2a9d9a', 0, 0.6, 0.72], [new THREE.SphereGeometry(0.32, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2), '#1d6f78', 0, 0.74, 0.6, -0.5], [ball(0.12), SKIN[0], 0, 0.82, 0.86],
      wheel(0.16, -0.25, 0.17, 0.5), wheel(0.16, 0.25, 0.17, 0.5), wheel(0.16, -0.25, 0.17, 0.95), wheel(0.16, 0.25, 0.17, 0.95), [box(0.5, 0.05, 0.05), '#23262b', 0, 0.92, 0.33]]),
    // 2 wheelchair user with a flag
    join([[box(0.5, 0.08, 0.5), '#23262b', 0, 0.52, 0], [box(0.5, 0.55, 0.07), '#23262b', 0, 0.82, -0.26], [box(0.16, 0.16, 0.5), '#27364f', -0.12, 0.62, 0.16], [box(0.16, 0.16, 0.5), '#27364f', 0.12, 0.62, 0.16], [box(0.14, 0.4, 0.14), '#27364f', -0.12, 0.38, 0.42], [box(0.14, 0.4, 0.14), '#27364f', 0.12, 0.38, 0.42],
      [tube(0.19, 0.22, 0.56), '#ffd23c', 0, 0.9, -0.08], [box(0.1, 0.42, 0.11), '#ffd23c', -0.28, 0.9, 0.04, -0.7], [box(0.1, 0.42, 0.11), '#ffd23c', 0.28, 1.2, -0.05, 0.1], [ball(0.22), SKIN[1], 0, 1.4, -0.05], [ball(0.235), '#141216', 0, 1.46, -0.1], [ball(0.03, 5, 4), '#201510', -0.08, 1.42, 0.16], [ball(0.03, 5, 4), '#201510', 0.08, 1.42, 0.16], [box(0.38, 0.07, 0.08), '#e23d34', 0, 1.46, 0.13],
      wheel(0.31, -0.31, 0.32, -0.04), wheel(0.31, 0.31, 0.32, -0.04), wheel(0.1, -0.2, 0.11, 0.44), wheel(0.1, 0.2, 0.11, 0.44), [tube(0.015, 0.015, 1.5, 5), '#f4f1e8', 0.29, 1.75, -0.1], [box(0.02, 0.36, 0.56), '#e23d34', 0.29, 2.3, -0.4]]),
    // 3 tourist, sunburnt, with a suitcase
    join([...body('#6fd0e8', '#e8d9b5', '#ef8d76', {}), [tube(0.4, 0.42, 0.04, 14), '#f3e2b0', 0, 1.46, 0], [tube(0.2, 0.22, 0.17, 12), '#f3e2b0', 0, 1.55, 0], [box(0.2, 0.14, 0.12), '#1b1d22', 0, 0.95, 0.26], [box(0.42, 0.62, 0.26), '#8d4bd0', 0.5, 0.42, -0.25], [box(0.05, 0.4, 0.05), '#23262b', 0.5, 0.9, -0.25]]),
    // 4 student with an iced coffee
    join([...body('#4aa84a', '#22304d', SKIN[2], {}), [ball(0.25), '#1a1210', 0, 1.4, -0.04], [box(0.34, 0.45, 0.2), '#e2532f', 0, 0.86, -0.28], [tube(0.08, 0.06, 0.22), '#c89058', 0.3, 0.92, 0.36], [tube(0.081, 0.08, 0.06), '#fff4dd', 0.3, 1.05, 0.36], [tube(0.012, 0.012, 0.25, 4), '#e23d34', 0.31, 1.15, 0.36]]),
    // 5 somebody moving house, with the fridge on the back
    join([...body('#ece7da', '#4a5a6b', SKIN[0], { arms: 0.05 }), [ball(0.12), '#5d3a22', 0, 1.22, 0.17], [box(0.6, 1.25, 0.5), '#fbfbf8', 0, 1.25, -0.5, -0.12], [box(0.61, 0.03, 0.51), '#9aa5aa', 0, 1.45, -0.52, -0.12], [box(0.04, 0.3, 0.04), '#9aa5aa', -0.22, 1.2, -0.77, -0.12]]),
    // 6 the tuba
    join([...body('#b3262e', '#1d2030', SKIN[1], { arms: 0.2 }), [tube(0.24, 0.24, 0.14, 12), '#1d2030', 0, 1.55, 0], [box(0.36, 0.04, 0.2), '#1d2030', 0, 1.49, 0.16], [tube(0.42, 0.1, 0.5, 12), '#f2b52c', 0.28, 1.75, 0.12], [tube(0.1, 0.12, 0.8, 8), '#f2b52c', 0.28, 1.15, 0.24], [ring(0.24, 0.07), '#f2b52c', 0.02, 0.92, 0.33]]),
    // 7 child with a balloon
    join([...body('#ff6fa8', '#3f7fd0', SKIN[0], { h: 0.68 }), [ball(0.235), '#8a4b22', 0, 0.96, -0.04], [tube(0.008, 0.008, 1.1, 4), '#ffffff', 0.22, 1.2, 0], [ball(0.27, 10, 8), '#ffd23c', 0.22, 1.95, 0]]),
  ];
}
// the one in front: a drum major with a tall hat and a baton
export function leader() {
  return join([...body('#ffffff', '#20242e', SKIN[1], { h: 1.08, arms: 0.18 }), [tube(0.24, 0.21, 0.5, 12), '#ffffff', 0, 1.75, 0], [ball(0.12), '#ffd23c', 0, 2.08, 0], [box(0.4, 0.05, 0.2), '#20242e', 0, 1.53, 0.15], [box(0.5, 0.07, 0.42), '#ffd23c', 0, 0.98, 0], [tube(0.03, 0.03, 1.5, 6), '#ffd23c', 0.36, 1.45, 0.3, 0.35], [ball(0.11), '#ffd23c', 0.36, 2.15, 0.56]]);
}
