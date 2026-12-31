/* "Streets near me": the street nearest to the visitor. The map fetches this file and find.js when the button is pressed. No location leaves the browser. */
const Near = (() => {
  const REACH = 150;            // metres: a street further away is not the one a visitor stands on
  const TOO_ROUGH = 1000, ROUGH = 40;  // metres: how vague a location may be before it is refused, and before the card warns

  /** Metres from a point to the nearest edge of a web map square, 0 inside it. */
  function toSquare([lon, lat], key, zoom) {
    const [x, y] = key.split('/').map(Number), n = 2 ** zoom, west = x / n * 360 - 180, east = (x + 1) / n * 360 - 180;
    const [north, south] = [y, y + 1].map(y => Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI);
    return Find.away([lon, lat], [[Math.max(west, Math.min(east, lon)), Math.max(south, Math.min(north, lat))]]);
  }
  /** The stretch nearest to a point, or the nearest town when none is within reach. It loads only the towns that could hold it. */
  async function nearest(at, { zoom, places, squares }, rows) {
    const from = places.map(() => Infinity);
    for (const key in squares) { const d = toSquare(at, key, zoom); for (const i of squares[key]) from[i] = Math.min(from[i], d); }
    const order = places.map((p, i) => ({ town: p[0], part: p[1], d: from[i] })).sort((a, b) => a.d - b.d);
    let best;
    for (const { town, part, d } of order) {
      if (d > (best ? best.d : REACH)) break;
      for (const p of await rows(town, part)) {
        const m = p.settlement === town ? Find.away(at, p.xy) : Infinity;
        if (m <= REACH && (!best || m < best.d)) best = { p, d: m, town, part };
      }
    }
    return best || { town: order[0].town, d: order[0].d, none: true };
  }

  /** The "Streets near me" button. where() changes when the visitor moves on, and then a late answer is dropped. */
  function locator({ button, status, T, get, rows, where, open, fault, everyTown }) {
    if (!navigator.geolocation) return button.parentNode.remove();
    let squares, said;
    const say = (key, v) => { said = key && [key, v]; status.textContent = key ? T(key, v) : ''; };
    const town = (key, v) => say(key, { ...v, get town() { return T('area.' + v.a); } });
    async function found({ coords: c }, was) {
      if (c.accuracy > TOO_ROUGH) return say('near.too_rough', { km: Math.round(c.accuracy / 1000) });
      const at = [c.longitude, c.latitude], n = await nearest(at, squares ||= await get('street-squares.json'), rows);
      if (n.none) await everyTown(); // for its name
      if (where() !== was) return say();
      if (n.none) return town('near.none', { a: n.town, reach: REACH, km: Math.max(1, Math.round(n.d / 1000)) });
      say();
      await open(n, at, c.accuracy > ROUGH ? Math.round(c.accuracy) : null);
    }
    button.onclick = () => {
      if (button.ariaDisabled === 'true') return;
      const was = where(); say('near.looking'); button.ariaDisabled = 'true'; // "disabled" would take the focus away, and who found no street would start again at the top
      const done = () => { button.ariaDisabled = 'false'; };
      navigator.geolocation.getCurrentPosition(
        at => found(at, was).catch(e => { fault(e, 'finding the nearest street'); say('near.not_loaded'); }).finally(done),
        e => { say(e.code === 1 ? 'near.refused' : 'near.unknown'); done(); },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
    };
    return () => { if (said) say(...said); };
  }
  return { locator };
})();
