// {"on": ["map"], "view": "walk"}
/* "Wheelchair, pram", beside the views: the visitor chooses who is walking, and the map shows where the sidewalk of at least one side is wide enough.
   - A side is wide enough only when all of its width class is: Athens' "1.0-2.0" is not enough for 1.5 m. It is too narrow when the class ends at or under the need.
     Anything else, and a side without a width, is unknown. A width in metres counts at its narrowest point, where the source gives that.
   - One wide side is enough. The street is too narrow only when both sides are known to be. Pedestrian streets have a colour of their own and are not judged. Steps are left out.
   - Only today's widths count. A town without them does not offer this, and says so under its colours (fix.planned and fix.roads).
   - It is the total width, never the clear passage: nothing here says that somebody can pass.
   - The walking routes then leave out steps too (carry() in route.js), except for two people side by side, who may take them. Another view ends it.
   - "How far in 10 minutes?" shows what one reaches from a point (../reach.js). NEAR says where: only towns, and choices, where from fewer than half of the starting
     points most of what is near is unknown. tests/test_reach.py measures that and says when a town belongs in the list or no longer does.
   tests/test_who_fits.py works the same out again from the data. */
const WHO = { wheelchair: [0.9, 'who-fits.wheelchair'], passing: [1.5, 'who-fits.passing'], together: [2, 'who-fits.together'] }; // metres. The sources are in who-fits.method
const LOOK = { fits: ['w4', 5, 'who-fits.is.fits'], unknown: ['unknown', 1.5, 'who-fits.is.unknown'], narrow: ['w1', 3, 'who-fits.is.narrow'], ped: ['ped', 3, 'who-fits.is.ped'] }; // colour, thickness and text, the last on top
const NEAR = {
  wheelchair: ['chalandri', 'dafni-ymittos', 'florina', 'kos', 'rafina'],
  passing: ['acharnes', 'agios-nikolaos', 'chaidari', 'chalandri', 'chalkida', 'dafni-ymittos', 'elefsina', 'florina', 'kos', 'lykovrysi-pefki', 'rafina'],
  together: ['acharnes', 'agios-nikolaos', 'athens', 'chaidari', 'chalandri', 'chalkida', 'dafni-ymittos', 'elefsina', 'florina', 'rafina'],
};
const metres = rows => rows.reduce((sum, p) => sum + p.length_m, 0);
let who = 'wheelchair', near = null, stop = () => {};

/** Tells the walking routes whether somebody on wheels was chosen. They may not be loaded yet, so it stays on their fold-out. */
function wheels(on) {
  const e = document.getElementById('walk');
  if (e.hasAttribute('data-wheels') !== on) e.toggleAttribute('data-wheels', on), e.dispatchEvent(new Event('wheels'));
}
document.querySelector('.views').addEventListener('click', ({ target }) => { const b = target.closest('button'); if (b && b.id !== 'm-who-fits') wheels(false); });

/** Where the width of a side begins and ends, in metres. null when it is unknown. */
function range(p, d) {
  const c = p[`survey_sidewalk_${d}_class_m`];
  if (c === 'none') return [0, 0];
  if (c) { const n = c.replace(/^[<>≤≥]/, '').split('-').map(Number); return /^[<≤]/.test(c) ? [0, n[0]] : /^[>≥]/.test(c) ? [n[0], Infinity] : n; }
  const w = p[`outline_sidewalk_${d}_width_m`] ?? p[`basemap_sidewalk_${d}_m`] ?? p[`survey_sidewalk_${d}_min_m`];
  return w == null ? null : [w, w];
}
// Larissa gives both widths of some streets without saying which side has which
const both = p => (p.survey_sidewalk_narrower_m == null ? ['left', 'right'].map(d => range(p, d)) : [p.survey_sidewalk_narrower_m, p.survey_sidewalk_wider_m].map(w => [w, w]));
// a width that was measured is too narrow only below the need, a class also when it ends there
const short = ([from, to], need) => to < need || (to === need && from < to);
const judge = (p, need) => { const s = both(p); return s.some(r => r && r[0] >= need) ? 'fits' : s.every(r => r && short(r, need)) ? 'narrow' : 'unknown'; };

export default {
  near: NEAR,
  judge,
  /** The link of an answer (../reach-picture.js) was followed. The page then opens the tool. */
  start(town, part, [lat, lon], chosen) { if (WHO[chosen]) who = chosen, near = { here: `${town} ${part}`, at: [lon, lat] }; },
  map(box, app) {
    stop(); wheels(who !== 'together');
    // the button to go on with may come with ../reach.js, and then only when nothing else was chosen in the meantime
    const again = pick => {
      app.marks.clearLayers();
      const drawn = this.map(box, app), to = () => { const b = pick && box.querySelector(pick); b?.focus({ preventScroll: true }); return b; };
      if (!to()) drawn?.then(() => document.activeElement === document.body && to());
    };
    const { rows, onFoot, map, marks, thick, T, num } = app, streets = rows.filter(p => !onFoot(p) && !['pedestrian', 'steps'].includes(p.road_class));

    const found = { fits: [], unknown: [], narrow: [], ped: rows.filter(p => !p.survey_steps && p.road_class !== 'steps' && (p.survey_pedestrian_street || p.road_class === 'pedestrian')) }, km = r => num(metres(r) / 1000, 1);
    for (const p of streets) found[judge(p, WHO[who][0])].push(p);
    const choices = `<div class="b tg" role="group" aria-label="${T('who-fits.who')}">${Object.keys(WHO).map(k => `<button data-who="${k}" aria-pressed="${k === who}">${T(WHO[k][1])}</button>`).join('')}</div>`
      + `<p style="margin-top:12px">${T('who-fits.need', { w: num(WHO[who][0], 1) })}</p>`;
    // the point stays while the town and the choice allow it
    const { town, part, roads } = app, here = `${town} ${part}`, can = Object.keys(WHO).filter(k => NEAR[k].includes(town));
    if (near && (near.here !== here || !can.includes(who))) near = null;
    const choose = () => { for (const b of box.querySelectorAll('[data-who]')) b.onclick = () => { who = b.dataset.who; again(`[data-who=${who}]`); }; };
    if (near) {
      box.innerHTML = `${choices}<div>${T('loading')}</div>`; choose();
      const under = map.getPane('roads').style, inner = box.lastElementChild, end = () => { stop = () => {}; under.filter = ''; marks.off('remove', end); };
      stop = end; under.filter = 'grayscale(1) opacity(.3)'; marks.on('remove', end);
      return import('../reach.js').then(x => x.show(inner, app, { state: near, judge: p => judge(p, WHO[who][0]), steps: who === 'together', who, need: WHO[who][0], again, back: () => { near = null; again('[data-reach=ask]'); } }))
        .catch(e => { app.fault(e, 'how far in 10 minutes'); inner.textContent = T('not_loaded'); });
    }
    const to = can.includes(who) ? who : can[0]; // when the widths here do not answer it for this choice, the button names the one that they do
    box.innerHTML = `${choices}<div class="keys">` + ['fits', 'narrow', 'unknown', 'ped'].filter(k => k !== 'ped' || found.ped.length).map(k => `<div class="k" data-found="${k}"><i style="border-color:var(--${LOOK[k][0]});border-top-width:${Math.max(2, LOOK[k][1])}px"></i><b>${T(LOOK[k][2])}</b><b>${T('km', { w: km(found[k]) })}</b></div>`).join('') + '</div>'
      + (roads && to ? `<button class="more" data-reach="ask">${to === who ? T('who-fits.reach.ask') : T('who-fits.reach.ask_for', { who: T(WHO[to][1]) })}</button>` : '')
      + `<div class="un">${T('who-fits.clear')}</div><details class="rest"><summary>${T('who-fits.how')}</summary><div>${['who-fits.method', 'who-fits.classes'].map(k => `<p class="s">${T(k)}</p>`).join('')}</div></details>`;
    choose();
    const ask = box.querySelector('[data-reach=ask]'); if (ask) ask.onclick = () => { who = to; near = { here, at: null }; again('[data-reach=back]'); };

    // these colours replace those of the view, which stay as a grey shade, so that a chosen street can still be seen
    if (!map.getPane('who-fits')) Object.assign(map.createPane('who-fits').style, { zIndex: 410, pointerEvents: 'none' });
    const renderer = (this.renderer ||= L.canvas({ pane: 'who-fits', padding: 0.4 })), under = map.getPane('roads').style;
    const lines = Object.keys(LOOK).filter(k => found[k].length).map(k => {
      const line = L.polyline(found[k].map(p => p.xy.map(c => [c[1], c[0]])), { renderer, pane: 'who-fits', interactive: false, lineCap: 'butt' }).addTo(marks);
      return { k, line };
    });
    // the key has the colours of the light or dark page
    const colour = k => getComputedStyle(box.querySelector(`[data-found=${k}] i`)).borderTopColor;
    const dye = () => lines.forEach(({ k, line }) => line.setStyle({ color: colour(k), weight: LOOK[k][1] * thick(map.getZoom()), opacity: 1 }));
    const end = () => { stop = () => {}; under.filter = ''; map.off('zoomend', dye); marks.off('remove', end); };
    stop = end; under.filter = 'grayscale(1) opacity(.3)';
    dye(); map.on('zoomend', dye); marks.on('remove', end);
  },
};
