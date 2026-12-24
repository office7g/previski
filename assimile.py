"""Corrige la prévision 3D avec ce qui est observé (webcams, stations de vent) et la projette sur chaque sommet et chaque piste.
Interpolation optimale : une observation pèse surtout à la même altitude (110 m) et dans un rayon de 4 km, car une mer de nuages
s'étale à l'horizontale. Portées choisies en retirant chaque webcam tour à tour (23/12/2026). Écrit ciel3d.json, uniquement pour les heures proches des observations.
Usage : python assimile.py <dossier_site>"""
import json,sys,datetime as dt,numpy as np
KX,KY=78.3,111.3  # km par degré à 45,3°
LH,LZ,SB=4.,110.,1.     # portée horizontale (km), portée verticale (m), erreur du modèle
SOL={'bleu':.9,'eclaircies':.6,'voile':.45,'couvert':.05}
def soleil(c): return SOL[c['ciel']]*(.4 if c['vis']<45 else 1)+(.2 if c.get('sol') and c['ciel'] in('eclaircies','voile') else 0)
def plafond(c,cams,rayon=10.):
    """Altitude où placer le nuage au-dessus d'une webcam sous ciel couvert : il est plus haut que toutes les webcams voisines
    encore sous le plafond, et plus bas que la première qui en sort."""
    V=[q for q in cams if np.hypot((c['lon']-q['lon'])*KX,(c['lat']-q['lat'])*KY)<rayon]
    b=max(q['alt'] for q in V if q['ciel']=='couvert' and q['vis']>=45); H=[q['alt'] for q in V if q['ciel'] not in('couvert','nuit') and q['vis']>=60 and q['alt']>b]
    return b+(min(300,(min(H)-b)/2) if H else 300)
def vallee(cams,P,portee=10.):
    """Part de nuage à retirer (0 à 1) sous les webcams au plafond qui voient loin : le modèle remplit de nuage tout l'air
    jusqu'au fond des vallées. Portée choisie en retirant chaque webcam tour à tour (16 heures, du 19 au 23/12/2026)."""
    w=np.zeros(len(P))
    for c in cams:
        if c['ciel']=='couvert' and c['vis']>=60:
            d2=((P[:,0]-c['lon'])*KX)**2+((P[:,1]-c['lat'])*KY)**2; w=np.maximum(w,np.exp(-d2/2/portee**2)*np.clip((c['alt']-P[:,2])/150,0,1))
    return w
def observations(cams,mf=()):
    """(lon,lat,alt,nuage,erreur,nom) : le point de la webcam, plus ce que son ciel dit de l'air au-dessus et au-dessous."""
    O=[]
    for c in cams:
        if c['ciel']=='nuit': continue
        v,z,b=c['vis'],c['alt'],c['ciel']=='couvert'
        def o(dz,n,e): O.append((c['lon'],c['lat'],z+dz,n,e,c['n']))
        if b and v<45: o(0,1-v/200,.1); o(60,.75,.5); o(-120,.85,.4)               # dans le nuage
        elif b: o(0,.4*(1-v/100),.12); o(plafond(c,cams)-z,.7,.35)               # sous le plafond
        elif v<60: o(0,1-v/100,.1); o(130,.25,.35); o(260,.1,.35)                    # bord de nuage, on devine le ciel
        else:                                                                    # au-dessus, ou ciel dégagé
            n,f={'bleu':(0,.1),'eclaircies':(.25,.35),'voile':(.3,.4)}[c['ciel']]
            if c['mer'] or c.get('sol') or z>2600: n,f=0,.1                       # voile de cirrus, bien plus haut que le volume
            o(0,0,.08)
            for dz in (150,320,520): o(dz,n,f+dz/3000)
    for x in mf:  # l'humidité dit si la station est dans le nuage
        if x.get('hum') is not None:  # humidité rapportée à la glace : à -10 °C, 88 % suffisent presque pour un nuage
            q=x['T']; g=np.exp(17.62*q/(243.12+q)-22.46*q/(272.62+q)) if q is not None and q<0 else 1
            O.append((x['lon'],x['lat'],x['alt'],float(np.clip((x['hum']*g-90)/10,0,1))*.9,.25,x['n']))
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
    cams=dementis([c for c in w['c'] if age(c)<100]); vent=[x for x in m['vent'] if age(x)<75]
    runs=json.load(open(__file__.replace('assimile.py','runs.json'))); nr=len(runs)
    P=np.array([p for r in runs for p in (r['p'][0],r['p'][2],r['p'][4])]+[[s[2],s[3],s[1]] for s in som],float); ns=len(P)-3*nr
    moy=lambda a: np.concatenate([a[:3*nr].reshape(nr,3).mean(1),a[3*nr:]]); etale=lambda a: np.concatenate([np.repeat(a[:nr],3),a[nr:]])
    C=Champ(v); G=C.points(); mf=[x for x in m.get('mf',[]) if age(x)<100]; vent+=[x for x in mf if x.get('raf') is not None and x.get('moy') is not None]; O=observations(cams,mf); out={'t':d['t'],'h':{},'cams':[c['n'] for c in cams],'maj':now.isoformat(timespec='seconds')}
    lim=limite(cams); tenace=bool(lim and lim['mer'] and sum(c['ciel']=='couvert' for c in cams)>=4)  # vraie nappe : au moins 4 webcams dessous ou dedans
    if O and any(c['ciel']!='nuit' for c in cams):
        Q=np.array([o[:3] for o in O],float); val=np.array([o[3] for o in O]); e=np.array([o[4] for o in O])/SB
        vide=vallee(cams,G).reshape(len(C.z),v['ny'],v['nx']); KG,KP=poids(G,Q,e,LH,LZ),poids(P,Q,e,LH,LZ); t0=max(T(c['t']) for c in cams+mf)
        jour=[c for c in cams if c['ciel'] in SOL]; Q1=np.array([[c['lon'],c['lat'],c['alt']] for c in jour],float); os_=np.array([soleil(c) for c in jour])
        KS=poids(P,Q1,np.full(len(jour),.25),5.,250.); vs=corr(Q1,P,2.,150.)+1e-9; vs/=vs.sum(1,keepdims=True)
        sur=corr(P,Q,LH,LZ); nom=[o[5] for o in O]; ap=[]
        for i in range(3*nr,len(P)):  # d'où vient l'estimation de chaque sommet
            s={}
            for k,n in enumerate(nom): s[n]=max(s.get(n,0),float(sur[i,k]))
            ap.append([n for n,x in sorted(s.items(),key=lambda a:-a[1])[:2] if x>.25])
        out['src']=ap
    if vent:
        V=np.array([[x['lon'],x['lat'],x['alt']] for x in vent],float); ev=np.full(len(V),.6); near=corr(V,P,1.5,200.)+1e-9; near/=near.sum(1,keepdims=True); tv=max(T(x['t']) for x in vent)
        # anémomètre posé sur un sommet : on le compare au vent prévu pour ce sommet, pas à la moyenne des pistes alentour, plus abritées
        # (La Masse, 24/12/2026 : 20 à 25 km/h de trop alors que la mesure était là)
        for j,x in enumerate(vent):
            q=np.hypot((P[3*nr:,0]-x['lon'])*KX,(P[3*nr:,1]-x['lat'])*KY); i=int(np.argmin(q))
            if q[i]<.7 and abs(P[3*nr+i,2]-x['alt'])<60: near[j]=0; near[j,3*nr+i]=1; ev[j]=.4
        KV,KW=poids(P,V,ev,3.,300.),poids(G,V,ev,3.,300.)
    tp=[x for x in mf if x.get('T') is not None]
    if tp:
        VT=np.array([[x['lon'],x['lat'],x['alt']] for x in tp],float); KT=poids(P,VT,np.full(len(tp),.5),12.,500.); tt=max(T(x['t']) for x in tp)
        pt=corr(VT,P,4.,300.)+1e-12; pt/=pt.sum(1,keepdims=True)
    out['clair']=lim
    from dem import alt
    sol=alt(G[:,0],G[:,1]).reshape(len(C.z),v['ny'],v['nx'])<G[:,2].reshape(len(C.z),v['ny'],v['nx']); profil=lambda A:[round(float(a[s].mean())*100) if s.any() else 0 for a,s in zip(A,sol)]; out['z']=v['z']
    EXPO=np.concatenate([np.tile([.9,.6,.4],nr),[1.5 if s[0]=='Pointe de la Masse' else 1.2 for s in som]])  # La Masse, seule crête avec un anémomètre : 1,2 manquait près d'une heure de vent fort sur deux
    # durée de vie d'une correction, réglée sur le passé (16 au 23/12/2026) : une mer de nuages sous un ciel dégagé tient des heures alors que
    # les modèles la dissipent trop tôt ; les autres nuages changent vite, et les garder plus longtemps fait plus d'erreurs
    decroit=lambda e,tau=75: 0 if e<-35 else float(np.exp(-max(0,e-20)/tau)) if e<=(200 if tau==75 else 600) else 0
    for h,t in enumerate(d['t']):
        k=decroit((T(t)-t0).total_seconds()/60,480 if tenace else 75) if 'src' in out else 0; kv=decroit((T(t)-tv).total_seconds()/60,180) if vent else 0
        kt=decroit((T(t)-tt).total_seconds()/60) if tp else 0
        r={}; A=np.array(v['n'][h],float)/100; B=np.array(d['v'][h],float)
        r['p']=profil(A)  # part de nuage par altitude, pour la coupe
        if k:
            A=A*(1-k*vide)
            inn=val-C.lit(A,Q); N=np.clip(A+k*(KG@inn).reshape(A.shape),0,1); r['n']=np.rint(N*100).astype(int).tolist(); r['p']=profil(N)
            # loin des webcams, le modèle à 1 km reste la base ; plus une webcam renseigne le point, plus l'analyse 3D l'emporte
            f0=etale(B[4]/100)
            conf=np.minimum(1,corr(P,Q,LH,LZ).max(1)); an=np.clip(C.lit(A,P)+KP@inn,0,1); F=np.clip(f0+k*conf*(an-f0),0,1); r['C']=np.rint(moy(k*conf)*100).astype(int).tolist(); S=etale(B[3]/100); c1=C.clarte(N,P)
            S=np.clip(np.minimum(S+k*(KS@(os_-vs@S)),1.1-F),0,1); r['F']=np.rint(moy(F)*100).astype(int).tolist(); r['S']=np.rint(moy(S)*100).astype(int).tolist()
            # au-dessus de la mer de nuages : air clair ici, lumière qui passe, nuage dense plus bas
            bas=np.max([C.lit(N,P-[0,0,q]) for q in(200,350,500,700)],0); r['M']=[int(i) for i in np.where(moy(((F<.35)&(c1>.55)&(bas>.55)).astype(float))>.6)[0]]
            if lim:  # les webcams donnent la limite : rien n'est « au-dessus » plus bas qu'elle
                haut=moy(P[:,2])>=lim['alt']-20; r['M']=[i for i in r['M'] if haut[i]]
                if lim['mer']: r['M']=sorted(set(r['M'])|{int(i) for i in np.where(haut&(moy(F)<.35))[0]})
            print(t[:16],'poids',round(k,2),'toutes les webcams dégagées à partir de',lim)
        # les modèles lissent les crêtes et y sous-estiment le vent : on prend au moins celui de l'air libre à cette altitude
        # (23/12/2026 : 5 stations sur 6 à moins de 10 km/h de ce vent)
        u,x=np.array(v['u'][h],float),np.array(v['v'][h],float); fo=np.hypot(u,x); g=np.maximum(etale(B[7]),EXPO*C.lit(fo,P)); r['W']=np.rint(np.concatenate([g[:3*nr].reshape(nr,3).max(1),g[3*nr:]])).astype(int).tolist()
        if kv:
            obs=np.array([x['raf'] for x in vent],float); W=np.maximum(0,g+kv*(KV@(obs-near@g))); r['W']=np.rint(np.concatenate([W[:3*nr].reshape(nr,3).max(1),W[3*nr:]])).astype(int).tolist()
            q=np.log((np.array([y['moy'] for y in vent])+4)/(C.lit(fo,V)+4)); f=np.exp(kv*(KW@q)).reshape(u.shape); r['u']=np.rint(u*f).astype(int).tolist(); r['v']=np.rint(x*f).astype(int).tolist()
        if kt:  # température : écart au modèle, ramené à l'altitude de la station (6,5 degrés par km)
            t2=etale(B[6]); ec=np.array([x['T'] for x in tp])-(pt@(t2+P[:,2]*.0065)-VT[:,2]*.0065); r['T']=np.rint(moy(t2+kt*(KT@ec))).astype(int).tolist()
            if h==min(int(q) for q in list(out['h'])+[h]): print('écart de température mesuré - prévu :',{x['n']:round(float(q),1) for x,q in zip(tp,ec)})
        out['h'][h]=r
    json.dump(out,open(OUT+'/ciel3d.json','w'),ensure_ascii=False,separators=(',',':')); print('correction 3D :',len(out['h']),'heures,',len(O),'points de nuage,',len(vent),'stations de vent'); return out
def dementis(cams,rayon=8.):
    """Plafond bas lu à tort sous un voile épais : une webcam voisine, à la même hauteur ou un peu plus basse (200 m au plus), voit
    loin sous un ciel haut. Le nuage gris est donc au-dessus des sommets."""
    haut=lambda c: any(q['ciel'] not in('couvert','nuit') and q['vis']>=60 and -200<=q['alt']-c['alt']<=50 and np.hypot((c['lon']-q['lon'])*KX,(c['lat']-q['lat'])*KY)<rayon for q in cams)
    return [dict(c,ciel='voile') if c['ciel']=='couvert' and c['vis']>=60 and haut(c) else c for c in cams]
def limite(cams):
    """Altitude à partir de laquelle toutes les webcams sont dégagées, s'il y en a au moins trois et si une plus basse ne l'est pas."""
    L=sorted((c for c in cams if c['ciel']!='nuit'),key=lambda c:-c['alt']); H=[]
    for c in L:
        if c['vis']<75 or c['ciel']=='couvert': break
        H.append(c)
    if len(H)<3 or len(H)==len(L): return None
    return dict(alt=H[-1]['alt'],n=len(H),mer=any(c['mer'] for c in H),t=min(c['t'] for c in H))
if __name__=='__main__':
    o=passe(sys.argv[1]); d=json.load(open(sys.argv[1]+'/data.json')); som=json.load(open(sys.argv[1]+'/sommets.json')); n=len(d['v'][0][0])-len(som)
    for h,r in o['h'].items():
        if 'F' not in r: continue
        print(d['t'][int(h)])
        for i,s in enumerate(som): print('  %-28s %d m  nuage %d->%d soleil %d->%d rafales %d->%s %s %s'%(s[0],s[1],d['v'][int(h)][4][n+i],r['F'][n+i],d['v'][int(h)][3][n+i],r['S'][n+i],d['v'][int(h)][7][n+i],r.get('W',{n+i:'='})[n+i],'AU-DESSUS' if n+i in r['M'] else '',o['src'][i]))
        break
