// {"on": ["street"], "view": "walk", "needs": "measured", "act": true}
/* "See it with proper sidewalks": the chosen stretch cut across as it is today, and below it the same street with sidewalks of a proper width, to save or to send.
   - The total width stays what the source says. What the sidewalks gain, the road loses, and the picture says how much and what the road has room for before and after.
   - PROPER are the widths of the Greek decision of 2022 on public spaces (Government Gazette B 6213, articles 4 and 6): 2.05 m, and where that does not fit 1.50 m of clear passage
     with the 0.20 m of the kerb. A sidewalk that is wider already stays as it is, so nobody loses one.
   - The road keeps at least LANE, what the same decision (articles 6 and 15) asks for emergency vehicles. Where two proper sidewalks and that do not fit, one level street is drawn.
   - A range counts at its worst for the road: what is drawn as possible is possible for every width in the range. Where only a part of the range allows it, nothing is drawn.
   - What the road has room for is worked out from ROOM and says nothing about how it is used: the data has neither parking places nor traffic.
   Nothing here is a design, and no cost is given. tests/test_proper_sidewalk.py works the outcome of every stretch out again. */
import { middle, planar } from './whole-street.js';
import { beside as nameless } from '../nameless.js';
import { verdict, person, wheelchair } from './to-scale.js';

export const PROPER = [2.05, 1.7], LANE = 3.5;
const PARKED = 2, MOVING = 3; // metres of a row of parked cars and of a lane, from the Global Street Design Guide
const ROOM = [[10, 'two_both', 'PLLP'], [8, 'two_row', 'LLP'], [6, 'two', 'LL'], [5.5, 'one_row', 'OP'], [LANE, 'one', 'O'], [0, 'less', '']];
const WIDTH = { P: PARKED, L: MOVING, O: LANE };
const round = v => Math.round(v * 100) / 100, low = w => w.min_m ?? 0, high = w => w.max_m ?? Infinity;
export const room = w => ROOM.find(([from]) => w >= from);

/** What can be drawn for the facts of a stretch (Picture.facts): {is, to, sides, road, total}, with each width as [least, most].
    is "fits", "level" for one level street, or why nothing is drawn: "unknown", "already", "one", "unsure", "narrow", "tiny". */
export function plan(f) {
  const { left, right, road } = f;
  if (f.state !== 'existing' || f.foot || !left || !right || !road) return { is: 'unknown' };
  const two = [left, right], sum = fn => round(fn(left) + fn(right) + fn(road)), total = [sum(low), sum(high)];
  // a class that begins at 2 m is left alone: the 5 cm to 2.05 m cannot be read from it
  const gains = (w, to) => (w.figure === 'class' && low(w) >= 2 ? [0, 0] : [Math.max(0, to - high(w)), Math.max(0, to - low(w))]);
  if (two.every(w => gains(w, PROPER[0])[1] === 0)) return { is: 'already', to: PROPER[0] };
  let may = false;
  for (const to of PROPER) {
    const g = two.map(w => gains(w, to)), least = round(low(road) - g[0][1] - g[1][1]), most = round(high(road) - g[0][0] - g[1][0]);
    if (g.every(([, b]) => b === 0)) return { is: 'already', to };
    if (least >= LANE) return { is: 'fits', to, total, road: [least, most], gives: [round(g[0][0] + g[1][0]), round(g[0][1] + g[1][1])],
      sides: two.map((w, i) => (g[i][1] ? [Math.max(to, low(w)), Math.max(to, high(w))] : null)) }; // null for a sidewalk that stays
    may ||= most >= LANE;
  }
  if (may) return { is: 'unsure' };
  if (two.some(w => low(w) >= PROPER[1])) return { is: 'one' };
  return { is: total[0] >= LANE ? 'level' : total[1] < LANE ? 'tiny' : 'narrow', total };
}

const WIDE = 1080, HIGH = 1350, SIDE = 64, KERB = 0.12, OPEN = 0.5; // pixels, and metres: the height of a kerb and how far a width without an upper end is drawn
let last;

/** One of the two streets. sides and road are [least, most] in metres, walls its left and right end in pixels, m the pixels of a metre. */
function section(c, D, C, { ground, walls, m, sides, road, colours, level, stand }) {
  const slab = 40, foot = ground + slab, kerb = KERB * m, [x0, x3] = walls;
  c.fillStyle = C.bld; c.fillRect(0, ground - 196, x0, 196); c.fillRect(x3, ground - 170, WIDE - x3, 170);
  c.fillStyle = C.soft; c.globalAlpha = 0.35; c.fillRect(0, ground, x0, slab); c.fillRect(x3, ground, WIDE - x3, slab); c.globalAlpha = 1;
  const someone = (who, x, y) => {
    if (who === 'pram') { D.pram(c, x - 0.38 * m, y, m, C); x += 0.42 * m; }
    c.save(); c.translate(x, y); c.scale(m, m); c.fillStyle = c.strokeStyle = C.ink; c.lineCap = c.lineJoin = 'round'; (who === 'wheelchair' ? wheelchair : person)(c, C); c.restore();
  };
  if (level) {
    c.fillStyle = C.ped; c.fillRect(x0, ground, x3 - x0, slab);
    const mid = (x0 + x3) / 2, half = (LANE * m) / 2; c.save(); c.strokeStyle = C.land; c.lineWidth = 4; c.setLineDash([12, 9]);
    for (const x of [mid - half, mid + half]) { c.beginPath(); c.moveTo(x, ground); c.lineTo(x, foot); c.stroke(); }
    c.restore();
    const at = Math.min((x3 - x0) / 4, 1.6 * m); someone('wheelchair', mid - at, ground); someone('pram', mid + at, ground);
    return [[x0, x3]];
  }
  const x1 = x0 + sides[0][1] * m, x2 = x3 - sides[1][1] * m, spare = (x2 - x1 - road[0] * m) / 2; // the sure part of the road is in its middle
  c.fillStyle = C.ink; c.fillRect(x1 + spare, ground, road[0] * m, slab);
  if (spare > 0.5) { D.hatch(c, x1, ground, spare, slab, C.ink); D.hatch(c, x2 - spare, ground, spare, slab, C.ink); }
  sides.forEach(([least, most], i) => {
    const top = ground - kerb, sure = least * m, rest = (most - least) * m; c.fillStyle = colours[i];
    if (!most) { c.fillRect(i ? x3 - 5 : x0 - 5, top, 10, foot - top); return; } // a red edge where the sidewalk would be
    c.fillRect(i ? x3 - sure : x0, top, sure, foot - top);
    if (rest > 0.5) D.hatch(c, i ? x2 : x0 + sure, top, rest, foot - top, colours[i]);
  });
  // the cars that the road has room for: parked ones along the kerb, the others in the middle of what is left
  const strips = room(road[0])[2], from = x1 + spare, to = x2 - spare; let a = from, b = to;
  c.globalAlpha = 0.45;
  if (strips[0] === 'P') { D.car(c, a + (PARKED * m) / 2, ground, m, C); a += PARKED * m; }
  if (strips.at(-1) === 'P') { D.car(c, b - (PARKED * m) / 2, ground, m, C); b -= PARKED * m; }
  c.globalAlpha = 1;
  const lanes = strips.replaceAll('P', ''), all = [...lanes].reduce((s, k) => s + WIDTH[k] * m, 0); let x = (a + b - all) / 2;
  for (const k of lanes) { D.car(c, x + (WIDTH[k] * m) / 2, ground, m, C); x += WIDTH[k] * m; }
  // who does not fit on their sidewalk is in the road beside it, in front of the cars
  stand.forEach(({ who, need, on }, i) => {
    const half = (need * m) / 2, way = i ? -1 : 1, start = on ? (i ? x3 : x0) : (i ? x2 : x1); someone(who, start + way * (half + (on ? 0 : 0.1 * m)), on ? ground - kerb : ground);
  });
  return [[x0, x1], [x1, x2], [x2, x3]];
}

function draw(f, p, x) {
  const D = Picture.drawing, C = D.palette(), canvas = document.createElement('canvas'), width = WIDE - 2 * SIDE; canvas.width = WIDE; canvas.height = HIGH;
  const c = canvas.getContext('2d'), two = [f.left, f.right]; c.fillStyle = C.sea; c.fillRect(0, 0, WIDE, HIGH);
  let y = D.write(c, x.name, SIDE, 28, { weight: 800, from: x.beside ? 64 : 84, to: 46, width, color: C.ink, gap: 1.04 });
  y = D.write(c, x.where, SIDE, y, { from: x.beside ? 28 : 32, to: 24, width, most: x.beside ? 2 : 1, color: C.ink });
  D.write(c, x.say, SIDE, y + 4, { weight: 800, from: 50, to: 34, width, color: C.ink });

  // both streets have one scale and the same walls
  const end = w => (w.figure === 'none' ? 0 : w.max_m ?? Math.max(low(w) + OPEN, p.to || 0)), now = [f.left, f.right].map(w => [low(w), end(w)]), road = [low(f.road), f.road.max_m ?? low(f.road) + OPEN];
  const total = now[0][1] + now[1][1] + road[1], m = Math.min(92, (WIDE - 2 * 60) / total), walls = [(WIDE - total * m) / 2, (WIDE + total * m) / 2];
  const stand = [['wheelchair', 0.9], ['pram', 1.5]].map(([who, need], i) => ({ who, need, on: ['fits', 'unsure'].includes(verdict(two[i], f.least[i], need)) }));
  const band = (top, title, labels, street) => {
    c.fillStyle = C.land; c.fillRect(0, top + 238, WIDE, 142);
    const parts = section(c, D, C, { ground: top + 206, walls, m, ...street });
    c.font = D.font(800, 34); const w = c.measureText(title).width; c.fillStyle = C.ink; c.fillRect(SIDE, top - 28, w + 36, 52); c.fillStyle = C.land; c.fillText(title, SIDE + 18, top + 10);
    c.textAlign = 'center'; const col = width / labels.length;
    labels.forEach(([label, w], i) => {
      const to = SIDE + col * (i + 0.5), a = (parts[i][0] + parts[i][1]) / 2, foot = top + 246;
      c.strokeStyle = C.ink; c.lineWidth = 3; c.beginPath(); c.moveTo(a, foot + 4); c.lineTo(a, foot + 11); c.lineTo(to, foot + 20); c.lineTo(to, foot + 28); c.stroke();
      const under = D.write(c, w, to, foot + 26, { weight: 800, from: 46, to: 30, width: col - 20, color: C.ink, gap: 1.06 }); D.write(c, label, to, under, { from: 27, to: 21, width: col - 14, color: C.ink });
    });
    c.textAlign = 'left';
  };
  band(252, x.today, x.before, { sides: now, road, colours: two.map(w => C[D.shade(w)]), stand });
  const sides = p.is === 'fits' && p.sides.map((s, i) => (s ? [s[0], s[1] === Infinity ? now[i][1] : s[1]] : now[i]));
  band(640, x.then, x.after, p.is === 'level' ? { level: true } : { sides, road: [p.road[0], total - sides[0][1] - sides[1][1]], colours: sides.map((s, i) => (p.sides[i] ? C[D.shade({ min_m: s[0] })] : C[D.shade(two[i])])), stand: stand.map(s => ({ ...s, on: true })) });

  y = 1030; for (const [i, l] of x.gives.entries()) y = D.write(c, l, SIDE, y, { weight: i ? 600 : 800, from: i ? 31 : 36, to: 24, width, most: x.gives.length > 1 ? 1 : 3, color: C.ink, gap: 1.2 });
  const small = { from: 21, to: 17, width, color: C.ink, gap: 1.22, up: true };
  y = D.write(c, x.site, SIDE, HIGH - 16, { ...small, weight: 800, from: 30, to: 24 });
  y = D.write(c, x.sources, SIDE, y - 2, { ...small, most: 2 });
  D.write(c, x.notes, SIDE, y - 2, { ...small, most: 3 });
  return canvas;
}

export default {
  async street(box, app) {
    const { street: p, part, T, num, spell, get } = app, lang = document.documentElement.lang, t = (k, v) => T('proper-sidewalk.' + k, v);
    const tell = (is, v) => { box.innerHTML = `<p>${t('is.' + is, v)}</p><details class="rest"><summary>${t('how')}</summary><p class="s">${t('method')}</p></details>`; };
    // the side of a divided road that faces the other carriageway is no sidewalk
    const beside = p.street_name ? app.rows.filter(o => o.street_name === p.street_name) : [];
    const all = beside.length ? planar(beside) : [], own = all.find(o => o.p === p);
    if (own && [0, 1].some(side => middle(own, side, all))) return tell('divided');
    box.innerHTML = `<p class="s" role="status">${T('sharing.drawing')}</p>`;
    await Share.drawer(get);
    const [index, there, where] = await Promise.all([get('data/v1/index.json'), Picture.near(get, p.xy[0]), nameless(p, lang),
      ...[600, 800].map(w => document.fonts.load(Picture.drawing.font(w, 40), 'Αα Aa').catch(() => 0))]);
    const s = there.find(o => o.id === p.id && o.town === p.settlement), f = Picture.facts(s), found = plan(f), m = v => T('m', { w: num(v) });
    if (!['fits', 'level'].includes(found.is)) return tell(found.is, { w: num(found.to ?? 0), lane: num(LANE) });

    const name = document.createElement('i'); name.innerHTML = p.street_name ? spell(p.street_name) : T('card.unnamed');
    const x = Picture.texts({ T, num, lang, name: name.textContent, beside: where }, s, f, index), url = `${Share.link(p, part)}&here`, level = found.is === 'level';
    const span = ([a, b]) => (b === Infinity ? T('width.from', { w: num(a) }) : a === b ? m(a) : T('m', { w: `${num(a)}–${num(b)}` })), has = w => t('room.' + room(w)[1]), before = has(low(f.road)), after = !level && has(found.road[0]);
    const exact = [f.left, f.right, f.road].every(w => w.min_m === w.max_m), least = (v, sure = exact) => (sure ? v : t('least', { room: v })); // a range counts at its lower end
    x.say = t('say'); x.today = t('today'); x.then = t(level ? 'level' : 'then'); x.before = x.labels;
    x.after = level ? [[t('level_label', { w: num(LANE) }), span(found.total)]] : x.labels.map(([label, w], i) => (i === 1 ? [label, span(found.road)] : [label.split(',')[0], found.sides[i / 2] ? span(found.sides[i / 2]) : w]));
    x.gives = (level ? [t('gives.level', { w: num(LANE) })] : [t('gives.road', { w: span(found.gives) }), ...(before === after ? [t('gives.same', { room: least(after) })] : [t('gives.before', { room: least(before, f.road.min_m === f.road.max_m) }), t('gives.after', { room: least(after) })])]).map(l => l.replace(/\.\.$/, '.'));
    x.notes = [t('illustration'), level ? '' : t('room'), !exact && T('sharing.range'), f.unsided && T('sharing.unsided')].filter(Boolean).join(' ');

    const canvas = draw(f, found, x), blob = await new Promise(done => canvas.toBlob(done, 'image/png'));
    if (!box.isConnected) return; // the visitor went on to another street
    if (last) URL.revokeObjectURL(last);
    last = URL.createObjectURL(blob);
    box.innerHTML = `<img width="${WIDE}" height="${HIGH}" style="display:block;width:100%;height:auto;margin:0 0 12px"><div class="b"><a class="bt">${T('sharing.save')}</a></div><p class="s" role="status"></p>
      <details class="rest"><summary>${t('how')}</summary><p class="s">${t('method')}</p></details>`;
    const img = box.querySelector('img'), save = box.querySelector('.bt'), line = box.querySelector('[role=status]'), list = l => l.map(o => o.join(': ')).join(', ');
    img.src = save.href = last; img.alt = [x.name, x.where, x.say, `${x.today}: ${list(x.before)}`, `${x.then}: ${list(x.after)}`, ...x.gives, x.notes, x.sources].join('. ').replace(/([.;?])\./g, '$1');
    save.download = `${p.settlement}-${(p.street_name ? x.name : p.id).replace(/[^\p{L}\p{N}]+/gu, '-')}-${t('file')}.png`;
    const send = { files: [new File([blob], save.download, { type: 'image/png' })], text: `${t(level ? 'message.level' : 'message.fits', { street: [x.name, where].filter(Boolean).join(', '), town: Share.place(p, document.documentElement.lang, T) })}\n${url}` };
    if (!navigator.canShare?.(send)) return;
    save.insertAdjacentHTML('beforebegin', `<button class="send">${T('sharing.send')}</button>`);
    box.querySelector('.send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') line.textContent = T('sharing.not_sent'); });
  },
};
