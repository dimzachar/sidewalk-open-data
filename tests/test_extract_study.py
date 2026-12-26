"""The study reader, on drawings made here: no municipality's file is needed, and the right answer is known."""
import json, subprocess, sys
from pathlib import Path
import numpy as np, pymupdf, pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import extract_study as study

ORIGIN = np.array([660000., 3895000.])           # Greek Grid, near Agios Nikolaos
CLASSES = {'<5.5': (.2, .8, .2), '5.5-7.5': (.1, .2, .9), '>7.5': (1, 0, 0)}
LABELS = ['< 5,5', '5,5 - 7,5', '> 7,5']

@pytest.fixture(scope='module')
def town():
    """An irregular street grid of about 1.3 km, as lines in metres. Every third street has the same class."""
    rng = np.random.default_rng(4)
    xs, ys = np.cumsum(rng.uniform(50, 160, 13)), np.cumsum(rng.uniform(50, 130, 13))
    bend = lambda p: p + 12 * np.sin(p[:, ::-1] / 170)
    lines = [bend(np.column_stack([np.full(40, x), np.linspace(0, ys[-1], 40)])) for x in xs] + [bend(np.column_stack([np.linspace(0, xs[-1], 40), np.full(40, y)])) for y in ys]
    return [(list(CLASSES)[i % 3], l + ORIGIN) for i, l in enumerate(lines)]

def write_streets(path, lines):
    f = [dict(type='Feature', properties=dict(highway='residential'), geometry=dict(type='LineString', coordinates=np.column_stack(study.inv.transform(*l.T)).tolist())) for _, l in lines]
    path.write_text(json.dumps(dict(type='FeatureCollection', features=f)))

def draw(path, lines, heading='Πλάτος οδοστρώματος (m)', labels=LABELS, scale='ΚΛΙΜΑΚΑ 1:5.000', filled=False, samples=True):
    doc = pymupdf.open(); page = doc.new_page(width=1190, height=842)
    font = pymupdf.Font('cjk')
    def text(x, y, t):
        w = pymupdf.TextWriter(page.rect); w.append((x, y), t, font=font, fontsize=10); w.write_text(page)
    k = 1 / (5000 * study.POINT)
    paper = lambda p: [pymupdf.Point(60 + (x - ORIGIN[0]) * k, 780 - (y - ORIGIN[1]) * k) for x, y in p]
    thick = {c: 2. + i for i, c in enumerate(CLASSES)}
    colour = dict(CLASSES)
    if filled: colour['>7.5'] = colour['5.5-7.5']        # thickness alone tells these two apart
    def strip(pts, c, t):
        s = page.new_shape()
        for a, b in zip(pts, pts[1:]):
            n = pymupdf.Point(-(b - a).y, (b - a).x) / abs(b - a) * (t / 2)
            for q in ((a + n, a - n, b + n), (a - n, b + n, b - n)):
                for i in range(3): s.draw_line(q[i], q[(i + 1) % 3])
        s.finish(color=None, fill=colour[c], width=0, closePath=False); s.commit()
    for c, l in lines:
        if filled: strip(paper(l), c, thick[c])
        else: page.draw_polyline(paper(l), color=colour[c], width=1.8)
    if heading: text(950, 60, heading)
    text(950, 400, scale)
    for i, (c, t) in enumerate(zip(CLASSES, labels)):
        y = 90 + 26 * i
        text(1000, y, t)
        a, b = pymupdf.Point(950, y - 4), pymupdf.Point(985, y - 4)
        if samples and filled: strip([a, b], c, 2 * thick[c])   # samples twice as thick as the map
        elif samples: page.draw_line(a, b, color=colour[c], width=1.8)
    doc.save(path)

def run(tmp_path, *extra):
    r = subprocess.run([sys.executable, ROOT / 'scripts/extract_study.py', 'extract', tmp_path / 's.pdf', tmp_path / 'streets.geojson', tmp_path / 'out.geojson', *extra], capture_output=True, text=True)
    return r, json.loads((tmp_path / 'out.geojson').read_text())['features']

def check(features, town):
    """Every line lies on a street of its own class."""
    trees = {c: study.cKDTree(study.dense([l for k, l in town if k == c], 1)) for c in CLASSES}
    assert {f['properties']['width_class_m'] for f in features} == set(CLASSES)
    for f in features:
        p = np.column_stack(study.fwd.transform(*np.array(f['geometry']['coordinates']).T))
        assert trees[f['properties']['width_class_m']].query(p)[0].max() < 3

def test_stroked_lines_are_placed_with_their_class(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town); draw(tmp_path / 's.pdf', town)
    r, out = run(tmp_path, '--name', '1=somewhere')
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(out) == len(town) and {f['properties']['settlement'] for f in out} == {'somewhere'}
    check(out, town)
    assert {f['properties']['width_class_m']: (f['properties']['width_min_m'], f['properties']['width_max_m']) for f in out} == {'<5.5': (0, 5.5), '5.5-7.5': (5.5, 7.5), '>7.5': (7.5, None)}

def test_cad_strips_with_shared_colours_and_a_wrong_printed_scale(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town)
    draw(tmp_path / 's.pdf', town, heading=None, labels=[f'Πλάτος οδοστρώματος {t} μ.' for t in LABELS], scale='ΚΛΙΜΑΚΑ 1:20.000', filled=True)
    r, out = run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    check(out, town)

def test_a_drawing_of_another_place_is_refused(tmp_path, town):
    rng = np.random.default_rng(9)
    walk = lambda: np.cumsum(np.r_[[rng.uniform(0, 1200, 2)], rng.normal(0, 60, (25, 2))], axis=0) + ORIGIN
    write_streets(tmp_path / 'streets.geojson', [(None, walk()) for _ in range(30)]); draw(tmp_path / 's.pdf', town)
    r, out = run(tmp_path)
    assert r.returncode == 1 and not out and 'REFUSED' in r.stdout

def test_legend_without_samples_gives_nothing(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town); draw(tmp_path / 's.pdf', town, samples=False)
    r, out = run(tmp_path)
    assert r.returncode == 1 and not out

def test_settings_describe_an_unreadable_legend(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town); draw(tmp_path / 's.pdf', town, heading=None)
    hexes = ['#' + ''.join(f'{round(v * 255):02x}' for v in c) for c in CLASSES.values()]
    (tmp_path / 'set.json').write_text(json.dumps({'1': dict(kind='carriageway', scale=5000, area=[0, 0, 940, 842], legend=dict(zip(hexes, LABELS)))}))
    r, out = run(tmp_path, '--settings', str(tmp_path / 'set.json'))
    assert r.returncode == 0, r.stdout + r.stderr
    check(out, town)

def as_picture(tmp_path, dpi, print_over=False):
    """Turn the drawing into a JPEG on a page. Returns the settings that describe its legend."""
    page = pymupdf.open(tmp_path / 's.pdf')[0]
    if print_over: page.draw_line((40, 500), (900, 520), color=(0, 0, 0), width=2, dashes='[12 6] 0')
    pix = page.get_pixmap(dpi=dpi)
    doc = pymupdf.open(); doc.new_page(width=600, height=600).insert_image(pymupdf.Rect(50, 50, 550, 50 + 500 * pix.height / pix.width), stream=pix.tobytes('jpeg', jpg_quality=85))
    doc.save(tmp_path / 'p.pdf'); (tmp_path / 'p.pdf').replace(tmp_path / 's.pdf')
    k = dpi / 72
    return dict(kind='carriageway', samples={t: [967 * k, (86 + 26 * i) * k] for i, t in enumerate(LABELS)}, skip=[[940 * k, 0, 1190 * k, 842 * k]])

def test_a_picture_is_traced_with_the_right_classes(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town); draw(tmp_path / 's.pdf', town)
    (tmp_path / 'set.json').write_text(json.dumps({'1': as_picture(tmp_path, 130, print_over=True)}))
    r, out = run(tmp_path, '--settings', str(tmp_path / 'set.json'))
    assert r.returncode == 0, r.stdout + r.stderr
    assert {f['properties']['drawing'] for f in out} == {'picture'} and 'INCOMPLETE' in r.stdout
    metres = lambda f: np.column_stack(study.fwd.transform(*np.array(f['geometry']['coordinates']).T))
    for c in CLASSES:
        true = study.dense([l for k, l in town if k == c], 2)
        got = study.dense([metres(f) for f in out if f['properties']['width_class_m'] == c], 2)
        assert np.mean(study.cKDTree(true).query(got)[0] < 6) > .97      # what is read is right
        assert np.mean(study.cKDTree(got).query(true)[0] < 6) > .93      # and little is missed

def test_pictures_that_cannot_be_read_are_refused(tmp_path, town):
    write_streets(tmp_path / 'streets.geojson', town); draw(tmp_path / 's.pdf', town)
    setting = as_picture(tmp_path, 130)
    (tmp_path / 'set.json').write_text(json.dumps({'1': dict(setting, kind='sidewalk')}))
    r = subprocess.run([sys.executable, ROOT / 'scripts/extract_study.py', 'scan', tmp_path / 's.pdf', '--settings', tmp_path / 'set.json'], capture_output=True, text=True)
    assert r.returncode and 'sidewalks cannot be read' in r.stderr
    assert study.trace_picture.tints([(255, 191, 127), (255, 127, 0), (0, 0, 255)]) == [(0, 1)]

@pytest.mark.parametrize('label, kind, expected', [
    ('< 5,5 ', 'carriageway', ('<5.5', 0, 5.5)), ('7,5 - 11,0', 'carriageway', ('7.5-11', 7.5, 11)), ('> 11,0', 'carriageway', ('>11', 11, None)),
    ('2.1 - 3.0', 'sidewalk', ('2.1-3.0', 2.1, 3)), ('5,5 – 7,5 μ.', 'carriageway', ('5.5-7.5', 5.5, 7.5)), ('Απουσία πεζοδρομίου', 'sidewalk', ('none', 0, 0)),
    ('Πεζόδρομος', 'sidewalk', ('pedestrian street', None, None)),
    ('ΠΕΖΟΔΡΟΜΗΜΕΝΟ ΤΜΗΜΑ', 'sidewalk', ('pedestrian street', None, None)), ('Πλάτος οδοστρώματος 3 - 4 μ.', 'carriageway', ('3-4', 3, 4)),
    ('> 1,5μ. ΕΩΣ 2,1μ.', 'sidewalk', ('1.5-2.1', 1.5, 2.1)), ('> 2,1μ. ΕΩΣ 3μ.', 'sidewalk', ('2.1-3.0', 2.1, 3)), ('EΩΣ 1,5 m', 'sidewalk', ('<1.5', 0, 1.5)),
    ('από 5,5 μ. έως 7,5 μ.', 'carriageway', ('5.5-7.5', 5.5, 7.5)), ('none', 'sidewalk', ('none', 0, 0)), ('> 3 μηχανές', 'sidewalk', None),
    ('Οικιστικό αποτύπωμα', 'carriageway', None), ('2019 - 2020', 'carriageway', None), ('7,5 - 5,5', 'carriageway', None), ('ΑΠΡΙΛΙΟΣ 2020', 'sidewalk', None)])
def test_legend_entries(label, kind, expected):
    assert study.read_class(label, kind) == expected

def test_what_a_heading_measures():
    assert [study.kind_of(t) for t in ('Πλάτος οδοστρώματος (m)', 'ΠΛΑΤΟΣ ΠΕΖΟΔΡΟΜΙΟΥ', 'Πλάτος οδών', 'Πεζόδρομοι')] == ['carriageway', 'sidewalk', 'street', None]
