// {"on": ["area"], "view": "walk", "first": true, "open": true}
/* "Sidewalks around Παγκράτι": how much of the street length near a neighbourhood that was looked up has narrow or missing sidewalks.
   - OpenStreetMap has a point for a neighbourhood and no borders, so what is counted is a circle of RADIUS metres around that point. It is drawn on the map while this is open.
   - A stretch counts with the part of it that lies in the circle, each side by itself, as in the headline of the town. The districts of Athens that the circle reaches are fetched.
   - A share is given only where at least SURE metres of sides and half of all sides in the circle are read. Unknown is never taken for narrow.
   - A town with "alike_only" in its file gets none either: its source was read only where both sides of a street are alike, so what is read near a point is not like the rest.
   - A point in the next municipality gets no share, because nothing is measured on its own side of the boundary.
   tests/test_around_here.py works the same out again from the data. */
const RADIUS = 400, SURE = 2000, HALF = 0.5; // metres, as AROUND in scripts/build_neighbourhoods.py; metres of street sides, which is 1 km of street; share of the sides

/** How much of a line lies in the circle, from 0 to 1. at is the middle, all as [lon, lat]. */
function inside(line, [lon, lat]) {
  const east = 111320 * Math.cos((lat * Math.PI) / 180), flat = line.map(c => [(c[0] - lon) * east, (c[1] - lat) * 110950]);
  let all = 0, within = 0;
  for (let i = 1; i < flat.length; i++) {
    const [x, y] = flat[i - 1], dx = flat[i][0] - x, dy = flat[i][1] - y, long = Math.hypot(dx, dy); if (!long) continue;
    // where the endless line crosses the circle, in metres from the start of this piece
    const half = -(x * dx + y * dy) / long, off = half * half - (x * x + y * y - RADIUS * RADIUS);
    all += long;
    if (off > 0) within += Math.max(0, Math.min(long, half + Math.sqrt(off)) - Math.max(0, half - Math.sqrt(off)));
  }
  return all ? within / all : 0;
}
/** Metres of street sides: all, read, narrow or missing, and missing. part(p) is how much of a stretch counts. */
function count(rows, narrow, walks, part) {
  const sum = { all: 0, read: 0, bad: 0, none: 0 };
  for (const p of rows) {
    const long = p.length_m * part(p); if (!long) continue;
    for (const c of walks(p)) { sum.all += long; if (c) { sum.read += long; if (narrow.includes(c)) sum.bad += long; if (c === 'none') sum.none += long; } }
  }
  return sum;
}
const end = c => (c === 'none' ? 0 : parseFloat(c.replace(/^[<≤]/, '').split('-').at(-1)));

export default {
  async area(box, { town, part, place, rows, district, walked, walks, narrow, classes, T, num, marks }) {
    const more = (await Promise.all(place.near.filter(n => n !== part).map(district))).flat(), all = [...rows, ...more].filter(p => p.settlement === town && walked(p));
    if (!box.isConnected) return;
    const F = count(all, narrow, walks, p => inside(p.xy, place.at)), km = m => num(m / 2000, 1), name = `<b>${place.name}</b>`;
    L.circle([place.at[1], place.at[0]], { radius: RADIUS, interactive: false, fill: false, color: getComputedStyle(document.documentElement).getPropertyValue('--ink'), weight: 2, dashArray: '6 6' }).addTo(marks);

    const share = m => { const v = (100 * m) / F.read; return m && v < 1 ? T('around-here.under_1') : `${num(Math.round(v))}%`; };
    // "up to" where a sidewalk exactly as wide as the limit counts, as the headline of the town says it.
    // A class such as "≤0.8", or "0.85-1.5" where the next one begins above 1.5, has its end in it
    const w = num(Math.max(...narrow.map(end)), 1), upto = classes.some(c => c[0] === '≤') || /or less/.test(TEXT[`headline.${town}`]?.en), reach = upto ? 'up_to' : all.some(p => p.outline_sidewalk_left_width_m != null || p.basemap_sidewalk_left_m != null) ? 'usually' : 'under';
    const limit = { up_to: T('around-here.up_to', { w }), usually: T('around-here.usually', { w }), under: T('around-here.under', { w }) }[reach], missing = [...rows, ...more].some(p => walks(p).includes('none')); // some sources, as that of Kos, never say that there is no sidewalk
    const alike = !!TOWNS[town].alike_only, enough = !place.next && !alike && F.read >= SURE && F.read >= HALF * F.all;
    const figures = !enough ? `<div class="un">${place.next ? T('around-here.next', { name, at: place.next[document.documentElement.lang] }) : T(alike ? 'around-here.alike' : 'around-here.few')}</div>`
      : `<p style="font-size:18px;line-height:1.4">${T(missing ? 'around-here.share' : 'around-here.share_only', { n: `<b>${share(F.bad)}</b>`, w: limit })}</p>${missing ? `<p>${T('around-here.none', { n: `<b>${share(F.none)}</b>` })}</p>` : ''}`;
    box.innerHTML = `${figures}<p>${T('around-here.known', { read: km(F.read), all: km(F.all) })}</p>${enough ? Fit.since(all.filter(p => inside(p.xy, place.at)), T) : ''}
      <details class="rest"><summary>${T('around-here.how')}</summary><p class="s">${T(place.kind ? 'around-here.counted_place' : 'around-here.counted', { r: RADIUS, name })}</p><p class="s">${T(missing || !enough ? 'around-here.note' : 'around-here.note_unmarked')}</p></details>`;
  },
};
