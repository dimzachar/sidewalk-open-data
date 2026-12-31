/* The summary to quote or print, for the towns with a file of their own. Everything in it comes from the widths on the map and from
   the town's own file (what the source covers, how it was read), so a new town with sidewalk widths needs nothing here.
   Agios Nikolaos and Elounda have a longer one, in summary.js. */
const Brief = (() => {
  const SURE = 1000; // no share is given for less than 1 km read, as in summary.js
  const least = (c) => (/^[<≤]/.test(c) || c === 'none' ? 0 : parseFloat(c.replace(/[>≥]/, '')));
  const most = (c) => (c === 'none' ? 0 : /^[<≤]/.test(c) ? +c.slice(1) : /^[>≥]/.test(c) ? Infinity : +c.split('-')[1]);

  /* What the town's classes can say. narrow: those that the headline counts, all: every class of the town.
     at: the limit they reach. upTo: whether a sidewalk exactly that wide is, or may be, among them. vague: a class that may or may not reach 1.5 m. */
  function limit(narrow, all) {
    const at = Math.max(...narrow.map(most));
    return { at, upTo: at > 1.5 || !narrow.includes('<' + at.toFixed(1)) && !all.some((c) => !narrow.includes(c) && c[0] !== '>' && least(c) === at), vague: all.find((c) => least(c) < 1.5 && most(c) > 1.5) };
  }

  // metres of street, and of street sides: all, read, and with the problem. rows: without pedestrian streets and steps
  function figures(rows, sides, narrow) {
    const sum = (f) => rows.reduce((s, p) => s + p.length_m * f(sides(p)), 0), thin = (c) => narrow.includes(c), none = (c) => c === 'none';
    const both = (f) => ({ all: sum(() => 1), read: sum((v) => +v.every(Boolean)), bad: sum((v) => +v.every(f)) });
    return { sides: { all: sum(() => 2), read: sum((v) => v.filter(Boolean).length), bad: sum((v) => v.filter(thin).length) }, narrow: both(thin), none: both(none), missing: sum((v) => v.filter(none).length) };
  }

  // the readings at obstacles, one for each side of a block: a block can be drawn as several stretches
  function obstacles(rows) {
    const found = new Map();
    for (const p of rows) for (const d of ['left', 'right']) if (p[`survey_at_obstacles_${d}_m`] != null) found.set([p.street_name, p[`survey_block_${d}`], d].join(), p[`survey_at_obstacles_${d}_m`]);
    const v = [...found.values()];
    return { all: v.length, narrow: v.filter((w) => w < 1.5).length, nothing: v.filter((w) => w === 0).length };
  }

  /* t: what the page has. T, num, nice and sides(p); narrow and classes, see limit(); drawn, whether the widths were measured on a drawing;
     basis, the sentence that says whether the widths are real and when they were recorded; source, a link to it; area and part. rows: the town's streets */
  function parts(t, rows) {
    const { T, num, area, part } = t, F = figures(rows, t.sides, t.narrow), L = limit(t.narrow, t.classes), O = obstacles(rows);
    const size = (v) => (v < 1000 ? T('m', { w: num(Math.round(v)) }) : T('km', { w: num(v / 1000, 1) })), share = (f) => Math.round((100 * f.bad) / f.read);
    const ranged = rows.some((p) => ['left', 'right'].some((d) => p[`survey_sidewalk_${d}_min_m`] < p[`survey_sidewalk_${d}_max_m`]));
    const at = num(L.at, L.at * 10 === Math.round(L.at * 10) ? 1 : 2);
    const w = T(t.drawn ? 'brief.usually' : ranged ? 'brief.narrows' : L.upTo ? 'brief.up_to' : 'brief.under', { w: at });
    const from = t.basis, basis = (k, f) => T(k, { read: size(f.read), all: size(f.all), unknown: size(f.all - f.read) }) + ` ${from}.`;
    const line = (bold, small) => `<li><b>${bold}</b><br><span class="s">${small}</span></li>`;
    const of = (f) => T(f.read < SURE ? 'brief.few' : f.bad && !share(f) ? 'brief.share_small' : 'brief.share', { n: share(f), read: size(f.read) });
    const list = [];
    // the first line is the headline of the page, whose words already say which part of the town it is about
    if (O.all) list.push(line(`${T('headline.' + area, { n: O.narrow, all: O.all })}. ${T('brief.nothing', { n: O.nothing })}`, `${T('brief.obstacles_basis')} ${from}.`));
    else if (F.sides.read >= SURE) list.push(line(`${t.headline ? t.headline(share(F.sides)) : T('headline.' + area, { n: share(F.sides), part })}.`, basis('brief.basis_sides', F.sides)));
    // streets without any sidewalk and streets with two bad sides are shares of the same metres, so one line has the two and says once what they rest on
    const none = !F.missing ? '' : F.none.bad ? ` ${T('brief.none', { bad: size(F.none.bad) })}${F.none.read < SURE ? '' : ` ${T(share(F.none) ? 'brief.share_same' : 'brief.share_same_small', { n: share(F.none), read: size(F.none.read) })}`}` : F.narrow.bad ? ` ${T('brief.none_zero')}` : '';
    if (F.narrow.read < SURE && !F.narrow.bad) list.push(line(T('brief.both_few', { read: size(F.narrow.read), all: size(F.narrow.all) }), `${from}.`)); // no street with two bad sides among a few metres says nothing about the town
    else list.push(line(F.narrow.bad || !F.missing ? `${T(F.missing ? 'brief.narrow' : 'brief.narrow_only', { bad: size(F.narrow.bad), w })} ${of(F.narrow)}${none}` : T('brief.narrow_zero', { w }), basis('brief.basis', F.narrow)));
    if (!F.missing) list.push(`<li>${T('brief.not_marked')}</li>`);
    const vague = L.at !== 1.5 && L.vague ? `<p>${T('brief.vague', { w: t.nice(L.vague), limit: at })}</p>` : '';
    const end = (html) => html.replace(/μ\.\./g, 'μ.'); // a Greek unit ends in a full stop, and so may the sentence
    return {
      covers: `<p><b>${T('brief.covers')}</b> ${T('brief.covers.'+area)}${part ? ' ' + T('brief.part') : ''}</p>`,
      figures: end(`<ul class="on">${list.join('')}</ul>`),
      clear: end(`<p>${T('brief.clear')}</p>`),
      read: end(`${vague}<p>${T('brief.whole')}</p>`),
      how: end(`<p class="s"><b>${T('brief.how')}</b> ${T('brief.method.'+area)} ${T('source')} ${t.source}.</p>`),
    };
  }
  // the summary on the page. report.js puts the same parts on paper
  function town(t, rows) {
    const p = parts(t, rows), { T, area, part } = t;
    return `<h3>${T('area.' + area)}${part ? ', ' + T(`part.${area}.${part}`) : ''}</h3>${p.covers}${p.figures}${Fit.since(rows, T)}${p.clear}<details class="rest"><summary>${T('brief.about')}</summary><div>${p.read}<p>${T('key.halves')}</p>${p.how}</div></details>`;
  }
  return { town, parts, figures, limit };
})();
