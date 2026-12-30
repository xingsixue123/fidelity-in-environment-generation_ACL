import numpy as np
from sklearn.cluster import KMeans


def _cost(X, labels, k):
    total = 0.0
    for cluster in range(k):
        members = X[labels == cluster]
        if len(members):
            center = np.mean(members, axis=0)
            total += float(np.sum((members - center) ** 2))
    return total


def _check(problem, solution):
    X = np.asarray(problem['X'], dtype=float)
    k = int(problem['k'])
    if X.ndim != 2 or not np.all(np.isfinite(X)) or k < 1:
        return False
    if not isinstance(solution, (list, tuple, np.ndarray)):
        return False
    raw = np.asarray(solution, dtype=object)
    if raw.ndim != 1 or len(raw) != len(X):
        return False
    labels = []
    for value in raw:
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
            return False
        labels.append(int(value))
    labels = np.asarray(labels, dtype=int)
    if np.any(labels < 0) or np.any(labels >= k):
        return False
    try:
        reference_labels = KMeans(n_clusters=k).fit(X).labels_
    except BaseException:
        reference_labels = np.zeros(len(X), dtype=int)
    candidate_cost = _cost(X, labels, k)
    reference_cost = _cost(X, np.asarray(reference_labels, dtype=int), k)
    return bool(0.95 * candidate_cost <= reference_cost + 1e-5)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
