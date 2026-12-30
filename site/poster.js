/* The poster of a street: one A4 page for a notice board, drawn in the visitor's browser. share.js fetches this when somebody asks for a poster.
   - It says what the picture of the street says (facts() and texts() in picture.js), so planned widths are called planned, and a class stays a class.
   - One figure is large: the narrowest known one, on whichever side it is. The other side stands under it, also when nobody knows it.
   - The bars are to scale. What a wheelchair needs is free space, and the sidewalk's width is not, so the poster never says that somebody can pass.
   - The QR code is made here, by site/vendor/qrcode. It leads to the site's address in data/site.json, not to the one in the address bar, because paper stays when an address goes.
   - Everything can also be read without colour. */
import { qrcode } from './vendor/qrcode/qrcode.js';

const WIDE = 2100, HIGH = 2970, DOTS = 2480 / WIDE; // tenths of a millimetre, printed at 300 dots an inch
const EDGE = 130, WITHIN = WIDE - 2 * EDGE;
const LEAST = 640; // the height of the map and the code
const NEEDS = [[0.9, 'poster.wheelchair'], [1.5, 'poster.passing']]; // metres, as in features/who-fits.js, which has the sources

/** The address in the QR code: the one that people share, with "I can't pass here" on top because its reader stands in that street, at the site's own address and in the language of the poster. */
export const target = (p, part, site, lang) => site + Share.link(p, part).slice(location.origin.length) + '&here' + (lang === 'el' ? '&lang=el' : '');

/** What the poster says large, and under it: {label, big, rest: [text], bar: width in the dataset or null, needs}. */
export function says(t, { s, f, x }) {
  const { T, num } = t, road = f.road && `${T('road')}: ${x.labels[f.foot ? 0 : 1][1]}`;
  if (f.whole) return { label: x.plan ? x.labels[0][0] : x.say, big: x.labels[0][1], rest: [], needs: true };
  if (f.foot) return { label: '', big: x.say, rest: [road].filter(Boolean), needs: false };
  const names = f.unsided ? ['one', 'other'] : [s.left_faces, s.right_faces], items = [];
  [f.left, f.right].forEach((w, i) => {
    const side = T('walk.' + names[i]), least = f.least[i]?.min_m, none = w?.figure === 'none';
    items.push({ label: side, big: none ? T('poster.missing') : x.labels[i * 2][1], none, w, from: w ? w.min_m ?? 0 : Infinity, to: w ? w.max_m ?? Infinity : Infinity });
    if (least < 1.5) items.push({ label: T('poster.obstacle', { side }), big: T('m', { w: num(least) }), w: f.least[i], from: least, to: least });
  });
  if (!f.left && !f.right && items.length === 2) return { label: T('poster.sidewalks'), big: T('poster.unknown'), rest: [road].filter(Boolean), needs: true };
  const [a, b] = items;
  if (items.length === 2 && a.w && b.w && a.big === b.big) return { label: T(a.none ? 'poster.either' : 'poster.both'), big: a.big, rest: [], bar: a.none ? null : a.w, needs: true };
  items.sort((a, b) => !a.w - !b.w || a.to - b.to || a.from - b.from);
  const [top, ...rest] = items;
  return { label: top.label, big: top.big, rest: rest.map(o => `${o.label}: ${o.none ? T('width.zero') : o.big}`), bar: top.none ? null : top.w, needs: true };
}

/** Where the stretch is: its town, its length and the streets at its two ends. */
function where({ T, lang, rows }, p) {
  const key = c => c.map(v => v.toFixed(5)).join(), name = n => (lang === 'el' || !n ? n : latin(n)), town = T('area.' + p.settlement), n = Math.round(p.length_m);
  const [a, b] = [p.xy[0], p.xy.at(-1)].map(c => rows.find(o => o.street_name && name(o.street_name) !== name(p.street_name) && [o.xy[0], o.xy.at(-1)].some(e => key(e) === key(c)))?.street_name).map(x => x && name(x));
  return a && b && a !== b ? T('poster.between', { town, n, a, b }) : a || b ? T('poster.beside', { town, n, a: a || b }) : T('poster.stretch', { town, n }) + (p.block ? `, ${p.block.where(lang, name)}` : '');
}

/** The streets around, in grey with their names, and the stretch itself on top. */
function map(c, { rows, lang, T }, p, [x, y, w, h], colour, D) {
  const [lon, lat] = Summary.middle(p.xy), east = 111320 * Math.cos(lat * Math.PI / 180), flat = q => q.map(([a, b]) => [(a - lon) * east, (lat - b) * 110950]);
  const own = flat(p.xy), xs = own.map(q => q[0]), ys = own.map(q => q[1]), mid = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
  const k = Math.min(w / 260, .7 * w / (Math.max(...xs) - Math.min(...xs)), .7 * h / (Math.max(...ys) - Math.min(...ys))); // at least 260 m across, and all of the stretch
  const at = q => q.map(([a, b]) => [x + w / 2 + (a - mid[0]) * k, y + h / 2 + (b - mid[1]) * k]);
  const path = q => { c.beginPath(); q.forEach(([a, b], i) => (i ? c.lineTo(a, b) : c.moveTo(a, b))); };
  const near = rows.filter(o => o !== p).map(o => ({ o, q: at(flat(o.xy)) })).filter(({ q }) => Math.max(...q.map(v => v[0])) > x && Math.min(...q.map(v => v[0])) < x + w && Math.max(...q.map(v => v[1])) > y && Math.min(...q.map(v => v[1])) < y + h);
  const line = at(own), wide = Math.max(14, Math.min(34, 7 * k));
  c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip(); c.lineCap = c.lineJoin = 'round';
  for (const { o, q } of near) { path(q); c.lineWidth = o.on_foot || ['pedestrian', 'steps'].includes(o.road_class) ? wide * .5 : wide; c.strokeStyle = '#c4c8c8'; c.stroke(); }
  path(line); c.lineWidth = wide + 34; c.strokeStyle = '#fff'; c.stroke(); c.lineWidth = wide + 18; c.strokeStyle = '#000'; c.stroke(); c.lineWidth = wide; c.strokeStyle = colour; c.stroke();
  // a name goes once on the longest straight part of its street, where it meets no other name and not the stretch
  const taken = [], size = 42, spots = new Map();
  for (let i = 1; i < line.length; i++) for (let j = 0; j <= 8; j++) taken.push([line[i - 1][0] + (line[i][0] - line[i - 1][0]) * j / 8, line[i - 1][1] + (line[i][1] - line[i - 1][1]) * j / 8]);
  for (const { o, q } of near) if (o.street_name && (lang === 'el' || !p.street_name ? o.street_name !== p.street_name : latin(o.street_name) !== latin(p.street_name))) for (let i = 1; i < q.length; i++) {
    const long = Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]);
    if (long > 150) (spots.get(o.street_name) || spots.set(o.street_name, []).get(o.street_name)).push([long, q[i - 1], q[i]]);
  }
  c.font = D.font(600, size); c.textAlign = 'center'; c.fillStyle = '#000'; c.strokeStyle = '#fff'; c.lineWidth = 14;
  for (const [n, list] of spots) for (const [, a, b] of list.sort((a, b) => b[0] - a[0])) {
    const text = lang === 'el' ? n : latin(n), half = c.measureText(text).width / 2, m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    let turn = Math.atan2(b[1] - a[1], b[0] - a[0]); if (Math.abs(turn) > Math.PI / 2) turn += turn > 0 ? -Math.PI : Math.PI;
    const u = [Math.cos(turn), Math.sin(turn)], points = Array.from({ length: 9 }, (_, i) => [m[0] + u[0] * half * (i / 4 - 1), m[1] + u[1] * half * (i / 4 - 1)]);
    if (points.some(([a, b]) => a < x + 30 || a > x + w - 30 || b < y + 40 || b > y + h - 40 || (a > x + w - 150 && b < y + 200) || taken.some(v => Math.hypot(v[0] - a, v[1] - b) < size * 1.5))) continue;
    taken.push(...points);
    c.save(); c.translate(...m); c.rotate(turn); c.strokeText(text, 0, size * .34); c.fillText(text, 0, size * .34); c.restore();
    break;
  }
  c.fillStyle = '#fff'; c.fillRect(x + w - 120, y, 120, 170); c.fillStyle = '#000';
  c.beginPath(); c.moveTo(x + w - 60, y + 24); c.lineTo(x + w - 30, y + 96); c.lineTo(x + w - 60, y + 80); c.lineTo(x + w - 90, y + 96); c.closePath(); c.fill(); c.font = D.font(800, 46); c.fillText(T('poster.north'), x + w - 60, y + 146);
  c.restore(); c.lineWidth = 5; c.strokeStyle = '#000'; c.strokeRect(x, y, w, h);
}

function code(c, text, x, y, size) {
  const q = qrcode(0, 'M'); q.addData(text); q.make();
  const n = q.getModuleCount(), m = size / n;
  c.fillStyle = '#000';
  for (let r = 0; r < n; r++) for (let i = 0; i < n; i++) if (q.isDark(r, i)) { const a = Math.round((x + i * m) * DOTS), b = Math.round((y + r * m) * DOTS); c.fillRect(a / DOTS, b / DOTS, (Math.round((x + (i + 1) * m) * DOTS) - a) / DOTS, (Math.round((y + (r + 1) * m) * DOTS) - b) / DOTS); }
}

function draw(t, p, made, site) {
  const { T, num, lang } = t, { x, f, town } = made, D = Picture.drawing, C = D.palette(), said = says(t, made);
  const canvas = document.createElement('canvas'); canvas.width = 2480; canvas.height = Math.round(HIGH * DOTS);
  const c = canvas.getContext('2d'); c.scale(DOTS, DOTS);
  const write = (text, y, o) => D.write(c, text, o.x ?? EDGE, y, { width: WITHIN, color: '#000', to: o.from, ...o });
  const colour = x.plan ? C.planned : said.bar ? C[D.shade(said.bar)] : f.foot ? C.ped : said.big === T('poster.missing') ? C.w0 : C.unknown;

  const place = where(t, p), bars = said.needs ? NEEDS.map(([w, key]) => ({ text: T(key, { w: num(w) }), sure: w, most: w, need: true })) : [], w = said.bar;
  if (w) bars.unshift({ text: `${said.label}: ${said.big}`, sure: w.min_m ?? 0, most: w.max_m ?? w.min_m + .5 });
  const metre = Math.min(1000, WITHIN / Math.max(1.5, ...bars.map(b => b.most)));

  // from the foot upwards
  const day = new Date().toLocaleDateString(lang === 'el' ? 'el-GR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric' });
  const notes = [w && T('poster.total'), w && w.min_m !== w.max_m && T('poster.range'), x.unsided, bars.length && T('poster.needs')].filter(Boolean).join(' ');
  const known = f.whole || f.left || f.right || f.road; // without a width there is no licence of one
  const source = [x.used, town.credit[lang] + '.', known && town.licence && T('poster.licence', { licence: town.licence }), town.commercial_use === 'no' && T('poster.not_commercial'), T('poster.made', { day })].filter(Boolean).join(' ');

  // the figure gives way when the street has a long name and much to say, because the map and the code need their place
  let top, foot;
  for (const large of [470, 380, 300, 230, 170]) { [top, foot] = page(large); if (foot - top >= LEAST) break; }
  function page(large) {
    c.fillStyle = '#fff'; c.fillRect(0, 0, WIDE, HIGH);
    let y = write(x.name, 90, { weight: 800, from: 250, single: 170, to: 120, most: 2, gap: 1.02 });
    y = write(place, y + 14, { from: 70, single: 58, to: 50, most: 2 });
    y += 34; c.fillStyle = '#000'; c.fillRect(EDGE, y, WITHIN, 12); y += 30;
    if (x.plan) { c.fillRect(EDGE, y + 6, WITHIN, 124); D.write(c, x.plan, EDGE + 34, y + 14, { weight: 800, from: 88, to: 50, width: WITHIN - 68, color: '#fff' }); y += 152; }
    if (said.label) y = write(said.label, y, { weight: 800, from: 100, to: 64 });
    y = write(said.big, y + (said.label ? 4 : 26), { weight: 800, from: large, single: Math.min(250, large * .8), to: 120, most: 2, gap: 1.02 });
    for (const text of said.rest) y = write(text, y + 6, { from: 76, to: 50 });

    y += 34;
    for (const b of bars) {
      y = write(b.text, y, { from: 60, to: 42, weight: b.need ? 600 : 800 }) + 6;
      const high = b.need ? 34 : 62, long = Math.max(b.most * metre, 6);
      if (b.need) { c.fillStyle = '#000'; c.fillRect(EDGE, y, long, high); } else {
        c.fillStyle = colour; c.fillRect(EDGE, y, b.sure * metre, high);
        if (b.most > b.sure) D.hatch(c, EDGE + b.sure * metre, y, (b.most - b.sure) * metre, high, colour);
        c.lineWidth = 6; c.strokeStyle = '#000'; c.strokeRect(EDGE + 3, y + 3, long - 6, high - 6);
      }
      y += high + 24;
    }

    let foot = HIGH - 100;
    foot = write(source, foot, { from: 33, to: 25, most: 5, gap: 1.24, up: true });
    if (notes) foot = write(notes, foot - 12, { from: 38, to: 28, most: 4, gap: 1.22, up: true });
    return [y + 30, foot - 34];
  }

  const link = target(p, t.part, site, lang), short = `${site.replace('https://', '')}/${p.settlement}`, right = 580, high = foot - top;
  map(c, t, p, [EDGE, top, WITHIN - right - 60, high], colour, D);
  const left = WIDE - EDGE - right, size = Math.min(right, high - 190);
  code(c, link, left, top, size);
  let under = write(T('poster.scan'), top + size + 14, { x: left, weight: 800, from: 60, to: 40, width: right, most: 2, gap: 1.06 });
  write(short, under + 4, { x: left, from: 40, to: 24, width: right });
  const spoken = [x.name, place, x.plan, [said.label, said.big].filter(Boolean).join(': '), ...said.rest, ...bars.filter(b => b.need).map(b => b.text), notes, source].filter(Boolean).join('. ').replace(/\.\./g, '.');
  return { canvas, link, spoken, high };
}
/** The height that the map and the code get, for the tests. */
export const room = (t, p, made) => draw(t, p, made, 'https://example.org').high;

/** A PDF of one A4 page with a JPEG picture on it, so that a print shop gets the right size. */
export function pdf(jpeg, { width, height }, title) {
  const text = new TextEncoder(), parts = [], at = []; let size = 0;
  const put = x => { const b = typeof x === 'string' ? text.encode(x) : x; parts.push(b); size += b.length; };
  const object = (head, stream) => { at.push(size); put(`${at.length} 0 obj\n${head}\n`); if (stream) { put('stream\n'); put(stream); put('\nendstream\n'); } put('endobj\n'); };
  const show = text.encode('q 595.28 0 0 841.89 0 0 cm /I Do Q'), name = 'FEFF' + Array.from({ length: title.length }, (_, i) => title.charCodeAt(i).toString(16).padStart(4, '0')).join('');
  put('%PDF-1.4\n');
  object('<</Type/Catalog/Pages 2 0 R>>'); object('<</Type/Pages/Kids[3 0 R]/Count 1>>');
  object('<</Type/Page/Parent 2 0 R/MediaBox[0 0 595.28 841.89]/Resources<</XObject<</I 5 0 R>>>>/Contents 4 0 R>>');
  object(`<</Length ${show.length}>>`, show);
  object(`<</Type/XObject/Subtype/Image/Width ${width}/Height ${height}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${jpeg.length}>>`, jpeg);
  object(`<</Title<${name}>>>`);
  const table = size;
  put(`xref\n0 7\n0000000000 65535 f \n${at.map(n => `${String(n).padStart(10, '0')} 00000 n \n`).join('')}trailer\n<</Size 7/Root 1 0 R/Info 6 0 R>>\nstartxref\n${table}\n%%EOF`);
  return new Blob(parts, { type: 'application/pdf' });
}

/** Prints the picture alone, over the whole sheet. index.html hides the rest of the page while it has the class "paper", which summary.js takes off again. */
async function print(src, alt) {
  const paper = document.getElementById('paper'), style = document.createElement('style'), img = new Image();
  style.textContent = '@page{size:A4 portrait;margin:0}@media print{#paper img{display:block;width:100vw;height:100vh;object-fit:contain}}';
  img.src = src; img.alt = alt; paper.replaceChildren(img); await img.decode();
  document.head.append(style); document.documentElement.classList.add('paper');
  for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => style.remove(), { once: true, capture: true });
  window.print();
}

const kept = [];
/** Fills the box in "Share this street". t: as Share.open() has it. made: what Picture.make() gave. */
export async function poster(box, t, p, made) {
  const { T, esc } = t, { site, text } = await t.get('later-poster.json');
  Object.assign(TEXT, text);
  const { canvas, link, spoken } = draw(t, p, made, site), jpeg = await new Promise(done => canvas.toBlob(done, 'image/jpeg', .92));
  const file = pdf(new Uint8Array(await jpeg.arrayBuffer()), canvas, made.x.name);
  canvas.width = 0; // a phone gets its memory back
  kept.splice(0).forEach(URL.revokeObjectURL);
  const [src, href] = [jpeg, file].map(b => URL.createObjectURL(b)); kept.push(src, href);
  box.innerHTML = `<div class="b" style="margin:12px 0"><button id="poster-print">${T('poster.print')}</button><a class="bt" id="poster-save" href="${href}" download="${esc(made.file.name.replace(/\.png$/, '-A4.pdf'))}">${T('poster.save')}</a></div>
    <img src="${src}" width="2480" height="3507" data-link="${esc(link)}" alt="${esc(spoken)}" style="display:block;width:100%;height:auto;border:1px solid var(--line)">`;
  box.querySelector('#poster-print').onclick = () => print(src, spoken).catch(e => t.fault(e, 'printing a poster'));
}
