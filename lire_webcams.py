"""Fait lire les images des webcams par un modèle d'OpenRouter -> site/webcams.json
La clé est ajoutée par le proxy (secret réseau pour openrouter.ai, en-tête Authorization) ; OPENROUTER_API_KEY sert de repli."""
import json,base64,io,os,sys,urllib.request,urllib.error,datetime as dt
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from email.utils import parsedate_to_datetime
from webcams import toutes,H,LIEU
MODELE=os.environ.get('PREVISKI_MODELE','deepseek/deepseek-v4.1-flash-1214')
Q='''Webcam de montagne dans une station de ski. Décris seulement ce que montre l'image. Réponds uniquement par un objet JSON :
{"ciel_visible":true|false (false si l'image ne montre que le sol ou un bâtiment, sans ciel ni horizon),
"dans_le_nuage":true|false (true seulement si le brouillard entoure la caméra : tout disparaît à quelques centaines de mètres dans toutes les directions ; false si une pente, un village ou un sommet éloigné reste visible, même sous un plafond gris),
"plafond_bas":true|false (true si une couche grise et uniforme couvre tout le ciel juste au-dessus de la caméra, coupe ou cache les sommets voisins, même si le disque pâle du soleil se devine à travers ; false si du ciel bleu ou un voile haut reste visible),
"ciel":"bleu"|"eclaircies"|"voile"|"couvert"|"nuit" ("couvert" si plafond_bas ; "voile" seulement pour des nuages fins et hauts, bien au-dessus de tous les sommets, qui restent nets),
"visibilite":0 à 100 (0 = purée de pois, 100 = on voit loin et net),"soleil_au_sol":true|false,
"lumiere":"franche"|"voilee"|"plate" ("franche" si le soleil éclaire la neige avec des ombres sombres aux bords nets, ou un fort contraste entre pentes au soleil et pentes à l'ombre ; "voilee" si les ombres sont pâles, floues, presque effacées, sous un ciel laiteux ou gris clair ; "plate" si aucune ombre ne se voit nulle part),
"mer_de_nuages":true|false (true si une nappe de nuages s'étend plus bas que la caméra, dans les vallées ou au loin sous les sommets),
"neige":true|false (true si des flocons tombent),"note":"12 mots maximum, en français, seulement sur le ciel, les nuages et la visibilité, pas sur le décor"}'''
# Reposée à part quand la grande question répond « franche », seul cas où elle se trompe souvent. Étude du 25/12/2026 (23 modèles, 16 questions, images classées
# à l'œil) : une question courte, une note plutôt qu'un choix et une image de 1920 points font mieux que tout modèle plus cher. Sur 53 images jamais utilisées
# pour le réglage : 2 faux soleils sur 128 lectures et 12 oublis sur 84, contre 11 sur 64 et 10 sur 42 avec la version longue essayée le matin.
QL='''Webcam de ski. Combien le soleil direct éclaire-t-il la neige, d'après les ombres portées ? Réponds en JSON : {"soleil":0 à 100} (0 = aucune ombre, 30 = ombres pâles ou floues, 100 = ombres sombres et nettes)'''
# un second modèle, tout aussi peu cher, doit voir les ombres lui aussi : sous le voile fin du 25/12 au matin, chacun se trompait seul mais pas sur les mêmes images
# (faux soleils 3 -> 0 sur 115, oublis inchangés, 6 sur 56)
CONFIRME='tencent/hy4.1-flash'
QC='''Webcam de ski. Vois-tu sur la neige des ombres portées par le soleil ? Réponds en JSON : {"lumiere":"franche" (ombres sombres et nettes)|"voilee" (ombres pâles ou floues)|"plate" (aucune ombre)}'''
def encode(path,cote):
    im=Image.open(path).convert('RGB'); im.thumbnail((cote,cote)); b=io.BytesIO(); im.save(b,'JPEG',quality=80); return base64.b64encode(b.getvalue()).decode()
def demande(image,q,modele):
    body=dict(model=modele,temperature=0,max_tokens=1500,reasoning={'enabled':False},usage={'include':True},messages=[dict(role='user',content=[dict(type='text',text=q),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+image))])])
    r=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+os.environ.get('OPENROUTER_API_KEY','ajoutee-par-le-proxy')})
    j=json.load(urllib.request.urlopen(r,timeout=60)); t=j['choices'][0]['message']['content']; return json.loads(t[t.index('{'):t.rindex('}')+1]),j.get('usage',{}).get('cost') or 0
def lire(path,modele=MODELE):
    x,prix=demande(encode(path,1280),Q,modele)
    if x.get('lumiere')=='franche':
        try:
            grande=encode(path,1920); y,p=demande(grande,QL,modele); prix+=p; n=float(y['soleil']); x['lumiere']='franche' if n>=50 else 'voilee' if n>=20 else 'plate'
            if n>=50:
                y,p=demande(grande,QC,CONFIRME); prix+=p
                if y.get('lumiere') in('voilee','plate'): x['lumiere']='voilee'
        except Exception as e: print('question sur les ombres sans réponse',path,repr(e)[:120])   # on garde la dernière réponse obtenue
    x['ciel']={'blue':'bleu','ciel bleu':'bleu'}.get(x.get('ciel'),x.get('ciel'))   # variantes que le modèle écrit parfois
    if x.get('ciel')!='nuit' and isinstance(x.get('visibilite'),(int,float)):   # sous 45 sur 100, la suite du calcul met la webcam dans le nuage
        if x.get('dans_le_nuage') is True: x['ciel']='couvert'; x['visibilite']=min(x['visibilite'],40)
        elif x.get('dans_le_nuage') is False:
            if x.get('plafond_bas') is True and x['ciel'] in('voile','eclaircies'): x['ciel']='couvert'   # soleil deviné à travers un plafond bas
            x['visibilite']=max(x['visibilite'],50)
    return x,prix
CIEL={'bleu','eclaircies','voile','couvert','nuit'}
def ecrire(C,L,par,out=H+'/site/webcams.json'):
    """L : {id: lecture}. Écarte toute lecture hors format et toute image de plus de 90 minutes."""
    now=dt.datetime.now(dt.timezone.utc); r=[]
    for c in C:
        x=L.get(c[0])
        if not c[1] or not x or not c[3]: continue
        if x.get('ciel_visible') is False and x.get('dans_le_nuage') is not True and (x.get('visibilite') or 0)>=45: print('pas de ciel sur l\'image',c[0]); continue   # caméra tournée vers le sol
        t=parsedate_to_datetime(c[3]); v=x.get('visibilite')
        if (now-t).total_seconds()>5400 or x.get('ciel') not in CIEL or not isinstance(v,(int,float)) or not 0<=v<=100: print('écartée',c[0],t,x); continue
        n,lo,la,al=LIEU[c[0]]; r.append(dict(n=n,lon=lo,lat=la,alt=al,t=t.isoformat(),ciel=x['ciel'],vis=round(v),sol=x.get('soleil_au_sol') is True,mer=x.get('mer_de_nuages') is True,neige=x.get('neige') is True,lum=x.get('lumiere') if x.get('lumiere') in('franche','voilee','plate') else None,note=str(x.get('note',''))[:120]))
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
