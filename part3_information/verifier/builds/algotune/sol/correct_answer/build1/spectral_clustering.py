import numpy as np
from sklearn.cluster import SpectralClustering

def is_solution(problem, solution) -> bool:
    try:
        S=np.asarray(problem['similarity_matrix'],dtype=float)
        n=len(S); k=int(problem['n_clusters'])
        labels=np.asarray(solution['labels'])
        if labels.shape!=(n,) or labels.dtype.kind not in 'iu' or np.any(labels<0) or np.any(labels>=k) or len(set(labels.tolist()))!=k:
            return False
        if 'n_clusters' in solution and solution['n_clusters']!=k:
            return False
        if k>=n:
            return True
        baseline=SpectralClustering(n_clusters=k,affinity='precomputed',assign_labels='kmeans',random_state=42).fit_predict(S)
        degrees=S.sum(axis=1)
        def cut_score(z):
            val=0.
            for j in range(k):
                mask=z==j
                vol=degrees[mask].sum()
                if vol<=0:return np.inf
                val+=S[np.ix_(mask,~mask)].sum()/vol
            return val
        base=cut_score(baseline)
        got=cut_score(labels)
        return got <= base+0.02*max(1,base)
    except Exception:
        return False
