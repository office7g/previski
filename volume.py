"""Prévision en 3D : humidité, température et vent d'AROME 2,5 km par niveau de pression, ramenés sur des altitudes fixes.
Écrit volume.json : nuage (0 à 100), vent (u, v en km/h) pour chaque heure, altitude, latitude, longitude."""
import numpy as np, fsspec, json, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor
from distant import ouvre
M='meteofrance_arome_france0025'; NIV=[900,850,800,750,700,650,600]; ALT=np.arange(1200,3700,150)
BOX=(6.46,45.235,6.70,45.445); NX,NY=11,10; PAS=.025
LON=np.linspace(BOX[0],BOX[2],NX); LAT=np.linspace(BOX[1],BOX[3],NY)
X,Y=np.meshgrid((LON+12)/PAS,(LAT-37.5)/PAS); I0,J0=int(X.min()),int(Y.min()); I1,J1=int(X.max())+2,int(Y.max())+2
def _interp(A):
    x,y=X-I0,Y-J0; i,j=x.astype(int),y.astype(int); a,b=x-i,y-j
    return A[j,i]*(1-a)*(1-b)+A[j,i+1]*a*(1-b)+A[j+1,i]*(1-a)*b+A[j+1,i+1]*a*b
def nuage(rh):  # part de ciel nuageux selon l'humidité, calée sur les nuages bas d'AROME (écart type 0,15)
    return np.clip((rh-78)/22,0,1)**2
def heure(fs,run,t):
    r=run
    while r>=t: r-=dt.timedelta(hours=3)
    for _ in range(3):
        try:
            f=ouvre(fs,f'openmeteo/data_spatial/{M}/{r:%Y/%m/%d/%H%MZ}/{t:%Y-%m-%dT%H%M}.om')
            g=lambda v:np.array([_interp(f.get_child_by_name(f'{v}_{p}hPa')[J0:J1,I0:I1]) for p in NIV])
            z,rh,u,v=g('geopotential_height'),g('relative_humidity'),g('wind_u_component'),g('wind_v_component')
            on=lambda A:np.array([[np.interp(ALT,z[:,j,i],A[:,j,i]) for i in range(NX)] for j in range(NY)]).transpose(2,0,1)
            return on(rh),on(u)*3.6,on(v)*3.6
        except FileNotFoundError: return None
        except Exception as e: err=e
    print('volume illisible',t,err)
def calcule(temps):
    l=json.load(urllib.request.urlopen(f'https://openmeteo.s3.amazonaws.com/data_spatial/{M}/latest.json',timeout=30)); run=dt.datetime.fromisoformat(l['reference_time'].replace('Z','+00:00'))
    fs=fsspec.filesystem('s3',anon=True); T=[dt.datetime.fromisoformat(t) for t in temps]
    with ThreadPoolExecutor(18) as ex: R=list(ex.map(lambda t:heure(fs,run,t),T))
    if any(r is None for r in R): raise RuntimeError('heure manquante dans le volume')
    rh,u,v=[np.array([r[k] for r in R]) for k in range(3)]; e=lambda a:np.rint(a).astype(int).tolist()
    return dict(run=l['reference_time'],t=list(temps),box=BOX,z=ALT.tolist(),nx=NX,ny=NY,n=e(nuage(rh)*100),u=e(u),v=e(v)),rh
def ecrit(temps,p):
    o,rh=calcule(temps); json.dump(o,open(p,'w'),separators=(',',':')); return o,rh
if __name__=='__main__':
    import sys; d=json.load(open(sys.argv[1]+'/data.json')); o,rh=ecrit(d['t'],sys.argv[1]+'/volume.json')
    for h in range(len(d['t'])): print(d['t'][h][:16],'humidité par altitude',dict(zip(ALT.tolist(),rh[h].mean((1,2)).round().astype(int).tolist())))
