
import numpy as np
from sklearn.cluster import KMeans
def _check(problem,solution):
    x=np.asarray(problem['X'],dtype=float); k=int(problem['k']); n=len(x); labels=np.asarray(solution)
    if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k): return False
    counts=np.bincount(labels,minlength=k)
    if np.any(counts==0): return False
    centers=np.zeros((k,x.shape[1])); np.add.at(centers,labels,x); centers/=counts[:,None]
    own=np.sum((x-centers[labels])**2,axis=1)
    cost=float(own.sum()); baseline=KMeans(n_clusters=k,n_init=1,random_state=42,max_iter=100).fit(x).inertia_
    return bool(cost<=baseline*1.15+1e-7)

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
