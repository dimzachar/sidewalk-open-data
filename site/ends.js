/* "Where the sidewalk ends": one stretch of a street has a sidewalk, and the next one has none on either side.
   Only the source's own "none" counts. A side that could not be read is unknown, so an end next to it is not listed.
   On a divided road the other carriageway may have a sidewalk, so its bare carriageways are left out. */
(() => {
  const SHORT = 30; // a shorter piece without a sidewalk is often only the mouth of a side street
  const least = c => ('<≤'.includes(c[0]) ? 0 : parseFloat(c.replace(/[>≥]/, ''))) + (c[0] === '>' ? 0.01 : 0);
  const bare = s => s.sides.every(c => c === 'none'), some = s => s.sides.some(c => c && c !== 'none');

  /** The bare pieces of a street that a sidewalk leads to, the longest first: {m, ends: [{at, width, p}]}. */
  function pieces(street) {
    const left = new Set(street.filter(s => bare(s) && ![0, 1].some(d => Finds.divided(s, d, street)))), walks = street.filter(some), out = [];
    if (!walks.length) return out;
    for (const first of left) {
      const piece = [first]; left.delete(first);
      for (const a of piece) for (const b of left) if (Finds.follows(a, b)) { piece.push(b); left.delete(b); }
      const m = piece.reduce((sum, s) => sum + s.m, 0), ends = new Map();
      if (m < SHORT) continue;
      for (const a of piece) for (const b of walks) {
        const at = Finds.follows(a, b); if (!at) continue;
        const width = b.sides.filter(c => c && c !== 'none').sort((x, y) => least(y) - least(x))[0], had = ends.get(at.join());
        if (!had || least(width) > least(had.width)) ends.set(at.join(), { at, width, p: a.p });
      }
      if (ends.size) out.push({ m, ends: [...ends.values()].sort((x, y) => least(y.width) - least(x.width)) });
    }
    return out.sort((a, b) => b.m - a.m);
  }

  Finds.add({
    id: 'ends', needs: 'none', title: T => T('ends.title'),
    find(streets, { T, num, nice }) {
      const list = [];
      for (const [name, street] of streets) {
        const all = pieces(street); if (!all.length) continue;
        const marks = all.flatMap(o => o.ends.map(e => e.at)), { m, ends } = all[0];
        list.push({ p: ends[0].p, name, m, marks, value: T('m', { w: num(Math.round(m)) }), text: T('ends.row', { w: nice(ends[0].width) }) + (marks.length > 1 ? `<br><span class="s">${T('ends.places', { n: marks.length })}</span>` : '') });
      }
      list.sort((a, b) => b.m - a.m);
      const count = list.reduce((n, o) => n + o.marks.length, 0);
      return {
        list, html: `<p>${T('ends.intro')}</p>` + (list.length ? `<p><i class="dot find-dot"></i>${T('ends.count', { streets: list.length, places: count })}</p>` : `<div class="un">${T('ends.nothing')}</div>`),
        notes: [T('ends.unknown'), T('ends.exact')],
      };
    },
  });
})();
