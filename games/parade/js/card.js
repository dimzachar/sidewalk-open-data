// The picture to share: the longest line there was, and the street that squeezed most of them off.
import { T } from './text.js';
import { CLASS } from './scene.js';
const FACE = '"Fira Sans Extra Condensed","Arial Narrow",Arial,sans-serif';

export function card(stage, { kinds, peak, colour, ruin, place, site }) {
  const c = document.createElement('canvas'), x = c.getContext('2d'), W = 1080;
  c.width = W; c.height = 1350;
  const fit = (text, size, most, weight = 900) => { do x.font = `${weight} ${size}px ${FACE}`; while (x.measureText(text).width > most && (size -= 2) > 18); return size; };
  x.fillStyle = '#ffcf33'; x.fillRect(0, 0, W, 1350);
  x.drawImage(stage.portrait(kinds, colour), 0, 205);
  x.textAlign = 'center'; x.textBaseline = 'alphabetic';
  x.fillStyle = '#c4261d'; fit(T.peak(peak), 124, 990); x.fillText(T.peak(peak), W / 2, 140);
  x.fillStyle = '#2a1a12'; fit(T.peakIn(place), 40, 980, 600); x.fillText(T.peakIn(place), W / 2, 196);
  x.fillStyle = '#2a1a12'; x.fillRect(0, 905, W, 445);
  if (ruin) {
    const name = ruin.name || T.noname;
    x.fillStyle = '#fff6e4'; x.font = `600 42px ${FACE}`; x.fillText(T.then, W / 2, 962);
    // an Athens street plate
    x.fillStyle = '#17489c'; x.beginPath(); x.roundRect(90, 985, 900, 138, 10); x.fill();
    x.strokeStyle = '#fff'; x.lineWidth = 5; x.beginPath(); x.roundRect(100, 995, 880, 118, 6); x.stroke();
    x.fillStyle = '#fff'; const s = fit(name, 88, 830, 800); x.fillText(name, W / 2, 1054 + s * 0.34);
    x.fillStyle = CLASS[ruin.cls]; x.fillRect(90, 1142, 900, 58);
    x.fillStyle = '#fff'; fit(T.spot[ruin.cls], 42, 860, 800); x.fillText(T.spot[ruin.cls], W / 2, 1185);
    x.fillStyle = '#ffcf33'; fit(T.lost(ruin.n), 68, 900); x.fillText(T.lost(ruin.n), W / 2, 1266);
  } else { x.fillStyle = '#ffcf33'; fit(T.clean, 72, 980); x.fillText(T.clean, W / 2, 1110); }
  x.fillStyle = '#e8d9bd'; fit(`${T.source} · ${site.replace('https://', '')}`, 27, 1000, 600); x.fillText(`${T.source} · ${site.replace('https://', '')}`, W / 2, 1318);
  return c;
}
