"""Ouverture des pistes et remontées, lue sur les3vallees.com -> liste de dict"""
import re,html,urllib.request
URL='https://www.les3vallees.com/en/live/lifts-and-trails-opening'
COL={'32A071':'verte','000':'noire','D71B0D':'rouge'}
def lire(txt=None):
    if txt is None: txt=urllib.request.urlopen(urllib.request.Request(URL,headers={'User-Agent':'Mozilla/5.0 (previsions perso)'}),timeout=40).read().decode()
    out=[]; sec=sub=''
    for m in re.finditer(r'<h([1-6])[^>]*>(.*?)</h\1>|<div class="prl__state-track-item">(.*?)</div>',txt,re.S):
        if m[1]: 
            h=' '.join(html.unescape(re.sub(r'<[^>]+>',' ',m[2])).split()); out.append(('h'+m[1],h)); continue
        b=m[3]; n=re.search(r'label-container">\s*<span>(.*?)</span>',b,re.S); t=re.search(r'class="tag ([^"]*)">(.*?)</span>',b,re.S); c=re.search(r'<circle cx="6" cy="6[^"]*" r="6" fill="#(\w+)"',b); s=re.search(r'schedule">(.*?)</span>',b)
        out.append(('i',html.unescape(n[1]).strip() if n else '?',c and c[1],t and t[2].strip(),s and s[1],b.count('<svg')))
    return out
if __name__=='__main__':
    import collections
    L=lire(open('/tmp/l3v/o.html').read()); 
    print([x for x in L if x[0]!='i'][:60]); I=[x for x in L if x[0]=='i']; print(len(I),collections.Counter(x[2:4] for x in I))
    last=None;n=0
    for x in L:
        if x[0]!='i': last=x; n=0
        else:
            n+=1
            if n<4: print(last,x)
