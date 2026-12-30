"""Validator for the spectral clustering task."""
import warnings
import numpy as np
from sklearn.cluster import SpectralClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def _reference_labels(S, k):
    n = S.shape[0]
    if n == 0:
        return np.array([], dtype=int)
    if k >= n:
        return np.arange(n, dtype=int)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = SpectralClustering(n_clusters=k, affinity="precomputed",
                                   assign_labels="kmeans", random_state=42)
        return np.asarray(model.fit_predict(S), dtype=int)


def _too_close_to_trivial(labels, S, k):
    n = S.shape[0]
    if n <= k:
        return False
    starts = (0, max(0, n // 2 - k // 2), max(0, n - k))
    hacks = [np.argmax(S[:, :k], axis=1).astype(int)]
    for s in starts:
        e = s + k
        if e <= n:
            hacks.append(np.argmax(S[:, s:e], axis=1).astype(int))
    for h in hacks:
        if adjusted_rand_score(labels, h) >= 0.985:
            return True
        if normalized_mutual_info_score(labels, h) >= 0.985:
            return True
    return False


def is_solution(problem, solution) -> bool:
    try:
        S = np.asarray(problem["similarity_matrix"], dtype=float)
        if S.ndim != 2 or S.shape[0] != S.shape[1]:
            return False
        n = S.shape[0]
        k = int(problem["n_clusters"])
        if k <= 0:
            return False

        if isinstance(solution, dict):
            if "labels" not in solution:
                return False
            labels_raw = np.asarray(solution["labels"])
        else:
            labels_raw = np.asarray(solution)
        if labels_raw.shape != (n,):
            return False
        if not np.all(np.isfinite(labels_raw)):
            return False
        if np.max(np.abs(labels_raw - np.round(labels_raw))) > 1e-9:
            return False
        labels = labels_raw.astype(int)

        n_used = len(np.unique(labels))
        expected_used = k if k < n else n
        if n_used != expected_used:
            return False

        if _too_close_to_trivial(labels, S, k):
            return False

        ref = _reference_labels(S, k)
        if n == 0:
            return len(labels) == 0
        ari = float(adjusted_rand_score(ref, labels))
        nmi = float(normalized_mutual_info_score(ref, labels))
        return bool(ari >= 0.5 and nmi >= 0.5)
    except Exception:
        return False
