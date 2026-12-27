"""The icon in the browser tab. Browsers ask for /favicon.ico on every page by themselves, so no page has to name it."""
import io, urllib.request
from PIL import Image

def test_the_tab_icon_is_there_in_each_size_and_shows_a_road_between_two_sidewalks(site):
    answer = urllib.request.urlopen(f'{site.url}favicon.ico'); body = answer.read()
    assert answer.headers['Content-Type'].startswith('image/') and len(body) < 5000
    icon = Image.open(io.BytesIO(body)); assert icon.format == 'ICO' and icon.info['sizes'] == {(16, 16), (32, 32), (48, 48)}
    for n in (16, 32, 48):
        row = icon.ico.getimage((n, n)).convert('RGB'); thin, road, wide = (row.getpixel((int(n * x), n // 5)) for x in (.14, .4, .85))
        assert thin[0] > 150 and max(road) < 90 and wide[2] > 120, n
