/* The report of a town: at most four A4 pages to put on the table at a council meeting. index.html fetches this, with its texts (later-council.json),
   when a visitor asks for the report under "More", and hands over the tools and the streets that the page itself uses.
   - It counts nothing in a way of its own. The headline is the one on the page, the figures are those of brief.js and summary.js, the streets to look at first are the first ten of
     "Fix first", the gaps are those of features/short-gaps.js (without streets rebuilt after the recording, as on the page), the unread streets those of unread.js, and the schools and health services come from the pages
     /schools and /health (scripts/build_report.py), the presses on "I can't pass here" from cant-pass.js, and the question for the council from scripts/build_question.py. tests/test_report.py compares them.
   - A section that the town has no data for is left out. A town with planned widths only gets its plan, called that, and never a list of what to fix.
   - Under the streets to look at first it says for how many metres their sidewalks are rated poor (poor), and how many ramps are missing, in poor condition or rated not adequate there (ramps), for all of them together.
   - What the municipality's own plan finds about its sidewalks stands under the headline, with its page and why the two figures differ (finding in data/towns/<town>.json), and the streets around the town hall where its map shows them narrow (town_hall).
   - Where the survey looked for the guide path for blind people, one line of the main figures says on how much of the wide sidewalks there is none (guide).
   - Where a survey rated whole sidewalks, another line says how many it measured and how many have poor paving or no ramps (surveyed).
   - Where a plan gives the width left at the narrowest point of the parts of streets that it visited, another line says on how many that is too little for a wheelchair (partsLeft).
   - Where a plan has a map of the obstacles on the sidewalks, another line says on how many kilometres it finds them (mapped), in the same words as the question for the council.
   - It gives no costs, and never says that a sidewalk can be made wider: nobody here knows whether there is room.
   - Everything is black, white and grey, and is also said in words, because most councils print without colour.
   - The QR code leads to the site's address in data/site.json, not to the one in the address bar, because paper stays. */
const Report = (() => {
  const TOP = 10; // streets, and the rows of the other lists, so that a big town also fits on four pages. Athens has long rows, and so fewer of them where the presses and the question for the council are both there (t.full)
  const city = t => t.on.parts && !t.part, tight = t => t.on.parts && t.full;
  const firsts = t => (tight(t) ? 7 : TOP), gapsShown = t => (tight(t) ? 3 : 6), places = t => (city(t) || tight(t) ? 2 : 5), unknowns = t => (t.on.parts || t.full ? 2 : 4);
  const WIDE = 178, LEAST = 80, MOST = [84, 110], DOTS = 12; // the map: millimetres, lower where more figures stand under it, and dots to a millimetre, which is 300 to an inch
  const INK = { bad: ['#000', 1.05], mid: ['#555', .6], ok: ['#8c8c8c', .42], unknown: ['#b4b4b4', .22] }; // grey and millimetres
  const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0);

  const STYLE = `@page{size:A4 portrait;margin:13mm 16mm 16mm}
@media print{.paper #paper{font-size:10pt;line-height:1.42;color:#000}
#paper h1{font-size:30pt;line-height:1.05;margin:0}#paper h2{font-size:15pt;margin:0 0 2mm}#paper :is(h2,section>p:has(+table),section>p:has(+.un),thead,tbody tr:first-child){break-after:avoid}#paper section{margin-top:6mm}#paper section.new{break-before:page;margin-top:0}
#paper .top{display:grid;grid-template-columns:minmax(0,1fr) 27mm;gap:0 8mm;align-items:start;border-bottom:1.2pt solid #000;padding-bottom:4mm}#paper .top svg{display:block;width:27mm;height:27mm}
#paper .kind{font-weight:600;margin:0 0 1mm}#paper .kind+h1+p{margin:2mm 0 0}
#paper .say{font-size:15pt;line-height:1.25;font-weight:600;margin:5mm 0 1mm}#paper .say b{font-size:34pt;line-height:1;font-weight:800}
#paper .planned{display:inline-block;border:1.2pt solid #000;padding:1mm 3mm;font-weight:800;margin:4mm 0 0}
#paper figure{margin:4mm 0 4mm;break-inside:avoid}#paper figure img{display:block;width:100%;border:.6pt solid #000}#paper figcaption{display:flex;flex-wrap:wrap;gap:1mm 6mm;margin-top:2mm;font-size:9pt}
#paper figcaption span{display:inline-flex;align-items:center;gap:2mm}#paper figcaption svg{width:9mm;height:3mm}
#paper table{font-size:9pt;margin:2mm 0 3mm}#paper :is(#paper-gaps,#paper-schools,#paper-health,#paper-unread) table{break-inside:avoid}#paper th{font-weight:600;border-bottom:1pt solid #000}#paper td{border-bottom:.4pt solid #999;padding:1.2mm 3mm 1.2mm 0}#paper :is(th,td).n{text-align:right;white-space:nowrap;padding-right:0;font-variant-numeric:tabular-nums}#paper td:first-child.i{width:8mm;font-weight:800}
#paper .s{color:#333;font-size:8pt;line-height:1.35}#paper p{margin:0 0 2mm;break-inside:avoid}#paper ul.on{font-size:10pt;margin:2mm 0;padding-left:5mm}#paper ul.on .s{font-size:8.5pt}#paper .un{border:.8pt solid #000;padding:2mm 3mm;margin:2mm 0}#paper-question .un{break-inside:avoid;font-size:9.5pt}#paper-question .un>div{display:grid;grid-template-columns:1fr 1fr;gap:0 6mm}#paper-question .un>div.few{grid-template-columns:1fr 2fr}#paper-question p{white-space:pre-line}#paper-question .un>div>:last-child,#paper-question div p:last-child{margin:0}#paper thead{display:table-header-group}
#paper .s a[data-typed]::after{content:" (" attr(data-typed) ")"}#paper .s a::after{font-size:7.5pt}}`;

  /** Where the list names what is in a wheelchair's way, the lines stand a little closer. So no list gets shorter for it, and the report still fits on four pages. */
  const CLOSE = `@page{margin:12mm 16mm 14mm}@media print{.paper #paper{font-size:9.7pt;line-height:1.33}#paper section{margin-top:4mm}#paper h2{font-size:14pt;margin-bottom:1.5mm}#paper table{margin:1.5mm 0 2mm;line-height:1.32}#paper td{padding-block:.8mm}#paper .s{line-height:1.25}#paper p{margin-bottom:1.4mm}#paper-question .un{font-size:9pt}#paper-read{font-size:9pt;line-height:1.3}#paper-question .un>div{grid-template-columns:8fr 9fr}}`;

  /** The address of the town, or of its open district, in the language of the report. */
  const target = ({ site, area, part, lang }) => {
    const q = [part && `part=${part}`, lang === 'el' && 'lang=el'].filter(Boolean).join('&');
    return `${site}/${area}${q && '?' + q}`;
  };

  async function code(text) {
    const { qrcode } = await import('./vendor/qrcode/qrcode.js'), q = qrcode(0, 'M'); q.addData(text); q.make();
    const n = q.getModuleCount(); let d = '';
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) d += `M${x} ${y}h1v1h-1z`;
    return `<svg viewBox="0 0 ${n} ${n}" shape-rendering="crispEdges" data-link="${text.replace(/&/g, '&amp;')}" aria-hidden="true"><path d="${d}"/></svg>`;
  }

  // ---- the map
  /** How a stretch is drawn, and the rows of the key as [ink, text]. The black ones are what the figures above count. */
  function inks(t) {
    const { T, num, walks, walked, narrow, sees, wide, road } = t;
    if (sees('walk')) {
      const own = Summary.rows, crete = t.can('summary'), sides = crete ? own.sides : walks, needs = crete ? own.street : walked, thin = crete ? own.narrow : p => sides(p).every(c => c && narrow.includes(c));
      const ink = p => !needs(p) || p.rebuilt ? 'unknown' : thin(p) ? 'bad' : sides(p).some(c => c && c !== 'none' && !narrow.includes(c)) && !(crete && own.narrow(p)) ? 'ok' : 'unknown';
      const none = t.classes.includes('none'), { at, upTo } = crete ? { at: 1.5 } : Brief.limit(narrow, t.classes);
      return { ink, keys: [['bad', T(upTo ? (none ? 'council.key.bad_to' : 'council.key.bad_only_to') : none ? 'council.key.bad' : 'council.key.bad_only', { w: num(at) })], ['ok', T('council.key.ok')], ['unknown', T('council.key.unknown')]] };
    }
    if (sees('plan')) return { ink: p => { const w = wide(p); return !w ? 'unknown' : w < 6 ? 'bad' : w < 9 ? 'mid' : 'ok'; }, keys: [['bad', T('council.key.under', { w: 6 })], ['mid', T('council.key.between', { a: 6, b: 9 })], ['ok', T('council.key.from', { w: 9 })], ['unknown', T('council.key.no_width')]] };
    return { ink: p => { const c = road(p); return !c ? 'unknown' : c === '<5.5' ? 'bad' : 'ok'; }, keys: [['bad', T('council.key.road_under', { w: num(5.5) })], ['ok', T('council.key.road_from', { w: num(5.5) })], ['unknown', T('council.key.no_width')]] };
  }

  /** The place that is shown, in metres: around the streets with a width, without the few that lie far from the rest. */
  function extent(points) {
    return [0, 1].map(k => {
      const v = points.map(p => p[k]).sort((a, b) => a - b), cut = Math.floor(v.length / 100), low = v[cut], high = v[v.length - 1 - cut];
      return v.at(-1) - v[0] < 1.3 * (high - low) ? [v[0], v.at(-1)] : [low, high];
    });
  }

  /** Frames for boxes of [across, up] metres, side by side in as many rows as show the streets largest, all at one scale k. head: the millimetres that a name takes above the streets. names: how wide each is, in millimetres, because no frame is narrower. */
  function framed(boxes, most, head, names) {
    const sum = v => v.reduce((a, b) => a + b, 0), wide = (l, k) => l.map(b => Math.max(b[0] * k, names[boxes.indexOf(b)])); let best;
    for (let cut = 0; cut < 1 << (boxes.length - 1); cut++) { // each way to break the line of boxes into rows
      const lines = [[]]; boxes.forEach((b, i) => { lines.at(-1).push(b); if (cut >> i & 1) lines.push([]); });
      const tall = lines.map(l => Math.max(...l.map(b => b[1]))), fits = Math.min(...lines.map(l => WIDE / sum(l.map(b => b[0]))), (most - head * lines.length) / sum(tall)); let k = fits;
      while (k > fits / 20 && lines.some(l => sum(wide(l, k)) > WIDE + .01)) k *= .98; // a long name can need more room than the streets under it
      if (!best || k > best.k) best = { k, lines, tall };
    }
    const { k, lines, tall } = best, used = sum(tall) * k + head * lines.length, high = Math.max(Math.min(LEAST, most), used), frames = []; let y = 0;
    lines.forEach((l, i) => {
      const h = tall[i] * k + head + (high - used) / lines.length, all = wide(l, k), spare = (WIDE - sum(all)) / l.length; let x = 0;
      for (const v of all) { const w = v + spare; frames.push({ x, y: y + head, w, h: h - head }); x += w; }
      y += h;
    });
    return { k, high, frames };
  }

  /** The streets in grey, with the numbers of the list on them. spots: for each number, the lines where it may stand, the best first.
      Where the towns of a municipality lie far apart (map.apart in data/towns/<town>.json), each has a frame with its name, and all have the same scale. */
  function map({ rows, T, num, can, own, on, lang }, ink, spots) {
    const [, lat] = rows[0].xy[0], east = 111320 * Math.cos(lat * Math.PI / 180), flat = xy => xy.map(([x, y]) => [x * east, y * 110950]);
    const towns = on.apart || [null], home = p => (on.apart ? towns.indexOf(Summary.nearest(towns, Summary.middle(p.xy))) : 0), lines = rows.map(p => ({ k: ink(p), q: flat(p.xy), home: home(p) })), HEAD = 6;
    const spans = towns.map((_, i) => { const here = lines.filter(l => l.home === i), read = here.filter(l => l.k !== 'unknown'); return extent((read.length ? read : here).flatMap(l => l.q)); }), boxes = spans.map(s => s.map(([a, b]) => Math.max(b - a, 200) * (on.apart ? 1.1 : 1.05)));
    const { k, high, frames } = framed(boxes, MOST[can('summary') ? 0 : 1] - (own ? 12 : 0) - (on.parts_left ? 20 : ['obstacles', 'quality'].includes(on.state) ? 34 : 0), on.apart ? HEAD : 0, towns.map(v => (v ? v[lang].length * 2.1 + 4 : 0)));
    const at = (q, i) => { const { x, y, w, h } = frames[i], [xs, ys] = spans[i]; return q.map(([a, b]) => [x + w / 2 + (a - (xs[0] + xs[1]) / 2) * k, y + h / 2 - (b - (ys[0] + ys[1]) / 2) * k]); };
    const canvas = document.createElement('canvas'); canvas.width = WIDE * DOTS; canvas.height = Math.round(high * DOTS);
    const c = canvas.getContext('2d'); c.scale(DOTS, DOTS); c.fillStyle = '#fff'; c.fillRect(0, 0, WIDE, high); c.lineCap = c.lineJoin = 'round';
    const thin = Math.min(1, Math.max(.4, k * 35)); // a big town has finer lines
    frames.forEach(({ x, y, w, h }, i) => {
      c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip();
      for (const which of ['unknown', 'ok', 'mid', 'bad']) {
        [c.strokeStyle, c.lineWidth] = INK[which]; c.lineWidth *= thin; c.beginPath();
        for (const l of lines) if (l.k === which && l.home === i) at(l.q, i).forEach(([x, y], n) => (n ? c.lineTo(x, y) : c.moveTo(x, y)));
        c.stroke();
      }
      c.restore();
    });
    const font = (weight, size) => `${weight} ${size}px Commissioner, sans-serif`, R = 2.7, taken = [[WIDE - 6, 8]]; c.textBaseline = 'middle';
    if (on.apart) frames.forEach(({ x, y, w, h }, i) => { c.strokeStyle = '#000'; c.lineWidth = .2; c.strokeRect(x, y - HEAD, w, h + HEAD); c.fillStyle = '#000'; c.font = font(700, 3.6); c.fillText(towns[i][lang], x + 2, y - HEAD / 2 + .4); });
    c.textAlign = 'center';
    const free = ([x, y], f) => x > f.x + R + 1 && x < f.x + f.w - R - 1 && y > f.y + R + 1 && y < f.y + f.h - R - 8 && taken.every(o => Math.hypot(o[0] - x, o[1] - y) > 2 * R + .6);
    const set = spots.map((on, i) => {
      const own = on.map(p => { const f = frames[home(p)]; return { f, at: at(flat([Summary.middle(p.xy)]), home(p))[0] }; }).filter(({ f, at: [x, y] }) => x > f.x && x < f.x + f.w && y > f.y && y < f.y + f.h); if (!own.length) return null;
      let spot = own.find(o => free(o.at, o.f))?.at; const [{ f, at: from }] = own, there = !!spot;
      // no room on the street itself: the number stands beside it, with a line to it
      for (let r = 2 * R; !spot && r < 40; r += R) for (let a = 0; a < 16 && !spot; a++) { const o = [from[0] + r * Math.cos(a * Math.PI / 8), from[1] + r * Math.sin(a * Math.PI / 8)]; if (free(o, f)) spot = o; }
      if (!spot) return null;
      taken.push(spot); return { n: i + 1, spot, from: there ? null : from };
    }).filter(Boolean);
    c.strokeStyle = '#000'; c.lineWidth = .35;
    for (const { spot, from } of set) if (from) { c.beginPath(); c.moveTo(...from); c.lineTo(...spot); c.stroke(); }
    for (const { n, spot: [x, y] } of set) { c.beginPath(); c.arc(x, y, R, 0, 7); c.fillStyle = '#fff'; c.fill(); c.lineWidth = .55; c.stroke(); c.fillStyle = '#000'; c.font = font(800, 3.6); c.fillText(n, x, y + .15); }
    // north, and the scale
    c.fillStyle = '#fff'; c.fillRect(WIDE - 11, 1, 10, 14); c.fillStyle = '#000'; c.beginPath(); c.moveTo(WIDE - 6, 2); c.lineTo(WIDE - 3.6, 8.4); c.lineTo(WIDE - 6, 7); c.lineTo(WIDE - 8.4, 8.4); c.fill(); c.font = font(800, 4); c.fillText(T('council.north'), WIDE - 6, 11.8);
    const foot = frames.find(f => f.y + f.h > high - 1); // the first frame of the last row holds the scale
    const long = [5000, 2000, 1000, 500, 200, 100, 50].find(m => m * k <= Math.min(45, foot.w - 10)) || 50, label = long < 1000 ? T('m', { w: long }) : T('km', { w: num(long / 1000) });
    c.fillStyle = '#fff'; c.fillRect(1, high - 8, long * k + 6, 7); c.fillStyle = '#000'; c.fillRect(3, high - 3, long * k, .7); c.fillRect(3, high - 4.4, .4, 2.1); c.fillRect(2.6 + long * k, high - 4.4, .4, 2.1); c.font = font(600, 3.2); c.fillText(label, 3 + long * k / 2, high - 5.6);
    const src = canvas.toDataURL('image/png'); canvas.width = 0; // a phone gets its memory back
    return { src, numbers: set.map(s => s.n) };
  }

  // ---- the sections. Each gives HTML, or nothing where the town has no such data
  const table = (heads, rows) => `<table><thead><tr>${heads.map(([text, c = '']) => `<th class="${c}">${text}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((v, i) => `<td class="${i ? heads[i][1] || '' : 'i'}">${v}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  const more = ({ T }, n, all, page) => (all > n ? `<p class="s">${T(page ? 'council.more_page' : 'council.more', { n, all, page })}</p>` : '');
  const upper = text => text[0].toUpperCase() + text.slice(1);

  /** Whether the survey that marks what is in the way rates this side poor. Serious damage is what makes it so, and is then not named a second time. A town with "state" has its rating in its letters, and one that also has "found" in the main figures (surveyed). */
  const isPoor = (p, d) => p[`survey_sidewalk_${d}_condition`] === 'poor' && !TOWNS[p.settlement].state;
  /** For how many of the rated metres of these stretches that is so, each side by itself, for all of them together. */
  function poor({ T, on: { surveyed } }, on) {
    const rated = on.flatMap(p => ['left', 'right'].filter(d => ['poor', 'fair', 'good'].includes(p[`survey_sidewalk_${d}_condition`])).map(d => [p, d])), sum = some => Math.round(some.reduce((m, [p]) => m + p.length_m, 0)), n = sum(rated.filter(x => isPoor(...x)));
    return n ? `<span class="poor">${T('council.poor', { year: surveyed, n, all: sum(rated) })}</span> ` : '';
  }

  /** What the survey marks in a wheelchair's way on the judged stretches of a street: the metres, each side by itself, and the two kinds with the most metres and how many more there are, as on the card. It adds no points.
      Where the source marks exact places (spots.js), all kinds: the places first and then the lengths, the most first, as named() in scripts/in_the_way.py has them. */
  function inWay({ T, area, rows }, on) {
    const exact = self.Spots?.street(on, rows).all || [];
    if (exact.length) return T('council.spots', { all: exact.sort((a, b) => a.long - b.long || b.n - a.n || (a.kind < b.kind ? -1 : 1)).map(x => Spots.name(x, area, T)).join(', ') });
    if (TOWNS[area].views.includes('obstacles')) { // the width left at the narrowest obstacle, once for each side of a block
      const left = new Map(); for (const p of on) for (const d of ['left', 'right']) if (Fit.atObstacle(p, d) != null) left.set(`${p[`survey_block_${d}`]}|${p[`${d}_side_is`]}`, [Fit.atObstacle(p, d), Fit.cramped(p, d)]);
      const v = [...left.values()], none = v.filter(x => !x[0]).length, little = v.filter(x => x[0] && x[1]).length;
      return none + little ? T(v.length > 1 ? 'council.left' : 'council.left_1', { all: v.length, found: [none && T('council.left_none', { n: none }), little && T('council.left_little', { n: little })].filter(Boolean).join(', ') }) : '';
    }
    const kinds = {}; let m = 0;
    for (const p of on) for (const d of ['left', 'right']) {
      const found = p[`survey_obstacles_${d}`]; if (!found || found === 'none') continue;
      const all = found.split(';').filter(k => k !== 'damage' || !isPoor(p, d)); if (!all.length) continue;
      m += p.length_m; for (const k of all) kinds[k] = (kinds[k] || 0) + p.length_m;
    }
    const all = Object.keys(kinds).sort((a, b) => kinds[b] - kinds[a]);
    return m ? T('council.way', { n: Math.round(m), kinds: all.slice(0, 2).map(k => T(`way.${k}.${area}`)).join(', ') + (all[2] ? ` +${all.length - 2}` : '') }) : '';
  }

  /** What the source records of the ramps on these stretches, counted and worded as in the letter about a street (features/ask-town.js), for all of them together. Nothing where they do not load. */
  async function ramps(t, on) {
    const { T, area, part, get } = t, { access, surveyed } = t.on; if (!access) return '';
    try {
      const letters = await t.use('ask-town'), records = await letters.recorded(get, area, part);
      const { none, one, bad, poor, here, rated, built } = letters.sorted(new Set(on.map(p => p.id)), records);
      const plan = t.on.crossings, all = [[plan ? 'ask-town.plan_none' : 'ask-town.ramps_none', none, here], [plan ? 'ask-town.plan_one' : 'ask-town.ramps_one', one, here], ['ask-town.ramps_poor', poor, built]].filter(x => x[1].length).map(([key, n, of]) => T(key, { n: n.length, all: of.length })).join(', ');
      return [all && T(plan ? 'council.crossings' : 'council.ramps', { year: surveyed, all }), bad.length && T('council.ramps_rated', { year: surveyed, bad: bad.length, all: rated.length })].filter(Boolean).join(' ');
    } catch { return ''; }
  }

  /** On how much of the sidewalks over 2 m wide the survey found no guide path for blind people, in the open district or the whole town: one line of the main figures. The streets of the lists have no wide side, so nothing
      about it can stand there. Fit.guide decides when a missing one is said, as on the card and in the letters. guides_on_wide() in scripts/in_the_way.py counts the same for the question. */
  function guide({ T, num, rows }) {
    const sides = rows.flatMap(p => ['left', 'right'].filter(d => p[`survey_sidewalk_${d}_class_m`] === '>2.0' && Fit.guide(p, d)).map(d => [p, d])), km = some => num(some.reduce((m, [p]) => m + p.length_m, 0) / 1000, 1), none = sides.filter(x => Fit.guide(...x) === 'none');
    return none.length ? `<li class="guide"><b>${T('council.guide', { n: km(none), all: km(sides) })}</b><br><span class="s">${T('council.guide_basis')}</span></li>` : '';
  }

  /** What a survey found on whole sidewalks beside their widths (Orestiada): how many it measured, and how many have poor paving, no ramps, no guide path or street furniture in the way. "found" in the town's file, counted by scripts/build_orestiada.py. */
  const surveyed = ({ T, area }) => { const n = TOWNS[area].found; return n ? `<li class="survey"><b>${T('council.survey', n)}</b><br><span class="s">${T('council.survey_basis', n)}</span></li>` : ''; };

  /** On how many parts of the streets that a plan describes after visits too little is left for a wheelchair at the narrowest point (Chalandri): "parts_left" in the town's file, which tests/test_question.py counts again. */
  const partsLeft = ({ T, area, num }) => { const n = TOWNS[area].parts_left; return n ? `<li class="parts-left"><b>${T('council.parts', { ...n, w: num(.9, 1) })}</b><br><span class="s">${T('council.parts_basis')}</span></li>` : ''; };

  /** On how many of the sidewalk sides that the city checked for the draft of its own plan (Athens) less than 1.50 m is free of obstacles, in the whole city or the open district: "city_check" in the town's file, which tests/test_city_check.py counts again. */
  const checked = ({ T, area, part }) => { const [all, n] = TOWNS[area].city_check?.[part || 'all'] || []; return n ? `<li class="check"><b>${T('council.check', { n, all })}</b><br><span class="s">${T('council.check_basis')}</span></li>` : ''; };

  /** On how much of the sidewalks a plan's own map finds obstacles (Rafina, Kos, Florina), or the condition in one of its lowest steps (seven towns, scripts/read_quality.py). The map of Kos is used only for where too little is left, so it is held against the sidewalks of 1.5 m or more: on_the_map() in scripts/in_the_way.py is the same. */
  function mapped({ T, area, num, rows }) {
    const said = v => `<li class="mapped"><b>${T('obstacles.' + area, v)}</b><br><span class="s">${T('obstacles.basis.' + area)}</span></li>`;
    if (TOWNS[area].state === 'quality') {
      const km = on => num(rows.reduce((n, p) => n + ['left', 'right'].filter(d => on(Fit.extras(p, d).quality)).length * p.length_m, 0) / 1000, 1);
      return said({ all: km(Boolean), bad: km(w => Fit.LOW.includes(w)) });
    }
    if (TOWNS[area].state !== 'obstacles') return '';
    const every = rows.flatMap(p => ['left', 'right'].map(d => ({ m: p.length_m, word: p[`survey_sidewalk_${d}_obstacles`] || '', wide: p[`survey_sidewalk_${d}_class_m`] === '≥1.5' })));
    const free = ['0', 'few'], sides = every.filter(every.some(x => free.includes(x.word)) ? x => x.word : x => x.wide), km = f => num(sides.filter(f).reduce((n, x) => n + x.m, 0) / 1000, 1);
    return said({ all: km(() => true), bad: km(x => x.word && !free.includes(x.word)), worst: km(x => ['many', 'over_7'].includes(x.word)) });
  }

  /** The vehicles that the source counted illegally on the sidewalks, all of them, and the streets with the most: the streets of the table above can have none. A count is of the whole side of a block, which can be
      drawn as several stretches, so it counts once. */
  function parked({ T, area, spell, rows }) {
    const counts = new Map(rows.flatMap(p => ['left', 'right'].filter(d => p[`survey_parked_on_sidewalk_${d}`]).map(d => [p[`survey_parked_block_${d}`], { n: p[`survey_parked_on_sidewalk_${d}`], name: p.street_name }]))), sum = new Map();
    let all = 0; for (const { n, name } of counts.values()) { all += n; if (name) sum.set(name, (sum.get(name) || 0) + n); }
    const most = [...sum].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'el')).slice(0, 3).map(([name, n]) => `${spell(name)} (${n})`).join(', ');
    return all ? `<p class="s parked">${T('council.parked', { n: all, sides: counts.size, most, year: TOWNS[area].surveyed })}</p>` : '';
  }

  async function first(t) {
    const { T, num, spell } = t, { R, out } = t.order(t.rows, new Set()), top = R.filter(x => x.s >= .05).slice(0, firsts(t)); if (!top.length) return null;
    const km = f => num(metres(t.rows.filter(f)) / 1000, 1), { points } = t, slopes = await ramps(t, top.flatMap(x => x.r));
    const notes = t.about ? Priority.thin(t.about, t) + Priority.notes(t.about, t.classes, { ...t, part: t.part, paper: true }) : `<p class="s">${T('fix.method')}</p>`;
    return {
      spots: top.map(x => x.r.slice().sort((a, b) => points(b) - points(a) || b.length_m - a.length_m)),
      html: `<section class="new" id="paper-fix"><h2>${T('council.fix')}</h2><p>${T('council.fix_lead')}</p>`
        + table([['', 'i'], [T('council.street')], [T('council.why')], [T('council.points'), 'n']], top.map((x, i) => {
          const [what, near] = t.because(x, new Set()), way = inWay(t, x.r);
          const part = Math.round(x.l) < Math.round(x.all) && `<span class="s">${T('rank.judged', { n: Math.round(x.l), all: Math.round(x.all) })}</span>`; // as in "Fix first": said only where a part could not be judged
          return [i + 1, `<b>${spell(x.n)}</b>`, [`${upper(what)}.${near ? ` ${upper(near)}.` : ''}`, [part, way && `<span class="s hinder">${way}</span>`].filter(Boolean).join(' ')].filter(Boolean).join('<br>'), num(x.s, 1)];
        })) + (top.length === firsts(t) ? more(t, firsts(t), R.length) : '') + (top.some(x => inWay(t, x.r)) ? `<p class="s">${t.sees('obstacles') ? T('council.left_note', { year: TOWNS[t.area].surveyed }) : self.Spots ? T('council.spots_note', { year: TOWNS[t.area].surveyed }) : poor(t, top.flatMap(x => x.r)) + T('council.way_note', { year: TOWNS[t.area].surveyed })}</p>` : '') + (slopes && `<p class="s slopes">${slopes}</p>`) + parked(t) + notes + `<p class="s">${T('rank.left', { out: t.part || !t.about?.out ? out : t.about.out, unknown: km(p => p.need_state === 'unknown'), all: km(() => true) })}</p></section>`,
    };
  }

  async function gaps(t) {
    if (!t.classes.includes('none')) return '';
    const file = await t.use('short-gaps'); if (!file) return '';
    const { T, num, spell } = t, streets = file.find({ rows: t.rows.filter(p => !p.rebuilt), sides: t.newest, onFoot: t.onFoot }), m = v => T('m', { w: num(Math.round(v)) }); if (!streets.length) return '';
    return `<section id="paper-gaps"><h2>${T('short-gaps.title')}</h2><p>${T('council.gaps_lead')}</p>`
      + table([['', 'i'], [T('council.street')], [T('council.side')], [T('council.gap'), 'n'], [T('council.joins'), 'n']], streets.slice(0, gapsShown(t)).map(({ name, gaps: [g] }, i) => {
        const [p, d] = file.longest(g); return [i + 1, `<b>${spell(name)}</b>`, T('walk.' + (d ? p.right_side_is : p.left_side_is)), m(g.m), m(g.joins)];
      })) + more(t, gapsShown(t), streets.length) + `<p class="s">${T('short-gaps.unknown')} ${T('short-gaps.clear')}</p></section>`;
  }

  async function beside(t) {
    if (!t.sees('walk')) return '';
    const pages = ['schools', 'health'], got = await Promise.all(pages.map(k => t.get(`${t.area}-${k}-beside.json`)));
    if (got[0].closed) return `<section id="paper-closed"><p class="un">${t.T('council.closed')}</p></section>`;
    const { T, esc, spell, lang } = t;
    return pages.map((k, n) => {
      const { about, rows } = got[n]; if (!about) return '';
      const here = rows.filter(o => !t.part || o.part === t.part), shown = here.slice(0, places(t));
      return `<section id="paper-${k}"><h2>${T(k + '.title')}</h2><p>${t.part ? `${T('council.district', { n: here.length })} ` : ''}${esc(about[lang])}</p>`
        + (shown.length ? table([['', 'i'], [T('council.place.'+k)], [T('council.beside')]], shown.map((o, i) => [i + 1, `<b>${o.name ? esc(t.written(o.name)) : T(k + '.unnamed')}</b>`, o.streets.map(([name, w]) => `${typeof name === 'string' ? spell(name) : name ? esc(name[lang]) : T('council.nameless')}. ${esc(w[lang])}`).join('<br>')])) : '')
        + more(t, places(t), here.length, '/' + k) + '</section>';
    }).join('').replace(/<\/section>$/, `<p class="s">${T('council.beside_note')}${t.about?.read_on ? '' : ' ' + T('council.beside_osm')}${t.can('summary') ? ' ' + T('council.beside_town') : ''}</p>$&`);
  }

  async function unread(t) {
    if (!t.sees('walk') || t.sees('obstacles')) return '';
    const { T, num, spell } = t, own = Summary.rows, crete = t.can('summary'), sides = crete ? own.sides : t.walks, rows = t.rows.filter(crete ? own.street : t.walked);
    const km = n => num(metres(rows.filter(p => sides(p).filter(Boolean).length === n)) / 1000, 1), { list } = await t.look('unread', t.rows), shown = list.slice(0, unknowns(t));
    return `<section id="paper-unread"><h2>${T('council.unread')}</h2><p>${T('council.unread_lead', { one: km(1), none: km(0), all: num(metres(rows) / 1000, 1) })} ${T(t.classes.includes('none') ? 'unread.unknown' : 'unread.maybe_none')}</p>`
      + (shown.length ? `<p>${T('council.unread_list')}</p>` + table([['', 'i'], [T('council.street')], [T('council.missing')], [T('council.length'), 'n']], shown.map((o, i) => [i + 1, `<b>${spell(o.name)}</b>`, o.text, o.value])) + more(t, unknowns(t), list.length) : '') + '</section>';
  }

  async function planned(t) {
    const file = t.sees('plan') && !t.sees('walk') && await t.use('narrow-plan'); if (!file) return '';
    const { T, num, spell } = t, plan = file.find(t), { read, found, streets } = plan, km = r => num(metres(r) / 1000, 1);
    return `<section id="paper-plan"><h2>${T('narrow-plan.title')}</h2><p class="un">${T('narrow-plan.planned')}</p><p>${T('council.plan_lead', { km: km(found), all: km(read) })}</p>${file.rest(plan, t)}`
      + (streets.length ? table([['', 'i'], [T('council.street')], [T('council.planned')], [T('council.mean'), 'n']], streets.slice(0, TOP).map((o, i) => [i + 1, `<b>${spell(o.name)}</b>`, file.along(o, t), T('m', { w: num(o.w, 1) })])) + more(t, TOP, streets.length) : '')
      + `<p class="s">${T('narrow-plan.list')} ${T('narrow-plan.unknown')}</p></section>`;
  }

  /** The question of the whole town (scripts/build_question.py), or in the report of a district the proposal that its own council can adopt (scripts/build_proposal.py). */
  async function question(t) {
    const text = (await t.get(`${[t.area, t.part].filter(Boolean).join('-')}-question.json`))[t.lang], [title, law] = t.part ? ['council.question_part', 'council.question_part_law'] : ['council.question', 'council.question_law']; if (!text) return '';
    const all = text.map(x => `<p>${t.esc(x)}</p>`), [subject, headline, streets] = all, [ask, , sign] = all.slice(-3), found = all.slice(3, -3), ramps = t.on.access && found.length > 1 ? found.pop() : ''; // the sources are at the end of the report. The ramps stand in the second column, where there is room. With the streets alone in the first, the second is wider
    return `<section id="paper-question"><h2>${t.T(title)}</h2><p class="s">${t.T(law)}</p><div class="un">${subject}${headline}${all.length < 6 ? ask + sign : `<div${found.length || ramps ? '' : ' class="few"'}><div>${streets}${found.join('')}</div><div>${ramps}${ask}${sign}</div></div>`}</div></section>`; // fewer than six: no street is named
  }

  async function pages(t) {
    const { T, area, part, say } = t, walk = t.sees('walk'), where = part ? T(`part.${area}.${part}`) : '', crete = t.can('summary');
    const said = part || !t.on.parts ? say.ttl : null, words = !walk ? null : crete ? { ...Summary.parts(t, area, t.rows), covers: '', clear: '', how: '' }
      : Brief.parts({ ...t, headline: said ? null : n => t.whole[t.lang].replace('{n}', n) }, t.rows.filter(t.walked));
    const { ink, keys } = inks(t), link = target(t);
    const own = (await t.get('findings.json').catch(() => ({})))[area]; // it takes two or three lines of the first page, so the map is that much lower
    const [pressed, asked] = await Promise.all([CantPass.paper(area, t.rows, { ...t, table }), question(t)]);
    const short = { ...t, full: Boolean(pressed && asked) }, top = walk ? await first(short) : null, picture = map({ ...t, own }, ink, top?.spots || []);
    const [plan, gap, near, unknown, qr] = await Promise.all([planned(t), walk ? gaps(short) : '', beside(short), unread(short), code(link)]);
    const headline = said || /<b>(.*?)\.?<\/b>/.exec(words.figures)[1], day = new Date().toLocaleDateString(t.lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
    // the headline is the first figure, so its sentence is not repeated in the list. Its basis is
    const list = document.createElement('div'); list.innerHTML = words?.figures || ''; const lead = list.querySelector('li'); let basis = [say.figure, say.share].filter(Boolean).join(' ');
    if (lead && !crete && lead.querySelector('b').textContent.startsWith(headline)) { basis = (t.sees('obstacles') ? basis + ' ' : '') + lead.querySelector('.s').innerHTML; lead.remove(); }
    list.querySelector('ul')?.insertAdjacentHTML('beforeend', guide(t) + surveyed(t) + partsLeft(t) + checked(t) + mapped(t));
    const swatch = k => `<svg viewBox="0 0 9 3" aria-hidden="true"><path d="M0 1.5h9" stroke="${INK[k][0]}" stroke-width="${INK[k][1] * 1.3}"/></svg>`;
    const html = `<div class="top"><div><p class="kind">${T(walk ? 'council.kind' : 'council.kind_streets')}</p><h1>${T('area.' + area)}</h1><p>${where ? where + '<br>' : ''}${T('council.made', { day })}<br>${T('council.scan')} ${link.replace('https://', '').split('?')[0]}</p></div>${qr}</div>
      ${!walk && t.sees('plan') && !t.on.property_lines ? `<p class="planned">${T('council.planned_band')}</p>` : ''}<p class="say">${headline.replace(/\d+%/, '<b>$&</b>')}.</p><p class="s">${basis}</p>${own ? `<p class="own">${T('council.own', { text: [own[t.lang], own.why?.[t.lang], own.town_hall?.[t.lang]].filter(Boolean).join(' ') })}</p>` : ''}
      <figure><img src="${picture.src}" alt="${T('council.map')}"><figcaption>${keys.map(([k, text]) => `<span>${swatch(k)}${text}</span>`).join('')}${picture.numbers.length ? `<span><b>${top.spots.length > 1 ? `1–${top.spots.length}` : 1}</b> ${T(top.spots.length > 1 ? 'council.key.numbers' : 'council.key.number')}</span>` : ''}</figcaption></figure>
      ${walk ? `<h2>${T('council.figures')}</h2>${list.innerHTML}` : ''}${top?.html || ''}${pressed}${gap}${near}${plan}${unknown}${asked}
      <section id="paper-read"><h2>${T('council.read')}</h2>${walk ? words.covers + words.read + Fit.since(t.rows, T) + words.clear + words.how : `<p>${T(t.sees('plan') ? 'council.no_walks' : 'council.no_walks_road')}</p>`}<p>${T('council.not_said')}</p>${crete ? `<p class="s">${T('council.crete')}</p>` : ''}<p class="s">${t.credits}</p></section>`;
    // a figure stays on one line with its unit, and a Greek unit ends in a full stop, as the sentence may
    return { html: html.replace(/μ\.\./g, 'μ.').replace(/(\d) (?=(?:k?m|χλμ|μ)\b|χλμ\.|μ\.)/g, '$1\u00a0'), name: [T('area.' + area), where].filter(Boolean).join(', ') };
  }

  /** Makes the report and opens the browser's print window, which can also save it as a PDF. */
  async function print(t) {
    const { html, name } = await pages(t), paper = document.getElementById('paper'), style = document.createElement('style'), was = document.title;
    const foot = JSON.stringify(`${name}. ${t.site.replace('https://', '')}`).replace(/</g, '');
    style.textContent = STYLE + (html.includes('hinder"') ? CLOSE : '') + `@page{@bottom-left{content:${foot};font:8pt Commissioner,sans-serif}@bottom-right{content:counter(page) " / " counter(pages);font:8pt Commissioner,sans-serif}}`;
    paper.innerHTML = html;
    for (const a of paper.querySelectorAll('.s a')) try { a.dataset.typed = decodeURI(a.href).replace(/\s/g, encodeURIComponent); } catch { a.dataset.typed = a.href; } // an address in Greek is typed in Greek, not as %CE%A0
    await Promise.all([...paper.querySelectorAll('img')].map(i => i.decode())); await document.fonts.ready;
    document.head.append(style); document.documentElement.classList.add('paper'); document.title = `${t.T('council.file')} ${name}`; // the name of a saved file
    // not on "afterprint", for the reason that summary.js gives
    for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => { style.remove(); document.title = was; }, { once: true, capture: true });
    window.print();
  }
  return { print };
})();
