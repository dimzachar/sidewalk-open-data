/* Writes the street names along the streets, on a canvas of their own above them.
   The names are those of the data, and on the English page the same in Latin letters (latin.js). They are placed again only when the map has stopped moving, or when the streets, the colours or the language change:
   main streets first, then the longer ones, and a name that would touch another or bend too much is left out. */
const Names = (() => {
  // From which zoom a kind of street is named. Anything else is a small street
  const FROM = { primary: 13, secondary: 13.5, more_lanes: 13, tertiary: 15, two_lanes: 15, steps: 17, service: 17, dirt: 17 }, SMALL = 16;
  const LONG = 700, LONG_FROM = 14.5; // a street of so many metres is named early whatever its kind: not every town says which streets are main
  const GAP = 25, TURN = 0.6; // stretches make one line when they are at most so many metres apart and turn by less than so much (the cosine)
  const FONT = '600 12px Commissioner,system-ui,sans-serif', BIG = '600 13.5px Commissioner,system-ui,sans-serif';
  const ROOM = 9, CELL = 2 * ROOM; // the free space round the middle line of a name, in pixels
  const EVERY = 420, APART = 260; // a long street repeats its name, and two lanes of one street do not both get it

  /** The stretches of each street joined into lines: {name, from, metres, at: [x, y, ...], box}, the most important first. */
  function join(stretches, plan) {
    const by = new Map(), lines = [];
    stretches.forEach(({ p }, i) => { if (p.street_name) by.get(p.street_name)?.push(i) ?? by.set(p.street_name, [i]); });
    const { at, from } = plan;
    for (const [name, own] of by) {
      const left = new Set(own), p = i => stretches[i].p;
      const metre = 256 / 40075017 / Math.cos((p(own[0]).xy[0][1] * Math.PI) / 180), gap = (GAP * metre) ** 2;
      const points = (i, back) => { const c = []; for (let j = from[3 * i]; j < from[3 * i + 1]; j += 2) back ? c.unshift(at[j], at[j + 1]) : c.push(at[j], at[j + 1]); return c; };
      // adds to the end of the line the stretch that goes on most directly
      const extend = line => {
        for (;;) {
          const n = line.length, x = line[n - 2], y = line[n - 1], ux = x - line[n - 4], uy = y - line[n - 3], u = Math.hypot(ux, uy) || 1;
          let best = Infinity, next = null;
          for (const i of left) for (const back of [false, true]) {
            const a = from[3 * i], b = from[3 * i + 1] - 2, s = back ? b : a, t = back ? b - 2 : a + 2;
            const d = (at[s] - x) ** 2 + (at[s + 1] - y) ** 2;
            if (d > gap) continue;
            const vx = at[t] - at[s], vy = at[t + 1] - at[s + 1], cos = (ux * vx + uy * vy) / (u * (Math.hypot(vx, vy) || 1)), cost = d / gap + 1 - cos;
            if (cos > TURN && cost < best) best = cost, next = [i, back];
          }
          if (!next) return line;
          left.delete(next[0]); used.push(next[0]);
          for (const v of points(...next)) line.push(v);
        }
      };
      const turned = line => { const c = []; for (let j = line.length - 2; j >= 0; j -= 2) c.push(line[j], line[j + 1]); return c; };
      let used;
      for (const i of own) {
        if (!left.delete(i)) continue;
        used = [i];
        const line = extend(turned(extend(points(i)))), kinds = {};
        let metres = 0, most = 0, kind;
        for (const k of used) { const { road_class: c, length_m: m } = p(k); metres += m; if ((kinds[c] = (kinds[c] || 0) + m) > most) most = kinds[c], kind = c; }
        const box = [Infinity, Infinity, -Infinity, -Infinity];
        for (let j = 0; j < line.length; j += 2) box[0] = Math.min(box[0], line[j]), box[1] = Math.min(box[1], line[j + 1]), box[2] = Math.max(box[2], line[j]), box[3] = Math.max(box[3], line[j + 1]);
        lines.push({ name, metres, at: line, box, main: FROM[kind] < 14, from: Math.min(FROM[kind] ?? SMALL, metres > LONG ? LONG_FROM : 99) });
      }
    }
    return lines.sort((a, b) => a.from - b.from || b.metres - a.metres);
  }

  return Draw.Canvas.extend({
    onAdd(map) {
      Draw.Canvas.prototype.onAdd.call(this, map);
      this._widths = new Map();
      // the web font may come after the map, and its letters are not as wide as those before it
      document.fonts?.addEventListener('loadingdone', () => { this._widths.clear(); this.redraw(); });
      this._updatePaths(); // Leaflet lays out a canvas that joins a map in use only when the map next moves
    },
    /** The stretches of a town, as the streets have them. They are joined after the streets are on the screen, and only then does this layer go on the map:
        on a phone its canvas would hold up the streets by a tenth of a second. */
    put(stretches, plan, map) {
      this._lines = null; this.redraw();
      cancelAnimationFrame(this._frame); clearTimeout(this._soon);
      // a timer alone is not enough: on a slow phone it is due before the streets are drawn, and then they wait for their names
      this._frame = requestAnimationFrame(() => { this._soon = setTimeout(() => { this._lines = join(stretches, plan); if (this._map) this.redraw(); else this.addTo(map); }); });
    },
    /** The page calls this whenever it paints the streets, so also when a street is chosen, which changes no name. */
    style(ink, land, spell) {
      if (ink === this._ink && land === this._land && spell === this._spell) return;
      this._ink = ink; this._land = land; this._spell = spell; this.redraw();
    },
    /** How wide the name is, in pixels. */
    _wide(ctx, name, font) {
      const key = font + name;
      return this._widths.get(key) ?? (this._widths.set(key, ctx.measureText(name).width), this._widths.get(key));
    },
    /** How far each letter ends from the start of the name. Only a name in a bend needs it, and measuring every letter takes long. */
    _ends(ctx, letters) {
      const key = ctx.font + '\n' + letters.join(''); let ends = this._widths.get(key), s = '';
      if (!ends) this._widths.set(key, ends = letters.map(c => ctx.measureText((s += c)).width));
      return ends;
    },
    _under(ctx, { zoom, scale, o }, view) {
      this.shown = []; // the names on the canvas, each with points along it
      if (!this._lines || !this._ink) return;
      const taken = new Set(), at = (x, y) => Math.floor(x / CELL) * 1e5 + Math.floor(y / CELL), middles = new Map();
      Object.assign(ctx, { textBaseline: 'middle', textAlign: 'left', lineJoin: 'round', lineWidth: 3.5, strokeStyle: this._land, fillStyle: this._ink });
      for (const line of this._lines) {
        if (line.from > zoom) break; // the rest starts later still
        const b = line.box;
        if (b[0] > view[2] || b[2] < view[0] || b[1] > view[3] || b[3] < view[1]) continue;
        const font = line.main ? BIG : FONT; ctx.font = font;
        const text = this._spell(line.name), w = this._wide(ctx, text, font);
        if (Math.hypot(b[2] - b[0], b[3] - b[1]) * scale < w) continue;
        // the line on the screen, and how far each point lies along it
        const xs = [], ys = [], far = []; let all = 0;
        for (let j = 0; j < line.at.length; j += 2) {
          const x = line.at[j] * scale - o.x, y = line.at[j + 1] * scale - o.y;
          if (j) { const d = Math.hypot(x - xs.at(-1), y - ys.at(-1)); if (d < 0.5) continue; all += d; }
          xs.push(x); ys.push(y); far.push(all);
        }
        if (all < w + 6) continue;
        const point = s => { let a = 1, z = far.length - 1; while (a < z) { const m = (a + z) >> 1; far[m] < s ? (a = m + 1) : (z = m); } const f = (s - far[a - 1]) / (far[a] - far[a - 1]); return [xs[a - 1] + f * (xs[a] - xs[a - 1]), ys[a - 1] + f * (ys[a] - ys[a - 1])]; };
        const slots = Math.max(1, Math.round(all / EVERY)), slot = all / slots;
        for (let k = 0; k < slots; k++) {
          // the middle of its part of the street, and then further and further from it
          const room = Math.max(0, (slot - w) / 2 - 3), tries = Math.min(4, Math.ceil(room / 30));
          for (let t = 0; t <= 2 * tries; t++) {
            const middle = (k + 0.5) * slot + (tries ? (room / tries) * Math.ceil(t / 2) * (t % 2 ? 1 : -1) : 0);
            if (middle - w / 2 < 0 || middle + w / 2 > all) continue;
            if (this._write(ctx, { line, text, w, point, middle, taken, at, middles, scale, view, o })) break;
          }
        }
      }
    },
    _write(ctx, { line, text, w, point, middle, taken, at, middles, scale, view, o }) {
      const [mx, my] = point(middle), wx = (mx + o.x) / scale, wy = (my + o.y) / scale;
      if (wx < view[0] || wx > view[2] || wy < view[1] || wy > view[3]) return false;
      const others = middles.get(line.name) || [];
      if (others.some(([x, y]) => Math.hypot(x - mx, y - my) < APART)) return false;
      let from = middle - w / 2, way = 1, a = point(from), z = point(from + w);
      if (a[0] > z[0]) [a, z] = [z, a], (from += w), (way = -1); // always read from left to right
      const chord = Math.hypot(z[0] - a[0], z[1] - a[1]);
      if (chord < 0.8 * w) return false;
      // room for the whole name
      const cells = [], points = [], n = Math.ceil(w / ROOM); let off = 0;
      for (let i = 0; i <= n; i++) {
        const [x, y] = point(from + (way * w * i) / n);
        points.push([x, y]);
        off = Math.max(off, Math.abs((x - a[0]) * (z[1] - a[1]) - (y - a[1]) * (z[0] - a[0])) / chord);
        for (const dx of [-ROOM, 0, ROOM]) for (const dy of [-ROOM, 0, ROOM]) { const c = at(x + dx, y + dy); if (taken.has(c)) return false; cells.push(c); }
      }
      const put = [];
      if (off > 2.5) {
        // a bend: each letter follows the street
        const letters = [...text], ends = this._ends(ctx, letters); let last = null;
        for (let i = 0; i < letters.length; i++) {
          const s = i ? ends[i - 1] : 0, half = (ends[i] - s) / 2, near = d => point(Math.max(middle - w / 2, Math.min(middle + w / 2, from + way * (s + half + d)))), p = near(-half - 4), q = near(half + 4), angle = Math.atan2(q[1] - p[1], q[0] - p[0]);
          if (last !== null && Math.abs(Math.atan2(Math.sin(angle - last), Math.cos(angle - last))) > 0.4) return false;
          last = angle; put.push([letters[i], near(0), angle, half]);
        }
      } else put.push([text, [(a[0] + z[0]) / 2, (a[1] + z[1]) / 2], Math.atan2(z[1] - a[1], z[0] - a[0]), w / 2]);
      for (const c of cells) taken.add(c);
      others.push([mx, my]); middles.set(line.name, others); this.shown.push({ name: line.name, text, points });
      for (const way of ['strokeText', 'fillText']) for (const [part, [x, y], angle, half] of put) { ctx.save(); ctx.translate(x, y); ctx.rotate(angle); ctx[way](part, -half, 0); ctx.restore(); }
      return true;
    },
  });
})();
