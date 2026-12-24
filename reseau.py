"""Réseau pistes + remontées -> site/reseau.json, pour estimer un trajet à ski depuis une position.
Lit land_use.parquet et infrastructure.parquet (extraire_osm.py) dans le dossier donné. À refaire si pistes.json change.
Format : l = pistes [numéro dans pistes.json ou -1, couleur 0 à 3, [lon, lat, alt en différences, x1e5, x1e5, m]] ; r = remontées
[nom, vallée du site officiel, clé du nom officiel, station, minutes, départ, arrivée] ; j = passages [de, vers, secondes] entre points numérotés
à la suite, pistes d'abord puis départ et arrivée de chaque remontée."""
import sys,os,json,re,math,collections
import numpy as np,pyarrow.parquet as pq,shapely
from scipy.spatial import cKDTree
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); W=sys.argv[1]
from dem import alt
from match import norm
K=111320*np.cos(np.radians(45.33)); xy=lambda lo,la:((np.asarray(lo)-6.5)*K,(np.asarray(la)-45.3)*111320)
PAS=60; MONTE=.03; S=json.load(open(H+'/site/pistes.json')); COUL={'verte':0,'bleue':1,'rouge':2,'noire':3}; DIF={'novice':0,'easy':1,'intermediate':2,'advanced':3,'expert':3}
def dedans(lo,la): return 6.47<lo<6.70 and 45.2<la<45.46
pts=[];L=[]
R0=[(norm(r['n']),shapely.MultiLineString([np.c_[xy(*zip(*g))] for g in r['g'] if len(g)>1]),i) for i,r in enumerate(S)]
for r in pq.read_table(W+'/land_use.parquet').to_pylist():
    if r['class'] not in('downhill','connection'): continue
    g=shapely.from_wkb(r['geometry'])
    if g.geom_type!='LineString' or not dedans(*g.centroid.coords[0]): continue
    tg=dict(r['source_tags'] or []); n=tg.get('piste:name') or (r['names'] or {}).get('primary') or ''
    c=np.c_[xy(*np.array(g.coords)[:,:2].T)]; m=shapely.LineString(c)
    if m.length<25: continue
    k=max(1,round(m.length/PAS)); q=np.array([m.interpolate(t,normalized=True).coords[0] for t in np.linspace(0,1,k+1)]); lo=q[:,0]/K+6.5; la=q[:,1]/111320+45.3; z=alt(lo,la)
    if z[-1]>z[0]: lo,la,z,q=lo[::-1],la[::-1],z[::-1],q[::-1]
    i=min(((G.distance(m.centroid),i) for nn,G,i in R0 if nn==norm(n)),default=(1e9,-1)) if n else (1e9,-1); i=i[1] if i[0]<300 else -1
    L.append((i,COUL[S[i]['c']] if i>=0 else DIF.get(tg.get('piste:difficulty'),1),lo,la,z,q))
# remontées : nom officiel (page d'ouverture) quand il diffère d'OpenStreetMap
from etat import lire
from match import table
_,Rem=table(lire())
AL={'rhodos 1':'rhodos','rhodos 2':'rhodos','saulire express 1':'saulire 1','saulire express 2':'saulire 2','combes':'combes 1','funitel peclet':'peclet','funitel 3 vallees':'3 vallees','telecabine orelle caron':'orelle caron','plateau 1':'plateau','plateau 2':'plateau','tkd gros murger':'gros murger'}
from geo_secteur import sector
VAL={'Courchevel':'Cour','Méribel':'Meri','Les Menuires':'Les ','Saint-Martin':'Les ','Val Thorens':'Val ','Orelle':'Val '}
TYPE={'cable_car':7,'gondola':5,'chair_lift':3.5,'mixed_lift':4,'platter':3,'drag_lift':3}
rem=[];perdues=[]
for r in pq.read_table(W+'/infrastructure.parquet').to_pylist():
    if r['class'] not in TYPE or not r['names']: continue
    g=shapely.from_wkb(r['geometry'])
    if g.geom_type!='LineString' or not dedans(*g.centroid.coords[0]): continue
    a,b=g.coords[0][:2],g.coords[-1][:2]; za,zb=float(alt(*a)),float(alt(*b))
    if za>zb: a,b,za,zb=b,a,zb,za
    d=math.dist(np.array(xy(*a)),np.array(xy(*b)))
    if d<250: continue
    n=r['names']['primary']; k=norm(n); k=AL.get(k,k); m=re.sub(r"^(Télécabine|Télésiège|Funitel) (d'|de |du )?",'',n)
    vs=[v for v in('Cour','Meri','Les ','Val ') if (v,k) in Rem]; v0=VAL[sector(*a)]; v=v0 if v0 in vs or not vs else vs[0] if len(vs)==1 else v0
    if (v,k) not in Rem: perdues.append((n,v0,round(d)))
    t=dict(r['source_tags'] or []).get('aerialway:duration','').replace('.',':').split(':')
    mn=None
    try: mn=float(t[0])+(float(t[1].ljust(2,'0'))/60 if len(t)>1 else 0)
    except ValueError: pass
    if not mn or not 1.5<d/60/mn<12: mn=d/60/TYPE[r['class']]
    s='Orelle' if k in('telecabine orelle','orelle caron','rosael','peyron','bouchet') else {'Cour':'Courchevel','Meri':'Méribel','Les ':'Les Menuires','Val ':'Val Thorens'}[v]
    rem.append((m,v,k,s,round(mn,1),(a,za),(b,zb),r['class']))
print(len(L),'lignes',len(rem),'remontées ; sans statut officiel :',perdues); vues={(x[1],x[2]) for x in rem}; print('officielles absentes :',[k for k in Rem if k not in vues])
X=[p for l in L for p in l[5]]; Zz=[z for l in L for z in l[4]]; lig=[i for i,l in enumerate(L) for _ in l[4]]; n0=len(X)
for x in rem:
    for p,z in(x[5],x[6]): X.append(np.array(xy(*p)));Zz.append(z)
X=np.array(X);Z=np.array(Zz); T=cKDTree(X[:n0]); J={}
def lien(a,b,s):
    if s<J.get((a,b),1e9): J[a,b]=round(s)
for i in range(n0):
    for j in T.query_ball_point(X[i],45):
        if lig[j]!=lig[i] and Z[j]<=Z[i]+4: lien(i,j,math.dist(X[i],X[j])/2.5+2)
for k in range(len(rem)):
    b,h=n0+2*k,n0+2*k+1
    for ray in(130,260):   # accès au départ : on élargit seulement s'il n'y a rien de proche
        c=[i for i in T.query_ball_point(X[b],ray) if Z[i]>=Z[b]-12]
        for i in c: lien(i,b,math.dist(X[i],X[b])/(2 if Z[i]>Z[b]+3 else 1))
        if c: break
    for ray in(200,300):
        c=[i for i in T.query_ball_point(X[h],ray) if Z[i]<=Z[h]+15]
        for i in c: lien(h,i,math.dist(X[i],X[h])/2)
        if c: break
    for q in range(len(rem)):
        if q!=k:
            for a in(b,h):
                d=math.dist(X[a],X[n0+2*q])
                if d<250 and abs(Z[a]-Z[n0+2*q])<20: lien(a,n0+2*q,d)
            d=math.dist(X[h],X[n0+2*q+1])   # deux arrivées sur la même crête, par exemple à la Saulire
            if d<250 and abs(Z[h]-Z[n0+2*q+1])<30: lien(h,n0+2*q+1,d)
# on garde, entre deux mêmes pistes, un passage sur les plus courts voisins : les autres n'apportent rien
G=collections.defaultdict(list)
for (a,b),s in J.items():
    if a<n0 and b<n0: G[lig[a],lig[b]].append((s,a,b))
F=[[a,b,s] for (a,b),s in J.items() if a>=n0 or b>=n0]
for v in G.values():
    pris=[]
    for s,a,b in sorted(v):
        if all(abs(a-c)>2 for c in pris): pris.append(a);F.append([a,b,s])
def delta(lo,la,z):
    q=np.c_[np.round(lo*1e5),np.round(la*1e5),np.round(z)].astype(int); return [int(v) for v in np.vstack([q[:1],np.diff(q,axis=0)]).ravel()]
pt=lambda p:[round(p[0][0],5),round(p[0][1],5),round(p[1])]
F.sort(); o=dict(l=[[int(l[0]),int(l[1]),delta(*l[2:5])] for l in L],r=[[m,v,k,s,t,pt(a),pt(b)] for m,v,k,s,t,a,b,_ in rem],j=[v for f in F for v in f])
json.dump(o,open(H+'/site/reseau.json','w'),ensure_ascii=False,separators=(',',':')); print(n0,'points',len(F),'passages',os.path.getsize(H+'/site/reseau.json')//1024,'ko')
