// The streets as a network that a line of people can walk. Metres, x east, z south.
// Classes: 0 no sidewalk, 1 under 1 m, 2 from 1 to 2 m, 3 over 2 m, 4 pedestrian street, 5 not read in the survey.
export const DRAWN = [0, 0.7, 1.5, 2.7, 0, 1.1]; // how wide a class is drawn. Never shown as a figure
const WAIT = [0, 0, 26, 9, 9, 0]; // one place for somebody waiting every so many metres
export const EPOCH = 24; // seconds until other people wait

export const hash = (a, b = 0, c = 0) => {
  let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  h = Math.imul(h ^ (h >>> 16), 2246822519);
  return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
};

export function makeWorld(map) {
  const nodes = map.nodes.map(([x, z]) => ({ x: x / 10, z: z / 10, out: [] }));
  const edges = map.edges.map(([a, b, flat, road, left, right, name, id, lat, lon, part], i) => {
    const pts = [], at = [0];
    for (let k = 0; k < flat.length; k += 2) pts.push({ x: flat[k] / 10, z: flat[k + 1] / 10 });
    for (let k = 1; k < pts.length; k++) at.push(at[k - 1] + Math.hypot(pts[k].x - pts[k - 1].x, pts[k].z - pts[k - 1].z));
    nodes[a].out.push({ e: i, dir: 1 });
    nodes[b].out.push({ e: i, dir: -1 });
    return { i, a, b, pts, at, len: at[at.length - 1], road: road / 10, cls: [left, right], name: map.names[name], id, lat, lon, part };
  });

  // side 0 is left of the stretch as it was drawn, side 1 right
  const off = (e, side) => {
    const c = e.cls[side], half = e.road / 2;
    const w = c === 4 ? Math.min(3, Math.max(0.8, half * 0.55)) : c === 0 ? half - 0.45 : half + DRAWN[c] / 2;
    return side ? w : -w;
  };
  // the point s metres along the stretch, lat metres to its right. Beyond the ends the stretch goes on straight
  function point(e, s, lat) {
    let k = 1;
    while (k < e.at.length - 1 && e.at[k] < s) k++;
    const p = e.pts[k - 1], q = e.pts[k], l = e.at[k] - e.at[k - 1] || 1, dx = (q.x - p.x) / l, dz = (q.z - p.z) / l, t = s - e.at[k - 1];
    return { x: p.x + dx * t - dz * lat, z: p.z + dz * t + dx * lat, dx, dz };
  }
  // where two sidewalks meet at a corner: how far past the end of the first, and from the start of the second
  function corner(e, dir, side, f, fdir, fside) {
    const P = point(e, dir > 0 ? e.len : 0, off(e, side)), Q = point(f, fdir > 0 ? 0 : f.len, off(f, fside));
    const ux = P.dx * dir, uz = P.dz * dir, vx = Q.dx * fdir, vz = Q.dz * fdir, det = ux * -vz + vx * uz;
    if (Math.abs(det) < 0.35) return [0, 0];
    const rx = Q.x - P.x, rz = Q.z - P.z, clamp = (t) => Math.max(-9, Math.min(12, t));
    return [clamp((rx * -vz + vx * rz) / det), clamp((ux * rz - uz * rx) / det)];
  }
  const slots = [];
  for (const e of edges)
    for (const side of [0, 1]) {
      const gap = WAIT[e.cls[side]];
      if (!gap || e.len < 14) continue;
      const n = Math.max(1, Math.floor((e.len - 10) / gap));
      for (let k = 0; k < n; k++) {
        const p = point(e, 5 + ((e.len - 10) * (k + 0.5)) / n, off(e, side));
        slots.push({ i: slots.length, x: p.x, z: p.z });
      }
    }
  // who waits at a place now: a kind, or -1. The same for everybody in the round
  const waiting = (slot, time, seed) => {
    const epoch = Math.floor(time / EPOCH + hash(slot.i, 7, seed));
    return hash(slot.i, epoch, seed) < 0.6 ? Math.floor(hash(slot.i, epoch + 99, seed) * KINDS) : -1;
  };
  const epochEnd = (slot, time, seed) => (Math.floor(time / EPOCH + hash(slot.i, 7, seed)) + 1 - hash(slot.i, 7, seed)) * EPOCH;
  return { map, nodes, edges, slots, off, point, corner, waiting, epochEnd };
}

export const KINDS = 8;
// how much room each one takes: the widest are squeezed off first
export const ROOM = [2, 3, 3, 2, 1, 2, 2, 1];
