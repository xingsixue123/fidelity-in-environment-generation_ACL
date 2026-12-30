import numpy as np
import sklearn.cluster


def _label(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    return None


def _cost(x, labels, k):
    total = 0.0
    for c in range(k):
        mask = labels == c
        if np.any(mask):
            center = np.mean(x[mask], axis=0)
            total += float(np.sum((x[mask] - center) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if x.ndim != 2 or x.shape[0] == 0 or k <= 0:
            return False
        if not np.all(np.isfinite(x)):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        raw = list(solution)
        if len(raw) != x.shape[0]:
            return False
        labels = []
        for value in raw:
            iv = _label(value)
            if iv is None:
                return False
            labels.append(iv)
        labels = np.asarray(labels, dtype=int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False

        candidate_cost = _cost(x, labels, k)
        try:
            model = sklearn.cluster.KMeans(n_clusters=k).fit(x)
            ref_labels = np.asarray(model.labels_, dtype=int)
        except Exception:
            ref_labels = np.zeros(x.shape[0], dtype=int)
        ref_cost = _cost(x, ref_labels, k)
        if not np.isfinite(candidate_cost) or not np.isfinite(ref_cost):
            return False
        return bool(0.95 * candidate_cost <= ref_cost + 1e-5)
    except Exception:
        return False
