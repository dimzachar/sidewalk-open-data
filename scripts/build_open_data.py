"""Write the open dataset for all towns: <out_dir>/data/v1/, and the page that describes it, <out_dir>/data.html.
Usage : python scripts/build_open_data.py <data_dir> <page_dir> <out_dir>     (scripts/build_site.py runs it too)

It reads the towns from data/towns/, so a new town comes along by itself. It stops, and says what is missing, when
- the town's file in data/towns/ has no "open_data" (what it covers, terms, credit, sources), or
- one of its columns in metres is neither in WIDTHS nor in LEFT_OUT below, or
- it has marks beside the widths, such as what is in a wheelchair's way (MARKS below), and its "open_data" gives neither their source, under "marks", nor why they stay out, under "marks_left_out", or
- its file of ramps and crossings has a kind of thing whose source is not under "features" of its "open_data".
The addresses and columns under data/v1/ are a promise to other people's programs. Add to them; never rename, remove or reuse one.
"""
import csv, datetime, html, io, json, math, os, re, shutil, sys, unicodedata, zipfile
import again, build_narrowest, page_folds, spreadsheet, town_files
from address import SITE
from figures import figure, put

VERSION, ZOOM = 'v1', 16
WIDEST, PACK = 11, 400_000                    # the largest square that one file of pack_squares() holds, and its bytes: about as many as the fullest single square has
LARGEST = 25 * 1024 * 1024                    # what Cloudflare takes for one file
SIDES = ('left', 'right')
STRETCH = ['town', 'id', 'street_name', 'road_class', 'on_foot', 'length_m', 'left_faces', 'right_faces', 'sidewalk_left', 'sidewalk_right', 'road', 'planned']
WIDTH = ['part', 'side', 'state', 'kind', 'figure', 'min_m', 'max_m', 'as_published', 'date', 'confidence', 'source']
RULES = ('unknown', 'planned', 'compare', 'passage', 'marks', 'share')      # what to know before quoting a figure
LIES = ['lies_in', 'lies_in_el']      # the municipality that a stretch really lies in, only where it is not the town's own (data/streets_next_town.json)
REBUILT = ['rebuilt_by', 'rebuilt_part', 'rebuilt_source']      # only where the sidewalks were rebuilt after the widths were recorded (data/rebuilt/)
STRETCH_TABLE = STRETCH + ['lat', 'lon', *LIES, *REBUILT]
MARK_TABLE = ['town', 'stretch_id', 'street_name', 'length_m', 'side', 'side_faces', 'subject', 'finding', 'extent', 'from_m', 'to_m', 'date', 'source', 'lat', 'lon', 'vehicles', 'count_id', 'lies_in']
FINDING_TABLE = ['town', 'statement', 'statement_el', 'counts', 'counts_el', 'plan', 'plan_el', 'page', 'published', 'published_from', 'url']
PLAN_TABLE = ['town', 'plan_state', 'known', 'known_el', 'source_kind', 'source_read', 'url', 'seen']      # the accessibility plan of each town's municipality
PLAN_UNKNOWN = {'nothing_found': 'open.plan.nothing_found', 'unconfirmed': 'open.plan.unconfirmed'}      # the words where no source could be read
PLAN_SOURCE = {'municipality': 'source.municipality', 'news_report': 'source.news_report', 'municipalities_union': 'source.municipalities_union', 'other': 'source.other'}
FEATURE_TABLE = ['town', 'feature_id', 'feature', 'streets', 'stretch_ids', 'setting', 'ramps', 'markings', 'condition', 'turning_space', 'rating', 'kerb', 'step_count', 'handrail', 'step_ramp', 'name', 'date', 'source', 'source_id', 'lat', 'lon']
WIDTH_TABLE = ['town', 'stretch_id', 'street_name', 'length_m', 'part', 'side', 'side_faces', *WIDTH[2:], 'note', 'note_el', 'lat', 'lon', 'lies_in']

# column, or first and last column of a range, with {} for left and right: part, state, kind, and the town's source for it
WIDTHS = {
    ('survey_road_class_m',): ('road', 'existing', 'surveyed', 'survey'),
    ('survey_road_width_m',): ('road', 'existing', 'surveyed', 'survey'),
    ('survey_road_width_min_m', 'survey_road_width_max_m'): ('road', 'existing', 'surveyed', 'survey'),
    ('survey_sidewalk_{}_class_m',): ('sidewalk', 'existing', 'surveyed', 'survey'),
    ('survey_sidewalk_{}_min_m', 'survey_sidewalk_{}_max_m'): ('sidewalk', 'existing', 'surveyed', 'survey'),
    ('visit_sidewalk_{}_min_m', 'visit_sidewalk_{}_max_m'): ('sidewalk', 'existing', 'surveyed', 'visits'),
    ('survey_sidewalk_narrower_m',): ('sidewalk', 'existing', 'surveyed', 'survey'),
    ('survey_sidewalk_wider_m',): ('sidewalk', 'existing', 'surveyed', 'survey'),
    ('survey_at_obstacles_{}_m',): ('sidewalk_at_obstacles', 'existing', 'surveyed', 'survey'),
    ('existing_road_width_min_m', 'existing_road_width_max_m'): ('road', 'existing', 'study', 'existing_source'),
    ('existing_sidewalk_{}_min_m', 'existing_sidewalk_{}_max_m'): ('sidewalk', 'existing', 'study', 'existing_source'),
    ('existing_plan_line_width_min_m', 'existing_plan_line_width_max_m'): ('street', 'existing', 'study', 'existing_source'),
    ('outline_road_width_m',): ('road', 'existing', 'outline', 'outline'),
    ('outline_sidewalk_{}_width_m',): ('sidewalk', 'existing', 'outline', 'outline'),
    ('basemap_road_width_m',): ('road', 'existing', 'outline', 'outline'),
    ('basemap_sidewalk_{}_m',): ('sidewalk', 'existing', 'outline', 'outline'),
    ('thesis_2009_road_width_m',): ('road', 'existing', 'study', 'thesis'),
    ('osm_width_m',): ('road', 'existing', 'openstreetmap', 'openstreetmap'),
    ('estimated_frontage_gap_median_m',): ('between_buildings', 'existing', 'estimated', 'buildings'),
    ('property_line_street_width_m',): ('street', 'existing', 'property_lines', 'property_lines'),
    ('city_plan_street_width_m',): ('street', 'planned', 'city_plan', 'city_plan'),
    ('planned_road_width_min_m', 'planned_road_width_max_m'): ('road', 'planned', 'proposal', 'planned_source'),
    ('planned_sidewalk_{}_min_m', 'planned_sidewalk_{}_max_m'): ('sidewalk', 'planned', 'proposal', 'planned_source'),
    ('planned_plan_line_width_min_m', 'planned_plan_line_width_max_m'): ('street', 'planned', 'proposal', 'planned_source'),
}
LEFT_OUT = {
    'length_m': 'not a width',
    'clear_passage_m': 'always empty: no source measures it',
    'near_school_m': 'not a width', 'near_health_m': 'not a width', 'near_bus_stop_m': 'not a width',
    'today_street_width_min_m': 'a sum of widths that are here', 'today_street_width_max_m': 'a sum of widths that are here',
    'plan_gap_min_m': 'a difference of widths that are here', 'plan_gap_max_m': 'a difference of widths that are here',
    'estimated_frontage_gap_narrowest_m': 'the same estimate at one point',
    'outline_sidewalk_left_widest_m': 'one point, which would hide narrow stretches', 'outline_sidewalk_right_widest_m': 'one point, which would hide narrow stretches',
    'visit_at_obstacles_left_m': 'the narrowest point of a whole part of a street, often outside the stretch', 'visit_at_obstacles_right_m': 'the narrowest point of a whole part of a street, often outside the stretch',
}
COLUMNS = {c.format(s) for cs in WIDTHS for c in cs for s in SIDES} | set(LEFT_OUT)
EACH = [([c.format(side) for c in columns], side, *x) for columns, x in WIDTHS.items() for side in (SIDES if '{}' in columns[0] else (None,))]      # the same, one for each side


# what a source marks on each sidewalk beside its width: the subject, and its column. {} is left or right
MARKS = {'survey_obstacles_{}': 'in_the_way', 'survey_marks_{}': 'in_the_way', 'survey_guide_path_{}': 'guide_path', 'survey_sidewalk_{}_condition': 'condition',
         'survey_sidewalk_{}_guide_path': 'guide_path', 'survey_sidewalk_{}_ramps': 'ramps',      # said of a whole sidewalk between two cross streets
         'survey_sidewalk_{}_obstacles': 'in_the_way', 'survey_sidewalk_{}_quality': 'condition',
         'survey_trees_{}': 'trees', 'survey_illegal_parking_{}': 'illegal_parking',
         'survey_parked_on_sidewalk_{}': 'parked_on_sidewalk'}      # a count of the whole side of a block, which survey_parked_block_{} names, so it stands on every stretch along it
# what the map shows of a town and this dataset leaves out, because the yes for it, or its terms, cover the map only: the text that says what it is. The index and each town on /data name it,
# so that nobody takes what is not here for something that nobody recorded
ONLY_MAP = {'condition': 'only_map.condition', 'in_the_way': 'only_map.in_the_way', 'guide_path': 'only_map.guide_path', 'trees': 'only_map.trees', 'illegal_parking': 'only_map.illegal_parking',      # of "marks_left_out"
            'beside': 'only_map.beside', 'visits': 'only_map.visits', 'own_check': 'only_map.own_check', 'proposed_works': 'only_map.proposed_works'}
def only_map(data, town, kept, F):
    has = lambda start: any(k.startswith(start) and v not in (None, '') for x in F for k, v in x['properties'].items()); there = lambda *folders: any(os.path.exists(f'{data}/{f}/{town}.json') for f in folders)
    also = {'beside': has('survey_beside_'), 'visits': has('visit_state_'), 'own_check': there('checks'), 'proposed_works': there('proposed', 'works')}
    return [k for k in ONLY_MAP if k in kept or also.get(k)]
MARK_COLUMNS = {c.format(side): subject for c, subject in MARKS.items() for side in (*SIDES, 'narrower', 'wider')}
# the words of the towns' columns, as the dataset says them. Like the names of the columns, they stay for good
FINDINGS = {
    'in_the_way': {'none': 'none', 'poles': 'poles', 'damage': 'broken_paving', 'trees': 'tree_rows', 'levels': 'level_differences', 'buildings': 'jutting_buildings', 'private': 'private_objects',
                   'utility_boxes': 'utility_boxes', 'stalls': 'shop_stands', 'stops': 'transport_stops', 'kiosks': 'kiosks', 'tables': 'cafe_tables', 'benches': 'benches',
                   'obstacle': 'obstacle', 'steps': 'steps', 'raised': 'raised_edge', 'kiosk': 'kiosks', 'furniture': 'street_furniture',
                   'problem': 'problem_sidewalk', 'rough': 'hard_to_walk', 'bad': 'bad_condition', 'taken': 'occupied', 'broken_off': 'interrupted', 'missing': 'no_sidewalk', 'under_1.5': 'obstacles_leave_under_1_5_m', 'over_7': 'over_7_per_100m', 'up_to_4': 'up_to_4_per_100m', '0': 'none_counted_per_100m', 'few': 'few_or_no_obstacles', 'some': 'obstacles_with_good_slabs', 'many': 'many_obstacles_and_broken_slabs'},
    'guide_path': {v: v for v in ('whole', 'part', 'present', 'none')},
    'ramps': {v: v for v in ('none', 'not_to_standard', 'present', 'to_standard')},
    'condition': {**{v: v for v in ('poor', 'fair', 'good', 'works', 'worn')}, 'good_obstacles': 'good_with_obstacles', 'paving_poor': 'paving_poor', 'paving_fair': 'paving_fair', 'paving_good': 'paving_good', 'both_excellent': 'excellent_by_damage_and_obstacles', 'both_high': 'high_by_damage_and_obstacles', 'both_medium': 'medium_by_damage_and_obstacles', 'both_low': 'low_by_damage_and_obstacles', 'both_very_low': 'very_low_by_damage_and_obstacles', 'both_not_good': 'poor_by_damage_and_obstacles', 'both_good': 'good_by_damage_and_obstacles', 'high': 'good_quality', 'medium': 'medium_quality', 'low': 'low_quality', 'very_low': 'very_low_quality', 'poor_quality': 'poor_quality'},
}
NOTHING = {'none', 'few_or_no_obstacles', 'none_counted_per_100m'}      # words that name nothing in the way, so the side does not count as one where something was found

# ramps, crossings and what else has a place of its own: the column of the town's file, by the name that the dataset gives it, and the words that differ. A word without a text stops the build
FEATURES = {'setting': 'place', 'ramps': 'ramps', 'markings': 'markings', 'condition': 'condition', 'turning_space': 'turning_space', 'rating': 'rating', 'kerb': 'kerb',
            'step_count': 'step_count', 'handrail': 'handrail', 'step_ramp': 'ramp', 'name': 'name', 'date': 'date', 'source_id': 'source_id'}
FEATURE_WORDS = {('setting', 'pedestrian_street'): 'level_or_pedestrian_street', ('markings', 'unmarked'): 'none'}
WORDED = ('setting', 'ramps', 'markings', 'condition', 'rating', 'kerb')

def ends(c):
    """A printed class as its two ends. An open end is None, never 0."""
    if c == 'none': return 0, 0
    if c[0] in '<≤': return None, float(c[1:])
    if c[0] in '>≥': return float(c[1:]), None
    a, b = c.split('-')
    return float(a), float(b)

def recorded_on(p, column, kind):
    if column.startswith('survey_road') and p.get('survey_road_date'): return p['survey_road_date']      # a town whose roads come from an older study
    if column.startswith('survey_'): return p.get('survey_date')
    if column.startswith('visit_'): return p.get('visit_date')
    if column.startswith('thesis_2009'): return '2009-10'
    return {'study': p.get('existing_date'), 'proposal': p.get('planned_date'), 'openstreetmap': p.get('osm_last_edit')}.get(kind)

def trust(p, column, kind):
    if kind in ('openstreetmap', 'estimated') or column.startswith('thesis'): return 'low'
    if column == 'outline_road_width_m': return 'medium' if p['outline_check'] in ('agrees', 'not surveyed') else 'low'
    if column.startswith('survey_road') and p.get('confidence') == 'low': return 'low'
    return 'medium'

def note(p, part, kind, side, greek):
    if kind in ('study', 'proposal'):
        text = p.get('existing_note' if kind == 'study' else 'planned_note')
        return (text, greek[text]) if text else None
    if part == 'sidewalk' and not side: return 'The source does not say which side of the street this sidewalk is on.', 'Η πηγή δεν λέει σε ποια πλευρά του δρόμου είναι αυτό το πεζοδρόμιο.'
    block = side and part.startswith('sidewalk') and p.get(f'survey_block_{side}')
    return block and (f"Block: {block}. PDF page {p[f'survey_page_{side}']}.", f"Τετράγωνο: {block}. Σελίδα {p[f'survey_page_{side}']} του PDF.")

def widths(p, sources, public, greek):
    out, there = [], {k for k, v in p.items() if v is not None and v != ''}
    for names, side, part, state, kind, slot in EACH:
        if there.isdisjoint(names): continue
        values = [p.get(c) for c in names]
        printed = values[0] if isinstance(values[0], str) else None
        low, high = ends(printed) if printed else (values[0], values[-1])
        missing = part == 'sidewalk' and low == high == 0
        w = dict(part=part, side=side, state=state, kind=kind, figure='none' if missing else 'class' if printed else 'single' if low == high else 'span',
                 min_m=low, max_m=high, as_published=printed, date=recorded_on(p, names[0], kind), confidence=trust(p, names[0], kind),
                 source=public[p[slot]] if slot.endswith('_source') else sources['survey_road'] if names[0].startswith('survey_road') and 'survey_road' in sources else sources[slot])
        n = note(p, part, kind, side, greek)
        if n: w['note'], w['note_el'] = n
        out.append(w)
    return out

def marks(p, subjects):
    """What is marked on each side: {side: {"in_the_way": kinds, "places": [[kind, metre]] or [[kind, from, to]], "guide_path": word, "condition": word, "ramps": word, "parked_on_sidewalk": {"vehicles": number, "count_id": the same for every stretch that shares the count}}}. A side or subject about which the source says nothing is left out. Where the source does not say which sidewalk is on which side, the sides are "narrower" and "wider"."""
    out = {}
    for side in (*SIDES, 'narrower', 'wider'):
        on = {}
        for column, subject in MARKS.items():
            v = p.get(column.format(side))
            if not v or subject not in subjects: continue
            if subject == 'parked_on_sidewalk': on[subject] = {'vehicles': v, 'count_id': f"{p['id'].split('-')[0]}-parked-{p[f'survey_parked_block_{side}']}"}; continue
            word = FINDINGS[subject]
            if subject != 'in_the_way': on[subject] = word[v]; continue
            on[subject] = [word[k.split(':')[0]] for k in v.split(';')]
            if ':' in v: on['places'] = [[word[kind], *map(int, at.split('-'))] for kind, all_at in (k.split(':') for k in v.split(';')) for at in all_at.split('|')]
        if on: out[side] = on
    return out

def mark_rows(s, about):
    """The marks of a stretch as rows of marks.csv. about: {subject: its entry in the index}."""
    own = {'town': s['town'], 'stretch_id': s['id'], 'street_name': s['street_name'], 'length_m': s['length_m'], 'lies_in': s.get('lies_in')}; half = dict(zip(('lat', 'lon'), middle(s['line'])))
    for side, on in s.get('marks', {}).items():
        row = lambda subject, finding, extent='side', **more: {**own, 'side': side, 'side_faces': s.get(f'{side}_faces'), 'subject': subject, 'finding': finding, 'extent': extent, 'date': about[subject]['date'], 'source': about[subject]['source'], **half, **more}
        for kind, a, *b in on.get('places', ()):
            b = b[0] if b else a; yield row('in_the_way', kind, 'place' if a == b else 'length', from_m=a, to_m=b, **dict(zip(('lat', 'lon'), middle(s['line'], (a + b) / 2 / s['length_m']))))
        if 'places' not in on: yield from (row('in_the_way', kind) for kind in on.get('in_the_way', ()))
        for subject in ('guide_path', 'condition', 'ramps'):
            if subject in on: yield row(subject, on[subject])
        if 'parked_on_sidewalk' in on: yield row('parked_on_sidewalk', 'vehicles', **on['parked_on_sidewalk'])

def marked(town, S, F, sources):
    """For the index: what is marked in a town, on how many stretches and sides, on how many of these sides something was found, when, and by which source."""
    out = []
    for subject, source in sources.items():
        with_it = [s for s in S if any(subject in on for on in s.get('marks', {}).values())]; ids = {s['id'] for s in with_it}
        dates = {x['properties'].get('survey_date') for x in F if x['properties']['id'] in ids}
        if len(dates) != 1: sys.exit(f'{town} has marks of {len(dates)} dates for {subject}. The open dataset gives one for a town.')
        rows = [r for s in with_it for r in mark_rows(s, {k: {'date': None, 'source': None} for k in sources}) if r['subject'] == subject]
        out.append({'subject': subject, 'extents': sorted({r['extent'] for r in rows}), 'stretches': len(ids), 'sides': len({(r['stretch_id'], r['side']) for r in rows}), 'found_on_sides': len({(r['stretch_id'], r['side']) for r in rows if r['finding'] not in NOTHING}), 'date': dates.pop(), 'source': source})
        once = {r['count_id']: r['vehicles'] for r in rows if 'count_id' in r}
        if once: out[-1] |= {'vehicles': sum(once.values()), 'counts': len(once)}
    return out

def stretch(town, x, sources, public, greek, subjects=()):
    p = x['properties']
    found = widths(p, sources, public, greek)
    on_foot = 'steps' if p.get('survey_steps') or p.get('road_class') == 'steps' else 'pedestrian street' if p.get('survey_pedestrian_street') or p.get('road_class') == 'pedestrian' else None
    def known(part, side=None):
        """What is known today. A volunteer's tag or an estimate is not enough."""
        w = [w for w in found if (w['part'], w['side'], w['state']) == (part, side, 'existing') and w['kind'] not in ('openstreetmap', 'estimated')]
        if any(v['figure'] != 'none' for v in w): return 'known'
        return 'none' if w else 'not applicable' if on_foot and part == 'sidewalk' else 'unknown'
    beside = marks(p, subjects)
    return dict(town=town, id=p['id'], street_name=p.get('street_name'), road_class=p.get('road_class'), on_foot=on_foot, length_m=p['length_m'],
                left_faces=p['left_side_is'], right_faces=p['right_side_is'], sidewalk_left=known('sidewalk', 'left'), sidewalk_right=known('sidewalk', 'right'),
                road=known('road'), planned='known' if any(w['state'] == 'planned' for w in found) else 'unknown', line=x['geometry']['coordinates'], widths=found, **({'marks': beside} if beside else {}))

def tiles(line, zoom=ZOOM):
    """Every map square that the line touches, as (x, y)."""
    n = 2 ** zoom
    at = [((lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n) for lon, lat in line]
    found = {(int(x), int(y)) for x, y in at}
    for a, b in zip(at, at[1:]):
        cuts = {0, 1}
        for i in (0, 1):
            low, high = sorted((a[i], b[i]))
            cuts |= {(k - a[i]) / (b[i] - a[i]) for k in range(math.ceil(low), math.floor(high) + 1) if high > low}
        cuts = sorted(cuts)
        found |= {tuple(int(a[i] + (b[i] - a[i]) * (s + t) / 2) for i in (0, 1)) for s, t in zip(cuts, cuts[1:])}
    return found

def middle(line, share=.5):
    """The point halfway along the line, or at another share of its length, near enough for a street."""
    k = math.cos(math.radians(line[0][1]))
    steps = [math.hypot((b[0] - a[0]) * k, b[1] - a[1]) for a, b in zip(line, line[1:])]
    left = sum(steps) * share
    for a, b, s in zip(line, line[1:], steps):
        if s and left <= s: return round(a[1] + (b[1] - a[1]) * left / s, 6), round(a[0] + (b[0] - a[0]) * left / s, 6)
        left -= s
    return line[-1][1], line[-1][0]

def write(columns, rows):
    """A table, ready for a spreadsheet."""
    f = io.StringIO(); w = csv.DictWriter(f, columns, extrasaction='ignore', lineterminator='\r\n'); w.writeheader(); w.writerows(rows)
    return '\ufeff' + f.getvalue()

def things(town, F, S, sources, texts):
    """The ramps, crossings and the like of a town, each with where it is and the lines that the source drew. What the source does not say is left out."""
    names, out = {s['id']: s['street_name'] for s in S}, []
    found = {x['properties']['kind'] for x in F}
    if found != set(sources): sys.exit(f'{town} has {", ".join(sorted(found)) or "none"} in its file of ramps and crossings. Name the source of each kind, and of no other, under "features" of "open_data" in data/towns/{town}.json.')
    for x in F:
        p, g = x['properties'], x['geometry']; lines = {'Point': lambda c: [[c]], 'LineString': lambda c: [c], 'MultiLineString': lambda c: c}[g['type']](g['coordinates'])
        line = max(lines, key=lambda l: math.dist(l[0], l[-1])); lat, lon = middle(line) if len(line) > 1 else (line[0][1], line[0][0])
        said = {k: FEATURE_WORDS.get((k, p.get(c)), p.get(c)) for k, c in FEATURES.items()}
        for k in WORDED:
            if said[k] and f'open.value.{k}.{said[k]}' not in texts: sys.exit(f'{town} has {k} = {said[k]}, which has no text "open.value.{k}.{said[k]}" in site/text/open.json.')
        streets = list(dict.fromkeys(names[i] for i in p['stretches'] if names[i]))
        out.append({'town': town, 'feature_id': p['id'], 'feature': p['kind'], **({'streets': streets} if streets else {}), 'stretch_ids': p['stretches'], **{k: v for k, v in said.items() if v is not None}, 'source': sources[p['kind']], 'lat': lat, 'lon': lon, 'geometry': g})
    return out

feature_rows = lambda X: ({**x, 'streets': '; '.join(x.get('streets', ())), 'stretch_ids': '; '.join(x['stretch_ids'])} for x in X)

def table_rows(stretches):
    """The same stretches as the rows of two tables: (stretches, widths)."""
    places = [{**s, **dict(zip(('lat', 'lon'), middle(s['line'])))} for s in stretches]
    return places, [{**w, **{k: s[k] for k in ('town', 'street_name', 'length_m', 'lat', 'lon')}, 'lies_in': s.get('lies_in'), 'stretch_id': s['id'], 'side_faces': s.get(f"{w['side']}_faces")} for s in places for w in s['widths']]

def tables(stretches):
    """The same as text: (stretches.csv, widths.csv)."""
    return tuple(map(write, (STRETCH_TABLE, WIDTH_TABLE), table_rows(stretches)))

WIDE = {'street_name': 32, 'streets': 32, 'stretch_ids': 20, 'note': 40, 'note_el': 40, 'source': 24, 'turning_space': 15}      # columns of the workbook that need more room than their name

def excel(t, sheets, texts, sources):
    """A town as a workbook for Excel: first what the figures mean and on what terms they may be used, then the tables of its CSV files. sheets: [(name, columns, rows)]."""
    say = lambda key: (texts[f'open.{key}']['el'], texts[f'open.{key}']['en']); both = lambda key, x: (*(v.rstrip(':') for v in say(key)[:1]), x['el'], x['en'])
    known = lambda name, v: texts.get(f'open.value.{name}.{v}'); field = lambda c: say(f'sheet.{c}' if f'open.sheet.{c}' in texts else f'field.{c}')      # some explanations of the CSV files name other files
    about = [(f"{t['name']['el']} · {t['name']['en']}", 'Ελληνικά', 'English'), ('', f'{SITE}/el/data', f'{SITE}/data'), both('town.covers', t['coverage']), both('town.licence', {l: t['licence'] or texts['open.town.no_licence'][l] for l in ('el', 'en')}),
             both('town.commercial', {l: texts[f"open.answer.{t['commercial_use']}"][l] for l in ('el', 'en')}), both('town.terms', {l: t['terms'][l] + (f" {t['terms_url']}" if t['terms_url'] else '') for l in ('el', 'en')}), both('town.credit', t['credit'])]
    about += [(texts['open.rules']['el'] if not i else '', *say(k)) for i, k in enumerate([*(f'rule.{k}' for k in RULES), 'stretches.next'])]
    for name in sorted({r['source'] for _, _, rows in sheets for r in rows if r.get('source')}):
        x = sources[name]; about.append((name, f"{x['title_el']}. {x['method']['el']} {x['url']}", f"{x['title']}. {x['method']['en']} {x['url']}"))
    for sheet, columns, rows in sheets:
        for c in columns:
            about.append((f'{sheet}: {c}', *field(c)))
            group = 'known' if c in ('sidewalk_left', 'sidewalk_right', 'road', 'planned') else c
            for v in sorted({r[c] for r in rows if isinstance(r.get(c), str)}) if any(k.startswith(f'open.value.{group}.') for k in texts) else ():
                if x := texts.get(f'open.sheet.{c}.{v}') or known(group, v): about.append((f'{c} = {v}', x['el'], x['en']))
    wide = lambda columns: [WIDE.get(c, max(9, len(c) + 4)) for c in columns]
    return spreadsheet.workbook([('Διαβάστε πρώτα - Read first', about, (34, 80, 80), True), *((name, [columns, *([r.get(c) for c in columns] for r in rows)], wide(columns), False) for name, columns, rows in sheets)])

compact = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
rows = lambda key, items: f'{{"{key}":[\n' + ',\n'.join(map(compact, items)) + '\n]}'
km = lambda stretches: round(sum(s['length_m'] for s in stretches) / 1000, 1)

def pack_squares(out, squares):
    """<out_dir>/squares/: the map squares, several in one file, because Cloudflare's free plan takes 20,000 files for the whole site.
    The Worker answers /data/v1/tiles/16/<x>/<y>.json from them (worker/open-data.ts), and the site reads them itself with Picture.near(), without starting the Worker.

    squares/<zoom>-<x>-<y>.json   the square at that zoom, as large as fits in PACK: {"tiles": {"<x>/<y>": numbers of its stretches}, "stretches": [...]}, one stretch to a line.
                                  A stretch in several squares is there once
    squares/index.json            the names of these files. Each square at ZOOM lies in exactly one of them
    """
    folder, names = f'{out}/squares', []
    shutil.rmtree(folder, ignore_errors=True); os.makedirs(folder)
    lines = {}
    for S in squares.values():
        for s in S:
            if (s['town'], s['id']) not in lines: lines[s['town'], s['id']] = compact(s)
    def write(zoom, x, y, inside):
        own = {}
        for at in inside:
            for s in squares[at]: own.setdefault((s['town'], s['id']), len(own))
        body = ('{"tiles":' + compact({f'{a}/{b}': [own[s['town'], s['id']] for s in squares[a, b]] for a, b in inside}) + ',"stretches":[\n' + ',\n'.join(lines[k] for k in own) + '\n]}').encode('utf8')
        if len(body) > PACK and zoom < ZOOM: return split(zoom + 1, inside)
        names.append(f'{zoom}-{x}-{y}')
        with open(f'{folder}/{names[-1]}.json', 'wb') as f: f.write(body)
    def split(zoom, inside):
        parts = {}
        for a, b in inside: parts.setdefault((a >> ZOOM - zoom, b >> ZOOM - zoom), []).append((a, b))
        for (x, y), part in parts.items(): write(zoom, x, y, part)
    split(WIDEST, sorted(squares))
    with open(f'{folder}/index.json', 'w', encoding='utf8') as f: f.write(compact(sorted(names)))

def load(data, page):
    """All towns with their stretches, and the sources they use."""
    read = lambda name: again.read(f'{data}/{name}', as_published=True)      # the names of the streets stay as the sources have them
    texts, towns, about, published = town_files.texts(data, page), town_files.towns(data), town_files.open_data(data), town_files.published(data)
    greek = {w['note']: w['note_el'] for w in published['widths'] if w.get('note')}
    public = {s['from']: name for name, s in about['sources'].items() if 'from' in s and not name.endswith('-city-plan')}
    files, out, (beyond, called), rebuilt = {}, {}, town_files.across(data), town_files.rebuilt(data)
    for town, t in towns.items():
        file = t.get('file', 'segments')
        a = about['towns'][town]
        features = files.setdefault(file, None) or read(f'{file}.geojson')['features']
        files[file] = features
        F = [x for x in features if x['properties']['settlement'] == town] if file == 'segments' else features
        new = {k for x in F for k in x['properties'] if k.endswith('_m')} - COLUMNS
        if new: sys.exit(f'{town} has columns that the open dataset does not know: {", ".join(sorted(new))}. Add them to WIDTHS or LEFT_OUT in scripts/build_open_data.py.')
        found = {MARK_COLUMNS[k] for x in F for k, v in x['properties'].items() if k in MARK_COLUMNS and v not in (None, '')}; own, kept = a.get('marks', {}), a.get('marks_left_out', {})
        if found != {*own, *kept} or {*own} & {*kept}: sys.exit(f'{town} has marks on {", ".join(sorted(found)) or "nothing"}. Under "open_data" in data/towns/{town}.json, name the source of each in "marks", or in "marks_left_out" why it stays out, and nothing else.')
        if any(x['properties'].get('clear_passage_m') is not None for x in F): sys.exit(f'{town} has a clear passage. The open dataset says that nobody measures it: change its texts first.')
        try: S = [stretch(town, x, a['sources'], public, greek, own) for x in F]
        except KeyError as e: sys.exit(f'{town} has a width whose source, {e}, is not under "open_data" in data/towns/{town}.json.')
        for s in S:
            kind, n = beyond.get(s['id'], (None, None))
            if kind == 'next_town': s['lies_in'], s['lies_in_el'] = (called[town][n][k] for k in ('en', 'el'))
            if work := rebuilt.get(s['id']): s['rebuilt_by'], s['rebuilt_part'], s['rebuilt_source'] = work['done'], 'not stated' if work['part'] else 'here', work['url']
        within = town_files.inside(data, S)
        drawn = t.get('access', 'access' if file == 'segments' else None)      # Agios Nikolaos and Elounda share access.geojson
        drawn = [drawn] * bool(drawn) + a.get('features_also', [])      # files of ramps and crossings that only the open dataset has
        X = things(town, [x for f in drawn for x in read(f'{f}.geojson')['features'] if x['properties']['settlement'] == town], S, a.get('features', {}), texts)
        out[town] = {**a, 'things': X, 'marked': marked(town, S, F, own), 'only_map': only_map(data, town, kept, F), 'inside': within, 'marked_inside': marked(town, within, F, own), 'name': texts[f'area.{town}'], 'bounds': t['bounds'], 'stretches': S, 'names': read(f"{t['names']}.json") if 'names' in t else None}
    sources = {}
    for name in sorted({w['source'] for t in out.values() for s in t['stretches'] for w in s['widths']} | {m['source'] for t in out.values() for m in t['marked']} | {x['source'] for t in out.values() for x in t['things']}):
        s = dict(about['sources'][name])
        sources[name] = {**{k: v for k, v in published['sources'].get(s.pop('from', None), {}).items()}, **s}
        assert sources[name]['title'] and sources[name]['url'], name
    return texts, out, sources

def counted(X):
    """For the index: how many of each kind a town has, from when, and by which source."""
    out = []
    for feature in sorted({x['feature'] for x in X}):
        own = [x for x in X if x['feature'] == feature]; dates = sorted({x['date'] for x in own if 'date' in x})
        out.append({'feature': feature, 'count': len(own), 'date_from': dates[0] if dates else None, 'date_to': dates[-1] if dates else None, 'source': own[0]['source']})
    return out

def totals(S):
    """For the index: how many stretches these are, how long, and what is known of them."""
    kinds = {}
    for s in S:
        for w in s['widths']: kinds.setdefault((w['part'], w['state'], w['kind']), set()).add(s['id'])
    return {'stretches': len(S), 'length_km': km(S),
            'known_km': {'sidewalk_on_a_side': km(s for s in S if {s['sidewalk_left'], s['sidewalk_right']} & {'known', 'none'}), 'road': km(s for s in S if s['road'] == 'known'), 'planned': km(s for s in S if s['planned'] == 'known')},
            'widths': [{'part': p, 'state': st, 'kind': k, 'stretches': len(ids)} for (p, st, k), ids in sorted(kinds.items())]}

def next_door(t):
    """For the index, only of a town with stretches in the next municipality: the same totals without those, which are the ones that the site gives, and where those stretches lie."""
    if len(t['inside']) == len(t['stretches']): return {}
    out = {}
    for s in t['stretches']:
        if 'lies_in' in s: out.setdefault((s['lies_in'], s['lies_in_el']), []).append(s)
    return {'without_next_municipality': {**totals(t['inside']), **({'marks': t['marked_inside']} if t['marked_inside'] else {})},
            'next_municipality': [{'lies_in': en, 'lies_in_el': el, 'stretches': len(S), 'length_km': round(sum(s['length_m'] for s in S) / 1000, 2)} for (en, el), S in sorted(out.items())]}

def build(data, page, out):
    for step in begin(data, page, out): step()

def begin(data, page, out):
    """Writes the files that other steps of the build read, and gives the steps that are left: the workbooks, the squares and the download. They do not need each other."""
    texts, towns, sources = load(data, page); cited, plans = town_files.cited(data), town_files.plan_states(data)      # what the municipalities' own plans say, and how far their accessibility plans are
    for x in plans.values(): x['known'] = x['known'] or texts[PLAN_UNKNOWN[x['state']]]
    base = f'{out}/data/{VERSION}'
    def save(name, text):
        body = text if isinstance(text, bytes) else text.encode('utf8')
        if len(body) > LARGEST: sys.exit(f'data/{VERSION}/{name} is {len(body) / 1e6:.0f} MB, and Cloudflare takes 25 MiB a file. Split it.')
        os.makedirs(os.path.dirname(f'{base}/{name}'), exist_ok=True)
        with open(f'{base}/{name}', 'wb') as f: f.write(body)
        return body
    squares, listed, near, books = {}, {}, {}, {}
    for town, t in towns.items():
        S, streets = t['stretches'], {}
        save(f'towns/{town}.json', rows('stretches', S))
        places, found = table_rows(S); t['tables'] = write(STRETCH_TABLE, places), write(WIDTH_TABLE, found); sheets = [('widths', WIDTH_TABLE, found), ('stretches', STRETCH_TABLE, places)]
        for name, table in zip(('stretches', 'widths'), t['tables']): save(f'towns/{town}-{name}.csv', table)
        if t['marked']:
            about = {m['subject']: m for m in t['marked']}; t['rows'] = [r for s in S for r in mark_rows(s, about)]
            save(f'towns/{town}-marks.csv', write(MARK_TABLE, t['rows'])); sheets.append(('marks', MARK_TABLE, t['rows']))
        if t['things']:
            listed_things = list(feature_rows(t['things'])); save(f'towns/{town}-features.csv', write(FEATURE_TABLE, listed_things)); sheets.append(('features', FEATURE_TABLE, listed_things))
            save(f'towns/{town}-features.geojson', '{"type":"FeatureCollection","features":[\n' + ',\n'.join(compact({'type': 'Feature', 'properties': {k: v for k, v in x.items() if k != 'geometry'}, 'geometry': x['geometry']}) for x in t['things']) + '\n]}')
            for x in t['things']: near.setdefault(min(tiles([[x['lon'], x['lat']]])), []).append({k: v for k, v in x.items() if k != 'geometry'})
        books[town] = sheets
        for s in S:
            touched = sorted(tiles(s['line']))
            for square in touched: squares.setdefault(square, []).append(s)
            name = s['street_name'] or (t['names'] or {}).get(s['id'])
            if name:
                e = streets.setdefault(name, {'tiles': {}, 'ids': []}); e['ids'].append(s['id'])
                e['tiles'].update(dict.fromkeys(f'{x}/{y}' for x, y in touched))
        save(f'streets/{town}.json', compact({n: {'tiles': list(e['tiles']), 'ids': e['ids']} for n, e in sorted(streets.items())}))
        save(f'narrowest/{town}.json', compact(build_narrowest.rank([s for s in t['inside'] if 'rebuilt_by' not in s], t['names'], middle)))
        listed[town] = {
            'name': t['name'], 'bounds': t['bounds'], 'coverage': t['coverage'], **totals(S), **next_door(t),
            **{k: t[k] for k in ('licence', 'commercial_use', 'changes_allowed', 'terms', 'terms_url', 'credit', 'openstreetmap', 'in_combined_file')},
            'sources': sorted({w['source'] for s in S for w in s['widths']}), **({'marks': t['marked']} if t['marked'] else {}), **({'only_on_the_map': [{'subject': k, **{l: texts['open.' + ONLY_MAP[k]][l] for l in ('en', 'el')}} for k in t['only_map']]} if t['only_map'] else {}), **({'features': counted(t['things'])} if t['things'] else {}), **({'own_finding': cited[town]} if town in cited else {}), 'accessibility_plan': plans[town],
            'files': {'excel': f'towns/{town}.xlsx', 'stretches': f'towns/{town}.json', 'stretches_csv': f'towns/{town}-stretches.csv', 'widths_csv': f'towns/{town}-widths.csv', 'streets': f'streets/{town}.json', 'narrowest': f'narrowest/{town}.json', **({'marks_csv': f'towns/{town}-marks.csv'} if t['marked'] else {}), **({'features': f'towns/{town}-features.geojson', 'features_csv': f'towns/{town}-features.csv'} if t['things'] else {})}}
    for (x, y), X in near.items(): save(f'features/{ZOOM}/{x}/{y}.json', rows('features', X))
    save(f'features/{ZOOM}/index.json', compact({'zoom': ZOOM, 'tiles': [f'{x}/{y}' for x, y in sorted(near)]}))
    save(f'tiles/{ZOOM}/index.json', compact({'zoom': ZOOM, 'tiles': [f'{x}/{y}' for x, y in sorted(squares)]}))

    today = datetime.date.today().isoformat()
    words = {}
    for k in texts:
        if k.startswith('open.value.'): group, word = k[len('open.value.'):].split('.', 1); words.setdefault(group, {})[word] = texts[k]
    save('index.json', json.dumps({
        'version': VERSION, 'built_on': today, 'title': texts['open.title'], 'description': '/data', 'download': 'greece-street-widths.zip',
        'tiles': {'zoom': ZOOM, 'list': f'tiles/{ZOOM}/index.json', 'address': f'tiles/{ZOOM}/{{x}}/{{y}}.json'},
        'features': {'zoom': ZOOM, 'list': f'features/{ZOOM}/index.json', 'address': f'features/{ZOOM}/{{x}}/{{y}}.json'},
        'fields': {'stretch': [*STRETCH, 'line', 'widths', 'marks', *LIES, *REBUILT], 'width': [*WIDTH, 'note', 'note_el'], 'mark': MARK_TABLE, 'feature': FEATURE_TABLE, 'finding': FINDING_TABLE, 'accessibility_plan': PLAN_TABLE, 'meaning': {k[len('open.field.'):]: v for k, v in texts.items() if k.startswith('open.field.')}, 'values': words},
        'towns': listed, 'sources': sources}, ensure_ascii=False, indent=1))
    with open(f'{out}/_headers', 'w') as f: f.write(f'/data/{VERSION}/*\n  Access-Control-Allow-Origin: *\n')

    def workbooks():
        for town, t in towns.items(): save(f'towns/{town}.xlsx', excel(t, books[town], texts, sources))
    def download():
        packed, together = {}, [s for t in towns.values() if t['in_combined_file'] for s in t['stretches']]
        describe = lambda lang: described(texts, listed, sources, lang)
        for lang, name in (('en', 'README.md'), ('el', 'README.el.md')): packed[name] = f"# {texts['open.title'][lang]}\n\n{texts['open.lead'][lang]}\n\n{texts['open.excel'][lang]}\n\n" + markdown(describe(lang))
        packed['stretches.csv'], packed['widths.csv'] = tables(together)
        packed['marks.csv'] = write(MARK_TABLE, (r for t in towns.values() if t['in_combined_file'] for r in t.get('rows', ())))
        packed['features.csv'] = write(FEATURE_TABLE, (r for t in towns.values() if t['in_combined_file'] for r in feature_rows(t['things'])))
        packed['findings.csv'] = write(FINDING_TABLE, ({'town': town, **{k + end: x[k][lang] for k in ('statement', 'counts', 'plan') for lang, end in (('en', ''), ('el', '_el'))}, **{k: x[k] for k in ('page', 'published', 'published_from', 'url')}} for town, x in sorted(cited.items())))
        save('findings.csv', packed['findings.csv'])
        packed['accessibility-plans.csv'] = write(PLAN_TABLE, ({'town': town, 'plan_state': x['state'], 'known': x['known']['en'], 'known_el': x['known']['el'], **{k: x[k] for k in PLAN_TABLE[4:]}} for town, x in sorted(plans.items())))
        save('accessibility-plans.csv', packed['accessibility-plans.csv'])
        packed['towns-and-sources.json'] = json.dumps({'towns': listed, 'sources': sources}, ensure_ascii=False, indent=1)
        for town, t in towns.items():
            folder = '' if t['in_combined_file'] else f'non-commercial-only/{town}/'
            if folder:
                packed[f'{folder}stretches.csv'], packed[f'{folder}widths.csv'] = t['tables']
                if t['marked']: packed[f'{folder}marks.csv'] = write(MARK_TABLE, t['rows'])
                if t['things']: packed[f'{folder}features.csv'] = write(FEATURE_TABLE, feature_rows(t['things']))
                packed[f'{folder}TERMS.txt'] = '\n\n'.join(f"{t['name'][l]}. {t['terms'][l]}\n{t['credit'][l]}." for l in ('en', 'el')) + f"\n\n{t['terms_url']}\n"
                if t['names']: packed[f'street-names-{town}.json'] = compact(t['names'])       # OpenStreetMap's, so not in that folder
            packed[f"{folder or 'lines/'}{town}.geojson"] = '{"type":"FeatureCollection","features":[\n' + ',\n'.join(
                compact({'type': 'Feature', 'properties': {**{k: s[k] for k in STRETCH}, **{k: s.get(k) for k in LIES + REBUILT}}, 'geometry': {'type': 'LineString', 'coordinates': s['line']}}) for s in t['stretches']) + '\n]}'
        body = io.BytesIO()
        with zipfile.ZipFile(body, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name, text in packed.items(): z.writestr(zipfile.ZipInfo(f'greece-street-widths/{name}'), text, zipfile.ZIP_DEFLATED, 9)
        archive = save('greece-street-widths.zip', body.getvalue())
        template = page_folds.into(open(f'{page}/data.html', encoding='utf8').read())
        head = {'mb': max(1, round(len(archive) / 1e6)), 'day': today}
        parts = ''.join(f'<main lang="{l}"{"" if l == "en" else " hidden"}>{page_html(texts, describe(l), l, head)}</main>\n' for l in ('en', 'el'))
        with open(f'{out}/data.html', 'w', encoding='utf8') as f: f.write(template.replace('__TITLE__', html.escape(texts['open.title']['en'])).replace('__DESCRIPTION__', html.escape(texts['open.lead']['en'])).replace('__CONTENT__', parts)
                    .replace('__OTHER_EN__', texts['language.other']['en']).replace('__OTHER_EL__', texts['language.other']['el']))
    return [workbooks, lambda: pack_squares(out, squares), download]


# --- the description, once as blocks, then as a page and as the README in the download

def described(texts, towns, sources, lang):
    T = lambda key, **v: put(texts[f'open.{key}'][lang], lang, v)
    n = lambda v: figure(str(v), lang)
    many = lambda v: figure(v, lang) if lang == 'el' else f'{v:,}'
    link = lambda text, url: ('link', text, url)
    fields = lambda columns: ('table', [T('field'), T('meaning')], [[('code', c), T(f'field.{c}')] for c in columns])
    words = lambda group: [[('code', k.split('.', 3)[3]), T(k[5:])] for k in texts if k.startswith(f'open.value.{group}.')]
    odbl = 'Open Database License (ODbL)'
    before, after = texts['open.terms'][lang].split('{odbl}')
    yield 'h2', T('rules')
    yield 'list', [[T(f'rule.{k}')] for k in RULES]
    yield 'h2', T('towns')
    yield 'short', T('terms.short')
    yield 'group', T('towns.all'), len(towns)      # a part of the page only, as the line above: the README in the download has no files to list
    yield 'p', [before, link(odbl, 'https://opendatacommons.org/licenses/odbl/1-0/'), after]
    for t in sorted(towns.values(), key=lambda t: plain(t['name'][lang])):
        yield 'fold', t['name'][lang]
        own = t.get('without_next_municipality', t); beyond = t.get('next_municipality', [])      # the lengths that the site gives
        yield 'p', [T('town.stretches', n=own['stretches'], km=n(own['length_km'])).rstrip('.') + '. ' + T('town.known', walk=n(own['known_km']['sidewalk_on_a_side']), road=n(own['known_km']['road']), planned=n(own['known_km']['planned']))
                    + (' ' + T('town.next', n=sum(x['stretches'] for x in beyond), km=n(round(sum(x['length_km'] for x in beyond), 1)), where=', '.join(x['lies_in' if lang == 'en' else 'lies_in_el'] for x in beyond)) if beyond else '')]
        yield 'p', [('b', T('town.covers')), ' ' + t['coverage'][lang]]
        if 'marks' in t: yield 'p', [('b', T('town.marks')), ' ' + '. '.join(T(f"subject.{m['subject']}", n=many(m['sides']), found=many(m['found_on_sides']), **{k: many(m[k]) for k in ('vehicles', 'counts') if k in m}) for m in t['marks']) + '.']
        if 'only_on_the_map' in t: yield 'p', [('b', T('town.only_map')), ' ' + '; '.join(x[lang] for x in t['only_on_the_map']) + '.']
        if 'features' in t: yield 'p', [('b', T('town.features')), ' ' + ', '.join(T(f"things.{x['feature']}", n=many(x['count'])) for x in t['features']) + '.']
        if 'own_finding' in t: own = t['own_finding']; yield 'p', [('b', T('town.finding')), f" {own['statement'][lang]} ", ('b', T('town.finding_counts')), f" {own['counts'][lang]} (", link(own['plan'][lang], own['url']), ')']
        own = t['accessibility_plan']; yield 'p', [('b', T('town.plan')), f" {own['known'][lang]}"] + ([' (', link(T(PLAN_SOURCE[own['source_kind']]), own['url']), ')'] if own['url'] else [])
        yield 'p', [('b', T('town.licence')), f" {t['licence'] or T('town.no_licence')}. ", ('b', T('town.commercial')), f" {T('answer.' + t['commercial_use'])}. ", ('b', T('town.terms')), f" {t['terms'][lang]}"] + ([' (', link(T('town.terms_link'), t['terms_url']), ')'] if t['terms_url'] else [])
        yield 'p', [('b', T('town.credit')), f" {t['credit'][lang]}."]
        yield 'files', [(T('town.excel'), t['files']['excel']), (T('town.widths'), t['files']['widths_csv']), (T('town.stretch_table'), t['files']['stretches_csv']), (T('town.names'), t['files']['streets']), *([(T('town.marks_file'), t['files']['marks_csv'])] if 'marks' in t else []), *([(T('town.features_file'), t['files']['features_csv']), (T('town.features_lines'), t['files']['features'])] if 'features' in t else [])]
    yield 'part', T('widths')
    yield 'p', [T('widths.lead')]
    yield fields(WIDTH_TABLE)
    yield 'part', T('stretches')
    yield 'p', [T('stretches.lead') + ' ' + T('stretches.next')]
    yield fields(STRETCH_TABLE)
    yield 'part', T('marks')
    yield 'p', [T('marks.lead')]
    yield fields(MARK_TABLE)
    yield 'part', T('features')
    yield 'p', [T('features.lead')]
    yield fields(FEATURE_TABLE)
    yield 'part', T('findings')
    yield 'p', [T('findings.lead')]
    yield fields(FINDING_TABLE)
    yield 'part', T('plans')
    yield 'p', [T('plans.lead')]
    yield fields(PLAN_TABLE)
    yield 'part', T('values')
    for group, column in (('part', 'part'), ('kind', 'kind'), ('figure', 'figure'), ('known', 'sidewalk_left, sidewalk_right, road, planned'), ('subject', 'subject'), ('finding', 'finding'), ('extent', 'extent'), ('plan_state', 'plan_state'), ('source_kind', 'source_kind'), ('source_read', 'source_read')):
        yield 'h3', ('code', column)
        yield 'table', [T('value'), T('meaning')], words(group)
    yield 'h3', ('code', 'features.csv')
    yield 'table', [T('value'), T('meaning')], [[('code', f'{c}: {w[0][1]}'), w[1]] for c in ('feature', *WORDED) for w in words(c)]
    yield 'part', T('sources'), len(sources)
    yield 'list', [[link(s['title' if lang == 'en' else 'title_el'], s['url']), ' (', ('code', name), f"). {s['method'][lang]}"] for name, s in sources.items()]
    yield 'part', T('api')
    yield 'p', [T('api.lead')]
    yield 'table', ['URL', T('meaning')], [[('code', f'/data/{VERSION}/{path}'), T(f'api.{key}')] for path, key in (
        ('index.json', 'index'), ('findings.csv', 'findings'), ('accessibility-plans.csv', 'plans'), ('towns/{town}.json', 'town'), (f'tiles/{ZOOM}/{{x}}/{{y}}.json', 'tile'), (f'tiles/{ZOOM}/index.json', 'tiles'), ('streets/{town}.json', 'streets'), ('narrowest/{town}.json', 'narrowest'),
        ('towns/{town}-features.geojson', 'features'), (f'features/{ZOOM}/{{x}}/{{y}}.json', 'feature_tile'), (f'features/{ZOOM}/index.json', 'feature_tiles'))]
    yield 'p', [('code', 'marks'), ' ' + T('field.marks')]
    yield 'p', [T('api.versions')]
    yield 'p', [T('api.ask')]
    yield 'table', ['URL', T('meaning')], [[('code', '/api/v1/near?lat=37.9868&lon=23.7343&narrower_than_m=1.5'), T('api.near')], [('code', '/api/v1/narrowest?town=chania'), T('api.narrowest_ask')]]
    yield 'p', [T('api.ask_limit') + ' (', link(T('api.ask_guide'), 'https://github.com/dimzachar/sidewalk-open-data/blob/master/docs/api.md'), ')']
    yield 'p', [T('api.mcp') + ' ', ('code', '/mcp'), ' (', link(T('api.guide'), 'https://github.com/dimzachar/sidewalk-open-data/blob/master/docs/mcp.md'), ')']

def plain(name):
    """For the order of an alphabet: Άργος stands among the names in Α, not before all of them."""
    return ''.join(c for c in unicodedata.normalize('NFD', name.lower()) if not unicodedata.combining(c))

def inline(x, h):
    if isinstance(x, list): return ''.join(inline(y, h) for y in x)
    if isinstance(x, str): return html.escape(x) if h else x
    kind, text = x[:2]
    if kind == 'link': return f'<a href="{html.escape(x[2])}">{html.escape(text)}</a>' if h else f'[{text}]({x[2]})'
    return f'<{kind}>{html.escape(text)}</{kind}>' if h else {'b': '**', 'code': '`'}[kind] + text + {'b': '**', 'code': '`'}[kind]

def page_html(texts, blocks, lang, head):
    T = lambda key: html.escape(texts[f'open.{key}'][lang])
    mb = T('save').replace('{mb}', str(head['mb']))
    out = [f'<p><a href="./">{T("back")}</a></p><h1>{T("title")}</h1><p>{T("lead")}</p><p><a class="bt" href="data/{VERSION}/greece-street-widths.zip" download>{mb}</a></p>' + page_folds.folds(page_folds.fold(T('download'), f'<p>{T("inside")}</p><p>{T("excel")}</p>'))]
    part = folded = False                                                               # a part holds everything up to the next part, a fold inside it up to the next fold
    for kind, first, *rest in blocks:
        if folded and kind in ('fold', 'part', 'group', 'h2'): out.append('</details>'); folded = False
        if part and kind in ('part', 'group', 'h2'): out.append('</div></details>'); part = False
        if kind in ('part', 'group'): out.append(page_folds.open_fold(inline(first, True), figure=rest[0] if rest else '')); part = True
        elif kind == 'fold': out.append(f'<details><summary><h3>{inline(first, True)}</h3></summary>'); folded = True
        elif kind == 'list': out.append('<ul>' + ''.join(f'<li>{inline(x, True)}</li>' for x in first) + '</ul>')
        elif kind == 'table': out.append('<table><thead><tr>' + ''.join(f'<th scope="col">{inline(c, True)}</th>' for c in first) + '</tr></thead><tbody>' + ''.join(f'<tr><th scope="row">{inline(a, True)}</th><td>{inline(b, True)}</td></tr>' for a, b in rest[0]) + '</tbody></table>')
        elif kind == 'files': out.append('<p class="b">' + ''.join(f'<a class="bt" href="data/{VERSION}/{url}" download>{html.escape(name)}</a>' for name, url in first) + '</p>')
        elif kind == 'short': out.append(f'<p>{inline(first, True)}</p>')
        else: out.append(f'<{kind}>{inline(first, True)}</{kind}>')
    if folded: out.append('</details>')
    if part: out.append('</div></details>')
    out.append(f'<p class="s">{T("built").replace("{day}", head["day"])}</p>')
    return '\n'.join(out)

def markdown(blocks):
    out = []
    for kind, first, *rest in blocks:
        if kind == 'list': out.append('\n'.join(f'- {inline(x, False)}' for x in first))
        elif kind == 'table': out.append('\n'.join([f'| {first[0]} | {first[1]} |', '|---|---|', *(f'| {inline(a, False)} | {inline(b, False)} |' for a, b in rest[0])]))
        elif kind in ('files', 'group', 'short'): continue
        else: out.append({'h2': '## ', 'part': '## ', 'h3': '### ', 'fold': '### ', 'p': ''}[kind] + inline(first, False))
    return '\n\n'.join(out) + '\n'

if __name__ == '__main__': build(*sys.argv[1:4])
