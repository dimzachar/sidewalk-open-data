// {"on": ["street"]}
/* "See it to scale": the chosen street cut across, with a car on its road and somebody on its sidewalks, to look at, to save or to send.
   - What is known comes from Picture.facts(), as in the picture of "Share this street": a range is striped, an unread side is a "?", and a planned width says so.
     Only one stretch is drawn, and never a volunteer's tag or an estimate.
   - The whole street is small, so its two sidewalks are drawn a second time, closer and at one scale of their own.
   - The visitor chooses who walks. Each needs a width that an official guide asks for (WHO; the sources are in to-scale.method), drawn as a frame around them.
     What does not fit on the sidewalk is red. The verdict follows the rules of who-fits.js: a range is wide enough only when all of it is.
   - It is the total width, never the clear passage. No source gives the place and size of poles, trees and parked cars, so none is drawn. Where one marks something in the way, the words say so.
   tests/test_to_scale.py works the verdicts out again from the dataset. */
import { beside as nameless } from '../nameless.js';

const WHO = {
  person: { need: 0.7, name: 'to-scale.person', say: 'to-scale.say.person' },
  wheelchair: { need: 0.9, name: 'to-scale.wheelchair', say: 'to-scale.say.wheelchair' },
  passing: { need: 1.5, name: 'to-scale.passing', say: 'to-scale.say.passing' },
};
const SAYS = { fits: 'to-scale.is.fits', narrow: 'to-scale.is.narrow', obstacle: 'to-scale.is.obstacle', none: 'to-scale.is.none', hindered: 'to-scale.is.hindered', unsure: 'to-scale.is.unsure', unknown: 'to-scale.is.unknown' };
const WIDE = 1080, HIGH = 1350, SIDE = 64, KERB = 0.12; // pixels, and the height of a kerb in metres
const BLANK = { walk: 1.5, road: 4 }; // metres given to what nobody measured, which is marked as not to scale
let who = 'wheelchair', last;
const tall = () => (who === 'wheelchair' ? 1.5 : 1.85); // metres, the height of the frame

/** Whether somebody who needs so many metres fits on a sidewalk. least is what an obstacle leaves of it, where that was measured. marked: a source marks something in the way there that this drawing does not show, inWay() in ../fit.js. */
export function verdict(w, least, need, marked) {
  if (!w) return 'unknown';
  if (w.figure === 'none') return 'none';
  if (w.figure === 'class' ? w.max_m != null && w.max_m <= need : w.min_m < need) return 'narrow';
  if (least && least.min_m < need) return 'obstacle';
  return w.min_m != null && w.min_m >= need ? (marked ? 'hindered' : 'fits') : 'unsure';
}

// ---- those who walk, seen from the front. Drawn in metres, with the feet at 0
export function person(c, C) {
  c.beginPath(); c.arc(0, -1.57, 0.13, 0, 7); c.fill();
  c.beginPath(); c.roundRect(-0.2, -1.4, 0.4, 0.66, 0.12); c.fill();
  c.lineWidth = 0.1; c.beginPath();
  for (const s of [-1, 1]) { c.moveTo(s * 0.2, -1.3); c.lineTo(s * 0.23, -0.82); }
  c.stroke();
  c.lineWidth = 0.15; c.beginPath();
  for (const s of [-1, 1]) { c.moveTo(s * 0.1, -0.8); c.lineTo(s * 0.1, -0.08); }
  c.stroke();
}
export function wheelchair(c, C) {
  c.beginPath(); c.arc(0, -1.22, 0.13, 0, 7); c.fill();
  c.beginPath(); c.roundRect(-0.2, -1.05, 0.4, 0.56, 0.12); c.fill();
  c.lineWidth = 0.09; c.beginPath();
  for (const s of [-1, 1]) { c.moveTo(s * 0.19, -0.96); c.lineTo(s * 0.29, -0.76); c.lineTo(s * 0.29, -0.62); }
  c.stroke();
  c.lineWidth = 0.13; c.beginPath();
  for (const s of [-1, 1]) { c.moveTo(s * 0.1, -0.52); c.lineTo(s * 0.1, -0.16); }
  c.stroke();
  c.lineWidth = 0.05; c.beginPath(); c.moveTo(-0.3, -0.47); c.lineTo(0.3, -0.47); c.moveTo(-0.19, -0.1); c.lineTo(0.19, -0.1); c.stroke();
  for (const s of [-1, 1]) { // the big wheels, with a light rim between them and the arms
    c.fillStyle = C.land; c.beginPath(); c.roundRect(s * 0.315 - 0.055, -0.63, 0.11, 0.63, 0.05); c.fill();
    c.fillStyle = C.ink; c.beginPath(); c.roundRect(s * 0.315 - 0.035, -0.61, 0.07, 0.61, 0.035); c.fill();
  }
}
/** Who was chosen, in the middle of x metres of their own. */
function walker(c, D, x, y, m, C) {
  if (who === 'passing') { D.pram(c, x - 0.38 * m, y, m, C); x += 0.42 * m; }
  c.save(); c.translate(x, y); c.scale(m, m); c.fillStyle = c.strokeStyle = C.ink; c.lineCap = c.lineJoin = 'round';
  (who === 'wheelchair' ? wheelchair : person)(c, C);
  c.restore();
}

/** Draws the street across a box. x0 is where it begins, at the wall on its left, and m the pixels of a metre. */
function cut(c, D, C, f, { x, y, w, h, x0, m, ground, near }, mark) {
  const { need } = WHO[who], one = f.whole || f.foot, slab = y + h - ground;
  const sides = one ? [] : [f.left, f.right].map(k => D.drawn(k, BLANK.walk)), mid = D.drawn(f.whole || f.road, BLANK.road);
  const x1 = x0 + (sides[0]?.most || 0) * m, x2 = x1 + mid.most * m, x3 = x2 + (sides[1]?.most || 0) * m, kerb = KERB * m;
  c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip();
  c.fillStyle = C.bld; c.fillRect(x, y, x0 - x, ground - y); c.fillRect(x3, y, x + w - x3, ground - y);
  c.fillStyle = C.soft; c.globalAlpha = 0.35; c.fillRect(x, ground, x0 - x, slab); c.fillRect(x3, ground, x + w - x3, slab); c.globalAlpha = 1;
  const empty = (a, b, top) => {
    c.fillStyle = C.land; c.fillRect(a, top, b - a, y + h - top);
    c.save(); c.strokeStyle = C.soft; c.lineWidth = 3; c.setLineDash([10, 8]); c.strokeRect(a + 2, top + 2, b - a - 4, y + h - top - 4); c.restore();
  };
  const strip = (a, wide, known, colour, top, wall) => { // wall: 1 when the sure part begins on the left, -1 on the right
    const b = a + wide.most * m, sure = wide.sure * m, high = y + h - top;
    if (!known) { empty(a, b, top); return; }
    if (known.figure === 'none') { c.fillStyle = colour; c.fillRect(wall > 0 ? a : a - 10, top, 10, high); return; } // a red edge where the sidewalk would be
    c.fillStyle = colour; c.fillRect(wall > 0 ? a : b - sure, top, sure, high);
    if (b - a - sure > 0.5) D.hatch(c, wall > 0 ? a + sure : a, top, b - a - sure, high, colour);
  };
  strip(x1, mid, f.whole || f.road, f.whole ? C.planned : f.foot ? C.ped : C.ink, ground, 1);
  if (!one) { strip(x0, sides[0], f.left, C[D.shade(f.left)], ground - kerb, 1); strip(x2, sides[1], f.right, C[D.shade(f.right)], ground - kerb, -1); }

  const frame = (a, base, is, from) => { // the width they need. What reaches past `from` metres from the wall has no sidewalk under it
    const [p, q, s] = a, high = tall() * m, bad = !['fits', 'hindered', 'unsure'].includes(is), colour = bad ? C.w0 : C.ink;
    c.fillStyle = C.land; c.globalAlpha = 0.6; c.fillRect(p, base - high, q - p, high);
    if (bad && from < need) { const r = from * m; c.globalAlpha = 0.45; c.fillStyle = C.w0; c.fillRect(s > 0 ? p + r : p, base - high, need * m - r, high); }
    c.globalAlpha = 1; c.strokeStyle = colour; c.lineWidth = near ? 4 : 2; if (['hindered', 'unsure'].includes(is)) c.setLineDash([12, 8]);
    c.strokeRect(p, base - high, q - p, high); c.setLineDash([]);
    if (near) mark((p + q) / 2, base - high, colour);
  };
  const stand = (a, base, is, from) => { frame(a, base, is, from); walker(c, D, (a[0] + a[1]) / 2, base, m, C); };
  let free = [x1, x2];
  if (one) { const at = near ? x1 + (x2 - x1) * 0.5 - (f.whole && x2 - x1 > 4 * m ? 1.3 * m : 0) : 0; stand([at - (need * m) / 2, at + (need * m) / 2, 1], ground, 'fits', need); free = f.whole ? [at + (need * m) / 2, x2] : [0, 0]; }
  else [f.left, f.right].forEach((k, i) => {
    const is = verdict(k, f.least[i], need, f.marked(i, need)); if (is === 'unknown') return;
    const from = is === 'none' ? 0 : is === 'obstacle' ? f.least[i].min_m : k.figure === 'class' ? (k.max_m ?? need) : k.min_m, reach = need * m;
    stand(i ? [x3 - reach, x3, -1] : [x0, x0 + reach, 1], is === 'none' ? ground : ground - kerb, is, from);
    if (i) free[1] = Math.min(free[1], x3 - reach); else free[0] = Math.max(free[0], x0 + reach);
  });
  if ((!near || one) && (f.road || f.whole) && free[1] - free[0] > 2 * m) D.car(c, (free[0] + free[1]) / 2, ground, m, C);
  c.fillStyle = C.ink; c.textAlign = 'center'; c.font = D.font(800, near ? 44 : 26);
  const ask = (known, a, b, base) => { if (!known) c.fillText('?', (Math.max(a, x) + Math.min(b, x + w)) / 2, (base + y + h) / 2 + (near ? 16 : 9)); };
  if (!near) ask(f.whole || f.road, x1, x2, ground);
  if (!one) { ask(f.left, x0, x1, ground - kerb); ask(f.right, x2, x3, ground - kerb); }
  c.textAlign = 'left'; c.restore();
}

function draw({ T, num }, f, x) {
  const D = Picture.drawing, C = D.palette(), canvas = document.createElement('canvas'), { need } = WHO[who]; canvas.width = WIDE; canvas.height = HIGH;
  const c = canvas.getContext('2d'), width = WIDE - 2 * SIDE, one = f.whole || f.foot;
  c.fillStyle = C.sea; c.fillRect(0, 0, WIDE, HIGH);
  let y = D.write(c, x.name, SIDE, 36, { weight: 800, from: x.beside ? 64 : 84, to: 46, width, color: C.ink, gap: 1.04 });
  y = D.write(c, x.where, SIDE, y, { from: 34, to: 26, width, most: x.beside ? 2 : 1, color: C.ink });
  if (x.plan) {
    c.font = D.font(800, 34); const w = c.measureText(x.plan).width;
    c.fillStyle = C.planned; c.fillRect(SIDE, y + 10, w + 36, 52); c.fillStyle = C.land; c.fillText(x.plan, SIDE + 18, y + 48); y += 62;
  }
  D.write(c, x.say, SIDE, y + 6, { weight: 800, from: 42, to: 32, width, color: C.ink });

  const mark = (at, top, colour) => {
    const t = T('m', { w: num(need) }); c.font = D.font(800, 40); c.textAlign = 'center';
    c.lineJoin = 'round'; c.lineWidth = 9; c.strokeStyle = C.sea; c.strokeText(t, at, top - 14); c.fillStyle = colour; c.fillText(t, at, top - 14); c.textAlign = 'left';
  };
  const wide = [f.left, f.whole || f.road, f.right].reduce((s, k, i) => s + (one && i !== 1 ? 0 : D.drawn(k, i === 1 ? BLANK.road : BLANK.walk).most), 0);
  c.fillStyle = C.land; c.fillRect(0, one ? 880 : 940, WIDE, HIGH);
  if (one) {
    const m = Math.min(190, (WIDE - 2 * 60) / wide);
    cut(c, D, C, f, { x: 0, y: 300, w: WIDE, h: 640, x0: (WIDE - wide * m) / 2, m, ground: 880, near: true }, mark);
    const [[label, w]] = x.labels; c.textAlign = 'center';
    y = D.write(c, w, WIDE / 2, 950, { weight: 800, from: 84, to: 60, width, color: C.ink, gap: 1.04 }); D.write(c, label, WIDE / 2, y, { from: 34, to: 28, width, color: C.ink }); c.textAlign = 'left';
  } else {
    const m = Math.min(95, (WIDE - 2 * 60) / wide), box = 462;
    cut(c, D, C, f, { x: 0, y: 284, w: WIDE, h: 224, x0: (WIDE - wide * m) / 2, m, ground: 480 });
    c.fillStyle = C.land; c.fillRect(0, 508, WIDE, HIGH); c.textAlign = 'center';
    D.write(c, x.labels[1].join(': '), WIDE / 2, 510, { from: 32, to: 26, width, color: C.ink });
    // both close-ups have one scale, so that the two sidewalks can be compared
    const shown = Math.max(...[f.left, f.right].map(k => Math.max(D.drawn(k, BLANK.walk).most, k ? need : 0))) + 0.45, wall = 34, M = Math.min(303 / (tall() + KERB), (box - wall) / shown); // 303 pixels leave room for the figure above the frame
    [f.left, f.right].forEach((k, i) => {
      const at = i ? WIDE - SIDE - box : SIDE;
      c.fillStyle = C.sea; c.fillRect(at, 556, box, 390);
      cut(c, D, C, f, { x: at, y: 556, w: box, h: 390, x0: i ? at + box - wall - wide * M : at + wall, m: M, ground: 911, near: true }, mark);
      const is = verdict(k, f.least[i], need, f.marked(i, need)), [label, w] = x.labels[i * 2], mid = at + box / 2; c.textAlign = 'center';
      let b = D.write(c, w, mid, 948, { weight: 800, from: 56, to: 36, width: box, color: C.ink, gap: 1.04 });
      b = D.write(c, label, mid, b, { from: 29, to: 24, width: box, most: 2, color: C.ink });
      if (is !== 'unknown') D.write(c, T(SAYS[is]), mid, b + 2, { weight: 800, from: 32, to: 25, width: box, most: 2, color: ['fits', 'hindered', 'unsure'].includes(is) ? C.ink : C.w0 });
    });
    c.textAlign = 'left';
  }
  const small = { from: 24, to: 20, width, color: C.ink, gap: 1.24, up: true };
  y = D.write(c, x.site, SIDE, HIGH - 20, { ...small, weight: 800, from: 32, to: 24 });
  y = D.write(c, x.sources, SIDE, y - 2, { ...small, most: 3 });
  D.write(c, x.notes, SIDE, y - 2, { ...small, most: 3 });
  return canvas;
}

export default {
  async street(box, app) {
    const { street: p, part, T, num, esc, spell, get } = app, lang = document.documentElement.lang;
    box.innerHTML = `<p class="s" role="status">${T('sharing.drawing')}</p>`;
    await Share.drawer(get);
    const [index, there, beside] = await Promise.all([get('data/v1/index.json'), Picture.near(get, p.xy[0]), nameless(p, lang),
      ...[600, 800].map(w => document.fonts.load(Picture.drawing.font(w, 40), 'Αα Aa').catch(() => 0))]);
    const s = there.find(o => o.id === p.id && o.town === p.settlement), f = { ...Picture.facts(s), marked: (i, need) => Fit.inWay(p, i, need) };
    if (![f.left, f.right, f.road, f.whole].some(Boolean)) { box.innerHTML = `<div class="un">${T('to-scale.nothing')}</div>`; return; }
    const name = document.createElement('i'); name.innerHTML = p.street_name ? spell(p.street_name) : T('card.unnamed');
    const x = Picture.texts({ T, num, lang, name: name.textContent, beside }, s, f, index), url = Share.link(p, part), one = f.whole || f.foot;
    x.notes = [T(one ? 'to-scale.not_drawn' : 'to-scale.not_counted'), f.road && !f.foot && T('to-scale.road'), f.unsided && T('sharing.unsided'), [f.left, f.right, f.road].some(w => w && w.min_m !== w.max_m) && T('sharing.range'),
      !(f.whole || (f.road && (f.foot || (f.left && f.right)))) && T('sharing.not_to_scale')].filter(Boolean).join(' ');

    box.innerHTML = `<div class="b tg" role="group" aria-label="${T('to-scale.who')}">${Object.keys(WHO).map(k => `<button data-who="${k}">${T(WHO[k].name)}</button>`).join('')}</div>
      <img width="${WIDE}" height="${HIGH}" style="display:block;width:100%;height:auto;margin:12px 0"><div class="b"><a class="bt">${T('sharing.save')}</a></div><p class="s" role="status"></p>
      <details class="rest"><summary>${T('to-scale.how')}</summary><p class="s">${T('to-scale.method')}</p></details>`;
    const img = box.querySelector('img'), save = box.querySelector('.bt'), line = box.querySelector('[role=status]'), file = `${p.settlement}-${(p.street_name ? x.name : p.id).replace(/[^\p{L}\p{N}]+/gu, '-')}`;
    const show = async () => {
      const now = who, { need, say } = WHO[now];
      for (const b of box.querySelectorAll('[data-who]')) b.ariaPressed = String(b.dataset.who === now);
      x.say = T(say, { w: num(need) });
      const blob = await new Promise(done => draw(app, f, x).toBlob(done, 'image/png'));
      if (!box.isConnected || now !== who) return; // the visitor went on
      if (last) URL.revokeObjectURL(last);
      last = URL.createObjectURL(blob);
      const said = x.labels.map((l, i) => { const is = !one && i !== 1 && verdict(i ? f.right : f.left, f.least[i / 2], need, f.marked(i / 2, need)); return l.join(': ') + (is && is !== 'unknown' ? `, ${T(SAYS[is])}` : ''); });
      img.src = last; img.alt = [x.name, x.where, x.plan, x.say, ...said, x.notes, x.sources].filter(Boolean).join('. ').replace(/\.\./g, '.');
      save.href = last; save.download = `${file}-${now}.png`;
      box.querySelector('.send')?.remove();
      const send = { files: [new File([blob], save.download, { type: 'image/png' })], text: `${[x.name, beside, Share.place(p, document.documentElement.lang, T)].filter(Boolean).join(', ')}. ${x.say}${x.plan ? ` (${x.plan})` : ''}\n${url}` };
      if (!navigator.canShare?.(send)) return;
      save.insertAdjacentHTML('beforebegin', `<button class="send">${T('sharing.send')}</button>`);
      box.querySelector('.send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') line.textContent = T('sharing.not_sent'); });
    };
    for (const b of box.querySelectorAll('[data-who]')) b.onclick = () => { who = b.dataset.who; return show(); };
    await show();
  },
};
