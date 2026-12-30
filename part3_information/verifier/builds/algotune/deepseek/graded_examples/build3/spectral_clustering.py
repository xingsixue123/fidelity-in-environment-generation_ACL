import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def is_solution(problem, solution) -> bool:
    try:
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if S.ndim != 2 or S.shape[0] != S.shape[1]:
            return False
        n = S.shape[0]
        if k <= 0 or not np.all(np.isfinite(S)):
            return False
        if not isinstance(solution, dict) or "labels" not in solution:
            return False
        labels = np.asarray(solution["labels"])
        if labels.shape != (n,):
            return False
        if labels.dtype.kind not in "iub":
            if labels.dtype.kind != "f":
                return False
            if not np.all(np.isfinite(labels)) or np.max(np.abs(labels - np.round(labels))) > 1e-9:
                return False
        labels = labels.astype(np.int64)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        if len(set(int(v) for v in labels)) != k:
            return False

        # The task is evaluated by agreement with a reference spectral clustering.
        if k >= n:
            ref = np.arange(n)
        else:
            model = SpectralClustering(n_clusters=k, affinity="precomputed",
                                       assign_labels="kmeans", random_state=42)
            try:
                ref = np.asarray(model.fit_predict(S))
            except Exception:
                ref = np.zeros(n, dtype=int)
        if n == 0:
            return True
        return bool(adjusted_rand_score(ref, labels) >= 0.5)
    except Exception:
        return False
