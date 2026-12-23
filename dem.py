import numpy as np, io, math, urllib.request, os
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
Z=12
def px(lon,lat):
    n=256*2**Z; return (np.asarray(lon)+180)/360*n, (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)/2*n
W,S,E,N=6.25,45.10,6.95,45.55
x0,y0=[int(v)//256 for v in px(W,N)]; x1,y1=[int(v)//256 for v in px(E,S)]
def tile(a):
    x,y=a; u=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'
    i=np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(u,timeout=40).read())).convert('RGB')).astype(float)
    return i[...,0]*256+i[...,1]+i[...,2]/256-32768
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dem.npy')
if os.path.exists(P): D=np.load(P)
else:
    c=[(x,y) for y in range(y0,y1+1) for x in range(x0,x1+1)]
    with ThreadPoolExecutor(8) as ex: t=list(ex.map(tile,c))
    nx=x1-x0+1; D=np.vstack([np.hstack(t[i*nx:(i+1)*nx]) for i in range(y1-y0+1)]).astype('f4'); np.save(P,D)
def alt(lon,lat):
    x,y=px(lon,lat); x=x-x0*256-.5; y=y-y0*256-.5
    x=np.clip(x,0,D.shape[1]-1.001); y=np.clip(y,0,D.shape[0]-1.001); i=np.floor(x).astype(int); j=np.floor(y).astype(int); a=x-i; b=y-j
    return D[j,i]*(1-a)*(1-b)+D[j,i+1]*a*(1-b)+D[j+1,i]*(1-a)*b+D[j+1,i+1]*a*b
