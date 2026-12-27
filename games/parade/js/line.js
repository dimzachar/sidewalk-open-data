// One leader and the people behind. The same code moves the player and the computer's lines.
import { ROOM } from './world.js';

export const GAP = 1.25; // metres between two people
const FIRST = 1.7;
export const MOST = 90;
const SQUEEZE = [4, 8]; // on no sidewalk, and on one under 1 m, somebody is squeezed off every so many metres

export class Line {
  constructor(world, { e = 0, s = 5, dir = 1, side = 1, name = '', colour = 0, kinds = [] } = {}) {
    Object.assign(this, { world, e, s, dir, side, name, colour, kinds: [...kinds], want: null, next: null, squeeze: 0, crossed: 0, cuts: {}, age: 0, peak: kinds.length, inside: 0 });
    this.lat = world.off(this.edge, side);
    const p = world.point(this.edge, s, this.lat);
    this.x = p.x; this.z = p.z;
    this.trail = [{ x: p.x, z: p.z }, ...Array.from({ length: 24 }, (_, i) => ({ x: p.x - p.dx * dir * i * 0.5, z: p.z - p.dz * dir * i * 0.5 }))];
    this.fx = p.dx * dir; this.fz = p.dz * dir;
  }
  get edge() { return this.world.edges[this.e]; }
  get cls() { return this.edge.cls[this.side]; }
  get left() { return this.dir > 0 ? this.edge.len - this.s : this.s; }
  get speed() { return 10.6 - Math.min(2.4, this.kinds.length * 0.045); }
  heading() { const p = this.world.point(this.edge, this.s, 0); return { x: p.dx * this.dir, z: p.dz * this.dir }; }

  // point where you want to go: behind you turns round, to the side crosses the street, and the next corner follows
  steer(x, z) {
    const l = Math.hypot(x, z) || 1, h = this.heading();
    x /= l; z /= l;
    const along = x * h.x + z * h.z, right = -x * h.z + z * h.x;
    this.want = { x, z };
    if (along < -0.72) { this.turnBack(); return 'back'; }
    if (Math.abs(right) > 0.5 && this.left > 15 && !this.next) return this.cross((right > 0) === this.dir > 0 ? 1 : 0) ? 'cross' : 'turn';
    return 'turn';
  }
  turnBack() { this.dir = -this.dir; this.next = null; this.inside = 0; }
  cross(side) {
    if (side === this.side || this.crossed > 0) return false;
    this.side = side; this.crossed = 0.8; this.inside = 0;
    return true;
  }
  exits() {
    const n = this.dir > 0 ? this.edge.b : this.edge.a;
    return this.world.nodes[n].out.filter((o) => o.e !== this.e);
  }
  exitWay(o) {
    const f = this.world.edges[o.e], d = Math.min(18, f.len), p = this.world.point(f, o.dir > 0 ? 0 : f.len, 0), q = this.world.point(f, o.dir > 0 ? d : f.len - d, 0), l = Math.hypot(q.x - p.x, q.z - p.z) || 1;
    return { x: (q.x - p.x) / l, z: (q.z - p.z) / l };
  }
  pick() {
    const w = this.want || this.heading();
    let best = null, top = -9;
    for (const o of this.exits()) {
      const v = this.exitWay(o), h = this.heading(), score = v.x * w.x + v.z * w.z + 0.05 * (v.x * h.x + v.z * h.z);
      if (score > top) { top = score; best = o; }
    }
    return best;
  }
  sideAfter(o) { return this.dir === o.dir ? this.side : 1 - this.side; }

  move(dt) {
    this.age += dt;
    this.crossed = Math.max(0, this.crossed - dt);
    this.turned = false;
    for (const k in this.cuts) if ((this.cuts[k] -= dt) <= 0) delete this.cuts[k];
    const step = this.speed * dt;
    this.s += step * this.dir;
    this.inside += step;
    if (this.left < 10 && !this.next) {
      const o = this.choose ? this.choose(this) : this.pick(), side = this.sideAfter(o), f = this.world.edges[o.e];
      const [past, from] = this.world.corner(this.edge, this.dir, this.side, f, o.dir, side);
      this.next = { ...o, side, past, from };
    }
    for (let guard = 0; this.next && this.left < -this.next.past && guard < 4; guard++) {
      const { e, dir, side, from } = this.next, f = this.world.edges[e], over = -this.next.past - this.left;
      Object.assign(this, { e, dir, side, next: null, inside: 0, turned: true });
      this.s = dir > 0 ? from + over : f.len - from - over;
      this.lat = this.world.off(f, side);
    }
    const goal = this.world.off(this.edge, this.side);
    this.lat += Math.max(-9 * dt, Math.min(9 * dt, goal - this.lat));
    const t = this.world.point(this.edge, this.s, this.lat), dx = t.x - this.x, dz = t.z - this.z, d = Math.hypot(dx, dz), go = Math.min(d, step * 2.3);
    if (d > 0.001) { this.x += (dx / d) * go; this.z += (dz / d) * go; }
    this.remember();
  }
  remember() {
    const a = this.trail[0], d = Math.hypot(this.x - a.x, this.z - a.z);
    if (d > 0.03) { this.fx = (this.x - a.x) / d; this.fz = (this.z - a.z) / d; }
    if (d >= 0.45) {
      this.trail.unshift({ x: this.x, z: this.z });
      const most = Math.ceil((FIRST + (this.kinds.length + 3) * GAP) / 0.45) + 20;
      if (this.trail.length > most) this.trail.length = most;
    }
  }
  // where everybody is: [{x, z, fx, fz}], the first right behind the leader
  places() {
    const out = [], n = this.kinds.length;
    let need = FIRST, walked = 0, px = this.x, pz = this.z;
    for (const q of this.trail) {
      const d = Math.hypot(q.x - px, q.z - pz);
      while (d > 0 && walked + d >= need && out.length < n) {
        const t = (need - walked) / d;
        out.push({ x: px + (q.x - px) * t, z: pz + (q.z - pz) * t, fx: (px - q.x) / d, fz: (pz - q.z) / d });
        need += GAP;
      }
      if (out.length >= n) break;
      walked += d; px = q.x; pz = q.z;
    }
    while (out.length < n) out.push({ x: px, z: pz, fx: this.fx, fz: this.fz });
    return out;
  }
  join(kind) {
    if (this.kinds.length >= MOST) return false;
    this.kinds.push(kind);
    this.peak = Math.max(this.peak, this.kinds.length);
    return true;
  }
  // takes people out and says where they stood
  drop(list) {
    const at = this.places(), out = list.map((i) => ({ k: this.kinds[i], x: at[i].x, z: at[i].z }));
    this.kinds = this.kinds.filter((_, i) => !list.includes(i));
    return out;
  }
  // the narrow sidewalk: whoever needs the most room, among those already in the street
  squeezed(dt) {
    if (this.cls > 1 || this.crossed > 0) { this.squeeze = 0; return []; }
    this.squeeze += this.speed * dt;
    if (this.squeeze < SQUEEZE[this.cls]) return [];
    this.squeeze = 0;
    const n = Math.min(this.kinds.length, Math.floor((this.inside - FIRST) / GAP));
    let worst = -1;
    for (let i = 0; i < n; i++) if (worst < 0 || ROOM[this.kinds[i]] > ROOM[this.kinds[worst]]) worst = i;
    return worst < 0 ? [] : this.drop([worst]);
  }
  // another leader walks into the line: a few people go off
  cutBy(who, x, z) {
    if (this.cuts[who] || this.age < 4 || this.kinds.length < 3) return [];
    const i = this.places().findIndex((p, k) => k > 1 && Math.hypot(p.x - x, p.z - z) < 1.3);
    if (i < 0) return [];
    this.cuts[who] = 7;
    const n = Math.min(4, Math.ceil(this.kinds.length * 0.2), this.kinds.length - i);
    return this.drop(Array.from({ length: n }, (_, k) => i + k));
  }
  pack() {
    const tr = [], every = Math.max(8, Math.ceil(this.trail.length / 22));
    for (let i = every; i < this.trail.length; i += every) tr.push(Math.round(this.trail[i].x * 5), Math.round(this.trail[i].z * 5));
    return { n: this.name, c: this.colour, x: Math.round(this.x * 10), z: Math.round(this.z * 10), e: this.e, s: Math.round(this.s * 10), d: this.dir, i: this.side, k: this.kinds.join(''), t: tr, p: this.peak };
  }
}

// A line that somebody else moves. It is only shown, and becomes a real one when its owner leaves
const num = (v, most = 1e5) => (Number.isFinite(v) ? Math.max(-most, Math.min(most, v)) : 0);
export class Shadow {
  constructor(world, state) { this.world = world; this.trail = null; this.set(state); this.x = this.tx; this.z = this.tz; }
  set(q) {
    const text = String(q.k ?? '').slice(0, MOST).replace(/[^0-7]/g, '');
    this.state = q;
    this.name = String(q.n ?? '').slice(0, 14);
    this.colour = Math.abs(Math.round(num(q.c))) % 8;
    this.kinds = [...text].map(Number);
    this.peak = Math.min(MOST, num(q.p));
    const x = num(q.x) / 10, z = num(q.z) / 10;
    if (x !== this.tx || z !== this.tz) { this.tx = x; this.tz = z; }
    if (!this.trail || Math.hypot(this.x - x, this.z - z) > 25) {
      const t = Array.isArray(q.t) ? q.t.slice(0, 60) : [];
      this.trail = [{ x, z }];
      for (let i = 0; i + 1 < t.length; i += 2) this.trail.push({ x: num(t[i]) / 5, z: num(t[i + 1]) / 5 });
      this.x = x; this.z = z; this.fx = 0; this.fz = 1;
    }
  }
  move(dt) {
    const k = Math.min(1, dt * 9);
    this.x += (this.tx - this.x) * k; this.z += (this.tz - this.z) * k;
    this.remember();
  }
  real() {
    const q = this.state, e = Math.round(num(q.e)), edge = this.world.edges[e];
    if (!edge) return null;
    const l = new Line(this.world, { e, s: Math.max(0, Math.min(edge.len, num(q.s) / 10)), dir: q.d < 0 ? -1 : 1, side: q.i ? 1 : 0, name: this.name, colour: this.colour, kinds: this.kinds });
    Object.assign(l, { x: this.x, z: this.z, trail: this.trail, peak: this.peak, age: 10 });
    return l;
  }
}
Shadow.prototype.places = Line.prototype.places;
Shadow.prototype.remember = Line.prototype.remember;

// The computer's lines look at the sidewalks and choose, with mistakes
const WORTH = [-1.6, -1.1, 0.25, 1, 1, 0];
export function brain(line, skill = 0.6) {
  const seen = [];
  line.choose = (l) => {
    let best = null, top = -99;
    for (const o of l.exits()) {
      const f = l.world.edges[o.e], a = WORTH[f.cls[l.sideAfter(o)]], b = WORTH[f.cls[1 - l.sideAfter(o)]] - 0.15;
      const score = Math.max(a, b) * Math.min(1, f.len / 60) * skill + Math.random() * 1.1 - (seen.includes(o.e) ? 0.9 : 0);
      if (score > top) { top = score; best = o; }
    }
    seen.unshift(best.e); seen.length = Math.min(seen.length, 7);
    l.think = 0.5 + Math.random() * 1.4;
    return best;
  };
  line.tick = (dt) => {
    if (line.think > 0 && (line.think -= dt) <= 0 && line.left > 16) {
      const c = line.edge.cls;
      if (WORTH[c[1 - line.side]] > WORTH[line.cls] && Math.random() < 0.35 + skill * 0.5) line.cross(1 - line.side);
    }
  };
  return line;
}
