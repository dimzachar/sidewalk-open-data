// The rules. Two sides: 'run' (you sneak home, she hunts) and 'be' (you are Yiayia).
const GAME = (() => {
  const $ = id => document.getElementById(id), rnd = (a, b) => a + Math.random() * (b - a), clamp = (v, a, b) => Math.max(a, Math.min(b, v)), any = a => a[Math.random() * a.length | 0];
  const near = (a, b) => Math.hypot(a.x - b.x, a.z - b.z), ease = t => t * t * (3 - 2 * t);
  const store = { get(k, d) { try { return JSON.parse(localStorage.getItem('slipper.' + k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem('slipper.' + k, JSON.stringify(v)); } catch { /* private window */ } } };
  let lang = store.get('lang', (navigator.language || '').startsWith('el') ? 0 : 1);
  const T = (k, o = {}) => WORDS[k][lang].replace(/\{(\w+)\}/g, (_, n) => o[n]);
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, touch = matchMedia('(pointer: coarse)').matches;

  let gl;
  try { gl = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, powerPreference: 'high-performance' }); }
  catch { $('menu').querySelector('.sides').outerHTML = `<p><b>${T('noGl')}</b></p>`; texts(); return {}; }
  gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFSoftShadowMap; gl.autoClear = false;
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(70, 1, .2, 1500), faceCam = new THREE.PerspectiveCamera(30, 1.15, 1, 300); faceCam.layers.set(1);
  scene.fog = new THREE.Fog('#c7607a', 170, 760);
  const hemi = new THREE.HemisphereLight('#fff', '#fff', 1), sun = new THREE.DirectionalLight('#fff', 1); sun.position.set(85, 105, 45); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -92, right: 92, top: 92, bottom: -92, near: 10, far: 330 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .12;
  scene.add(hemi, sun); hemi.layers.enable(1); sun.layers.enable(1);
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1300, 24, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { a: { value: new THREE.Color() }, b: { value: new THREE.Color() }, k: { value: 0 } },
    vertexShader: 'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: 'varying vec3 p;uniform vec3 a,b;uniform float k;float h(vec3 q){return fract(sin(dot(q,vec3(12.9,78.2,37.7)))*43758.5);}void main(){float y=max(p.y,0.);vec3 c=mix(b,a,pow(y,.5));float s=step(.9992,h(floor(p*260.)))*(1.-k)*smoothstep(.1,.5,y);float g=pow(max(dot(p,normalize(vec3(70.,18.,-85.))),0.),24.);gl_FragColor=vec4(c+s*.8+g*vec3(.9,.55,.2)*(.25+k*.75),1.);\n#include <colorspace_fragment>\n}' })); scene.add(sky);
  const mix = (a, b, k) => new THREE.Color(a).lerp(new THREE.Color(b), k);
  function daylight(k) {
    sky.material.uniforms.a.value.copy(mix('#2a2160', '#5f8fd6', k)); sky.material.uniforms.b.value.copy(mix('#d8697f', '#ffd49a', k)); sky.material.uniforms.k.value = k;
    scene.fog.color.copy(mix('#a55a80', '#f6c79d', k)); hemi.color.copy(mix('#c3bdff', '#e6eeff', k)); hemi.groundColor.copy(mix('#a3789a', '#d9a88a', k)); hemi.intensity = 2.7 + k * .3; sun.color.copy(mix('#ffb59a', '#ffe0b0', k)); sun.intensity = 1.6 + k * 1.3;
  }

  // ---------- things that stay for every night
  const Y = People.yiayia(); scene.add(Y.g); Y.hold.position.set(0, -20, 0); Y.hold.rotation.set(Math.PI / 2, 0, Math.PI * .88); Y.hold.scale.setScalar(1.3);
  const yia = { A: 0, talk: 0, mood: 0, throwT: 9, nextStep: 0, stomp: 0 };
  const outline = new THREE.Shape(); outline.absellipse(0, 0, 3.5, 7, 0, Math.PI * 2);
  const flatMat = (c, o) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, depthWrite: false, fog: false });
  const print = (c, o) => { const g = new THREE.Group(), a = new THREE.Mesh(new THREE.ShapeGeometry(outline, 24).rotateX(-Math.PI / 2), flatMat(c, o)), b = new THREE.Mesh(new THREE.RingGeometry(.9, 1, 40).rotateX(-Math.PI / 2).scale(3.7, 1, 7.3), flatMat('#ff4a38', .9)); a.position.y = .1; b.position.y = .13; g.add(a, b); g.a = a; g.b = b; g.visible = false; scene.add(g); return g; };
  const slips = [0, 1].map(i => ({ i, m: People.slipper(), st: 'hand', t: 0, from: new THREE.Vector3(), aim: null, T: 1, wind: 0, shade: print('#150b22', .5) })); slips.forEach(s => scene.add(s.m));
  const aimMark = print('#ff6b52', .3); aimMark.a.material.depthTest = aimMark.b.material.depthTest = false; aimMark.renderOrder = 5;
  const lightT = new THREE.Object3D(); scene.add(lightT); const spot = new THREE.SpotLight('#fff0b0', 3.2, 0, .08, .35, 0); spot.target = lightT; scene.add(spot);
  const ray = new THREE.Mesh(new THREE.CylinderGeometry(.18, 1, 1, 28, 1, true).translate(0, -.5, 0), new THREE.MeshBasicMaterial({ color: '#ffe9a0', transparent: true, opacity: .1, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false })); scene.add(ray);
  const pool = new THREE.Mesh(new THREE.RingGeometry(7.2, 7.7, 48).rotateX(-Math.PI / 2), flatMat('#fff0a8', .55)); scene.add(pool); pool.position.y = .15;
  const beacon = c => { const m = new THREE.Mesh(new THREE.CylinderGeometry(.9, 1.3, 30, 14, 1, true).translate(0, 15, 0), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: .3, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, fog: false })); return m; };
  // what she sees of herself: sleeve, fist, slipper
  const mine = new THREE.Group(); { const s = People.slipper(); s.scale.setScalar(.075); s.rotation.set(1.15, 0, .15); s.position.set(0, .55, -.1); const a = new THREE.Mesh(new THREE.CapsuleGeometry(.23, 1.4, 6, 14), new THREE.MeshLambertMaterial({ color: '#a3344a' })), h = new THREE.Mesh(new THREE.SphereGeometry(.24, 16, 12), new THREE.MeshLambertMaterial({ color: '#f0b591' })); a.position.set(.12, -.95, .1); a.rotation.z = .15; mine.add(s, a, h); mine.slip = s; mine.traverse(o => { o.castShadow = o.receiveShadow = false; if (o.material) o.material.fog = false; }); cam.add(mine); scene.add(cam); }
  Y.g.traverse(o => { o.layers.enable(1); if (o.material) o.material.fog = false; }); slips.forEach(s => s.m.traverse(o => { o.layers.enable(1); if (o.material) o.material.fog = false; }));

  // dust, splinters and water
  const BITS = 420, bits = [], bitMesh = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1, 0), new THREE.MeshLambertMaterial(), BITS); bitMesh.frustumCulled = false; scene.add(bitMesh);
  const M = new THREE.Matrix4(), V = new THREE.Vector3(), V2 = new THREE.Vector3(), C = new THREE.Color(); for (let i = 0; i < BITS; i++) bitMesh.setColorAt(i, C.set('#fff'));
  let bitAt = 0;
  function puff(x, y, z, n, speed, colors, size = .8, up = 6) { for (let i = 0; i < n; i++) { const a = rnd(0, 6.283), v = rnd(.3, 1) * speed; bits[bitAt] = { x: x + Math.cos(a) * 1.5, y, z: z + Math.sin(a) * 1.5, vx: Math.cos(a) * v, vy: rnd(.3, 1) * up, vz: Math.sin(a) * v, s: size * rnd(.5, 1.2), t: 0, L: rnd(.5, 1.1) }; bitMesh.setColorAt(bitAt, C.set(any(colors))); bitAt = (bitAt + 1) % BITS; } bitMesh.instanceColor.needsUpdate = true; }
  function moveBits(dt) { for (let i = 0; i < BITS; i++) { const b = bits[i]; if (!b) { M.makeScale(0, 0, 0); } else { b.t += dt; b.vy -= 16 * dt; b.x += b.vx * dt; b.z += b.vz * dt; b.y = Math.max(.1, b.y + b.vy * dt); const k = b.s * Math.max(0, 1 - b.t / b.L); M.makeScale(k, k, k).setPosition(b.x, b.y, b.z); if (b.t > b.L) bits[i] = null; } bitMesh.setMatrixAt(i, M); } bitMesh.instanceMatrix.needsUpdate = true; }

  // Grandmothers always know: a mark over every runner that shows through the roofs.
  const dotGeo = new THREE.OctahedronGeometry(.72), dotMat = new THREE.MeshBasicMaterial({ color: '#ffc93c', transparent: true, depthTest: false, fog: false });

  // ---------- a night
  const G = { mode: 'menu', night: 1, time: 0, len: 100, score: 0, shake: 0, slow: 0, clock: 0 };
  let city, all = [], me = null, tubs = [], doors = [], drops = [], hints = [], beam = { x: 0, z: 0 }, brain = {}, keys = {}, look = { yaw: 0, up: .24, still: 9, dist: 9 }, mouse = { x: 0, y: 0 }, stick = null, locked = false, paused = false;

  function newCity(seed) {
    if (city) { scene.remove(city.group); city.group.traverse(o => { o.geometry?.dispose(); if (o.material) { o.material.map?.dispose(); o.material.dispose(); } }); }
    city = City.build(seed); scene.add(city.group);
    tubs.forEach(t => scene.remove(t.g)); tubs = []; doors.forEach(d => scene.remove(d.g)); drops.forEach(d => scene.remove(d.g)); drops = [];
    doors = city.doors.map(d => { const g = new THREE.Group(), frame = new THREE.Mesh(new THREE.BoxGeometry(3, 4.4, .3), new THREE.MeshLambertMaterial({ color: '#fff3dc' })), leaf = new THREE.Mesh(new THREE.BoxGeometry(2.2, 3.8, .4), new THREE.MeshBasicMaterial({ color: '#49c96b' })), mat = new THREE.Mesh(new THREE.BoxGeometry(3, .12, 1.6), new THREE.MeshLambertMaterial({ color: '#49c96b' })), light = beacon('#6bff7f'); frame.position.y = 2.2; leaf.position.y = 1.95; mat.position.set(0, .1, 1.3); light.position.z = 1.2; g.add(frame, leaf, mat, light); g.position.set(d.x, 0, d.z); g.rotation.y = d.r; g.position.x -= Math.sin(d.r) * 1.05; g.position.z -= Math.cos(d.r) * 1.05; scene.add(g); return { x: d.x, z: d.z, g, light }; });
  }
  function addTub() { let p; for (let i = 0; i < 30; i++) { p = city.openSpot(); if ((!me || near(p, me) > 24) && tubs.every(t => near(t, p) > 18) && !city.inside(p.x, p.z, 1.6) && city.cars.every(c => near(c, p) > 3)) break; } const g = People.tub(), light = beacon('#59c8ff'); g.scale.setScalar(1.9); const w = new THREE.Group(); w.add(g, light); w.position.set(p.x, 0, p.z); scene.add(w); tubs.push({ x: p.x, z: p.z, g: w, box: g, light }); }

  function start(mode, night = 1) {
    clearSay(); all.forEach(r => scene.remove(r.m.g));
    Object.assign(G, { mode, night, time: 0, score: G.keep || 0, shake: 0, slow: 0, over: 0, near: 0, dare: 0, hit: 0, home: 0, fury: 0, sinceFury: 0, bucket: 0, need: mode === 'run' ? Math.min(6, 2 + night) : 3, len: mode === 'run' ? 100 : 85 }); G.keep = 0; me = null; all = [];
    newCity(mode === 'menu' ? 5 : Math.random() * 1e9 | 0);
    const n = mode === 'run' ? 8 : mode === 'be' ? 9 + night : 8;
    for (let i = 0; i < n; i++) {
      const m = People.runner(i), p = i === 0 && mode === 'run' ? { x: -20.5, z: 34 } : city.alleySpot(), r = { i, m, x: p.x, z: p.z, y: 0, vx: 0, vz: 0, vy: 0, dir: 0, st: 'run', t: 0, lives: mode === 'be' ? 1 : i ? 2 : 3, tubs: 0, inv: 0, phase: rnd(0, 6), react: rnd(.3, .65) - Math.min(.2, night * .03), skill: mode === 'be' ? Math.min(.85, .28 + night * .1) : .6, late: mode === 'be' && i > 3 ? (i - 3) * 6 : 0, peek: 0, dive: 0, yell: 0, dares: 0, alley: 0, speed: mode === 'be' ? 7.2 + night * .3 : 7.6, stack: [] };
      m.g.scale.setScalar(mode === 'be' ? 1.7 : 1); scene.add(m.g); all.push(r); if (mode === 'be') { const dot = new THREE.Mesh(dotGeo, dotMat); dot.renderOrder = 6; dot.position.y = 5.2; m.g.add(dot); } if (r.late) m.g.visible = false;
    }
    if (mode === 'run') { me = all[0]; look = { yaw: Math.PI, up: .24, still: 9, dist: 9 }; }
    while (tubs.length < (mode === 'be' ? 9 : 7)) addTub();
    beam = { x: mode === 'run' ? -12 : 0, z: -30 }; brain = { wait: mode === 'run' ? 2.2 : 1, pick: 0, goal: { x: 0, z: 0 }, seen: 0, who: null, mad: null, madT: 0, chat: 1.2, bucket: 6 };
    yia.A = mode === 'run' ? Math.PI + .12 : mode === 'menu' ? Math.PI : 0; yia.mood = 0; slips.forEach(s => { s.st = 'hand'; s.t = 0; s.shade.visible = false; });
    Y.g.visible = mode !== 'be'; mine.visible = mode === 'be'; aimMark.visible = false; yia.throwT = 9;
    hints = night > 1 ? [] : mode === 'run' ? [[.6, 'hint1', 5], [7, 'hint2', 5.5], [15, 'hint3', 5], [27, 'hint4', 5]] : mode === 'be' ? [[.6, 'hintY1', 5], [9, 'hintY2', 5.5], [18, 'hintY3', 5]] : [];
    $('menu').hidden = mode !== 'menu'; $('hud').hidden = mode === 'menu'; $('panel').hidden = true; $('touch').hidden = !touch || mode === 'menu'; $('cool').hidden = mode !== 'be'; $('hint').hidden = true; $('cam').hidden = mode !== 'run'; $('mark').hidden = true; $('eye').hidden = true;
    $('tL').hidden = $('tR').hidden = mode !== 'be'; $('tB').textContent = T(mode === 'be' ? 'bucket' : 'shout'); $('tA').textContent = T('diveB'); $('tA').hidden = mode === 'be'; $('tB').className = mode === 'be' ? 'solo' : ''; $('alarm').style.opacity = 0; paused = false; keys = {};
    Sound.music(mode !== 'menu'); Sound.heat(0); if (mode !== 'menu') pop(T('night', { n: night }), null, 'slap', 1.3);
    size();
  }

  // ---------- speech and big words
  const says = [];
  function clearSay() { says.forEach(s => s.el.remove()); says.length = 0; }
  function put(cls, text, where, life) { const el = document.createElement('div'), s = document.createElement('span'); el.className = cls; s.textContent = text; el.append(s); $('hud').append(el); const o = { el, where, life, t: 0, cls }; says.push(o); return o; }
  const pop = (text, where, cls = '', life = 1) => put('pop ' + cls, text, where, life);
  function speak(r, list) { says.filter(s => s.r === r).forEach(s => { s.life = 0; }); put('say', any(LINES[list])[lang], () => V.set(r.x, r.y + 4.2, r.z), 1.7).r = r; }
  function yell(list, anger = .3) { if (G.mode === 'menu') return; const line = any(LINES[list])[lang]; yia.talk = 1.4; Sound.babble(Math.min(9, 2 + line.length / 4 | 0), anger); says.filter(s => s.r === yia).forEach(s => { s.life = 0; }); put('say big', line, G.mode === 'be' ? 'low' : 'cam', 2).r = yia; }
  function moveSay(dt) {
    const w = innerWidth, h = innerHeight;
    for (let i = says.length - 1; i >= 0; i--) {
      const s = says[i]; s.t += dt; if (s.t >= s.life) { s.el.remove(); says.splice(i, 1); continue; }
      let x = w / 2, y = h * .32, on = true;
      if (s.where === 'cam') { x = w - 150 - Math.min(110, w * .1); y = faceBox().h + 92; } else if (s.where === 'low') { x = w / 2; y = h - 110; } else if (s.where) { const p = (typeof s.where === 'function' ? s.where() : V.copy(s.where)).project(cam); on = p.z < 1; x = (p.x + 1) / 2 * w; y = (1 - p.y) / 2 * h; }
      if (s.cls.startsWith('pop')) y -= s.t * 40;
      if (s.cls !== 'say') { const half = s.el.firstChild.offsetWidth / 2 + 8; x = clamp(x, half, Math.max(half, w - half)); }
      const k = s.t < .12 ? .4 + s.t * 7 : s.t < .2 ? 1.24 - (s.t - .12) * 3 : 1;
      s.el.style.transform = `translate(${x}px,${y}px) scale(${k})`; s.el.style.opacity = on ? Math.min(1, (s.life - s.t) * 4) : 0;
    }
  }

  // ---------- the slipper
  const local = (a, r) => { const dx = r.x - a.x, dz = r.z - a.z, c = Math.cos(a.yaw), s = Math.sin(a.yaw); return [dx * c - dz * s, dx * s + dz * c]; };
  const ready = () => slips.find(s => s.st === 'hand' && (s.i === 0 || G.fury > 0));
  function toss(s, aim, wind, fly) { s.st = 'wind'; s.t = 0; s.aim = aim; s.wind = wind; s.T = fly; s.age = 0; yia.throwT = 0; yia.wind = wind; Sound.throw(); }
  function handAt(v) { if (G.mode === 'be') return v.set(1.6, -1.1, -4).applyMatrix4(cam.matrixWorld); return Y.hold.getWorldPosition(v); }
  function moveSlip(s, dt) {
    s.t += dt; s.age = (s.age || 0) + dt; const m = s.m, sh = s.shade; m.visible = !(G.mode === 'be' && (s.st === 'hand' || s.st === 'wind')) && !(s.i && s.st === 'hand');
    if (s.st === 'hand' || s.st === 'wind') { if (G.mode !== 'be') { Y.hold.updateWorldMatrix(true, false); Y.hold.matrixWorld.decompose(m.position, m.quaternion, m.scale); } }
    if (s.st === 'wind' && s.t >= s.wind) { s.st = 'fly'; s.t = 0; handAt(s.from); m.scale.setScalar(1); Sound.whistle(s.T); }
    if (s.st === 'fly') {
      const p = Math.min(1, s.t / s.T), a = s.aim; m.position.set(s.from.x + (a.x - s.from.x) * p, s.from.y + (a.y - s.from.y) * p * p + Math.sin(p * Math.PI) * 16, s.from.z + (a.z - s.from.z) * p);
      const q = Math.pow(1 - p, 1.5); m.rotation.set(q * 9, a.yaw + q * 3, 0); if (G.mode === 'be') m.scale.setScalar(.12 + .88 * Math.min(1, p * 2.2));
      if (p >= 1) { s.st = 'down'; s.t = 0; m.scale.setScalar(1); land(s); }
    }
    if (s.st === 'down') { const k = Math.exp(-s.t * 9) * Math.sin(s.t * 40) * .25; m.scale.set(1 + k, 1 - k * 1.6, 1 + k); if (s.aim.y) m.rotation.z = Math.sin(s.t * 30) * .12 * Math.exp(-s.t * 4); if (s.t > (G.fury > 0 ? .25 : .5)) { s.st = 'back'; s.t = 0; s.from.copy(m.position); } }
    if (s.st === 'back') { const L = G.fury > 0 ? .3 : .6, p = Math.min(1, s.t / L); handAt(V); m.position.lerpVectors(s.from, V, ease(p)); m.position.y += Math.sin(p * Math.PI) * 10; m.rotation.set(-p * 8, m.rotation.y, 0); if (G.mode === 'be') m.scale.setScalar(1 - .88 * p); if (p >= 1) { s.st = 'hand'; s.t = 0; } }
    const flying = s.st === 'wind' || s.st === 'fly'; sh.visible = flying;
    if (flying) { const p = clamp(s.age / (s.wind + s.T), 0, 1); sh.position.set(s.aim.x, 0, s.aim.z); sh.rotation.y = s.aim.yaw; sh.a.scale.setScalar(.35 + .65 * p); sh.a.material.opacity = .25 + p * .5; sh.b.scale.setScalar(1 + (1 - p) * 1.3); sh.b.material.opacity = s.aim.y ? .25 : .35 + p * .65; }
  }
  function land(s) {
    const a = s.aim, d = G.mode === 'run' ? near(a, me) : 60; G.shake = Math.max(G.shake, clamp(1.7 - d / 55, .25, 1.7)); Sound.slap(clamp(1.3 - d / 90, .35, 1.2));
    puff(a.x, a.y + .4, a.z, 34, 17, ['#fff3dc', '#e6cdb0', '#cdb0a0'], 1.3, 7); const where = new THREE.Vector3(a.x, a.y + 5, a.z);
    if (a.y) { if (G.mode === 'be' || G.mode === 'run' && d < 11) pop(T('nofit'), where, 'good', 1.2); if (G.mode === 'run' && d < 11) Sound.near(); Math.random() < .4 && yell('miss'); return; }
    for (const c of [...city.cars, ...city.trees]) { const [u, v] = local(a, c); if (!c.flat && Math.abs(u) < 4 && Math.abs(v) < 7.6) { c.flat = 1; c.g.scale.set(1.25, .13, 1.15); Sound.crunch(); puff(c.x, 1, c.z, 9, 12, ['#ffc93c', '#8b8794', '#d8432f'], .5, 11); } }
    for (const b of city.bins) { const x = near(b, a); if (x < 11) b.v = { x: (b.x - a.x) / x * 16, y: rnd(10, 19), z: (b.z - a.z) / x * 16, r: rnd(5, 14) }; }
    let hits = 0; says.filter(o => o.dive).forEach(o => { o.life = 0; });
    for (const r of all) {
      if (r.late || r.st === 'home' || r.st === 'out' || r.st === 'flat') continue; const [u, v] = local(a, r);
      if (Math.abs(u) < 3.7 && Math.abs(v) < 7.2 && r.y < 1.6 && !(r.inv > 0)) { hits++; squash(r); }
      else if (Math.abs(u) < 8 && Math.abs(v) < 11.5) { const l = near(r, a) || 1; r.st = 'fling'; r.t = 0; r.vx = (r.x - a.x) / l * 15; r.vz = (r.z - a.z) / l * 15; r.vy = 11; if (r === me) { G.near++; G.score += 50; G.slow = .3; Sound.near(); pop(T('near') + ' +50', null, 'good', 1.1); } }
    }
    if (hits) { pop(T(hits > 2 ? 'slap3' : hits > 1 ? 'slap2' : 'slap'), where, 'slap', 1.1); if (Math.random() < .7) yell('hit', .1); if (G.mode === 'be') { G.score += 100 * hits * hits; pop('+' + 100 * hits * hits, new THREE.Vector3(a.x + Math.sin(yia.A) * 13, 0, a.z + Math.cos(yia.A) * 13), 'good', 1.3); } } else if (Math.random() < .3) yell('miss');
  }
  function squash(r) {
    r.st = 'flat'; r.t = 0; r.vx = r.vz = 0; r.y = 0; r.lives--; r.dares = 0; G.hit += G.mode === 'be'; r.m.g.rotation.x = 0;
    if (r.tubs) { r.tubs--; const g = r.stack.pop(); r.m.stack.remove(g); if (r === me) { Sound.drop(); pop(T('drop'), null, '', 1.4); } }
    if (Math.random() < .7 || r === me) setTimeout(() => { if (r.st === 'flat') speak(r, 'flat'); }, 500);
    if (G.mode === 'be' && ++G.sinceFury >= 3) { G.sinceFury = 0; G.fury = 7; pop(T('fury'), null, 'blue', 1.6); Sound.home(); }
  }

  // ---------- the bucket: it clears out an alley
  const blob = new THREE.IcosahedronGeometry(3.6, 2), wet = new THREE.MeshLambertMaterial({ color: '#58c6f2', transparent: true, opacity: .85 });
  function pour(x, z, wait = .55) { const g = new THREE.Mesh(blob, wet), ring = new THREE.Mesh(new THREE.CircleGeometry(9, 36).rotateX(-Math.PI / 2), flatMat('#4fc4f5', .3)); g.position.set(x, 90, z); ring.position.set(x, .12, z); scene.add(g, ring); drops.push({ g, ring, x, z, t: 0, wait }); Sound.whistle(wait); }
  function moveDrops(dt) {
    for (let i = drops.length - 1; i >= 0; i--) {
      const d = drops[i]; d.t += dt; const p = d.t / d.wait;
      if (p < 1) { d.g.position.y = 90 * (1 - p * p); d.g.scale.set(1, 1.3, 1); }
      else if (!d.done) { d.done = 1; d.g.visible = false; Sound.splash(); G.shake = Math.max(G.shake, .35); puff(d.x, 1, d.z, 70, 15, ['#58c6f2', '#a8e8ff', '#ffffff'], .8, 12); pop(T('splash'), new THREE.Vector3(d.x, 5, d.z), 'blue'); d.ring.material.opacity = .65; for (const r of all) if (!r.late && r.st === 'run' || r.st === 'dive') if (near(r, d) < 10.5) { r.st = 'wash'; r.t = 0; r.dry = 0; } }
      else { d.ring.scale.setScalar(1 + (p - 1) * .15); d.ring.material.opacity = Math.max(0, .65 - (d.t - d.wait) * .5); if (d.t > d.wait + 1.4) { scene.remove(d.g, d.ring); d.ring.geometry.dispose(); d.ring.material.dispose(); drops.splice(i, 1); } }
    }
  }

  // ---------- runners
  function taunt(r) { if (r.yell > 0 || r.st !== 'run') return; r.yell = 3.5; speak(r, 'taunt'); if (r === me) Sound.shout(); brain.mad = r; brain.madT = 3.2; if (r === me) { r.dares = 4; setTimeout(() => G.mode === 'run' && yell('mad', 1), 550); yia.mood = 1; } }
  function dive(r, x, z) { if (r.dive > 0 || r.st !== 'run') return; const l = Math.hypot(x, z) || 1; r.st = 'dive'; r.t = 0; r.dive = 1; r.vx = x / l * 21; r.vz = z / l * 21; if (r === me) Sound.dive(); puff(r.x, .3, r.z, 5, 4, ['#fff3dc'], .4, 2); }
  function think(r, dt) {
    const out = { x: 0, z: 0 };
    if (Math.random() < dt * .02 && r.yell <= 0) taunt(r);
    for (const s of slips) if ((s.st === 'wind' || s.st === 'fly') && !s.aim.y && s.age > r.react) {
      const a = s.aim, [u, v] = local(a, r); if (Math.abs(u) > 4.6 || Math.abs(v) > 8.2) continue;
      if (r.judged !== a) { r.judged = a; r.wise = Math.random() < r.skill; } if (!r.wise) { if (Math.random() < dt * 3 && r.yell <= 0) { r.yell = 2; put('say', ['Παναγίτσα μου!', 'Oh no no no!'][lang], () => V.set(r.x, r.y + 4.2, r.z), 1); } continue; }
      let k = Math.sign(u) || 1; const c = Math.cos(a.yaw), n = Math.sin(a.yaw), room = d => !city.inside(r.x + c * d, r.z - n * d, .7); if (!room(k * 4)) k = -k;
      out.x = c * k; out.z = -n * k; if (s.wind + s.T - s.age < .5) dive(r, out.x, out.z); return out;
    }
    if (!r.way || r.goal?.gone || r.wi >= r.way.length) {
      r.goal = r.tubs >= (r === me ? G.need : 3) || !tubs.length ? r === me ? G.door : any(doors) : tubs.slice().sort((a, b) => near(a, r) - near(b, r))[Math.random() * Math.min(3, tubs.length) | 0]; r.way = city.path(r.x, r.z, r.goal.x, r.goal.z, 2.4); r.way.push({ x: r.goal.x, z: r.goal.z }); r.wi = 1;
    }
    const w = r.way[r.wi]; if (!w) return out; if (near(r, w) < 1.1) { r.wi++; r.peek = 0; return think1(r); }
    const ahead = near(r, w) < 5 && !city.isAlley(w.x, w.z) && city.isAlley(r.x, r.z);
    if (ahead && near(beam, w) < 14 && r.peek < 2.2) { r.peek += dt; r.look = Math.atan2(beam.x - r.x, beam.z - r.z); return out; }
    r.slowT = (r.slowT || 0) + dt; if (r.slowT > 1) { if (r.px !== undefined && Math.hypot(r.x - r.px, r.z - r.pz) < 1.2 && !r.peek) { r.way = null; r.nudge = .5; r.na = rnd(0, 6.28); } r.px = r.x; r.pz = r.z; r.slowT = 0; }
    if (r.nudge > 0) { r.nudge -= dt; return { x: Math.cos(r.na), z: Math.sin(r.na) }; }
    return think1(r);
  }
  function think1(r) { const w = r.way?.[r.wi]; if (!w) return { x: 0, z: 0 }; const l = near(r, w) || 1; return { x: (w.x - r.x) / l, z: (w.z - r.z) / l }; }
  function collide(r) {
    const R = .75;
    for (const b of city.boxes) { const px = clamp(r.x, b.x0, b.x1), pz = clamp(r.z, b.z0, b.z1), dx = r.x - px, dz = r.z - pz, d = Math.hypot(dx, dz); if (d >= R) continue; if (d > 1e-5) { r.x = px + dx / d * R; r.z = pz + dz / d * R; } else { const e = [[r.x - b.x0, -1, 0], [b.x1 - r.x, 1, 0], [r.z - b.z0, 0, -1], [b.z1 - r.z, 0, 1]].sort((p, q) => p[0] - q[0])[0]; r.x += e[1] * (e[0] + R); r.z += e[2] * (e[0] + R); } }
    if (r.y < 1.5) for (const c of city.cars) if (!c.flat) { const s = Math.sin(c.turn), k = Math.cos(c.turn); for (const o of [-1.1, 1.1]) { const x = c.x + s * o, z = c.z + k * o, dx = r.x - x, dz = r.z - z, d = Math.hypot(dx, dz); if (d < 1.75 && d > 1e-4) { r.x = x + dx / d * 1.75; r.z = z + dz / d * 1.75; } } }
    r.x = clamp(r.x, -63, 63); r.z = clamp(r.z, -63, 63);
  }
  function moveRunner(r, dt) {
    if (r.late > 0) { r.late -= dt; if (r.late <= 0) { r.late = 0; r.m.g.visible = true; } else return; }
    if (r.st === 'home') { r.t += dt; r.m.g.scale.multiplyScalar(Math.max(0, 1 - dt * 6)); if (r.t > .6) r.m.g.visible = false; return; }
    r.t += dt; r.inv = Math.max(0, r.inv - dt); r.dive -= dt; r.yell -= dt; const b = r.m.body, m = r.m, big = G.mode === 'be' ? 1.7 : 1; let wish = { x: 0, z: 0 };
    if (r.dares > 0) { r.dares -= dt; if (r.dares <= 0) { G.dare++; G.score += 100; pop(T('dare') + ' +100', null, 'good', 1.1); Sound.tub(); } }
    if (r.st === 'run') {
      wish = r === me ? steer() : think(r, dt); if (r.st === 'run') {
        const v = r === me ? 10.2 : r.speed * (r.wise && r.judged ? 1.05 : 1), k = Math.min(1, dt * 12); r.vx += (wish.x * v - r.vx) * k; r.vz += (wish.z * v - r.vz) * k;
      }
    } else if (r.st === 'dive') { if (r.t > .3) { r.vx *= 1 - dt * 7; r.vz *= 1 - dt * 7; } if (r.t > .5) { r.st = 'run'; } }
    else if (r.st === 'fling') { r.vy -= 30 * dt; r.y += r.vy * dt; if (r.y <= 0 && r.vy < 0) { r.y = 0; if (r.vy < -8) { r.vy *= -.35; r.vx *= .5; r.vz *= .5; } else { r.vy = 0; r.vx = r.vz = 0; if (r.t > 1) r.st = 'run'; } } }
    else if (r.st === 'wash') { const o = city.toOpen(r.x, r.z); if (o.n > 0) { const l = near(r, o) || 1; r.vx += ((o.x - r.x) / l * 15 - r.vx) * dt * 10; r.vz += ((o.z - r.z) / l * 15 - r.vz) * dt * 10; } else r.dry += dt; if (r.dry > .5 || r.t > 4) { r.st = 'run'; r.way = null; } }
    else if (r.st === 'flat') {
      if (r.t > 1.5) { if (r.lives > 0) { r.st = 'run'; r.inv = 2; r.way = null; r.y = 0; Sound.pop(); b.rotation.set(0, 0, 0); } else if (r !== me) { r.st = 'out'; r.t = 0; r.vx = rnd(-3, 3); r.vz = rnd(-3, 3); } }
    } else if (r.st === 'out') { r.y += (2 + r.t * 9) * dt; r.x += Math.sin(r.t * 3) * 5 * dt; m.g.position.set(r.x, r.y, r.z); m.g.rotation.set(Math.sin(r.t * 4) * .7, r.t * 2, Math.cos(r.t * 3) * .6); if (r.y > 80) m.g.visible = false; return; }
    r.x += r.vx * dt; r.z += r.vz * dt; if (r.st !== 'flat') collide(r);
    // pick up and go home
    if (r.st === 'run' || r.st === 'dive') {
      const need = r === me ? G.need : 3;
      if (r.tubs < need) for (const t of tubs) if (near(t, r) < 2.2) { t.gone = 1; scene.remove(t.g); tubs.splice(tubs.indexOf(t), 1); r.tubs++; const g = People.tub(); g.position.y = r.stack.length * .66 + .1; m.stack.add(g); r.stack.push(g); if (r === me) { Sound.tub(); G.score += 100; pop(T('tub') + ' +100', null, 'good'); if (r.tubs >= need) { G.door = doors.slice().sort((p, q) => near(q, r) - near(p, r))[Math.random() * 2 | 0]; hint('hintHome', 5); } } addTub(); break; }
      if (r.tubs >= need) for (const d of doors) if ((r !== me || d === G.door) && near(d, r) < 2.6) { r.st = 'home'; r.t = 0; G.home++; pop(T('homeIn'), new THREE.Vector3(d.x, 5, d.z), r === me ? 'slap' : 'good', 1.2); if (r === me) { Sound.home(); G.score += 500 + Math.round(G.len - G.time) * 5 + r.lives * 100; finish('won'); } break; }
    }
    // the body follows
    const v = Math.hypot(r.vx, r.vz), run = clamp(v / 8, 0, 1.2); r.phase += dt * (4 + v * 1.7);
    const face = v > .8 ? Math.atan2(r.vx, r.vz) : r.look ?? r.dir; r.look = null; let turn = face - r.dir; turn = Math.atan2(Math.sin(turn), Math.cos(turn)); r.dir += turn * Math.min(1, dt * 14);
    m.g.position.set(r.x, r.y, r.z); m.g.rotation.set(0, r.dir, 0); const w = Math.sin(r.phase), scared = r === me ? slips.some(s => s.st === 'fly' && near(s.aim, r) < 13) : brain.who === r || r.judged && slips.some(s => s.aim === r.judged && s.st === 'fly');
    let sx = 1, sy = 1 + Math.sin(r.phase * 2) * .04 * run, tip = run * .16, spin = 0, lift = Math.abs(w) * .18 * run;
    m.legs[0].rotation.x = w * 1.1 * run; m.legs[1].rotation.x = -w * 1.1 * run; if (scared) { m.arms[0].rotation.set(Math.PI - .3 + w * .4, 0, -.35); m.arms[1].rotation.set(Math.PI - .3 - w * .4, 0, .35); } else { m.arms[0].rotation.set(-w * 1.1 * run, 0, -.18); m.arms[1].rotation.set(w * 1.1 * run, 0, .18); }
    if (r.yell > 2.2 && !scared) { m.arms[0].rotation.set(-2.6, 0, -.7 + Math.sin(r.phase * 5 + G.clock * 20) * .4); m.arms[1].rotation.set(-2.6, 0, .7 - Math.sin(G.clock * 20) * .4); }
    m.mouth.scale.set(scared ? 2.6 : 1.5, scared ? 3 : 1, .5);
    if (r.st === 'dive') { tip = 1.45; lift = .5 * Math.sin(Math.min(1, r.t / .5) * Math.PI); m.arms[0].rotation.set(Math.PI, 0, 0); m.arms[1].rotation.set(Math.PI, 0, 0); }
    if (r.st === 'fling') { spin = r.t * 11; if (r.y <= .01) spin = Math.PI / 2; }
    if (r.st === 'wash') { tip = -1.1; m.g.rotation.y += r.t * 12; lift = .25; if (Math.random() < dt * 20) puff(r.x, .4, r.z, 2, 4, ['#a8e8ff', '#fff'], .4, 4); }
    if (r.st === 'flat') { const k = r.t < 1.25 || r.lives <= 0 ? 0 : (r.t - 1.25) * 4; sx = 1.9 - k * .9; sy = .05 + k * .95; tip = 0; lift = .02; m.arms[0].rotation.set(0, 0, -1.5); m.arms[1].rotation.set(0, 0, 1.5); }
    b.rotation.x = r.st === 'fling' ? spin : tip; b.position.y = lift + (r.st === 'fling' ? .8 : 0); if (r.st === 'fling') b.position.y -= Math.cos(spin) * .8;
    m.g.scale.set(sx * big, sy * big, sx * big); m.g.visible = !(r.inv > 0 && r.st === 'run' && Math.sin(G.clock * 30) > .3);
    m.stack.rotation.z = Math.sin(G.clock * 7 + r.i) * .06 * (1 + run); m.stack.rotation.x = -tip * .4;
  }
  function steer() {
    if (G.mode !== 'run') return { x: 0, z: 0 }; if (api.auto) return think(me, .02);
    let f = (keys.KeyW || keys.ArrowUp ? 1 : 0) - (keys.KeyS || keys.ArrowDown ? 1 : 0), s = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0); if (stick) { s += stick.x; f -= stick.y; }
    const l = Math.hypot(f, s); if (l < .15) return { x: 0, z: 0 }; const k = Math.max(1, l), a = look.yaw, c = Math.cos(a), n = Math.sin(a); return { x: (n * f - c * s) / k, z: (c * f + n * s) / k };
  }

  // ---------- Yiayia, when the computer plays her
  function hunt(dt) {
    const B = brain, lvl = G.night, live = all.filter(r => !r.late && (r.st === 'run' || r.st === 'dive' || r.st === 'wash') && !(r.inv > .4)); B.wait -= dt; B.pick -= dt; B.madT -= dt; B.chat -= dt; B.bucket -= dt; yia.mood = Math.max(0, yia.mood - dt * .18); G.fury -= dt; if (!live.length) return;
    let who = null; const head = V2.set(Math.sin(yia.A) * 88, 74, Math.cos(yia.A) * 88);
    const visible = r => near(r, beam) < 8.2 && city.sees(head.x, head.y, head.z, r.x, 1.6, r.z);
    if (B.madT > 0 && live.includes(B.mad)) who = B.mad; else if (B.who && live.includes(B.who) && visible(B.who)) who = B.who; else who = live.filter(visible).sort((a, b) => (b === me) - (a === me))[0] || null;
    if (who) {
      B.goal = { x: who.x, z: who.z }; const see = visible(who); if (who !== B.who) { B.who = who; B.seen = 0; if (see && who === me) { Sound.seen(); if (Math.random() < .5) yell('seen', .6); } }
      if (see || B.madT > 0 && near(beam, who) < 6) B.seen += dt; const s = ready();
      if (B.seen > Math.max(.22, .6 - lvl * .07) && B.wait <= 0 && s) {
        const wind = .42, fly = Math.max(.72, 1.2 - lvl * .08), lead = (wind + fly) * (who === me ? rnd(.35, 1.02) : rnd(.2, .95)), v = who.st === 'dive' ? .4 : 1; const x = clamp(who.x + who.vx * lead * v, -60, 60), z = clamp(who.z + who.vz * lead * v, -60, 60);
        toss(s, city.fit(x, z, yia.A + Math.PI), wind, fly); B.wait = Math.max(.25, 1.5 - lvl * .16); B.seen = .1; if (lvl >= 3 && Math.random() < .25 && G.fury <= 0) { G.fury = 5; if (G.mode === 'run') pop(T('fury'), null, 'blue', 1.6); }
      }
    } else { B.who = null; B.seen = 0; if (B.pick <= 0) { const r = me && live.includes(me) && (Math.random() < .68 || G.time < 9) ? me : any(live), e = 9 - Math.min(4, lvl); B.goal = { x: r.x + rnd(-e, e), z: r.z + rnd(-e, e) }; B.pick = rnd(1.3, 2.6); if (B.chat <= 0) { yell('look', .15); B.chat = rnd(6, 10); } } }
    const d = near(B.goal, beam), sp = Math.min(d * 4, 23 + lvl * 2.5 + (B.madT > 0 ? 18 : 0)); if (d > .1) { beam.x += (B.goal.x - beam.x) / d * sp * dt; beam.z += (B.goal.z - beam.z) / d * sp * dt; }
    if (me && G.mode === 'run') { me.alley = city.isAlley(me.x, me.z) ? me.alley + dt : 0; if (me.alley > 7 && B.bucket <= 0 && me.st === 'run') { B.bucket = 9; me.alley = 0; yell('wash', .7); pour(me.x, me.z, 1.1); } }
    if (Math.hypot(beam.x, beam.z) > 12) walkTo(Math.atan2(beam.x, beam.z), dt, .3 + lvl * .02);
  }
  function walkTo(A, dt, speed) { let d = A - yia.A; d = Math.atan2(Math.sin(d), Math.cos(d)); if (Math.abs(d) > .12) step(Math.sign(d) * speed * dt); else yia.go = 0; }
  function step(da) { yia.A += da; yia.go = 1; yia.nextStep += Math.abs(da); if (yia.nextStep > .19) { yia.nextStep = 0; yia.side = !yia.side; yia.stomp = 1; Sound.thud(G.mode === 'be' ? .7 : .5); G.shake = Math.max(G.shake, G.mode === 'be' ? .12 : .16); } }
  function pose(dt) {
    const g = Y.g, t = G.clock; g.position.set(Math.sin(yia.A) * 104, 0, Math.cos(yia.A) * 104); g.rotation.y = yia.A + Math.PI; yia.stomp *= 1 - Math.min(1, dt * 5); g.rotation.z = (yia.side ? 1 : -1) * yia.stomp * .035; g.position.y = yia.stomp * 1.2;
    Y.torso.rotation.x = .24 + Math.sin(t * 1.3) * .015; const dx = beam.x - g.position.x, dz = beam.z - g.position.z, s = Math.sin(g.rotation.y), c = Math.cos(g.rotation.y), side = dx * c - dz * s, far = dx * s + dz * c;
    const ry = clamp(Math.atan2(side, far), -.8, .8); Y.head.rotation.y += (ry - Y.head.rotation.y) * Math.min(1, dt * 8); Y.head.rotation.x = clamp(Math.atan2(72, Math.hypot(side, far)) - .5, 0, .75); Y.torso.rotation.y = ry * .3;
    yia.throwT += dt; const w = yia.wind || .4; let a = -2.75 + Math.sin(t * 2.2) * .09, f = -.35; if (yia.throwT < w) { const k = ease(yia.throwT / w); a = -2.75 - k * .75; f = -.35 - k * .9; } else if (yia.throwT < w + .22) { const k = (yia.throwT - w) / .22; a = -3.5 + k * 2.5; f = -1.25 + k * 1.2; Y.torso.rotation.x += k * .2; } else if (yia.throwT < w + 1) { const k = ease((yia.throwT - w - .22) / .78); a = -1 - k * 1.75; f = -.05 - k * .3; Y.torso.rotation.x += (1 - k) * .2; }
    Y.right.a.rotation.set(a, 0, -.22); Y.right.f.rotation.x = f; yia.talk -= dt; const wag = yia.talk > 0; const L = Y.left; const k = Math.min(1, dt * 8), to = (o, p, v) => { o[p] += (v - o[p]) * k; };
    to(L.a.rotation, 'x', wag ? -1.35 : -.25); to(L.a.rotation, 'z', wag ? .15 : .75); to(L.f.rotation, 'x', wag ? -1.3 : -.4); to(L.f.rotation, 'z', wag ? Math.sin(t * 16) * .35 : -1.25);
    const open = wag ? .6 + Math.abs(Math.sin(t * 21)) * 2 : .45, mad = Math.max(yia.mood, brain.who === me && me ? .7 : 0, yia.throwT < 1 ? .8 : 0); Y.mouth.scale.set(2.4 - open * .25, open, 1); Y.brows.forEach((b, i) => { b.rotation.z = (i ? 1 : -1) * (.05 + mad * .5); b.position.y = 5.2 - mad * 1.1; }); Y.eyes.forEach((e, i) => { e.position.x = (i ? 1 : -1) * 3.1 + clamp(side / 70, -1, 1); e.position.y = 1.1 + mad * .3; });
  }
  function shine() {
    const be = G.mode === 'be'; if (be) V.setFromMatrixPosition(cam.matrixWorld); else { Y.head.updateWorldMatrix(true, false); V.set(0, 1.6, 9.5).applyMatrix4(Y.head.matrixWorld); }
    lightT.position.set(beam.x, 0, beam.z); spot.position.copy(V); const d = V.distanceTo(lightT.position); spot.angle = Math.atan(8 / d); ray.visible = !be; ray.position.copy(V); ray.scale.set(7.6, d, 7.6); ray.quaternion.setFromUnitVectors(V2.set(0, -1, 0), V.set(beam.x, 0, beam.z).sub(ray.position).normalize()); pool.position.x = beam.x; pool.position.z = beam.z; pool.visible = !be;
  }

  // ---------- when you are Yiayia
  const caster = new THREE.Raycaster(), floor = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hitP = new THREE.Vector3();
  function command(dt) {
    const s = (keys.KeyD || keys.ArrowRight ? 1 : 0) - (keys.KeyA || keys.ArrowLeft ? 1 : 0); if (s) step(s * dt * .95);
    G.fury -= dt; G.bucket = Math.max(0, G.bucket - dt); caster.setFromCamera(mouse, cam); if (caster.ray.intersectPlane(floor, hitP)) { beam.x = clamp(hitP.x, -62, 62); beam.z = clamp(hitP.z, -62, 62); }
    const a = G.aim = city.fit(beam.x, beam.z, yia.A + Math.PI); aimMark.visible = true; aimMark.position.set(a.x, 0, a.z); aimMark.rotation.y = a.yaw; const ok = !a.y, on = !!ready(); aimMark.a.material.color.set(ok ? '#ff6b52' : '#8d8496'); aimMark.b.material.color.set(ok ? '#ff4a38' : '#cfc6d8'); aimMark.a.material.opacity = on ? .42 : .14; aimMark.b.material.opacity = on ? 1 : .35;
    yia.throwT += dt;
  }
  function click() { if (G.mode !== 'be' || G.over || paused) return; const s = ready(); if (s && G.aim) toss(s, { ...G.aim }, .1, .72); }
  function bucket() { if (G.mode !== 'be' || G.over || paused || G.bucket > 0) return; G.bucket = 6; pour(beam.x, beam.z); if (Math.random() < .6) yell('wash', .4); }

  // ---------- the camera
  const camAt = new THREE.Vector3(), camTo = new THREE.Vector3();
  function film(dt) {
    if (G.mode === 'be') {
      const s = Math.sin(yia.A), c = Math.cos(yia.A); cam.fov = 41; V.set(s * 84, 78, c * 84); const x = clamp(mouse.x, -1, 1) * 24, y = clamp(mouse.y, -1, 1) * 24; V2.set(c * x - s * (y - 6), 0, -s * x - c * (y - 6)); camTo.lerp(V2, Math.min(1, dt * 3)); cam.position.copy(V); cam.lookAt(camTo);
      const k = yia.throwT; mine.position.set(1.35, -1.12 + (k < .3 ? -.5 * Math.sin(k / .3 * Math.PI) : 0) + Math.sin(G.clock * 2) * .02, -3.1); mine.rotation.x = k < .3 ? -Math.sin(k / .3 * Math.PI) * .9 : 0; const s0 = slips[0].st; mine.slip.visible = s0 === 'hand' || s0 === 'wind' || G.fury > 0 && slips[1].st === 'hand'; const fit = Math.min(1, cam.aspect / 1.4); mine.position.x *= fit;
    } else if (G.mode === 'menu') { const a = yia.A + .3 + Math.sin(G.clock * .12) * .12, s = Math.sin(a), c = Math.cos(a), wide = cam.aspect > 1; cam.fov = 60; camAt.set(-s * 26, 21, -c * 26); cam.position.lerp(camAt, G.clock < .1 ? 1 : Math.min(1, dt)); V.set(Math.sin(yia.A) * 104, wide ? 44 : 62, Math.cos(yia.A) * 104); if (wide) { V.x += Math.cos(yia.A) * 36; V.z -= Math.sin(yia.A) * 36; } cam.lookAt(V); }
    else {
      look.still += dt; const r = me; if (!locked && look.still > 1 && r.st === 'run' && Math.hypot(r.vx, r.vz) > 5) { let d = Math.atan2(r.vx, r.vz) - look.yaw; d = Math.atan2(Math.sin(d), Math.cos(d)); if (Math.abs(d) < 2.4) look.yaw += d * Math.min(1, dt * 1.7); }
      const flat = r.st === 'flat', up = flat ? Math.max(.75, look.up) : look.up, s = Math.sin(look.yaw), c = Math.cos(look.yaw), D = flat ? 15 : 9; let d = D; const hx = -s * Math.cos(up), hy = Math.sin(up), hz = -c * Math.cos(up);
      for (let q = 1; q <= D; q += .4) { const b = city.inside(r.x + hx * q, r.z + hz * q, .35); if (b && 2.9 + hy * q < b.h + .8) { d = Math.max(1.6, q - .5); break; } }
      look.dist += (d - look.dist) * Math.min(1, dt * (d < look.dist ? 18 : 4)); const q = look.dist, lift = (D - q) * .16; camAt.set(r.x + hx * q, 2.9 + hy * q + lift + r.y * .5, r.z + hz * q); cam.position.lerp(camAt, G.time < .05 ? 1 : Math.min(1, dt * 16)); cam.fov = 70 + clamp(Math.hypot(r.vx, r.vz) - 10, 0, 10) * .7; cam.lookAt(cam.position.x - hx * 10, cam.position.y - hy * 10 + 1.7, cam.position.z - hz * 10);
    }
    if (G.shake > .01) { const k = G.shake * G.shake * (calm ? .15 : 1) * (G.mode === 'be' ? .5 : .42); cam.position.x += rnd(-k, k); cam.position.y += rnd(-k, k); cam.position.z += rnd(-k, k); G.shake *= Math.exp(-dt * 5); }
    cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  }

  // ---------- one step of the clock
  function tick(raw) {
    if (paused) return; const real = Math.min(.05, raw); G.slow -= real; const dt = real * (G.slow > 0 ? .3 : 1); G.clock += dt;
    if (G.mode !== 'menu') { G.time += dt; if (G.over) { G.over -= real; if (G.over <= 0) { G.over = 0; panel(); return; } } }
    else if (all.every(r => r.st === 'home' || r.st === 'out')) { const c = G.clock; start('menu'); G.clock = c; }
    if (G.mode === 'be') command(dt); else hunt(dt);
    slips.forEach(s => moveSlip(s, dt)); moveDrops(dt); all.forEach(r => moveRunner(r, dt)); moveBits(dt);
    for (const b of city.bins) if (b.v) { const g = b.g; b.v.y -= 28 * dt; g.position.x += b.v.x * dt; g.position.y += b.v.y * dt; g.position.z += b.v.z * dt; g.rotation.x += b.v.r * dt; if (g.position.y < 0) { g.position.y = 0; if (b.v.y < -9) b.v.y *= -.4; else { b.v = null; g.rotation.x = Math.PI / 2; g.position.y = .5; } } }
    tubs.forEach(t => { t.box.position.y = 1.5 + Math.sin(G.clock * 3 + t.x) * .25; t.box.rotation.y += dt * 1.6; t.light.visible = G.mode === 'run' && me.tubs < G.need; }); doors.forEach(d => { d.light.visible = G.mode === 'be' || G.mode === 'run' && G.door === d && me.tubs >= G.need; });
    if (G.mode !== 'be') pose(dt); daylight(G.mode === 'menu' ? .12 : clamp(G.time / G.len, 0, 1) ** 1.5); film(real); shine(); hud(dt);
    if (G.over || G.mode === 'menu' || G.done) return;
    if (G.mode === 'run') { if (me.lives <= 0 && me.st === 'flat') { finish('lost'); } else if (G.time > G.len) finish('dawn'); }
    else if (all.every(r => r.st === 'home' || r.st === 'out' || r.st === 'flat' && r.lives <= 0) || G.time > G.len) finish(G.hit >= goal() ? 'won' : 'lost');
  }
  const goal = () => Math.ceil(all.length * Math.min(.8, .45 + G.night * .05));
  function finish(how) { if (G.done) return; G.done = how; G.over = how === 'won' ? 1.5 : 1.9; if (how !== 'won') Sound.lose(); else if (G.mode === 'be') Sound.home(); }
  function panel() {
    const run = G.mode === 'run', won = G.done === 'won', best = store.get('best.' + G.mode, 0), top = G.score > best; if (top) store.set('best.' + G.mode, G.score); if (document.pointerLockElement) document.exitPointerLock(); Sound.music(false);
    const p = $('panel'), mode = G.mode, night = G.night; p.innerHTML = '<h2></h2><p><strong></strong><span></span></p><p></p><div class="go"></div>'; p.querySelector('h2').textContent = T(run ? { won: 'wonRun', lost: 'lostRun', dawn: 'dawnRun' }[G.done] : won ? 'winY' : 'loseY'); p.querySelector('strong').textContent = G.score.toLocaleString(lang ? 'en' : 'el'); p.querySelector('span').textContent = top ? T('newBest') : T('best', { n: best.toLocaleString(lang ? 'en' : 'el') }); p.querySelectorAll('p')[1].textContent = run ? T('sumRun', { t: me.tubs, c: G.near, d: G.dare, n: G.need }) : T('sumY', { a: G.hit, b: all.length, c: goal() });
    const add = (k, f) => { const b = document.createElement('button'); b.textContent = T(k); b.onclick = f; p.lastChild.append(b); }; if (won) add('next', () => { G.keep = G.score; begin(mode, night + 1); }); else add('again', () => begin(mode, night)); add('swap', () => begin(run ? 'be' : 'run')); add('menu', () => begin('menu')); p.hidden = false; $('eye').hidden = $('mark').hidden = $('hint').hidden = true; paused = true; if (!touch) p.querySelector('button').focus();
  }
  function begin(mode, night = 1) { G.done = null; G.door = null; if (mode !== 'run' && document.pointerLockElement) document.exitPointerLock(); Sound.start(); start(mode, night); if (mode === 'run' && !touch) grab(); $('view').focus?.(); }
  function pause(on) { if (G.mode === 'menu' || G.done || on === paused) return; paused = on; const p = $('panel'); p.hidden = !on; Sound.music(!on); if (on) { if (document.pointerLockElement) document.exitPointerLock(); p.innerHTML = '<h2></h2><p></p><div class="go"><button></button><button></button></div>'; p.querySelector('h2').textContent = T('paused'); p.querySelector('p').textContent = T(G.mode === 'run' ? 'runKeys' : 'beKeys'); const [a, b] = p.querySelectorAll('button'); a.textContent = T('resume'); b.textContent = T('menu'); a.onclick = () => { pause(false); if (G.mode === 'run' && !touch) grab(); }; b.onclick = () => begin('menu'); } }

  // ---------- what stands on the screen
  function hint(k, life) { const h = $('hint'); h.textContent = T(k); h.hidden = false; G.hintEnd = G.time + life; }
  let seenStats = '';
  function hud(dt) {
    moveSay(dt); if (G.mode === 'menu') return;
    if (hints[0] && G.time > hints[0][0]) { const [, k, l] = hints.shift(); if (!(touch && k === 'hint3')) hint(k, l); } if (G.time > G.hintEnd) $('hint').hidden = true;
    const run = G.mode === 'run', out = all.filter(r => r.st !== 'home' && r.st !== 'out' && r.st !== 'flat').length, html = run ? `<div class="row">${[0, 1, 2].map(i => `<b class="heart${i < me.lives ? '' : ' off'}">♥</b>`).join('')}</div><div class="row">${Array.from({ length: G.need }, (_, i) => `<i class="tub${i < me.tubs ? '' : ' off'}"></i>`).join('')}</div><div id="score">${G.score}</div>` : `<div id="score">${G.score}</div><div>${T('caught', { n: G.hit + ' / ' + goal() })}</div><div>${T('got', { n: G.home })}</div><div>${T('left', { n: out })}</div>`; if (html !== seenStats) { seenStats = html; $('stats').innerHTML = html; }
    $('sun').style.left = clamp(G.time / G.len, 0, 1) * 100 + '%'; Sound.heat(run ? G.time / G.len * .5 + (brain.who === me ? .5 : 0) : G.time / G.len * .6 + (G.fury > 0 ? .4 : 0));
    if (!run) { const s = slips[0], bars = $('cool').querySelectorAll('i'); $('c1').textContent = T('slipper'); $('c2').textContent = T('bucket'); const done = { hand: 1, wind: 0, fly: s.t / s.T * .4, down: .5, back: .5 + s.t }[s.st]; bars[0].style.transform = `scaleX(${G.fury > 0 ? 1 : clamp(done, 0, 1)})`; bars[1].style.transform = `scaleX(${1 - G.bucket / 6})`; return; }
    const seen = brain.who === me && !G.done && me.st !== 'flat'; $('eye').hidden = !seen; if (seen) $('eye').textContent = T('seen'); $('cam').classList.toggle('mad', seen);
    let danger = 0; for (const s of slips) if ((s.st === 'wind' || s.st === 'fly') && !s.aim.y) { const [u, v] = local(s.aim, me); if (Math.abs(u) < 4.2 && Math.abs(v) < 7.7) danger = Math.max(danger, .3 + s.age / (s.wind + s.T) * .7); } if (danger > .5 && me.st === 'run' && !G.warned) { G.warned = 1; pop(T('dive'), null, 'slap', .6).dive = 1; } if (!danger) G.warned = 0; $('alarm').style.opacity = me.st === 'flat' ? 0 : danger;
    const mark = $('mark'), t = me.tubs >= G.need ? G.door : tubs.slice().sort((a, b) => near(a, me) - near(b, me))[0]; mark.hidden = !t || !!G.done; if (t) { const w = innerWidth, h = innerHeight, p = V.set(t.x, 3, t.z).project(cam); let x = p.x, y = p.y; if (p.z > 1) { x = -x; y = -1; const k = Math.max(Math.abs(x), .01); if (k < 1) x /= k; } x = clamp(x, -.88, .88); y = clamp(y, -.62, .6); mark.style.transform = `translate(${(x + 1) / 2 * w}px,${(1 - y) / 2 * h}px)`; mark.className = me.tubs >= G.need ? 'home' : ''; mark.lastElementChild.textContent = Math.round(near(t, me)) + ' m'; }
  }
  const faceBox = () => { const w = Math.round(clamp(innerWidth * .17, 118, 230)); return { w, h: Math.round(w * .87) }; };
  function size() { const w = innerWidth, h = innerHeight; gl.setPixelRatio(Math.min(devicePixelRatio || 1, G.low ? 1 : 1.75)); gl.setSize(w, h, false); cam.aspect = w / h; const f = faceBox(), c = $('cam').style; c.width = f.w + 10 + 'px'; c.height = f.h + 10 + 'px'; }
  function draw() {
    const w = innerWidth, h = innerHeight; gl.setViewport(0, 0, w, h); gl.setScissorTest(false); gl.clear(); gl.shadowMap.autoUpdate = true; gl.render(scene, cam);
    if (G.mode === 'run') { const f = faceBox(), x = w - 21 - f.w, y = h - 21 - f.h; Y.torso.updateWorldMatrix(true, true); faceCam.position.set(3, 27.5, 52).applyMatrix4(Y.torso.matrixWorld); faceCam.lookAt(V.set(-1.5, 27, 0).applyMatrix4(Y.torso.matrixWorld)); faceCam.updateMatrixWorld(); gl.setScissorTest(true); gl.setScissor(x, y, f.w, f.h); gl.setViewport(x, y, f.w, f.h); gl.setClearColor(brain.who === me ? '#ff6b52' : '#7c5fb0'); gl.clear(); gl.shadowMap.autoUpdate = false; const fog = scene.fog; gl.render(scene, faceCam); scene.fog = fog; gl.setScissorTest(false); gl.setClearColor('#2b1d3f'); }
  }

  // ---------- hands on the controls
  const canvas = $('view'); canvas.tabIndex = -1;
  function grab() { try { const p = canvas.requestPointerLock?.(); p?.catch?.(() => {}); } catch { /* the camera then follows by itself */ } }
  document.addEventListener('pointerlockchange', () => { const was = locked; locked = document.pointerLockElement === canvas; if (was && !locked && G.mode === 'run' && !G.done && !paused) pause(true); });
  addEventListener('keydown', e => {
    if (e.code === 'KeyM') { Sound.toggle(); return; } if (G.mode === 'menu' || G.done) return; if (e.code === 'KeyP' || e.code === 'Escape') { pause(!paused); return; } if (paused) return;
    if (/^(Arrow|Space|Key[WASDFE])/.test(e.code)) e.preventDefault(); if (e.repeat) return; keys[e.code] = true;
    if (e.code === 'Space') { if (G.mode === 'be') bucket(); else { const s = steer(); dive(me, s.x || s.z ? s.x : Math.sin(me.dir), s.x || s.z ? s.z : Math.cos(me.dir)); } } if ((e.code === 'KeyF' || e.code === 'KeyE') && G.mode === 'run') taunt(me);
  });
  addEventListener('keyup', e => { keys[e.code] = false; }); addEventListener('blur', () => { keys = {}; });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(true); });
  const aimAt = e => { mouse.x = e.clientX / innerWidth * 2 - 1; mouse.y = 1 - e.clientY / innerHeight * 2; }, turn = (x, y) => { look.yaw -= x * .0026; look.up = clamp(look.up + y * .002, -.12, 1.15); look.still = 0; };
  let drag = null;
  canvas.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse') { if (G.mode === 'be') { aimAt(e); command(0); click(); } else if (G.mode === 'run') { if (e.clientX < innerWidth / 2 && !stick) { stick = { id: e.pointerId, x0: e.clientX, y0: e.clientY, x: 0, y: 0 }; $('stick').hidden = false; $('stick').style.left = e.clientX + 'px'; $('stick').style.top = e.clientY + 'px'; } else drag = { id: e.pointerId, x: e.clientX, y: e.clientY }; } return; }
    if (G.mode === 'be') { aimAt(e); if (e.button === 0) click(); if (e.button === 2) bucket(); } else if (G.mode === 'run' && !paused && !locked) grab();
  });
  addEventListener('pointermove', e => {
    if (e.pointerType === 'mouse') { if (G.mode === 'be') aimAt(e); else if (G.mode === 'run' && !paused && Math.abs(e.movementX) < 300) turn(e.movementX, e.movementY); return; }
    if (stick?.id === e.pointerId) { const x = (e.clientX - stick.x0) / 50, y = (e.clientY - stick.y0) / 50, l = Math.max(1, Math.hypot(x, y)); stick.x = x / l; stick.y = y / l; $('stick').firstChild.style.transform = `translate(${stick.x * 32}px,${stick.y * 32}px)`; } else if (drag?.id === e.pointerId) { turn((e.clientX - drag.x) * 2.4, (e.clientY - drag.y) * 2); drag.x = e.clientX; drag.y = e.clientY; } else if (G.mode === 'be') aimAt(e);
  });
  for (const k of ['pointerup', 'pointercancel']) addEventListener(k, e => { if (stick?.id === e.pointerId) { stick = null; $('stick').hidden = true; } if (drag?.id === e.pointerId) drag = null; });
  addEventListener('contextmenu', e => e.preventDefault()); addEventListener('resize', size);
  const press = (id, code) => { $(id).onpointerdown = e => { e.preventDefault(); dispatchEvent(new KeyboardEvent('keydown', { code })); }; for (const k of ['onpointerup', 'onpointercancel', 'onpointerleave']) $(id)[k] = () => dispatchEvent(new KeyboardEvent('keyup', { code })); }; press('tL', 'KeyA'); press('tR', 'KeyD'); press('tA', 'Space'); $('tB').onpointerdown = e => { e.preventDefault(); dispatchEvent(new KeyboardEvent('keydown', { code: G.mode === 'be' ? 'Space' : 'KeyF' })); };
  function texts() { document.documentElement.lang = lang ? 'en' : 'el'; document.title = WORDS.title[lang]; document.querySelectorAll('[data-t]').forEach(e => { e.textContent = T(e.dataset.t); }); $('lang').textContent = lang ? 'Ελληνικά' : 'English'; }
  $('lang').onclick = () => { lang = 1 - lang; store.set('lang', lang); texts(); }; $('goRun').onclick = () => begin('run'); $('goBe').onclick = () => begin('be');

  texts(); start('menu');
  let last = performance.now(), slowFrames = 0; const api = { G, tick, draw, begin, keys: () => keys, all: () => all, me: () => me, city: () => city, slips, brain: () => brain, beam: () => beam, doors: () => doors, tubs: () => tubs, look: () => look, mouse, click, bucket, taunt, dive, near, yia, panel, manual: false };
  (function loop(now) { requestAnimationFrame(loop); if (api.manual) return; const dt = (now - last) / 1000 || 0; last = now; if (dt > .034 && dt < .3) { if (++slowFrames === 90 && !G.low) { G.low = 1; sun.shadow.mapSize.set(1024, 1024); sun.shadow.map?.dispose(); sun.shadow.map = null; size(); } } else slowFrames = Math.max(0, slowFrames - 1); tick(dt); if (!paused || G.mode === 'menu') draw(); })(last);
  return api;
})();
