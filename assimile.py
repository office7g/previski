"""Corrige la prévision 3D avec ce qui est observé (webcams, stations de vent) et la projette sur chaque sommet et chaque piste.
Interpolation optimale : une observation pèse surtout à la même altitude (110 m) et dans un rayon de 4 km, car une mer de nuages
s'étale à l'horizontale. Portées choisies en retirant chaque webcam tour à tour (23/12/2026). Écrit ciel3d.json, uniquement pour les heures proches des observations.
Usage : python assimile.py <dossier_site>"""
import base64,json,sys,datetime as dt,numpy as np
KX,KY=78.3,111.3  # km par degré à 45,3°
LH,LZ,SB=4.,110.,1.     # portée horizontale (km), portée verticale (m), erreur du modèle
SOL={'bleu':.9,'eclaircies':.6,'voile':.45,'couvert':.05}
def soleil(c):
    s=SOL[c['ciel']]*(.4 if c['vis']<45 else 1)+(.2 if c.get('sol') and c['ciel'] in('eclaircies','voile') else 0)
    # les ombres sur la neige disent mieux que le ciel si le soleil passe (24/12/2026 : nettes à 11 h et 14 h, presque effacées à 12 h et 13 h)
    if c.get('lum')=='plate' and c['ciel']=='eclaircies' and not c.get('abri'): s=min(s,.5)   # aucune ombre alors que le soleil devrait donner : pas « soleil »
    return max(s,.8) if c.get('lum')=='franche' and c['ciel']!='couvert' else min(s,.4) if c.get('lum')=='voilee' else s
# part du soleil direct qui arrive au sol d'après une webcam, ou None si on ne peut pas savoir
def lumiere(c):
    if c['ciel']=='nuit' or c['vis']<60: return None
    if c.get('lum')=='franche': return .95
    if c.get('lum')=='voilee': return .35
    if c['ciel']=='couvert': return .1
    # à l'ombre d'une montagne sous un ciel partagé, rien ne dit si le soleil passe ailleurs : la compter ensoleillée se trompait (16 au 24/12/2026 :
    # écart 0,071 -> 0,053 à 9 h et 10 h sur les webcams au soleil, 0,154 -> 0,139 une heure après)
    if c.get('abri') and c['ciel']=='eclaircies': return None
    return None if c.get('lum')=='plate' else {'bleu':.95,'eclaircies':.8,'voile':.4}[c['ciel']]
def abri(cams):
    """Une webcam déjà à l'ombre d'une montagne ne peut pas voir d'ombres nettes : ni de soleil au sol : on oublie alors ce qu'elle dit de la lumière."""
    from dem import alt; from soleil import sun,horizon; R=[]
    for c in cams:
        el,az=sun(dt.datetime.fromisoformat(c['t'])); lo,la=np.array([c['lon']]),np.array([c['lat']])
        cache=el<=0 or horizon(lo,la,np.maximum(alt(lo,la),c['alt'])+3,az)[0]>el; R.append(dict(c,abri=True,lum=c['lum'] if c.get('lum') in('franche','voilee') else None) if cache else c)
    return sales(R)
def sales(cams,rayon=8.):
    """Voile vu par une seule webcam alors que toutes ses voisines lues au même moment (3 au moins) ont un soleil franc, la moitié sous un ciel bleu :
    c'est l'objectif qui est sale. Les Chenus, 26 et 29/12/2026 : 18 images sur 20 corrigées ; aucune des 33 du 25/12, jour de vrai voile."""
    def sale(c):
        if c.get('lum')!='voilee' or c['ciel'] in('couvert','nuit'): return False
        V=[q for q in cams if q is not c and q.get('lum') and np.hypot((c['lon']-q['lon'])*KX,(c['lat']-q['lat'])*KY)<rayon and abs((dt.datetime.fromisoformat(q['t'])-dt.datetime.fromisoformat(c['t'])).total_seconds())<=2400]
        return len(V)>=3 and all(q['lum']=='franche' for q in V) and 2*sum(q['ciel']=='bleu' for q in V)>=len(V)
    return [dict(c,lum='franche') if sale(c) else c for c in cams]
def garde(e):
    """Poids de la lumière vue par les webcams face aux modèles (ensemble.py), selon l'âge en minutes. Neuf jours rejoués (16 au 24/12/2026), webcam
    testée cachée, écart moyen sur la part de soleil : 0,19 à 1 h, 0,22 à 2 h, 0,23 à 3 h (avant ce jour : 0,32, 0,34 et 0,35). Essayé sans gain :
    moyenne ou tendance des images de la dernière heure, webcams à 20-100 km dans le sens du vent, AROME 15 min, satellite (il confond neige et nuages)."""
    return float(np.interp(e,[-35,20,60,120,180,240],[1,1,.9,.3,.1,0])) if e>=-35 else 0
def proches(P,cams,val,lh=4.,lz=300.):
    """Moyenne des webcams, surtout les plus proches en distance et en altitude."""
    w=corr(P,np.array([[c['lon'],c['lat'],c['alt']] for c in cams],float),lh,lz)+1e-6; return w@val/w.sum(1)
EX,EY=60,75  # grille de l'ombre des nuages, même cadrage que relief3d.bin, du nord au sud
class Ombre:
    """Part du soleil direct (0 à 1) qui arrive au sol, montagnes mises à part : les nuages entre les sommets sont suivis en 3D vers le soleil,
    ceux plus hauts que les sommets viennent des modèles, corrigés par la lumière vue sur les webcams."""
    def __init__(s,C,d,cams):
        from dem import alt; from soleil import sun,KX as MX; s.sun,s.MX=sun,MX
        m=lambda a:np.log(np.tan(np.pi/4+np.radians(a)/2)); O,S,E,N=C.v['box']; x,y=np.meshgrid(np.linspace(O,E,EX),np.degrees(2*np.arctan(np.exp(np.linspace(m(N),m(S),EY)))-np.pi/2))
        s.C=C; s.box=(O,S,E,N); s.d=d; s.P=np.c_[x.ravel(),y.ravel(),alt(x,y).ravel()+3]; s.obs(cams)
    def obs(s,cams):
        s.c=[c for c in cams if lumiere(c) is not None]; s.q=np.array([[c['lon'],c['lat'],c['alt']+3] for c in s.c],float).reshape(-1,3); s.y=np.array([lumiere(c) for c in s.c])
        # un voile haut couvre tout le domaine : portée large, sans limite d'altitude (webcams cachées tour à tour, 24/12/2026)
        s.k=lambda P: poids(P*[1,1,0],s.q*[1,1,0],np.full(len(s.q),.5),12.,1e6)
    def haut(s,h,P,g=None):  # nuages au-dessus des sommets, selon les modèles
        g=np.array(s.d['gh'][h] if g is None else g,float).reshape(s.d['gy'],s.d['gx'])/100; O,S,E,N=s.box
        x=np.clip((P[:,0]-O)/(E-O)*s.d['gx']-.5,0,s.d['gx']-1.001); y=np.clip((N-P[:,1])/(N-S)*s.d['gy']-.5,0,s.d['gy']-1.001); i,j=x.astype(int),y.astype(int); a,b=x-i,y-j
        return g[j,i]*(1-a)*(1-b)+g[j,i+1]*a*(1-b)+g[j+1,i]*(1-a)*b+g[j+1,i+1]*a*b
    def bas(s,A,t,P):  # nuages entre le sol et 3 600 m, sur le chemin du soleil
        el,az=s.sun(t); el=max(el,np.radians(3)); r=0
        for dz in range(75,2400,150):
            L=dz/np.tan(el); z=P[:,2]+dz; r=r+s.C.lit(A,np.c_[P[:,0]+L*np.sin(az)/s.MX,P[:,1]+L*np.cos(az)/111320,z])*(z<=s.C.z[-1])
        return np.exp(-r*min(2,1/np.sin(el)))
    def __call__(s,h,A,t,k,P=None,g=0,ens=None):
        P=s.P if P is None else P
        if ens is not None: r=s.haut(h,P,ens); return r*(1-g)+g*proches(P,s.c,s.y) if g and len(s.c) else r
        H=s.haut(h,P)
        if k and len(s.c):  # ce que les nuages bas arrêtent déjà n'est pas compté une deuxième fois ; sous un nuage bas épais, on ne sait rien du ciel plus haut
            h0,b=s.haut(h,s.q),s.bas(A,t,s.q); H=np.clip(H+k*(s.k(P)@np.where(b>.35,np.clip(s.y/np.maximum(b,.35),0,1)-h0,0)),0,1)
        r=H*s.bas(A,t,P)
        return r*(1-g)+g*proches(P,s.c,s.y) if g and len(s.c) else r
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
            if c['mer'] or c.get('sol') or c.get('lum')=='franche' or c.get('abri') or z>2600: n,f=0,.1                       # voile de cirrus, bien plus haut que le volume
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
    try: en=J('ensemble'); en=en if en['t']==d['t'] else None
    except Exception: en=None
    age=lambda x:(now-T(x['t'])).total_seconds()/60
    cams=abri(dementis([c for c in w['c'] if age(c)<100])); vent=[x for x in m['vent'] if age(x)<75]
    runs=json.load(open(__file__.replace('assimile.py','runs.json'))); nr=len(runs)
    P=np.array([p for r in runs for p in (r['p'][0],r['p'][2],r['p'][4])]+[[s[2],s[3],s[1]] for s in som],float); ns=len(P)-3*nr
    moy=lambda a: np.concatenate([a[:3*nr].reshape(nr,3).mean(1),a[3*nr:]]); etale=lambda a: np.concatenate([np.repeat(a[:nr],3),a[nr:]])
    C=Champ(v); G=C.points(); mf=[x for x in m.get('mf',[]) if age(x)<100]; vent+=[x for x in mf if x.get('raf') is not None and x.get('moy') is not None]; O=observations(cams,mf); out={'t':d['t'],'h':{},'cams':[c['n'] for c in cams],'maj':now.isoformat(timespec='seconds')}
    lim=limite(cams); tenace=bool(lim and lim['mer'] and sum(c['ciel']=='couvert' for c in cams)>=4)  # vraie nappe : au moins 4 webcams dessous ou dedans
    if O and any(c['ciel']!='nuit' for c in cams):
        Q=np.array([o[:3] for o in O],float); val=np.array([o[3] for o in O]); e=np.array([o[4] for o in O])/SB
        vide=vallee(cams,G).reshape(len(C.z),v['ny'],v['nx']); KG,KP=poids(G,Q,e,LH,LZ),poids(P,Q,e,LH,LZ); t0=max(T(c['t']) for c in cams+mf)
        jour=[c for c in cams if c['ciel'] in SOL]; tj=max(T(c['t']) for c in jour); Q1=np.array([[c['lon'],c['lat'],c['alt']] for c in jour],float); os_=np.array([soleil(c) for c in jour])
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
    decroit=lambda e,tau=75: 0 if e<-35 else float(np.exp(-max(0,e-20)/tau)) if e<=(200 if tau<=75 else 600) else 0
    # nuage au sommet vu par les webcams : 40 min au lieu de 75 depuis le 28/12/2026 (six jours nuageux rejoués : 61 erreurs sur 411 une heure
    # avant au lieu de 75, à peine mieux à 2 et 3 h, 3 erreurs au lieu de 2 les jours clairs)
    # un voile haut passe vite : au-delà d'une heure, ce que les webcams voyaient n'aide plus (journée du 24/12/2026 rejouée)
    voile=lambda e: decroit(e,40) if e<=120 else 0
    om=Ombre(C,d,cams) if 'gh' in d else None; out['ex'],out['ey']=EX,EY; tl=max([T(c['t']) for c in om.c],default=None) if om else None
    for h,t in enumerate(d['t']):
        k=decroit((T(t)-t0).total_seconds()/60,480 if tenace else 40) if 'src' in out else 0; kv=decroit((T(t)-tv).total_seconds()/60,180) if vent else 0
        kt=decroit((T(t)-tt).total_seconds()/60) if tp else 0
        r={}; A=np.array(v['n'][h],float)/100; B=np.array(d['v'][h],float)
        em=en and not tenace and en['p'][h] or None  # vraie mer de nuages vue par les webcams : l'altitude compte plus que tout, on garde le calcul en 3D
        if em: r['S']=np.rint(np.clip(np.minimum((np.array(em)+B[3])/2,110-B[4]),0,100)).astype(int).tolist()  # note : moyenne avec l'ancien calcul, aussi juste que l'ensemble pour les sommets
        r['p']=profil(A)  # part de nuage par altitude, pour la coupe
        if k:
            A=A*(1-k*vide)
            inn=val-C.lit(A,Q); N=np.clip(A+k*(KG@inn).reshape(A.shape),0,1); r['n']=np.rint(N*100).astype(int).tolist(); r['p']=profil(N)
            # loin des webcams, le modèle à 1 km reste la base ; plus une webcam renseigne le point, plus l'analyse 3D l'emporte
            f0=etale(B[4]/100)
            conf=np.minimum(1,corr(P,Q,LH,LZ).max(1)); an=np.clip(C.lit(A,P)+KP@inn,0,1); F=np.clip(f0+k*conf*(an-f0),0,1); r['C']=np.rint(moy(k*conf)*100).astype(int).tolist(); S=etale(B[3]/100); c1=C.clarte(N,P)
            S=S+k*(KS@(os_-vs@S)); g=garde((T(t)-tj).total_seconds()/60)
            if em: S=(S+etale(np.array(em,float)/100))/2
            S=S*(1-g)+g*proches(P,jour,os_); S=np.clip(np.minimum(S,1.1-F),0,1); r['F']=np.rint(moy(F)*100).astype(int).tolist(); r['S']=np.rint(moy(S)*100).astype(int).tolist()
            # au-dessus de la mer de nuages : air clair ici, lumière qui passe, nuage dense plus bas
            bas=np.max([C.lit(N,P-[0,0,q]) for q in(200,350,500,700)],0); r['M']=[int(i) for i in np.where(moy(((F<.35)&(c1>.55)&(bas>.55)).astype(float))>.6)[0]]
            if lim:  # les webcams donnent la limite : rien n'est « au-dessus » plus bas qu'elle
                haut=moy(P[:,2])>=lim['alt']-20; r['M']=[i for i in r['M'] if haut[i]]
                if lim['mer']: r['M']=sorted(set(r['M'])|{int(i) for i in np.where(haut&(moy(F)<.35))[0]})
            print(t[:16],'poids',round(k,2),'toutes les webcams dégagées à partir de',lim)
        if om:  # par pas de 5 %, pour un fichier léger
            a=(T(t)-tl).total_seconds()/60 if tl else 1e9; e=om(h,N if k else A,T(t),voile(a),g=garde(a),ens=en['g'][h] if em else None); r['E']=base64.b64encode((np.rint(e*20)*5).astype('u1').tobytes()).decode()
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
    # objectif givré : la caméra ne voit rien, mais toutes ses voisines (à 4 km au plus) voient loin sous un ciel ouvert, une plus bas (250 m au plus)
    # et une à sa hauteur ou plus haut : un vrai nuage, même mince (Roc des 3 Marches, 23/12), en couvrirait une ou n'aurait personne de dégagé dessous.
    # Pointe du Bouchet, 25/12/2026 : même givre toute la journée, comptée dans le nuage (70 %) alors que Caron, à la même hauteur, était au soleil ; lue tantôt 5, tantôt 50 de visibilité
    def aveugle(c):
        V=[q for q in cams if q is not c and q['ciel']!='nuit' and q['alt']>=c['alt']-250 and np.hypot((c['lon']-q['lon'])*KX,(c['lat']-q['lat'])*KY)<4]
        return c['ciel']=='couvert' and c['vis']<60 and any(q['alt']<c['alt'] for q in V) and any(q['alt']>=c['alt'] for q in V) and all(q['ciel']!='couvert' and q['vis']>=80 for q in V)
    return [dict(c,ciel='voile') if c['ciel']=='couvert' and c['vis']>=60 and haut(c) else c for c in cams if not aveugle(c)]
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
