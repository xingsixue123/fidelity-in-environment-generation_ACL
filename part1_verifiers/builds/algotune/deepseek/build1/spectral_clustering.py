import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score


def _ncut(W, labels, k):
    total = 0.0
    for c in range(k):
        inside = labels == c
        if not np.any(inside):
            return np.inf
        assoc = float(W[inside][:, inside].sum() + W[inside][:, ~inside].sum()) if np.any(~inside) else float(W[inside][:, inside].sum())
        cut = float(W[inside][:, ~inside].sum()) if np.any(~inside) else 0.0
        if assoc <= 0:
            return np.inf
        total += cut / assoc
    return total


def is_solution(problem, solution) -> bool:
    try:
        W = np.asarray(problem["similarity_matrix"], dtype=float)
        k = int(problem["n_clusters"])
        if W.ndim != 2 or W.shape[0] != W.shape[1] or len(W) == 0 or k <= 0:
            return False
        if not np.all(np.isfinite(W)):
            return False
        if not isinstance(solution, dict):
            return False
        labels = np.asarray(solution["labels"])
        if labels.ndim != 1 or len(labels) != len(W) or np.any(labels != np.round(labels)):
            return False
        labels = labels.astype(int)
        expected_groups = min(k, len(W))
        if len(np.unique(labels)) != expected_groups:
            return False
        if "n_clusters" in solution and int(solution["n_clusters"]) != k:
            return False

        _, labels = np.unique(labels, return_inverse=True)
        if expected_groups >= len(W):
            return len(np.unique(labels)) == len(W)
        ref_model = SpectralClustering(
            n_clusters=k, affinity="precomputed", assign_labels="kmeans", random_state=42
        )
        ref_labels = np.asarray(ref_model.fit_predict(W))
        ref_score = _ncut(W, ref_labels, k)
        score = _ncut(W, labels, k)
        if not np.isfinite(score):
            return False
        if score > ref_score * 1.10 + 1e-9:
            return False
        return adjusted_rand_score(ref_labels, labels) >= 0.80
    except Exception:
        return False
