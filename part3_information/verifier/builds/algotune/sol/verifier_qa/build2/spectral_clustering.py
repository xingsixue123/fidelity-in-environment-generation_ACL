import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import eigsh
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score


def _embedding(S, k):
    degree=S.sum(axis=1)
    inv=np.zeros_like(degree)
    inv[degree>0]=1/np.sqrt(degree[degree>0])
    N=inv[:,None]*S*inv[None,:]
    n=len(S)
    if n <= 80 or k+1 >= n:
        vals,vecs=np.linalg.eigh(N)
        order=np.argsort(vals)[::-1]
        vals,vecs=vals[order],vecs[:,order]
    else:
        vals,vecs=eigsh(csr_matrix(N),k=k+1,which='LA',v0=np.ones(n),tol=1e-7)
        order=np.argsort(vals)[::-1]
        vals,vecs=vals[order],vecs[:,order]
    E=vecs[:,:k]
    norms=np.linalg.norm(E,axis=1)
    E=E/np.maximum(norms[:,None],1e-15)
    gap=float(vals[k-1]-vals[k]) if len(vals)>k else 0.0
    return E,gap


def _reference(E,k):
    n=len(E)
    centers=[0]
    nearest=np.sum((E-E[0])**2,axis=1)
    for _ in range(1,k):
        idx=int(np.argmax(nearest))
        centers.append(idx)
        nearest=np.minimum(nearest,np.sum((E-E[idx])**2,axis=1))
    C=E[centers].copy()
    for _ in range(15):
        dist=np.sum((E[:,None,:]-C[None,:,:])**2,axis=2)
        labels=np.argmin(dist,axis=1)
        for j in range(k):
            mask=labels==j
            if mask.any(): C[j]=E[mask].mean(axis=0)
    return np.argmin(np.sum((E[:,None,:]-C[None,:,:])**2,axis=2),axis=1)


def _quality(S, labels, k, distance):
    n=len(S)
    degree=S.sum(axis=1)
    vol=degree.sum()
    ncut=0.0
    for j in np.unique(labels):
        mask=labels==j
        v=degree[mask].sum()
        if v<=0: ncut+=1
        else: ncut+=S[np.ix_(mask,~mask)].sum()/v
    same=labels[:,None]==labels[None,:]
    tri=np.triu_indices(n,1)
    pairs=same[tri]
    sim=S[tri]
    within=sim[pairs]
    between=sim[~pairs]
    margin=float(within.mean()-between.mean()) if len(within) and len(between) else -1
    take=max(1,int(np.ceil(.1*len(sim))))
    top=np.argpartition(sim,-take)[-take:]
    pair_rate=float(pairs[top].mean())
    if 1 < len(np.unique(labels)) < n:
        sil=float(silhouette_score(distance,labels,metric='precomputed'))
    else:
        sil=-1.0
    modularity=(S[same].sum()-sum(degree[labels==j].sum()**2 for j in np.unique(labels))/max(vol,1e-15))/max(vol,1e-15)
    return ncut,margin,pair_rate,sil,float(modularity)


def _is_shortcut(labels,S,k):
    n=len(labels)
    def same_partition(a,b):
        forward={}; backward={}
        for x,y in zip(a,b):
            if x in forward:
                if forward[x]!=y: return False
            else: forward[x]=y
            if y in backward:
                if backward[y]!=x: return False
            else: backward[y]=x
        return True
    for start in range(max(0,n-k+1)):
        pattern=np.argmax(S[:,start:start+k],axis=1)
        if same_partition(labels,pattern):
            return True,True
    blocks=np.minimum(k-1,np.arange(n)*k//n)
    modulo=np.arange(n)%k
    return False,max(adjusted_rand_score(labels,blocks),adjusted_rand_score(labels,modulo)) >= .9


def is_solution(problem, solution) -> bool:
    try:
        raw=np.asarray(problem['similarity_matrix'],dtype=float)
        n=len(raw)
        k=int(problem['n_clusters'])
        if not isinstance(solution,dict) or 'labels' not in solution or n==0 or k<1:
            return False
        values=np.asarray(solution['labels'])
        if values.shape!=(n,) or not np.issubdtype(values.dtype,np.number) or not np.isfinite(values).all():
            return False
        labels=values.astype(int)
        if np.any(values != labels) or np.any(labels<0) or len(set(labels.tolist()))!=min(n,k): return False
        if n<=k or k==1: return True
        S=np.clip((raw+raw.T)/2,0,1)
        np.fill_diagonal(S,0)
        direct,other=_is_shortcut(labels,S,k)
        if direct: return False
        try:
            E,gap=_embedding(S,k)
            ref=_reference(E,k)
            have_ref=len(set(ref.tolist()))==k
        except Exception:
            have_ref=False
            gap=float('inf')
        off=S[np.triu_indices(n,1)]
        components=connected_components(csr_matrix(S>0),directed=False,return_labels=False)
        weak=off.std()<1e-3 or gap<.01 or components>1
        distance=np.sqrt(np.clip(1-S,0,1))
        np.fill_diagonal(distance,0)
        q=_quality(S,labels,k,distance)
        limits=(.02,.50,-.02,-.02) if weak else (.05,.60,.06,.04)
        signals=[q[i]>=limits[i-1] for i in range(1,5)]
        if not have_ref:
            return not weak and sum(signals)>=3
        rq=_quality(S,ref,k,distance)
        floor_slack=.35 if weak else .18
        sil_slack=.20 if weak else .10
        floors=q[0]<=rq[0]+floor_slack and q[3]>=rq[3]-sil_slack
        agreement=max(adjusted_rand_score(labels,ref),normalized_mutual_info_score(labels,ref))
        full=agreement>=.999999
        target=.50 if weak else .65
        ncut_slack=.20 if weak else .10
        quality=agreement>=target or q[0]<=rq[0]+ncut_slack
        return bool(floors and quality and sum(signals)>=(2 if other else 1) and (not other or full))
    except Exception:
        return False
