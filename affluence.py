"""Estime l'affluence visible sur les webcams : un nombre approximatif de skieurs dans les morceaux d'image qui montrent une piste
ou un départ de remontée, puis un niveau. Rien n'est gardé des personnes : ni image, ni description, seulement un nombre.
Sur l'image entière, réduite pour lire le ciel, les skieurs disparaissent : on envoie donc des morceaux en pleine définition."""
import base64,datetime as dt,io,json,os,urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from PIL import Image
MODELE=os.environ.get('PREVISKI_MODELE','deepseek/deepseek-v4.1-flash-1214')
# morceaux à regarder, en fractions de l'image (gauche, haut, droite, bas)
ZONES={'les-menuires':[(.5,.42,1,1)],'val-thorens':[(.22,.48,.87,1)],'courchevel-1850':[(0,.58,.5,1)],'mottaret':[(.28,.45,1,1)],'chaudanne':[(0,.5,1,.85)],
 'saint-martin':[(.05,.58,.75,1)],'saulire':[(.05,.55,.5,1)],'la-masse':[(.1,.42,.185,.75)],'roc-des-3-marches':[(0,.35,.34,.85)],'mont-de-la-chambre':[(.535,.75,.667,1),(.92,.7,1,.95)],
 'funitel-3-vallees':[(.6,.52,.78,1)],'boismint':[(.5,.45,1,.85)],'lac-blanc':[(.1,.68,.31,1)],'funitel-thorens':[(.5,.63,.83,1)],'col-de-la-loze':[(0,.58,1,1)],'roc-de-fer':[(0,.55,.2,1),(.9,.55,1,1)],
 'signal':[(.31,.5,.65,1)],'bouc-blanc':[(0,.3,.32,.72)],'tougnete':[(.76,.35,1,.65)],'orelle-sommet':[(.39,.6,.98,.95)]}
# nombre de personnes à partir duquel il y a « du monde », puis « beaucoup de monde ». Réglé sur 850 images du 14 au 24/12/2026
# (hors et pendant les vacances) ; pour mottaret, chaudanne, col-de-la-loze, tougnete et orelle-sommet, sans archives, sur une seule image
SEUILS={'les-menuires':(40,110),'val-thorens':(90,170),'courchevel-1850':(45,100),'mottaret':(70,180),'chaudanne':(50,140),'saint-martin':(12,35),'saulire':(25,60),'la-masse':(12,30),'roc-des-3-marches':(30,75),
 'mont-de-la-chambre':(15,45),'funitel-3-vallees':(20,60),'boismint':(15,40),'lac-blanc':(8,25),'funitel-thorens':(10,30),'col-de-la-loze':(25,70),'roc-de-fer':(6,20),'signal':(15,45),'bouc-blanc':(20,65),'tougnete':(8,25),'orelle-sommet':(15,50)}
DELAI,VIEUX=25,60   # minutes : une webcam est relue au plus toutes les 25 min (coût), et un avis de plus d'une heure est retiré
Q='''Ces images sont des morceaux d'une même webcam de station de ski. Compte les personnes visibles (skieurs, surfeurs, piétons), même petites, floutées ou en groupe serré. Ne compte pas les piquets, les jalons orange ou rouges, les perches à neige, les sapins, les skis posés, les sièges ni les cabines. Dans un groupe serré, estime.
Réponds uniquement par un objet JSON :
{"visible":true|false (false si le brouillard, la nuit, la neige sur l'objectif ou le contre-jour empêche de voir les pistes, ou si les images ne montrent aucune piste),
"personnes":nombre entier estimé, toutes images ensemble}'''
# ces deux webcams masquent les gens par des carrés : sans cette précision, le modèle n'y voit personne
PIXELS={'mont-de-la-chambre','signal'}
FLOU=' Sur cette webcam, les personnes sont masquées par de gros carrés de pixels colorés ou gris, plus hauts que larges, avec une ombre au sol : compte chaque silhouette pixelisée comme une personne.'
def morceaux(path,zones):
    im=Image.open(path).convert('RGB'); W,H=im.size; r=[]
    for a,b,c,d in zones:
        x=im.crop((int(a*W),int(b*H),int(c*W),int(d*H))); n=max(1,round(x.width/1100)); w=x.width/n
        for i in range(n): r.append(x.crop((int(i*w),0,int(i*w+w),x.height)))
    return r
def lire(nom,path,modele=MODELE):
    """-> ({visible, personnes}, coût), ou (None, 0) si la webcam ne montre pas de piste."""
    if nom not in ZONES: return None,0
    c=[dict(type='text',text=Q.replace('\nRéponds',FLOU+'\nRéponds') if nom in PIXELS else Q)]
    for m in morceaux(path,ZONES[nom]):
        b=io.BytesIO(); m.save(b,'JPEG',quality=85); c.append(dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode())))
    body=dict(model=modele,temperature=0,max_tokens=300,reasoning={'enabled':False},usage={'include':True},messages=[dict(role='user',content=c)])
    r=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+os.environ.get('OPENROUTER_API_KEY','ajoutee-par-le-proxy')})
    j=json.load(urllib.request.urlopen(r,timeout=60)); t=j['choices'][0]['message']['content']; return json.loads(t[t.index('{'):t.rindex('}')+1]),j.get('usage',{}).get('cost') or 0
def note(k): return 'Très peu de monde sur l\'image' if k<5 else f'Environ {k if k<10 else round(k,-1)} personnes sur l\'image'
def ajouter(cams,images,vu,lieu):
    """Complète les webcams lues (cams, format de webcams.json) : aff 1 peu de monde, 2 du monde, 3 beaucoup de monde ; affn, courte note ;
    nb, nombre estimé ; afft, heure de l'image comptée. Rien si on ne peut pas juger (nuage, nuit, pas de piste, pistes fermées)."""
    T=dt.datetime.fromisoformat; parnom={x['n']:x for x in cams}; lire_=[]; cout=0
    for i in ZONES:
        x=parnom.get(lieu[i][0])
        if not x: continue
        t=T(x['t']); h=t.astimezone(ZoneInfo('Europe/Paris')); a={k:v for k,v in (vu.get(x['n']) or {}).items() if k in('aff','affn','nb','afft')}
        for k in('aff','affn','nb','afft'): x.pop(k,None)
        if not 9*60<=h.hour*60+h.minute<=16*60+45 or x['ciel']=='nuit' or x['vis']<45: continue
        age=(t-T(a['afft'])).total_seconds()/60 if a.get('afft') else 1e9
        if age<=VIEUX: x.update(a)
        if age>=DELAI and i in images: lire_.append((i,x))
    def f(z):
        i,x=z
        try: r,k=lire(i,images[i]); n=r['personnes']; ok=r.get('visible') is True and isinstance(n,(int,float)) and 0<=n<2000
        except Exception as e: print('affluence en échec',i,repr(e)[:150]); return 0
        for c in('aff','affn','nb'): x.pop(c,None)
        x['afft']=x['t']
        if ok: x.update(aff=1+sum(n>=s for s in SEUILS[i]),affn=note(int(n)),nb=int(n))
        return k
    with ThreadPoolExecutor(12) as ex: cout=sum(ex.map(f,lire_))
    print(len(lire_),f'webcams comptées, coût {cout:.6f} $')
