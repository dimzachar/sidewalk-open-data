"""Draw site/share.png, the picture that apps show beside a link to the site. It holds no width of any street.
Usage : npm run site && python scripts/draw_preview.py     (needs the internet for the font; CHROMIUM_PATH as for the tests)
"""
import base64, functools, http.server, json, os, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
TEXT = json.loads((ROOT / 'site/text/preview.json').read_text(encoding='utf8'))['preview.site']
DRAW = """async text => {
  const { palette, building, pram, car, write, font } = Picture.drawing, C = palette(), W = 1200, H = 630, G = 520, m = 92;
  for (const w of [600, 800]) if (!(await document.fonts.load(font(w, 40), 'Αα Aa')).length) throw Error('the font did not load');
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H;
  const c = canvas.getContext('2d'), fill = (color, ...at) => { c.fillStyle = color; c.fillRect(...at); };
  fill(C.sea, 0, 0, W, H);
  c.save(); c.translate(0, G - 800); building(c, 0, 150, 540, C); building(c, W - 150, 150, 590, C); c.restore();   // building() stands on the ground of a street's picture
  fill(C.land, 0, G, W, H - G); fill(C.ink, 150, G, W - 300, 52); fill(C.w1, 150, G - 14, .8 * m, 66); fill(C.w3, W - 150 - 1.7 * m, G - 14, 1.7 * m, 66);
  pram(c, 150 + 1.4 * m, G, m, C); car(c, 660, G, m, C);
  const y = write(c, text.el, 180, 34, { weight: 800, from: 84, to: 60, width: 860, most: 2, color: C.ink, gap: 1.05 });
  write(c, text.en, 180, y + 6, { from: 40, to: 30, width: 860, color: C.ink });
  return canvas.toDataURL('image/png').split(',')[1];
}"""

class Files(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass

if __name__ == '__main__':
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Files, directory=ROOT / '_site'))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        page = p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH')).new_page(ignore_https_errors=False)
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.add_script_tag(url='picture.js')
        (ROOT / 'site/share.png').write_bytes(base64.b64decode(page.evaluate(DRAW, TEXT)))
