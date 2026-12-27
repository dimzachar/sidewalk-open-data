"""The project's data rules. A width without a source, or two kinds of width mixed together, must not be published."""
import csv, json, re
import town_files
from pathlib import Path

ROOT = Path(__file__).parent.parent
load = lambda n: json.loads((ROOT / 'data' / n).read_text(encoding='utf8'))
FEATURES = load('segments.geojson')['features']
ROWS = [f['properties'] for f in FEATURES]
PUBLISHED = town_files.published(ROOT / 'data')
THESIS = {s['segment']: s for s in load('thesis_2009.json')['sections']}
PARTS = ('road_width', 'sidewalk_left', 'sidewalk_right', 'plan_line_width')
ROAD_CLASSES = {'<5.5', '5.5-7.5', '7.5-11', '>11'}
WALK_CLASSES = ['none', '<1.0', '1.0-1.5', '1.5-2.1', '2.1-3.0', '>3.0']
STUDY = [f'{k}_{w}_{e}_m' for k in ('existing', 'planned') for w in PARTS for e in ('min', 'max')]
WIDTHS = {'survey_road_class_m', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m', 'osm_width_m', 'outline_road_width_m',
          'city_plan_street_width_m', 'thesis_2009_road_width_m', 'estimated_frontage_gap_median_m', 'estimated_frontage_gap_narrowest_m',
          'today_street_width_min_m', 'today_street_width_max_m', *STUDY}
NOT_WIDTHS = {'length_m', 'clear_passage_m', 'near_school_m', 'near_health_m', 'near_bus_stop_m', 'plan_gap_min_m', 'plan_gap_max_m'}

def bad(test):
    """Ids of the rows that break a rule, so that a failure says where to look."""
    return [p['id'] for p in ROWS if not test(p)][:10]

def study(p, kind):
    return any(p[f'{kind}_{w}_min_m'] is not None for w in PARTS)


# --- the files

def test_ids_are_unique_and_places_are_inside_the_mapped_area():
    assert len(ROWS) > 2000 and len({p['id'] for p in ROWS}) == len(ROWS)
    assert {p['settlement'] for p in ROWS} == {'agios-nikolaos', 'elounda'}
    out = [f['properties']['id'] for f in FEATURES for x, y in f['geometry']['coordinates'] if not (25.68 < x < 25.76 and 35.165 < y < 35.285)]
    assert not out

def test_csv_and_geojson_hold_the_same_data():
    with open(ROOT / 'data/segments.csv', encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    assert rows == [{k: '' if v is None else str(v) for k, v in p.items()} for p in ROWS]


# --- every width has a source

def test_every_width_column_is_covered_by_a_source_rule():
    """A new *_m column fails here until it is added above together with a test of its source."""
    assert {k for p in ROWS for k in p if k.endswith('_m')} == WIDTHS | NOT_WIDTHS

def test_published_sources_can_be_followed():
    for s in PUBLISHED['sources'].values():
        assert s['title'] and s['url'].startswith('https://') and re.match(r'\d{4}(-\d\d){0,2}$', s['published'])
    for w in PUBLISHED['widths']:
        assert w['source'] in PUBLISHED['sources'] and w['date'] and w['status'] in ('existing', 'planned'), w['street']
        for k in PARTS:
            assert k not in w or 0 <= w[k][0] <= w[k][1] < 40, (w['street'], k)

def test_survey_widths_use_the_printed_classes_and_date():
    walks = {None, *WALK_CLASSES}
    assert not bad(lambda p: p['survey_road_class_m'] in {None, *ROAD_CLASSES})
    assert not bad(lambda p: p['survey_sidewalk_left_class_m'] in walks and p['survey_sidewalk_right_class_m'] in walks)
    surveyed = lambda p: any(p[k] for k in ('survey_road_class_m', 'survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m', 'survey_pedestrian_street'))
    assert not bad(lambda p: p['survey_date'] == ('2020-04' if surveyed(p) else None))

def test_a_side_is_not_read_from_the_street_beside_it():
    """Where two carriageways or a street and a promenade run together, the pair of lines nearest in width can be that of the other one. Looked up on the plan's own lines."""
    rows = {p['id']: p for p in ROWS}
    papandreou, promenade, kountourou = (rows[i] for i in ('22d715e5-8000', '7abaf2e4-7595', '810ffdd5-1668')); sides = ('survey_sidewalk_left_class_m', 'survey_sidewalk_right_class_m')
    assert [papandreou[k] for k in sides] == [None, 'none'] and papandreou['need_state'] == 'unknown'
    assert promenade['survey_pedestrian_street'] and [promenade[k] for k in sides] == [None, None]
    assert [kountourou[k] for k in sides] == ['none', None]

def test_study_widths_match_a_published_entry_of_the_same_kind():
    def ok(p, kind):
        if not study(p, kind):
            return p[f'{kind}_source'] is None
        got = [[p[f'{kind}_{w}_min_m'], p[f'{kind}_{w}_max_m']] for w in PARTS]
        for w in PUBLISHED['widths']:
            if w['status'] == kind and w['source'] == p[f'{kind}_source'] and w['date'] == p[f'{kind}_date'] and p['overture_id'] in w['segments']:
                road, left, right, plan = [w.get(k) or [None, None] for k in PARTS]
                if got in ([road, left, right, plan], [road, right, left, plan]):   # sides follow the drawn direction
                    return True
        return False
    assert not bad(lambda p: ok(p, 'existing'))
    assert not bad(lambda p: ok(p, 'planned'))

def test_other_widths_carry_their_own_evidence():
    assert not bad(lambda p: (p['outline_road_width_m'] is None) == (p['outline_readings'] is None) == (p['outline_check'] is None))
    assert not bad(lambda p: p['outline_road_width_m'] is None or p['outline_readings'] >= 2)
    assert not bad(lambda p: p['osm_width_m'] is None or p['osm_way'])
    assert not bad(lambda p: p['estimated_frontage_gap_median_m'] is None or p['estimate_transects'] >= 4)
    assert not bad(lambda p: p['city_plan_street_width_m'] is None or p['settlement'] == 'agios-nikolaos')
    assert not bad(lambda p: p['thesis_2009_road_width_m'] == THESIS.get(p['id'], {}).get('road_width_m'))
    assert all(s['page'] for s in THESIS.values())

def test_plan_comparison_adds_up_from_sourced_widths_only():
    """Today is road plus both sidewalks, each from the study, the outline or the survey. A missing part leaves the comparison blank."""
    ends = lambda c: (0, 0) if c == 'none' else (0, float(c[1:])) if c[0] == '<' else (float(c[1:]), None) if c[0] == '>' else tuple(map(float, c.split('-')))
    total = lambda parts, i: None if any(x[i] is None for x in parts) else sum(x[i] for x in parts)
    near = lambda a, b: a is b is None or None not in (a, b) and abs(a - b) < .011
    def ok(p):
        got = [p[k] for k in ('today_street_width_min_m', 'today_street_width_max_m', 'plan_gap_min_m', 'plan_gap_max_m')]
        basis, plan = p['today_basis'], p['city_plan_street_width_m']
        if basis is None: return got == [None] * 4 and p['plan_state'] in (None, 'unknown', 'unclear', 'pedestrian') and (p['plan_state'] is None) == (plan is None)
        if basis == 'study': parts = [(p[f'existing_{k}_min_m'], p[f'existing_{k}_max_m']) for k in PARTS[:3]]
        else:
            walks = [p[f'survey_sidewalk_{s}_class_m'] for s in ('left', 'right')]
            if None in walks: return False
            w, c = p['outline_road_width_m'], p['survey_road_class_m']
            if basis == 'outline' and p['outline_check'] not in ('agrees', 'not surveyed'): return False
            if basis == 'survey' and (w is not None or c is None): return False
            road = (w - .5, w + .5) if basis == 'outline' else (None, 5.5) if c == '<5.5' else ends(c)
            parts = [road, *map(ends, walks)]
        lo, hi = total(parts, 0), total(parts, 1)
        least, most = None if hi is None else plan - hi, None if lo is None else plan - lo
        state = 'narrower' if least is not None and least > .005 else 'wider' if most is not None and most < -.005 else 'overlap'
        return p['plan_readings'] >= 3 and p['plan_state'] == state and all(map(near, got, (lo, hi, least, most)))
    assert not bad(ok)
    assert {p['plan_state'] for p in ROWS} == {None, 'narrower', 'overlap', 'wider', 'unknown', 'unclear', 'pedestrian'}


# --- unknown stays blank, and kinds of evidence stay separate

def test_blanks_are_blank():
    words = {'', '-', '?', 'n/a', 'na', 'unknown', 'null'}
    assert not bad(lambda p: not any(isinstance(p[k], str) and p[k].strip().lower() in words for k in WIDTHS))
    # 0 means "measured, and there is none", which only a study of a sidewalk can say
    assert not bad(lambda p: not any(p[k] == 0 for k in WIDTHS if not k.startswith(('existing_sidewalk', 'planned_sidewalk'))))

def test_best_evidence_names_the_strongest_source_present():
    def expected(p):
        if study(p, 'existing'): return 'existing'
        if p['survey_date']: return 'survey'
        if p['outline_check'] in ('agrees', 'not surveyed'): return 'outline'
        if study(p, 'planned'): return 'planned'
        if p['osm_width_m']: return 'osm'
        return 'estimated' if p['estimated_frontage_gap_median_m'] else 'unknown'
    assert not bad(lambda p: p['best_evidence'] == expected(p))
    trust = {'existing': 'medium', 'survey': 'medium', 'planned': 'medium', 'outline': 'medium', 'osm': 'low', 'estimated': 'low', 'unknown': None}
    assert not bad(lambda p: p['confidence'] == trust[p['best_evidence']])

def test_need_uses_only_surveyed_or_existing_sidewalks():
    """Planned, tagged and estimated widths must never make a street look better or worse than it is known to be."""
    def side(p, s):
        w = p[f'existing_sidewalk_{s}_min_m']
        if w is None:
            c = p[f'survey_sidewalk_{s}_class_m']
            return None if c is None else WALK_CLASSES.index(c)
        return 0 if w == 0 else 1 + sum(w >= x for x in (1, 1.5)) + (w > 2.1) + (w > 3)
    def expected(p):
        if p['road_class'] in ('steps', 'pedestrian') or p['survey_pedestrian_street']: return 'not applicable', None
        known = [x for x in (side(p, 'left'), side(p, 'right')) if x is not None]
        if known and max(known) >= 3: return 'ranked', 0
        return ('ranked', 3 - max(known)) if len(known) == 2 else ('unknown', None)
    assert not bad(lambda p: (p['need_state'], p['need_level']) == expected(p))


# --- steps, crossings and kerbs

ACCESS = [f['properties'] for f in load('access.geojson')['features']]

def test_every_step_crossing_and_kerb_has_a_source_that_can_be_followed():
    assert len({p['id'] for p in ACCESS}) == len(ACCESS) > 200
    for p in ACCESS:
        want = ('municipality', r'ugs_lin_diadromi_tyflon/\d+') if p['kind'] == 'guide_path' else ('osm', r'way/\d+' if p['kind'] == 'steps' else r'(node|way)/\d+')
        assert p['kind'] in ('steps', 'crossing', 'kerb', 'guide_path') and p['source'] == want[0] and re.fullmatch(want[1], p['source_id']), p
        assert re.fullmatch(r'\d{4}-\d\d-\d\d', p['date']), p

def test_access_records_say_only_what_the_source_says():
    allowed = {'markings': ('crossing', {'marked', 'unmarked'}), 'kerb': ('kerb', {'lowered', 'flush', 'raised', 'none'}),
               'ramp': ('steps', {'yes', 'no'}), 'handrail': ('steps', {'yes', 'no', 'partial'})}
    for p in ACCESS:
        for k, (kind, values) in allowed.items():
            assert p[k] is None or p['kind'] == kind and p[k] in values, p
        assert p['kerb'] or p['kind'] != 'kerb', p
        assert p['step_count'] is None or p['kind'] == 'steps' and p['step_count'] > 0, p
        assert not [k for k in p if re.search('wheelchair|accessible|slope', k)]

def test_access_records_point_at_real_stretches():
    town = {p['id']: p['settlement'] for p in ROWS}
    assert all(town[s] == p['settlement'] for p in ACCESS for s in p['stretches'])


# --- nothing claims to meet the 1.50 m clear passage rule

def test_clear_passage_is_never_filled_in():
    """No source measures it. Filling it needs a measured source, and a deliberate change to this test."""
    assert not bad(lambda p: 'clear_passage_m' in p and p['clear_passage_m'] is None)

def test_no_text_claims_the_clear_passage_rule_is_met():
    texts = [t for both in town_files.texts(ROOT / 'data', ROOT / 'site').values() for t in both.values()]
    texts += [str(v) for p in ROWS for k, v in p.items() if k.endswith('_note') and v]
    texts += [v for x in (*PUBLISHED['widths'], *PUBLISHED['sources'].values()) for k, v in x.items() if k.startswith(('note', 'title', 'extent'))]
    rule = r'clear.passage|1\.50? m rule|ελεύθερη ζώνη|ελεύθερης ζώνης|κανόνα'
    met = r'\b(meets?|pass(es)?|compl(y|ies|iant)|satisf(y|ies)|fulfils?|τηρ(εί|ούν)|πληρ(οί|ούν)|ικανοποι(εί|ούν)|συμμορφών\w+|καλύπτ(ει|ουν)|περν(ά|άει|ούν))\b'
    for t in texts:
        for s in re.split(r'(?<=[.!?])(?<!\bμ\.)\s|</p>|\n', re.sub(r'</?b>|<a [^>]*>|</a>', '', t)):
            if re.search(rule, s, re.I) and re.search(met, s, re.I):
                assert re.search(r'\b(not|no|never|neither|δεν|όχι|ούτε|κανένα)\b', s, re.I), s
