// The rules of one room. The same file runs on the server for friends and in the browser for a game alone, so both play the same.
// It knows no network and no screen: it is given `send(id, message)` and is told the time.
import { ask, shown, truth } from './questions.js';

export const FLOOR = { x: 9, z: 4.5, middle: 0.9 };     // half the width and depth of the floor; the strip that belongs to no answer
export const TICK = 125, SPEED = 6.5, MOST = 30, ROUNDS = 15;
const FULL = 10;                                         // computer players fill the room up to here
const REVEAL = 7600, GRACE = 300;
const REACH = 1.9, PUSH_REST = 1400, DROP_REST = 2500;
// their names, each with the figure that suits it (LOOKS in people.js)
const BOTS = [['Κυρά Μαρία', 2], ['Τάκης', 1], ['Μπάμπης', 0], ['Σούλα', 8], ['Κυρ-Αντώνης', 9], ['Βούλα', 2], ['Μήτσος', 5], ['Γιαγιά Ρίτσα', 3], ['Λάκης', 6], ['Τούλα', 8], ['Θείος Σάκης', 10], ['Τζον', 4], ['Νίκος', 7]];
export const LOOKS = 12;

const clamp = (v, most) => Math.max(-most, Math.min(most, v));
const number = (v) => (Number.isFinite(v) ? v : 0);
const clean = (name) => [...String(name ?? '').replace(/[\p{C}\p{Zl}\p{Zp}]/gu, '').trim()].slice(0, 14).join('');
export const askTime = (round) => Math.max(6500, 11000 - round * 600);

export class Game {
  constructor({ streets, send, dice = Math.random }) {
    Object.assign(this, { streets, send, dice });
    this.people = new Map();
    this.phase = 'lobby';
    this.round = 0;
    this.host = null;
    this.moved = new Set();
  }

  get running() { return this.phase !== 'lobby'; }
  get humans() { return [...this.people.values()].filter((p) => !p.bot); }
  get alive() { return [...this.people.values()].filter((p) => p.alive); }
  all(message) { for (const p of this.humans) this.send(p.id, message); }

  card(p) { return { id: p.id, name: p.name, look: p.look, bot: p.bot, alive: p.alive, x: p.x, z: p.z, r: p.r, wins: p.wins }; }
  picture(now) {
    return { k: 'room', phase: this.phase, round: this.round, host: this.host, people: [...this.people.values()].map((p) => this.card(p)),
      q: this.q && this.running ? shown(this.q) : null, truth: this.phase === 'reveal' ? truth(this.q) : null, left: Math.max(0, (this.until ?? now) - now), winners: this.winners };
  }

  enter(id, { name, look, wins = 0 }, now, bot = false) {
    const spot = () => (this.dice() * 2 - 1);
    const p = { id, bot, name: clean(name) || 'Παίκτης', look: Math.abs(Math.trunc(number(look))) % LOOKS, wins, x: spot() * 5, z: spot() * 3.5, r: 0, alive: !this.running, pushed: 0, dropped: 0 };
    this.people.set(id, p);
    if (!bot && !this.people.has(this.host)) this.host = id;
    if (!bot) this.send(id, { ...this.picture(now), you: id });
    for (const o of this.humans) if (o.id !== id) this.send(o.id, { k: 'in', p: this.card(p), host: this.host });
    return p;
  }
  leave(id) {
    if (!this.people.delete(id)) return;
    if (this.host === id) this.host = this.humans[0]?.id ?? null;
    this.all({ k: 'out', id, host: this.host });
    if (!this.humans.length) this.stop();
  }
  stop() {
    for (const p of this.people.values()) if (p.bot) this.people.delete(p.id);
    this.phase = 'lobby'; this.q = null; this.round = 0;
  }

  hear(id, m, now) {
    const p = this.people.get(id);
    if (!p || !m) return;
    if (m.k === 'm') {
      Object.assign(p, { x: clamp(number(m.x), FLOOR.x), z: clamp(number(m.z), FLOOR.z), r: number(m.r) % 7 });
      if (this.running) this.moved.add(id);
      else for (const o of this.humans) if (o !== p) this.send(o.id, { k: 'p', l: [this.spot(p)] });
    }
    if (m.k === 'push') this.push(p, now);
    if (m.k === 'drop') this.drop(p, now);
    if (m.k === 'start' && id === this.host && this.phase === 'lobby') this.start(m, now);
    if (m.k === 'me' && this.phase === 'lobby') {
      p.name = clean(m.name) || p.name; p.look = Math.abs(Math.trunc(number(m.look))) % LOOKS;
      this.all({ k: 'in', p: this.card(p), host: this.host });
    }
  }
  spot(p) { return [p.id, +p.x.toFixed(2), +p.z.toFixed(2), +p.r.toFixed(2)]; }

  push(p, now) {
    if (!p.alive || this.phase === 'reveal' || now - p.pushed < PUSH_REST) return;
    p.pushed = now;
    const hit = [];
    for (const o of this.people.values()) {
      const dx = o.x - p.x, dz = o.z - p.z, far = Math.hypot(dx, dz);
      if (o === p || !o.alive || far > REACH) continue;
      const ax = Math.sin(p.r), az = Math.cos(p.r);
      if (far > 0.5 && (dx * ax + dz * az) / far < 0.3) continue;      // only who stands in front
      hit.push([o.id, +ax.toFixed(2), +az.toFixed(2)]);
      if (o.bot) { o.vx = ax * 11; o.vz = az * 11; }
    }
    this.all({ k: 'push', id: p.id, hit });
  }
  // Who has fallen comes back as a pigeon, and drops what pigeons drop
  drop(p, now) {
    if (p.alive || !this.running || now - p.dropped < DROP_REST) return;
    p.dropped = now;
    const hit = this.alive.filter((o) => Math.hypot(o.x - p.x, o.z - p.z) < 1.1).map((o) => o.id);
    for (const id of hit) this.people.get(id).slow = now + 1500;
    this.all({ k: 'drop', id: p.id, x: p.x, z: p.z, hit });
  }

  start({ bots = true, towns = null }, now) {
    this.stop();
    if (bots) {
      const names = [...BOTS].sort(() => this.dice() - 0.5);
      for (let i = this.people.size; i < FULL; i++) this.enter(`bot${i}`, { name: names[i][0], look: names[i][1] }, now, true);
    }
    const some = Array.isArray(towns) ? this.streets.filter((s) => towns.includes(s.t)) : [];
    this.pool = some.length > 30 ? some : this.streets;
    for (const p of this.people.values()) p.alive = true;
    this.started = this.people.size;
    this.used = new Set(); this.winners = null; this.round = 0;
    this.next(now);
  }
  next(now) {
    this.q = ask(this.pool, this.round, this.used, this.dice) ?? ask(this.streets, this.round, new Set(), this.dice);
    this.used.add(this.q.a.id); if (this.q.b) this.used.add(this.q.b.id);
    this.round++;
    this.phase = 'ask';
    const hurry = !this.alive.some((p) => !p.bot);           // only computer players left: do not keep people waiting
    const time = hurry ? 4500 : askTime(this.round - 1);
    this.until = now + time;
    for (const p of this.alive) if (p.bot) this.plan(p, now, time, hurry);
    this.all({ k: 'ask', q: shown(this.q), round: this.round, left: time, alive: this.alive.length });
  }
  plan(p, now, time, hurry) {
    const right = this.dice() < (hurry ? 0.35 : 0.78 - this.round * 0.025);
    const to = (side) => ({ x: side * (2 + this.dice() * 6), z: (this.dice() * 2 - 1) * 3.8 });
    const side = right ? this.q.side : -this.q.side;
    p.first = to(this.dice() < 0.3 ? -side : side); p.last = to(side);
    p.at = now + time * (0.12 + this.dice() * 0.3); p.turn = now + time * (0.45 + this.dice() * 0.25);
    p.goal = null;
  }

  tick(now) {
    if (this.phase === 'ask') {
      for (const p of this.people.values()) if (p.bot && p.alive) this.walk(p, now);
      if (now >= this.until + GRACE) this.reveal(now);
    } else if (this.phase === 'reveal' && now >= this.until) this.after(now);
    if (this.moved.size) {
      const l = [...this.moved].map((id) => this.people.get(id)).filter(Boolean).map((p) => this.spot(p));
      this.moved.clear();
      this.all({ k: 'p', l });
    }
  }
  walk(p, now) {
    const dt = TICK / 1000;
    if (p.vx || p.vz) { p.x += p.vx * dt; p.z += p.vz * dt; p.vx *= 0.55; p.vz *= 0.55; if (Math.hypot(p.vx, p.vz) < 0.6) p.vx = p.vz = 0; }
    const goal = now > p.turn ? p.last : now > p.at ? p.first : null;
    if (goal && now < this.until) {
      const dx = goal.x - p.x, dz = goal.z - p.z, far = Math.hypot(dx, dz), step = SPEED * dt * (p.slow > now ? 0.35 : 0.92);
      if (far > 0.15) { const s = Math.min(1, step / far); p.x += dx * s; p.z += dz * s; p.r = Math.atan2(dx, dz); }
      else if (this.dice() < 0.02 * this.round) {
        const near = this.alive.find((o) => o !== p && Math.hypot(o.x - p.x, o.z - p.z) < 1.5);
        if (near) { p.r = Math.atan2(near.x - p.x, near.z - p.z); this.push(p, now); }
      }
    }
    p.x = clamp(p.x, FLOOR.x); p.z = clamp(p.z, FLOOR.z);
    this.moved.add(p.id);
  }

  reveal(now) {
    this.phase = 'reveal';
    this.until = now + REVEAL;
    const right = (p) => p.x * this.q.side > FLOOR.middle;
    const wrong = this.alive.filter((p) => !right(p));
    // nobody knew: the floor stays shut, so that somebody can still win
    const saved = wrong.length === this.alive.length && this.started > 1;
    if (!saved) for (const p of wrong) p.alive = false;
    this.all({ k: 'reveal', truth: truth(this.q), saved, fell: saved ? [] : wrong.map((p) => p.id), l: [...this.people.values()].map((p) => this.spot(p)), left: REVEAL });
  }
  after(now) {
    const alive = this.alive;
    if (alive.length > (this.started > 1 ? 1 : 0) && this.round < ROUNDS) { this.next(now); return; }
    this.phase = 'lobby';
    this.q = null;
    this.winners = alive.map((p) => p.id);
    for (const p of alive) p.wins++;
    this.all({ k: 'over', winners: this.winners, round: this.round });
    // computer players go, and everybody else is on the floor again
    for (const p of this.people.values()) if (p.bot && !p.alive) this.people.delete(p.id);
    for (const p of this.people.values()) p.alive = true;
  }
}
