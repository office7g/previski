"""Télécharge les images des webcams d'altitude, telles que publiées en aperçu sur les3vallees.com -> webcams/*.jpg"""
import re,html,os,urllib.request,urllib.error,datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__)); B='https://www.les3vallees.com/en/live/webcams/'
CAMS={'saulire':'courchevel','mont-vallon':'meribel','la-masse':'les-menuires','cime-caron':'val-thorens','orelle-sommet':'orelle','saint-martin':'saint-martin-de-belleville',
 'mont-de-la-chambre':'les-menuires?webcam=webcam-les-menuires-mont-de-la-chambre',
 'roc-des-3-marches':'les-menuires?webcam=webcam-les-menuires-roc-des-3-marches',
 'tougnete':'meribel?webcam=webcam-meribel-tougnete',
 'col-de-la-loze':'courchevel?webcam=webcam-courchevel-col-de-la-loze',
 'roc-de-fer':'meribel?webcam=webcam-meribel-roc-de-fer',
 'chenus':'courchevel?webcam=webcam-courchevel-les-chenus',
 'val-thorens':'val-thorens?webcam=webcam-val-thorens-station','les-menuires':'les-menuires?webcam=webcam-les-menuires-la-croisette',
 # images publiées par valthorens.com, courchevel, meribel (adresses directes)
 'funitel-thorens':'https://api.skaping.com/Iz0R-K010-VJyC-XPp2-5OrM/media/latest/large.jpg',
 'lac-blanc':'https://api.skaping.com/hHWSy-HBjoG-tdsPH-6rEFl/media/latest/large.jpg',
 'funitel-3-vallees':'https://api.skaping.com/4sJn-4879-A5wg-RWfm-8RKG/media/latest/large.jpg',
 'boismint':'https://api.skaping.com/I1rwn-sAA3s-Qcsnp-IwOmx/media/latest/large.jpg',
 'pointe-du-bouchet':'https://www.trinum.com/ibox/FTPCam/mega_val_thorens_tyrolienne.jpg',
 'signal':'s3:courchevel/le-signal',
 'bouc-blanc':'https://api.skaping.com/media/getLatest?format=jpg&quality=large&api_key=FmmXV-jv9jD-b2a56-5wAQW',
 'courchevel-1850':'https://api.skaping.com/media/getLatest?format=jpg&quality=large&api_key=VLkw8-AYUpn-cHxmH-Ayesm',
 'altiport':'https://www.trinum.com/ibox/ftpcam/courchevel-mairie_altiport.jpg',
 'enverses':'https://api.skaping.com/media/getLatest?format=jpg&quality=large&api_key=ZDiQZ-ikTEo-FoU0J-lsJ1W',
 'mottaret':'https://www.trinum.com/ibox/ftpcam/meribel_front-de-neige.jpg',
 'chaudanne':'https://www.trinum.com/ibox/ftpcam/meribel_meribel-chaudanne-1440.jpg'}
# nom affiché, longitude, latitude, altitude
LIEU={'saulire':('La Saulire',6.6101,45.383,2700),'mont-vallon':('Mont Vallon',6.6096,45.3286,2952),'la-masse':('La Masse',6.5095,45.2968,2804),'cime-caron':('Cime Caron',6.5603,45.2639,3200),'orelle-sommet':('Orelle, Plan Bouchet',6.5699,45.2462,2350),'saint-martin':('Saint-Martin',6.505,45.38,1450),
 'mont-de-la-chambre':('Mont de la Chambre',6.5786,45.3185,2850),
 'roc-des-3-marches':('Roc des 3 Marches',6.5725,45.338,2704),
 'tougnete':('Tougnète',6.558,45.364,2430),
 'col-de-la-loze':('Col de la Loze',6.6021,45.407,2304),
 'roc-de-fer':('Roc de Fer',6.5361,45.3927,2290),
 'chenus':('Les Chenus',6.6141,45.4063,2240),
 'val-thorens':('Val Thorens',6.58,45.298,2300),'les-menuires':('Les Menuires',6.537,45.324,1850),
 'funitel-thorens':('Col de Thorens', 6.5958, 45.2661, 2970),
 'lac-blanc':('Lac Blanc', 6.6065, 45.2966, 2750),
 'funitel-3-vallees':('Col de la Chambre', 6.5818, 45.3124, 2800),
 'boismint':('Boismint', 6.5513, 45.2813, 2660),
 'pointe-du-bouchet':('Pointe du Bouchet', 6.5999, 45.2556, 3190),
 'signal':('Le Signal', 6.6606, 45.3851, 2250),
 'bouc-blanc':('Bouc Blanc, La Tania', 6.6084, 45.4177, 1870),
 'courchevel-1850':('Courchevel 1850', 6.6335, 45.415, 1850),
 'altiport':('Altiport de Courchevel', 6.6345, 45.3975, 2000),
 'enverses':('Les Enverses', 6.5218, 45.3148, 2108),
 'mottaret':('Méribel-Mottaret', 6.579, 45.371, 1730),
 'chaudanne':('Méribel, La Chaudanne', 6.565, 45.3965, 1440)}
def get(u): 
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (previsions perso)'}),timeout=30); return r.read(),r.headers,r.url
def image(p):
    if p.startswith('s3:'):  # image rangée toutes les 10 min sous l'heure de Paris, publiée 2 à 3 min plus tard
        t=dt.datetime.now(ZoneInfo('Europe/Paris'))-dt.timedelta(minutes=2)
        for k in range(4):
            x=t-dt.timedelta(minutes=t.minute%10+10*k)
            try: return get(f'https://skaping.s3.gra.io.cloud.ovh.net/{p[3:]}/{x:%Y/%m/%d}/large/{x:%H-%M}.jpg')
            except urllib.error.HTTPError: pass
        raise RuntimeError('aucune image récente')
    if p.startswith('https:'): return get(p)
    return get(html.unescape(re.search(r'property="og:image" content="([^"]+)"',get(B+p)[0].decode())[1]))
def cam(kv):
    n,p=kv
    try:
        d,h,f=image(p)
        os.makedirs(H+'/webcams',exist_ok=True); q=f'{H}/webcams/{n}.jpg'; open(q,'wb').write(d); return n,q,len(d),h.get('Last-Modified'),h.get('Content-Type'),f.split('?')[0]
    except Exception as e: return n,None,str(e)
def toutes():
    with ThreadPoolExecutor(12) as ex: return list(ex.map(cam,CAMS.items()))
if __name__=='__main__':
    from PIL import Image
    for r in toutes(): print(r, Image.open(r[1]).size if r[1] else '')
