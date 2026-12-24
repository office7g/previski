"""Lignes de crête entre les vallées : à quelle station appartient un point (même calcul que geo.py)"""
import numpy as np
# lignes de crête entre vallées
RCM=[(6.58,45.46),(6.583,45.43),(6.5895,45.415),(6.6016,45.405),(6.6052,45.4011),(6.6062,45.3892),(6.6093,45.3825),(6.6115,45.3714),(6.6221,45.3621),(6.6307,45.356),(6.6428,45.3428),(6.6569,45.333),(6.66,45.30)]
RMB=[(6.52,45.46),(6.5232,45.4202),(6.5336,45.4058),(6.536,45.3922),(6.546,45.3812),(6.5501,45.376),(6.5578,45.3635),(6.5676,45.3533),(6.5726,45.338),(6.5798,45.3185),(6.5811,45.3142),(6.5948,45.3117),(6.6136,45.312)]
ROR=[(6.50,45.2447),(6.5335,45.252),(6.561,45.2632),(6.5669,45.2657),(6.5778,45.2651),(6.5957,45.266),(6.61,45.265),(6.624,45.262)]
def xat(R,y): 
    a=sorted((q,p) for p,q in R); return np.interp(y,[q for q,_ in a],[p for _,p in a])
def sector(lo,la):
    if la<np.interp(lo,[p for p,_ in ROR],[q for _,q in ROR]): return 'Orelle'
    if la>=45.312 or lo>6.6175:
        if lo>xat(RCM,la) and la>45.333: return 'Courchevel'
        if lo>xat(RMB,la): return 'Méribel'
    if la<45.3105 and lo>6.545: return 'Val Thorens'
    return 'Saint-Martin' if la>45.348 else 'Les Menuires'
