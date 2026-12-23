"""Fond de carte : relief ombré -> site/relief.jpg"""
import numpy as np; from PIL import Image; from dem import D,px,x0,y0
import os; H=os.path.dirname(os.path.abspath(__file__))
(a,b),(c,d)=px(6.46,45.445),px(6.70,45.235); a,c=[int(v-x0*256) for v in(a,c)]; b,d=[int(v-y0*256) for v in(b,d)]
gy,gx=np.gradient(D,27.); n=np.sqrt(gx**2+gy**2+1); s=np.clip((-gx*-.6+-gy*-.6*1+.75)/n/1.13,0,1)[b:d,a:c]; e=np.clip((D[b:d,a:c]-600)/2400,0,1)
lo=np.array([38,74,128.]); hi=np.array([250,252,255.]); f=np.clip(.12+.95*s*(.55+.45*e),0,1)[...,None]
im=Image.fromarray((lo+(hi-lo)*f).astype('u1')).resize((1000,int(1000*(d-b)/(c-a))),Image.LANCZOS); im.save(H+'/site/relief.jpg',quality=80); print(im.size)
