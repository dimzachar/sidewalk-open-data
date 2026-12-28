// {"on": ["town"]}
/* "Share this town": the picture that scripts/build_town_pictures.py drew of the town, to save or to send, and the link to the town.
   Apps show the same picture beside that link. A town that has a list of its worst streets (scripts/build_worst.py) gets a link to it. */
export default {
  async town(box, app) {
    const { town, T, esc, get } = app, url = `${location.origin}/${town}`;
    const { file, say, band, alt, worst } = (await get(`pictures/${town}.json`))[document.documentElement.lang], name = `${town}.png`;
    box.innerHTML = `<img src="${esc(file)}" width="1200" height="630" alt="${esc(alt)}" style="display:block;width:100%;height:auto">
      <div class="b" style="margin:12px 0"><a class="bt" id="town-save" href="${esc(file)}" download="${esc(name)}">${T('sharing.save')}</a></div>${worst ? `<p><a id="town-worst" href="/${esc(worst)}">${T('town-picture.worst')}</a></p>` : ''}<div></div><div></div>`;
    const line = Share.offer(box.lastElementChild.previousElementSibling, app, url, 'town', T('town-picture.link'));
    Share.embed(box.lastElementChild, app, town, 'town-embed');
    if (!navigator.canShare) return;
    // fetched beforehand, because a phone lets a page send only right after the press
    const picture = new File([await (await fetch(file)).blob()], name, { type: 'image/png' }), send = { files: [picture], text: `${say}${band ? ` (${band})` : ''}\n${url}` };
    if (!navigator.canShare(send)) return;
    box.querySelector('.b').insertAdjacentHTML('afterbegin', `<button id="town-send">${T('sharing.send')}</button>`);
    box.querySelector('#town-send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') line(T('sharing.not_sent')); });
  },
};
