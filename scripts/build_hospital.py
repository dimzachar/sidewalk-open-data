"""Write the page of one hospital, health centre or similar service, <out_dir>/hospital.html, with a picture to share and a letter to the municipality. scripts/build_site.py runs it.

It counts and draws as the page of one school does: the rules and the files are at the start of build_school.py, with /hospital in place of /school.
The places are those of /health (build_health.py), also the ones that are not on that list. Its texts are in site/text/hospital.json, and what is not there is said as for a school.
"""
import build_health, build_school

HOSPITAL = build_school.Kind('hospital', 'health', 'health', lambda stretches, places: build_health.services(places))

def build(data, page, out, preview): return build_school.build(data, page, out, preview, HOSPITAL)
