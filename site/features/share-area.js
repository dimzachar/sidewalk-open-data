// {"on": ["area"]}
/* "Share Παγκράτι": the address of a neighbourhood that was looked up, /<town>/<neighbourhood>, and its picture to save or to send.
   scripts/build_area_pages.py makes both. Where too little is measured for a figure there is no picture, only the link.
   Those with a figure can also meet another one on /duel, so a link leads there. */
export default {
  async area(box, app) {
    const { town, place, T, esc, get } = app; if (place.kind) return void Share.offer(box, app, location.href, 'area', T('share-area.link_place')); // a museum or a station has no picture of its own
    const lang = document.documentElement.lang, found = (await get(`pictures/${town}/areas.json`))[`${place.at[1]},${place.at[0]}`];
    const url = `${location.origin}/${town}/${found.slug}`, x = found[lang];
    if (!x) { Share.offer(box, app, url, 'area', T('share-area.link_only')); box.insertAdjacentHTML('beforeend', `<p class="s">${T('share-area.few')}</p>`); return; }
    const file = `pictures/${town}/${found.slug}-${lang}.png?v=${x.v}`, name = `${found.slug}.png`, title = `${place.name}, ${T('area.' + town)}`;
    box.innerHTML = `<img src="${file}" width="1200" height="630" alt="${title}. ${esc(x.say)}. ${esc(x.note)}" style="display:block;width:100%;height:auto">
      <div class="b" style="margin:12px 0"><a class="bt" id="area-save" href="${file}" download="${name}">${T('sharing.save')}</a></div><div></div>
      <p style="margin-top:12px"><a id="area-duel" href="${lang === 'el' ? 'el/duel' : 'duel'}#mine=${town},n,${place.at[1]},${place.at[0]}">${T('share-area.duel')}</a></p>`;
    const line = Share.offer(box.children[2], app, url, 'area', T('share-area.link'));
    if (!navigator.canShare) return;
    // fetched beforehand, because a phone lets a page send only right after the press
    const picture = new File([await (await fetch(file)).blob()], name, { type: 'image/png' }), plain = new DOMParser().parseFromString(title, 'text/html').body.textContent;
    const send = { files: [picture], text: `${plain}: ${x.say}\n${url}` };
    if (!navigator.canShare(send)) return;
    box.querySelector('.b').insertAdjacentHTML('afterbegin', `<button id="area-send">${T('sharing.send')}</button>`);
    box.querySelector('#area-send').onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') line(T('sharing.not_sent')); });
  },
};
