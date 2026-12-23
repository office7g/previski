"""La page avait-elle raison ? Compare l'historique (branche « historique ») aux webcams et aux stations.
Usage : git clone -b historique --depth 1 https://github.com/office7g/previski hist && python bilan.py hist"""
import collections,datetime as dt,glob,json,sys
T=dt.datetime.fromisoformat; P=[]; A=[]; C={}; M=collections.defaultdict(list)
for f in sorted(glob.glob(sys.argv[1]+'/*/*.jsonl')):
    for l in open(f):
        x=json.loads(l)
        if x['k']=='prevision': P.append(x)
        elif x['k']=='affiche': A.append(x)
        elif x['k']=='webcams':
            for n,t,c,v,*_ in x['c']:
                if c!='nuit': C[n,t]=v<45
        else:
            for n,t,_,r in x['vent']: M[n].append((T(t),r))
            for n,t,_,_,r,_ in x['mf']:
                if r is not None: M[n].append((T(t),r))
cam=collections.defaultdict(list); [cam[n].append((T(t),v)) for (n,t),v in C.items()]
def proche(L,t,d=1200):
    q=min(L,key=lambda x:abs(x[0]-t),default=None); return q[1] if q and abs(q[0]-t).total_seconds()<=d else None
def rafale(n,t): v=[r for s,r in set(M[n]) if 0<=(t-s).total_seconds()<3600]; return max(v) if v else None
nuage=collections.defaultdict(collections.Counter); vent=collections.defaultdict(collections.Counter)
def compte(D,cle,p,o):
    if p is not None and o is not None: D[cle]['bons' if p==o else 'manqués' if o else 'faux']+=1
tranche=lambda h:'0 à 3 h' if h<3 else '3 à 9 h' if h<9 else '9 à 24 h' if h<24 else 'plus de 24 h'
for x in P:
    for h,t in enumerate(map(T,x['t'])):
        e=(t-T(x['fait'])).total_seconds()/3600
        if e<0: continue
        for i,n in enumerate(x['noms']):
            s,f=x['nuage_suisse'][h][i],x['nuage_francais'][h][i]; g=[q for q in(s,f) if q is not None]
            if g and n in cam: o=proche(cam[n],t); compte(nuage,('prévision',tranche(e)),sum(g)/len(g)>=50,o); s is None or compte(nuage,('suisse seul',tranche(e)),s>=50,o); f is None or compte(nuage,('français seul',tranche(e)),f>=50,o)
            g=[q for q in(x['rafales_suisse'][h][i],x['rafales_francais'][h][i]) if q is not None]
            if g and n in M: o=rafale(n,t); [compte(vent,(l,'45 km/h',tranche(e)),q>=45,None if o is None else o>=45) for l,q in(('moyenne',sum(g)/len(g)),('modèle le plus fort',max(g)))]
for x in A:
    for t,F,S,W in x['h']:
        e=(T(t)-T(x['vu'])).total_seconds()/3600
        for n,f in zip(x['noms'],F):
            if n in cam: compte(nuage,('affiché, webcams comprises',tranche(e)),f>=50,proche(cam[n],T(t)))
print(len(P),'prévisions,',len(C),'images,',sum(map(len,M.values())),'mesures de vent')
for titre,D in (('NUAGE sur place',nuage),('RAFALES',vent)):
    print(titre)
    for k,c in sorted(D.items()): n=sum(c.values()); print('  %-55s %4d cas, justes %3d %%, fausses alertes %d, manqués %d'%(', '.join(k),n,100*c['bons']/n,c['faux'],c['manqués']))
