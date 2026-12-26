/* Reads the packed data files of the page. scripts/pack.py makes them and says how they are laid out. */
const Data = (() => {
  const LINES = ['xy', 'xl', 'xr'];
  /** A stretch. Its lines stay in one list for the whole file, and become [longitude, latitude] pairs only when asked for. */
  class Row {
    #lines; #i;
    constructor(lines, i) { this.#lines = lines; this.#i = i; }
    /** One line as longitude, latitude, longitude, latitude and so on. Empty when the stretch does not have it. */
    flat(k) { const l = this.#lines[k]; return l.c.subarray(2 * l.from[this.#i], 2 * l.from[this.#i + 1]); }
    #pairs(k) { const f = this.flat(k), out = []; for (let i = 0; i < f.length; i += 2) out.push([f[i], f[i + 1]]); return out.length ? out : undefined; }
    get xy() { return this.#pairs('xy'); }
    get xl() { return this.#pairs('xl'); }
    get xr() { return this.#pairs('xr'); }
  }

  function starts(n) { const from = new Uint32Array(n.length + 1); for (let i = 0; i < n.length; i++) from[i + 1] = from[i] + n[i]; return from; }

  function rows({ n, cols, lines }) {
    const made = {};
    for (const k of LINES) {
      const { n: count, d } = lines[k], c = new Float64Array(d.length), from = starts(count), own = made.xy;
      let x = 0, y = 0;
      for (let i = 0; i < n; i++) {
        if (own) x = Math.round(own.c[2 * own.from[i]] * 1e6), y = Math.round(own.c[2 * own.from[i] + 1] * 1e6);
        for (let j = 2 * from[i]; j < 2 * from[i + 1]; j += 2) c[j] = (x += d[j]) / 1e6, c[j + 1] = (y += d[j + 1]) / 1e6;
      }
      made[k] = { c, from };
    }
    const out = Array.from({ length: n }, (_, i) => new Row(made, i));
    for (const k in cols) {
      const c = cols[k];
      if (c.of) { for (let i = 0; i < n; i++) if (c.at[i]) out[i][k] = c.of[c.at[i] - 1]; }
      else for (let i = 0; i < n; i++) if (c[i] !== null) out[i][k] = c[i];
    }
    return out;
  }

  function shapes(list) {
    let x = 0, y = 0;
    return list.map(({ k, n, d }) => {
      const c = new Float64Array(d.length);
      for (let j = 0; j < d.length; j += 2) c[j] = (x += d[j]) / 1e6, c[j + 1] = (y += d[j + 1]) / 1e6;
      return { k, c, from: starts(n) };
    });
  }

  return { unpack: o => (o?.cols ? rows(o) : o?.shapes ? shapes(o.shapes) : o) };
})();
