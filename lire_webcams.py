"""Fait lire les images des webcams par un modèle d'OpenRouter -> site/webcams.json
La clé est ajoutée par le proxy (secret réseau pour openrouter.ai, en-tête Authorization) ; OPENROUTER_API_KEY sert de repli."""
import json,base64,io,os,sys,urllib.request,urllib.error,datetime as dt
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from email.utils import parsedate_to_datetime
from webcams import toutes,H,LIEU
MODELE=os.environ.get('PREVISKI_MODELE','deepseek/deepseek-v4.1-flash-1214')
Q='''Webcam de montagne dans une station de ski. Décris seulement ce que montre l'image. Réponds uniquement par un objet JSON :
{"ciel":"bleu"|"eclaircies"|"voile"|"couvert"|"nuit","visibilite":0 à 100 (0 = purée de pois, 100 = on voit loin et net),"soleil_au_sol":true|false,"mer_de_nuages":true|false,"neige_qui_tombe":true|false,"note":"12 mots maximum, en français, seulement sur le ciel, les nuages et la visibilité, pas sur le décor"}'''
def lire(path,modele=MODELE):
    im=Image.open(path).convert('RGB'); im.thumbnail((1280,1280)); b=io.BytesIO(); im.save(b,'JPEG',quality=80)
    body=dict(model=modele,temperature=0,max_tokens=1500,reasoning={'enabled':False},usage={'include':True},messages=[dict(role='user',content=[dict(type='text',text=Q),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()))])])
    r=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+os.environ.get('OPENROUTER_API_KEY','ajoutee-par-le-proxy')})
    j=json.load(urllib.request.urlopen(r,timeout=60)); t=j['choices'][0]['message']['content']; return json.loads(t[t.index('{'):t.rindex('}')+1]),j.get('usage',{}).get('cost')
CIEL={'bleu','eclaircies','voile','couvert','nuit'}
def ecrire(C,L,par,out=H+'/site/webcams.json'):
    """L : {id: lecture}. Écarte toute lecture hors format et toute image de plus de 90 minutes."""
    now=dt.datetime.now(dt.timezone.utc); r=[]
    for c in C:
        x=L.get(c[0])
        if not c[1] or not x or not c[3]: continue
        t=parsedate_to_datetime(c[3]); v=x.get('visibilite')
        if (now-t).total_seconds()>5400 or x.get('ciel') not in CIEL or not isinstance(v,(int,float)) or not 0<=v<=100: print('écartée',c[0],t,x); continue
        n,lo,la,al=LIEU[c[0]]; r.append(dict(n=n,lon=lo,lat=la,alt=al,t=t.isoformat(),ciel=x['ciel'],vis=round(v),sol=x.get('soleil_au_sol') is True,mer=x.get('mer_de_nuages') is True,neige=x.get('neige_qui_tombe') is True,note=str(x.get('note',''))[:120]))
    json.dump(dict(par={'deepseek/deepseek-v4.1-flash-1214':'DeepSeek V4.1 Flash'}.get(par,par),c=r),open(out,'w'),ensure_ascii=False); print(len(r),'webcams écrites')
if __name__=='__main__':
    C=toutes(); ms=sys.argv[1:] or [MODELE]
    for m in ms:
        def f(c):
            if not c[1]: return c[0],None,c[2]
            try: return (c[0],*lire(c[1],m))
            except urllib.error.HTTPError as e: return c[0],None,f'{e.code} {e.read()[:200]}'
            except Exception as e: return c[0],None,repr(e)[:200]
        with ThreadPoolExecutor(12) as ex: R=list(ex.map(f,C))
        print(m); [print('  ',r) for r in R]
        L={r[0]:r[1] for r in R if r[1]}
        if len(ms)==1: ecrire(C,L,m)
