"""Mesures sur place : vent des stations OpenWindMap et bulletin neige des domaines (les3vallees.com) -> mesures.json"""
import datetime as dt,html,json,re,urllib.request
from concurrent.futures import ThreadPoolExecutor
# id OpenWindMap : nom affiché, altitude
VENT={353:('Col de la Loze',2300),820:("Plan de l'Eau, Boismint",None),813:('Téton, au-dessus de Saint-Martin',None)}
STATIONS={'Courchevel':'courchevel','Méribel':'meribel','Les Menuires':'les-menuires','Saint-Martin':'saint-martin-de-belleville','Val Thorens':'val-thorens','Orelle':'orelle'}
QUAL={'Powder':'poudreuse','Fresh snow':'fraîche','Soft':'douce','Hard':'dure','Packed':'damée','Icy':'glacée','Wet':'humide','Spring snow':'de printemps'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (previsions perso)'}),timeout=30).read().decode()
def vent(i):
    from dem import alt
    try:
        d=json.loads(get(f'https://api.openwindmap.org/v1/live-with-meta/{i}'))['data']; m,o=d['measurements'],d['location']; t=dt.datetime.fromisoformat(m['date'].replace('Z','+00:00'))
        if (dt.datetime.now(dt.timezone.utc)-t).total_seconds()>3600 or m['wind_speed_avg'] is None or m['wind_speed_max'] is None: print('station muette',i,t); return None
        # capteur pris par le givre : il affiche zéro pendant des heures (Col de la Loze, du 20 au 23/12/2026)
        d0=(t-dt.timedelta(hours=3)).strftime('%Y-%m-%dT%H:%M:%SZ'); a=json.loads(get(f'https://api.openwindmap.org/v1/archive/{i}?start={d0}&stop={(t+dt.timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")}')); k=a['legend'].index('wind_speed_max'); r=[x[k] for x in a['data'] if x[k] is not None]
        if len(r)>=6 and sum(x<1 for x in r)>.6*len(r): print('capteur bloqué à zéro, ignoré :',VENT[i][0]); return None
        n,a=VENT[i]; return dict(n=n,lon=o['longitude'],lat=o['latitude'],alt=a or round(float(alt(o['longitude'],o['latitude']))),t=t.isoformat(),moy=round(m['wind_speed_avg']),raf=round(m['wind_speed_max']))
    except Exception as e: print('station en échec',i,repr(e)[:150]); return None
def neige(kv):
    n,p=kv
    try:
        s=re.sub(r'<(script|style|svg)[^>]*>.*?</\1>',' ',get('https://www.les3vallees.com/en/live/weather/'+p),flags=re.S)
        s=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','|',s))); s=s[s.index('Today -'):]; s=re.split(r'Daily report',s)[0]
        c=[x.strip() for x in s.split('|') if x.strip()]; k=lambda a,b: c[c.index(a)+1:c.index(b)]
        cm=[int(x) for x in re.findall(r'(\d+)[\s|]*cm','|'.join(k('Snowfall','Last snowfall')))]; q=[QUAL.get(x) for x in k('Snow quality','Snowfall')]
        lieux=re.findall(r'\|\s*([^|]+?)[\s|]+(\d{3,4})m',s); r=re.search(r'(\d)/5',s); m=re.search(r'Last update[\s|]*(\d\d/\d\d/\d{4})',s)
        if not cm or len(cm)!=len(lieux): print('bulletin neige incomplet',n,cm,lieux); return None
        return dict(s=n,maj=m and m[1],risque=int(r[1]) if r else None,l=[[a.strip(),int(b),x,(q+[None]*2)[i]] for i,((a,b),x) in enumerate(zip(lieux,cm))])
    except Exception as e: print('bulletin neige en échec',n,repr(e)[:150]); return None
def toutes():
    with ThreadPoolExecutor(6) as ex: return dict(vent=[x for x in ex.map(vent,VENT) if x],neige=[x for x in ex.map(neige,STATIONS.items()) if x])
if __name__=='__main__': print(json.dumps(toutes(),ensure_ascii=False,indent=0))
