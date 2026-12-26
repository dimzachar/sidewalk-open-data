/* "Walk on this side": streets that have a sidewalk on one side, while the source says that the other side has none.
   A stretch with a side that could not be read is not counted, because that side may have a sidewalk. */
(() => {
  const walk = s => s.sides.findIndex(c => c && c !== 'none');
  // a bare side that faces the other carriageway of a divided road is the middle of the road
  const single = (s, street) => s.sides.includes('none') && walk(s) >= 0 && !Finds.divided(s, s.sides.indexOf('none'), street);

  Finds.add({
    id: 'oneside', needs: 'none',
    find(streets, tools) {
      const { T, num, all } = tools, found = all.filter(s => !s.p.street_name && single(s, [])), list = [];
      for (const [name, street] of streets) {
        const one = street.filter(s => single(s, street)); if (!one.length) continue;
        found.push(...one);
        const m = Finds.metres(one);
        list.push({ p: one.reduce((a, b) => (b.m > a.m ? b : a)).p, name, m, value: T('m', { w: num(Math.round(m)) }), text: T('oneside.row', { sides: Finds.compass(one, walk, tools) }) });
      }
      list.sort((a, b) => b.m - a.m);
      return {
        list, bands: found.map(s => (walk(s) ? s.p.xr : s.p.xl) || s.xy),
        html: `<p>${T('oneside.intro')}</p>` + (found.length ? `<p><i class="find-key"></i>${T('oneside.count', { km: num(Finds.metres(found) / 1000, 1) })}</p>` : `<div class="un">${T('oneside.nothing')}</div>`),
        notes: [T('oneside.unknown'), T('oneside.caution')],
      };
    },
  });
})();
