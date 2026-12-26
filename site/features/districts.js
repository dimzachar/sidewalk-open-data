// {"on": ["town"], "towns": ["athens"]}
// The open district in one sentence, and the way to the page that compares all seven (scripts/build_districts.py, which counts in the same way)
const widths = (p) => [p.survey_sidewalk_left_class_m, p.survey_sidewalk_right_class_m];
const metres = (rows) => rows.reduce((s, p) => s + p.length_m, 0);
export default {
  town(box, { rows, T, num }) {
    const text = (key, v) => T('districts.'+key, v);
    const read = rows.filter((p) => widths(p).every(Boolean)), narrow = read.filter((p) => widths(p).every((w) => w === 'none' || w === '<1.0'));
    box.innerHTML = `<p>${text('here', { n: Math.round((100 * metres(narrow)) / metres(read)), read: num(metres(read) / 1000, 1) })}</p><p><a href="athens-districts">${text('link')}</a></p>`;
  },
};
