/* The map of one town, or of one street in it, inside another site's article: /embed?town=<town>&lang=<el|en>, and for a street &street=<id>&at=<lat>,<lon>&part=<n>.
   Share.embed() writes the code that asks for it. That code stays in old articles, so these names must keep their meaning: add to them, never rename or remove one.
   It keeps nothing in the browser and reports nothing, and every address is relative, so it works wherever the site moves.
   Its files are made by scripts/build_embed.py. The words always come from there, never from the address, because anybody can write an address. */
(async () => {
  const $ = id => document.getElementById(id), q = new URLSearchParams(location.search), lang = q.get('lang') === 'en' ? 'en' : 'el', TEXT = JSON.parse($('text').textContent);
  const num = (v, d) => { const s = d == null ? String(v) : v.toFixed(d); return lang === 'el' ? s.replace('.', ',') : s; };
  const T = (key, v = {}) => TEXT[key][lang].replace(/\{(\w+)\}/g, (_, k) => (typeof v[k] === 'number' ? num(v[k]) : v[k]));
  const get = async u => { const r = await fetch(u); if (!r.ok) throw Error(u); return r.json(); };
  const script = src => new Promise((done, fail) => { const e = document.createElement('script'); e.src = src; e.onload = done; e.onerror = () => fail(Error(src)); document.head.append(e); });
  document.documentElement.lang = lang;
  $('map').setAttribute('aria-label', T('embed.map')); $('open').textContent = T('embed.open');

  /** The stretch that the address means, as the open dataset has it, and what the picture of a street would say about it. Null when it is not there any more. */
  async function street(town, x) {
    const [lat, lon] = q.get('at').split(',').map(Number);
    const [words, names] = await Promise.all([get('embed/street.json'), x.names ? get(x.names) : {}, ...['summary.js', 'share.js', 'picture.js'].map(script)]);
    Object.assign(TEXT, words, { ['area.' + town]: { el: x.el.name, en: x.en.name } });
    const near = await get(`data/v1/tiles/16/${Picture.tile([lon, lat])}.json`).catch(() => ({ stretches: [] })); // a square without streets has no file
    const s = Share.find(near.stretches.filter(s => s.town === town).map(s => ({ ...s, xy: s.line })), { id: q.get('street'), lat, lon });
    return s && { s, ...Picture.texts({ T, num, lang, name: s.street_name || names[s.id] || T('card.unnamed') }, s, Picture.facts(s), x.index) };
  }

  const Lines = Draw.Canvas.extend({
    put(groups, colours, chosen) {
      this._groups = groups.map(({ c, s, n, d }) => {
        const plan = new Draw.Plan(n.length, d.length / 2), at = new Float64Array(d.length);
        let x = 0, y = 0, from = 0;
        for (let i = 0; i < d.length; i += 2) at[i] = (x += d[i]) / 1e6, at[i + 1] = (y += d[i + 1]) / 1e6;
        for (const k of n) plan.add(at, from, (from += 2 * k));
        return { plan, side: s, colour: colours[c], thin: c === 'unknown' };
      });
      if (chosen) (this._chosen = new Draw.Plan(1, chosen.length)).add(chosen.flat());
    },
    _under(ctx, { scale, o }, view) {
      const metre = (256 * scale) / 40075017 / Math.cos((this._map.getCenter().lat * Math.PI) / 180), thick = Math.min(9, Math.max(1.5, 5 * metre));
      ctx.lineJoin = 'round';
      const stroke = (colour, width) => { ctx.strokeStyle = colour; ctx.lineWidth = width; ctx.stroke(); };
      if (this._chosen) { ctx.lineCap = 'round'; ctx.beginPath(); this._chosen.trace(ctx, 0, scale, o.x, o.y); const { color, backgroundColor } = getComputedStyle(document.body); stroke(color, 2.2 * thick + 14); stroke(backgroundColor, 2.2 * thick + 7); } // an outline round the street of the article
      ctx.lineCap = 'butt';
      for (const { plan, side, colour, thin } of this._groups) {
        ctx.beginPath();
        for (let i = 0; i < plan.n; i++) if (!plan.outside(i, view)) this._beside(ctx, plan, i, scale, o, side * thick * 0.6);
        stroke(colour, thick * (thin ? 0.5 : side ? 1 : 1.5));
      }
    },
    /** Adds a line to the path, moved to its right by so many pixels: the sidewalks stay apart from each other however small the map is. */
    _beside(ctx, plan, i, scale, o, by) {
      const c = [];
      for (let j = plan.from[i]; j < plan.from[i + 1]; j += 2) {
        const x = plan.at[j] * scale - o.x, y = plan.at[j + 1] * scale - o.y, n = c.length;
        if (!n || Math.hypot(x - c[n - 2], y - c[n - 1]) > 0.7) c.push(x, y);
      }
      for (let k = 0; k < c.length; k += 2) {
        const a = Math.max(k - 2, 0), b = Math.min(k + 2, c.length - 2), dx = c[b] - c[a], dy = c[b + 1] - c[a + 1], d = Math.hypot(dx, dy) || 1;
        ctx[k ? 'lineTo' : 'moveTo'](c[k] - (dy / d) * by, c[k + 1] + (dx / d) * by);
      }
    },
  });

  try {
    const town = /^[a-z-]+$/.exec(q.get('town'))?.[0], x = await get(`embed/${town}.json`), w = x[lang];
    const one = q.get('street') && /^-?[\d.]+,-?[\d.]+$/.test(q.get('at')) ? await street(town, x) : null, gone = q.get('street') && !one;
    if (one) {
      const at = new URLSearchParams({ lang, street: one.s.id, at: q.get('at') }); // the id of today, which can be another than on the day the code was copied
      if (/^\d+$/.test(q.get('part'))) at.set('part', q.get('part'));
      document.querySelector('h1').textContent = one.name; $('say').textContent = one.say;
      $('more').textContent = `${one.where}. ${one.labels.map(l => l.join(': ')).join('. ')}.`.replace(/\.\./g, '.');
      $('from').textContent = one.sources; $('open').textContent = T('embed.open_street'); $('open').href = `./${town}?${at}`;
    } else {
      document.querySelector('h1').textContent = w.name; $('figure').textContent = w.figure; $('say').textContent = w.say;
      if (gone && TEXT['sharing.gone']) $('more').textContent = T('sharing.gone');
      $('from').textContent = `${w.note} ${w.credit}`; $('open').href = `./${town}?lang=${lang}`;
    }
    const band = one ? one.plan : w.band;
    $('band').textContent = band; $('band').hidden = !band; document.body.classList.toggle('planned', !!band);
    document.title = document.querySelector('h1').textContent;
    for (const k of x.keys) {
      const e = document.createElement('li'), i = document.createElement('i');
      i.style.background = x.colours[k.c]; e.append(i, k[lang]); $('keys').append(e);
    }
    document.querySelector('header').hidden = false;

    // One finger or the wheel moves the article and not the map: two fingers, the mouse and the buttons move the map.
    const map = L.map('map', { zoomControl: false, attributionControl: false, scrollWheelZoom: false, dragging: !matchMedia('(pointer:coarse)').matches, zoomSnap: 0.25, zoomDelta: 1, maxZoom: 19 });
    L.control.zoom({ zoomInTitle: T('zoom.in'), zoomOutTitle: T('zoom.out') }).addTo(map); L.control.scale({ imperial: false }).addTo(map);
    const box = one ? L.latLngBounds(one.s.line.map(c => [c[1], c[0]])) : L.latLngBounds([x.box[1], x.box[0]], [x.box[3], x.box[2]]);
    const fit = () => map.fitBounds(box, { animate: false, padding: [14, 14], maxZoom: one ? 17 : 18 });
    // an article can show the map only later, or turn with the phone: the place is chosen again until the reader has moved the map
    let moved = false; for (const e of ['pointerdown', 'keydown', 'touchstart', 'dblclick']) $('map').addEventListener(e, () => (moved = true), { capture: true, passive: true });
    const lines = new Lines({ padding: 0.3 }); lines.put(x.lines, x.colours, one?.s.line); fit(); lines.addTo(map);
    new ResizeObserver(() => { map.invalidateSize({ animate: false }); if (!moved) fit(); }).observe($('map'));
    document.documentElement.dataset.ready = '';
  } catch {
    $('map').textContent = T('embed.failed'); $('map').style.padding = '14px';
  }
})();
