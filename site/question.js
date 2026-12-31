/* The question that a councillor can hand in to the municipal council, inside the fold of the town's report. index.html fetches this when a visitor opens that fold.
   The text is made by scripts/build_question.py, and report.js prints the same one. A town without a list of its worst streets has one about what its own plan says, or, where no width of a sidewalk is known, about whether they were measured, or about its accessibility plan. A town without any has nothing here.
   With a district of Athens open it is a proposal that the council of that district can adopt, from scripts/build_proposal.py: a member of it has no question of their own in the law.
   It is in Greek, because the council reads it. The English page has a translation. Nothing is sent from here.
   Most visitors are no councillors, so a second button hands a short message with the link to this report to their own apps, or copies it. The link opens the Greek report, where the same text is. */
const Question = {
  async fill(box, town, part, { T, esc, get, now }) {
    const text = await get(`${[town, part].filter(Boolean).join('-')}-question.json`);
    const [title, lead, law] = part ? ['question.part.title', 'question.part.lead', 'question.part.law'] : ['question.title', 'question.lead', 'question.law'];
    if (!now()) return; // another town or district was opened in the meantime
    box.innerHTML = !text.el ? '' : `<h3>${T(title)}</h3><p>${T(lead)}</p>${part ? `<details class="rest"><summary>${T('question.part.law_title')}</summary><p class="s">${T(law)}</p></details>` : `<p class="s">${T(law)}</p>`}<textarea lang="el" rows="12" aria-label="${T(title)}">${esc(text.el.join('\n\n'))}</textarea>
      <div class="b" style="margin-top:12px"><button>${T('question.copy')}</button><button class="pass-on">${T(part ? 'question.part.pass' : 'question.pass')}</button></div><p class="s" role="status"></p>
      ${document.documentElement.lang === 'en' ? `<details><summary>${T('question.in_english')}</summary><p class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(text.en.join('\n\n'))}</p></details>` : ''}`;
    if (!text.el) return;
    const area = box.querySelector('textarea'), say = key => (box.querySelector('[role=status]').textContent = T(key));
    box.querySelector('button').onclick = async () => {
      try { await navigator.clipboard.writeText(area.value); say('question.copied'); } catch { area.focus(); area.select(); say('question.by_hand'); }
    };
    box.querySelector('.pass-on').onclick = async () => {
      const line = box.querySelector('[role=status]'), url = `${location.origin}/${town}?report${part ? `&part=${part}` : ''}&lang=el`; line.textContent = '';
      const message = `${T(part ? 'question.part.message' : 'question.message', { place: T(`area.${town}`) + (part ? `, ${T(`part.${town}.${part}`)}` : '') })}\n${url}`;
      if (navigator.share) { try { return await navigator.share({ text: message }); } catch (e) { if (e.name === 'AbortError') return; } }
      try { await navigator.clipboard.writeText(message); say('question.message_copied'); } catch {
        line.innerHTML = `<label>${T('sharing.copy_by_hand')} <input readonly></label>`; const field = line.querySelector('input'); field.value = url; field.select();
      }
    };
  },
};
