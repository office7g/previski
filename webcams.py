"""Télécharge les images des webcams principales, telles que publiées en aperçu sur les3vallees.com -> webcams/*.jpg"""
import re,html,os,urllib.request
from concurrent.futures import ThreadPoolExecutor
H=os.path.dirname(os.path.abspath(__file__)); B='https://www.les3vallees.com/en/live/webcams/'
CAMS={'saulire':'courchevel','mont-vallon':'meribel','la-masse':'les-menuires','cime-caron':'val-thorens','orelle-sommet':'orelle','saint-martin':'saint-martin-de-belleville'}
# nom affiché, longitude, latitude, altitude
LIEU={'saulire':('La Saulire',6.6101,45.383,2700),'mont-vallon':('Mont Vallon',6.6096,45.3286,2952),'la-masse':('La Masse',6.5095,45.2968,2804),'cime-caron':('Cime Caron',6.5603,45.2639,3200),'orelle-sommet':('Orelle, Plan Bouchet',6.5699,45.2462,2350),'saint-martin':('Saint-Martin',6.505,45.38,1450)}
def get(u): 
    r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (previsions perso)'}),timeout=30); return r.read(),r.headers,r.url
def cam(kv):
    n,p=kv
    try:
        t=get(B+p)[0].decode(); u=html.unescape(re.search(r'property="og:image" content="([^"]+)"',t)[1]); d,h,f=get(u)
        os.makedirs(H+'/webcams',exist_ok=True); q=f'{H}/webcams/{n}.jpg'; open(q,'wb').write(d); return n,q,len(d),h.get('Last-Modified'),h.get('Content-Type'),f.split('?')[0]
    except Exception as e: return n,None,str(e)
def toutes():
    with ThreadPoolExecutor(6) as ex: return list(ex.map(cam,CAMS.items()))
if __name__=='__main__':
    from PIL import Image
    for r in toutes(): print(r, Image.open(r[1]).size if r[1] else '')
