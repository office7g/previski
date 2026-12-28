"""Deux choses tirées de 149 jours d'archives (décembre 2025 à mars 2026, puis décembre 2026) : images de six webcams face aux prévisions des mêmes heures.
1. creneau : les deux heures de suite les plus ensoleillées du jour, affichées en tête de page.
2. previsions : une correction apprise du soleil à 1, 2 et 3 h (gradient boosting, 11 traits, arbres dans apprise.json, lus ici avec numpy seul).
   Pas affichée, seulement notée dans l'historique : sur les archives l'écart baisse (0,102 -> 0,093 à 2 h), mais avec les prévisions vraiment publiées
   du 22 au 28/12/2026 elle ne fait pas mieux que le calcul en ligne (0,136 et 0,137 à 2 h, 0,136 et 0,146 à 3 h, écart non prouvé). À rejuger avec plus de jours."""
import datetime as dt,json,os,urllib.request,numpy as np
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
H=os.path.dirname(os.path.abspath(__file__)); PZ=ZoneInfo('Europe/Paris')
CAMS=('La Saulire','Mont Vallon','Cime Caron','Roc de Fer','Les Chenus','Boismint'); MODELES=('meteoswiss_icon_ch1','italia_meteo_arpae_icon_2i','knmi_harmonie_arome_europe','ukmo_global_deterministic_10km')
MARGE=.03  # part de soleil à gagner pour remettre le départ à plus tard
def arbres(A,x):
    s=A['base']
    for F,S,G,D,V in A['arbres']:   # trait (-1 : feuille), seuil, gauche, droite, valeur
        i=0
        while F[i]>=0: i=G[i] if x[F[i]]<=S[i] else D[i]
        s+=V[i]
    return s
def vu(cams,now):
    """Part de soleil vue maintenant par les six webcams de l'apprentissage, ou None s'il en manque trop. À lire avant toute correction par les voisines."""
    from assimile import lumiere,soleil; R=[]
    for c in cams:
        if c['n'] in CAMS and c['ciel']!='nuit' and -5<=(now-dt.datetime.fromisoformat(c['t'])).total_seconds()/60<=40:
            y=.05 if c['vis']<60 else lumiere(c); R.append(soleil(c) if y is None else y)
    return float(np.mean(R)) if len(R)>=3 else None
def serie(en):
    """[(instant, valeur de chaque modèle ou None)] pour les heures de modeles.json"""
    return [(dt.datetime.fromisoformat(t),None if m is None else [m[k] for k in MODELES]) for t,m in zip(en['t'],en['m'])]
def previsions(en,cams,now,garde,A=None):
    """Par heure : (soleil moyen du domaine attendu, correction à ajouter au calcul habituel). None si les modèles manquent."""
    A=A or json.load(open(H+'/apprise.json')); S=serie(en); n=vu(cams,now); out=[]
    ok=[(t,m) for t,m in S if m and None not in m]; m0=None
    if n is not None and ok:  # ce que les modèles disent de maintenant
        a=[x for x in ok if x[0]<=now]; b=[x for x in ok if x[0]>now]; u,w=(a[-1] if a else None),(b[0] if b else None)
        if u and w and (w[0]-u[0]).total_seconds()<=3600: f=(now-u[0]).total_seconds()/3600; m0=[p*(1-f)+q*f for p,q in zip(u[1],w[1])]
        else: v=min((x for x in (u,w) if x),key=lambda x:abs((x[0]-now).total_seconds())); m0=v[1] if abs((v[0]-now).total_seconds())<=2100 else None
    for t,m in S:
        if not m or None in m: out.append(None); continue
        e=(t-now).total_seconds()/3600; b=float(np.mean(m))
        if n is None or m0 is None or not -.6<e<=4: out.append((b,0.)); continue
        h=t.astimezone(PZ).hour; m1=float(np.mean(m0))
        def ecart(L):  # à L heures juste, comme à l'apprentissage
            g=garde(60*L); q=(1-g)*b+g*n; x=[L,h,n,b,m1,b-m1,n-m1,float(np.std(m)),min(m),max(m),q]; return min(1,max(0,q+arbres(A,x)))-q
        L=min(3,max(1,e)); l=int(L); d=ecart(l)*(1-L+l)+(ecart(l+1)*(L-l) if L>l else 0); d*=min(1,max(0,(e-.25)/.75))*min(1,max(0,4-e))   # rien pour l'heure en cours, et s'efface après 3 h
        g=garde(60*e); out.append((min(1,max(0,(1-g)*b+g*n+d)),d))
    return out
PAS=(3,12,1,6)
def derniers(): return {m:json.load(urllib.request.urlopen(f'https://openmeteo.s3.amazonaws.com/data_spatial/{m}/latest.json',timeout=30))['reference_time'] for m in MODELES}
def modeles(temps,runs):
    """Soleil de chaque modèle, moyenne des six webcams de l'apprentissage, calculé comme pour apprendre -> modeles.json"""
    import fsspec; from distant import ouvre; from ensemble import ij,clair; from webcams import LIEU
    L=[v for v in LIEU.values() if v[0] in CAMS]; lo,la=np.array([v[1] for v in L]),np.array([v[2] for v in L]); fs=fsspec.filesystem('s3',anon=True)
    def un(a):
        (m,pas),t=a; t=dt.datetime.fromisoformat(t).astimezone(dt.timezone.utc); r=dt.datetime.fromisoformat(runs[m].replace('Z','+00:00')); x,y=((lo+180)/.140625,(la+90)/.09375) if m.startswith('ukmo') else ij(m,lo,la)
        while r>=t: r-=dt.timedelta(hours=pas)
        i0,j0=int(x.min())-1,int(y.min())-1; x,y=x-i0,y-j0; i,j=x.astype(int),y.astype(int); p,q=x-i,y-j; v={}
        try:
            f=ouvre(fs,f'openmeteo/data_spatial/{m}/{r:%Y/%m/%d/%H%MZ}/{t:%Y-%m-%dT%H%M}.om')
            for n in('shortwave_radiation' if m.startswith('knmi') else 'direct_radiation','cloud_cover_low','cloud_cover_mid','cloud_cover_high'):
                A=f.get_child_by_name(n)[j0:j0+int(j.max())+2,i0:i0+int(i.max())+2]; v[n]=A[j,i]*(1-p)*(1-q)+A[j,i+1]*p*(1-q)+A[j+1,i]*(1-p)*q+A[j+1,i+1]*p*q
        except Exception as e: print('apprise, modèle absent',m,t,repr(e)[:80]); return None
        cd,cg,el=clair(t); k=float(np.clip((el-4)/8,0,1)); N=(1-.95*np.clip(v['cloud_cover_mid']/100,0,1))*(1-.45*np.clip(v['cloud_cover_high']/100,0,1))*(1-.5*np.clip(np.nan_to_num(v['cloud_cover_low'])/100,0,1))
        R=np.clip(v['direct_radiation']/cd,0,1) if 'direct_radiation' in v else np.clip((v['shortwave_radiation']/cg-.25)/.6,0,1); z=float(((N+k*R)/(1+k)).mean()); return round(z,4) if np.isfinite(z) else None
    with ThreadPoolExecutor(16) as ex: V=list(ex.map(un,[(a,t) for t in temps for a in zip(MODELES,PAS)]))
    return dict(t=list(temps),run=runs,m=[dict(zip(MODELES,V[4*k:4*k+4])) for k in range(len(temps))])
def creneau(temps,soleil,now,avant=None):
    """Par jour, les deux heures de suite les plus ensoleillées entre 10 h et 17 h. Les modèles se trompent souvent sur la quantité de soleil, bien moins sur
    l'ordre des heures : 67 jours changeants, 62 de soleil sur 100 dans ce créneau, 53 au hasard, 70 au mieux ;
    du 22 au 28/12/2026 avec les prévisions publiées à 8 h 05 : 70, contre 58 et 77.
    avant : réponse du passage précédent, gardée tant qu'une autre ne fait pas mieux d'au moins MARGE."""
    J={}
    for t,s in zip(temps,soleil):
        l=dt.datetime.fromisoformat(t).astimezone(PZ)
        if s is not None: J.setdefault(l.date().isoformat(),{})[l.hour]=s
    out={}; loc=now.astimezone(PZ)
    for j,s in J.items():
        C={h:(s[h]+s[h+1])/2 for h in range(10,16) if h in s and h+1 in s and (j!=loc.date().isoformat() or loc.hour+loc.minute/60<h+1)}
        if not C: continue
        m=max(C.values()); h=min(k for k,x in C.items() if x>=m-MARGE); a=(avant or {}).get(j)
        if a and a['h'] in C and C[a['h']]>=m-MARGE: h=a['h']
        tous=[s[k] for k in range(10,17) if k in s]; out[j]=dict(h=h,s=round(100*C[h]),moy=round(100*float(np.mean(tous))),min=round(100*min(tous)))
    return out
