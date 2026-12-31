// {"on": ["town"], "view": "walk"}
/* "Grade for the sidewalks": the letter of the town, A to F, as a picture to save or to send, or why it has none.
   scripts/build_grades.py has the rule and draws the picture. Apps show the same one beside the link /grade/<town>. */
export default {
  async town(box, app) {
    const { town, T, esc, get } = app, since = Fit.since(app.every, T), { grade, file, say, alt, why, own, note } = (await get(`pictures/${town}-grade.json`))[document.documentElement.lang];
    const more = `<p class="s"><a href="compare${grade ? '#' + town : ''}">${T('town-grade.all')}</a></p>`;
    if (!grade) { box.innerHTML = `<p>${esc(why)}</p>${more}`; return; }
    const url = `${location.origin}/grade/${town}`, name = `${town}-grade.png`;
    box.innerHTML = `<img src="${esc(file)}" width="1200" height="630" alt="${esc(alt)}" style="display:block;width:100%;height:auto">
      <div class="b" style="margin:12px 0"><a class="bt" id="grade-save" href="${esc(file)}" download="${esc(name)}">${T('sharing.save')}</a></div><div></div>${own ? `<p class="s">${esc(own)}</p>` : ''}${note ? `<p class="s">${esc(note)}</p>` : ''}${since}${more}`;
    const line = Share.offer(box.children[2], app, url, 'grade', T('town-grade.link'));
    if (!navigator.canShare) return;
    // fetched beforehand, because a phone lets a page send only right after the press
    const picture = new File([await (await fetch(file)).blob()], name, { type: 'image/png' }), send = { files: [picture], text: `${say}\n${url}` };
    if (!navigator.canShare(send)) return;
    box.querySelector('.b').insertAdjacentHTML('afterbegin', `<button id="grade-send">${T('sharing.send')}</button>`);
    box.querySelector('#grade-send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') line(T('sharing.not_sent')); });
  },
};
