"""Write the page of the hospitals, health centres and similar services that have only narrow or missing sidewalks around them, <out_dir>/health.html.
scripts/build_site.py runs it after the open dataset. Every street beside a place counts, as for the schools: the rules are at the start of build_schools.py.

The places are those of the kind "health" in data/places/ and data/places.json, which fetch_town_places.py describes. OpenStreetMap also maps the practice
of one doctor or therapist as a clinic. Those are not what this page is about, so PRACTICES leaves them out, whether their street is good or bad.
build_site.py leaves the same ones out of the places that "Fix first" counts. They stay in data/places/.
"""
import html
import build_report, build_schools, build_stops as B, near_ramps, town_files

# OpenStreetMap's own name or tags say that this is the practice of one person, for animals, or no health service at all. Read on 2026-12-27
PRACTICES = {
    'node/8114213889': 'oncologist, Athens', 'node/12803765380': 'hair clinic of one doctor, Athens', 'way/415761770': 'veterinary, Chalandri',
    'node/6744083387': 'physiotherapist, Chania', 'way/1575806855': 'paediatrician, Chania', 'node/13473234859': 'ophthalmologist, Elefsina', 'node/8119006758': 'dermatologist, Ilion', 'node/8808736247': 'beauty salon, Patras',
    'node/13473234863': 'gynaecologist, Elefsina', 'node/13482030557': 'orthopaedic surgeon, Elefsina', 'node/13482030578': 'dermatologist, Elefsina',
    'node/13505924409': 'physiotherapist, Elefsina', 'way/1470055961': 'urologist, Elefsina',
    'node/7874877229': 'internist, Larissa',
}

def without_practices(places):
    """Also without what is no school, so that every list and "Fix first" count the same places."""
    return [p for p in places if p['osm'] not in PRACTICES and p['osm'] not in near_ramps.NO_SCHOOLS]

def town_health(stretches, places): return build_schools.town_schools(stretches, without_practices(places), 'health')

def load(data, out): return B.load(data, out, 'health', town_health)

def related(texts, lang):
    esc = html.escape; T = B.words(texts, 'health', lang)[0]
    return [f'{esc(T("near.fix"))} <a href="./">{esc(T("near.map"))}</a>', *(f'<a href="{p}">{esc(texts[p + ".title"][lang])}</a>' for p in ('schools', 'stops'))]

def content(*found): return build_schools.content(*found, page='health', related=related)

def build(data, page, out):
    texts, found = town_files.texts(data, page), load(data, out); build_report.save(out, 'health', texts, *found[:2]); B.write(page, out, 'health', texts, content, found)
