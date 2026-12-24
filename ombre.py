"""Ombre du relief, connue d'avance : refaite une fois par jour, elle ne dépend que de la date.
- ombre.json : course du soleil et, pour 3 points par piste (les mêmes que forecast.py), au soleil ou à l'ombre toutes les 5 min
- ombre3d.json : la même chose pour la carte, toutes les 10 min (même cadrage que relief3d.bin, du nord au sud)
Les heures sont des minutes depuis minuit à Paris. Les bits sont comparés à l'instant d'avant (ou exclusif) pour mieux se compresser."""
import base64,json,os,datetime as dt
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from zoneinfo import ZoneInfo
from dem import alt
from soleil import sun,horizon
H=os.path.dirname(os.path.abspath(__file__)); TZ=ZoneInfo('Europe/Paris')
M0,M1=510,1020  # de 8 h 30 à 17 h
NX,NY=240,300; O,S,E,N=6.46,45.235,6.70,45.445
def instant(jour,m): return dt.datetime.combine(jour,dt.time(m//60,m%60),TZ).astimezone(dt.timezone.utc)
def soleil(a):  # points au soleil à cet instant
    P,t=a; el,az=sun(t); return np.zeros(len(P[0]),bool) if el<=0 else horizon(*P,az)<el
def grille():
    m=lambda a:np.log(np.tan(np.pi/4+np.radians(a)/2)); im=lambda y:np.degrees(2*np.arctan(np.exp(y))-np.pi/2)
    x,y=[q.ravel() for q in np.meshgrid(np.linspace(O,E,NX),im(np.linspace(m(N),m(S),NY)))]; return x,y,alt(x,y)+3
def points():
    P=np.array([p for r in json.load(open(H+'/runs.json')) for p in (r['p'][0],r['p'][2],r['p'][4])]); return P[:,0],P[:,1],np.maximum(alt(P[:,0],P[:,1]),P[:,2])+3
def bits(P,T):
    with ProcessPoolExecutor() as ex: B=np.array(list(ex.map(soleil,[(P,t) for t in T])))
    return base64.b64encode(np.packbits(np.concatenate([B[:1],B[1:]^B[:-1]]),axis=None).tobytes()).decode()
def calcule(jour):
    """jour : date. Renvoie (ombre.json, ombre3d.json)"""
    d=jour.isoformat(); T=[instant(jour,m) for m in range(M0,M1+1,5)]; A=np.degrees([sun(t) for t in T])
    p=points(); g=grille()
    return dict(j=d,m0=M0,pas=5,n=len(p[0]),el=np.round(A[:,0],1).tolist(),az=np.round(A[:,1]%360,1).tolist(),b=bits(p,T)),dict(j=d,m0=M0,pas=10,nt=len(T[::2]),nx=NX,ny=NY,b=bits(g,T[::2]))
if __name__=='__main__':
    import sys
    for n,x in zip(('ombre.json','ombre3d.json'),calcule(dt.date.fromisoformat(sys.argv[1]) if len(sys.argv)>1 else dt.date.today())): json.dump(x,open(f'{H}/site/{n}','w'),separators=(',',':'))
