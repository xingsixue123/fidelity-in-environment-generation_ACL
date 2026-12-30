import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        similarity = np.asarray(problem["similarity_matrix"], dtype=float)
        count = int(problem["n_clusters"])
        labels = np.asarray(solution["labels"])
        n = similarity.shape[0]
        if similarity.shape != (n, n) or labels.shape != (n,) or labels.dtype.kind not in "iu":
            return False
        if "n_clusters" in solution and (float(solution["n_clusters"]) != count or int(solution["n_clusters"]) != count):
            return False
        labels = labels.astype(int)
        if np.any(labels < 0) or np.any(labels >= count) or len(np.unique(labels)) != count:
            return False
        if count >= n:
            reference = np.arange(n)
        else:
            model = SpectralClustering(n_clusters=count, affinity="precomputed", assign_labels="kmeans", random_state=42)
            reference = model.fit_predict(similarity)
        return bool(adjusted_rand_score(reference, labels) == 1.0)
    except Exception:
        return False
