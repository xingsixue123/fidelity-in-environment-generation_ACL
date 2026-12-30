import numpy as np
from sklearn.cluster import KMeans


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["X"], dtype=float)
        k = int(problem["k"])
        if points.ndim != 2 or not 1 <= k <= len(points):
            return False
        if not isinstance(solution, (list, tuple, np.ndarray)) or len(solution) != len(points):
            return False
        labels = []
        for label in solution:
            if isinstance(label, (bool, np.bool_)):
                return False
            value = int(label)
            if float(label) != value or not 0 <= value < k:
                return False
            labels.append(value)
        labels = np.asarray(labels, dtype=int)
        if len(np.unique(labels)) != k:
            return False

        def inertia(assignments):
            centers = np.vstack([points[assignments == j].mean(axis=0) for j in range(k)])
            return float(np.sum((points - centers[assignments]) ** 2))

        reference = KMeans(n_clusters=k, random_state=42).fit(points).labels_
        candidate_value = inertia(labels)
        reference_value = inertia(reference)
        return candidate_value <= reference_value + 1e-6 * max(1.0, reference_value)
    except BaseException:
        return False
