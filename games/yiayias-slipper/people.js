// Yiayia, her slipper and everybody who did not call to say they'd be late.
const People = (() => {
  const lam = (c, o = {}) => new THREE.MeshLambertMaterial({ color: c, ...o });
  const mesh = (geo, mat, x = 0, y = 0, z = 0, shadow = true) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = shadow; return m; };
  const ball = (r, a = 20, b = 14) => new THREE.SphereGeometry(r, a, b);
  function cloth(base, a, b, n = 4) { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), s = 128 / n; g.fillStyle = base; g.fillRect(0, 0, 128, 128); g.globalAlpha = .55; for (let i = 0; i < n; i += 2) { g.fillStyle = a; g.fillRect(i * s, 0, s, 128); g.fillRect(0, i * s, 128, s); } g.globalAlpha = 1; g.fillStyle = b; for (let i = 0; i < n; i += 2) { g.fillRect((i + 1.45) * s, 0, 2.5, 128); g.fillRect(0, (i + 1.45) * s, 128, 2.5); } const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t; }

  // 7 metres wide, 14 long, lying flat with the toe to +z.
  function slipper() {
    const g = new THREE.Group(), plaid = cloth('#f0604d', '#a32036', '#ffe2b0'), s = new THREE.Shape();
    s.moveTo(0, -7); s.bezierCurveTo(3.4, -7, 3, -3, 2.9, -1); s.bezierCurveTo(3, 1.5, 3.6, 2, 3.5, 4); s.bezierCurveTo(3.3, 7.2, -3.3, 7.2, -3.5, 4); s.bezierCurveTo(-3.6, 2, -3, 1.5, -2.9, -1); s.bezierCurveTo(-3, -3, -3.4, -7, 0, -7);
    const plate = (d, k) => new THREE.ExtrudeGeometry(s, { depth: d, bevelEnabled: false, curveSegments: 10 }).scale(k, k, 1).rotateX(Math.PI / 2);
    g.add(mesh(plate(.9, 1), lam('#5b3a34'), 0, .9), mesh(plate(.5, .95), lam('#ffe9cf'), 0, 1.35));
    plaid.repeat.set(3, 2); const top = mesh(new THREE.SphereGeometry(1, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshLambertMaterial({ map: plaid, side: THREE.DoubleSide }), 0, 1, 2.7); top.scale.set(3.6, 3.7, 4.2); g.add(top);
    const hole = mesh(ball(1), lam('#7a2030'), 0, 1.7, -.7); hole.scale.set(2.7, 1.7, 1.3); g.add(hole);
    const trim = new THREE.InstancedMesh(ball(.62, 8, 6), lam('#fff6e6'), 13), M = new THREE.Matrix4(); for (let i = 0; i < 13; i++) { const a = Math.PI * i / 12; trim.setMatrixAt(i, M.makeTranslation(Math.cos(a) * 3.1, 1.2 + Math.sin(a) * 2.6, -.9 + Math.sin(a) * .8)); } g.add(trim);
    const pom = new THREE.Group(); pom.position.set(0, 4.9, 2.4); for (let i = 0; i < 9; i++) pom.add(mesh(ball(.85, 8, 6), lam(i % 2 ? '#fff6e6' : '#ffe0c4'), Math.cos(i * 2.4) * .8, Math.sin(i * 1.7) * .6, Math.sin(i * 2.4) * .8)); g.add(pom);
    return g;
  }

  function yiayia() {
    const g = new THREE.Group(), skin = lam('#f0b591'), black = lam('#4a3a5c'), wool = lam('#a3344a'), hair = lam('#d9d6de'), dark = lam('#2c2233'), parts = {};
    const skirt = mesh(new THREE.LatheGeometry([[17, 5], [17.6, 8], [15.5, 24], [13, 38], [10.5, 46]].map(p => new THREE.Vector2(...p)), 28), new THREE.MeshLambertMaterial({ color: '#4a3a5c', side: THREE.DoubleSide })); g.add(skirt);
    const hem = mesh(new THREE.TorusGeometry(17.2, .7, 8, 30).rotateX(Math.PI / 2), lam('#ff8f73'), 0, 6.5); g.add(hem);
    const apronTex = cloth('#fff3e0', '#8fc4d8', '#e4573f', 8); apronTex.repeat.set(3, 3);
    const apron = mesh(new THREE.LatheGeometry([[17.6, 14], [16.2, 24], [13.7, 38], [11.3, 46]].map(p => new THREE.Vector2(...p)), 16, -.75, 1.5), new THREE.MeshLambertMaterial({ map: apronTex, side: THREE.DoubleSide })); g.add(apron);
    for (const s of [-1, 1]) { const leg = mesh(new THREE.CylinderGeometry(3, 3, 7), lam('#8d7f98'), s * 7, 4, 2); g.add(leg); }
    const left = slipper(); left.position.set(7, 0, 6); left.scale.setScalar(.95); g.add(left);
    const bare = mesh(ball(1), lam('#8d7f98'), -7, 1.7, 6); bare.scale.set(3.4, 2.2, 6.5); g.add(bare);
    const toe = mesh(ball(1.3), skin, -6.2, 2.1, 12); g.add(toe); // the hole in the sock

    const torso = parts.torso = new THREE.Group(); torso.position.y = 44; g.add(torso);
    const chest = mesh(ball(1, 28, 18), wool, 0, 9); chest.scale.set(13.5, 14, 10.5); torso.add(chest);
    const bust = mesh(ball(1), wool, 0, 6, 5); bust.scale.set(10.5, 6.5, 7); torso.add(bust);
    for (let i = 0; i < 4; i++) torso.add(mesh(ball(.75, 10, 8), lam('#ffe9cf'), 0, 15 - i * 3.6, [7.9, 10.8, 12.2, 11.6][i]));
    const cross = mesh(ball(.9), lam('#ffd45e'), 0, 17.6, 8.5); torso.add(cross);

    const head = parts.head = new THREE.Group(); head.position.set(0, 28, 2); torso.add(head);
    const face = mesh(ball(8.8, 30, 22), skin); face.scale.set(1, 1.02, .95); head.add(face);
    const scarf = mesh(new THREE.SphereGeometry(9.7, 30, 20, 0, Math.PI * 2, 0, Math.PI * .62), black, 0, .5, -1.7); scarf.rotation.x = -.62; head.add(scarf);
    const edge = mesh(new THREE.TorusGeometry(8.9, .55, 8, 34, Math.PI * 1.25), lam('#ff8f73'), 0, .4, 2.9); edge.rotation.set(-.25, 0, -Math.PI * .125); head.add(edge);
    const knot = mesh(new THREE.ConeGeometry(2.6, 5, 10), black, 0, -9.4, 5); knot.rotation.x = .3; head.add(knot);
    for (const s of [-1, 1]) { const curl = mesh(ball(2.2), hair, s * 4.2, 6.1, 5.6); curl.scale.set(1.5, .75, .8); head.add(curl); const cheek = mesh(ball(2.3), lam('#ee8d7c'), s * 4.8, -2.6, 6); head.add(cheek); }
    const nose = mesh(ball(2.1), lam('#ea9f7c'), 0, -.9, 9); nose.scale.set(1, 1.15, 1.2); head.add(nose);
    head.add(mesh(ball(.55), lam('#7a4a3f'), 3.4, -5.1, 7.3));
    parts.eyes = []; parts.brows = [];
    for (const s of [-1, 1]) {
      const rim = mesh(new THREE.TorusGeometry(2.75, .42, 8, 26), dark, s * 3.25, 1.6, 8.7); rim.rotation.y = s * .22; head.add(rim);
      const lens = mesh(new THREE.CircleGeometry(2.7, 24), new THREE.MeshBasicMaterial({ color: '#fff3b8' }), s * 3.25, 1.6, 8.75, false); lens.rotation.y = s * .22; head.add(lens);
      const eye = mesh(ball(1.05), new THREE.MeshBasicMaterial({ color: '#2c2233' }), s * 3.1, 1.6, 8.9, false); eye.scale.z = .3; head.add(eye); parts.eyes.push(eye);
      const brow = mesh(new THREE.CapsuleGeometry(.62, 3.6, 4, 8).rotateZ(Math.PI / 2), hair, s * 3.3, 5.1, 8.9); head.add(brow); parts.brows.push(brow);
    }
    parts.mouth = mesh(ball(1), lam('#7a1f2e'), 0, -5, 7.4, false); parts.mouth.scale.set(2.4, .5, 1); head.add(parts.mouth);

    const arm = s => { const a = new THREE.Group(), f = new THREE.Group(); a.position.set(s * 12, 16, 0); const up = mesh(new THREE.CapsuleGeometry(3.6, 10, 6, 12), wool, 0, -6.5); const low = mesh(new THREE.CapsuleGeometry(3, 10, 6, 12), wool, 0, -5.5); const hand = mesh(ball(3.3), skin, 0, -13.5); f.position.y = -13; f.add(low, hand); a.add(up, f); torso.add(a); return { a, f, hand }; };
    parts.right = arm(-1); parts.left = arm(1);
    for (let i = 0; i < 4; i++) parts.left.hand.add(mesh(new THREE.CapsuleGeometry(.85, i ? 1.2 : 4, 4, 8), skin, -1.8 + i * 1.2, i ? -2.6 : -4, 0));
    parts.hold = new THREE.Group(); parts.hold.position.set(0, -15, 3); parts.right.f.add(parts.hold);
    return { g, ...parts };
  }

  const G = { body: new THREE.CapsuleGeometry(.52, .6, 4, 10), head: ball(.62, 16, 12), eye: ball(.17, 8, 6), pupil: ball(.09, 6, 5), arm: new THREE.CapsuleGeometry(.16, .6, 3, 6).translate(0, -.36, 0), leg: new THREE.CapsuleGeometry(.2, .5, 3, 6).translate(0, -.32, 0), shoe: new THREE.BoxGeometry(.36, .24, .62), hair: new THREE.SphereGeometry(.67, 14, 10, 0, 7, 0, Math.PI * .5), bun: ball(.3, 8, 6), tub: new THREE.BoxGeometry(1, .5, .75), lid: new THREE.BoxGeometry(1.08, .13, .83) };
  const HOOD = ['#ffc93c', '#5fc9b5', '#ff8fa3', '#9fd356', '#7fb7ff', '#ff9f5a', '#d6a2ff', '#f4f1e8', '#66d9e8', '#ffb3c7'], HAIR = ['#3a2a2c', '#5a3827', '#a5642d', '#2b2b3b', '#d8a647'], SKIN = ['#f0b591', '#d9966e', '#f7cba8', '#b97850'];
  function runner(i) {
    const g = new THREE.Group(), body = new THREE.Group(), hood = lam(HOOD[i % HOOD.length]), skin = lam(SKIN[i % 4]), hair = lam(HAIR[i % 5]), jean = lam('#3f5f96'), white = lam('#fff'), dark = lam('#241c28');
    g.add(body); body.position.y = 0;
    const torso = mesh(G.body, hood, 0, 1.35); body.add(torso);
    const head = new THREE.Group(); head.position.y = 2.45; head.add(mesh(G.head, skin)); const h = mesh(G.hair, hair, 0, .06, -.05); h.rotation.x = -.25; head.add(h); if (i % 3 === 1) head.add(mesh(G.bun, hair, 0, .72, -.25));
    for (const s of [-1, 1]) head.add(mesh(G.eye, white, s * .23, .05, .53, false), mesh(G.pupil, dark, s * .23, .05, .68, false));
    const mouth = mesh(G.pupil, dark, 0, -.25, .58, false); mouth.scale.set(1.5, 1, .5); head.add(mouth); body.add(head);
    const limb = (geo, mat, x, y) => { const p = new THREE.Group(); p.position.set(x, y, 0); p.add(mesh(geo, mat)); body.add(p); return p; };
    const arms = [limb(G.arm, hood, -.6, 1.75), limb(G.arm, hood, .6, 1.75)], legs = [limb(G.leg, jean, -.26, .85), limb(G.leg, jean, .26, .85)];
    legs.forEach(l => l.add(mesh(G.shoe, white, 0, -.72, .1)));
    const stack = new THREE.Group(); stack.position.y = .75; head.add(stack);
    return { g, body, head, arms, legs, mouth, stack };
  }
  const LIDS = ['#4fd0ff', '#ff6f91', '#ffd23f', '#7ee081'];
  function tub(i = Math.random() * 4 | 0) { const g = new THREE.Group(); g.add(mesh(G.tub, lam('#d9f3ff', { emissive: '#3a6f86' })), mesh(G.lid, lam(LIDS[i % 4], { emissive: LIDS[i % 4], emissiveIntensity: .35 }), 0, .3)); return g; }
  return { slipper, yiayia, runner, tub, HOOD };
})();
