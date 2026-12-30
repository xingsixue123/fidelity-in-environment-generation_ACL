import numpy as np
from sklearn.cluster import KMeans


def _cost(x, labels, k):
    total = 0.0
    for cluster in range(k):
        members = x[labels == cluster]
        if len(members):
            center = np.mean(members, axis=0)
            total += float(np.sum((members - center) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        if len(solution) != len(x) or x.ndim != 2 or k < 1:
            return False
        labels = []
        for value in solution:
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
                return False
            label = int(value)
            if label < 0 or label >= k:
                return False
            labels.append(label)
        labels = np.asarray(labels, dtype=int)
        try:
            reference = KMeans(n_clusters=k).fit_predict(x)
            reference_cost = _cost(x, np.asarray(reference, dtype=int), k)
        except Exception:
            reference_cost = _cost(x, np.zeros(len(x), dtype=int), k)
        return bool(0.95 * _cost(x, labels, k) <= reference_cost + 1e-5)
    except Exception:
        return False
