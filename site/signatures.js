/* The sheet to sign with neighbours: one A4 page that goes to the municipality with the letter about a street (features/ask-town.js, which fetches this on the press).
   - It is in Greek, because the municipality reads it. It asks for what the letter asks, in the words of several people.
   - The figures are those of the letter, with their source. Where the letter claims nothing about the sidewalks, there are lines to write on by hand instead.
   - Whoever signs gives a name and a signature, and nothing else: no telephone, address or number of an identity card. Who gets the answer is in the letter, so one person's details are not passed from door to door.
   - Nothing is typed in, stored or sent. The sheet is printed empty.
   - As many rows as the page has room for: they are counted in the browser, because a long name or source takes room.
   - The QR code leads to the site's address in data/site.json, as on the poster, because paper stays. */
import { qrcode } from './vendor/qrcode/qrcode.js';
import { target } from './poster.js';

const WIDE = 178, HIGH = 265; // millimetres inside the margins, with a few to spare, so that no browser makes a second page
const ROW = 9.5; // millimetres: room to write by hand
const MM = 96 / 25.4;
const STYLE = `@page{size:A4 portrait;margin:14mm 16mm}
#paper .sheet{font-size:11pt;line-height:1.35;color:#000;background:#fff}#paper .sheet p{margin:0}
#paper .sheet .top{display:grid;grid-template-columns:minmax(0,1fr) 27mm;gap:0 8mm;border-bottom:1.2pt solid #000;padding-bottom:4mm}#paper .sheet svg{display:block;width:27mm;height:27mm}
#paper .sheet h1{font-size:27pt;line-height:1.05;margin:1.5mm 0;overflow-wrap:anywhere}#paper .sheet .to{font-weight:600}#paper .sheet .scan{font-size:8pt;line-height:1.2;margin-top:1mm}
#paper .sheet h2{font-size:13pt;line-height:1.2;margin:4mm 0 1.5mm}#paper .sheet ol{margin:0;padding-left:6mm}#paper .sheet li{margin:0 0 1mm}
#paper .sheet .s{font-size:8pt;line-height:1.3;color:#333;margin-top:1mm;overflow-wrap:anywhere}#paper .sheet .line{height:8.5mm;border-bottom:.6pt solid #000}
#paper .sheet table{width:100%;border-collapse:collapse;table-layout:fixed;margin:4mm 0 2mm;font-size:10pt}#paper .sheet :is(th,td){height:${ROW}mm;box-sizing:border-box;border:.6pt solid #000;padding:0 2mm;text-align:left;vertical-align:middle}
#paper .sheet th{height:7mm;font-weight:600}#paper .sheet :is(th,td):first-child{width:10mm;text-align:center;padding:0}#paper .sheet :is(th,td):last-child{width:62mm}`;

function code(text) {
  const q = qrcode(0, 'M'); q.addData(text); q.make();
  const n = q.getModuleCount(); let d = '';
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) d += `M${x} ${y}h1v1h-1z`;
  return `<svg viewBox="0 0 ${n} ${n}" shape-rendering="crispEdges" data-link="${text.replace(/&/g, '&amp;')}" aria-hidden="true"><path d="${d}"/></svg>`;
}

/** The page with so many rows. t: the texts in Greek. about: {street, town, point, facts}, facts as letter() in ask-town.js gives them, or none. */
function sheet({ t, esc, link }, { street, town, point, facts }, rows) {
  const asks = ['signatures.check', !facts ? 'signatures.repair' : facts.missing && facts.thin ? 'signatures.build_both' : facts.missing ? 'signatures.build' : 'signatures.build_wider', 'signatures.answer'];
  return `<section class="sheet" lang="el"><div class="top"><div><p class="to">${t('signatures.to')}</p><h1>${esc(street)}</h1><p>${esc([town, point].filter(Boolean).join('. '))}</p></div><div>${code(link)}<p class="scan">${t('signatures.scan')}</p></div></div>
    <h2>${t('signatures.ask')}</h2><ol>${asks.map(k => `<li>${t(k)}</li>`).join('')}</ol>
    ${facts ? `<h2>${t('signatures.widths')}</h2>${facts.totals.map(x => `<p class="figure">${esc(x[0].toUpperCase() + x.slice(1))}</p>`).join('')}<p class="s">${facts.from.map(esc).join(' ')}</p>` : `<h2>${t('signatures.trouble')}</h2><div class="line"></div><div class="line"></div>`}
    <table><thead><tr><th></th><th>${t('signatures.name')}</th><th>${t('signatures.signature')}</th></tr></thead><tbody>${Array.from({ length: rows }, (_, i) => `<tr><td>${i + 1}</td><td></td><td></td></tr>`).join('')}</tbody></table>
    <p class="s">${t('signatures.use')}</p></section>`;
}

/** Puts the sheet into #paper with as many rows as fit, and gives their number. The style has to be in the page. */
function fill(paper, tools, about) {
  const was = paper.style.cssText, high = rows => { paper.innerHTML = sheet(tools, about, rows); return paper.firstElementChild.getBoundingClientRect().height / MM; };
  paper.style.cssText = `display:block;position:absolute;left:0;top:0;visibility:hidden;width:${WIDE}mm`;
  try { const rows = Math.max(1, Math.floor((HIGH - high(1)) / ROW) + 1); high(rows); return rows; } finally { paper.style.cssText = was; }
}

/** Prints the sheet alone. index.html hides the rest of the page while it has the class "paper", which summary.js takes off again. words: a text in Greek by its key. p, part: the stretch and the district, for the link. */
export async function print({ get, esc, words, p, part }, about) {
  const { site, text } = await get('later-signatures.json'); Object.assign(TEXT, text);
  const paper = document.getElementById('paper'), style = document.createElement('style'), title = document.title;
  style.textContent = STYLE; document.head.append(style); await document.fonts.ready;
  fill(paper, { t: words, esc, link: target(p, part, site, 'el') }, about);
  document.documentElement.classList.add('paper'); document.title = `${words('signatures.file')} ${about.street}`; // the name of a saved file
  // not on "afterprint", for the reason that summary.js gives
  for (const e of ['pointerdown', 'keydown']) addEventListener(e, () => { style.remove(); document.title = title; }, { once: true, capture: true });
  window.print();
}
