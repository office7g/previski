"""Corrige la prévision 3D avec ce qui est observé (webcams, stations de vent) et la projette sur chaque sommet et chaque piste.
Interpolation optimale : une observation pèse surtout à la même altitude (110 m) et dans un rayon de 14 km, car une mer de nuages
s'étale à l'horizontale. Portées choisies en retirant chaque webcam tour à tour (23/12/2026). Écrit ciel3d.json, uniquement pour les heures proches des observations.
Usage : python assimile.py <dossier_site>"""
import json,sys,datetime as dt,numpy as np
KX,KY=78.3,111.3  # km par degré à 45,3°
LH,LZ,SB=14.,110.,.7     # portée horizontale (km), portée verticale (m), erreur du modèle
SOL={'bleu':.9,'eclaircies':.6,'voile':.45}
def observations(cams):
    """(lon,lat,alt,nuage,erreur,nom) : le point de la webcam, plus ce que son ciel dit de l'air au-dessus et au-dessous."""
    O=[]
    for c in cams:
        if c['ciel']=='nuit': continue
        v,z,b=c['vis'],c['alt'],c['ciel']=='couvert'
        def o(dz,n,e): O.append((c['lon'],c['lat'],z+dz,n,e,c['n']))
        if b and v<45: o(0,1-v/200,.1); o(60,.75,.5); o(-120,.85,.3)          # dans le nuage
        elif b: o(0,.4*(1-v/100),.12); o(350,.8,.3)                              # sous le plafond
        elif v<60: o(0,.5,.12); o(60,.12,.12); o(130,.03,.12); o(260,0,.15); o(420,0,.2); o(-150,.95,.2)  # au ras de la mer de nuages
        else:                                                                    # au-dessus, ou ciel dégagé
            for dz in (0,150,320,520): o(dz,0,.08+dz/3000)
    return O
def corr(P,Q,lh,lz): 
    d=((P[:,None,0]-Q[None,:,0])*KX)**2+((P[:,None,1]-Q[None,:,1])*KY)**2; return np.exp(-d/2/lh**2-(P[:,None,2]-Q[None,:,2])**2/2/lz**2)
def poids(P,Q,e,lh,lz): return np.linalg.solve(corr(Q,Q,lh,lz)+np.diag(e**2),corr(Q,P,lh,lz)).T
class Champ:
    def __init__(s,v): s.v=v; s.x=np.linspace(v['box'][0],v['box'][2],v['nx']); s.y=np.linspace(v['box'][1],v['box'][3],v['ny']); s.z=np.array(v['z'],float)
    def lit(s,A,P):
        r=0; f=[]
        for a,q in ((s.z,P[:,2]),(s.y,P[:,1]),(s.x,P[:,0])):
            t=np.clip((q-a[0])/(a[1]-a[0]),0,len(a)-1.001); i=t.astype(int); f.append((i,t-i))
        for k in range(8):
            w=1; ix=[]
            for d,(i,t) in enumerate(f): b=k>>d&1; ix.append(i+b); w=w*(t if b else 1-t)
            r=r+A[tuple(ix)]*w
        return r
    def points(s): z,y,x=np.meshgrid(s.z,s.y,s.x,indexing='ij'); return np.c_[x.ravel(),y.ravel(),z.ravel()]
    def clarte(s,A,P):  # part de lumière qui traverse les nuages au-dessus de chaque point
        ep=0
        for dz in range(100,1700,100): ep=ep+s.lit(A,P+[0,0,dz])*(P[:,2]+dz<=s.z[-1])*100/150
        return np.exp(-ep)
def passe(OUT,now=None):
    J=lambda n: json.load(open(f'{OUT}/{n}.json')); now=now or dt.datetime.now(dt.timezone.utc)
    d,v,w,m,pistes,som=[J(n) for n in('data','volume','webcams','mesures','pistes','sommets')]; T=lambda s: dt.datetime.fromisoformat(s)
    if v['t']!=d['t']: raise RuntimeError('volume et prévision décalés')
    age=lambda x:(now-T(x['t'])).total_seconds()/60
    cams=[c for c in w['c'] if age(c)<100]; vent=[x for x in m['vent'] if age(x)<75]
    runs=json.load(open(__file__.replace('assimile.py','runs.json'))); nr=len(runs)
    P=np.array([p for r in runs for p in (r['p'][0],r['p'][2],r['p'][4])]+[[s[2],s[3],s[1]] for s in som],float); ns=len(P)-3*nr
    moy=lambda a: np.concatenate([a[:3*nr].reshape(nr,3).mean(1),a[3*nr:]]); etale=lambda a: np.concatenate([np.repeat(a[:nr],3),a[nr:]])
    C=Champ(v); G=C.points(); O=observations(cams); out={'h':{},'cams':[c['n'] for c in cams],'maj':now.isoformat(timespec='seconds')}
    if O:
        Q=np.array([o[:3] for o in O],float); val=np.array([o[3] for o in O]); e=np.array([o[4] for o in O])/SB
        KG,KP=poids(G,Q,e,LH,LZ),poids(P,Q,e,LH,LZ); t0=max(T(c['t']) for c in cams)
        haut=[SOL[c['ciel']] for c in cams if c['ciel'] in SOL and c['vis']>=60 and c['alt']>1900]
        sur=corr(P,Q,LH,LZ); nom=[o[5] for o in O]; ap=[]
        for i in range(3*nr,len(P)):  # d'où vient l'estimation de chaque sommet
            s={}
            for k,n in enumerate(nom): s[n]=max(s.get(n,0),float(sur[i,k]))
            ap.append([n for n,x in sorted(s.items(),key=lambda a:-a[1])[:2] if x>.25])
        out['src']=ap
    if vent:
        V=np.array([[x['lon'],x['lat'],x['alt']] for x in vent],float); ev=np.full(len(V),.6); KV,KW=poids(P,V,ev,3.,300.),poids(G,V,ev,3.,300.); near=corr(V,P,1.5,200.)+1e-9; near/=near.sum(1,keepdims=True); tv=max(T(x['t']) for x in vent)
    decroit=lambda e: 0 if e<-35 else float(np.exp(-max(0,e-20)/75)) if e<=200 else 0
    for h,t in enumerate(d['t']):
        k=decroit((T(t)-t0).total_seconds()/60) if O else 0; kv=decroit((T(t)-tv).total_seconds()/60) if vent else 0
        if not k and not kv: continue
        r={}; A=np.array(v['n'][h],float)/100; B=np.array(d['v'][h],float)
        if k:
            inn=val-C.lit(A,Q); N=np.clip(A+k*(KG@inn).reshape(A.shape),0,1); r['n']=np.rint(N*100).astype(int).tolist()
            # loin des webcams, le modèle à 1 km reste la base ; plus une webcam renseigne le point, plus l'analyse 3D l'emporte
            f0=etale(B[4]/100)
            conf=np.minimum(1,corr(P,Q,LH,LZ).max(1)); an=np.clip(C.lit(A,P)+KP@inn,0,1); F=np.clip(f0+k*conf*(an-f0),0,1); S=etale(B[3]/100); c0,c1=C.clarte(A,P),C.clarte(N,P)
            cible=max(haut)*c1 if haut else S*np.minimum(1,c1/np.maximum(c0,.15))
            S=np.clip(S+k*(cible*(1-.9*F)-S),0,1); r['F']=np.rint(moy(F)*100).astype(int).tolist(); r['S']=np.rint(moy(S)*100).astype(int).tolist()
            # au-dessus de la mer de nuages : air clair ici, lumière qui passe, nuage dense plus bas
            bas=np.max([C.lit(N,P-[0,0,q]) for q in(200,350,500,700)],0); r['M']=[int(i) for i in np.where(moy(((F<.35)&(c1>.55)&(bas>.55)).astype(float))>.6)[0]]
            r['top']=toit(C,N); print(t[:16],'poids',round(k,2),'mer de nuages',r['top'])
        if kv:
            g=etale(B[7]); obs=np.array([x['raf'] for x in vent],float); W=np.maximum(0,g+kv*(KV@(obs-near@g))); r['W']=np.rint(moy(W)).astype(int).tolist()
            u,x=np.array(v['u'][h],float),np.array(v['v'][h],float); fo=np.hypot(u,x); q=np.log((np.array([y['moy'] for y in vent])+4)/(C.lit(fo,V)+4)); f=np.exp(kv*(KW@q)).reshape(u.shape); r['u']=np.rint(u*f).astype(int).tolist(); r['v']=np.rint(x*f).astype(int).tolist()
        out['h'][h]=r
    json.dump(out,open(OUT+'/ciel3d.json','w'),ensure_ascii=False,separators=(',',':')); print('correction 3D :',len(out['h']),'heures,',len(O),'points de nuage,',len(vent),'stations de vent'); return out
def toit(C,N):
    """Altitude du sommet de la mer de nuages : bas et haut de la fourchette sur le domaine, ou rien s'il n'y en a pas."""
    H=[]
    for j in range(N.shape[1]):
        for i in range(N.shape[2]):
            c=N[:,j,i]; k=np.where(c>.45)[0]
            if len(k) and k[-1]<len(c)-3: a=k[-1]; H.append(C.z[a]+(C.z[a+1]-C.z[a])*(c[a]-.45)/max(.01,c[a]-c[a+1]))
    return [round(float(q)/50)*50 for q in np.percentile(H,[15,50,85])] if len(H)>.5*N[0].size else None
if __name__=='__main__':
    o=passe(sys.argv[1]); d=json.load(open(sys.argv[1]+'/data.json')); som=json.load(open(sys.argv[1]+'/sommets.json')); n=len(d['v'][0][0])-len(som)
    for h,r in o['h'].items():
        print(d['t'][int(h)])
        for i,s in enumerate(som): print('  %-28s %d m  nuage %d->%d soleil %d->%d rafales %d->%s %s %s'%(s[0],s[1],d['v'][int(h)][4][n+i],r['F'][n+i],d['v'][int(h)][3][n+i],r['S'][n+i],d['v'][int(h)][7][n+i],r.get('W',{n+i:'='})[n+i],'AU-DESSUS' if n+i in r['M'] else '',o['src'][i]))
        break
