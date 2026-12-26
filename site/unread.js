/* "Not measured yet": long streets whose source gives a width, or "none", for one side only. They show where a survey would add the most.
   The middle of a divided road is not an unread sidewalk, so a side that faces the other carriageway is not counted. */
(() => {
  const LONG = 300; // metres of one street with one side unread, from which it is listed
  const missing = s => s.sides.findIndex(c => !c);
  const half = (s, street) => s.sides.filter(Boolean).length === 1 && !Finds.divided(s, missing(s), street);

  Finds.add({
    id: 'unread',
    find(streets, tools) {
      const { T, num, classes } = tools, found = [], list = [];
      for (const [name, street] of streets) {
        const some = street.filter(s => half(s, street)), m = Finds.metres(some); if (m < LONG) continue;
        found.push(...some);
        list.push({ p: some.reduce((a, b) => (b.m > a.m ? b : a)).p, name, m, value: T('m', { w: num(Math.round(m)) }), text: `${T('unread.row', { sides: Finds.compass(some, missing, tools) })}<br><span class="s">${T('unread.all', { n: num(Math.round(Finds.metres(street))) })}</span>` });
      }
      list.sort((a, b) => b.m - a.m);
      return {
        list, bands: found.map(s => s.xy),
        html: `<p>${T('unread.intro')}</p>` + (list.length ? `<p><i class="find-key"></i>${T('unread.count', { streets: list.length, km: num(Finds.metres(found) / 1000, 1) })}</p>` : `<div class="un">${T('unread.nothing')}</div>`),
        notes: [T(classes.includes('none') ? 'unread.unknown' : 'unread.maybe_none'), T('unread.divided')],
      };
    },
  });
})();
