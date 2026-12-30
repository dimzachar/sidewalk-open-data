/* The line on a map that came from the copy on the device (site/sw.js puts this script in it): that there is no connection, and from when the widths are.
   When the site answers again, it offers the current map.
   Until then, what is not in the copy, such as another town or a picture, says that it needs a connection: "Reload the page", as the map says otherwise, would not help. Nobody else downloads this file. scripts/build_kept.py puts the texts and the address here. */
{
  const TEXTS = __TEXTS__, SITE = __SITE__, BEFORE = __BEFORE__;
  const line = document.createElement('p'); line.id = 'kept-line'; line.setAttribute('role', 'status');
  document.getElementById('near-msg').after(line);
  let back = false;
  const usual = TEXT.not_loaded; TEXT.not_loaded = TEXTS['offline.not_kept'];
  const say = () => {
    const l = document.documentElement.lang === 'el' ? 'el' : 'en', T = (k, v = {}) => TEXTS[k][l].replace(/\{(\w+)\}/g, (_, n) => v[n]);
    const text = back ? T('offline.back') : T('offline.line', { date: new Date(KEPT.checked).toLocaleString(l === 'el' ? 'el-GR' : 'en-GB', { dateStyle: 'long', timeStyle: 'short', hourCycle: 'h23' }) });
    line.textContent = text + ' ' + (BEFORE.includes(location.hostname) ? T('offline.moved', { site: SITE.replace('https://', '') }) + ' ' : '');
    if (back) { const b = document.createElement('button'); b.textContent = T('offline.reload'); b.onclick = () => location.reload(); line.append(b); }
  };
  say(); new MutationObserver(say).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  const look = () => {
    const { port1, port2 } = new MessageChannel(); port1.onmessage = ({ data }) => { if (data.answer && !back) { back = true; TEXT.not_loaded = usual; say(); } };
    navigator.serviceWorker.controller?.postMessage({ ask: 'compare' }, [port2]);
  };
  addEventListener('online', look); if (navigator.onLine) look();
}
