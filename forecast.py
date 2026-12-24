"""PreviSki : calcule site/data.json (score par sommet et par piste, heure par heure).
Modèles : MétéoSuisse ICON-CH1 (1 km) + Météo-France AROME HD (1,3 km), via le dépôt ouvert Open-Meteo sur S3.
Usage : pip install omfiles fsspec s3fs numpy pillow ; python forecast.py [dossier_sortie]"""
import numpy as np, fsspec, json, sys, os, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
from distant import ouvre
from dem import alt, D
H=os.path.dirname(os.path.abspath(__file__)); OUT=sys.argv[1] if len(sys.argv)>1 else H+'/site'
UTC=dt.timezone.utc; TZ=ZoneInfo('Europe/Paris'); now=dt.datetime.now(UTC)
ICON,ARO='meteoswiss_icon_ch1','meteofrance_arome_france_hd'
runs=json.load(open(H+'/runs.json')); som=json.load(open(H+'/sommets.json'))
FS=fsspec.filesystem('s3',anon=True)
latest=lambda m: json.load(urllib.request.urlopen(f'https://openmeteo.s3.amazonaws.com/data_spatial/{m}/latest.json',timeout=30))
def rot(lon,lat):
    p=np.radians(43);l=np.radians(np.asarray(lon)+170);f=np.radians(lat)
    return np.degrees(np.arctan2(-np.sin(l)*np.cos(f),-np.sin(p)*np.cos(f)*np.cos(l)+np.cos(p)*np.sin(f))),np.degrees(np.arcsin(np.sin(p)*np.sin(f)+np.cos(p)*np.cos(f)*np.cos(l)))
# --- points : 3 par piste, 1 par sommet, puis grille de la carte
BOX=(6.46,45.235,6.70,45.445); GX,GY=20,25
pts=[p for r in runs for p in (r['p'][0],r['p'][2],r['p'][4])]+[[s[2],s[3],s[1]] for s in som]
gl=[(BOX[0]+(i+.5)*(BOX[2]-BOX[0])/GX,BOX[3]-(j+.5)*(BOX[3]-BOX[1])/GY) for j in range(GY) for i in range(GX)]
n0=len(pts); lo=np.array([p[0] for p in pts]+[g[0] for g in gl]); la=np.array([p[1] for p in pts]+[g[1] for g in gl])
z=np.concatenate([[p[2] for p in pts],alt(lo[n0:],la[n0:])]); n1=len(lo)
rep=json.load(open(H+'/reperes.json'))  # webcams et stations : la prévision y est gardée pour être vérifiée (historique.py)
lo,la,z=[np.concatenate([q,[r[k] for r in rep]]) for q,k in ((lo,1),(la,2),(z,3))]
def ij(m):
    if m==ICON: x,y=rot(lo,la); return (x+6.46)/.01,(y+4.06)/.01
    return (lo+12)/.01,(la-37.5)/.01
class Grid:
    def __init__(s,m):
        x,y=ij(m); s.i0,s.j0=int(x.min())-1,int(y.min())-1; s.i1,s.j1=int(x.max())+3,int(y.max())+3
        x=x-s.i0; y=y-s.j0; s.i=x.astype(int); s.j=y.astype(int); s.a=x-s.i; s.b=y-s.j
    def read(s,r,v):
        A=r.get_child_by_name(v)[s.j0:s.j1,s.i0:s.i1]; return s.interp(A)
    def interp(s,A):
        i,j,a,b=s.i,s.j,s.a,s.b
        return A[j,i]*(1-a)*(1-b)+A[j,i+1]*a*(1-b)+A[j+1,i]*(1-a)*b+A[j+1,i+1]*a*b
G={m:Grid(m) for m in (ICON,ARO)}
OP=lambda p: ouvre(FS,'openmeteo/'+p)
hs={}
for m in G:
    g=G[m]; hs[m]=g.interp(OP(f'data/{m}/static/HSURF.om')[g.j0:g.j1,g.i0:g.i1].astype(float))
def load(m,run,t,vs):
    for k in range(3):
        try:
            r=OP(f'data_spatial/{m}/{run:%Y/%m/%d/%H%MZ}/{t:%Y-%m-%dT%H%M}.om'); return {v:G[m].read(r,v) for v in vs}
        except FileNotFoundError: return None
        except Exception as e: err=e
    print('échec',m,t,err); return None
P=lambda s: dt.datetime.fromisoformat(s.replace('Z','+00:00'))
li,lar=latest(ICON),latest(ARO); ri,ra=P(li['reference_time']),P(lar['reference_time'])
loc=now.astimezone(TZ); d0=(loc+dt.timedelta(minutes=30)).date() if (loc+dt.timedelta(minutes=30)).hour<17 else loc.date()+dt.timedelta(1)  # à 16 h 30 les remontées ferment : on passe à demain
want=[dt.datetime.combine(d0+dt.timedelta(d),dt.time(h),TZ).astimezone(UTC) for d in (0,1) for h in range(9,17)]
nuit=[t for k in range(1,72) if (t:=now.replace(minute=0,second=0,microsecond=0)+dt.timedelta(hours=k))<want[-1] and t not in want]  # neige qui tombe entre les heures affichées
vi=['cloud_base','cloud_cover','sunshine_duration','shortwave_radiation','relative_humidity_2m','temperature_2m','precipitation','wind_gusts_10m']
va=['cloud_cover_low','cloud_cover_mid','cloud_cover_high','relative_humidity_2m','temperature_2m','precipitation','wind_gusts_10m']
def irun(t):  # dernier run contenant cette heure (les cumuls exigent t > run)
    r=ri
    while r>=t: r-=dt.timedelta(hours=3)
    return r
def arun(t):
    r=ra
    while r>=t: r-=dt.timedelta(hours=3)
    return r
hist0=now.replace(minute=0,second=0,microsecond=0); hist=[hist0-dt.timedelta(hours=k) for k in range(72)][::-1]
with ThreadPoolExecutor(32) as ex:
    fi=[ex.submit(load,ICON,irun(t),t,vi) for t in want]; fa=[ex.submit(load,ARO,arun(t),t,va) for t in want]
    fh=[ex.submit(load,ICON,irun(t),t,['precipitation','temperature_2m']) for t in hist]
    fn=[ex.submit(load,ICON,irun(t),t,['precipitation','temperature_2m']) for t in nuit]; N=[f.result() for f in fn]
    I=[f.result() for f in fi]; A=[f.result() for f in fa]; Hh=[f.result() for f in fh]
lap=lambda T,m: T+(hs[m]-z)*.0065
sf=lambda T: np.clip((1.5-T)/1.5,0,1)
gonfle=lambda T: 1+.5*np.clip((-T-2)/8,0,1)  # cm de neige pour 1 mm d'eau : 1 près de zéro, 1,5 par grand froid (19-21/12/2026, Val Thorens : 33 cm gagnés pour 21 mm)
okh=[(t,h) for t,h in zip(hist,Hh) if h]; print('historique',len(okh),'/72 h')
if len(okh)<60: sys.exit('historique incomplet, data.json non modifié')
fr={24:0*z,72:0*z}; rain=0*z; tmx=-99+0*z
for t,h in okh:
    T=lap(h['temperature_2m'],ICON); pr=np.nan_to_num(h['precipitation']); age=(hist0-t).total_seconds()/3600
    for k in fr:
        if age<k: fr[k]=fr[k]+pr*sf(T)*gonfle(T)
    if age<48: rain=rain+pr*(1-sf(T)); tmx=np.maximum(tmx,T)
# --- soleil : position et ombre du relief (MNT 20-30 m)
def sun(t):
    d=(t-dt.datetime(2000,1,1,12,tzinfo=UTC)).total_seconds()/86400; g=np.radians(357.529+.98560028*d); q=280.459+.98564736*d
    L=np.radians(q+1.915*np.sin(g)+.02*np.sin(2*g)); e=np.radians(23.439); ra_=np.arctan2(np.cos(e)*np.sin(L),np.cos(L)); de=np.arcsin(np.sin(e)*np.sin(L))
    st=np.radians((280.46061837+360.98564736629*d+6.58)%360); h=st-ra_; f=np.radians(45.33)
    el=np.arcsin(np.sin(f)*np.sin(de)+np.cos(f)*np.cos(de)*np.cos(h)); az=np.arctan2(-np.sin(h),np.tan(de)*np.cos(f)-np.sin(f)*np.cos(h)); return el,az
# pentes nord : la neige y reste froide ; pentes sud : elle regèle
nord=np.concatenate([np.repeat([7*np.cos(np.radians(r['a'])) for r in runs],3),np.zeros(len(z)-3*len(runs))])
KX=111320*np.cos(np.radians(45.33)); zd=np.maximum(alt(lo,la),z)+3; ds=np.concatenate([np.arange(60,2000,60),np.arange(2000,14000,200)])
def lit(t):
    el,az=sun(t)
    if el<=0: return 0*z
    hz=np.max([np.arctan2(alt(lo+s*np.sin(az)/KX,la+s*np.cos(az)/111320)-zd-s*s/1.3e7*1,s) for s in ds],0); return (hz<el)*1.
tombe={}
for t,h in zip(nuit,N):
    if h: T=lap(h['temperature_2m'],ICON); tombe[t]=np.nan_to_num(h['precipitation'])*sf(T)*gonfle(T)
rows=[]; times=[]; cum=0*z; avenir=[]; brut=[]; nmod=[]
ramp=lambda x,a,b: np.clip((x-a)/(b-a),0,1)
for t,i,a in zip(want,I,A):
    if i is None and a is None: continue
    S,F,T,W,Pm,B=[],[],[],[],[],[]
    el,_=sun(t-dt.timedelta(minutes=30)); clear=max(40,1000*np.sin(max(el,0))**1.15)
    L=lit(t)
    if i:
        # soleil bas ou caché par le relief : la durée d'ensoleillement du modèle tombe à zéro même par ciel bleu, on juge alors sur les nuages
        bas=np.maximum(1-ramp(np.degrees(el),8,16),1-L); s=np.clip(i['sunshine_duration']/3600,0,1); S.append(np.maximum(s,bas*(1-.9*np.clip(np.nan_to_num(i['cloud_cover'],nan=100)/100,0,1)))); near=1-ramp(np.nan_to_num(i['cloud_base'],nan=9999)-hs[ICON],80,350)
        F.append(near*ramp(i['relative_humidity_2m'],90,99)); T.append(lap(i['temperature_2m'],ICON)); W.append(i['wind_gusts_10m']*3.6); Pm.append(i['precipitation']); B.append(np.clip(i['shortwave_radiation']/clear,0,1))
    if a:
        l,m,h=[np.clip(a['cloud_cover_'+k]/100,0,1) for k in('low','mid','high')]; s=(1-l)*(1-.95*m)*(1-.45*h); S.append(s); B.append(.25+.75*s)
        F.append(l*ramp(a['relative_humidity_2m'],93,99.5)); T.append(lap(a['temperature_2m'],ARO)); W.append(a['wind_gusts_10m']*3.6); Pm.append(a['precipitation'])
    brut.append([F[0] if i else np.nan*z,F[-1] if a else np.nan*z,W[0] if i else np.nan*z,W[-1] if a else np.nan*z]); nmod.append(len(F))
    doute=np.abs(F[0]-F[-1])*100  # écart entre les deux modèles sur le nuage
    # vent : au-delà de 35 à 50 km/h on suit le modèle le plus fort (16-23/12/2026, Boismint : 6 heures sur 12 à 60 km/h vues, au lieu de 2)
    f=np.nanmax(W,0); m=np.nanmean(W,0); W=[m+(f-m)*ramp(f,35,50)]
    S,F,T,W,Pm,B=[np.nan_to_num(np.nanmean(x,0),nan=q) for x,q in zip((S,F,T,W,Pm,B),(0,0,0,40,0,0))]
    sn=Pm*sf(T)
    for q in [q for q in tombe if q<t]: cum=cum+tombe.pop(q)
    if t>hist0: cum=cum+sn*gonfle(T)
    avenir.append(int(round(float(cum[:n0].max()))))
    fresh=fr[24]*1.0+(fr[72]-fr[24])*.6+cum
    sky=(20+25*B+55*S*(.35+.65*L))*(1-.8*F)-25*ramp(Pm,.1,2)
    snow=50+np.minimum(35,3*fresh)+10*ramp(-T,0,4)-20*ramp(T,1,6)-15*((tmx>1.5)&(T<0))*(1-ramp(fresh,2,10))-15*ramp(rain,.5,5)-12*ramp(-z,-1900,-1400)+nord
    wind=100*(1-ramp(W,30,85))-15*ramp(-T,10,20)
    rows.append([np.clip(v,0,100) for v in(sky,snow,wind)]+[S*100,F*100,L*100,T,W,sn,B*100,10*(Pm-sn),doute]); times.append(t)
R=np.array(rows)  # heure, variable, point
nr=len(runs); X=R[:,:,:nr*3].reshape(len(times),12,nr,3); pist=X.mean(-1); pist[:,7]=X[:,7].max(-1)
sm=R[:,:,nr*3:n0]; gr=R[:,:,n0:n1]
f72=np.concatenate([fr[72][:nr*3].reshape(nr,3).mean(1),fr[72][nr*3:n0]]); f24=np.concatenate([fr[24][:nr*3].reshape(nr,3).mean(1),fr[24][nr*3:n0]])
al=np.concatenate([pist,sm],2)[:,[0,1,2,3,4,5,6,7,8,10,11]]  # 9 : pluie, en dixièmes de mm par heure ; 10 : désaccord des modèles sur le nuage
out=dict(maj=now.isoformat(timespec='seconds'),icon=li['reference_time'],arome=lar['reference_time'],
 t=[t.isoformat() for t in times],v=np.rint(al).astype(int).tolist(),f72=np.rint(f72).astype(int).tolist(),f24=np.rint(f24).astype(int).tolist(),
 nm=nmod,av=avenir,  # neige attendue d'ici chaque heure, au point le mieux servi (cm)
 gx=GX,gy=GY,g=np.rint(np.stack([gr[:,3],gr[:,4],gr[:,9]],1)).astype(int).tolist())
try:
    from match import etat
    rm={}; e=etat(runs,som,rm=rm)
    if e: out['o']=e; out['r']=rm; out['om']=dt.datetime.now(UTC).isoformat(timespec='seconds')
    print('ouverture:', 'lue' if e else 'non fiable, laissée vide')
except Exception as x: print('ouverture illisible :',x)
os.makedirs(OUT,exist_ok=True); json.dump(out,open(OUT+'/data.json','w'),separators=(',',':'))
e=lambda k,m=1: [[None if np.isnan(x) else round(float(x)*m) for x in b[k][n1:]] for b in brut]
json.dump(dict(k='prevision',fait=out['maj'],icon=out['icon'],arome=out['arome'],t=out['t'],noms=[r[0] for r in rep],nuage_suisse=e(0,100),nuage_francais=e(1,100),rafales_suisse=e(2),rafales_francais=e(3),soleil=np.rint(R[:,3,n1:]).astype(int).tolist(),temp=np.rint(R[:,6,n1:]).astype(int).tolist(),neige=[[round(float(x),1) for x in q] for q in R[:,8,n1:]]),open(H+'/prevision_brute.json','w'),separators=(',',':'))
print(len(times),'heures ; run ICON',ri,'AROME',ra, os.path.getsize(OUT+'/data.json')//1024,'Ko')
if '-v' in sys.argv:
    nm=[r['n']+' ('+r['s']+')' for r in runs]+['▲'+s[0] for s in som]
    for h in (3,5,12):
        if h<len(times):
            sc=al[h,0]*.45+al[h,1]*.35+al[h,2]*.2; o=np.argsort(-sc); print(times[h].astimezone(TZ)); 
            for k in list(o[:5])+list(o[-3:])+[nr+q for q in(0,12,13,15,18,23)]: print('  %3d %-34s'%(sc[k],nm[k]),np.rint(al[h,:,k]).astype(int),'72h',round(f72[k]))
