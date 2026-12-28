"""Un passage : repart des fichiers déjà en ligne et ne refait que ce qui a changé.
- météo : recalculée si un modèle a un nouveau run, ou toutes les 3 h
- ouvertures : relues à chaque passage
- webcams : seules les images nouvelles sont envoyées au modèle
Usage : python actualiser.py <dossier_site> [adresse du site en ligne]"""
import hashlib,json,os,subprocess,sys,urllib.request,datetime as dt
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
H=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.abspath(sys.argv[1]); URL=(sys.argv[2] if len(sys.argv)>2 else '').rstrip('/')
now=dt.datetime.now(dt.timezone.utc)
def ancien(n):
    try: return json.load(urllib.request.urlopen(f'{URL}/{n}?t={int(now.timestamp())}',timeout=20)) if URL else None
    except Exception as e: print('pas de version en ligne de',n,':',e); return None
def run(m): return json.load(urllib.request.urlopen(f'https://openmeteo.s3.amazonaws.com/data_spatial/{m}/latest.json',timeout=30))['reference_time']
def ecrire(n,d): json.dump(d,open(f'{OUT}/{n}','w'),ensure_ascii=False,separators=(',',':'))
def meteo():
    d=ancien('data.json'); loc=now.astimezone(ZoneInfo('Europe/Paris')); l2=loc+dt.timedelta(minutes=30); jour=(l2.date() if l2.hour<17 else loc.date()+dt.timedelta(1)).isoformat()  # même règle que forecast.py
    try: neuf=not d or d['icon']!=run('meteoswiss_icon_ch1') or d['arome']!=run('meteofrance_arome_france_hd') or (now-dt.datetime.fromisoformat(d['maj'])).total_seconds()>10800 or d['t'][0][:10]!=jour or len(d['v'][0])<11 or 'gh' not in d
    except Exception as e: print('modèles illisibles :',e); neuf=not d
    if neuf:
        try:
            if subprocess.run([sys.executable,H+'/forecast.py',OUT],timeout=240).returncode==0 and os.path.exists(OUT+'/data.json'): return
        except subprocess.TimeoutExpired: print('calcul météo trop long')
        print('calcul météo en échec, on garde la version en ligne')
        if not d: sys.exit('aucune prévision disponible')
    from match import etat
    rm={}
    try: e=etat(json.load(open(H+'/runs.json')),json.load(open(H+'/sommets.json')),rm=rm)
    except Exception as x: print('ouvertures illisibles :',x); e=None
    if e: d['o']=e; d['r']=rm; d['om']=now.isoformat(timespec='seconds')
    ecrire('data.json',d); print('météo inchangée, ouvertures', 'relues' if e else 'gardées')
def soir():
    """Le soir, le site passe à « Closed » les remontées arrêtées pour la nuit. Quand la page montre demain, une piste fermée à cette
    heure-là mais ouverte ou prévue en journée reste « prévue ». Sans relevé de la journée, son ouverture est dite inconnue.
    « oj » : dernier relevé fait avant 16 h, avec sa date."""
    d=json.load(open(OUT+'/data.json')); loc=now.astimezone(ZoneInfo('Europe/Paris')); j=loc.date().isoformat()
    oj=(ancien('data.json') or {}).get('oj')
    if d.get('o') and d.get('om') and dt.datetime.fromisoformat(d['om'])>=now-dt.timedelta(minutes=9) and loc.hour<16: oj={'j':j,'o':d['o']}
    if oj: d['oj']=oj
    if d.get('o') and d['t'][0][:10]>j:
        k=oj['o'] if oj and oj['j']==j and len(oj['o'])==len(d['o']) else None
        n=[x if x else (min(k[i],1) if k else -1) for i,x in enumerate(d['o'])]
        print('ouvertures de demain :',sum(a!=b for a,b in zip(n,d['o'])),'fermetures du soir écartées'); d['o']=n
    ecrire('data.json',d)
def volume():
    from volume import M,ecrit
    t=json.load(open(OUT+'/data.json'))['t']; v=ancien('volume.json')
    try: neuf=not v or v['t']!=t or v['run']!=run(M)
    except Exception as e: print('volume, run illisible :',e); neuf=False
    if neuf:
        try: v=ecrit(t,OUT+'/volume.json')[0]; print('volume 3D recalculé, run',v['run'])
        except Exception as e: print('volume 3D en échec :',repr(e)[:200])
    if v and v['t']==t: ecrire('volume.json',v)
def ensemble():  # part de soleil selon quatre modèles, refaite dès que l'un d'eux a tourné
    from ensemble import derniers,ecrit
    t=json.load(open(OUT+'/data.json'))['t']; e=ancien('ensemble.json')
    try: runs=derniers()
    except Exception as x: print('ensemble, runs illisibles :',x); runs=None
    if runs and (not e or e['t']!=t or e['run']!=runs):
        try: e=ecrit(t,runs,OUT+'/ensemble.json'); print('ensemble recalculé,',sum(x is not None for x in e['p']),'heures',runs)
        except Exception as x: print('ensemble en échec :',repr(x)[:200])
    if e and e['t']==t: ecrire('ensemble.json',e)
def apprentissage():  # modèles lus aux webcams de l'apprentissage : sert seulement à noter la correction apprise dans l'historique
    from apprise import derniers,modeles
    T=[x for x in json.load(open(OUT+'/data.json'))['t'] if x[:10]==now.astimezone(ZoneInfo('Europe/Paris')).date().isoformat()]; e=ancien('modeles.json'); runs=derniers() if T else None
    if T and (not e or e.get('t')!=T or e['run']!=runs): e=modeles(T,runs); print('modèles de l\'apprentissage relus',runs)
    if e: ecrire('modeles.json',e)
def meilleur():  # meilleur créneau de ski de chaque jour, d'après la moyenne des quatre modèles sur tout le domaine
    from apprise import creneau
    c=json.load(open(OUT+'/ciel3d.json')); e=json.load(open(OUT+'/ensemble.json')); d=json.load(open(OUT+'/data.json'))
    if e['t']!=d['t']: raise RuntimeError('ensemble et prévision décalés')
    c['cr']=creneau(e['t'],[None if g is None else sum(g)/len(g)/100 for g in e['g']],now,(ancien('ciel3d.json') or {}).get('cr')); ecrire('ciel3d.json',c); print('meilleur créneau',c['cr'])
def ombre():  # ne dépend que de la date : refaite une fois par jour
    import ombre as o
    jour=json.load(open(OUT+'/data.json'))['t'][0][:10]; code=hashlib.sha256(b''.join(open(f'{H}/{n}','rb').read() for n in('ombre.py','soleil.py','runs.json'))).hexdigest()[:10]
    a,b=ancien('ombre.json'),ancien('ombre3d.json')
    if not(a and b and a.get('c')==b.get('c')==code and a['j']==b['j']==jour):
        a,b=o.calcule(dt.date.fromisoformat(jour)); a['c']=b['c']=code; print('ombre du relief calculée pour le',jour)
    ecrire('ombre.json',a); ecrire('ombre3d.json',b)
STABLE=18   # minutes : une webcam dont les 3 dernières lectures disent la même chose n'est relue qu'une image sur deux (coût -21 %, 24 et 25/12/2026)
def webcam():
    from webcams import toutes,LIEU; import lire_webcams as l
    d=ancien('webcams.json') or {'c':[]}; vu={x['n']:x for x in d['c']}; C=toutes(); garde=[]; lire=[]; saute=set()
    for c in C:
        x=vu.get(LIEU[c[0]][0])
        if not c[1] or not c[3]: print('image absente',c[0],c[2]); garde+=[x] if x else []
        elif x and dt.datetime.fromisoformat(x['t'])==parsedate_to_datetime(c[3]): garde.append(x)
        elif x and x.get('st',0)>=3 and 0<(parsedate_to_datetime(c[3])-dt.datetime.fromisoformat(x['t'])).total_seconds()<STABLE*60: garde.append(x); saute.add(c[0])
        elif (now-parsedate_to_datetime(c[3])).total_seconds()<5400: lire.append(c)
    L={}
    def f(c):
        try: L[c[0]],k=l.lire(c[1]); return k or 0
        except Exception as e: print('lecture en échec',c[0],repr(e)[:150]); return 0
    with ThreadPoolExecutor(12) as ex: cout=sum(ex.map(f,lire))
    p=OUT+'/webcams.json'; l.ecrire(lire,L,l.MODELE,p); n=json.load(open(p)); faits={x['n'] for x in n['c']}
    for x in n['c']:   # st : nombre de lectures de suite au même ciel et à la même lumière
        v=vu.get(x['n']) or {}; x['st']=v.get('st',1)+1 if (v.get('ciel'),v.get('lum'))==(x.get('ciel'),x.get('lum')) else 1
    n['c']+=[x for x in garde if x['n'] not in faits]+[vu[LIEU[c[0]][0]] for c in lire if c[0] not in L and LIEU[c[0]][0] in vu]
    ordre=[v[0] for v in LIEU.values()]; n['c'].sort(key=lambda x:ordre.index(x['n']))
    try:
        from affluence import ajouter
        ajouter(n['c'],{c[0]:c[1] for c in C if c[1] and c[0] not in saute},vu,LIEU)
    except Exception as e: print('affluence en échec :',repr(e)[:200])
    ecrire('webcams.json',n); print(f'{len(lire)} images nouvelles, {len(saute)} non relues (ciel stable), coût {cout:.6f} $')
meteo()
try: soir()
except Exception as e: print('ouvertures du soir en échec :',repr(e)[:200])
volume()
ensemble()
try: ombre()
except Exception as e: print('ombre du relief en échec :',repr(e)[:200])
try:
    from mesures import toutes as mesurer
    m=mesurer(); a=ancien('mesures.json') or {}
    m['neige']=m['neige'] or a.get('neige',[]); 
    try:
        from stations import toutes as stations
        m['mf']=stations()
    except Exception as e: print('stations Météo-France en échec :',repr(e)[:700]); m['mf']=[]
    recu={x['n'] for x in m['mf']}; garde=[x for x in a.get('mf') or [] if x['n'] not in recu and (now-dt.datetime.fromisoformat(x['t'])).total_seconds()<4500]  # station qui n'a pas répondu : sa dernière mesure, si elle a moins de 75 min
    m['mf']+=garde; garde and print('dernière mesure gardée :',[x['n'] for x in garde])
    ecrire('mesures.json',m); print(len(m['vent']),'stations de vent,',len(m['neige']),'bulletins neige,',len(m['mf']),'stations Météo-France')
except Exception as e: print('mesures en échec :',repr(e)[:200]); ecrire('mesures.json',{'vent':[],'neige':[]})
try: webcam()
except Exception as e:
    print('webcams en échec :',repr(e)[:200]); ecrire('webcams.json',ancien('webcams.json') or {'par':'','c':[]})
try:
    from assimile import passe
    passe(OUT,now)
except Exception as e: print('correction 3D en échec :',repr(e)[:200]); a=ancien('ciel3d.json') or {}; ecrire('ciel3d.json',a if a.get('t')==json.load(open(OUT+'/data.json'))['t'] else {'h':{}})
try: meilleur()
except Exception as e: print('meilleur créneau en échec :',repr(e)[:200])
try: apprentissage()
except Exception as e: print('apprentissage en échec :',repr(e)[:200])
try:
    from historique import note
    note(OUT,now)
except Exception as e: print('historique en échec :',repr(e)[:200])
# numéro de version : la page et l'appli hors ligne ne mélangent jamais deux versions du code
code=['index.html','app.js','3d.js','trajet.js','sw.js']; V=hashlib.sha256(b''.join(open(f'{OUT}/{n}','rb').read() for n in code)).hexdigest()[:10]
for n in code:
    s=open(f'{OUT}/{n}',encoding='utf-8').read(); open(f'{OUT}/{n}','w',encoding='utf-8').write(s.replace('__V__',V))
