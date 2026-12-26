"""Build the published site: the page from site/ plus its data files made from the dataset.
Usage : python scripts/build_site.py <data_dir> <page_dir> <out_dir>     (replaces out_dir)
Also writes worker/segment-ids.json, so that a report about a stretch that does not exist is refused.
"""
import html, json, os, re, shutil, sys
DATA, PAGE, OUT = sys.argv[1:4]
from pyproj import Transformer
from shapely.geometry import LineString
f=Transformer.from_crs(4326,2100,always_xy=True).transform;g=Transformer.from_crs(2100,4326,always_xy=True).transform
if os.path.exists(OUT): shutil.rmtree(OUT)
shutil.copytree(PAGE, OUT)
S=json.load(open(f'{DATA}/segments.geojson',encoding='utf8'))['features'];o=[]
for x in S:
    p={k:v for k,v in x['properties'].items() if v not in(None,'') and k not in('overture_id','left_side_is_','survey_date')}
    xy=x['geometry']['coordinates'];p['xy']=xy
    l=LineString([f(*c) for c in xy])
    for s,k in((1,'left'),(-1,'right')):
        if p.get(f'survey_sidewalk_{k}_class_m'):
            q=l.offset_curve(3.4*s)
            q=max(getattr(q,'geoms',[q]),key=lambda a:a.length)
            if not q.is_empty: p['x'+k[0]]=[[round(v,6) for v in g(*c)] for c in q.simplify(.2).coords]
    o.append(json.dumps(p,ensure_ascii=False,separators=(',',':')))
open(f'{OUT}/segments.json','w',encoding='utf8').write('[\n'+',\n'.join(o)+'\n]')

# every text is in text.json: the page carries it in both languages, and starts out in English for readers without scripts
T=json.load(open(f'{PAGE}/text.json',encoding='utf8'));page=open(f'{PAGE}/index.html',encoding='utf8').read()
head,script=page.split('<script>',1)
head=re.sub(r'( data-t="([^"]+)"[^>]*>)',lambda m:m[1]+T[m[2]]['en'],head)
head=re.sub(r' data-t-([a-z-]+)="([^"]+)"',lambda m:f'{m[0]} {m[1]}="{html.escape(T[m[2]]["en"])}"',head)
text=json.dumps(T,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
assert '__TEXT__' in script
open(f'{OUT}/index.html','w',encoding='utf8').write(head+'<script>'+script.replace('__TEXT__',text,1))
os.remove(f'{OUT}/text.json')

for name in ('segments.csv', 'segments.geojson', 'access.geojson', 'footpaths.geojson', 'places.json', 'published_widths.json'):
    shutil.copyfile(f'{DATA}/{name}', f'{OUT}/{name}')
with open(os.path.join(os.path.dirname(__file__), '..', 'worker', 'segment-ids.json'), 'w') as f:
    json.dump([x['properties']['id'] for x in S], f)
