/* The question that a councillor can hand in to the municipal council, inside the fold of the town's report. index.html fetches this when a visitor opens that fold.
   The text is made by scripts/build_question.py, and report.js prints the same one. A town without a list of its worst streets has one about what its own plan says, or, where no width of a sidewalk is known, about whether they were measured, or about its accessibility plan. A town without any has nothing here.
   With a district of Athens open it is a proposal that the council of that district can adopt, from scripts/build_proposal.py: a member of it has no question of their own in the law.
   Under it a resident finds a letter to the council, which is copied with the text as it stands above, without the line for the councillor's name. What the law says of such proposals was read in its official text on 31 December 2026: articles 124 par. 2, 126 par. 1 and 2, and 129 par. 6,
   and for the districts 163 a and 167 par. 1 d. It foresees them on the agenda and obliges nobody to put them there. In the municipal council citizens may speak if it lets them. Article 129 par. 6 is not among those that hold for the districts, so the text about these does not say that they can.
   The address under it is the one of the letters about a street, from the municipality's own website (letter-to.json). For the districts the city gives one of each council's own.
   It is in Greek, because the council reads it. The English page has a translation. Nothing is sent from here.
   Most visitors are no councillors, so a second button hands a short message with the link to this report to their own apps, or copies it. The link opens the Greek report, where the same text is. */
const Question = {
  async fill(box, town, part, { T, esc, get, now }) {
    const text = await get(`${[town, part].filter(Boolean).join('-')}-question.json`);
    const [title, lead, law] = part ? ['question.part.title', 'question.part.lead', 'question.part.law'] : ['question.title', 'question.lead', 'question.law'];
    const to = (!part && (await get('letter-to.json').catch(() => ({})))[town]) || {}, place = l => TEXT[`area.${town}`][l];
    const letter = l => esc(put(TEXT[part ? 'question.part.own_letter' : 'question.own_letter'][l], l, { n: part, place: place(l) })), english = document.documentElement.lang === 'en';
    const own = n => `<details class="own"><summary>${T('question.part.own')}</summary><p>${part ? T('question.part.own_when', { n }) : `${T('question.own_when')}</p><p>${T('question.own_sure')}`}</p>${to.page ? `<p style="overflow-wrap:anywhere">${T(to.email ? 'question.own_to' : 'question.own_page', { email: `<b>${esc(to.email)}</b>`, url: esc(to.page) })}</p>` : ''}<textarea lang="el" rows="10" aria-label="${T(part ? 'question.part.own_label' : 'question.own_label')}">${letter('el')}</textarea>
      <div class="b" style="margin-top:12px"><button>${T(part ? 'question.part.own_copy' : 'question.own_copy')}</button></div><p class="s" role="status"></p>${english ? `<p class="s" style="white-space:pre-line">${T('question.in_english')}:\n\n${letter('en')}</p>` : ''}</details>`;
    if (!now()) return; // another town or district was opened in the meantime
    box.innerHTML = !text.el ? '' : `<h3>${T(title)}</h3><p>${T(lead)}</p>${part ? `<details class="rest"><summary>${T('question.part.law_title')}</summary><p class="s">${T(law)}</p></details>` : `<p class="s">${T(law)}</p>`}<textarea lang="el" rows="12" aria-label="${T(title)}">${esc(text.el.join('\n\n'))}</textarea>
      <div class="b" style="margin-top:12px"><button>${T('question.copy')}</button><button class="pass-on">${T(part ? 'question.part.pass' : 'question.pass')}</button></div><p class="s" role="status"></p>${own(part)}
      ${document.documentElement.lang === 'en' ? `<details><summary>${T('question.in_english')}</summary><p class="s" style="white-space:pre-line;overflow-wrap:anywhere">${esc(text.en.join('\n\n'))}</p></details>` : ''}`;
    if (!text.el) return;
    const area = box.querySelector('textarea'), say = key => (box.querySelector('[role=status]').textContent = T(key));
    let below = ''; // what a browser that refused to copy made us put under the letter
    box.querySelector('.own button').onclick = async () => {
      const letter = box.querySelector('.own textarea'), line = box.querySelector('.own [role=status]'), stands = below && letter.value.endsWith(below), first = stands ? letter.value.slice(0, -below.length) : letter.value;
      // a question that the visitor has changed there since is theirs, and does not come a second time
      const more = below && !stands ? '' : `\n\n${part ? area.value : area.value.replace(text.el.at(-1), '').trimEnd()}`;
      // the visitor copies by hand what is selected, so the question has to be in it
      try { await navigator.clipboard.writeText(first + more); line.textContent = T('question.copied'); } catch { letter.value = first + more; below = more || below; letter.focus(); letter.select(); line.textContent = T('question.by_hand'); }
    };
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
