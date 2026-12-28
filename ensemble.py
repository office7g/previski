"""Part du soleil direct qui arrive au sol selon cinq modèles gratuits, moyennés -> ensemble.json.
Choisis sur neuf jours rejoués (16 au 24/12/2026, 19 webcams) : à 2 et 3 h l'écart moyen tombe de 0,35 pour l'ancien calcul à 0,22.
C'est le rayonnement direct prévu, plutôt que l'empilement des couches de nuages, qui fait l'essentiel du gain.
MétéoSuisse ICON-CH1, DWD ICON-D2, ItaliaMeteo ICON-2I, KNMI HARMONIE, Met Office 10 km, via le dépôt ouvert Open-Meteo sur S3.
Le modèle britannique est ajouté le 28/12/2026 : sur 141 jours d'hiver, face à trois modèles seulement, écart 0,108 -> 0,102 à 2 h et 0,121 -> 0,112 à 3 h ;
avec les prévisions vraiment publiées du 22 au 28/12, face aux quatre : 0,137 -> 0,132 et 0,146 -> 0,138."""
import datetime as dt,json,os,urllib.request,numpy as np
from concurrent.futures import ThreadPoolExecutor
from distant import ouvre
from soleil import sun
H=os.path.dirname(os.path.abspath(__file__)); BOX=(6.46,45.235,6.70,45.445); GX,GY=20,25  # même grille que data.json
NU=['cloud_cover_mid','cloud_cover_high','cloud_cover_low']
M={'meteoswiss_icon_ch1':(3,['direct_radiation']+NU),'dwd_icon_d2_native':(3,['direct_radiation']+NU),'italia_meteo_arpae_icon_2i':(12,['direct_radiation']+NU),'knmi_harmonie_arome_europe':(1,['shortwave_radiation']),'ukmo_global_deterministic_10km':(6,['direct_radiation']+NU)}
D2='dwd_icon_d2_native'
def tourne(lon,lat,pole,lon0):  # longitude et latitude sur une grille tournée
    p=np.radians(pole); l=np.radians(np.asarray(lon)-lon0); f=np.radians(lat)
    return np.degrees(np.arctan2(np.sin(l)*np.cos(f),np.sin(p)*np.cos(f)*np.cos(l)+np.cos(p)*np.sin(f))),np.degrees(np.arcsin(np.sin(p)*np.sin(f)-np.cos(p)*np.cos(f)*np.cos(l)))
def ij(m,lo,la):
    if m=='meteoswiss_icon_ch1': x,y=tourne(lo,la,43,10); return (x+6.46)/.01,(y+4.06)/.01
    if m=='knmi_harmonie_arome_europe': x,y=tourne(lo,la,35,-8); return (x+13.5)/.05,(y+13.6)/.05
    if m=='ukmo_global_deterministic_10km': return (lo+180)/.140625,(la+90)/.09375
    return (lo-3)/.025,(la-33.7)/.02
def points():
    runs=json.load(open(H+'/runs.json')); som=json.load(open(H+'/sommets.json'))
    P=[r['p'][2] for r in runs]+[[s[2],s[3]] for s in som]+[(BOX[0]+(i+.5)*(BOX[2]-BOX[0])/GX,BOX[3]-(j+.5)*(BOX[3]-BOX[1])/GY) for j in range(GY) for i in range(GX)]
    return np.array([p[0] for p in P],float),np.array([p[1] for p in P],float),len(runs)+len(som)
def clair(t):
    """Rayonnement au sol par ciel clair, direct et total, au milieu de l'heure qui finit à t (altitude 2 400 m), et hauteur du soleil."""
    el=max(sun(t-dt.timedelta(minutes=30))[0],.02); s=np.sin(el); am=1/(s+.50572*(np.degrees(el)+6.07995)**-1.6364)
    return max(1361*(.664*.7**(am**.678)+.336)*s,15),max(1000*s**1.15,40),np.degrees(el)
def derniers(): return {m:json.load(urllib.request.urlopen(f'https://openmeteo.s3.amazonaws.com/data_spatial/{m}/latest.json',timeout=30))['reference_time'] for m in M}
def calcule(temps,runs,lo,la):
    """[heure][point], de 0 à 1 ; NaN si moins de deux modèles ont répondu."""
    import fsspec
    fs=fsspec.filesystem('s3',anon=True); c=ouvre(fs,f'openmeteo/data/{D2}/static/coordinates.om'); cla,clo=[c.get_child_by_name(q)[:].ravel() for q in('lat','lon')]
    I=np.where((abs(cla-np.mean(la))<.3)&(abs(clo-np.mean(lo))<.4))[0]; d=((clo[I][None]-lo[:,None])*78.3)**2+((cla[I][None]-la[:,None])*111.3)**2; k=np.argsort(d,1)[:,:3]; w=1/(np.take_along_axis(d,k,1)+.5); w/=w.sum(1,keepdims=True); lus=np.unique(I[k])
    # la grille d'origine du modèle allemand n'est pas rangée par latitude : on lit les mailles utiles par paquets voisins
    B=np.split(lus,np.where(np.diff(lus)>500)[0]+1); ou=np.searchsorted(lus,I[k])
    def lire(a):
        m,t=a; pas,vs=M[m]; r=dt.datetime.fromisoformat(runs[m].replace('Z','+00:00'))
        while r>=t: r-=dt.timedelta(hours=pas)
        for _ in range(3):
            try:
                f=ouvre(fs,f'openmeteo/data_spatial/{m}/{r:%Y/%m/%d/%H%MZ}/{t:%Y-%m-%dT%H%M}.om'); v={}
                for q in vs:
                    h=f.get_child_by_name(q)
                    if m==D2: z=np.concatenate([h[0:1,b[0]:b[-1]+1].ravel()[b-b[0]] for b in B]); v[q]=(z[ou]*w).sum(1); continue
                    x,y=ij(m,lo,la); i0,j0=int(x.min())-1,int(y.min())-1; A=h[j0:int(y.max())+3,i0:int(x.max())+3]; x=x-i0; y=y-j0; i,j=x.astype(int),y.astype(int); a_,b_=x-i,y-j
                    v[q]=A[j,i]*(1-a_)*(1-b_)+A[j,i+1]*a_*(1-b_)+A[j+1,i]*(1-a_)*b_+A[j+1,i+1]*a_*b_
                return v
            except FileNotFoundError: return None
            except Exception as e: err=e
        print('ensemble, échec',m,t,repr(err)[:120])
    J=[(m,t) for t in temps for m in M]
    with ThreadPoolExecutor(24) as ex: L=dict(zip(J,ex.map(lire,J)))
    out=[]
    for t in temps:
        cd,cg,el=clair(t); X,W=[],[]; n=0; p=float(np.clip((el-4)/8,0,1))  # soleil très bas : le rayonnement ne dit plus rien, on juge sur les nuages
        for m in M:
            v=L[m,t]; n+=v is not None
            if v is None: continue
            if 'direct_radiation' in v: X.append(np.clip(v['direct_radiation']/cd,0,1)); W.append(p)
            else: X.append(np.clip((v['shortwave_radiation']/cg-.25)/.6,0,1)); W.append(p)
            if NU[0] in v: X.append((1-.95*np.clip(v[NU[0]]/100,0,1))*(1-.45*np.clip(v[NU[1]]/100,0,1))*(1-.5*np.clip(v[NU[2]]/100,0,1))); W.append(1)  # nuages bas comptés à moitié : les modèles en mettent trop, mais les ignorer annonce du soleil en pleine tempête (21/12)
        out.append(np.average(X,axis=0,weights=W) if n>=2 and sum(W)>0 else np.full(len(lo),np.nan))
    return np.array(out)
def ecrit(temps,runs,p):
    lo,la,n=points(); X=calcule([dt.datetime.fromisoformat(t) for t in temps],runs,lo,la); e=lambda A:[None if np.isnan(x).any() else np.rint(x*100).astype(int).tolist() for x in A]
    o=dict(t=list(temps),run=runs,p=e(X[:,:n]),g=e(X[:,n:])); json.dump(o,open(p,'w'),separators=(',',':')); return o
