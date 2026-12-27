// One neighbourhood with everybody in it. Each player's page moves its own line and answers for the people
// who were squeezed out of it. The page with the first id also moves the computer's lines.
import { Line, Shadow, brain } from './line.js';
import { hash } from './world.js';

export const LENGTH = 120; // seconds
const TABLE = 6; // lines in a round: friends first, the computer fills up
const REACH = 5, STAY = 14;

export class Round {
  // tell(what, details) reports what happened to the player's own line
  constructor(world, link, player, bots, tell) {
    Object.assign(this, { world, link, player, names: bots, tell, shadows: new Map(), bots: [], drops: [], taken: new Map(), grabs: [], got: [], serial: 1, clock: 0, send: 0, over: false, lost: {} });
    this.number = 1 + Math.floor(Math.random() * 99999); this.time = 0;
    const first = this.fresh().find((p) => p.state.on);
    if (first) this.follow(first.state);
    this.me = this.start(player, 4);
    this.manage();
  }
  fresh() { return (this.link?.peers() ?? []).filter((p) => p.age < 5); }
  follow(q) {
    this.number = Math.max(1, Math.min(1e6, Math.round(+q.r) || 1));
    this.time = Math.max(0, Math.min(LENGTH, +q.at || 0));
  }
  start({ name, colour }, count) {
    const w = this.world, others = [...this.bots, ...this.shadows.values(), ...(this.me ? [this.me] : [])];
    let best = null, top = -1;
    for (let k = 0; k < 30; k++) {
      const e = w.edges[Math.floor(Math.random() * w.edges.length)], side = Math.random() < 0.5 ? 0 : 1;
      if (e.len < 38 || (e.cls[side] !== 3 && e.cls[side] !== 4)) continue;
      const p = w.point(e, e.len * 0.3, 0), far = Math.min(150, ...others.map((o) => Math.hypot(o.x - p.x, o.z - p.z))) - Math.hypot(p.x, p.z) * 0.2;
      if (far > top) { top = far; best = { e: e.i, side, s: e.len * 0.3 }; }
    }
    best ??= { e: w.edges.reduce((a, b) => (b.len > a.len ? b : a)).i, side: 1, s: 12 };
    return new Line(w, { ...best, dir: 1, name, colour, kinds: Array.from({ length: count }, () => Math.floor(Math.random() * 8)) });
  }
  get host() {
    const ids = this.fresh().filter((p) => p.state.on).map((p) => p.id);
    return !this.link || ids.every((id) => this.link.me < id);
  }
  colour(used) { return [0, 1, 2, 3, 4, 5, 6, 7].find((c) => !used.includes(c)) ?? 7; }
  manage() {
    // two friends who started at the same moment: the one with the first id keeps the round
    const other = this.fresh().filter((p) => p.state.on && p.state.r !== this.number && p.id < this.link.me).sort((a, b) => (a.id < b.id ? -1 : 1))[0];
    if (other) { this.follow(other.state); this.taken.clear(); this.drops = []; }
    // one colour each: the first id keeps it, and the computer's lines give way
    const friends = this.fresh().filter((p) => p.state.on), theirs = friends.map((p) => p.state.l?.c);
    if (friends.some((p) => p.state.l?.c === this.me.colour && p.id < this.link.me)) this.me.colour = this.colour(theirs);
    if (this.time > LENGTH - 3) return;
    if (!this.host) { this.bots = []; return; }
    const people = [...theirs, this.me.colour];
    this.bots.forEach((b, i) => { const used = [...people, ...this.bots.slice(0, i).map((o) => o.colour)]; if (used.includes(b.colour)) b.colour = this.colour(used); });
    const need = Math.max(0, TABLE - 1 - friends.length);
    while (this.bots.length > need) this.bots.pop();
    if (this.bots.length < need) {
      // take over from a host that left, before new ones start
      for (const [id, s] of this.shadows) if (s.bot && this.bots.length < need) {
        const l = s.real();
        if (l) this.bots.push(brain(l, 0.4 + Math.random() * 0.5));
        this.shadows.delete(id);
      }
      while (this.bots.length < need) {
        const used = [this.me, ...this.bots].map((l) => l?.name), name = this.names.find((n) => !used.includes(n)) ?? '…';
        const colour = this.colour([this.me, ...this.bots, ...this.shadows.values()].map((l) => l?.colour));
        this.bots.push(brain(this.start({ name, colour }, 4), 0.2 + this.bots.length * 0.1));
      }
    }
  }
  listen() {
    const here = new Set(), me = this.link?.me;
    for (const { id, state } of this.fresh()) {
      if (!state.on || state.r !== this.number) continue;
      const lines = [[id, state.l, false], ...(Array.isArray(state.b) ? state.b.slice(0, TABLE) : []).map((b, i) => [id + '/' + i, b, true])];
      for (const [key, l, bot] of lines) {
        if (!l || typeof l !== 'object') continue;
        here.add(key);
        const s = this.shadows.get(key);
        if (s) s.set(l); else this.shadows.set(key, Object.assign(new Shadow(this.world, l), { bot }));
      }
      for (const k of (Array.isArray(state.w) ? state.w : []).slice(0, 60)) if (this.world.slots[k] && !this.taken.has(k)) this.taken.set(k, this.world.epochEnd(this.world.slots[k], this.time, this.number));
      for (const g of (Array.isArray(state.g) ? state.g : []).slice(0, 40)) {
        const [who, n] = String(g).split('/');
        if (who === me) this.drops = this.drops.filter((d) => d.id !== +n);
        this.hidden.set(String(g), this.time + 4);
      }
    }
    for (const [id, s] of this.shadows) if (!here.has(id) && (s.gone = (s.gone || 0) + 1) > 20) this.shadows.delete(id); else if (here.has(id)) s.gone = 0;
  }
  hidden = new Map();
  // everybody who was squeezed off and still stands there: ours and the others'
  stranded() {
    const out = this.drops.map((d) => ({ ...d, key: (this.link?.me ?? 'me') + '/' + d.id, own: true, age: this.time - d.at }));
    for (const { id, state } of this.fresh()) if (state.on && state.r === this.number && Array.isArray(state.d))
      for (const d of state.d.slice(0, 40)) if (Array.isArray(d)) out.push({ key: id + '/' + d[0], x: +d[1] / 10 || 0, z: +d[2] / 10 || 0, k: Math.abs(d[3] | 0) % 8, age: +d[4] || 0 });
    return out.filter((d) => !this.hidden.has(d.key));
  }
  // lines with an id: { id, line, mine, bot }
  lines() {
    return [{ id: 'me', line: this.me, mine: true }, ...this.bots.map((line, i) => ({ id: 'bot' + i, line, bot: true })), ...[...this.shadows].map(([id, line]) => ({ id, line, bot: line.bot }))];
  }
  leave(list, by) { for (const d of list) this.drops.push({ ...d, id: this.serial++, at: this.time, by }); }

  step(dt) {
    this.time += dt;
    this.listen();
    if (this.time > LENGTH) {
      if (!this.over) { this.over = true; this.publish(); this.tell('over', { board: this.board() }); }
      return;
    }
    if ((this.clock += dt) > 1) { this.clock = 0; this.manage(); }
    for (const [k, t] of this.taken) if (t < this.time) this.taken.delete(k);
    for (const [k, t] of this.hidden) if (t < this.time) this.hidden.delete(k);
    this.grabs = this.grabs.filter((g) => g.t > this.time - 3);
    this.got = this.got.filter((g) => g.t > this.time - 5);
    this.drops = this.drops.filter((d) => d.at > this.time - STAY).slice(-34);

    const own = [this.me, ...this.bots];
    for (const l of own) { l.tick?.(dt); l.move(dt); }
    for (const s of this.shadows.values()) s.move(dt);

    const loose = this.stranded(), all = this.lines();
    for (const l of own) {
      const me = l === this.me;
      const off = l.squeezed(dt);
      if (off.length) {
        this.leave(off, l);
        if (me) {
          const e = l.edge, k = e.name || '?', r = (this.lost[k] ??= { name: e.name, n: 0, cls: l.cls, edge: e });
          r.n += off.length;
          if (l.cls < r.cls) { r.cls = l.cls; r.edge = e; }
          this.tell('squeezed', { off, edge: e, cls: l.cls });
        }
      }
      for (const o of all) if (o.line !== l) {
        const cut = l.cutBy(o.id, o.line.x, o.line.z);
        if (cut.length) {
          this.leave(cut, l);
          if (me) this.tell('cut', { by: o.line.name, n: cut.length, off: cut });
          else if (o.mine) this.tell('robbed', { who: l.name, n: cut.length });
        }
      }
      let got = 0;
      this.world.slots.forEach((s) => {
        if (Math.abs(s.x - l.x) > 2.2 || Math.abs(s.z - l.z) > 2.2 || this.taken.has(s.i)) return;
        const k = this.world.waiting(s, this.time, this.number);
        if (k < 0 || !l.join(k)) return;
        this.taken.set(s.i, this.world.epochEnd(s, this.time, this.number));
        this.got.push({ i: s.i, t: this.time });
        got++;
      });
      if (got && me) this.tell('joined', { n: got });
      let stolen = 0;
      for (const d of loose) {
        // your own people need a moment before they trust you again
        if (d.used || Math.hypot(d.x - l.x, d.z - l.z) > REACH) continue;
        if (d.by === l ? d.age < 5 : d.age < 0.5) continue;
        if (!l.join(d.k)) break;
        d.used = true;
        if (d.own) this.drops = this.drops.filter((q) => q.id !== d.id);
        else { this.grabs.push({ g: d.key, t: this.time }); this.hidden.set(d.key, this.time + 4); }
        if (d.by !== l) stolen++;
      }
      if (stolen && me) this.tell('stole', { n: stolen });
    }
    if ((this.send += dt) > 0.1) { this.send = 0; this.publish(); }
  }
  // what the others need, under the 4 KB that a room carries for each player
  publish(on = true) {
    if (!this.link) return;
    const state = { on: on && !this.over, r: this.number, at: Math.round(this.time * 10) / 10, l: this.me.pack(), w: this.got.map((g) => g.i).slice(-40), g: this.grabs.map((g) => g.g).slice(-14),
      d: this.drops.slice(-26).map((d) => [d.id, Math.round(d.x * 10), Math.round(d.z * 10), d.k, Math.round(this.time - d.at)]), b: this.host ? this.bots.map((b) => b.pack()) : [] };
    const size = () => new TextEncoder().encode(JSON.stringify(state)).length;
    for (const lines = [...state.b, state.l]; size() > 3900 && lines.some((l) => l.t.length > 4);) for (const l of lines) l.t = l.t.slice(0, Math.floor(l.t.length / 4) * 2);
    while (size() > 3900 && state.d.length) state.d.shift();
    this.link.set(state);
  }
  board() {
    return this.lines().map(({ line, mine, bot }) => ({ name: line.name, n: line.kinds.length, peak: line.peak, colour: line.colour, mine, bot })).sort((a, b) => b.n - a.n || b.mine - a.mine);
  }
  // the street that squeezed off the most
  ruin() { return Object.values(this.lost).sort((a, b) => b.n - a.n)[0] ?? null; }
  end() { this.over = true; this.publish(false); }
}
export { hash };
