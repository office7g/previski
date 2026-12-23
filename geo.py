"""Pistes et sommets des 3 Vallées (Overture Maps / OpenStreetMap) -> geo.json"""
import pyarrow.parquet as pq, shapely, json, numpy as np, collections, re, unicodedata
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import linemerge, unary_union
from dem import alt
K=111320*np.cos(np.radians(45.33))
M=lambda g: shapely.transform(g,lambda c:np.c_[(c[:,0]-6.5)*K,(c[:,1]-45.3)*111320])
U=lambda x,y:(x/K+6.5,y/111320+45.3)
t=pq.read_table('land_use.parquet').to_pylist()
area=[M(shapely.from_wkb(r['geometry'])) for r in t if r['class']=='winter_sports' and r['names'] and r['names']['primary']=='Les 3 Vallées'][0].buffer(250)
# lignes de crête entre vallées
RCM=[(6.58,45.46),(6.583,45.43),(6.5895,45.415),(6.6016,45.405),(6.6052,45.4011),(6.6062,45.3892),(6.6093,45.3825),(6.6115,45.3714),(6.6221,45.3621),(6.6307,45.356),(6.6428,45.3428),(6.6569,45.333),(6.66,45.30)]
RMB=[(6.52,45.46),(6.5232,45.4202),(6.5336,45.4058),(6.536,45.3922),(6.546,45.3812),(6.5501,45.376),(6.5578,45.3635),(6.5676,45.3533),(6.5726,45.338),(6.5798,45.3185),(6.5811,45.3142),(6.5948,45.3117),(6.6136,45.312)]
ROR=[(6.50,45.2447),(6.5335,45.252),(6.561,45.2632),(6.5669,45.2657),(6.5778,45.2651),(6.5957,45.266),(6.61,45.265),(6.624,45.262)]
def xat(R,y): 
    a=sorted((q,p) for p,q in R); return np.interp(y,[q for q,_ in a],[p for _,p in a])
def sector(lo,la):
    if la<np.interp(lo,[p for p,_ in ROR],[q for _,q in ROR]): return 'Orelle'
    if la>=45.312 or lo>6.6175:
        if lo>xat(RCM,la) and la>45.333: return 'Courchevel'
        if lo>xat(RMB,la): return 'Méribel'
    if la<45.3105 and lo>6.545: return 'Val Thorens'
    return 'Saint-Martin' if la>45.348 else 'Les Menuires'
DIF={'novice':'verte','easy':'bleue','intermediate':'rouge','advanced':'noire','expert':'noire'}
norm=lambda s:re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode())
seg=collections.defaultdict(list); polyn=set()
for r in t:
    if r['class']!='downhill': continue
    g=M(shapely.from_wkb(r['geometry'])); tg=dict(r['source_tags'] or [])
    if not area.contains(g.centroid): continue
    n=tg.get('piste:name') or (r['names'] or {}).get('primary')
    c=DIF.get(tg.get('piste:difficulty'))
    if g.geom_type!='LineString':
        if n: polyn.add(norm(n)); 
        continue
    if n and c: seg[norm(n)].append((n.strip(),c,g))
    elif not n: seg['_'].append(g)
print('sans nom',len(seg.pop('_',[])))
runs=[]
for k,L in seg.items():
    left=list(L)
    while left:  # composantes proches
        comp=[left.pop()]; ch=True
        while ch:
            ch=False
            for s in left[:]:
                if any(s[2].distance(q[2])<250 for q in comp): comp.append(s); left.remove(s); ch=True
        w=collections.Counter()
        for s in comp: w[s[1]]+=s[2].length
        m=unary_union([s[2] for s in comp]); m=linemerge(m) if m.geom_type!='LineString' else m; parts=list(m.geoms) if hasattr(m,'geoms') else [m]
        length=sum(p.length for p in parts)
        pts=[]
        for p in parts:
            for d in np.arange(0,p.length+1,60): q=p.interpolate(min(d,p.length)); pts.append(U(q.x,q.y))
        P=np.array(pts); z=alt(P[:,0],P[:,1])
        if z.max()-z.min()<60 or length<250: continue
        o=np.argsort(-z); P=P[o]; z=z[o]
        idx=[int(round(f*(len(z)-1))) for f in (.03,.25,.5,.75,.97)]
        d=60; e=d/111320; gx=(alt(P[:,0]+d/K,P[:,1])-alt(P[:,0]-d/K,P[:,1]))/(2*d); gy=(alt(P[:,0],P[:,1]+e)-alt(P[:,0],P[:,1]-e))/(2*d)
        asp=float(np.degrees(np.arctan2(-gx.mean(),-gy.mean()))%360)
        cx,cy=np.median(P[:,0]),np.median(P[:,1])
        name=collections.Counter(s[0] for s in comp).most_common(1)[0][0]
        geomL=[[ [round(v,4) for v in U(*c)] for c in p.simplify(15).coords] for p in parts]
        runs.append(dict(n=name,c=w.most_common(1)[0][0],s=sector(cx,cy),t=int(z.max()),b=int(z.min()),l=int(length),a=round(asp),p=[[round(float(P[i,0]),5),round(float(P[i,1]),5),int(z[i])] for i in idx],g=geomL))
# sommets skiables : arrivées des remontées
inf=pq.read_table('infrastructure.parquet').to_pylist()
lift=collections.defaultdict(list)
for r in inf:
    if r['class'] in('chair_lift','gondola','cable_car','mixed_lift') and r['names']:
        g=shapely.from_wkb(r['geometry'])
        if g.geom_type!='LineString': continue
        e=[g.coords[0][:2],g.coords[-1][:2]]; z=[float(alt(*q)) for q in e]; i=int(np.argmax(z)); lift[r['names']['primary']].append((round(z[i]),round(e[i][0],4),round(e[i][1],4),sector(*e[i])))
json.dump(lift,open('lifts.json','w'))
runs.sort(key=lambda r:(r['s'],r['n']))
json.dump(runs,open('runs.json','w'),ensure_ascii=False)
print(len(runs),collections.Counter((r['s'],r['c']) for r in runs))
for s in sorted({r['s'] for r in runs}): print(s,[f"{r['n']}|{r['c'][0]}|{r['t']}-{r['b']}|{r['l']}" for r in runs if r['s']==s])
print({k:v for k,v in lift.items()})
os_=__import__('os'); json.dump([{k:r[k] for k in 'ncstblag'} for r in runs],open('site/pistes.json','w'),ensure_ascii=False,separators=(',',':')); print(os_.path.getsize('site/pistes.json'))
