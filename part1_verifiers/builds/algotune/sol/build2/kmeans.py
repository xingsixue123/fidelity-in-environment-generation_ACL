import numpy as np
from sklearn.cluster import KMeans

def is_solution(problem, solution) -> bool:
    try:
        X=np.asarray(problem['X'],dtype=float)
        k=int(problem['k']); n=len(X)
        labels=np.asarray(solution)
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or set(labels.tolist())!=set(range(k)):
            return False
        centers=np.array([X[labels==i].mean(axis=0) for i in range(k)])
        sq=np.sum((X[:,None,:]-centers[None,:,:])**2,axis=2)
        own=sq[np.arange(n),labels]
        if np.any(own>np.min(sq,axis=1)+1e-7*np.maximum(1.,own)):
            return False
        inertia=float(own.sum())
        baseline=KMeans(n_clusters=k,n_init=2,random_state=42).fit(X).inertia_
        return bool(inertia<=1.10*baseline+1e-7)
    except Exception:
        return False
