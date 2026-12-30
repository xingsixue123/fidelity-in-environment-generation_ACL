import numpy as np
from sklearn.cluster import SpectralClustering

def _cut(a, labels, k):
    degrees=a.sum(axis=1); score=0.
    for i in range(k):
        inside=labels==i; vol=degrees[inside].sum()
        if vol<=0: return np.inf
        score+=a[np.ix_(inside,~inside)].sum()/vol
    return score

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution,dict): return False
        a=np.asarray(problem['similarity_matrix'],dtype=float); n=len(a); k=int(problem['n_clusters'])
        labels=np.asarray(solution['labels'])
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or len(np.unique(labels))!=k: return False
        if 'n_clusters' in solution and (not isinstance(solution['n_clusters'],(int,np.integer)) or isinstance(solution['n_clusters'],(bool,np.bool_)) or solution['n_clusters']!=k): return False
        if k>=n: return True
        labels=np.unique(labels,return_inverse=True)[1]
        a=a.copy(); np.fill_diagonal(a,0)
        score=_cut(a,labels,k)
        if not np.isfinite(score): return False
        ref=SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(problem['similarity_matrix'])
        baseline=_cut(a,ref,k)
        return bool(score<=1.2*baseline+1e-6)
    except Exception: return False
