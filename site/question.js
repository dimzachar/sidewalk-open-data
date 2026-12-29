/* The question that a councillor can hand in to the municipal council, inside the fold of the town's report. index.html fetches this when a visitor opens that fold.
   The text is made by scripts/build_question.py, and report.js prints the same one. A town without a list of its worst streets has one about what its own plan says, or, where no width of a sidewalk is known, about whether they were measured, or about its accessibility plan alone. A town without any has nothing here.
   It is in Greek, because the council reads it. The English page has a translation. Nothing is sent from here. */
const Question = {
  async fill(box, town, { T, esc, get, now }) {
    const text = await get(`${town}-question.json`);
    if (!now()) return; // another town was opened in the meantime
    box.innerHTML = !text.el ? '' : `<h3>${T('question.title')}</h3><p>${T('question.lead')}</p><p class="s">${T('question.law')}</p><textarea lang="el" rows="12" aria-label="${T('question.title')}">${esc(text.el.join('\n\n'))}</textarea>
      <div class="b" style="margin-top:12px"><button>${T('question.copy')}</button></div><p class="s" role="status"></p>
      ${document.documentElement.lang === 'en' ? `<details><summary>${T('question.in_english')}</summary><p class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(text.en.join('\n\n'))}</p></details>` : ''}`;
    if (!text.el) return;
    const area = box.querySelector('textarea'), say = key => (box.querySelector('[role=status]').textContent = T(key));
    box.querySelector('button').onclick = async () => {
      try { await navigator.clipboard.writeText(area.value); say('question.copied'); } catch { area.focus(); area.select(); say('question.by_hand'); }
    };
  },
};
