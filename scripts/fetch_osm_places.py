"""Fetch schools, health places and bus stops from OpenStreetMap.
Usage : python fetch_osm_places.py <osm_places.json>
"""
import sys
import subprocess,json,re,xml.etree.ElementTree as E,collections
out={}
def get(b):
    r=subprocess.run(['curl','-sS','-m','50',f'https://api.openstreetmap.org/api/0.6/map?bbox={",".join(map(str,b))}'],capture_output=True).stdout
    try:return E.fromstring(r)
    except Exception: print(b,r[:200]);return None
import concurrent.futures as cf
B=[]
for (x0,y0,x1,y1,n,m) in((25.695,35.173,25.731,35.2095,4,4),(25.709,35.2515,25.7345,35.271,2,2)):
    for i in range(n):
        for j in range(m): B.append((round(x0+(x1-x0)*i/n,6),round(y0+(y1-y0)*j/m,6),round(x0+(x1-x0)*(i+1)/n,6),round(y0+(y1-y0)*(j+1)/m,6)))
node={};el={}
with cf.ThreadPoolExecutor(3) as e:
    for r in e.map(get,B):
        if r is None: continue
        for n in r.iter('node'): node[n.get('id')]=(float(n.get('lon')),float(n.get('lat')))
        for t in('node','way','relation'):
            for n in r.iter(t):
                g={k.get('k'):k.get('v') for k in n.iter('tag')}
                if g.get('highway')=='bus_stop' or g.get('public_transport') in('platform','station') or g.get('amenity') in('school','kindergarten','hospital','clinic','doctors','bus_station','pharmacy','college','social_facility','nursing_home') or g.get('healthcare'): el[t+n.get('id')]=(g,[k.get('ref') for k in n.iter('nd')],n.get('id'))
o=[]
for k,(g,nd,i) in el.items():
    P=[node[x] for x in nd if x in node] if nd else [node[i]] if k.startswith('node') else []
    if P: o.append(dict(id=k,lon=sum(p[0] for p in P)/len(P),lat=sum(p[1] for p in P)/len(P),**{q:g.get(q) for q in('amenity','healthcare','highway','public_transport','name')}))
json.dump(o,open(sys.argv[1],'w',encoding='utf8'),ensure_ascii=False);print(collections.Counter((p['amenity'] or p['healthcare'] or p['highway'] or p['public_transport'],'el' if p['lat']>35.25 else 'ag') for p in o))
