import numpy as np
from sklearn.cluster import KMeans

def is_solution(problem, solution) -> bool:
    try:
        X=np.asarray(problem['X'],dtype=float)
        k=int(problem['k']); n=len(X)
        labels=np.asarray(solution)
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or len(set(labels.tolist()))!=k:
            return False
        centers=np.vstack([X[labels==j].mean(axis=0) for j in range(k)])
        squared=((X[:,None,:]-centers[None,:,:])**2).sum(axis=2)
        own=squared[np.arange(n),labels]
        if np.any(own > squared.min(axis=1)+1e-7*np.maximum(1,own)):
            return False
        inertia=own.sum()
        baseline=KMeans(n_clusters=k,n_init=10,random_state=0).fit(X).inertia_
        return inertia <= baseline*1.15+1e-7*max(1,baseline)
    except Exception:
        return False
