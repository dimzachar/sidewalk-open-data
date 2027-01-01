"""Build the published site: the page from site/ plus its data files made from the dataset.
Usage : python scripts/build_site.py <data_dir> <page_dir> <out_dir>     (replaces out_dir)
Also writes worker/segment-ids.json, so that a report about a stretch that does not exist is refused, worker/town-pages.json, and
worker/miss-places.json with the only names that worker/misses.ts may count, and the old names of streets for worker/cant-pass.ts.
"""
import gc, glob, html, json, os, re, shutil, sys
import again, build_compare, build_coverage, build_health, build_news, build_open_data, build_search, build_promised, build_proposed, build_walk, near_ramps, one_alphabet, pack, read_athens_check, town_files
DATA, PAGE, OUT = sys.argv[1:4]
gc.disable()      # Python looks for circles of objects again and again while files are read. There are hardly any here, and it took a tenth of the time
from pyproj import Transformer
import build_streets
import for_engines
from address import GOOGLE, SITE
from shapely.geometry import LineString
import build_area_pages, build_cant_pass, build_districts, build_hospital, build_landmarks, build_legal, build_neighbourhoods, build_notfound, build_places, build_school, build_schools, build_space, build_stop, build_stops, build_to_school, build_worst, side_by_side
import build_duel, build_duel_areas, build_homes, build_kept
import city_lists, city_streets
f=Transformer.from_crs(4326,2100,always_xy=True).transform;g=Transformer.from_crs(2100,4326,always_xy=True).transform
if os.path.exists(OUT): shutil.rmtree(OUT)
shutil.copytree(PAGE, OUT, ignore=shutil.ignore_patterns('text'))      # the texts go into the page
again.keep(glob.glob(f'{DATA}/*.geojson'))
def packed(x):
    """A stretch as the page reads it: what is known, its line, and a line for each sidewalk that has a width or a condition."""
    p={k:v for k,v in x['properties'].items() if v not in(None,'') and k not in('overture_id','left_side_is_','survey_date') and not re.fullmatch('basemap_.*_readings',k)}
    xy=x['geometry']['coordinates'];p['xy']=xy
    if x['properties']['id'] in ACROSS:k,n=ACROSS[x['properties']['id']];p[k]=n      # the municipality next door, where the stretch lies in it or along the boundary
    if x['properties']['id'] in REBUILT:p['rebuilt'],p['rebuilt_part']=REBUILT[x['properties']['id']]['n'],int(REBUILT[x['properties']['id']]['part'])      # its sidewalks were rebuilt after the recording: the number of the sentence about it
    if x['properties']['id'] in CHANGED:p['changed']=CHANGED[x['properties']['id']][1]      # works or new rules since the recording that no source calls finished: the text about it
    l=LineString([f(*c) for c in xy])
    for s,k in((1,'left'),(-1,'right')):
        if p.get(f'survey_sidewalk_{k}_class_m') or p.get(f'survey_sidewalk_{k}_condition') or p.get(f'outline_sidewalk_{k}_width_m') or f'survey_sidewalk_{k}_min_m' in p or p.get(f'basemap_sidewalk_{k}_m') or p.get(f'visit_sidewalk_{k}_min_m') is not None or p.get('survey_sidewalk_wider_m'):
            q=l.offset_curve(3.4*s)
            q=max(getattr(q,'geoms',[q]),key=lambda a:a.length)
            if not q.is_empty: p['x'+k[0]]=[[round(v,6) for v in g(*c)] for c in q.simplify(.2).coords]
    return p
def save(name,x):
    with open(f'{OUT}/{name}','w',encoding='utf8') as f:json.dump(x,f,ensure_ascii=False,separators=(',',':'))
def load(name):return again.read(f'{DATA}/{name}.geojson')['features']
def spot(x):
    """Where the page marks it. A ramp drawn as a line round a corner gets one mark, at the middle of the line."""
    xy=x['geometry']['coordinates'];return xy[len(xy)//2] if x['properties']['kind']=='ramp' and x['geometry']['type']=='LineString' else xy

towns=town_files.towns(DATA);ACROSS=town_files.across(DATA)[0];REBUILT=town_files.rebuilt(DATA);CHANGED=town_files.changed(DATA)
def write_towns():
    """The streets of each town as the page reads them, with the search. A town with a file of its own is loaded only when a visitor opens it, one part at a time when it has parts."""
    S=load('segments');save('segments.json',pack.rows([packed(x) for x in S]));known=[x['properties']['id'] for x in S];search=build_search.Search()
    for town,t in towns.items():
        if 'file' not in t:search.add(town,None,[x for x in S if x['properties']['settlement']==town]);continue
        F=load(t['file']);known+=[x['properties']['id'] for x in F];N=json.load(open(f"{DATA}/{t['names']}.json",encoding='utf8')) if 'names' in t else None;A=load(t['access']) if 'access' in t else []
        drawn=A+(load(t['crossings']) if 'crossings' in t else [])      # what the view "Crossings, ramps" shows. The routes and the places without a good ramp nearby read A alone, without the ramps from before a street was rebuilt
        now=[x for x in A if not town_files.before_works(x,REBUILT)]
        middle=city_streets.road_middle(F) if t.get('parts') else {}
        for part in t.get('parts') or [None]:
            rows=[x for x in F if part is None or x['properties']['district']==part]
            save(t['file']+(f'-{part}' if part else '')+'.json',pack.rows([{**packed(x),**({'road_middle':middle[i]} if (i:=x['properties']['id']) in middle else {})} for x in rows]));search.add(town,part,rows,N)
            slim=lambda some:[{k:v for k,v in {**x['properties'],'xy':spot(x),'rebuilt':1 if town_files.before_works(x,REBUILT) else None}.items() if v is not None and k not in('settlement','district')} for x in some]
            if A:save(t['file']+(f'-{part}' if part else '')+'-access.json',slim(x for x in drawn if part is None or x['properties']['district']==part))
            # a crossing at the border of two parts can cross a street of the one and be counted to the other. The letters and the report of this part need it too
            if A and part:mine={x['properties']['id'] for x in rows};save(f"{t['file']}-{part}-border-access.json",slim(x for x in A if x['properties']['district']!=part and mine&set(x['properties']['stretches'])))
            if part and 'walk' in t['views']:save(f"{t['file']}-{part}-wide.json",pack.rows([{k:v for k,v in packed(x).items() if k not in('xl','xr')} for x in city_streets.wide_beside(F,part)]))      # for "A wider sidewalk close by"
        if W:=build_walk.build(t,F,now,REBUILT):save(t['file']+'-walk.json',W)      # for the walking routes, as are the footpaths, which are never joined to the widths
        if {'routes','stepless'}&{*t['tools']}:save(t['file']+'-paths.json',pack.rows([{**{k:v for k,v in x['properties'].items() if v is not None and k not in('settlement','source')},'xy':x['geometry']['coordinates']} for x in load('footpaths/'+town)]))
        if 'links' in t:save(t['links']+'.json',pack.rows([{**{k:v for k,v in x['properties'].items() if v is not None and k not in('settlement','source')},'xy':x['geometry']['coordinates']} for x in load('links/'+town)]))      # streets that only lead from one measured street to the next
        if A:shutil.copyfile(f"{DATA}/{t['access']}.geojson",f"{OUT}/{t['access']}.geojson")
        if 'crossings' in t:json.dump({**json.load(open(f"{DATA}/{t['access']}.geojson",encoding='utf8')),'features':drawn},open(f"{OUT}/{t['access']}.geojson",'w',encoding='utf8'),ensure_ascii=False)      # one file to save, as the view shows them together
        for end in ('csv','geojson'):shutil.copyfile(f"{DATA}/{t['file']}.{end}",f"{OUT}/{t['file']}.{end}")
        if 'places' in t:near=json.load(open(f"{DATA}/places/{t['file']}.json",encoding='utf8'));save(t['places']+'.json',{**near,'places':build_health.without_practices(near['places'])})      # loaded with the view "Fix first", and never joined to the widths here
        if t.get('parts'):
            save(f"{t['file']}-city-streets.json",city_streets.build(F))      # what holds for a street in all its districts together
            for name,rows in city_lists.build([x for x in town_files.inside(DATA,F) if x['properties']['id'] not in REBUILT]).items():save(f"{t['file']}-city-{name}.json",rows)      # the lists of problems for all districts together
            if 'places' in t:save(f"{t['file']}-city-fix.json",city_lists.fix(town_files.inside(DATA,F),{**near,'places':build_health.without_practices(near['places'])},REBUILT))
        if A and 'places' in t:near_ramps.write(f"{OUT}/{t['file']}-near-ramps.json",json.load(open(f"{DATA}/places/{t['file']}.json",encoding='utf8')),F,now,json.load(open(f'{PAGE}/text/near-ramps.json',encoding='utf8')))      # schools and bus stops without a recorded ramp nearby
        if W:=build_promised.build(DATA,PAGE,town):save(t['file']+'-promised.json',W)      # the sidewalks that a plan promised, for the list of those that were not built
        if W:=build_proposed.build(DATA,PAGE,town):save(t['file']+'-proposed.json',W)      # the works that a plan proposes, as its own maps draw them
        if os.path.exists(at:=f'{DATA}/checks/{town}.json'):save(t['file']+'-check.json',read_athens_check.page(at,f'{DATA}/checks/{town}.csv'))      # what a draft of the city's own plan notes of its sidewalks
        if os.path.exists(at:=f'{DATA}/works/{town}.json'):shutil.copyfile(at,f"{OUT}/{t['file']}-works.json")      # the sidewalks and ramps that a plan's tables propose
        if os.path.exists(at:=f'{DATA}/{town}-marks.geojson'):save(t['file']+'-marks.json',[{'kind':x['properties']['kind'],'on':x['properties']['stretches'],'xy':x['geometry']['coordinates']} for x in load(f'{town}-marks')])      # the ramps and guide paths that a drawing marks as they are
        if 'names' in t:shutil.copyfile(f"{DATA}/{t['names']}.json",f"{OUT}/{t['names']}.json")      # street names with terms of their own, never joined to the widths here

    search.save(OUT,DATA)
    with open(os.path.join(os.path.dirname(__file__), '..', 'worker', 'segment-ids.json'), 'w') as f:
        json.dump(known, f)

# these steps read only data/, so they run beside what follows
early=side_by_side.start(
    towns=[write_towns],
    unnamed=[lambda:build_cant_pass.build(DATA,OUT,towns),        # the streets for which "I can't pass here" can be pressed
             lambda:build_neighbourhoods.build(DATA,OUT,towns,town_files.texts(DATA,PAGE)),        # the neighbourhoods that the search box finds by name
             lambda:build_landmarks.build(DATA,OUT,towns,town_files.texts(DATA,PAGE))])        # and the museums, stations and so on
# the same widths for every town in one format, for other people's programs. Many steps below read them; those in open_data are only for the download
open_data=build_open_data.begin(DATA,PAGE,OUT);again.keep(glob.glob(f'{OUT}/data/v1/towns/*.json'))

# every text is in text.json or in the file of a town, in both languages. The page carries those that every visitor needs, and starts out in English for readers without scripts
T=town_files.texts(DATA,PAGE);page,about=town_files.split(DATA,PAGE);own_words=about
# parts of the page that not every visitor needs: the build takes them out, with the texts that nothing else on the page uses, and the page fetches them
CUT=r'<!-- later (\w+) -->\n?(.*?)<!-- /later -->';parts=dict(re.findall(CUT,page,re.S));page=re.sub(CUT,'',page,flags=re.S);assert set(parts)=={'walk','crete'} and '<!-- later' not in page
def alone(starts,part='',script=()):
    """The texts of a part: those it asks for by data-t and those that start so, except what the rest of the page asks for. script has the files that are fetched with the part."""
    rest=page+''.join(x['html'] for x in about.values())+''.join(open(f'{PAGE}/{f}',encoding='utf8').read() for f in os.listdir(PAGE) if f.endswith('.js') and f not in script)
    return {k:v for k,v in T.items() if (k.startswith(starts) or f'"{k}"' in part) and f'"{k}"' not in rest and (f"'{k}'" not in rest or k.startswith('pub.'))}
fetched={'later-walk':{'html':parts['walk'],'text':alone(('route.','round.','follow.'),parts['walk'],('route.js','follow.js'))},'about-crete':{'about':'crete','html':parts['crete'],'text':alone('pub.',parts['crete'])},'later-picture':{'text':alone('sharing.',script=('picture.js',))}}
# the report of a town, with the titles of the two pages whose lists it has, and the headline of a town that the page only shows in parts
fetched['later-council']={'site':SITE,'text':{**alone('council.',script=('report.js',)),**{f'{p}.{k}':T[f'{p}.{k}'] for p in('schools','health') for k in('title','unnamed')}},'whole':{t:T[f'preview.{t}'] for t in towns if towns[t].get('parts')}}
fetched['later-poster']={'site':SITE,'text':alone('poster.',script=('poster.js',))}
for n,x in fetched.items():save(n+'.json',x)
# a script that is fetched later brings the texts that only it asks for, so the first visit does not carry them. The second part is how the keys begin that it puts together
WITH_TEXTS={'broken.js':('broken.lead.','broken.town.'),'cant-pass.js':(),'city.js':(),'guess.js':(),'keep.js':(),'landmarks.js':('landmark.',),'nameless.js':('nameless.',),'near.js':(),'paper.js':('paper.',),'priority.js':(),'question.js':()}
def brought(script,starts):
    code=open(f'{PAGE}/{script}',encoding='utf8').read();others=''.join(x for f in os.listdir(f'{PAGE}/features') if script not in(x:=open(f'{PAGE}/features/{f}',encoding='utf8').read()))
    rest=page+others+''.join(x['html'] for x in about.values())+''.join(open(f'{PAGE}/{f}',encoding='utf8').read() for f in os.listdir(PAGE) if f.endswith('.js') and f!=script)
    texts={k:v for k,v in T.items() if (f"'{k}'" in code or starts and k.startswith(starts)) and f'"{k}"' not in rest and f"'{k}'" not in rest};assert texts,script
    with open(f'{OUT}/{script}','w',encoding='utf8') as o:o.write(f"Object.assign(TEXT,{json.dumps(texts,ensure_ascii=False,separators=(',',':'))});\n{code}")
    return set(texts)
carried=set().union(*(brought(*x) for x in WITH_TEXTS.items()))
head,script=page.replace('__TOWNS__',town_files.known_at_once(DATA),1).split('</head>',1);body,script=script.split('<script>',1);head+='</head>'+body
# how numbers are written, one file for all: scripts that are no modules get its functions in place of this mark
with open(f'{PAGE}/number.js',encoding='utf8') as i:NUMBER=re.sub(r'/\*.*?\*/\s*','',i.read(),flags=re.S).replace('export ','').strip().rstrip(';')
assert script.count('__NUMBER__')==1;script=script.replace('__NUMBER__',NUMBER)
for name in ('homes.js','embed.js'):
    with open(f'{PAGE}/{name}',encoding='utf8') as i:own_script=i.read()
    assert own_script.count('__NUMBER__')==1
    with open(f'{OUT}/{name}','w',encoding='utf8') as o:o.write(own_script.replace('__NUMBER__',NUMBER))
script=re.sub(r'(?m)^ *//.*\n','',script)      # without the lines that only explain it, because every visitor downloads it
def worded(lang):
    """The page before its scripts, with its texts in one language."""
    x=re.sub(r'( data-t="([^"]+)"[^>]*>)',lambda m:m[1]+T[m[2]][lang],head)
    return re.sub(r' data-t-([a-z-]+)="([^"]+)"',lambda m:f'{m[0]} {m[1]}="{html.escape(T[m[2]][lang])}"',x)
own=carried|{k for x in about.values() for k in x['text']}|{k for x in fetched.values() for k in x['text']}       # these come with the town, or with a part that is fetched
# the features in site/features/: features.js knows where each belongs, and fetches it with its texts when a visitor opens it
features=town_files.features(DATA,PAGE);own|={k for k in T if k.startswith('offline.')}
if not build_kept.on(DATA):features.pop('offline')      # withdrawn, see build_kept.py
own|={k for f,x in features.values() for k in {**f['text'],**x}}
only={n:f.pop('towns') for n,(f,_) in features.items() if 'towns' in f}      # a list of towns in the page would grow with every town, so each town knows its features
for n in only:features[n][0]['only']=1
entries={**about,'crete':fetched['about-crete']};town_files.with_entries(DATA,entries,only,T)
for n,x in entries.items():save(f'about-{n}.json',x)
own|={k for k in T if k.startswith('rebuilt.')}       # these come with the towns that have such streets, see town_files.finished()
own|={k for k in T if k.startswith('changed.')}       # these come with the towns that have such streets, or with their notes
own|={k for k in T if k.startswith('lies.')}       # these come with the towns that have such streets
own|={k for k in T if k.startswith('embed.')}       # these are only on the page /embed
own|={k for k in T if k.startswith('health.')}       # these are only on the page /health
own|={k for k in T if k.startswith('homes.')}       # these are only on the page /homes
own|={k for k in T if k.startswith('question.')}       # these come with question.js, or are in the files of build_question.py
own|={k for k in T if k.startswith('tabs.')}       # these are only on the pages beside the map
own|={k for k in T if k.startswith('worst.')}       # these are only on the pages /worst/<town>
own|={k for k in T if k.startswith('duel.')}       # these are only on the page /duel
own|={k for k in T if k.startswith(('school.','hospital.','stop.'))}       # these are only on the pages /school, /hospital and /stop
own|={k for k in T if k.startswith(('stops.','schools.'))}       # these are only on the pages /stops and /schools
with open(f'{PAGE}/features.js',encoding='utf8') as i:loader=re.sub(r'(?m)^ *//.*\n','',i.read().split('*/\n',1)[1])      # without its explanations, because every visitor downloads it
assert loader.count('__FEATURES__')==1
with open(f'{OUT}/features.js','w',encoding='utf8') as o:o.write(loader.replace('__FEATURES__',json.dumps({n:f for n,(f,_) in features.items()},ensure_ascii=False,separators=(',',':'))))
for n,(_,x) in features.items():save(f'features/{n}.json',x)
save('all-towns.json',town_files.every_town(DATA,T))
for k in [k for k in T if k.startswith('space.')]:del T[k]      # for the page of build_space.py only
build_districts.build(DATA, PAGE, OUT)      # the page that compares the districts of Athens
# the lists under the map take their texts from a file of their own when the first is opened; only their titles are in the page
LISTS=tuple(n+'.' for n in ['finds',*re.findall(r'id="find-(\w+)"',page)]);later={k:v for k,v in T.items() if k.startswith(LISTS) and not k.endswith('.title')}
with open(f'{OUT}/lists.json','w',encoding='utf8') as o:json.dump(later,o,ensure_ascii=False,separators=(',',':'))
for k in [k for k in T if k.startswith('list.') and k!='list.link']:del T[k]      # for the pages of build_streets.py only
text=json.dumps({k:v for k,v in T.items() if k not in later and k!='description' and (not k.startswith('search.') or k in('search.title','search.description')) and (k in('coverage.link','news.link','legal.terms','legal.privacy','near-ramps.title','near-ramps.stops_title') or not k.startswith(('open.','compare.','coverage.','grades.','news.','preview.','near-ramps.','notfound.','legal.','fold.'))) and k not in own and not k.startswith(('area.','part.'))},ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
assert '__TEXT__' in script
def preview(title,about,picture={'file':'share.png','alt':''}):
    """What an app shows for a link. No og:url: an app that follows it would send everybody to the town, without the street of the link."""
    q=lambda v:html.escape(v)
    return f'''<meta property="og:title" content="{q(title)}"><meta property="og:description" content="{q(about)}"><meta property="og:type" content="website"><meta property="og:locale" content="el_GR">
<meta property="og:image" content="{SITE}/{picture['file']}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">{'<meta property="og:image:alt" content="'+q(picture['alt'])+'">' if picture['alt'] else ''}<meta name="twitter:card" content="summary_large_image">
'''
both=lambda k:f"{T[k]['el']} {T[k]['en']}"
assert head.count('<style>')==1
# the same page starts in English at / and in Greek at /el, so that a search engine finds both
proof=f'<meta name="google-site-verification" content="{html.escape(GOOGLE)}">' if GOOGLE else ''
for lang,path in for_engines.both('')[:2]:
    about=for_engines.head(path,for_engines.both(''))+proof+for_engines.said(for_engines.site(T,lang))+preview(T['preview.site']['el'],both('preview.text.today'))
    with open(f"{OUT}/{path or 'index'}.html",'w',encoding='utf8') as o:o.write(worded(lang).replace('<html lang="en">',f'<html lang="{lang}">',1).replace('<style>',about+'<style>',1)+'<script>'+script.replace('__TEXT__',text,1))
os.remove(f'{OUT}/text.json')
save('base.json',pack.shapes(json.load(open(f'{PAGE}/base.json',encoding='utf8'))))

for name in ('segments.csv', 'segments.geojson', 'access.geojson', 'footpaths.geojson', 'places.json'):
    shutil.copyfile(f'{DATA}/{name}', f'{OUT}/{name}')
for name, x in (('towns.json', towns), ('published_widths.json', town_files.published(DATA)), ('letter-to.json', town_files.letters(DATA)), ('findings.json', town_files.findings(DATA)), ('access-plans.json', town_files.access_plans(DATA))):
    with open(f'{OUT}/{name}', 'w', encoding='utf8') as f: json.dump(x, f, ensure_ascii=False, separators=(',', ':'))
with open(os.path.join(os.path.dirname(__file__), '..', 'worker', 'town-pages.json'), 'w') as f:
    json.dump({'pages': town_files.pages(DATA), 'unchecked': town_files.unchecked(DATA)}, f)      # what the nightly checks open
greece=town_files.all_municipalities(DATA)
with open(os.path.join(os.path.dirname(__file__), '..', 'worker', 'miss-places.json'), 'w') as f:
    json.dump({'municipalities':list(greece),'towns':list(towns),'renamed':one_alphabet.read_moved(DATA)}, f)
import build_town_pictures;pictures=build_town_pictures.build(DATA,PAGE,OUT,SITE)
import build_embed;build_embed.build(PAGE,OUT,T)        # the map of one town or street that other sites can show, and the rule that they can show nothing else
# The figure on a town's picture and on its map in articles is also under its headline on the page, where that has another figure (of one district) or none (planned widths).
for t,x in own_words.items():
    with open(f'{OUT}/embed/{t}.json',encoding='utf8') as i:shown=json.load(i)
    if towns[t].get('parts'):x['text'][f'whole.{t}']={l:T[f'whole.{t}'][l].replace('{figure}',shown[l]['figure']) for l in('en','el')}
    elif not {'walk','road'}&set(towns[t]['views']):x['text'][f'whole.{t}']={l:shown[l]['say'].rstrip('.')+'.' for l in('en','el')}
    else:continue
    save(f'about-{t}.json',x)
# The address of a town to send to people, /<town>?street=...: apps read its preview, and a browser goes on to the map. A file, so it never starts the Worker.
for a,t in towns.items():
    kind=town_files.shows(t);title=T[f'preview.title.{kind}']['el'].replace('{town}',T[f'area.{a}']['el'])
    assert not os.path.exists(f'{OUT}/{a}.html'),a
    with open(f'{OUT}/{a}.html','w',encoding='utf8') as o:o.write(f'''<!DOCTYPE html><html lang="el"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(both(f'preview.text.{kind}'))}">
{preview(title,both(f'preview.text.{kind}'),pictures[a])}<script>
const q=new URLSearchParams(location.search),part=q.get('part'),street=q.get('street'),at=q.get('at'),route=q.get('route'),choices=q.get('with')||'';
const reach=/^#(-\\d+)?(\\/reach\\/[-\\d.,]+\\/[a-z]+)$/.exec(location.hash); // how far one gets in 10 minutes: behind the #, so that the server never sees the point
location.replace(reach?'./#{a}'+(reach[1]||'')+reach[2]:(q.get('lang')==='el'?'./el':'./')+'#{a}'+(/^\\d+$/.test(part)?'-'+part:'')+(/^[-\\d.,]+$/.test(route)&&/^[a-z-]*$/.test(choices)?'/route/'+route+'/'+choices:street&&at?'/'+encodeURIComponent(street)+'/'+at+(['/ask','/here','/write'].find(x=>q.has(x.slice(1)))||''):q.has('report')?'/report':''));
</script></head><body><p><a href="./#{a}">{T['preview.open']['el']} / {T['preview.open']['en']}</a></p></body></html>
''')
early()
done=side_by_side.run(
    school=[lambda:build_school.build(DATA,PAGE,OUT,preview)],        # the page of one school, with a picture and a letter
    streets=[lambda:build_streets.build(DATA,PAGE,OUT),       # the streets as text, for people who cannot read the map
             lambda:build_compare.build(DATA,PAGE,OUT,preview,build_worst.build(DATA,PAGE,OUT,preview))],        # the page that ranks and grades the towns that can be compared, which links the lists of the worst streets. Those change what is said beside a town's picture, which the step before reads
    homes=[lambda:build_duel.build(DATA,PAGE,OUT,build_homes.build(DATA,PAGE,OUT),preview)],        # the page that compares two homes, and the game between two streets, which reads the same files
    stops=[lambda:build_stops.build(DATA,PAGE,OUT),
           lambda:build_stop.build(DATA,PAGE,OUT,preview),        # the page of one of those stops, with a picture and a letter
           lambda:build_health.build(DATA,PAGE,OUT)],       # the same page for hospitals, health centres and similar services
    workbooks=open_data[:1],
    download=open_data[1:],
    schools=[lambda:build_to_school.build(DATA,OUT,towns),        # the schools for the walking routes, which /schools links to
             lambda:build_schools.build(DATA,PAGE,OUT)],        # the pages of the schools and bus stops with narrow or missing sidewalks
    neighbourhoods=[lambda:build_area_pages.build(DATA,PAGE,OUT,SITE,T,preview,pictures),     # an address and a picture for each neighbourhood, to send to people
                    lambda:build_duel_areas.build(DATA,PAGE,OUT,preview)],     # and what leads from there to the game between two of them
    places=[lambda:build_places.find(DATA,towns)],
    others=[lambda:build_legal.build(DATA,PAGE,OUT),        # the terms, the privacy page and llms.txt
            lambda:build_coverage.build(DATA,PAGE,OUT),       # the page that says which towns are here, and why the others are not
            lambda:build_space.build(DATA,PAGE,OUT),          # the page that shows how streets are shared between road and sidewalk
            lambda:build_notfound.build(DATA,PAGE,OUT)],       # the page for an address that does not exist
    health=[lambda:build_hospital.build(DATA,PAGE,OUT,preview)])        # the same page for hospitals and similar services
build_places.build(OUT,done['places'],{k:done[k] for k in('school','health')})        # the schools and health services that the search box finds by name
for town,t in towns.items():
    if t.get('file') and t.get('access'):near_ramps.letters(DATA,OUT,town,t['file'])        # the places without a good ramp nearby lead to their own page, where they have one
build_schools.every_one(OUT,T)        # the lists of the schools and hospitals with a page of their own, which are all written by now
import build_ask;build_ask.build(DATA,PAGE,OUT)        # what the MCP server says about the worst streets, schools, health services and stops, from the files of their pages
build_news.build(DATA, PAGE, OUT)        # the page and the feeds about what is new, after the pages that it links to
build_legal.link(OUT, T)        # after all others, because it links the terms and the privacy page from every page that is there
with open(f'{OUT}/data/v1/index.json',encoding='utf8') as i:for_engines.editions(OUT,town_files.texts(DATA,PAGE),json.load(i),build_legal.operator(DATA))        # last: the Greek edition of each page, for search engines
