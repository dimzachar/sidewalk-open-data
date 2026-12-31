/* The picture of a street, drawn to scale in the visitor's browser. share.js fetches this when somebody asks for a picture.
   The widths come from the open dataset (/data/v1/), where every town has the same form, so a new town needs nothing here. */
const Picture = (() => {
  // ---- what is known about the stretch
  const KINDS = ['study', 'surveyed', 'outline', 'proposal', 'city_plan']; // the most exact first; a volunteer's tag and an estimate are never drawn
  function facts(s) {
    const best = (part, side, state) => s.widths.filter(w => w.part === part && (w.side || null) === side && w.state === state && KINDS.includes(w.kind))
      .sort((a, b) => (a.confidence === 'low') - (b.confidence === 'low') || KINDS.indexOf(a.kind) - KINDS.indexOf(b.kind))[0] || null;
    const all = state => ({ state, left: s.on_foot ? null : best('sidewalk', 'left', state), right: s.on_foot ? null : best('sidewalk', 'right', state), road: best('road', null, state),
      whole: best('street', null, state), foot: s.on_foot });
    const today = all('existing');
    // rebuilt after the recording: the widths are from before the works, so no picture shows them (docs/rebuilt.md)
    if (s.rebuilt_by && !s.on_foot) return { ...today, left: null, right: null, road: null, whole: null, least: [], rebuilt: s.rebuilt_by.split('-').reverse().join('/') };
    // two sidewalks whose sides the source does not state, the narrower first
    const unsided = s.on_foot ? [] : s.widths.filter(w => w.part === 'sidewalk' && !w.side && w.state === 'existing' && KINDS.includes(w.kind)).sort((a, b) => a.min_m - b.min_m);
    if (unsided.length === 2 && !today.left && !today.right) { [today.left, today.right] = unsided; today.unsided = true; }
    if (today.left || today.right || today.road) return { ...today, whole: null, least: ['left', 'right'].map(d => s.on_foot ? null : best('sidewalk_at_obstacles', d, 'existing')) };
    const plan = all('planned');
    return plan.left || plan.right || plan.road ? { ...plan, whole: null, least: [] } : plan.whole ? { ...plan, least: [] } : { ...today, whole: s.widths.find(w => w.kind === 'property_lines') || null, least: [] };
  }
  const under = (w, most) => w && w.figure !== 'none' && w.max_m != null && (w.figure === 'class' ? w.max_m <= most : w.max_m < most);
  /** The one sentence of the picture: which text, and the figure in it. */
  function message(f) {
    const { left: a, right: b } = f, none = w => w?.figure === 'none', least = f.least.filter(Boolean).map(w => w.min_m);
    if (f.rebuilt) return ['sharing.say.rebuilt', f.rebuilt];
    if (f.whole) return [f.whole.kind === 'property_lines' ? 'sharing.say.property' : 'sharing.say.whole'];
    if (f.foot) return [f.foot === 'steps' ? 'sharing.say.steps' : 'sharing.say.pedestrian'];
    if (f.state === 'planned') return ['sharing.say.planned'];
    if (none(a) && none(b)) return ['sharing.say.none'];
    if (least.length && Math.min(...least) === 0) return ['sharing.say.blocked'];
    if (least.length && Math.min(...least) < 1.5) return ['sharing.say.obstacle', Math.min(...least)];
    if (none(a) || none(b)) return [a && b ? 'sharing.say.one_side' : 'sharing.say.none_one'];
    for (const most of [1, 1.5]) if (under(a, most) && under(b, most)) return ['sharing.say.both_under', most];
    const thin = [a, b].filter(w => w?.figure === 'span' && w.min_m < 1.5).map(w => w.min_m);
    if (thin.length) return ['sharing.say.narrows', Math.min(...thin)];
    for (const most of [1, 1.5]) if (under(a, most) || under(b, most)) return ['sharing.say.one_under', most];
    return [a && b ? 'sharing.say.widths' : a || b ? 'sharing.say.one_known' : 'sharing.say.unknown'];
  }

  // ---- the picture
  const WIDE = 1080, HIGH = 1350, SIDE = 64, GROUND = 800, KERB = 14, SLAB = 58;
  /** The site's own colours, always the light ones, so that everybody's picture looks the same. */
  function palette() {
    const e = document.createElement('i'), out = {};
    e.style.colorScheme = 'light'; document.body.append(e);
    for (const k of ['sea', 'land', 'bld', 'ink', 'soft', 'planned', 'unknown', 'ped', 'w0', 'w1', 'w2', 'w3', 'w4']) { e.style.color = `var(--${k})`; out[k] = getComputedStyle(e).color; }
    e.remove();
    return out;
  }
  const font = (weight, size) => `${weight} ${size}px Commissioner, system-ui, sans-serif`;
  const shade = w => !w ? 'unknown' : w.figure === 'none' ? 'w0' : w.min_m == null ? 'w1' : w.max_m == null || w.min_m >= 2.1 ? 'w4' : w.min_m >= 1.5 ? 'w3' : w.min_m >= 1 ? 'w2' : 'w1';
  /** The surest part of a width, and how far it may reach. An unknown width gets a place of its own, marked as not to scale. */
  const drawn = (w, blank) => !w ? { sure: 0, most: blank } : { sure: w.min_m ?? 0, most: w.max_m ?? w.min_m + .5 };

  function lines(c, text, width, most) {
    const out = [''];
    for (const word of text.split(' ')) {
      const longer = (out.at(-1) + ' ' + word).trim();
      if (out.at(-1) && c.measureText(longer).width > width) out.push(word); else out[out.length - 1] = longer;
    }
    return out.length <= most && out.every(l => c.measureText(l).width <= width) ? out : null;
  }
  /** Write text as large as fits, on one line if that is at least `single` pixels high. Gives the height below the last line. */
  function write(c, text, x, y, { weight = 600, from, to, single, width, most = 1, color, gap = 1.12, up }) {
    text = text.replace(/(\d) (?=[mμ])/g, '$1\u00a0'); // a figure stays with its unit
    let size = from, found;
    for (; single && size >= single && !found; size -= 2) { c.font = font(weight, size); found = lines(c, text, width, 1); }
    if (found) size += 2; else size = from;
    for (; !found; size -= 2) { c.font = font(weight, size); found = lines(c, text, width, most); if (found || size <= to) break; }
    if (!found) { // still too long at its smallest: cut it, and show that it is cut
      found = lines(c, text, width, 99) || [text];
      if (found.length > most) { found = found.slice(0, most); found[most - 1] += '…'; }
    }
    if (up) y -= found.length * size * gap; // y is where the text ends
    const top = y;
    c.fillStyle = color;
    for (const l of found) { y += size * gap; c.fillText(l, x, y - size * .24, width); }
    return up ? top : y;
  }
  function hatch(c, x, y, w, h, color) {
    c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip(); c.globalAlpha = .3; c.fillStyle = color; c.fillRect(x, y, w, h); c.globalAlpha = 1;
    c.strokeStyle = color; c.lineWidth = 5; c.beginPath();
    for (let i = x - h; i < x + w; i += 15) { c.moveTo(i, y + h); c.lineTo(i + h, y); }
    c.stroke(); c.restore();
  }
  function building(c, x, w, top, C) {
    if (w <= 0) return;
    c.fillStyle = C.bld; c.fillRect(x, top, w, GROUND - top);
    c.fillStyle = C.soft; c.globalAlpha = .28;
    for (let i = x + w / 2 - 22 - 82 * Math.floor((w / 2 - 34) / 82); i + 44 <= x + w - 10; i += 82) if (i >= x + 10) for (let y = top + 34; y + 62 < GROUND - 60; y += 104) c.fillRect(i, y, 44, 62);
    c.globalAlpha = 1;
  }
  /** Somebody pushing a pram towards you: 0.6 m wide and 1.7 m tall. x is the middle, m the pixels of a metre. */
  function pram(c, x, y, m, C) {
    c.save(); c.translate(x, y); c.scale(m, m); c.fillStyle = C.ink; c.strokeStyle = C.ink; c.lineCap = c.lineJoin = 'round';
    c.beginPath(); c.arc(0, -1.57, .13, 0, 7); c.fill();
    c.beginPath(); c.roundRect(-.23, -1.4, .46, .75, .14); c.fill();
    c.lineWidth = .1; c.beginPath(); c.moveTo(-.2, -1.3); c.lineTo(-.25, -.96); c.moveTo(.2, -1.3); c.lineTo(.25, -.96); c.stroke();
    c.fillStyle = C.land; c.lineWidth = .045;
    c.beginPath(); c.moveTo(-.25, -.62); c.arc(0, -.68, .25, Math.PI, 0); c.lineTo(.25, -.45); c.quadraticCurveTo(.22, -.26, 0, -.26); c.quadraticCurveTo(-.22, -.26, -.25, -.45); c.closePath(); c.fill(); c.stroke();
    c.beginPath(); c.moveTo(-.25, -.6); c.quadraticCurveTo(0, -.48, .25, -.6); c.stroke();
    c.lineWidth = .05; c.beginPath(); c.moveTo(-.12, -.27); c.lineTo(-.25, -.12); c.moveTo(.12, -.27); c.lineTo(.25, -.12); c.stroke();
    c.fillStyle = C.ink; for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s * .26 - .04, -.24, .08, .24, .04); c.fill(); }
    c.restore();
  }
  /** The front of a car, 1.8 m wide, so that the road is seen to be the road. */
  function car(c, x, y, m, C) {
    c.save(); c.translate(x, y); c.scale(m, m); c.fillStyle = C.ink;
    for (const s of [-1, 1]) { c.beginPath(); c.roundRect(s * .68 - .11, -.36, .22, .36, .05); c.fill(); }
    c.fillStyle = C.soft; c.beginPath(); c.moveTo(-.66, -.85); c.lineTo(-.5, -1.38); c.quadraticCurveTo(0, -1.5, .5, -1.38); c.lineTo(.66, -.85); c.closePath(); c.fill();
    c.beginPath(); c.roundRect(-.86, -.92, 1.72, .68, .16); c.fill();
    c.fillStyle = C.sea; c.beginPath(); c.moveTo(-.54, -.9); c.lineTo(-.43, -1.28); c.quadraticCurveTo(0, -1.37, .43, -1.28); c.lineTo(.54, -.9); c.closePath(); c.fill();
    c.fillStyle = C.land; for (const s of [-1, 1]) { c.beginPath(); c.arc(s * .62, -.64, .11, 0, 7); c.fill(); }
    c.fillStyle = C.ink; c.beginPath(); c.roundRect(-.3, -.52, .6, .14, .04); c.fill();
    c.restore();
  }
  /** The street cut across. Gives where each part lies, for the figures below it. */
  function section(c, f, C) {
    const one = f.whole || f.foot, sides = one ? [] : [f.left, f.right].map(w => drawn(w, 1.5)), mid = drawn(f.whole || f.road, f.foot ? 4 : 6);
    const total = mid.most + sides.reduce((s, w) => s + w.most, 0), m = Math.min(150, (WIDE - 2 * 84) / total);
    const x0 = (WIDE - total * m) / 2, x1 = x0 + (sides[0]?.most || 0) * m, x2 = x1 + mid.most * m, x3 = x0 + total * m;
    building(c, 0, x0, GROUND - 330, C); building(c, x3, WIDE - x3, GROUND - 270, C);
    c.fillStyle = C.land; c.fillRect(0, GROUND, WIDE, HIGH - GROUND);
    c.fillStyle = C.soft; c.globalAlpha = .35; c.fillRect(0, GROUND, x0, SLAB); c.fillRect(x3, GROUND, WIDE - x3, SLAB); c.globalAlpha = 1;
    const empty = (x, y, w, h) => { c.fillStyle = C.land; c.fillRect(x, y, w, h); c.save(); c.strokeStyle = C.soft; c.lineWidth = 4; c.setLineDash([12, 10]); c.strokeRect(x + 2, y + 2, w - 4, h - 4); c.restore();
      c.fillStyle = C.ink; c.font = font(800, 46); c.textAlign = 'center'; c.fillText('?', x + w / 2, y + h / 2 + 16); c.textAlign = 'left'; };
    const slab = (x, w, known, color, top, from) => { // `from` is the side of the building, where the sure part begins
      if (!known) return empty(x, top, w.most * m, GROUND + SLAB - top);
      if (known.figure === 'none') { c.fillStyle = color; c.fillRect(from < 0 ? x : x - 12, top, 12, GROUND + SLAB - top); return; } // a red edge where the sidewalk would be
      const sure = w.sure * m, rest = w.most * m - sure, h = GROUND + SLAB - top;
      c.fillStyle = color; c.fillRect(from < 0 ? x : x + rest, top, sure, h);
      if (rest > .5) hatch(c, from < 0 ? x + sure : x, top, rest, h, color);
    };
    slab(x1, mid, f.whole || f.road, f.whole ? C.planned : f.foot ? C.ped : C.ink, GROUND, -1);
    if (!one) { slab(x0, sides[0], f.left, C[shade(f.left)], GROUND - KERB, -1); slab(x2, sides[1], f.right, C[shade(f.right)], GROUND - KERB, 1); }
    // The figure is there for size. It stands on a sidewalk only where the narrowest reading is wider than it is, and else in the road beside it.
    const lows = one ? [] : [f.left, f.right].map((w, i) => w ? Math.min(w.min_m ?? 0, f.least[i]?.min_m ?? Infinity) : null);
    const i = lows[0] == null ? (lows[1] == null ? -1 : 1) : lows[1] == null || lows[0] <= lows[1] ? 0 : 1;
    let who = (x1 + x2) / 2, y = GROUND, free = null;
    if (i >= 0) {
      if (lows[i] >= .9) { who = i ? x3 - lows[i] * m / 2 : x0 + lows[i] * m / 2; y -= KERB; free = [x1, x2]; }
      else { who = i ? x2 - .55 * m : x1 + .55 * m; free = i ? [x1, x2 - 1.1 * m] : [x1 + 1.1 * m, x2]; }
    } else if (!one) { who = x1 + .55 * m; free = [x1 + 1.1 * m, x2]; }
    if (free && f.road && free[1] - free[0] > 2.1 * m) car(c, (free[0] + free[1]) / 2, GROUND, m, C);
    pram(c, who, y, m, C);
    return { one, parts: one ? [[x1, x2]] : [[x0, x1], [x1, x2], [x2, x3]] };
  }

  const day = (date, lang) => { const [y, m, d] = date.split('-'); return !m ? y : new Date(Date.UTC(y, m - 1, d || 1)).toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { timeZone: 'UTC', year: 'numeric', month: 'long', ...(d && { day: 'numeric' }) }); };
  /** A width in words, as the card of the street says it. */
  function words(t, w) {
    const { T, num } = t, n = v => w.figure === 'class' ? num(v, Number.isInteger(+(v * 10).toFixed(6)) ? 1 : 2) : num(v); // 2.0, but 2.05
    return !w ? T('sharing.unknown') : w.figure === 'none' ? T('width.zero') : w.min_m == null ? T(w.as_published[0] === '≤' ? 'width.up_to' : 'width.under', { w: n(w.max_m) }) : w.max_m == null ? T(w.as_published[0] === '≥' ? 'width.from' : 'width.over', { w: n(w.min_m) })
      : T('m', { w: w.min_m === w.max_m ? n(w.min_m) : `${n(w.min_m)}–${n(w.max_m)}` });
  }
  /** "by November 2022", where the date is only that of the plan, which does not say when somebody recorded the street. */
  const by = (town, date, lang) => { const when = TEXT['when.' + town]; return when?.en.startsWith('by ') && when.en.includes(date.slice(0, 4)) && !when.en.includes(',') ? when[lang] : ''; };
  /** Everything the picture says, also for people who cannot see it. */
  function texts(t, s, f, index) {
    const { T, num, lang } = t, [say, n] = message(f), town = index.towns[s.town];
    const used = [...new Map([f.whole, f.left, f.right, f.road, ...f.least].filter(Boolean).map(w => [w.source, w])).values()];
    const named = used.map(w => { const S = index.sources[w.source]; return `${T('source')} ${lang === 'el' ? S.title_el : S.title}, ${w.date ? T('sharing.recorded', { date: by(s.town, w.date, lang) || day(w.date, lang) }) : S.published ? T('sharing.published', { date: day(S.published, lang) }) : T('sharing.undated')}.`; }).join(' ') || T('sharing.no_source');
    const least = i => f.least[i] && f.least[i].min_m < 1.5 ? `, ${T('sharing.at_obstacle', { w: num(f.least[i].min_m) })}` : '';
    const labels = f.whole ? [[T('sharing.whole'), words(t, f.whole)]] : f.foot ? [[T('sharing.say.' + (f.foot === 'steps' ? 'steps' : 'pedestrian')), words(t, f.road)]]
      : [[T(f.unsided ? 'walk.one' : 'walk.' + s.left_faces) + least(0), words(t, f.left)], [T('road'), words(t, f.road)], [T(f.unsided ? 'walk.other' : 'walk.' + s.right_faces) + least(1), words(t, f.right)]];
    return {
      name: t.name, where: `${T('area.' + s.town)}${t.beside ? `, ${t.beside}` : ''}, ${T('card.stretch', { n: Math.round(s.length_m) })}`, beside: t.beside, say: T(say, { w: n == null ? '' : f.rebuilt || num(n) }), labels,
      plan: f.state === 'planned' ? T('sharing.planned') : '',
      notes: [T('sharing.size'), f.unsided && T('sharing.unsided'), f.state === 'existing' && [f.left, f.right].some(w => w && w.figure !== 'none') && T('sharing.total'), [f.left, f.right, f.road].some(w => w && w.min_m !== w.max_m) && T('sharing.range'), !(f.whole || f.road && (f.foot || f.left && f.right)) && T('sharing.not_to_scale')].filter(Boolean).join(' '),
      used: named, unsided: f.unsided && T('sharing.unsided'), sources: [named,
        [used.length && town.licence, town.openstreetmap?.length && T('sharing.osm')].filter(Boolean).join('. ')].filter(Boolean).join(' '),
      site: `${location.host}/${s.town}`,
    };
  }
  function draw(x, f) {
    const canvas = document.createElement('canvas'), C = palette(); canvas.width = WIDE; canvas.height = HIGH;
    const c = canvas.getContext('2d'), width = WIDE - 2 * SIDE;
    c.fillStyle = C.sea; c.fillRect(0, 0, WIDE, HIGH);
    const { parts } = section(c, f, C);
    let y = write(c, x.name, SIDE, 44, { weight: 800, from: 104, to: 58, width, most: x.plan ? 1 : 2, color: C.ink, gap: 1.04 });
    y = write(c, x.where, SIDE, y + 4, { from: 36, to: 28, width, most: x.beside ? 2 : 1, color: C.ink });
    if (x.plan) {
      c.font = font(800, 40); const w = c.measureText(x.plan).width;
      c.fillStyle = C.planned; c.fillRect(SIDE, y + 18, w + 40, 64); c.fillStyle = C.land; c.fillText(x.plan, SIDE + 20, y + 64); y += 82;
    }
    write(c, x.say, SIDE, y + 14, { weight: 800, from: 60, single: 46, to: 40, width, most: 2, color: C.ink, gap: 1.1 });
    // the figures, each joined to its part of the street
    const top = GROUND + SLAB, n = x.labels.length, col = width / n;
    let big = n === 1 ? 104 : 68;
    for (const [, w] of x.labels) for (;; big -= 2) { c.font = font(800, big); if (big <= 38 || lines(c, w, col - 22, w.length > 12 && n > 1 ? 2 : 1)) break; }
    c.textAlign = 'center';
    x.labels.forEach(([label, w], i) => {
      const to = SIDE + col * (i + .5), a = (parts[i][0] + parts[i][1]) / 2;
      c.strokeStyle = C.ink; c.lineWidth = 3; c.beginPath(); c.moveTo(a, top + 6); c.lineTo(a, top + 20); c.lineTo(to, top + 34); c.lineTo(to, top + 46); c.stroke();
      const under = write(c, w, to, top + 48, { weight: 800, from: big, to: big, width: col - 22, most: 2, color: C.ink, gap: 1.02 });
      write(c, label, to, under + 2, { from: 29, to: 24, width: col - 14, most: 3, color: C.ink });
    });
    c.textAlign = 'left';
    const small = { from: 25, to: 21, width, most: 3, color: C.ink, gap: 1.26 };
    y = write(c, x.site, SIDE, HIGH - 26, { weight: 800, from: 34, to: 24, width, color: C.ink, up: true });
    y = write(c, x.sources, SIDE, y - 6, { ...small, up: true });
    write(c, x.notes, SIDE, y - 4, { ...small, up: true });
    return canvas;
  }

  // ---- from a stretch of the page to a file
  const ZOOM = 16, tile = ([lon, lat]) => [(lon + 180) / 360, (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2].map(v => Math.floor(v * 2 ** ZOOM)).join('/');
  /** The stretches around a point, as the open dataset has them. They come from squares/, where one file holds several map squares (scripts/build_open_data.py). */
  let packs;
  async function near(get, at, again = true) {
    const known = packs;
    packs ||= new Set(await get('squares/index.json'));
    const [x, y] = tile(at).split('/'), name = Array.from({ length: ZOOM }, (_, up) => `${ZOOM - up}-${x >> up}-${y >> up}`).find(n => packs.has(n));
    try {
      return name ? (await get(`squares/${name}.json`)).stretches : []; // no street is there
    } catch (e) {
      packs = null;
      if (known && again) return near(get, at, false); // the site was updated while this page was open, and its files hold other squares now
      throw e;
    }
  }
  let index;
  async function make(t, p) {
    const [all, there] = await Promise.all([index || t.get('data/v1/index.json'), near(t.get, p.xy[0]),
      ...[600, 800].map(w => document.fonts.load(font(w, 40), 'Αα Aa').catch(() => 0))]); // without the site's font it is drawn in the phone's own
    index = all;
    const s = there.find(s => s.id === p.id && s.town === p.settlement), f = facts(s), x = texts(t, s, f, all), canvas = draw(x, f);
    const blob = await new Promise(done => canvas.toBlob(done, 'image/png'));
    return { x, s, f, town: all.towns[s.town], file: new File([blob], `${p.settlement}-${(p.street_name ? x.name : p.id).replace(/[^\p{L}\p{N}]+/gu, '-')}.png`, { type: 'image/png' }) };
  }

  return { make, facts, message, texts, near, drawing: { palette, building, pram, car, write, font, shade, drawn, hatch } };
})();
