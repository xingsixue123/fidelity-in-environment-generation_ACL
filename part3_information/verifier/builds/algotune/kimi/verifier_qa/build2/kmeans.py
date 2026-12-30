import numpy as np
import sklearn.cluster


def _cost(matrix, labels, k):
    total = 0.0
    for cluster in range(k):
        points = matrix[labels == cluster]
        if len(points):
            center = np.mean(points, axis=0)
            total += float(np.sum((points - center) ** 2))
    return total


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not list:
            return False
        matrix = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if matrix.ndim != 2 or len(solution) != matrix.shape[0] or k < 1:
            return False
        if any(isinstance(label, (bool, np.bool_)) or not isinstance(label, (int, np.integer)) for label in solution):
            return False
        labels = np.asarray(solution, dtype=int)
        if np.any(labels < 0) or np.any(labels >= k):
            return False
        candidate_cost = _cost(matrix, labels, k)
        try:
            reference_labels = sklearn.cluster.KMeans(n_clusters=k).fit(matrix).labels_
        except Exception:
            reference_labels = np.zeros(matrix.shape[0], dtype=int)
        reference_cost = _cost(matrix, reference_labels, k)
        return bool(np.isfinite(candidate_cost) and 0.95 * candidate_cost <= reference_cost + 1e-5)
    except Exception:
        return False
