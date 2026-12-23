"""Lecture à distance avec petit cache par blocs : l'index d'un fichier .om tient dans le dernier bloc, inutile de le relire variable par variable."""
import fsspec
class Fichier:
    BLOC=18  # 256 Ko
    def __init__(s,fs,p): s.fs,s.n,s.c=fs,fs.size(p),{}
    def __getattr__(s,k): return getattr(s.fs,k)
    def cat_file(s,path,start=None,end=None,**_):
        a,b=start>>s.BLOC,(end-1)>>s.BLOC
        for k in range(a,b+1):
            if k not in s.c: s.c[k]=s.fs.cat_file(path,start=k<<s.BLOC,end=min(s.n,(k+1)<<s.BLOC))
        return b''.join(s.c[k] for k in range(a,b+1))[start-(a<<s.BLOC):end-(a<<s.BLOC)]
def ouvre(fs,p):
    from omfiles import OmFileReader
    return OmFileReader.from_fsspec(Fichier(fs,p),p)
