"""Altitudes pour la carte 3D -> site/relief3d.bin (160 x 200, entiers 16 bits, du nord au sud ; même cadrage que relief.jpg)"""
import numpy as np,os; from dem import alt
NX,NY=160,200; O,S,E,N=6.46,45.235,6.70,45.445
m=lambda a:np.log(np.tan(np.pi/4+np.radians(a)/2)); im=lambda y:np.degrees(2*np.arctan(np.exp(y))-np.pi/2)
x,y=np.meshgrid(np.linspace(O,E,NX),im(np.linspace(m(N),m(S),NY)))
a=np.rint(np.max([alt(x+i*.0004,y+j*.0003) for i in(-1,0,1) for j in(-1,0,1)],0)*.5+alt(x,y)*.5).astype('<u2'); p=os.path.dirname(os.path.abspath(__file__))+'/site/relief3d.bin'
a.tofile(p); print(a.min(),a.max(),os.path.getsize(p))
