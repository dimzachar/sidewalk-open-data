/* Draws the streets and the buildings straight onto Leaflet's canvas.
   A big town has over 10,000 stretches with up to three lines each. As Leaflet layers they take seconds to make on a phone, so
   only the stretch under the pointer is one: it gives the click and the name. */
const Draw = (() => {
  // where a place lies in a web map that is 256 pixels wide
  const X = lng => (lng / 360 + 0.5) * 256, Y = lat => { const s = Math.sin((lat * Math.PI) / 180); return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * 256; };

  /** Lines or rings in one list, with the box round each. */
  class Plan {
    constructor(count, points) { this.at = new Float64Array(2 * points); this.from = new Uint32Array(count + 1); this.box = new Float64Array(4 * count); this.n = this.used = 0; }
    add(c, from = 0, to = c.length) {
      const b = [Infinity, Infinity, -Infinity, -Infinity];
      for (let i = from; i < to; i += 2) {
        const x = X(c[i]), y = Y(c[i + 1]);
        this.at[this.used++] = x; this.at[this.used++] = y;
        if (x < b[0]) b[0] = x; if (y < b[1]) b[1] = y; if (x > b[2]) b[2] = x; if (y > b[3]) b[3] = y;
      }
      this.box.set(b, 4 * this.n); this.from[++this.n] = this.used;
    }
    outside(i, v) { const b = this.box; return !(b[4 * i] <= v[2] && b[4 * i + 2] >= v[0] && b[4 * i + 1] <= v[3] && b[4 * i + 3] >= v[1]); }
    /** Adds the line to the path being drawn, on whole pixels as Leaflet does. */
    trace(ctx, i, scale, ox, oy) {
      let px, py;
      for (let j = this.from[i], first = true; j < this.from[i + 1]; j += 2) {
        const x = Math.round(this.at[j] * scale) - ox, y = Math.round(this.at[j + 1] * scale) - oy;
        if (first) ctx.moveTo(x, y), (first = false); else if (x !== px || y !== py) ctx.lineTo(x, y);
        px = x; py = y;
      }
    }
  }

  const Canvas = L.Canvas.extend({
    // the zoom and origin that the canvas was laid out for: in the middle of a zoom the map is already ahead of it
    _updatePaths() {
      if (this._postponeUpdatePaths) return;
      this._laid = { zoom: this._map.getZoom(), scale: 2 ** this._map.getZoom(), o: this._map.getPixelOrigin() };
      L.Canvas.prototype._updatePaths.call(this);
      L.Util.cancelAnimFrame(this._redrawRequest); this._redrawRequest = null; this._whole = false; // everything has just been drawn
    },
    redraw() { this._whole = true; if (this._map) this._redrawRequest ||= L.Util.requestAnimFrame(this._redraw, this); },
    _redraw() { if (this._whole) this._redrawBounds = null; this._whole = false; L.Canvas.prototype._redraw.call(this); },
    _draw() {
      const b = this._redrawBounds, ctx = this._ctx, laid = this._laid;
      if (laid) {
        ctx.save();
        if (b) ctx.beginPath(), ctx.rect(b.min.x, b.min.y, b.max.x - b.min.x, b.max.y - b.min.y), ctx.clip();
        const { min, max } = b || this._bounds, { scale, o } = laid, edge = 24;
        this._under(ctx, laid, [(min.x + o.x - edge) / scale, (min.y + o.y - edge) / scale, (max.x + o.x + edge) / scale, (max.y + o.y + edge) / scale]);
        ctx.restore();
      }
      L.Canvas.prototype._draw.call(this);
    },
  });

  const Streets = Canvas.extend({
    /** The stretches of a town, as {p, l}: the row, and its Leaflet layer, made when it is asked for. */
    put(stretches) {
      this._held?.l.remove(); this._held = null;
      const flat = stretches.map(({ p }) => ['xy', 'xl', 'xr'].map(k => p.flat(k)));
      const plan = new Plan(3 * flat.length, flat.reduce((s, f) => s + f[0].length + f[1].length + f[2].length, 0) / 2);
      for (const f of flat) for (const c of f) plan.add(c);
      this._stretches = stretches; this._plan = plan; this._looks = null;
    },
    /** Whether the stretch has a line of its own for the left (1) or the right (2) sidewalk. */
    has(i, side) { return this._plan.from[3 * i + side + 1] > this._plan.from[3 * i + side]; },
    /** How each line looks: three for each stretch, as [colour, weight, opacity], or null for a line that is not drawn.
        stairs: the stretches that get short lines across them, under their own line, as {on: their numbers, ink, land}, or null. */
    style(looks, thickness, stairs = null) { this._looks = looks; this._thickness = thickness; this._stairs = stairs; this.redraw(); },
    _under(ctx, { zoom, scale, o }, view) {
      const looks = this._looks, plan = this._plan;
      if (!looks) return;
      const f = this._thickness(zoom); let now = null;
      ctx.lineCap = 'butt'; ctx.lineJoin = 'round';
      if (this._stairs?.on.length) {
        const { on, ink, land } = this._stairs;
        ctx.beginPath(); for (const i of on) if (!plan.outside(3 * i, view)) plan.trace(ctx, 3 * i, scale, o.x, o.y);
        ctx.globalAlpha = 1; ctx.strokeStyle = land; ctx.lineWidth = 9.6 * f; ctx.stroke();
        ctx.setLineDash([2, 3.5]); ctx.strokeStyle = ink; ctx.lineWidth = 8 * f; ctx.stroke(); ctx.setLineDash([]);
      }
      const stroke = () => { if (now) ctx.strokeStyle = now[0], ctx.lineWidth = now[1] * f, ctx.globalAlpha = now[2], ctx.stroke(); };
      for (let i = 0; i < looks.length; i++) {
        const k = looks[i];
        if (!k || plan.outside(i, view)) continue;
        // lines that follow each other with the same look are drawn at once
        if (!now || k[0] !== now[0] || k[1] !== now[1] || k[2] !== now[2] || k[2] < 1) stroke(), ctx.beginPath(), (now = k);
        plan.trace(ctx, i, scale, o.x, o.y);
      }
      stroke();
    },
    /** The stretch at this place on the screen, or within so many pixels of it. */
    _near(point, tolerance = this.options.tolerance) {
      if (!this._laid || !this._looks) return null;
      const { zoom, scale, o } = this._laid, plan = this._plan, x = (point.x + o.x) / scale, y = (point.y + o.y) / scale;
      // close up, the lines of the sidewalks lie further from the middle than a finger misses it. They are 3.4 m from it, as in scripts/build_site.py
      const walk = (3.4 * 256 * scale) / (40075017 * Math.cos((this._map.getCenter().lat * Math.PI) / 180)) + 5;
      const reach = Math.max(tolerance + 3.5 * this._thickness(zoom), walk) / scale, view = [x - reach, y - reach, x + reach, y + reach];
      let best = reach * reach, found = null;
      for (let i = 0; i < plan.n; i += 3) {
        if (plan.outside(i, view)) continue;
        for (let j = plan.from[i] + 2; j < plan.from[i + 1]; j += 2) {
          const ax = plan.at[j - 2], ay = plan.at[j - 1], dx = plan.at[j] - ax, dy = plan.at[j + 1] - ay;
          const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
          const d = (ax + t * dx - x) ** 2 + (ay + t * dy - y) ** 2;
          if (d <= best) best = d, found = this._stretches[i / 3];
        }
      }
      return found;
    },
    _hold(e) {
      if (!this._map || this._map.dragging.moving() || this._map._animatingZoom) return;
      const s = this._near(this._map.mouseEventToLayerPoint(e));
      if (s === this._held) return;
      this._held?.l.remove(); this._held = s;
      if (s) s.l.addTo(this._map).bringToBack(); // under the marks, which come first. It is so wide that _near() alone decides what is pressed
    },
    _onMouseMove(e) { if (!this._mouseHoverThrottled) this._hold(e); L.Canvas.prototype._onMouseMove.call(this, e); },
    _onClick(e) { this._hold(e); L.Canvas.prototype._onClick.call(this, e); },
  });

  const Shapes = Canvas.extend({
    put(shapes) {
      this._shapes = shapes.map(({ k, c, from }) => {
        const plan = new Plan(from.length - 1, c.length / 2);
        for (let i = 0; i < from.length - 1; i++) plan.add(c, 2 * from[i], 2 * from[i + 1]);
        return { k, plan };
      });
    },
    /** The colour of each kind of shape. */
    style(colours) { this._colours = colours; this.redraw(); },
    _under(ctx, { scale, o }, view) {
      if (!this._shapes || !this._colours) return;
      for (const { k, plan } of this._shapes) {
        ctx.beginPath();
        for (let i = 0; i < plan.n; i++) if (!plan.outside(i, view)) plan.trace(ctx, i, scale, o.x, o.y); // filling closes each ring, and closePath() is very slow for thousands of them
        ctx.fillStyle = this._colours[k]; ctx.fill('evenodd');
      }
    },
  });

  return { Canvas, Streets, Shapes, Plan };
})();
