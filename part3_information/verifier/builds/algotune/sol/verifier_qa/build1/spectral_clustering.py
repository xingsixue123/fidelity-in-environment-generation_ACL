import numpy as np
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score

def _ncut(S, degree, labels):
    total=0.0
    for lab in np.unique(labels):
        mask=labels==lab
        vol=float(degree[mask].sum())
        if vol<=0:return float('inf')
        total+=float(S[np.ix_(mask,~mask)].sum())/vol
    return total

def _sil(S, labels):
    if len(set(labels))<2 or len(set(labels))>=len(labels):return 0.0
    D=np.sqrt(np.maximum(0,1-S));np.fill_diagonal(D,0)
    return float(silhouette_score(D,labels,metric='precomputed'))

def _ref(S,k):
    n=len(S);degree=S.sum(axis=1)
    D=np.sqrt(np.maximum(degree,1e-15))
    L=np.eye(n)-S/D[:,None]/D[None,:]
    eig,vec=np.linalg.eigh(L)
    Z=vec[:,:k]
    norm=np.linalg.norm(Z,axis=1)
    Z=Z/np.maximum(norm[:,None],1e-15)
    center=[0]
    near=np.sum((Z-Z[0])**2,axis=1)
    for _ in range(1,k):
        idx=int(np.argmax(near));center.append(idx)
        near=np.minimum(near,np.sum((Z-Z[idx])**2,axis=1))
    C=Z[center].copy()
    labels=np.zeros(n,dtype=int)
    for _ in range(15):
        d2=np.sum((Z[:,None,:]-C[None,:,:])**2,axis=2)
        labels=np.argmin(d2,axis=1)
        for j in range(k):
            if np.any(labels==j):C[j]=Z[labels==j].mean(axis=0)
    return labels,eig

def _signals(S, degree, labels, weak):
    n=len(S);ii,jj=np.triu_indices(n,1);v=S[ii,jj]
    same=labels[ii]==labels[jj]
    margin=float(v[same].mean()-v[~same].mean()) if np.any(same) and np.any(~same) else -1.0
    top=max(1,int(np.ceil(.1*len(v))))
    pair=float(same[np.argpartition(v,-top)[-top:]].mean()) if len(v) else 0.0
    sil=_sil(S,labels)
    mass=float(degree.sum())
    modularity=0.0
    if mass>0:
        for lab in np.unique(labels):
            mask=labels==lab
            modularity+=float(S[np.ix_(mask,mask)].sum())/mass-(float(degree[mask].sum())/mass)**2
    levels=(.02,.50,-.02,-.02) if weak else (.05,.60,.06,.04)
    signals=[margin>=levels[0],pair>=levels[1],sil>=levels[2],modularity>=levels[3]]
    return sum(signals),sil

def _same_partition(a,b):
    if len(set(a))!=len(set(b)):return False
    for lab in set(b):
        if len(set(a[b==lab]))!=1:return False
    return True

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (bytes, int, float, bool, np.generic)):
        return True
    if type(x) is np.ndarray:
        if x.dtype.kind == 'O':
            ident = id(x)
            if ident in seen:
                return False
            seen.add(ident)
            try:
                return all(_plain(v, seen) for v in x.flat)
            finally:
                seen.remove(ident)
        return x.dtype.kind in 'biuf'
    if type(x) not in (dict, list, tuple):
        return False
    ident = id(x)
    if ident in seen:
        return False
    seen.add(ident)
    try:
        if type(x) is dict:
            return all(type(k) is str and _plain(v, seen) for k, v in x.items())
        return all(_plain(v, seen) for v in x)
    finally:
        seen.remove(ident)

def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution): return False
        if not isinstance(solution,dict):return False
        raw=np.asarray(solution['labels'])
        S=np.asarray(problem['similarity_matrix'],dtype=float)
        n=len(S);k=int(problem['n_clusters'])
        if raw.shape!=(n,) or raw.dtype.kind not in 'iuf' or not np.isfinite(raw).all():return False
        if np.any(raw<0) or np.any(raw!=np.floor(raw)):return False
        labels=raw.astype(int)
        if np.any(labels<0) or not np.array_equal(labels.astype(raw.dtype),raw):return False
        if len(set(labels))!=min(k,n):return False
        if n<=k:return True
        S=np.clip((S+S.T)/2,0,1);np.fill_diagonal(S,0)
        # An argmax of a fixed column window is a shortcut even when labels are permuted.
        near_window=False
        for start in range(n-k+1):
            shortcut=np.argmax(S[:,start:start+k],axis=1)
            if _same_partition(labels,shortcut):return False
            if not near_window and adjusted_rand_score(labels,shortcut)>=.90:near_window=True
        degree=S.sum(axis=1)
        ref=None; eig=None
        try:ref,eig=_ref(S,k)
        except Exception:pass
        off=S[np.triu_indices(n,1)]
        weak=bool(off.std()<1e-3 or connected_components(S>0,directed=False)[0]>1)
        if eig is not None and k<len(eig) and eig[k]-eig[k-1]<.01:weak=True
        count,sil=_signals(S,degree,labels,weak)
        if ref is None:return not weak and count>=3
        refcut=_ncut(S,degree,ref);cut=_ncut(S,degree,labels)
        _,refsil=_signals(S,degree,ref,weak)
        agree=max(adjusted_rand_score(ref,labels),normalized_mutual_info_score(ref,labels))
        agreement=.50 if weak else .65
        slack=.20 if weak else .10
        floorcut=.35 if weak else .18
        floorsil=.20 if weak else .10
        if not (agree>=agreement or cut<=refcut+slack):return False
        if count<1 or cut>refcut+floorcut or sil<refsil-floorsil:return False
        patterns=[np.arange(n)%k,np.minimum(k-1,np.arange(n)*k//n)]
        close=near_window or any(adjusted_rand_score(labels,p)>=.90 for p in patterns)
        if close and (agree<.95 or count<2):return False
        return True
    except Exception:return False
