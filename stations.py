"""Stations Météo-France autour des 3 Vallées (température, humidité, vent, neige au sol), via l'API d'observation.
Clé gratuite de portail-api.meteofrance.fr, lue dans METEOFRANCE_API_KEY (secret GitHub), jamais affichée."""
import base64,csv,datetime as dt,io,json,os,time,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
B='https://public-api.meteofrance.fr/public/DPObs/v2/'; BOITE=(6.30,45.12,6.95,45.52); MAX=14
CLE=os.environ.get('METEOFRANCE_API_KEY','').strip(); _t={}
def jeton():  # l'identifiant d'application du portail donne un jeton valable une heure
    r=urllib.request.Request('https://portail-api.meteofrance.fr/token',b'grant_type=client_credentials',{'Authorization':'Basic '+CLE.removeprefix('Basic ').strip()})
    return json.load(urllib.request.urlopen(r,timeout=25))['access_token']
MODES={'clé API':lambda:{'apikey':CLE},'jeton':lambda:{'Authorization':'Bearer '+CLE.removeprefix('Bearer ').strip()},'identifiant':lambda:{'Authorization':'Bearer '+jeton()}}
def ouvre(r,essais=4):
    """Le serveur refuse par moments une connexion, même entre deux réponses justes (24/12/2026 : 2 passages sur 52 sans aucune station) : on réessaie."""
    for k in range(essais):
        try: return urllib.request.urlopen(r,timeout=25).read().decode('utf-8','replace')
        except urllib.error.HTTPError as x:
            if x.code<500 or k==essais-1: raise
        except OSError as x:  # connexion refusée ou coupée ; pas après un délai dépassé, déjà long
            if k==essais-1 or isinstance(getattr(x,'reason',x),TimeoutError): raise
        time.sleep(1+2*k)
def get(u):
    e=[]
    for n,f in ([('',lambda:_t['t'])] if _t else [m for m in MODES.items() if m[0]!='identifiant' or CLE.count('.')!=2]):
        try: t=f(); d=ouvre(urllib.request.Request(B+u,headers={**t,'Accept':'*/*'})); _t['t']=t; return d
        except urllib.error.HTTPError as x: e.append(f"{n} {x.code} {x.read()[:160].decode('utf-8','replace')}")
        except urllib.error.URLError as x: e.append(f'{n} {x.reason}')
    raise RuntimeError(f'{diagnostic()} | '+' | '.join(e) if not _t else e[0])
def liste():
    err=None  # la première erreur est la vraie : les autres noms n'existent plus et répondent toujours 404
    for u in ('liste-stations','liste-stations-obs','stations'):  # le nom a changé entre les versions de l'API
        try: s=get(u); break
        except Exception as e: err=err or e; print('liste',u,':',str(e)[-220:])
    else: raise err
    if ';' not in s[:300]: print('liste inattendue :',s[:300])
    r=[{k.strip().lower():v for k,v in x.items() if k} for x in csv.DictReader(io.StringIO(s),delimiter=';')]; o=[]
    for x in r:
        try: lo,la,al=float(x['longitude']),float(x['latitude']),float(x['altitude'])
        except (KeyError,ValueError,TypeError): continue
        if BOITE[0]<lo<BOITE[2] and BOITE[1]<la<BOITE[3] and al>1000: o.append(dict(id=x['id_station'].zfill(8),n=x['nom_usuel'].strip(),lon=lo,lat=la,alt=round(al)))
    return sorted(o,key=lambda x:-x['alt'])[:MAX]
def mesure(x):
    for p in ('infrahoraire-6m','horaire'):
        try: d=json.loads(get(f'station/{p}?id_station={x["id"]}&format=json'))
        except Exception as e: print('station',x['n'],p,repr(e)[:260]); continue
        d=d[-1] if isinstance(d,list) and d else d
        if not d or d.get('t') is None: print('station sans température',x['n'],p,sorted(d)[:40] if isinstance(d,dict) else type(d)); continue
        t=dt.datetime.fromisoformat(d['validity_time'].replace('Z','+00:00'))
        if (dt.datetime.now(dt.timezone.utc)-t).total_seconds()>7200: print('station muette',x['n'],t); return None
        km=lambda *k: next((round(d[q]*3.6) for q in k if d.get(q) is not None),None); f=lambda k,g: None if d.get(k) is None else round(d[k]*g)
        return {**x,'n':nom(x['n']),'t':t.isoformat(),'T':round(d['t']-273.15,1),'hum':d.get('u'),'moy':km('ff'),'raf':km('fxi10','raf10','fxi'),'neige':f('sss',100)}
def nom(n):
    n=n.replace('_',' ').title(); return n.replace('-Nivose','').replace(' Nivose','').replace(' Sapc','').replace('Bellecote','Bellecôte').replace(' De ',' de ').replace('St-','Saint-')
def diagnostic():  # rien de secret : type, expiration et noms des API abonnées
    if CLE.count('.')!=2: return 'pas une clé API du portail'
    try: p=json.loads(base64.urlsafe_b64decode(CLE.split('.')[1]+'==='))
    except Exception: return 'clé tronquée ou mal collée'
    return dict(expire=p.get('exp') and dt.datetime.fromtimestamp(p['exp'],dt.timezone.utc).isoformat(),api=[x.get('context') for x in p.get('subscribedAPIs',[])],type=p.get('token_type') or p.get('keytype'))
def toutes():
    if not CLE: print('stations Météo-France : pas de clé'); return []
    L=liste(); print('stations Météo-France du secteur :',[(x['n'],x['alt']) for x in L])
    with ThreadPoolExecutor(3) as ex: return [m for m in ex.map(mesure,L) if m]
if __name__=='__main__': print(json.dumps(toutes(),ensure_ascii=False,indent=1))
