import numpy as np
from sklearn.cluster import SpectralClustering

def is_solution(problem, solution) -> bool:
    try:
        W=np.asarray(problem['similarity_matrix'],dtype=float)
        n=len(W); k=int(problem['n_clusters'])
        labels=np.asarray(solution['labels'])
        if 'n_clusters' in solution and int(solution['n_clusters'])!=k:
            return False
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or len(set(labels.tolist()))!=k:
            return False
        degree=W.sum(axis=1)
        def score(lab):
            result=0.
            for c in range(k):
                mask=lab==c
                vol=degree[mask].sum()
                if vol<=0: return np.inf
                result+=W[np.ix_(mask,~mask)].sum()/vol
            return result
        candidate=score(labels)
        baseline_labels=SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(W)
        baseline=score(baseline_labels)
        return bool(np.isfinite(candidate) and candidate<=1.05*baseline+1e-7)
    except Exception:
        return False
