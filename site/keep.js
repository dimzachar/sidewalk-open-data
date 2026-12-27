/* Saves a whole list of streets as a table for Excel and the like. The page shows at most 60 streets of a list, and fetches this file when a visitor asks for the rest.
   The table says what the list says, word for word, with a link to each street on the map. */
const Keep = (() => {
  /** rows: [{name, p, html}]: the street, the stretch that the list opens for it, and its row as the list writes it. */
  function table(rows, { T, lang, part }) {
    const between = lang === 'el' ? ';' : ','; // what Excel expects beside a decimal comma, and beside a decimal point
    const cell = v => (/["\n,;]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v), plain = e => e.textContent.replace(/\s+/g, ' ').trim();
    const lines = rows.map(({ name, p, html }) => {
      const t = document.createElement('template'); t.innerHTML = html.replace(/<br>/g, '\u0001');
      const [, says, figure] = t.content.firstElementChild.children; says.querySelector('b').remove();
      return [name, says.textContent.split('\u0001').map(x => x.replace(/\s+/g, ' ').trim()).filter(Boolean).join('; '), plain(figure), Share.link(p, part && (p.district || part))];
    });
    return [['keep.street', 'keep.says', 'keep.figure', 'keep.link'].map(k => T(k)), ...lines].map(l => l.map(cell).join(between)).join('\r\n') + '\r\n';
  }
  function save(rows, name, tools) {
    const a = document.createElement('a'); // the mark at the start tells Excel that the letters are Greek
    a.href = URL.createObjectURL(new Blob(['\ufeff' + table(rows, tools)], { type: 'text/csv;charset=utf-8' })); a.download = `${name}.csv`;
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  return { save };
})();
