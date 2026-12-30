/* "Share this" under the answer of "How far in 10 minutes?" (reach.js): a link that opens the same answer, and a picture of it.
   - The link holds the point, or it could not open the same answer, and the page says so beside it.
   - The picture holds no point and no map, because the middle of what one reaches would give the point away. It names only the street and the town,
     and what is sent with it is the link of the town.
   - There is a picture only when the answer is known. Where most is unknown, a small share would say something about the data and not about the sidewalks.
   tests/test_reach_share.py holds both to this. */
import { person, wheelchair } from './features/to-scale.js';

const WIDE = 1080, HIGH = 1350, SIDE = 64, GROUND = 860, STRIP = 44;
const SAY = { wheelchair: 'who-fits.share.say.wheelchair', passing: 'who-fits.share.say.passing', together: 'who-fits.share.say.together' };
let last;

/** The address of an answer. /<town> leads on to it. The point is behind the #, which a browser never sends to a server. */
export const link = ({ town, part }, [lon, lat], who) => `${location.origin}/${town}#${part ? '-' + part : ''}/reach/${lat},${lon}/${who}`;

/** One of those who walk, m pixels to a metre, standing on the strip at x. */
function figure(c, D, C, who, x, m) {
  if (who === 'passing') return D.pram(c, x, GROUND, m, C);
  for (const at of who === 'together' ? [-0.34, 0.34] : [0]) {
    c.save(); c.translate(x + at * m, GROUND); c.scale(m, m); c.fillStyle = c.strokeStyle = C.ink; c.lineCap = c.lineJoin = 'round';
    (who === 'wheelchair' ? wheelchair : person)(c, C); c.restore();
  }
}

function draw(x, who) {
  const D = Picture.drawing, C = D.palette(), canvas = Object.assign(document.createElement('canvas'), { width: WIDE, height: HIGH }), c = canvas.getContext('2d'), width = WIDE - 2 * SIDE;
  c.fillStyle = C.sea; c.fillRect(0, 0, WIDE, HIGH);
  let y = D.write(c, x.name, SIDE, 40, { weight: 800, from: 84, to: 50, width, most: 2, single: 60, color: C.ink, gap: 1.04 });
  if (x.where) y = D.write(c, x.where, SIDE, y + 2, { from: 36, to: 28, width, color: C.ink });
  y = D.write(c, x.big, SIDE, y + 6, { weight: 800, from: 200, to: 200, width, color: C.w4, gap: 1 });
  D.write(c, x.say, SIDE, y, { weight: 800, from: 44, to: 34, width, most: 3, color: C.ink, gap: 1.14 });
  // a street as long as what one reaches on foot, and how far along it the one who was chosen gets
  c.fillStyle = C.land; c.fillRect(0, GROUND, WIDE, HIGH - GROUND);
  let from = SIDE;
  x.rows.forEach(({ share, color }) => { c.fillStyle = C[color]; c.fillRect(from, GROUND, share * width, STRIP); from += share * width; });
  const M = 118, half = { wheelchair: 0.36, passing: 0.32, together: 0.62 }[who] * M, at = Math.max(SIDE + half, SIDE + x.rows[0].share * width - half), end = WIDE - SIDE - 0.3 * M;
  figure(c, D, C, who, at, M);
  if (end - at > half + 0.4 * M) figure(c, D, C, 'person', end, M);
  y = GROUND + STRIP + 14;
  for (const { text, color } of x.rows) {
    c.fillStyle = C[color]; c.fillRect(SIDE, y + 14, 34, 20);
    y = D.write(c, text, SIDE + 52, y, { from: 31, to: 24, width: width - 52, color: C.ink, gap: 1.4 });
  }
  const small = { from: 24, to: 20, width, most: 3, color: C.ink, gap: 1.24, up: true };
  y = D.write(c, x.site, SIDE, HIGH - 20, { ...small, weight: 800, from: 32, to: 24 });
  y = D.write(c, x.credit, SIDE, y - 2, small);
  D.write(c, x.notes, SIDE, y - 2, small);
  return canvas;
}

/** Fills the box under the button. answer: {at, who, need, m, name, known}, the street's name as the page writes it, or empty. */
export async function share(box, app, { at, who, need, m, name, known }) {
  const { T, num, esc, get, town, fault } = app, lang = document.documentElement.lang;
  box.innerHTML = '<div></div><div></div><p class="s" role="status"></p>';
  const [first, pic, line] = box.children, say = Share.offer(first, app, link(app, at, who), 'reach', T('who-fits.share.link'));
  if (!known) { line.textContent = T('who-fits.share.unsure'); return; }
  line.textContent = T('sharing.drawing');
  try {
    await Share.drawer(get);
    const [index] = await Promise.all([get('data/v1/index.json'), ...[600, 800].map(w => document.fonts.load(Picture.drawing.font(w, 40), 'Αα Aa').catch(() => 0))]);
    const place = T('area.' + town), row = (key, v, color) => ({ share: v / m.foot, color, text: `${T(key)}: ${T('km', { w: num(v / 1000, 1) })}` }), site = `${location.host}/${town}`;
    const x = { name: name || place, where: name && place, big: `${Math.round((100 * m.sure) / m.foot)}%`, say: T(SAY[who], { w: num(need, 1) }),
      rows: [row('who-fits.reach.is.sure', m.sure, 'w4'), ...(m.past > m.sure ? [row('who-fits.reach.is.past', m.past - m.sure, 'w2')] : []), row('who-fits.reach.is.maybe', m.maybe - m.past, 'unknown'), row('who-fits.reach.is.foot', m.foot - m.maybe, 'w1')],
      notes: T('who-fits.share.notes'), credit: index.towns[town].credit[lang], site };
    const blob = await new Promise(done => draw(x, who).toBlob(done, 'image/png'));
    if (!box.isConnected) return; // the visitor went on
    const file = new File([blob], `${[town, name, who].filter(Boolean).join('-').replace(/[^\p{L}\p{N}]+/gu, '-')}.png`, { type: 'image/png' });
    if (last) URL.revokeObjectURL(last);
    last = URL.createObjectURL(file); line.textContent = '';
    const spoken = [x.name, x.where, `${x.big} ${x.say}`, ...x.rows.map(r => r.text), x.notes, x.credit].filter(Boolean).join('. ').replace(/\.\./g, '.');
    const send = { files: [file], text: `${[name, place].filter(Boolean).join(', ')}: ${x.big} ${x.say}\n${location.origin}/${town}` }, can = navigator.canShare?.(send);
    pic.innerHTML = `<p>${T('who-fits.share.picture')}</p><div class="b">${can ? `<button id="reach-send">${T('who-fits.share.send')}</button>` : ''}<a class="bt" id="reach-save" href="${last}" download="${esc(file.name)}">${T('sharing.save')}</a></div><img src="${last}" width="${WIDE}" height="${HIGH}" alt="${esc(spoken)}" style="display:block;width:100%;height:auto;margin:12px 0">`;
    if (can) pic.querySelector('#reach-send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') say(T('sharing.not_sent')); });
  } catch (e) { fault(e, 'drawing how far one gets'); line.textContent = T('sharing.failed'); }
}
