import numpy as np
from sklearn.cluster import SpectralClustering

class Solver:
    def solve(self, problem, **kw):
        S = np.asarray(problem["similarity_matrix"], float)
        k = problem["n_clusters"]
        if k >= S.shape[0]:
            labels = np.arange(S.shape[0])
        else:
            labels = SpectralClustering(n_clusters=k, affinity="precomputed",
                                        assign_labels="kmeans", random_state=42).fit_predict(S)
        return {"labels": labels, "n_clusters": k}
