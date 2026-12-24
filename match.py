import json,re,unicodedata,difflib
from etat import lire,COL
VAL={'Courchevel':'Cour','Méribel':'Meri','Les Menuires':'Les ','Saint-Martin':'Les ','Val Thorens':'Val ','Orelle':'Val '}
STOP={'piste','de','du','des','la','le','les','l','d','et','the'}
def norm(s):
    s=unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode(); s=re.sub(r'\b(bd|bld|blvd|bvd|boul)\b\.?','boulevard',s); s=re.sub(r'\bst\b','saint',s)
    return ' '.join(w for w in re.findall(r'[a-z0-9]+',s) if w not in STOP)
# nos noms (OpenStreetMap) -> noms du site officiel, quand l'orthographe ou le découpage diffère
ALIAS={('Cour','boulevard amoureux'):['amoureux'],('Cour','chemin vizelle combe saulire'):['vizelle combe'],('Cour','coq'):['coqs'],('Cour','murettes'):['murette'],('Cour','petites bosses'):['petite bosse'],
('Meri','bouvreuil bleu'):['bouvreuil bleue'],('Meri','chamois'):['chamois 1','chamois 2'],('Meri','chardonneret'):['chardonneret bleue'],('Meri','lac chambre'):['lac chambre bleue'],('Meri','mauduit'):['mauduit 1','mauduit 2','mauduit 3'],
('Les ','bettex'):['bettex bas','bettex haut'],('Les ','boulevard gury'):['boulevard guri'],('Les ','frederic covili'):['fred covili'],('Les ','leo lacroix'):['leo lacroix bas','leo lacroix haut'],('Les ','liberty ride'):['liberty ride masse'],('Les ','paturages'):['paturages bas','paturages haut'],('Les ','violette'):['violette bas','violette haut'],('Les ','gros tougne'):['gros tougne bas','gros tougne haut'],('Les ','alpage'):['alpage bas','alpage haut'],
('Val ','arolles'):['arolle'],('Val ','boulevard lauzes'):['lauzes'],('Val ','fond'):['fond bas','fond haut'],('Val ','goitschel'):['marielle goitschel'],('Val ','niverolles'):['niverolle'],('Val ','traversee deux lacs'):['traversee 2 lacs'],('Val ','traversee montaulever'):['traversee montaulever vt']}
# remontées qui desservent chaque sommet ; une seule ouverte suffit
ACCES={'Cime Caron':['Val cime caron','Val orelle caron'],'Pointe du Bouchet':['Val bouchet'],'Col de Rosaël':['Val rosael','Val grand fond'],'Col de Thorens (Face Nord)':['Val face nord','Val thorens'],'Glacier de Péclet':['Val peclet'],'Moraine':['Val moraine'],'Portette':['Val portette'],'Lac Blanc':['Val lac blanc'],'Boismint':['Val boismint'],'Col de la Chambre':['Val 3 vallees'],'Mont de la Chambre':['Les mont chambre','Les bruyeres 2','Meri cote brune'],'Roc des 3 Marches':['Les roc 2','Les granges','Meri bouquetin'],'Pointe de la Masse':['Les pointe masse'],'Mont Vallon':['Meri mont vallon'],'Roc de Tougne':['Meri roc tougne'],'Tougnète':['Meri tougnete 2','Les saint martin express'],'Cherferie':['Meri cherferie'],'Roc de Fer':['Meri olympic'],'Saulire':['Cour saulire','Meri saulire 2','Meri pas lac 2'],'Vizelle':['Cour vizelle','Cour marmottes','Cour suisses'],'Chanrossa':['Cour chanrossa','Cour roc merlet'],'Le Signal':['Cour signal','Cour chapelets'],'Les Chenus':['Cour chenus'],'Col de la Loze':['Cour dou lanches','Cour loze a','Cour loze b','Meri loze']}
def statut(t): return {'Opened':2,'Forecast':1,'Closed':0,'Closed (off season)':0}.get(t,-1)
def table(L):
    v='';P={};R={}
    for x in L:
        if x[0]!='i': v=x[1][:4] if x[0]=='h4' else ('' if x[0] in('h2','h3') else v); continue
        if not v or statut(x[3])<0: continue
        if x[2] in('32A071','00A0FF','D71B0D','000'): P.setdefault((v,norm(x[1])),[]).append(({'32A071':'verte','00A0FF':'bleue','D71B0D':'rouge','000':'noire'}[x[2]],statut(x[3]),x[1]))
        elif x[2] is None: R.setdefault((v,norm(x[1])),[]).append((statut(x[3]),x[1]))
    return P,R
def pistes(runs,P):
    """-1 inconnu, 0 fermée, 1 prévue, 2 ouverte, 3 ouverte en partie. Même vallée et même nom exigés (ou ALIAS) ; la couleur départage les homonymes."""
    out=[]
    for r in runs:
        k=(VAL[r['s']],norm(r['n'])); s=set(); manque=False
        for n in ([k[1]] if k in P else ALIAS.get(k,[])):
            c=P.get((k[0],n),[])
            if len(c)>1: c=[x for x in c if x[0]==r['c']] or c
            s|={x[1] for x in c}; manque|=not c
        out.append(-1 if manque or not s else s.pop() if len(s)==1 else 3 if 2 in s else 1)
    return out
def sommets(som,R):
    out=[]
    for x in som:
        s=[e[0] for a in ACCES[x[0]] for e in R.get((a[:4],a[4:].strip()),[])]
        out.append(max(s) if s else -1)
    return out
def etat(runs,som,txt=None,rm=None):
    """None si le site est illisible ou si presque tout est fermé (soir, nuit).
    rm reçoit l'état de chaque remontée : « vallée|nom » -> 0 fermée, 1 prévue, 2 ouverte"""
    P,R=table(lire(txt)); rm is not None and rm.update({v.strip()+'|'+k:max(x[0] for x in e) for (v,k),e in R.items()}); o=pistes(runs,P); m=sommets(som,R); vus=[x for x in o if x>=0]
    return o+m if len(vus)>150 and sum(x>0 for x in vus)>.25*len(vus) else None
if __name__=='__main__':
    runs=json.load(open('runs.json')); som=json.load(open('sommets.json')); e=etat(runs,som,open('/tmp/l3v/o.html').read()); n=len(runs)
    print({k:e[:n].count(k) for k in(-1,0,1,2,3)}); print('?',[r['n'] for r,q in zip(runs,e) if q==-1]); print('fermées',[r['n'] for r,q in zip(runs,e) if q==0]); print('partielles',[r['n'] for r,q in zip(runs,e) if q==3]); print(dict(zip([x[0] for x in som],e[n:])))
