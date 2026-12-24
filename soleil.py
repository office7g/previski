"""Position du soleil et horizon du relief : l'ombre portée par les montagnes, connue d'avance pour toute date."""
import numpy as np, datetime as dt
from dem import alt
UTC=dt.timezone.utc; LAT,LON=45.33,6.58; KX=111320*np.cos(np.radians(LAT))
# un point tous les 60 m près de la piste, puis de plus en plus espacés, jusqu'à 28 km : le matin, la Vanoise cache un soleil très bas
PAS=np.concatenate([np.arange(60,2000,60),np.arange(2000,14000,200),np.arange(14000,28001,400)])
def sun(t):
    """Hauteur et azimut du soleil, en radians (hauteur géométrique, sans réfraction)"""
    d=(t-dt.datetime(2000,1,1,12,tzinfo=UTC)).total_seconds()/86400; g=np.radians(357.529+.98560028*d); q=280.459+.98564736*d
    L=np.radians(q+1.915*np.sin(g)+.02*np.sin(2*g)); e=np.radians(23.439); ra=np.arctan2(np.cos(e)*np.sin(L),np.cos(L)); de=np.arcsin(np.sin(e)*np.sin(L))
    st=np.radians((280.46061837+360.98564736629*d+LON)%360); h=st-ra; f=np.radians(LAT)
    return np.arcsin(np.sin(f)*np.sin(de)+np.cos(f)*np.cos(de)*np.cos(h)),np.arctan2(-np.sin(h),np.tan(de)*np.cos(f)-np.sin(f)*np.cos(h))
def horizon(lo,la,z,az,pas=PAS):
    """Hauteur angulaire du relief (radians) vue de chaque point dans la direction az ; z : altitude de l'œil"""
    r=np.full(np.shape(lo),-1.)
    for s in pas: r=np.maximum(r,np.arctan2(alt(lo+s*np.sin(az)/KX,la+s*np.cos(az)/111320)-z-s*s/1.3e7,s))
    return r
