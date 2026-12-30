
import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score
def _check(problem,solution):
    if not isinstance(solution,dict): return False
    s=np.asarray(problem['similarity_matrix'],dtype=float); n=len(s); k=int(problem['n_clusters']); labels=np.asarray(solution['labels'])
    if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or len(np.unique(labels))!=k: return False
    if 'n_clusters' in solution and solution['n_clusters']!=k: return False
    ref=SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(s)
    degree=s.sum(axis=1)
    def normalized_cut(lab):
        score=0.
        for j in np.unique(lab):
            inside=(lab==j); volume=degree[inside].sum()
            if volume<=0: return float('inf')
            score+=s[inside][:,~inside].sum()/volume
        return score
    return bool(adjusted_rand_score(labels,ref)>=0.5 and normalized_cut(labels)<=1.5*normalized_cut(ref)+0.05)

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
