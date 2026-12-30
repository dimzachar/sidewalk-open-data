/* Sharing one street: a link that opens it, and the button that makes its picture with picture.js. */
const Share = (() => {
  const NEAR = 60; // metres: a stretch further than this from where the link points is not the same one
  const at = p => { const [x, y] = Summary.middle(p.xy); return [y, x].map(v => v.toFixed(5)).join(); };
  /** The address of a stretch inside the page, and the one to send to people. /<town> is a small page with the town's preview for social apps.
      /ask after it asks whoever opens it to press "I can't pass here" too, /here only puts that button on top, and /write opens the letter to the municipality (cant-pass.js). */
  const hash = (p, part) => `#${p.settlement}${part ? '-' + part : ''}/${encodeURIComponent(p.id)}/${at(p)}`;
  const link = (p, part) => `${location.origin}/${p.settlement}?street=${encodeURIComponent(p.id)}&at=${at(p)}${part ? '&part=' + part : ''}`;
  /** Where a stretch lies, in words: its town, or the municipality next door where it lies clearly in that one (scripts/fetch_next_towns.py). say(key) gives a text in the language l. */
  const next = p => (p.next_town && typeof TOWNS !== 'undefined' && TOWNS[p.settlement].beside?.[p.next_town]) || null;
  const place = (p, l, say) => next(p)?.[l] || say(`area.${p.settlement}`);
  function read(address) {
    const m = /^#([a-z-]+?)(?:-(\d+))?(?:\/([^/]+)\/(-?[\d.]+)(?:,|%2C)(-?[\d.]+)(?:\/(ask|here|write))?)?$/i.exec(address);
    if (!m) return null;
    let id = m[3];
    try { id = id && decodeURIComponent(id); } catch { /* a damaged id: the place still finds the stretch */ }
    return { town: m[1], part: m[2], street: id && { id, lat: +m[4], lon: +m[5], then: m[6] } };
  }
  /** The stretch that a link means. A rebuild of the data can number the stretches anew, so an id counts only at its place. */
  function find(rows, { id, lat, lon }) {
    const far = p => { const [x, y] = Summary.middle(p.xy); return Math.hypot((x - lon) * Math.cos(lat * Math.PI / 180), y - lat) * 111195; };
    const same = rows.find(p => p.id === id);
    if (same && far(same) <= NEAR) return same;
    const [best] = rows.map(p => [far(p), p]).sort((a, b) => a[0] - b[0]);
    return best && best[0] <= NEAR ? best[1] : null;
  }

  /** Fills a box with a link, and a button that copies it. Gives back what writes the line under them. done: the text once it is copied. */
  function offer(box, { T, esc }, url, id, label, done = T('sharing.copied')) {
    box.innerHTML = `<label class="f" for="${id}-link">${label}</label><div class="pick"><input id="${id}-link" readonly value="${esc(url)}"><button id="${id}-copy">${T('sharing.copy')}</button></div><p id="${id}-msg" class="s" role="status"></p>`;
    const field = box.querySelector('input'), line = box.querySelector('.s'), say = text => (line.textContent = text);
    field.onfocus = () => field.select();
    box.querySelector('button').onclick = async () => {
      try { await navigator.clipboard.writeText(url); say(done); } catch { field.focus(); field.select(); say(T('sharing.copy_by_hand')); }
    };
    return say;
  }

  /** Offers the code with which another site shows this town, or this street of it (site/embed.js). It ends up in other people's articles, so what it asks for must keep working. */
  function embed(box, t, town, id, p) {
    const { T, esc } = t, q = new URLSearchParams({ town, lang: document.documentElement.lang });
    if (p) { q.set('street', p.id); q.set('at', at(p)); if (t.part) q.set('part', t.part); }
    const title = [p?.street_name, T('area.' + town)].filter(Boolean).join(', '), code = `<iframe src="${location.origin}/embed?${esc(q)}" title="${esc(title)}" width="100%" height="600" style="border:0" loading="lazy"></iframe>`;
    offer(box, t, code, id, T('sharing.embed'), T('sharing.embed_copied'));
  }

  // ---- the card's button, and what it opens
  let last, script;
  /** picture.js draws. It is fetched with its texts when a visitor first asks for a picture. */
  const drawer = get => script ||= Promise.all([get('later-picture.json').then(x => Object.assign(TEXT, x.text)), new Promise((done, fail) => { const e = document.createElement('script'); e.src = 'picture.js'; e.onload = done; e.onerror = () => { e.remove(); fail(Error('picture.js did not load')); }; document.head.append(e); })]).catch(e => { script = null; throw e; });
  const button = T => `<button class="share" id="street-share" aria-expanded="false" aria-controls="send">${T('sharing.button')}</button><div id="send" hidden></div>`;
  /** t: what the page already has (T, num, lang, esc, get, fault, name, part) */
  async function open(t, p) {
    const { T, esc } = t, box = document.getElementById('send'), b = document.getElementById('street-share');
    if (!box.hidden) { box.hidden = true; b.setAttribute('aria-expanded', 'false'); return; }
    const url = link(p, t.part);
    box.hidden = false; b.setAttribute('aria-expanded', 'true');
    const say = offer(box, t, url, 'share', T('sharing.link'));
    say(T('sharing.drawing')); box.insertAdjacentHTML('beforeend', '<div id="share-pic"></div><div></div>');
    embed(box.lastElementChild, t, p.settlement, 'share-embed', p);
    // a street without a name is called by where it is (nameless.js)
    const spell = n => (t.lang === 'el' ? n : latin(n)), beside = p.block?.where(t.lang, spell);
    let made, pressed;
    try { await drawer(t.get); made = await Picture.make({ ...t, beside }, p); pressed = await self.CantPass?.line(p); } catch (e) { t.fault(e, 'drawing a street'); say(T('sharing.failed')); return; }
    const pic = box.querySelector('#share-pic');
    if (!pic.isConnected) return; // the visitor went on to another street
    const { x, file } = made, send = { files: [file], text: `${p.block?.title(t.lang, spell) || x.name}, ${place(p, t.lang, T)}. ${x.say}${x.plan ? ` (${x.plan})` : ''}${pressed ? `\n${pressed}` : ''}\n${url}` };
    if (last) URL.revokeObjectURL(last);
    last = URL.createObjectURL(file); say('');
    const spoken = [x.name, x.where, x.plan, x.say, ...x.labels.map(l => l.join(': ')), x.sources].filter(Boolean).join('. ').replace(/\.\./g, '.');
    pic.innerHTML = `<div class="b">${navigator.canShare?.(send) ? `<button id="share-send">${T('sharing.send')}</button>` : ''}<a class="bt" id="share-save" href="${last}" download="${esc(file.name)}">${T('sharing.save')}</a></div><img src="${last}" width="1080" height="1350" alt="${esc(spoken)}">`;
    // the poster, with its own file and texts
    pic.insertAdjacentHTML('beforeend', `<button id="poster-make" style="margin-top:14px">${T('poster.button')}</button><p class="s" role="status"></p><div></div>`);
    const ask = pic.querySelector('#poster-make'), [note, sheet] = [ask.nextElementSibling, pic.lastElementChild];
    ask.onclick = async () => {
      ask.disabled = true; note.textContent = T('sharing.drawing');
      try { await (await import('./poster.js')).poster(sheet, t, p, made); ask.hidden = true; note.textContent = ''; sheet.querySelector('button').focus(); } catch (e) { t.fault(e, 'drawing a poster'); note.textContent = T('poster.failed'); ask.disabled = false; }
    };
    const go = pic.querySelector('#share-send');
    if (go) go.onclick = () => navigator.share(send).catch(e => { if (e.name !== 'AbortError') say(T('sharing.not_sent')); });
  }
  return { hash, link, next, place, read, find, offer, embed, drawer, button, open };
})();
