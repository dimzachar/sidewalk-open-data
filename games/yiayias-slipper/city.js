// The neighbourhood: nine blocks with avenues between them and alleys through them.
// It is made up, and shuffled for every night. One unit is one metre.
const City = (() => {
  const HALF = 64, N = 64, CELL = 2, SB = [-55, -14, 27], SIZE = 28, ALLEY = 4.4;
  const mulberry = a => () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const WALLS = ['#f0dcc0', '#e9b48f', '#e3a0a0', '#f3e7d6', '#c9d3d6', '#e8c98a', '#d7a98f', '#b9c7b4'];

  function build(seed) {
    const R = mulberry(seed), pick = a => a[R() * a.length | 0], group = new THREE.Group(), boxes = [], cars = [], bins = [], trees = [];
    const box = (x0, z0, x1, z1, h, kind = 'house') => boxes.push({ x0, z0, x1, z1, h, kind, color: pick(WALLS) });

    SB.forEach((bx, i) => SB.forEach((bz, j) => {
      if (i === 1 && j === 1) return;
      const ax = bx + 14 + (R() - .5) * 7, az = bz + 14 + (R() - .5) * 7, a = ALLEY / 2, tall = () => 6.5 + (R() * 3 | 0) * 1.7;
      const shape = R();
      if (shape < .55) {
        box(bx, bz, ax - a, az - a, tall()); box(ax + a, bz, bx + SIZE, az - a, tall());
        box(bx, az + a, ax - a, bz + SIZE, tall()); box(ax + a, az + a, bx + SIZE, bz + SIZE, tall());
      } else if (shape < .78) {
        box(bx, bz, ax - a, bz + SIZE, tall()); box(ax + a, bz, bx + SIZE, az - a, tall()); box(ax + a, az + a, bx + SIZE, bz + SIZE, tall());
      } else {
        box(bx, bz, bx + SIZE, az - a, tall()); box(bx, az + a, ax - a, bz + SIZE, tall()); box(ax + a, az + a, bx + SIZE, bz + SIZE, tall());
      }
    }));
    box(-5, -11, 5, 1, 7, 'church'); box(6, 6, 9.5, 9.5, 3, 'kiosk');

    const inside = (x, z, pad = 0) => { for (const b of boxes) if (x > b.x0 - pad && x < b.x1 + pad && z > b.z0 - pad && z < b.z1 + pad) return b; return null; };
    const walk = new Uint8Array(N * N), alley = new Uint8Array(N * N), dist = new Int16Array(N * N).fill(-1);
    const at = v => Math.max(0, Math.min(N - 1, Math.floor((v + HALF) / CELL))), mid = i => i * CELL - HALF + CELL / 2, id = (x, z) => at(z) * N + at(x);
    const inBlock = v => SB.findIndex(s => v >= s && v <= s + SIZE);
    const isAlley = (x, z) => { const i = inBlock(x), j = inBlock(z); return i >= 0 && j >= 0 && !(i === 1 && j === 1); };
    for (let k = 0; k < N * N; k++) { const x = mid(k % N), z = mid(k / N | 0); walk[k] = Math.max(Math.abs(x), Math.abs(z)) < 62.5 && !inside(x, z, .75) ? 1 : 0; alley[k] = isAlley(x, z) ? 1 : 0; }
    // Steps to the nearest open street: the way the water runs.
    let front = []; for (let k = 0; k < N * N; k++) if (walk[k] && !alley[k]) { dist[k] = 0; front.push(k); }
    while (front.length) { const next = []; for (const k of front) for (const d of [1, -1, N, -N]) { const m = k + d; if (m >= 0 && m < N * N && walk[m] && dist[m] < 0) { dist[m] = dist[k] + 1; next.push(m); } } front = next; }
    const nearWalk = k => { if (walk[k]) return k; const x = k % N, z = k / N | 0; for (let r = 1; r < 9; r++) for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) { const p = x + a, q = z + b; if (p >= 0 && q >= 0 && p < N && q < N && walk[q * N + p]) return q * N + p; } return k; };

    const cost = new Float32Array(N * N), prev = new Int32Array(N * N);
    function path(x0, z0, x1, z1, openCost = 1.7) {
      const s = nearWalk(id(x0, z0)), g = nearWalk(id(x1, z1)); cost.fill(1e9); prev.fill(-1); cost[s] = 0;
      const heap = [[0, s]];
      const push = e => { let i = heap.push(e) - 1; while (i) { const p = i - 1 >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } };
      const pop = () => { const t = heap[0], l = heap.pop(); if (heap.length) { heap[0] = l; let i = 0; for (;;) { let c = 2 * i + 1; if (c >= heap.length) break; if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++; if (heap[i][0] <= heap[c][0]) break; [heap[c], heap[i]] = [heap[i], heap[c]]; i = c; } } return t; };
      while (heap.length) {
        const [c, k] = pop(); if (k === g) break; if (c > cost[k] + .001) continue;
        const x = k % N, z = k / N | 0;
        for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) {
          if (!a && !b) continue; const p = x + a, q = z + b; if (p < 0 || q < 0 || p >= N || q >= N) continue;
          const m = q * N + p; if (!walk[m] || a && b && (!walk[z * N + p] || !walk[q * N + x])) continue;
          const n = c + (a && b ? 1.414 : 1) * (alley[m] ? 1 : openCost); if (n < cost[m]) { cost[m] = n; prev[m] = k; push([n, m]); }
        }
      }
      const cells = []; for (let k = g; k >= 0; k = prev[k]) cells.push({ x: mid(k % N), z: mid(k / N | 0) });
      cells.reverse(); const way = [cells[0]]; let i = 0;
      while (i < cells.length - 1) { let j = Math.min(cells.length - 1, i + 9); while (j > i + 1 && !clear(cells[i], cells[j])) j--; way.push(cells[j]); i = j; }
      return way;
    }
    const clear = (a, b) => { const d = Math.hypot(b.x - a.x, b.z - a.z), n = Math.ceil(d / .7); for (let i = 1; i < n; i++) if (inside(a.x + (b.x - a.x) * i / n, a.z + (b.z - a.z) * i / n, .8)) return false; return true; };
    // Can she see from a to b, over the roofs?
    function sees(ax, ay, az, bx, by, bz) {
      for (const b of boxes) {
        let t0 = 0, t1 = 1;
        for (const [p, d, lo, hi] of [[ax, bx - ax, b.x0, b.x1], [ay, by - ay, 0, b.h], [az, bz - az, b.z0, b.z1]]) {
          if (Math.abs(d) < 1e-6) { if (p < lo || p > hi) { t0 = 2; break; } continue; }
          let u = (lo - p) / d, v = (hi - p) / d; if (u > v) [u, v] = [v, u]; t0 = Math.max(t0, u); t1 = Math.min(t1, v); if (t0 > t1) break;
        }
        if (t0 <= t1) return false;
      }
      return true;
    }
    // Where a slipper of 7 by 14 would come to rest.
    function rest(x, z, yaw) {
      const c = Math.cos(yaw), s = Math.sin(yaw); let hit = 0, h = 0;
      for (let i = -3; i <= 3; i++) for (let j = -4; j <= 4; j++) { const u = i * 1.1, v = j * 1.65, b = inside(x + u * c + v * s, z - u * s + v * c); if (b) { hit++; h = Math.max(h, b.h); } }
      return hit / 63 > .3 ? h : 0;
    }
    // Move the aim a little so that the slipper fits, if it can fit at all.
    function fit(x, z, yaw) {
      const near = Math.round(yaw / (Math.PI / 2)) * Math.PI / 2;
      for (const r of [0, 1.5, 3]) for (const y of [near, near + Math.PI / 2]) for (let k = 0; k < (r ? 8 : 1); k++) { const p = x + Math.cos(k * Math.PI / 4) * r, q = z + Math.sin(k * Math.PI / 4) * r; if (Math.abs(p) < 62 && Math.abs(q) < 62 && !rest(p, q, y)) return { x: p, z: q, yaw: y, y: 0 }; }
      return { x, z, yaw: near, y: rest(x, z, near) || 3 };
    }
    function openSpot(rand = Math.random) { for (;;) { const k = rand() * N * N | 0; if (walk[k] && !alley[k]) { const x = mid(k % N), z = mid(k / N | 0); if (Math.max(Math.abs(x), Math.abs(z)) < 60) return { x, z }; } } }
    function alleySpot(rand = Math.random) { for (;;) { const k = rand() * N * N | 0; if (walk[k] && alley[k]) return { x: mid(k % N), z: mid(k / N | 0) }; } }

    draw();
    return { group, boxes, cars, bins, trees, doors: [{ x: -51, z: -56.2, r: Math.PI }, { x: 56.2, z: -51, r: Math.PI / 2 }, { x: 51, z: 56.2, r: 0 }, { x: -56.2, z: 51, r: -Math.PI / 2 }], inside, isAlley, path, sees, rest, fit, openSpot, alleySpot, HALF,
      toOpen(x, z) { const k = nearWalk(id(x, z)), cx = k % N, cz = k / N | 0; let best = k; for (const d of [1, -1, N, -N]) { const m = k + d; if (m >= 0 && m < N * N && walk[m] && dist[m] < dist[best]) best = m; } return { x: mid(best % N), z: mid(best / N | 0), n: dist[k] }; } };

    function draw() {
      const lam = (c, o = {}) => new THREE.MeshLambertMaterial({ color: c, ...o });
      const ground = new THREE.Mesh(new THREE.PlaneGeometry(128, 128), new THREE.MeshLambertMaterial({ map: streets() }));
      ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; group.add(ground);
      const cube = new THREE.BoxGeometry(1, 1, 1), M = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), S = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0), C = new THREE.Color();
      const lists = {}; // many small boxes, drawn a kind at a time
      const add = (kind, x, y, z, sx, sy, sz, color, turn = 0, tilt = 0) => (lists[kind] ||= []).push([x, y, z, sx, sy, sz, color, turn, tilt]);
      for (const b of boxes) {
        const w = b.x1 - b.x0, d = b.z1 - b.z0, cx = (b.x0 + b.x1) / 2, cz = (b.z0 + b.z1) / 2;
        const m = new THREE.Mesh(cube, lam(b.kind === 'church' ? '#f7ead2' : b.kind === 'kiosk' ? '#f2b632' : b.color)); m.position.set(cx, b.h / 2, cz); m.scale.set(w, b.h, d); m.castShadow = m.receiveShadow = true; group.add(m);
        if (b.kind === 'church') {
          const drum = new THREE.Mesh(new THREE.CylinderGeometry(3, 3, 2.6, 12), lam('#f7ead2')); drum.position.set(cx, 8.2, cz); group.add(drum);
          const dome = new THREE.Mesh(new THREE.SphereGeometry(3.4, 18, 10, 0, 7, 0, Math.PI / 2), lam('#c9543c')); dome.position.set(cx, 9.4, cz); dome.castShadow = true; group.add(dome);
          add('flat', cx, 14, cz, .3, 2.6, .3, '#f4d77a'); add('flat', cx, 14.4, cz, 1.5, .3, .3, '#f4d77a');
          add('lit', cx, 2, b.z1 + .06, 2.4, 4, .1, '#ffcf70'); for (const s of [-1, 1]) for (const z of [-7, -3]) add('lit', cx + s * 5.05, 3.8, z, .1, 2, 1, '#ffb84d');
          continue;
        }
        if (b.kind === 'kiosk') { add('flat', cx, 3.2, cz, 6, .3, 6, '#e24d3c'); add('lit', cx, 1.7, b.z1 + .05, 2.6, 1.3, .1, '#fff0b8'); add('lit', b.x0 - .05, 1.7, cz, .1, 1.3, 2.6, '#fff0b8'); continue; }
        // roof edge, water heaters, aerials
        const roof = '#cdb9a4';
        add('flat', cx, b.h + .25, b.z0 + .15, w, .7, .3, roof); add('flat', cx, b.h + .25, b.z1 - .15, w, .7, .3, roof); add('flat', b.x0 + .15, b.h + .25, cz, .3, .7, d, roof); add('flat', b.x1 - .15, b.h + .25, cz, .3, .7, d, roof);
        for (let k = 0; k < 1 + w * d / 80; k++) { const x = b.x0 + 2 + R() * (w - 4), z = b.z0 + 2 + R() * (d - 4); add('flat', x, b.h + 1.5, z, 1.9, .75, .75, '#eef1f2'); add('flat', x, b.h + .75, z + .9, 1.8, .1, 2, '#27466f', 0, .7); }
        const x = b.x0 + 1.5 + R() * (w - 3), z = b.z0 + 1.5 + R() * (d - 3); add('flat', x, b.h + 1.8, z, .1, 3.6, .1, '#6f6a72'); add('flat', x, b.h + 3.2, z, 1.7, .1, .1, '#6f6a72'); add('flat', x, b.h + 2.7, z, 1.2, .1, .1, '#6f6a72');
        // windows, balconies, awnings
        const awn = pick(['#e2593f', '#2f8f83', '#efb23c', '#3d6fb4', '#f3efe4']);
        for (const [horizontal, line, dir, from, to] of [[1, b.z0, -1, b.x0, b.x1], [1, b.z1, 1, b.x0, b.x1], [0, b.x0, -1, b.z0, b.z1], [0, b.x1, 1, b.z0, b.z1]]) {
          const n = Math.floor((to - from) / 3.1), gap = (to - from) / n;
          for (let f = 0; f * 3 + 2.4 < b.h; f++) for (let k = 0; k < n; k++) {
            const u = from + gap * (k + .5), y = f * 3 + 1.75, lit = R() < .3, put = (kind, off, yy, a, h, t, c) => horizontal ? add(kind, u, yy, line + dir * off, a, h, t, c) : add(kind, line + dir * off, yy, u, t, h, a, c);
            const mouth = horizontal ? inside(u, line + dir * 2.3) : inside(line + dir * 2.3, u); if (mouth) continue;
            put(lit ? 'lit' : 'flat', .04, y, f ? 1.3 : 1.9, f ? 1.9 : 2.3, .1, lit ? pick(['#ffd27a', '#ffe3a1', '#ffb85c']) : pick(['#4b5a63', '#3e6a66', '#6a5148']));
            const wide = horizontal ? !isAlley(u, line + dir * 3) : !isAlley(line + dir * 3, u);
            if (f && R() < (wide ? .75 : .2)) { put('flat', .55, y - 1.15, gap * .82, .16, 1.1, '#e9ddcc'); put('flat', 1.05, y - .7, gap * .82, .75, .08, pick(['#f7f0e2', '#d8e4e4', '#efd2b8'])); if (R() < .4) put('flat', .75, y + 1.25, gap * .86, .1, 1.5, awn); }
            if (!f && wide && R() < .45) put('flat', .8, 3, gap * .95, .14, 1.7, awn);
          }
        }
      }
      // washing lines across the alleys
      for (let k = 0; k < 46; k++) {
        const p = alleySpot(R), xs = inside(p.x - 3.2, p.z) && inside(p.x + 3.2, p.z), zs = inside(p.x, p.z - 3.2) && inside(p.x, p.z + 3.2); if (!xs && !zs) continue;
        add('flat', p.x, 5.6, p.z, xs ? 5 : .05, .05, xs ? .05 : 5, '#f7f0e2');
        for (let i = -1.5; i <= 1.5; i += .75) if (R() < .8) add('flat', p.x + (xs ? i : 0), 5, p.z + (xs ? 0 : i), xs ? .55 : .06, .7 + R() * .5, xs ? .06 : .55, pick(['#ffffff', '#e2593f', '#58a4b0', '#f3c14b', '#e89cae']));
      }
      // lamps
      for (const a of [-20.5, 20.5]) for (let t = -56; t <= 56; t += 14) for (const [x, z] of [[a - 5.8, t], [t, a + 5.8]]) { if (inside(x, z, .3)) continue; add('flat', x, 2.4, z, .18, 4.8, .18, '#4a4652'); add('lit', x, 4.9, z, .8, .45, .8, '#ffe0a0'); }
      for (const k in lists) {
        const L = lists[k], mesh = new THREE.InstancedMesh(cube, k === 'lit' ? new THREE.MeshBasicMaterial() : lam('#fff'), L.length);
        L.forEach(([x, y, z, sx, sy, sz, c, turn, tilt], i) => { Q.setFromEuler(new THREE.Euler(tilt, turn, 0)); mesh.setMatrixAt(i, M.compose(P.set(x, y, z), Q, S.set(sx, sy, sz))); mesh.setColorAt(i, C.set(c)); });
        mesh.castShadow = k === 'flat'; mesh.receiveShadow = k === 'flat'; mesh.frustumCulled = false; group.add(mesh);
      }
      // bitter orange trees
      const trunk = new THREE.CylinderGeometry(.2, .28, 2, 6), leaf = new THREE.IcosahedronGeometry(1.5, 1), fruit = new THREE.SphereGeometry(.2, 6, 5), bark = lam('#6d5145'), green = lam('#3f7d4e'), orange = lam('#ff9a2e', { emissive: '#7a3300' });
      const spots = [[-11, 9], [-11, -9], [11, -9], [-6, 11], [0, 11], [11, 1], [-11, 0]];
      for (const a of [-20.5, 20.5]) for (let t = -49; t <= 49; t += 14) { if (R() < .6) spots.push([a + 5.3, t]); if (R() < .6) spots.push([t, a - 5.3]); }
      for (const [x, z] of spots) { if (inside(x, z, 1)) continue; const g = new THREE.Group(); const t = new THREE.Mesh(trunk, bark), l = new THREE.Mesh(leaf, green); t.position.y = 1; l.position.y = 3; l.scale.y = .9; l.castShadow = true; g.add(t, l); for (let i = 0; i < 6; i++) { const o = new THREE.Mesh(fruit, orange); o.position.set(Math.cos(i * 1.9) * 1.4, 2.6 + (i % 3) * .5, Math.sin(i * 1.9) * 1.4); g.add(o); } g.position.set(x, 0, z); g.scale.setScalar(.9 + R() * .4); group.add(g); trees.push({ x, z, g, flat: 0 }); }
      // parked cars and bins
      const shell = new THREE.BoxGeometry(1.9, .8, 4), cab = new THREE.BoxGeometry(1.6, .7, 2), glass = lam('#2c3a4c'), wheel = new THREE.CylinderGeometry(.42, .42, 2, 10).rotateZ(Math.PI / 2), black = lam('#221f27');
      const park = (x, z, turn) => { if (inside(x, z, 2.2) || trees.some(t => Math.hypot(t.x - x, t.z - z) < 3)) return; const g = new THREE.Group(), color = pick(['#d8432f', '#f1c232', '#3c78b5', '#eee9dd', '#5d9a78', '#f1c232']); const a = new THREE.Mesh(shell, lam(color)), b = new THREE.Mesh(cab, glass), c = new THREE.Mesh(new THREE.BoxGeometry(1.5, .12, 1.8), lam(color)); a.position.y = .85; b.position.set(0, 1.55, -.2); c.position.set(0, 1.95, -.2); a.castShadow = b.castShadow = true; g.add(a, b, c); for (const w of [-1.25, 1.25]) { const m = new THREE.Mesh(wheel, black); m.position.set(0, .42, w); g.add(m); } g.position.set(x, 0, z); g.rotation.y = turn; group.add(g); cars.push({ x, z, turn, g, flat: 0 }); };
      for (const a of [-20.5, 20.5]) for (let t = -52; t <= 52; t += 6.5) { if (Math.abs(Math.abs(t) - 20.5) < 8) continue; if (R() < .42) park(a - 4.2, t, 0); if (R() < .42) park(t, a + 4.2, Math.PI / 2); }
      const can = new THREE.BoxGeometry(1.3, 1.3, 1), lid = new THREE.BoxGeometry(1.4, .2, 1.1), cg = lam('#2f8a57'), cl = lam('#1f5f3d');
      for (let k = 0; k < 16; k++) { const p = openSpot(R), s = SB.flatMap(v => [v - 1.2, v + SIZE + 1.2]).sort((a, b) => Math.abs(a - p.x) - Math.abs(b - p.x))[0]; if (inside(s, p.z, .6) || cars.some(c => Math.hypot(c.x - s, c.z - p.z) < 3.5)) continue; const g = new THREE.Group(), a = new THREE.Mesh(can, cg), b = new THREE.Mesh(lid, cl); a.position.y = .75; b.position.y = 1.45; a.castShadow = true; g.add(a, b); g.position.set(s, 0, p.z); group.add(g); bins.push({ x: s, z: p.z, g, v: null }); }
      surroundings(R);
    }

    function streets() {
      const c = document.createElement('canvas'); c.width = c.height = 2048; const g = c.getContext('2d'), k = 16, X = v => (v + 64) * k;
      g.fillStyle = '#5d5a6e'; g.fillRect(0, 0, 2048, 2048);
      for (let i = 0; i < 5000; i++) { g.fillStyle = R() < .5 ? '#ffffff08' : '#00000010'; g.fillRect(R() * 2048, R() * 2048, 4 + R() * 14, 4 + R() * 8); }
      g.fillStyle = '#ece6d8';
      for (const a of [-20.5, 20.5]) for (let t = -62; t < 62; t += 5) { if (Math.abs(Math.abs(t + 1) - 20.5) < 8) continue; g.fillRect(X(a) - 2, X(t), 4, 38); g.fillRect(X(t), X(a) - 2, 38, 4); }
      for (const a of [-20.5, 20.5]) for (const b of [-20.5, 20.5]) for (let i = -4.4; i <= 4.4; i += 1.25) for (const s of [-8.2, 6]) { g.fillRect(X(a + i) - 5, X(b + s), 11, 2.2 * k); g.fillRect(X(b + s), X(a + i) - 5, 2.2 * k, 11); }
      SB.forEach((x, i) => SB.forEach((z, j) => {
        const p = 1.5; g.fillStyle = '#d9cbb8'; g.fillRect(X(x - p), X(z - p), (SIZE + 2 * p) * k, (SIZE + 2 * p) * k); g.strokeStyle = '#fff4df'; g.lineWidth = 4; g.strokeRect(X(x - p), X(z - p), (SIZE + 2 * p) * k, (SIZE + 2 * p) * k);
        g.strokeStyle = '#00000014'; g.lineWidth = 2; for (let t = 0; t <= SIZE + 2 * p; t += 1) { g.beginPath(); g.moveTo(X(x - p + t), X(z - p)); g.lineTo(X(x - p + t), X(z + SIZE + p)); g.moveTo(X(x - p), X(z - p + t)); g.lineTo(X(x + SIZE + p), X(z - p + t)); g.stroke(); }
        if (i === 1 && j === 1) { for (let a = 0; a < 14; a++) for (let b = 0; b < 14; b++) { g.fillStyle = (a + b) % 2 ? '#e8b78e' : '#f3dfc2'; g.fillRect(X(x + a * 2), X(z + b * 2), 2 * k, 2 * k); } }
        else { g.fillStyle = '#b98a78'; g.fillRect(X(x), X(z), SIZE * k, SIZE * k); g.fillStyle = '#c99c86'; for (let a = 0; a < SIZE; a++) for (let b = 0; b < SIZE; b++) if ((a + b) % 2) g.fillRect(X(x + a) + 1, X(z + b) + 1, k - 2, k - 2); }
      }));
      for (const a of [-20.5, 20.5]) for (let t = -56; t <= 56; t += 14) for (const [x, z] of [[a - 5.8, t], [t, a + 5.8]]) { const r = g.createRadialGradient(X(x), X(z), 0, X(x), X(z), 6 * k); r.addColorStop(0, '#ffd98a88'); r.addColorStop(1, '#ffd98a00'); g.fillStyle = r; g.fillRect(X(x) - 100, X(z) - 100, 200, 200); }
      const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
    }

    // The rest of the city, only to look at: she walks in the green belt in between.
    function surroundings(R) {
      const lam = c => new THREE.MeshLambertMaterial({ color: c });
      const land = new THREE.Mesh(new THREE.CircleGeometry(900, 48), lam('#86a066')); land.rotation.x = -Math.PI / 2; land.position.y = -.12; group.add(land);
      const rim = lam('#e9ddcc'); for (const [x, z, a, b] of [[0, 64.4, 129.6, .8], [0, -64.4, 129.6, .8], [64.4, 0, .8, 129.6], [-64.4, 0, .8, 129.6]]) { const m = new THREE.Mesh(new THREE.BoxGeometry(a, 1.1, b), rim); m.position.set(x, .55, z); m.castShadow = true; group.add(m); }
      const m = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), lam('#fff'), 900), M = new THREE.Matrix4(), C = new THREE.Color();
      for (let i = 0; i < 900; i++) { const a = R() * 6.283, r = 150 + Math.pow(R(), 1.4) * 420, h = 7 + R() * 15; M.makeRotationY(Math.round(a * 2) / 2).scale(new THREE.Vector3(12 + R() * 16, h, 12 + R() * 16)).setPosition(Math.cos(a) * r, h / 2, Math.sin(a) * r); m.setMatrixAt(i, M); m.setColorAt(i, C.set(pick(['#d9b6a0', '#c9a3a0', '#e0c9ae', '#b9a7b4', '#ceb4a8']))); }
      m.frustumCulled = false; group.add(m);
      const cy = new THREE.InstancedMesh(new THREE.ConeGeometry(1.8, 11, 7), lam('#3c5b48'), 150); for (let i = 0; i < 150; i++) { const a = R() * 6.283, r = 96 + R() * 46; M.makeScale(1, .7 + R() * .6, 1).setPosition(Math.cos(a) * r, 4.5, Math.sin(a) * r); cy.setMatrixAt(i, M); } cy.frustumCulled = false; group.add(cy);
      // a hill with a temple, because of course
      const hill = new THREE.Mesh(new THREE.CylinderGeometry(55, 110, 52, 9), lam('#9a8578')); hill.position.set(-250, 26, -390); group.add(hill);
      const stone = lam('#ffe9c4'), slab = (y, h, w, d) => { const s = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), stone); s.position.set(-250, y, -390); s.rotation.y = .5; group.add(s); }; slab(54, 3, 62, 30); slab(75, 4, 60, 28);
      for (let i = 0; i < 8; i++) for (const s of [-1, 1]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 2.2, 18, 8), stone), u = -26 + i * 7.4, v = s * 11; c.position.set(-250 + u * Math.cos(.5) + v * Math.sin(.5), 64, -390 - u * Math.sin(.5) + v * Math.cos(.5)); group.add(c); }
    }
  }
  return { build };
})();
