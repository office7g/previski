"""Garde une trace de chaque passage, pour vérifier ensuite si la page avait raison (voir bilan.py).
Un petit fichier par passage, AAAA-MM-JJ/HHMMSS.jsonl, sur la branche « historique » du dépôt. Aucune image n'est gardée."""
import base64,json,os,urllib.error,urllib.request
H=os.path.dirname(os.path.abspath(__file__))
def lignes(OUT,now):
    J=lambda n: json.load(open(f'{OUT}/{n}.json')); d,w,m,c,s=[J(n) for n in('data','webcams','mesures','ciel3d','sommets')]; L=[]; p=H+'/prevision_brute.json'
    if os.path.exists(p): L.append(json.load(open(p)))   # seulement quand la météo vient d'être recalculée
    L.append(dict(k='webcams',c=[[x['n'],x['t'],x['ciel'],x['vis'],x['sol'],x['mer'],x.get('nb') if x.get('afft')==x['t'] else None,x.get('lum')] for x in w['c']]))
    L.append(dict(k='mesures',vent=[[x['n'],x['t'],x['moy'],x['raf']] for x in m['vent']],mf=[[x['n'],x['t'],x['T'],x['hum'],x['raf'],x['neige']] for x in m.get('mf',[])],neige=[[x['s'],x['maj'],x['l']] for x in m['neige']]))
    nr=len(d['v'][0][0])-len(s); aff=[]
    for h,t in enumerate(d['t']):   # ce que la page affiche pour les sommets, sur les 6 heures à venir
        z=c.get('h',{}).get(str(h),{}) if c.get('t')==d['t'] else {}; v=d['v'][h]
        if 0<=(__import__('datetime').datetime.fromisoformat(t)-now).total_seconds()<21600: aff.append([t,(z.get('F') or v[4])[nr:],(z.get('S') or v[3])[nr:],(z.get('W') or v[7])[nr:]])
    if aff: L.append(dict(k='affiche',noms=[x[0] for x in s],h=aff))
    if c.get('cr'): L.append(dict(k='creneau',j=c['cr']))
    try:   # correction apprise, pas affichée : [heure visée, soleil appris, correction] pour les 4 heures à venir, à comparer plus tard au calcul en ligne
        from apprise import previsions; from assimile import garde,abri,dementis; import datetime as dt
        q=J('modeles'); cs=abri(dementis([x for x in w['c'] if (now-dt.datetime.fromisoformat(x['t'])).total_seconds()<6000])); X=previsions(q,cs,now,garde)
        a=[[t,round(x[0],3),round(x[1],3)] for t,x in zip(q['t'],X) if x and 0<=(dt.datetime.fromisoformat(t)-now).total_seconds()<14400]
        if a: L.append(dict(k='apprise',h=a))
    except Exception as e: print('correction apprise non notée :',repr(e)[:200])
    return [dict(x,vu=now.isoformat(timespec='seconds')) for x in L]
def api(m,u,b=None):
    r=urllib.request.Request('https://api.github.com/repos/'+os.environ['GITHUB_REPOSITORY']+'/'+u,json.dumps(b).encode() if b else None,{'Authorization':'Bearer '+os.environ['GITHUB_TOKEN'],'Accept':'application/vnd.github+json'},method=m); return json.load(urllib.request.urlopen(r,timeout=30))
def note(OUT,now):
    x='\n'.join(json.dumps(l,ensure_ascii=False,separators=(',',':')) for l in lignes(OUT,now))+'\n'
    if not os.environ.get('GITHUB_TOKEN'): print('historique : pas sur GitHub,',len(x),'octets non envoyés'); return x
    try: api('GET','git/ref/heads/historique')
    except urllib.error.HTTPError as e:
        if e.code!=404: raise
        a=api('POST','git/trees',{'tree':[{'path':'README.md','mode':'100644','type':'blob','content':"Historique de PreviSki : ce qui était prévu, affiché et observé à chaque passage. À lire avec bilan.py (branche main).\n"}]})
        api('POST','git/refs',{'ref':'refs/heads/historique','sha':api('POST','git/commits',{'message':'Début de l\'historique','tree':a['sha'],'parents':[]})['sha']})
    api('PUT',f'contents/{now:%Y-%m-%d/%H%M%S}.jsonl',{'message':f'Passage du {now:%d/%m %H:%M} UTC','content':base64.b64encode(x.encode()).decode(),'branch':'historique'}); print('historique :',len(x),'octets gardés')
