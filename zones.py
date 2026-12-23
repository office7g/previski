"""Range les pistes et les sommets dans de grandes zones de ski -> site/zones.json
Les numéros sont ceux de site/pistes.json et site/sommets.json : à revoir si ces fichiers sont refaits."""
import json,os
H=os.path.dirname(os.path.abspath(__file__))
# nom, vallée, sommets, pistes
Z=[('Moriond (1650)','Courchevel',['Le Signal'],[3,5,8,11,12,20,30,34,37,39,41,42,43,49,57,58,64,69,70,74,79,82,83]),
('Chanrossa et les Creux','Courchevel',['Chanrossa'],[18,19,21,29,47,51,67,75,77,78]),
('Saulire, côté Courchevel','Courchevel',['Saulire','Vizelle'],[22,25,26,36,38,55,62,65,80,87,89,91]),
('Verdons et Pralong (1850)','Courchevel',[],[0,1,6,7,9,10,13,45,56,60,68,71,72,76,84,88,92]),
('Chenus et Col de la Loze','Courchevel',['Les Chenus','Col de la Loze'],[2,4,15,23,24,27,31,44,50,52,53,54,63,85]),
('La Tania','Courchevel',[],[14,35,59,61,66]),
('Le Praz','Courchevel',[],[16,17,32,46,48,81,86]),
('Courchevel Village (1550)','Courchevel',[],[28,33,40,73,90]),
('Mont Vallon','Méribel',['Mont Vallon'],[158,164,193]),
('Mottaret, sous les 3 Marches','Méribel',[],[147,152,155,156,181,182,184,192,195,206,208,213]),
('Tougnète','Méribel',['Roc de Tougne','Tougnète'],[148,150,157,162,163,165,169,172,174,183,186,190,196,200,215]),
('Roc de Fer','Méribel',['Roc de Fer'],[153,161,168,170,171,177,178,179,187,201,205,209,211,214,216]),
('Saulire, côté Méribel','Méribel',[],[146,149,159,160,166,167,176,188,191,194,207,210]),
('Altiport de Méribel et Loze','Méribel',[],[151,154,173,175,180,185,189,197,198,199,202,203,204,212]),
('Saint-Martin','Saint-Martin',['Cherferie'],list(range(225,239))),
('Roc des 3 Marches','Les Menuires',['Roc des 3 Marches'],[93,96,97,101,102,104,106,114,122,124,126,139,145]),
('Mont de la Chambre','Les Menuires',['Mont de la Chambre'],[94,95,98,99,100,103,107,108,110,111,113,116,117,118,121,129,131,132,133,135,136,138,140,143]),
('La Masse','Les Menuires',['Pointe de la Masse'],[105,109,112,115,119,120,123,125,127,128,130,134,141,142,144]),
('Cime Caron','Val Thorens',['Cime Caron'],[261,262,263,266,271,285]),
('Boismint','Val Thorens',['Boismint'],[137,242,243,245,246,247,251,274,277,278,280,281,298]),
('Col de Thorens et Moraine','Val Thorens',['Col de Rosaël','Col de Thorens (Face Nord)','Moraine','Portette'],[244,256,259,270,272,276,282,283,284,287,290,292,300,302]),
('Péclet et Lac Blanc','Val Thorens',['Glacier de Péclet','Lac Blanc'],[239,241,249,252,254,260,267,268,279,295,299,301]),
('Col de la Chambre','Val Thorens',['Col de la Chambre'],[248,250,257,258,265,275,286,288,289,291,297]),
('Bas de Val Thorens','Val Thorens',[],[240,253,255,264,269,273,293,294,296]),
('Orelle','Orelle',['Pointe du Bouchet'],list(range(217,225)))]
P=json.load(open(H+'/site/pistes.json')); S=[s[0] for s in json.load(open(H+'/site/sommets.json'))]
vu=sorted(i for z in Z for i in z[3]); assert vu==list(range(len(P))),(set(range(len(P)))-set(vu),[i for i in set(vu) if vu.count(i)>1])
assert sorted(s for z in Z for s in z[2])==sorted(S),set(S)-{s for z in Z for s in z[2]}
json.dump([dict(n=n,s=s,m=[S.index(x) for x in m],p=p) for n,s,m,p in Z],open(H+'/site/zones.json','w'),ensure_ascii=False,separators=(',',':'))
if __name__=='__main__':
    for n,s,m,p in Z: c=[P[i]['c'] for i in p]; print(f"{n:38}{s:13}{len(p):3} pistes  {min(P[i]['b'] for i in p)}-{max(P[i]['t'] for i in p)} m",{k:c.count(k) for k in('verte','bleue','rouge','noire')})
