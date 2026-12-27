"""A phone that walks: positions for the page, along a route or away from it, with the errors that a phone makes."""
import math, random

# In the place of the phone's own: the test hands in each position. asked counts how often a position was asked for, and on how many are being given
PHONE = """(() => { const own = self.phone = { asked: 0, on: new Map(), last: null, spoken: [], buzzed: 0 };
  const give = (ok, no) => { own.asked++; const n = own.asked; own.on.set(n, { ok, no }); return n; };
  Object.defineProperty(navigator, 'geolocation', { value: { watchPosition: give, clearWatch: n => own.on.delete(n), getCurrentPosition: give } });
  Object.defineProperty(navigator, 'vibrate', { value: () => { own.buzzed++; return true; }, configurable: true });
  const media = self.matchMedia.bind(self); self.matchMedia = q => (q.includes('any-pointer') ? { matches: true } : media(q)); // a screen that is touched
  own.at = (lat, lon, accuracy) => { for (const { ok } of [...own.on.values()]) ok({ coords: { latitude: lat, longitude: lon, accuracy }, timestamp: Date.now() }); };
  own.fail = code => { for (const { no } of [...own.on.values()]) no({ code }); };
})()"""
# what the guide says now, as it is seen, and say as it is heard
NEXT = "() => ['title', 'what', 'there', 'here', 'left', 'say'].reduce((o, k) => ({ ...o, [k]: document.getElementById('fo-' + k)?.checkVisibility() || k === 'say' ? document.getElementById('fo-' + k)?.textContent : '' }), {})"

def scale(lat): return 111320 * math.cos(math.radians(lat)), 110950

def steps(line, every=5, start=0, stop=None):
    """Points along a line of [lon, lat], every so many metres."""
    kx, ky = scale(line[0][1]); out, gone, due = [], 0, start
    for a, b in zip(line, line[1:]):
        m = math.hypot((b[0] - a[0]) * kx, (b[1] - a[1]) * ky)
        while m and due <= gone + m and (stop is None or due <= stop): t = (due - gone) / m; out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))); due += every
        gone += m
    return out

def beside(c, east, north):
    kx, ky = scale(c[1]); return c[0] + east / kx, c[1] + north / ky

def walk(page, points, wrong=8, noise=0, seed=1):
    """Walks these points and gives what the page said at each. noise: how far off a position may be, in metres. It drifts, as on a real phone, and does not jump."""
    r = random.Random(seed); east = north = 0; said = []
    for c in points:
        if noise: east, north = (max(-noise, min(noise, .8 * v + r.gauss(0, noise / 2.5))) for v in (east, north))
        lon, lat = beside(c, east, north); page.evaluate('([a, b, w]) => phone.at(a, b, w)', [lat, lon, wrong]); said.append(page.evaluate(NEXT))
    return said
