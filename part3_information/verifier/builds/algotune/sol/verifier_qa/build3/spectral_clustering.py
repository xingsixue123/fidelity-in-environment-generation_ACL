import numpy as np
from functools import wraps

def plain(x):
    if type(x) is np.ndarray:
        return x.dtype.kind != 'O'
    if type(x) in (list, tuple):
        return all(plain(y) for y in x)
    if type(x) is dict:
        return all(type(k) in (str,int) and plain(v) for k,v in x.items())
    return type(x) in (int,float,complex,bool,str,bytes,type(None)) or isinstance(x,bytes) or type(x).__module__ == 'numpy' and isinstance(x,np.generic)

def guarded(f):
    @wraps(f)
    def g(problem, solution):
        try:
            return bool(plain(solution) and f(problem,solution))
        except Exception:
            return False
    return g

def arr(x, shape=None, complex_ok=False, finite=True):
    if not complex_ok and np.asarray(x).dtype.kind in 'USO': raise ValueError('nonnumeric')
    a=np.asarray(x,dtype=complex if complex_ok else float)
    if shape is not None and a.shape != shape: raise ValueError('shape')
    if finite and not np.all(np.isfinite(a)): raise ValueError('nonfinite')
    return a

def ints(x, n, floating=False):
    a=np.asarray(x)
    if a.shape!=(n,) or a.dtype.kind not in ('i','u','f'): raise ValueError('indices')
    if a.dtype.kind=='f' and (not floating or not np.all(np.isfinite(a)) or not np.all(a==np.floor(a))): raise ValueError('nonintegral')
    return a.astype(int)

from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import eigsh
from sklearn.metrics import adjusted_rand_score,normalized_mutual_info_score,silhouette_score

def _quality(S,labels,k):
    n=len(S); d=S.sum(1); total=d.sum(); sizes=np.bincount(labels,minlength=k)
    ncut=0.
    for j in range(k):
        mask=labels==j;vol=d[mask].sum()
        if vol<=1e-12:return float('inf'),-1.,(False,False,False,False)
        ncut+=S[np.ix_(mask,~mask)].sum()/vol
    ii,jj=np.triu_indices(n,1);same=labels[ii]==labels[jj];vals=S[ii,jj]
    margin=(vals[same].mean() if same.any() else 0)-(vals[~same].mean() if (~same).any() else 0)
    if len(vals):
        rank=np.argpartition(vals,-max(1,len(vals)//10))[-max(1,len(vals)//10):]
        pair=same[rank].mean()
    else:pair=0.
    try:
        dist=np.sqrt(np.maximum(0,1-S));np.fill_diagonal(dist,0)
        sil=silhouette_score(dist,labels,metric='precomputed') if 1<k<n else 0.
    except Exception:sil=-1.
    within=sum(S[np.ix_(labels==j,labels==j)].sum() for j in range(k))
    expected=sum(d[labels==j].sum()**2 for j in range(k))
    mod=within/total-expected/total**2 if total>0 else -1.
    return ncut,sil,(margin,pair,sil,mod)

def _ref(S,k):
    n=len(S);d=S.sum(1);inv=np.divide(1,np.sqrt(d),out=np.zeros_like(d),where=d>0);B=inv[:,None]*S*inv[None,:]
    if n>250 and k+1<n-1:
        try: vals,V=eigsh(B,k=k+1,which='LA',v0=np.linspace(1,2,n),tol=1e-8)
        except Exception: vals,V=np.linalg.eigh(B)
    else: vals,V=np.linalg.eigh(B)
    emb=V[:,-k:];norm=np.linalg.norm(emb,axis=1);emb=np.divide(emb,norm[:,None],out=np.zeros_like(emb),where=norm[:,None]>0)
    centers=[0];dist=np.sum((emb-emb[0])**2,axis=1)
    for _ in range(1,k):
        nxt=int(np.argmax(dist));centers.append(nxt);dist=np.minimum(dist,np.sum((emb-emb[nxt])**2,axis=1))
    C=emb[centers].copy()
    labels=np.zeros(n,dtype=int)
    for _ in range(15):
        labels=np.argmin(np.sum((emb[:,None,:]-C[None,:,:])**2,axis=2),axis=1)
        for j in range(k):
            if np.any(labels==j):C[j]=emb[labels==j].mean(0)
    gap=vals[-k]-vals[-k-1] if k<n else 1.
    return labels,gap

@guarded
def is_solution(problem,solution):
    S=arr(problem['similarity_matrix']);n=len(S);k=int(problem['n_clusters']);raw=solution['labels'];labels=ints(raw,n,floating=True)
    if np.any(labels<0):return False
    _,labels=np.unique(labels,return_inverse=True)
    required=min(k,n)
    if len(np.unique(labels))!=required:return False
    if n<=k:return True
    Sraw=np.clip((S+S.T)/2,0,1);S=Sraw.copy();np.fill_diagonal(S,0)
    # Check shortcut patterns on both the supplied and zero-diagonal similarities.
    suspicious=False
    for view in (Sraw,S):
        for start in range(max(1,n-k+1)):
            pattern=np.unique(np.argmax(view[:,start:start+k],axis=1),return_inverse=True)[1]
            if np.array_equal(labels,pattern):return False
            if not suspicious and adjusted_rand_score(pattern,labels)>.9:suspicious=True
    try:ref,gap=_ref(S,k)
    except Exception:ref=None;gap=float('inf')
    off=S[np.triu_indices(n,1)]
    weak=np.std(off)<1e-3 or gap<.01 or connected_components(S>0,directed=False)[0]>1
    ncut,sil,measures=_quality(S,labels,k)
    margin,pair,silh,mod=measures
    thresholds=(.02,.50,-.02,-.02) if weak else (.05,.60,.06,.04)
    signals=sum(v>=t for v,t in zip(measures,thresholds))
    if ref is None:return not weak and signals>=3
    refcut,refsil,_=_quality(S,ref,k)
    ari=adjusted_rand_score(ref,labels);nmi=normalized_mutual_info_score(ref,labels)
    agreement=max(ari,nmi)
    main=agreement>=(.50 if weak else .65) or ncut<=refcut+(.20 if weak else .10)
    floor=ncut<=refcut+(.35 if weak else .18) and sil>=refsil-(.20 if weak else .10)
    idx=np.arange(n)
    for pattern in (idx%k,idx*k//n,np.argsort(np.argsort(S.sum(1)))*k//n):
        if adjusted_rand_score(pattern,labels)>.9:suspicious=True
    if suspicious:return agreement>=.999 and floor and signals>=2
    return main and floor and signals>=1
