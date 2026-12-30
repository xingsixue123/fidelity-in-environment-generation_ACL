import numpy as np
from sklearn.cluster import KMeans

def is_solution(problem, solution) -> bool:
    try:
        x=np.asarray(problem['X'],dtype=float); labels=np.asarray(solution); k=int(problem['k']); n=len(x)
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or len(np.unique(labels))!=k: return False
        centers=np.stack([x[labels==i].mean(axis=0) for i in range(k)])
        sq=np.sum((x[:,None,:]-centers[None,:,:])**2,axis=2)
        assigned=sq[np.arange(n),labels]
        if np.any(assigned>sq.min(axis=1)+1e-5*np.maximum(1.,assigned)): return False
        cost=assigned.sum()
        ref=KMeans(n_clusters=k,n_init=10,random_state=42).fit(x)
        return bool(cost<=1.15*ref.inertia_+1e-7)
    except Exception: return False
