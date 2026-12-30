import numpy as np
from sklearn.cluster import SpectralClustering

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
        W=np.asarray(problem['similarity_matrix'],dtype=float);n=len(W);k=int(problem['n_clusters'])
        if 'n_clusters' in solution and int(solution['n_clusters'])!=k:return False
        raw=solution['labels']
        if len(raw)!=n:return False
        lab=[]
        for z in raw:
            if isinstance(z,(bool,np.bool_)) or not isinstance(z,(int,np.integer)) or not 0<=int(z)<k:return False
            lab.append(int(z))
        lab=np.asarray(lab)
        if len(set(lab))!=k:return False
        def score(y):
            deg=W.sum(1);total=0.
            for j in range(k):
                mask=y==j;vol=deg[mask].sum()
                if vol<=0:return np.inf
                total+=W[np.ix_(mask,~mask)].sum()/vol
            return total
        ref=SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(W)
        return bool(score(lab)<=score(ref)*1.15+1e-5)
    except BaseException:return False
