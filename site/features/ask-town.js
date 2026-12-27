// {"on": ["street"], "view": "walk", "needs": "narrow", "act": true}
/* "Write to the municipality": a text about the whole street of the card, to copy or to open in the visitor's own mail program.
   - It says only what the source says: the metres without a sidewalk, those where it is 1.5 m wide or less, those not read, and where the worst parts are.
     The side of a divided road that faces the other carriageway is the middle of the road and is in none of them (whole() in whole-street.js).
   - It names the source, its date or that it has none, and says when the widths were worked out from a drawing.
   - From 10 presses on it also says how often "I can't pass here" was pressed for the street, and what that number is (site/cant-pass.js).
   - It is in Greek, because the municipality reads it. The English page has a translation.
   - Once the text is copied or opened, a link for the neighbours is offered, because several letters weigh more than one.
   - Nothing is sent from here. The address is the one on the municipality's own website, with a link to it ("letter" in data/towns/<town>.json). Where none is known, the page says so.
   tests/test_ask_town.py works the figures out again from the data. */
import { whole, classes } from './whole-street.js';

const WORST = 5; // how many parts are named
const SIDES = ['left', 'right'];

/** T in a language of its own, because the text is Greek on the English page too. */
const words = l => {
  const t = (key, v = {}) => TEXT[key][l].replace(/<[^>]+>/g, '').replace(/\{(\w+)\}/g, (_, k) => v[k]);
  const width = c => {
    if (c === 'none') return t('ask-town.none');
    const [a, b] = c.replace(/^[<>≤≥]/, '').split('-').map(x => (l === 'el' ? x.replace('.', ',') : x));
    return b ? t('ask-town.between', { a, b }) : t(c[0] === '<' ? 'ask-town.under' : c[0] === '≤' ? 'ask-town.up_to' : 'ask-town.from', { a });
  };
  return { t, width };
};

/** Where the widths of these stretches come from, as lines of the text. */
function origin(l, stretches, town, sources) {
  const { t } = words(l), at = TOWNS[town], has = test => stretches.some(p => SIDES.some(d => test(p, d))), lines = [];
  const name = (s, date) => `${s[l === 'el' ? 'title_el' : 'title']} (${date}), ${s.url}`;
  const studied = (p, d) => p[`existing_sidewalk_${d}_min_m`] != null, drawn = at.walk_classes === 'outline';
  if (stretches.some(p => !SIDES.some(d => studied(p, d)))) {
    const mark = !drawn ? `survey.${at.surveyed}${at.views.includes('obstacles') ? '.blocks' : at.walk_classes ? '.' + at.walk_classes : ''}`
      : TEXT['edges.' + town] ? 'edges.' + town : has((p, d) => p[`basemap_sidewalk_${d}_m`]) ? 'basemap' : 'edges';
    const s = sources[at.source] || { title: TEXT['edges.source'].en, title_el: TEXT['edges.source'].el, url: at.layer };
    lines.push(t('ask-town.source', { source: name(s, t(mark)) }));
  }
  for (const id of new Set(stretches.filter(p => SIDES.some(d => studied(p, d))).map(p => p.existing_source))) {
    const date = stretches.find(p => p.existing_source === id).existing_date.split('-').reverse().join('/');
    lines.push(t(lines.length ? 'ask-town.source_part' : 'ask-town.source', { source: name(sources[id], date) }));
  }
  if (drawn) lines.push(t('ask-town.drawn'));
  if (has((p, d) => ['existing', 'survey'].some(k => p[`${k}_sidewalk_${d}_min_m`] < p[`${k}_sidewalk_${d}_max_m`]))) lines.push(t('ask-town.narrowest'));
  if (stretches.some(p => ['unchecked', 'contradicted'].includes(p.side_check))) lines.push(t('ask-town.swapped'));
  return [...lines, t('ask-town.total')];
}

function letter(l, { p, part, parts, sources, url, tight, pressed }) {
  const { t, width } = words(l), bad = c => c && tight(c), unit = l === 'el' ? 'μ.' : 'm';
  const sum = test => Math.round(parts.reduce((s, o) => s + (o.pair || (o.sides || []).filter(x => !x[2]).map(x => x[1])).filter(test).length * o.m, 0));
  const town = t('area.' + p.settlement), street = p.street_name;
  const where = o => {
    const { from: a, to: b } = o;
    if (a && a === b) return t('ask-town.at', { a });
    return a && b ? t('ask-town.between_streets', { a, b }) : a || b ? t('ask-town.near', { a: a || b }) : t('ask-town.part');
  };
  const said = o => (o.pair ? o.pair.map(width) : o.sides.filter(x => !x[2] && bad(x[1])).map(([d, c]) => `${t('walk.' + d)}: ${width(c)}`)).join(', ');
  const weight = o => o.m * classes(o).filter(bad).length, worst = parts.filter(weight).sort((a, b) => weight(b) - weight(a));
  const totals = [[sum(c => c === 'none'), 'ask-town.missing'], [sum(c => c !== 'none' && bad(c)), 'ask-town.thin'], [sum(c => !c), 'ask-town.unread']];
  const body = [
    t('ask-town.hello'), '',
    t('ask-town.about', { street, town: town + (part ? `, ${t('ask-town.district')} ${t(`part.${p.settlement}.${part}`)}` : '') }),
    ...totals.filter(([n]) => n).map(([n, key]) => `- ${t(key, { n })}`), '',
    t(worst.length > WORST ? 'ask-town.worst' : 'ask-town.parts'),
    ...worst.slice(0, WORST).map(o => `- ${where(o)} (${Math.round(o.m)} ${unit}): ${said(o)}`), '',
    ...(pressed[l] ? [pressed[l], ''] : []),
    ...origin(l, parts.flatMap(o => o.on.map(s => s.p)).filter(o => !unknown(o)), p.settlement, sources), '',
    t('ask-town.map', { url }), '',
    t('ask-town.ask'), '', t('ask-town.bye'),
  ];
  return { subject: t('ask-town.subject', { street, town }), body: body.join('\n') };
}
/** A stretch without any width says nothing about where the widths come from. */
const unknown = p => p.survey_sidewalk_narrower_m == null && !SIDES.some(d => [`existing_sidewalk_${d}_min_m`, `survey_sidewalk_${d}_class_m`, `survey_sidewalk_${d}_min_m`, `outline_sidewalk_${d}_width_m`, `basemap_sidewalk_${d}_m`].some(k => p[k] != null));

export default {
  async street(box, app) {
    const { street: p, part, rows, get, tight, T, esc } = app, { parts } = whole(p, rows, app);
    if (!parts.some(o => classes(o).some(tight))) { box.innerHTML = `<div class="un">${T('ask-town.nothing')}</div>`; return; }
    const about = { p, part, parts, tight, sources: (await get('published_widths.json')).sources, url: Share.link(p, part), pressed: { el: await self.CantPass?.said(p, 'el'), en: await self.CantPass?.said(p, 'en') } }, { subject, body } = letter('el', about);
    const to = (await get('letter-to.json').catch(() => ({})))[p.settlement] || {}, where = to.email ? 'ask-town.to' : to.page ? 'ask-town.page' : 'ask-town.no_address'; // the letter is of use without it too
    box.innerHTML = `<p>${T('ask-town.intro')}</p><p id="ask-to" style="overflow-wrap:anywhere">${T(where, { email: `<b>${esc(to.email)}</b>`, url: esc(to.page), day: esc(to.seen?.split('-').reverse().join('/')) })}</p><textarea id="ask-body" lang="el" rows="12" aria-label="${T('ask-town.body_label')}">${esc(body)}</textarea>
      <div class="b" style="margin-top:12px"><button id="ask-copy">${T('ask-town.copy')}</button>${where === 'ask-town.page' ? '' : `<a class="bt" id="ask-mail" href="mailto:">${T('ask-town.mail')}</a>`}</div><p id="ask-msg" class="s" role="status"></p><div id="ask-more" style="margin-top:12px" hidden><p>${T('ask-town.more')}</p><button id="ask-neighbour">${T('ask-town.neighbour')}</button><p class="s" role="status"></p></div>
      ${document.documentElement.lang === 'en' ? `<details><summary>${T('ask-town.in_english')}</summary><p id="ask-english" class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(letter('en', about).body)}</p></details>` : ''}
      <p class="s">${T('ask-town.private')}</p>`;
    const at = id => box.querySelector(id), text = at('#ask-body'), say = key => (at('#ask-msg').textContent = T(key)), more = () => (at('#ask-more').hidden = !self.CantPass);
    at('#ask-neighbour').onclick = () => self.CantPass.invite(p, at('#ask-more').lastElementChild, 'write', 'ask-town.message');
    at('#ask-copy').onclick = async () => {
      try { await navigator.clipboard.writeText(text.value); say('ask-town.copied'); } catch { text.focus(); text.select(); say('ask-town.by_hand'); }
      more();
    };
    // what the visitor changed goes along
    if (at('#ask-mail')) at('#ask-mail').onclick = e => { e.currentTarget.href = `mailto:${to.email || ''}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text.value.replace(/\n/g, '\r\n'))}`; more(); };
  },
};
