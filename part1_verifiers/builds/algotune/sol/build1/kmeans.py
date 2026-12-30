import numpy as np
from sklearn.cluster import KMeans

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        X=np.asarray(problem['X'],dtype=float);n,d=X.shape;k=int(problem['k'])
        if not isinstance(solution,(list,tuple,np.ndarray)) or len(solution)!=n:return False
        labels=[]
        for z in solution:
            if isinstance(z,(bool,np.bool_)) or not isinstance(z,(int,np.integer)) or not 0<=int(z)<k:return False
            labels.append(int(z))
        labels=np.asarray(labels);counts=np.bincount(labels,minlength=k)
        if np.any(counts==0):return False
        centers=np.stack([X[labels==j].mean(0) for j in range(k)])
        dist=((X[:,None,:]-centers[None,:,:])**2).sum(2)
        assigned=dist[np.arange(n),labels]
        if np.any(assigned>dist.min(1)+1e-5*np.maximum(1,assigned)):return False
        cost=assigned.sum()
        # Local optima are legitimate for k-means; rule out plainly poor partitions.
        ref=KMeans(n_clusters=k,n_init=2,random_state=42).fit(X)
        return bool(cost<=1.15*ref.inertia_+1e-5*max(1,ref.inertia_))
    except BaseException:return False
